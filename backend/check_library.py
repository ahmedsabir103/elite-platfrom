import json
from collections import Counter, defaultdict
from pathlib import Path

from classifier import classify_detail, normalize
from database import SessionLocal
from models import File

db = SessionLocal()
files = db.query(File).all()
db.close()

LABELS = {
    "subject": "بدون مادة واضحة",
    "kind": "بدون نوع واضح (صُنّفت مذكرة)",
    "year": "امتحان أو حل بدون سنة",
}
problems = {key: [] for key in LABELS}
mismatch = []
template = {}
by_title = defaultdict(list)

for f in files:
    info, review = classify_detail(f.title)
    line = f"{f.title}  <-  {f.subject} | {f.kind} | {f.year or '-'}"
    for reason in review:
        problems[reason].append(line)
    if review:
        template[f.title] = {"subject": f.subject, "kind": f.kind, "year": f.year}
    if (info["subject"], info["kind"], info["year"]) != (f.subject, f.kind, f.year):
        mismatch.append(
            f"{line}   [الحالي: {info['subject']} | {info['kind']} | {info['year'] or '-'}]"
        )
    by_title[normalize(f.title)].append(f.title)

duplicates = [titles for titles in by_title.values() if len(titles) > 1]

cache = Path(__file__).resolve().parent / "cache"
cache.mkdir(exist_ok=True)
out = cache / "check_report.txt"

with open(out, "w", encoding="utf-8") as fh:
    fh.write(f"total: {len(files)}\n")
    fh.write(f"by kind: {dict(Counter(f.kind for f in files))}\n")
    fh.write(f"by subject: {dict(Counter(f.subject for f in files))}\n\n")
    for key, label in LABELS.items():
        fh.write(f"== {label} ({len(problems[key])}) ==\n")
        fh.write("\n".join(problems[key]) + "\n\n")
    fh.write(f"== تصنيف مخزَّن يخالف الحالي، شغّل reclassify ({len(mismatch)}) ==\n")
    fh.write("\n".join(mismatch) + "\n\n")
    fh.write(f"== أسماء مكررة ({len(duplicates)}) ==\n")
    fh.write("\n".join(" | ".join(titles) for titles in duplicates) + "\n")

with open(cache / "fixes_template.json", "w", encoding="utf-8") as fh:
    json.dump(template, fh, ensure_ascii=False, indent=2)

print(
    "files:", len(files),
    "| review:", {k: len(v) for k, v in problems.items()},
    "| mismatch:", len(mismatch),
    "| duplicates:", len(duplicates),
)
print("report:", out)