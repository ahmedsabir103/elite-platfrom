import os
import sys

import httpx
from dotenv import load_dotenv

from classifier import classify
from database import Base, SessionLocal, engine
from models import File

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ALLOWED = {int(x) for x in os.getenv("ALLOWED_CHAT_IDS", "").split(",") if x.strip()}
API = f"https://api.telegram.org/bot{TOKEN}"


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


def sync():
    if not ALLOWED:
        print("ALLOWED_CHAT_IDS is empty in .env")
        return
    db = SessionLocal()
    added = skipped = 0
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
            if not doc or not is_pdf(doc):
                continue
            unique_id = doc["file_unique_id"]
            if db.query(File).filter_by(telegram_unique_id=unique_id).first():
                skipped += 1
                continue
            info = classify(doc.get("file_name") or "ملف", post.get("caption") or "")
            db.add(File(**info, telegram_file_id=doc["file_id"], telegram_unique_id=unique_id))
            db.flush()
            added += 1
        db.commit()
    db.close()
    print("added:", added, "| skipped (already saved):", skipped)


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("BOT_TOKEN is missing in .env")
    Base.metadata.create_all(bind=engine)
    mode = sys.argv[1] if len(sys.argv) > 1 else "sync"
    discover() if mode == "discover" else sync()