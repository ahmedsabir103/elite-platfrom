import os
import hashlib
import secrets
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from sqlalchemy.orm import Session

from database import get_db
from models import User

load_dotenv()

# معرّف العميل من Google Cloud، وهو ليس سرًّا
GOOGLE_CLIENT_ID = os.getenv(
    "GOOGLE_CLIENT_ID",
    "12558742464-pa76ogiol7fqt9bicqr24ud5oonihst5.apps.googleusercontent.com",
)

_SECRET_FILE = Path(__file__).resolve().parent / ".session_secret"


def get_session_secret():
    """مفتاح توقيع الجلسات: يُنشأ مرة واحدة ويُحفظ في ملف لا يُرفع إلى GitHub."""
    env_value = os.getenv("SESSION_SECRET")
    if env_value:
        return env_value
    if _SECRET_FILE.exists():
        return _SECRET_FILE.read_text().strip()
    value = secrets.token_hex(32)
    _SECRET_FILE.write_text(value)
    return value


def verify_google_token(credential):
    info = id_token.verify_oauth2_token(
        credential,
        google_requests.Request(),
        GOOGLE_CLIENT_ID,
        clock_skew_in_seconds=10,
    )
    if not info.get("email_verified"):
        raise ValueError("email not verified")
    return info


def require_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("uid")
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(status_code=401, detail="تسجيل الدخول مطلوب")
    return user


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + "$" + digest.hex()


def check_password(password, stored):
    if not stored:
        return False
    salt_hex, digest_hex = stored.split("$")
    digest = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1
    )
    return secrets.compare_digest(digest.hex(), digest_hex)
    

def is_admin(user):
    admins = [e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()]
    # حسابات جوجل فقط، لأن بريد التسجيل العادي غير متحقق منه
    return not user.google_sub.startswith("local:") and user.email.lower() in admins


def require_admin(user: User = Depends(require_user)):
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="هذه الصفحة للإدارة فقط")
    return user