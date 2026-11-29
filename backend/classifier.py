import difflib
import json
import re
from pathlib import Path

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LETTERS = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
)
_FIXES_FILE = Path(__file__).resolve().parent / "manual_fixes.json"


def normalize(text):
    text = text.lower().translate(_DIGITS).translate(_LETTERS)
    text = _DIACRITICS.sub("", text)
    text = re.sub(r"[_\-./\\()\[\]،,:;|+]", " ", text)
    # فصل الأرقام الملتصقة بالحروف: الفيزياء2022 -> الفيزياء 2022
    text = re.sub(r"(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def strip_al(word):
    if word.startswith("وال") and len(word) > 4:
        return word[3:]
    if word.startswith("ال") and len(word) > 3:
        return word[2:]
    return word


def tokens(text):
    return [strip_al(w) for w in normalize(text).split()]


def _prep(words):
    return [strip_al(normalize(w)) for w in words]


# أضف هنا أي كلمة جديدة تظهر في أسماء الملفات
SUBJECTS = {
    "فيزياء": ["فيزياء", "فيزيا"],
    "رياضيات": ["رياضيات", "رياضة", "تفاضل", "تكامل"],
    "رياضيات أساسية": [],  # قاعدة خاصة: رياضيات + أساسية
    "كيمياء": ["كيمياء", "كيميا"],
    "أحياء": ["أحياء", "بيولوجي", "بيولوجيا"],
    "العربية": ["عربية", "عربي"],
    "الإنجليزية": ["إنجليزية", "إنجليزي", "english"],
    "هندسية": ["هندسية", "هندسة"],
    "حاسوب": ["حاسوب", "حاسب", "computer"],
    "التربية الإسلامية": ["إسلامية", "إسلامي", "تربية"],
    "دراسات إسلامية": [],  # قاعدة خاصة: دراسات + إسلامية
    "جغرافيا": ["جغرافيا", "جغرافية", "جغرافي"],
    "تاريخ": ["تاريخ"],
}
GENERAL = "عام"
ALL_SUBJECTS = set(SUBJECTS) | {GENERAL}

# الترتيب مهم: الحلول، ثم المذكرات، ثم الامتحانات، ثم الكتب
KIND_WORDS = [
    ("solution", ["حل", "حلول", "حلولات", "إجابة", "إجابات", "أجوبة"]),
    (
        "summary",
        ["مذكرة", "مذكرات", "ملخص", "ملخصات", "مراجعة", "ملزمة", "ملازم",
         "شرح", "بنك", "تمارين", "تدريبات", "ورقة", "أوراق"],
    ),
    (
        "exam",
        ["امتحان", "امتحانات", "اختبار", "اختبارات", "نموذج", "نماذج", "تجريبي"],
    ),
    ("book", ["كتاب", "كتب"]),
]
VALID_KINDS = {"book", "exam", "solution", "summary"}

SUBJECT_KEYS = {label: _prep(keys) for label, keys in SUBJECTS.items()}
KIND_KEYS = [(kind, _prep(keys)) for kind, keys in KIND_WORDS]
BASIC_WORDS = _prep(["أساسية", "أساسي", "أساسيات"])
STUDIES_WORDS = _prep(["دراسات", "دراسة"])


def _match_subject(word, words):
    for label, keys in SUBJECT_KEYS.items():
        if word in keys:
            if label == "رياضيات" and any(w in BASIC_WORDS for w in words):
                return "رياضيات أساسية"
            if label == "التربية الإسلامية" and any(w in STUDIES_WORDS for w in words):
                return "دراسات إسلامية"
            return label
    return None


def _closest_subject(words):
    best, best_score = None, 0.0
    for label, keys in SUBJECT_KEYS.items():
        for key in keys:
            for word in words:
                if len(word) < 4:
                    continue
                score = difflib.SequenceMatcher(None, word, key).ratio()
                if score > best_score:
                    best, best_score = label, score
    return best, best_score


def detect_subject(words):
    for word in words:
        label = _match_subject(word, words)
        if label:
            return label, True
    # خطأ إملائي بسيط: نختار أقرب مادة. وإن لم يوجد شبه واضح: عام
    label, score = _closest_subject(words)
    if label and score >= 0.8:
        return label, False
    return GENERAL, False


def detect_kind(words):
    for kind, keys in KIND_KEYS:
        if any(w in keys for w in words):
            return kind, True
    return "summary", False


def extract_year(text):
    clean = normalize(text)
    years = [int(y) for y in re.findall(r"(?<!\d)(20[0-3]\d)(?!\d)", clean)]
    if years:
        return max(years)
    # اسم مكسور مثل 202.3
    digits = "".join(re.findall(r"\d", clean))
    if len(digits) == 4 and digits.startswith("20"):
        return int(digits)
    return None


def make_title(file_name):
    title = re.sub(r"\.pdf$", "", file_name, flags=re.I).replace("_", " ")
    return re.sub(r"\s+", " ", title).strip()


def _load_fixes():
    try:
        data = json.loads(_FIXES_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        normalize(str(title)): fix
        for title, fix in data.items()
        if isinstance(fix, dict)
    }


def _apply_fixes(info):
    fix = _load_fixes().get(normalize(info["title"]))
    if not fix:
        return info, False
    updated = dict(info)
    if fix.get("subject") in ALL_SUBJECTS:
        updated["subject"] = fix["subject"]
    if fix.get("kind") in VALID_KINDS:
        updated["kind"] = fix["kind"]
    if "year" in fix:
        updated["year"] = fix["year"] if isinstance(fix["year"], int) else None
    if updated["kind"] == "book":
        updated["year"] = None
    return updated, True


def classify_detail(file_name, caption=""):
    """يرجع (التصنيف، قائمة بما يحتاج مراجعة)."""
    text = f"{file_name} {caption}".strip()
    words = tokens(text)
    year = extract_year(text)
    subject, subject_sure = detect_subject(words)
    kind, kind_sure = detect_kind(words)
    if kind == "book":
        year = None

    info = {
        "title": make_title(file_name),
        "subject": subject,
        "kind": kind,
        "year": year,
    }
    info, fixed = _apply_fixes(info)
    if fixed:
        return info, []

    review = []
    if not subject_sure:
        review.append("subject")
    if not kind_sure:
        review.append("kind")
    if info["kind"] != "book" and info["year"] is None:
        review.append("year")
    return info, review


def classify(file_name, caption=""):
    return classify_detail(file_name, caption)[0]