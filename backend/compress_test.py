"""تجربة ضغط ملف PDF واحد برقمه، بدون تغيير الأصل ولا رفع أي شيء.
الاستخدام:
    python compress_test.py 477              (الإعداد الافتراضي: 1600 بكسل، جودة 55)
    python compress_test.py 477 1200 45      (أطول ضلع للصورة، ثم الجودة)
النتيجة تُحفظ في مجلد compressed باسم يتضمن الإعداد.
يحتاج:  pip install -U pypdf pillow"""
import sys
from pathlib import Path

from dotenv import load_dotenv
from pypdf import PdfReader, PdfWriter

load_dotenv()

from database import get_db
from models import File
from telegram_files import get_pdf_path

BASE = Path(__file__).resolve().parent
LIBRARY = BASE / "library"
OUT_DIR = BASE / "compressed"
OUT_DIR.mkdir(exist_ok=True)


def mb(path):
    return Path(path).stat().st_size / 1024 / 1024


def compress(src, dst, max_side, quality):
    reader = PdfReader(str(src))
    writer = PdfWriter(clone_from=reader)

    changed, skipped = 0, 0
    total_pages = len(writer.pages)
    for number, page in enumerate(writer.pages, 1):
        for img in page.images:
            try:
                pil = img.image
                width, height = pil.size
                longest = max(width, height)
                if longest > max_side:
                    scale = max_side / longest
                    pil = pil.resize(
                        (max(1, int(width * scale)), max(1, int(height * scale)))
                    )
                if pil.mode not in ("RGB", "L"):
                    pil = pil.convert("RGB")
                img.replace(pil, quality=quality)
                changed += 1
            except Exception:
                skipped += 1
        if number % 40 == 0:
            print(f"  صفحة {number} من {total_pages}")

    # خطوة اختيارية لإزالة المكرر، وأسماء خياراتها تغيّرت بين نسخ pypdf
    for options in (
        {"remove_duplicates": True, "remove_unreferenced": True},
        {"remove_identicals": True, "remove_orphans": True},
    ):
        try:
            writer.compress_identical_objects(**options)
            break
        except Exception:
            continue

    with open(dst, "wb") as out:
        writer.write(out)
    print(f"صور مُصغَّرة: {changed} | تُركت كما هي: {skipped}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or not all(a.isdigit() for a in args) or len(args) not in (1, 3):
        raise SystemExit("الاستخدام: python compress_test.py 477 [1200 45]")

    file_id = int(args[0])
    max_side = int(args[1]) if len(args) == 3 else 1600
    quality = int(args[2]) if len(args) == 3 else 55

    f = next(get_db()).get(File, file_id)
    if f is None:
        raise SystemExit("لا يوجد ملف بهذا الرقم.")

    if f.local_name:
        src = LIBRARY / Path(f.local_name).name
    else:
        src = get_pdf_path(f.id, f.telegram_file_id)
    dst = OUT_DIR / f"{file_id}_{max_side}_{quality}.pdf"

    print(f"الملف: {f.title}")
    print(f"الإعداد: أطول ضلع {max_side} بكسل، جودة {quality}")
    print(f"قبل الضغط: {mb(src):.1f} MB")
    compress(src, dst, max_side, quality)
    print(f"بعد الضغط: {mb(dst):.1f} MB")
    print(f"افتح هذا الملف وتأكد من الجودة: {dst}")
