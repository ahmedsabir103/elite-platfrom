import difflib
import json
import re
import unicodedata
from pathlib import Path

_BASE = Path(__file__).resolve().parent
_FIXES_FILE = _BASE / "manual_fixes.json"
_EXTRA_FILE = _BASE / "rules_extra.json"

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_INVISIBLE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad]")
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_LATIN = re.compile(r"[A-Za-z]{3,}")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LETTERS = str.maketrans(
    {
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي", "ی": "ي", "ې": "ي", "ئ": "ي",
        "ة": "ه", "ہ": "ه", "ھ": "ه",
        "ک": "ك", "ؤ": "و",
    }
)


def clean(text):
    """يوحّد أشكال الحروف (مثل أشكال PDF) ويحذف الرموز المخفية."""
    text = unicodedata.normalize("NFKC", text)
    return _INVISIBLE.sub("", text)


def normalize(text):
    text = clean(text).lower().translate(_DIGITS).translate(_LETTERS)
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


# أضف كلمات جديدة في rules_extra.json بدل تعديل هذا الملف
SUBJECTS = {
    "فيزياء": ["فيزياء", "فيزيا", "فزياء"],
    "رياضيات": [
        "رياضيات", "رياضة", "تفاضل", "تكامل", "نهايات", "دوال",
        "تباديل", "توافيق", "احتمالات", "متجهات", "مصفوفات",
    ],
    "رياضيات أساسية": [],  # قاعدة خاصة: رياضيات + أساسية
    "كيمياء": ["كيمياء", "كيميا"],
    "أحياء": ["أحياء", "بيولوجي", "بيولوجيا"],
    "العربية": ["عربية", "عربي", "نحو", "أدب", "بلاغة", "نصوص", "إملاء"],
    "الإنجليزية": ["إنجليزية", "إنجليزي", "انجليزية", "انجليزي", "english"],
    "هندسية": ["هندسية", "هندسة"],
    "حاسوب": ["حاسوب", "حاسب", "computer"],
    "التربية الإسلامية": [
        "إسلامية", "إسلامي", "تربية", "قرآن", "فقه", "توحيد", "مواريث",
    ],
    "دراسات إسلامية": [],  # قاعدة خاصة: دراسات + إسلامية
    "جغرافيا": ["جغرافيا", "جغرافية", "جغرافي"],
    "تاريخ": ["تاريخ"],
    "الفنون والتصميم": ["فنون", "تصميم"],
}
GENERAL = "عام"

# الترتيب مهم: الحلول، ثم المذكرات، ثم الامتحانات، ثم الكتب
KIND_WORDS = [
    ("solution", ["حل", "حلول", "حلولات", "إجابة", "إجابات", "أجوبة"]),
    ("summary", ["مذكرة", "مذكرات", "ملخص", "ملخصات", "مراجعة", "ملزمة", "ملازم", "شرح"]),
    ("exam", ["امتحان", "امتحانات", "اختبار", "اختبارات", "نموذج", "نماذج", "تجريبي"]),
    ("book", ["كتاب", "كتب"]),
]
VALID_KINDS = {"book", "exam", "solution", "summary"}


def _load_extra():
    try:
        data = json.loads(_EXTRA_FILE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    extra_subjects = data.get("subjects")
    if isinstance(extra_subjects, dict):
        for label, words in extra_subjects.items():
            if isinstance(words, list):
                SUBJECTS.setdefault(str(label), []).extend(str(w) for w in words)
    extra_kinds = data.get("kinds")
    if isinstance(extra_kinds, dict):
        for kind, words in extra_kinds.items():
            if kind in VALID_KINDS and isinstance(words, list):
                for name, kind_list in KIND_WORDS:
                    if name == kind:
                        kind_list.extend(str(w) for w in words)


_load_extra()
ALL_SUBJECTS = set(SUBJECTS) | {GENERAL}
SUBJECT_KEYS = {label: _prep(keys) for label, keys in SUBJECTS.items()}
KIND_KEYS = [(kind, _prep(keys)) for kind, keys in KIND_WORDS]
BASIC_WORDS = _prep(["أساسية", "أساسي", "أساسيات"])
STUDIES_WORDS = _prep(["دراسات", "دراسة"])


def _match_subject(word, words):
    candidates = [word]
    if word.startswith("و") and len(word) > 3:
        candidates.append(word[1:])
    for label, keys in SUBJECT_KEYS.items():
        if any(c in keys for c in candidates):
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
    clean_text = normalize(text)
    years = [int(y) for y in re.findall(r"(?<!\d)(20[0-3]\d)(?!\d)", clean_text)]
    if years:
        return max(years)
    # اسم مكسور مثل 202.3
    digits = "".join(re.findall(r"\d", clean_text))
    if len(digits) == 4 and digits.startswith("20"):
        return int(digits)
    return None


def make_title(file_name):
    title = re.sub(r"\.pdf$", "", clean(file_name), flags=re.I).replace("_", " ")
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
    text = clean(f"{file_name} {caption}".strip())
    words = tokens(text)
    year = extract_year(text)
    subject, subject_sure = detect_subject(words)
    kind, kind_sure = detect_kind(words)

    # عنوان بحروف لاتينية فقط، مثل روايات اللغة الإنجليزية المقررة
    if not _ARABIC.search(text) and _LATIN.search(text):
        if not subject_sure:
            subject, subject_sure = "الإنجليزية", True
        if not kind_sure:
            kind, kind_sure = "book", True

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
    if info["kind"] in ("exam", "solution") and info["year"] is None:
        review.append("year")
    return info, review


def classify(file_name, caption=""):
    return classify_detail(file_name, caption)[0]
    

def parse_query(text):
    """يحلّل نص البحث إلى مادة ونوع وسنة وكلمات متبقية."""
    words = tokens(clean(text))
    subject = kind = year = None
    rest = []
    for word in words:
        if re.fullmatch(r"20[0-3]\d", word):
            year = int(word)
            continue
        if kind is None:
            hit = next((k for k, keys in KIND_KEYS if word in keys), None)
            if hit:
                kind = hit
                continue
        if subject is None:
            label = _match_subject(word, words)
            if label:
                subject = label
                continue
        rest.append(word)
    return {"subject": subject, "kind": kind, "year": year, "rest": rest}