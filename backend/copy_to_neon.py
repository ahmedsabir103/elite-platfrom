"""ينسخ الملفات الجديدة من قاعدتك المحلية (elite.db) إلى Neon.
لا يغيّر ولا يحذف أي شيء موجود في Neon، يضيف الناقص فقط.

التشغيل (من مجلد backend):
    set NEON_URL=رابط_القاعدة_من_Render
    python copy_to_neon.py
"""
import os
import sys

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import File

neon_url = os.getenv("NEON_URL", "").strip()
if not neon_url:
    sys.exit("NEON_URL is missing. Run: set NEON_URL=...")
if neon_url.startswith("postgres://"):
    neon_url = neon_url.replace("postgres://", "postgresql://", 1)
if neon_url.startswith("postgresql://"):
    neon_url = neon_url.replace("postgresql://", "postgresql+psycopg://", 1)

local_engine = create_engine(
    "sqlite:///./elite.db", connect_args={"check_same_thread": False}
)
neon_engine = create_engine(neon_url, pool_pre_ping=True)
local = sessionmaker(bind=local_engine)()
neon = sessionmaker(bind=neon_engine)()

COLUMNS = [c.name for c in File.__table__.columns if c.name != "id"]


def key(f):
    return (
        getattr(f, "telegram_unique_id", None)
        or getattr(f, "local_name", None)
        or f.title
    )


existing = {key(f) for f in neon.query(File).all()}
new_rows = [f for f in local.query(File).all() if key(f) not in existing]

print("in Neon now:", len(existing))
print("missing in Neon (will be added):", len(new_rows))
for f in new_rows[:50]:
    print(" -", f.title)

if not new_rows:
    sys.exit("Nothing to add.")

if input("Type yes to add them: ").strip().lower() != "yes":
    sys.exit("Cancelled.")

for f in new_rows:
    neon.add(File(**{c: getattr(f, c) for c in COLUMNS}))
neon.commit()
print("added:", len(new_rows))
