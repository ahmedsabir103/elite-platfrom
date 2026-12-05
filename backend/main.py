import os
import mimetypes
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from admin import router as admin_router
from starlette.middleware.sessions import SessionMiddleware

from auth import (
    GOOGLE_CLIENT_ID,
    check_password,
    hash_password,
    get_session_secret,
    require_user,
    verify_google_token,
)
from classifier import normalize, parse_query
from database import get_db
from db_schema import ensure_schema
from models import File, User
from ratelimit import client_ip, hit, reset
from telegram_files import TelegramError, get_pdf_path

mimetypes.add_type("text/javascript", ".js")

# ينشئ الجداول والأعمدة الناقصة
ensure_schema()

app = FastAPI(title="Elite Platform")
app.add_middleware(
    SessionMiddleware,
    secret_key=get_session_secret(),
    max_age=60 * 60 * 24 * 30,
    same_site="lax",
        https_only=os.getenv("HTTPS_ONLY", "false").lower() == "true",
)

BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent / "frontend"
LIBRARY = BASE / "library"

# ترتيب ظهور المواد في الأزرار، وأي مادة جديدة تظهر بعدها
SUBJECT_ORDER = [
    "فيزياء", "رياضيات", "رياضيات أساسية", "كيمياء", "أحياء", "العربية",
    "الإنجليزية", "هندسية", "حاسوب", "التربية الإسلامية", "دراسات إسلامية",
    "جغرافيا", "تاريخ", "الفنون والتصميم", "عام",
]


class GoogleLogin(BaseModel):
    credential: str


def card(f):
    return {
        "id": f.id,
        "title": f.title,
        "subject": f.subject,
        "kind": f.kind,
        "year": f.year,
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/config")
def config():
    return {"google_client_id": GOOGLE_CLIENT_ID}


@app.post("/api/auth/google")
def google_login(
    body: GoogleLogin, request: Request, db: Session = Depends(get_db)
):
    try:
        info = verify_google_token(body.credential)
    except ValueError:
        raise HTTPException(status_code=401, detail="تعذّر التحقق من حساب Google")
    except Exception:
        raise HTTPException(status_code=502, detail="تعذّر الاتصال بجوجل الآن")

    user = db.query(User).filter_by(google_sub=info["sub"]).first()
    if user is None:
        user = User(
            google_sub=info["sub"], email=info["email"], name=info.get("name", "")
        )
        db.add(user)
    else:
        user.email = info["email"]
        user.name = info.get("name") or user.name
        user.last_login_at = func.now()
    db.commit()

    request.session.clear()
    request.session["uid"] = user.id
    return {"name": user.name, "email": user.email}


@app.get("/api/me")
def me(user: User = Depends(require_user)):
    return {"name": user.name, "email": user.email}


@app.post("/api/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


class EmailAuth(BaseModel):
    email: str
    password: str
    name: str = ""


@app.post("/api/auth/register")
def register(body: EmailAuth, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    name = body.name.strip()[:200]
    if "@" not in email or len(email) > 320:
        raise HTTPException(status_code=400, detail="البريد غير صحيح")
    if not name:
        raise HTTPException(status_code=400, detail="اكتب اسمك")
    if not 8 <= len(body.password) <= 128:
        raise HTTPException(status_code=400, detail="كلمة المرور من 8 إلى 128 حرفًا")
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=409, detail="هذا البريد مسجّل، سجّل دخولك")

    # 10 حسابات كل ساعة من نفس العنوان
    hit(f"register:{client_ip(request)}", 10, 60 * 60)

    user = User(
        google_sub="local:" + secrets.token_hex(16),
        email=email,
        name=name,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    request.session.clear()
    request.session["uid"] = user.id
    return {"name": user.name, "email": user.email}


@app.post("/api/auth/login")
def email_login(body: EmailAuth, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    ip = client_ip(request)
    email_key = f"login:{ip}:{email[:320]}"
    hit(f"login-ip:{ip}", 50, 15 * 60)
    hit(email_key, 5, 15 * 60)

    user = (
        db.query(User)
        .filter(func.lower(User.email) == email, User.password_hash.isnot(None))
        .first()
    )
    if not user or not check_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="البريد أو كلمة المرور غير صحيحة")
    reset(email_key)
    user.last_login_at = func.now()
    db.commit()
    request.session.clear()
    request.session["uid"] = user.id
    return {"name": user.name, "email": user.email}


@app.get("/api/files", dependencies=[Depends(require_user)])
def list_files(
    q: str = "",
    subject: str | None = None,
    kind: str | None = None,
    year: int | None = None,
    limit: int = 30,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    # يفهم نص البحث: مادة ونوع وسنة وكلمات من العنوان
    parsed = parse_query(q) if q.strip() else None
    if parsed:
        subject = subject or parsed["subject"]
        kind = kind or parsed["kind"]
        year = year or parsed["year"]

    query = db.query(File).filter(File.hidden == False)
    if subject:
        query = query.filter(File.subject == subject)
    if kind:
        query = query.filter(File.kind == kind)
    if year:
        query = query.filter(File.year == year)

    files = query.order_by(File.year.desc().nulls_last(), File.id.desc()).all()

    if parsed:
        words = [w for w in parsed["rest"] if len(w) >= 2]
        if words:
            files = [f for f in files if all(w in normalize(f.title) for w in words)]

    total = len(files)
    return {"total": total, "items": [card(f) for f in files[offset : offset + limit]]}


@app.get("/api/facets", dependencies=[Depends(require_user)])
def facets(kind: str | None = None, db: Session = Depends(get_db)):
    subject_query = db.query(File.subject, func.count(File.id)).filter(File.hidden == False)
    year_query = db.query(File.year).filter(File.year.isnot(None), File.hidden == False)
    if kind:
        subject_query = subject_query.filter(File.kind == kind)
        year_query = year_query.filter(File.kind == kind)

    counts = dict(subject_query.group_by(File.subject).all())
    subjects = sorted(
        counts,
        key=lambda s: SUBJECT_ORDER.index(s) if s in SUBJECT_ORDER else 99,
    )
    years = sorted({y for (y,) in year_query.distinct().all()}, reverse=True)
    return {
        "subjects": [{"name": s, "count": counts[s]} for s in subjects],
        "years": years,
    }


@app.get("/api/files/{file_id}", dependencies=[Depends(require_user)])
def file_details(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f or f.hidden:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    return card(f)


@app.get("/api/files/{file_id}/pdf", dependencies=[Depends(require_user)])
def file_pdf(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f or f.hidden:
        raise HTTPException(status_code=404, detail="الملف غير موجود")

        headers = {"Content-Disposition": "inline", "Cache-Control": "private, max-age=86400"}

    # الملفات الكبيرة المحفوظة في مجلد library
    if f.local_name:
        path = LIBRARY / Path(f.local_name).name
        if not path.exists():
            raise HTTPException(status_code=404, detail="الملف غير متاح الآن")
        return FileResponse(path, media_type="application/pdf", headers=headers)

    try:
        path = get_pdf_path(f.id, f.telegram_file_id)
    except TelegramError:
        raise HTTPException(status_code=502, detail="تعذّر تحميل الملف الآن")
    return FileResponse(path, media_type="application/pdf", headers=headers)


# يجب أن يبقى هذا السطر في آخر الملف، بعد كل عناوين /api
app.include_router(admin_router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")