import hashlib
from pathlib import Path

from classifier import classify_detail
from database import SessionLocal
from db_schema import ensure_schema
from models import File

LIBRARY = Path(__file__).resolve().parent / "library"


def file_hash(path):
    digest = hashlib.sha1()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    ensure_schema()
    LIBRARY.mkdir(exist_ok=True)
    db = SessionLocal()
    added = skipped = 0

    for path in sorted(LIBRARY.glob("*.pdf")):
        unique_id = "local:" + file_hash(path)
        if db.query(File).filter_by(telegram_unique_id=unique_id).first():
            skipped += 1
            continue
        info, _ = classify_detail(path.name)
        db.add(
            File(
                **info,
                telegram_file_id="",
                telegram_unique_id=unique_id,
                local_name=path.name,
            )
        )
        added += 1

    db.commit()
    db.close()
    print("added:", added, "| skipped (already saved):", skipped)


main()