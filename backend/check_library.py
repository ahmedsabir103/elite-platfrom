from collections import Counter
from pathlib import Path

from classifier import classify_detail
from database import SessionLocal
from models import File

db = SessionLocal()
files = db.query(File).all()
db.close()

LABELS = {
    "subject": "بدون مادة واضحة",
    "kind": "بدون نوع واضح (صُنّفت مذكرة)",
    "year": "بدون سنة",
}
problems = {key: [] for key in LABELS}
for f in files:
    _, review = classify_detail(f.title)
    for reason in review:
        problems[reason].append(f"{f.title}  <-  {f.subject} | {f.kind} | {f.year or '-'}")

out = Path(__file__).resolve().parent / "cache" / "check_report.txt"
out.parent.mkdir(exist_ok=True)
with open(out, "w", encoding="utf-8") as fh:
    fh.write(f"total: {len(files)}\n")
    fh.write(f"by kind: {dict(Counter(f.kind for f in files))}\n")
    fh.write(f"by subject: {dict(Counter(f.subject for f in files))}\n\n")
    for key, label in LABELS.items():
        fh.write(f"== {label} ({len(problems[key])}) ==\n")
        fh.write("\n".join(problems[key]) + "\n\n")

print("files:", len(files), "|", {k: len(v) for k, v in problems.items()})
print("report:", out)