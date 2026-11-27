import os

import httpx
from dotenv import load_dotenv

load_dotenv()
token = os.getenv("BOT_TOKEN")

if not token:
    print("BOT_TOKEN غير موجود في ملف .env")
else:
    r = httpx.get(f"https://api.telegram.org/bot{token}/getMe", timeout=30)
    print(r.json())