import difflib
import re

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u0640]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"})


def normalize(text):
    text = text.lower().translate(_DIGITS).translate(_LETTERS)
    text = _DIACRITICS.sub("", text)
    text = re.sub(r"[_\-.()\[\]]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def strip_al(word):
    return word[2:] if word.startswith("ال") and len(word) > 3 else word


def tokens(text):
    return [strip_al(w) for w in normalize(text).split()]


def _prep(words):
    return [strip_al(normalize(w)) for w in words]


# أضف هنا أي كلمة جديدة تظهر في أسماء الملفات
SUBJECTS = {
    "فيزياء": ["فيزياء"],
    "رياضيات": ["رياضيات", "رياضة", "تفاضل", "تكامل"],
    "كيمياء": ["كيمياء"],
    "أحياء": ["أحياء"],
    "العربية": ["عربية", "عربي"],
    "الإنجليزية": ["إنجليزية", "إنجليزي", "english"],
    "هندسية": ["هندسية"],
    "حاسوب": ["حاسوب", "حاسب", "computer"],
    "التربية الإسلامية": ["إسلامية", "إسلامي"],
    "المجال الأدبي": ["أدبي", "أدبية"],
}

# الترتيب مهم: الحلول قبل الامتحانات لأن اسمها غالبًا "حلول امتحان ..."
KINDS = [
    ("solution", ["حل", "حلول", "إجابة", "إجابات", "حلولات"]),
    ("summary", ["مذكرة", "مذكرات", "ملخص", "ملخصات", "مراجعة", "ملزمة"]),
    ("exam", ["امتحان", "امتحانات", "اختبار", "اختبارات", "نموذج"]),
    ("book", ["كتاب", "كتب", "منهج"]),
]

SUBJECT_KEYS = {label: _prep(keys) for label, keys in SUBJECTS.items()}
KIND_KEYS = [(kind, _prep(keys)) for kind, keys in KINDS]


def detect_subject(words):
    for label, keys in SUBJECT_KEYS.items():
        if any(w in keys for w in words):
            return label
    # لا تطابق واضح: نختار أقرب مادة
    best, best_score = "المجال الأدبي", 0.0
    for label, keys in SUBJECT_KEYS.items():
        for key in keys:
            for w in words:
                score = difflib.SequenceMatcher(None, w, key).ratio()
                if score > best_score:
                    best, best_score = label, score
    return best


def extract_year(text):
    clean = normalize(text)
    m = re.search(r"(?<!\d)(20\d{2})(?!\d)", clean)
    if m:
        return int(m.group(1))
    # اسم مكسور مثل 202.3 : نجمع الأرقام
    digits = "".join(re.findall(r"\d", clean))
    if len(digits) == 4 and digits.startswith("20"):
        return int(digits)
    return None


def detect_kind(words, year):
    for kind, keys in KIND_KEYS:
        if any(w in keys for w in words):
            return kind
    # لا كلمة واضحة: السنة تعني غالبًا امتحان، وغيرها كتاب
    return "exam" if year else "book"


def classify(file_name, caption=""):
    text = f"{file_name} {caption}".strip()
    words = tokens(text)
    year = extract_year(text)
    kind = detect_kind(words, year)
    subject = detect_subject(words)
    if kind == "book":
        year = None

    title = re.sub(r"\.pdf$", "", file_name, flags=re.I).replace("_", " ").strip()
    return {"title": title, "subject": subject, "kind": kind, "year": year}