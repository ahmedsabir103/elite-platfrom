from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import File

# ينشئ الجداول إن لم تكن موجودة
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Elite Platform")


@app.get("/")
def home():
    return {"message": "مرحبًا من خادم مبادرة النخبة"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/files")
def list_files(
    subject: str | None = None,
    kind: str | None = None,
    year: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(File)
    if subject:
        query = query.filter(File.subject == subject)
    if kind:
        query = query.filter(File.kind == kind)
    if year:
        query = query.filter(File.year == year)

    files = query.order_by(File.created_at.desc()).all()
    return [
        {
            "id": f.id,
            "title": f.title,
            "subject": f.subject,
            "kind": f.kind,
            "year": f.year,
        }
        for f in files
    ]