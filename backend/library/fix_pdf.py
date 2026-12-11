"""يصلح ملف PDF ويرفعه إلى R2 مكان القديم (الأصل في library أو cache لا يُمس):
  1) يصغّر الصور الضخمة فقط (مثل الأغلفة)، والصفحات العادية تبقى كما هي بنفس جودتها.
  2) يعيد كتابة الملف ببنية نظيفة.
الاستخدام:
    python fix_pdf.py 477      (ملف واحد للتجربة)
    python fix_pdf.py all      (كل الملفات)"""
import os
import sys
import tempfile
from pathlib import Path

import boto3
from botocore.client import Config
from dotenv import load_dotenv
from pypdf import PdfReader, PdfWriter

load_dotenv()

from database import get_db
from models import File
from telegram_files import CACHE_DIR, get_pdf_path

LIBRARY = Path(__file__).resolve().parent / "library"
DONE_FILE = Path(__file__).resolve().parent / "fix_done.txt"

# صورة تُعدّ ضخمة إذا زاد حجمها عن هذا الحد أو زاد أطول ضلع فيها
BIG_BYTES = 350 * 1024
BIG_SIDE = 2400
# وتُصغَّر إلى هذا الحجم وهذه الجودة
TARGET_SIDE = 1800
TARGET_QUALITY = 70

s3 = boto3.client(
    "s3",
    endpoint_url=os.environ["R2_ENDPOINT"],
    aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    region_name="auto",
    config=Config(signature_version="s3v4"),
)
BUCKET = os.environ["R2_BUCKET"]


def source_path(f):
    if f.local_name:
        return LIBRARY / Path(f.local_name).name
    cached = CACHE_DIR / f"{f.id}.pdf"
    return cached if cached.exists() else get_pdf_path(f.id, f.telegram_file_id)


def mb(path):
    return Path(path).stat().st_size / 1024 / 1024


def shrink_big_images(writer):
    shrunk = 0
    for page in writer.pages:
        for img in page.images:
            try:
                size = len(img.data)
                if size <= BIG_BYTES:
                    continue
                pil = img.image
                width, height = pil.size
                longest = max(width, height)
                if size <= BIG_BYTES * 3 and longest <= BIG_SIDE:
                    continue
                if longest > TARGET_SIDE:
                    scale = TARGET_SIDE / longest
                    pil = pil.resize(
                        (max(1, int(width * scale)), max(1, int(height * scale)))
                    )
                if pil.mode not in ("RGB", "L"):
                    pil = pil.convert("RGB")
                img.replace(pil, quality=TARGET_QUALITY)
                shrunk += 1
            except Exception:
                continue
    return shrunk


def fix_one(f):
    src = source_path(f)
    with tempfile.TemporaryDirectory() as tmp:
        dst = Path(tmp) / f"{f.id}.pdf"
        reader = PdfReader(str(src))
        # نبني الملف صفحة بصفحة بدل نسخه كما هو، فتُنشأ شجرة صفحات جديدة وسليمة
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        shrunk = shrink_big_images(writer)
        with open(dst, "wb") as out:
            writer.write(out)
        s3.upload_file(
            str(dst), BUCKET, f"pdf/{f.id}.pdf",
            ExtraArgs={"ContentType": "application/pdf"},
        )
        print(
            f"id={f.id} | {f.title} | قبل {mb(src):.1f} MB | بعد {mb(dst):.1f} MB"
            f" | صور ضخمة صُغّرت: {shrunk} | رُفع"
        )


if __name__ == "__main__":
    if len(sys.argv) != 2 or not (sys.argv[1].isdigit() or sys.argv[1] == "all"):
        raise SystemExit("الاستخدام: python fix_pdf.py 477   أو   python fix_pdf.py all")

    db = next(get_db())
    if sys.argv[1] == "all":
        files = db.query(File).order_by(File.id).all()
    else:
        one = db.get(File, int(sys.argv[1]))
        if one is None:
            raise SystemExit("لا يوجد ملف بهذا الرقم.")
        files = [one]

    # يتذكر ما أُنجز، فإذا توقف التشغيل يكمل من حيث توقف
    done = set()
    if DONE_FILE.exists():
        done = {int(x) for x in DONE_FILE.read_text().split() if x.isdigit()}

    failed = []
    for f in files:
        if sys.argv[1] == "all" and f.id in done:
            continue
        try:
            fix_one(f)
            with open(DONE_FILE, "a") as fh:
                fh.write(f"{f.id}\n")
        except Exception as exc:
            failed.append(f.id)
            print(f"فشل id={f.id}: {exc}")
    print(f"\nانتهى. فشل: {len(failed)}", failed if failed else "")
