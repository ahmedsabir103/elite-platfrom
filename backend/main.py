from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import File
from telegram_files import TelegramError, get_pdf_path

# ينشئ الجداول إن لم تكن موجودة
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Elite Platform")

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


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


@app.get("/api/files/{file_id}")
def file_details(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    return {
        "id": f.id,
        "title": f.title,
        "subject": f.subject,
        "kind": f.kind,
        "year": f.year,
    }


@app.get("/api/files/{file_id}/pdf")
def file_pdf(file_id: int, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    try:
        path = get_pdf_path(f.id, f.telegram_file_id)
    except TelegramError:
        raise HTTPException(status_code=502, detail="تعذّر تحميل الملف الآن")
    return FileResponse(
        path, media_type="application/pdf", headers={"Content-Disposition": "inline"}
    )


# يجب أن يبقى هذا السطر في آخر الملف، بعد كل عناوين /api
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")