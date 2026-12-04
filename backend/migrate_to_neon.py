"""ينسخ بيانات elite.db إلى قاعدة Neon. لا يعدّل القاعدة المحلية."""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, func, select, text

from database import Base
import models  # noqa: F401  (تسجيل الجداول)

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

url = os.getenv("NEON_URL", "").strip().strip("\"'")
if not url.startswith(("postgres://", "postgresql://")):
    raise SystemExit("NEON_URL is missing or wrong in .env")
url = "postgresql+psycopg://" + url.split("://", 1)[1]

source = create_engine(f"sqlite:///{(BASE / 'elite.db').as_posix()}")
target = create_engine(url)

Base.metadata.create_all(target)

# كل النسخ في عملية واحدة: إن حدث خطأ لا يُكتب شيء
with source.connect() as src, target.begin() as dst:
    for table in Base.metadata.sorted_tables:
        if dst.execute(select(func.count()).select_from(table)).scalar():
            print(f"{table.name}: skipped (already has data)")
            continue
        rows = [dict(r) for r in src.execute(select(table)).mappings()]
        if rows:
            dst.execute(table.insert(), rows)
        # ضبط عدّاد المعرّفات حتى لا تتكرر الأرقام
        if "id" in table.c and table.c.id.primary_key and rows and isinstance(rows[0]["id"], int):
            seq = dst.execute(
                text("SELECT pg_get_serial_sequence(:t, 'id')"), {"t": table.name}
            ).scalar()
            if seq:
                dst.execute(
                    text("SELECT setval(:s, :v)"),
                    {"s": seq, "v": max(r["id"] for r in rows)},
                )
        print(f"{table.name}: {len(rows)} rows")

print("DONE")
