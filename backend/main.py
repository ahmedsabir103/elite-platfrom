import mimetypes
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from auth import (
    GOOGLE_CLIENT_ID,
    get_session_secret,
    require_user,
    verify_google_token,
)
from database import get_db
from db_schema import ensure_schema
from models import File, User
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
    https_only=False,  # يصبح True عند النشر على https
)

BASE = Path(__file__).resolve().parent
FRONTEND = BASE.parent / "frontend"
LIBRARY = BASE / "library"


class GoogleLogin(BaseModel):
    credential: str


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
    subject: str | None = None,
    kind: str | None = None,
    year: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(File)
    if subject:
        query = query.filter(File.subject == subject)
    if kind:
        query = query.filter(File.kind == kind)
    if year:
        query = query.filter(File.year == year)

    files = query.order_by(File.created_at.desc()).all()
    return [
        {
            "id": f.id,
            "title": f.title,
            "subject": f.subject,
            "kind": f.kind,
            "year": f.year,
        }
        for f in files
    ]


@app.get("/api/files/{file_id}", dependencies=[Depends(require_user)])
def file_details(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    return {
        "id": f.id,
        "title": f.title,
        "subject": f.subject,
        "kind": f.kind,
        "year": f.year,
    }


@app.get("/api/files/{file_id}/pdf", dependencies=[Depends(require_user)])
def file_pdf(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")

    headers = {"Content-Disposition": "inline"}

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
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")