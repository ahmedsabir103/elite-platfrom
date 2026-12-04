import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"
FILE_API = f"https://api.telegram.org/file/bot{TOKEN}"

CACHE_DIR = Path(__file__).resolve().parent / "cache"
CACHE_DIR.mkdir(exist_ok=True)


class TelegramError(Exception):
    pass


def get_pdf_path(file_id, telegram_file_id):
    """يرجع مسار الملف على القرص، ويحمّله من تيليجرام أول مرة فقط."""
    target = CACHE_DIR / f"{file_id}.pdf"
    if target.exists():
        return target

    try:
        info = httpx.get(
            f"{API}/getFile", params={"file_id": telegram_file_id}, timeout=30
        ).json()
        if not info.get("ok"):
            raise TelegramError("getFile failed")
        remote_path = info["result"]["file_path"]

        part = target.with_suffix(".part")
        with httpx.stream("GET", f"{FILE_API}/{remote_path}", timeout=120) as r:
            r.raise_for_status()
            with open(part, "wb") as f:
                for chunk in r.iter_bytes():
                    f.write(chunk)
        part.replace(target)
    except httpx.HTTPError as exc:
        raise TelegramError("network") from exc

    return target