"""يرفع كل ملفات PDF إلى Cloudflare R2 (مرة واحدة). يمكن إعادة تشغيله، فيتخطى ما رُفع."""
import os
from pathlib import Path

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()

from database import get_db
from models import File
from telegram_files import TelegramError, get_pdf_path

LIBRARY = Path(__file__).resolve().parent / "library"

s3 = boto3.client(
    "s3",
    endpoint_url=os.environ["R2_ENDPOINT"],
    aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    region_name="auto",
    config=Config(signature_version="s3v4"),
)
BUCKET = os.environ["R2_BUCKET"]


def exists(key):
    try:
        s3.head_object(Bucket=BUCKET, Key=key)
        return True
    except ClientError:
        return False


db = next(get_db())
files = db.query(File).order_by(File.id).all()

print(f"قاعدة البيانات: {'Neon/PostgreSQL' if os.getenv('DATABASE_URL') else 'elite.db المحلية'}")
print(f"عدد الملفات: {len(files)}")
for f in files[:3]:
    print(f"  مثال: id={f.id} | {f.title}")
if input("هل هذه هي قاعدة الموقع الصحيحة؟ اكتب y للمتابعة: ").strip().lower() != "y":
    raise SystemExit("تم الإيقاف.")

done, skipped, failed = 0, 0, []
for i, f in enumerate(files, 1):
    key = f"pdf/{f.id}.pdf"
    try:
        if exists(key):
            skipped += 1
            continue

        if f.local_name:
            path = LIBRARY / Path(f.local_name).name
            if not path.exists():
                raise FileNotFoundError(path)
        else:
            path = get_pdf_path(f.id, f.telegram_file_id)

        s3.upload_file(
            str(path), BUCKET, key, ExtraArgs={"ContentType": "application/pdf"}
        )
        done += 1
        print(f"[{i}/{len(files)}] تم رفع id={f.id}")
    except (TelegramError, FileNotFoundError, ClientError) as exc:
        failed.append(f.id)
        print(f"[{i}/{len(files)}] فشل id={f.id}: {exc}")

print(f"\nانتهى. رُفع: {done} | موجود مسبقًا: {skipped} | فشل: {len(failed)}")
if failed:
    print("الفاشلة:", failed)
    print("أعد تشغيل السكربت لإعادة محاولتها.")
