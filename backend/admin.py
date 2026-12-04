from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import require_admin
from database import get_db
from models import File, User

router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])


class FileEdit(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    subject: str = Field(min_length=1, max_length=60)
    kind: Literal["book", "exam", "solution", "summary"]
    year: int | None = Field(default=None, ge=1950, le=2100)


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    return {"users": db.query(User).count(), "files": db.query(File).count()}


@router.put("/files/{file_id}")
def edit_file(file_id: int, body: FileEdit, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    f.title = body.title.strip()
    f.subject = body.subject.strip()
    f.kind = body.kind
    # الكتب والمذكرات بلا سنة
    f.year = None if body.kind in ("book", "summary") else body.year
    db.commit()
    return {"ok": True}


class Visibility(BaseModel):
    hidden: bool


@router.get("/hidden")
def hidden_files(db: Session = Depends(get_db)):
    files = db.query(File).filter(File.hidden == True).order_by(File.id.desc()).all()
    return [
        {"id": f.id, "title": f.title, "subject": f.subject, "kind": f.kind, "year": f.year}
        for f in files
    ]


@router.put("/files/{file_id}/hidden")
def set_hidden(file_id: int, body: Visibility, db: Session = Depends(get_db)):
    f = db.get(File, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    f.hidden = body.hidden
    db.commit()
    return {"ok": True}
