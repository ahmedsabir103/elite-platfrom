import csv
import os
import sys
from collections import Counter
from pathlib import Path

import httpx
from dotenv import load_dotenv

from classifier import classify
from database import Base, SessionLocal, engine
from models import File

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ALLOWED = {int(x) for x in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if x.strip()}
API = f"https://api.telegram.org/bot{TOKEN}"
MAX_BOT_DOWNLOAD = 20 * 1024 * 1024  # حد تيليجرام لتحميل ملفات البوت
REPORT = Path(__file__).resolve().parent / "cache" / "sync_report.csv"


def get_updates(offset=None):
    params = {"limit": 100, "timeout": 0, "allowed_updates": '["message","channel_post"]'}
    if offset is not None:
        params["offset"] = offset
    r = httpx.get(f"{API}/getUpdates", params=params, timeout=60)
    r.raise_for_status()
    return r.json()["result"]


def is_pdf(doc):
    name = (doc.get("file_name") or "").lower()
    return doc.get("mime_type") == "application/pdf" or name.endswith(".pdf")


def discover():
    # لا يحفظ شيئًا ولا يحذف التحديثات من تيليجرام
    chats, origins = {}, {}
    for u in get_updates():
        post = u.get("message") or u.get("channel_post")
        if not post:
            continue
        key = (post["chat"]["id"], post["chat"]["type"])
        chats[key] = chats.get(key, 0) + (1 if post.get("document") else 0)
        origin = (post.get("forward_origin") or {}).get("chat")
        if origin:
            origins[origin["id"]] = origins.get(origin["id"], 0) + 1

    print("Chats seen by the bot (id | type | files):")
    for (chat_id, chat_type), n in chats.items():
        print(" ", chat_id, "|", chat_type, "|", n)
    print("Channels the forwarded files came from (id | count):")
    for chat_id, n in origins.items():
        print(" ", chat_id, "|", n)


def write_report(rows):
    if not rows:
        return
    REPORT.parent.mkdir(exist_ok=True)
    is_new = not REPORT.exists()
    with open(REPORT, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["title", "subject", "kind", "year", "status"])
        writer.writerows(rows)


def sync():
    if not ALLOWED:
        print("ALLOWED_CHAT_IDS is empty in .env")
        return
    db = SessionLocal()
    added = skipped = too_large = not_pdf = 0
    kinds = Counter()
    rows = []
    offset = None

    while True:
        updates = get_updates(offset)
        if not updates:
            break
        for u in updates:
            offset = u["update_id"] + 1
            post = u.get("message") or u.get("channel_post")
            if not post or post["chat"]["id"] not in ALLOWED:
                continue
            doc = post.get("document")
            if not doc:
                continue
            if not is_pdf(doc):
                not_pdf += 1
                continue
            if (doc.get("file_size") or 0) > MAX_BOT_DOWNLOAD:
                too_large += 1
                rows.append([doc.get("file_name") or "", "", "", "", "too large"])
                continue

            unique_id = doc["file_unique_id"]
            if db.query(File).filter_by(telegram_unique_id=unique_id).first():
                skipped += 1
                continue

            info = classify(doc.get("file_name") or "ملف", post.get("caption") or "")
            db.add(File(**info, telegram_file_id=doc["file_id"], telegram_unique_id=unique_id))
            db.flush()
            added += 1
            kinds[info["kind"]] += 1
            rows.append([info["title"], info["subject"], info["kind"], info["year"] or "", "added"])
        db.commit()

    db.close()
    write_report(rows)
    print("added:", added, "| skipped (already saved):", skipped,
          "| too large (>20MB):", too_large, "| not PDF:", not_pdf)
    print("by kind:", dict(kinds))
    if rows:
        print("report:", REPORT)


def reclassify():
    # يعيد تصنيف كل الملفات من عناوينها بعد تحسين قواعد التصنيف
    db = SessionLocal()
    changed = 0
    for f in db.query(File).all():
        info = classify(f.title)
        new = (info["subject"], info["kind"], info["year"])
        if new != (f.subject, f.kind, f.year):
            f.subject, f.kind, f.year = new
            changed += 1
    db.commit()
    db.close()
    print("reclassified:", changed)


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("BOT_TOKEN is missing in .env")
    Base.metadata.create_all(bind=engine)
    mode = sys.argv[1] if len(sys.argv) > 1 else "sync"
    if mode == "discover":
        discover()
    elif mode == "reclassify":
        reclassify()
    else:
        sync()