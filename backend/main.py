import os
import mimetypes
import secrets
from pathlib import Path

import boto3
from botocore.client import Config
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask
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

# ---------- Cloudflare R2 ----------
R2_BUCKET = os.getenv("R2_BUCKET")
_r2_client = None
_in_r2 = set()  # مفاتيح عُرف أنها موجودة في R2 (لتجنب الفحص المتكرر)


def r2():
    """يرجع عميل R2، أو None إذا لم تُضبط متغيرات R2."""
    global _r2_client
    if _r2_client is None:
        needed = ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
        if not all(os.getenv(k) for k in needed):
            return None
        _r2_client = boto3.client(
            "s3",
            endpoint_url=os.environ["R2_ENDPOINT"],
            aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )
    return _r2_client


def upload_to_r2(path, key):
    """يرفع ملفًا إلى R2 في الخلفية، وأي فشل لا يؤثر على المستخدم."""
    try:
        client = r2()
        if client is None:
            return
        client.upload_file(
            str(path), R2_BUCKET, key, ExtraArgs={"ContentType": "application/pdf"}
        )
        _in_r2.add(key)
    except Exception:
        pass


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


@app.get("/api/files/{file_id}/pdf-url", dependencies=[Depends(require_user)])
def file_pdf_url(file_id: int, db: Session = Depends(get_db)):
    """رابط مؤقت لتحميل الملف مباشرة من R2. أي فشل هنا يجعل العارض يرجع للطريقة القديمة."""
    f = db.get(File, file_id)
    if not f or f.hidden:
        raise HTTPException(status_code=404, detail="الملف غير موجود")

    client = r2()
    if client is None:
        raise HTTPException(status_code=404, detail="R2 غير مفعّل")

    key = f"pdf/{file_id}.pdf"
    if key not in _in_r2:
        try:
            client.head_object(Bucket=R2_BUCKET, Key=key)
        except Exception as exc:
            raise HTTPException(
                status_code=404,
                detail=f"R2 خطأ: {type(exc).__name__}: {str(exc)[:200]}",
            )
        _in_r2.add(key)

    url = client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": R2_BUCKET,
            "Key": key,
            "ResponseContentType": "application/pdf",
            "ResponseContentDisposition": "inline",
        },
        ExpiresIn=6 * 60 * 60,
    )
    return {"url": url}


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
        return FileResponse(
            path,
            media_type="application/pdf",
            headers=headers,
            background=BackgroundTask(upload_to_r2, path, f"pdf/{f.id}.pdf"),
        )

    try:
        path = get_pdf_path(f.id, f.telegram_file_id)
    except TelegramError:
        raise HTTPException(status_code=502, detail="تعذّر تحميل الملف الآن")
    # بعد التقديم يُرفع الملف إلى R2 تلقائيًا إن لم يكن هناك
    return FileResponse(
        path,
        media_type="application/pdf",
        headers=headers,
        background=BackgroundTask(upload_to_r2, path, f"pdf/{f.id}.pdf"),
    )


# يجب أن يبقى هذا السطر في آخر الملف، بعد كل عناوين /api
app.include_router(admin_router)
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")