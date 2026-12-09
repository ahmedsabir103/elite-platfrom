"""تجربة ضغط ملف PDF واحد برقمه، بدون تغيير الأصل ولا رفع أي شيء.
الاستخدام:  python compress_test.py 477
النتيجة تُحفظ في مجلد compressed باسم رقم الملف.
يحتاج:  pip install -U pymupdf"""
import sys
from pathlib import Path

import fitz  # PyMuPDF
from dotenv import load_dotenv

load_dotenv()

from database import get_db
from models import File
from telegram_files import get_pdf_path

BASE = Path(__file__).resolve().parent
LIBRARY = BASE / "library"
OUT_DIR = BASE / "compressed"
OUT_DIR.mkdir(exist_ok=True)

# الصور الأعلى من 150 نقطة في البوصة تُصغَّر إلى 130، بجودة JPEG متوسطة
DPI_THRESHOLD = 150
DPI_TARGET = 130
QUALITY = 55


def mb(path):
    return Path(path).stat().st_size / 1024 / 1024


def compress(src, dst):
    doc = fitz.open(str(src))
    if not hasattr(doc, "rewrite_images"):
        raise SystemExit("نسخة PyMuPDF قديمة. نفّذ: pip install -U pymupdf")
    doc.rewrite_images(
        dpi_threshold=DPI_THRESHOLD, dpi_target=DPI_TARGET, quality=QUALITY
    )
    doc.save(str(dst), garbage=4, deflate=True, clean=True)
    doc.close()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        raise SystemExit("الاستخدام: python compress_test.py 477")

    file_id = int(sys.argv[1])
    f = next(get_db()).get(File, file_id)
    if f is None:
        raise SystemExit("لا يوجد ملف بهذا الرقم.")

    if f.local_name:
        src = LIBRARY / Path(f.local_name).name
    else:
        src = get_pdf_path(f.id, f.telegram_file_id)
    dst = OUT_DIR / f"{file_id}.pdf"

    print(f"الملف: {f.title}")
    print(f"قبل الضغط: {mb(src):.1f} MB")
    compress(src, dst)
    print(f"بعد الضغط: {mb(dst):.1f} MB")
    print(f"افتح هذا الملف وتأكد من الجودة: {dst}")
