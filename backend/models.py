from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300), index=True)
    subject: Mapped[str] = mapped_column(String(60), index=True)
    # النوع: book أو exam أو solution أو summary
    kind: Mapped[str] = mapped_column(String(20), index=True)
    # السنة للامتحانات والحلول والمذكرات فقط، وتبقى فارغة للكتب
    year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    # معرّفات الملف في تيليجرام، ولا نعرضها للزوار
    telegram_file_id: Mapped[str] = mapped_column(String(300))
    telegram_unique_id: Mapped[str] = mapped_column(String(100), unique=True)
    # اسم الملف إن كان محفوظًا في مجلد library على الخادم (للملفات الكبيرة)
    local_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # الملف المخفي لا يظهر للطلاب
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # المعرّف الثابت للحساب عند جوجل
    google_sub: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str] = mapped_column(String(320))
    name: Mapped[str] = mapped_column(String(200), default="")
    # تبقى فارغة لحسابات جوجل
    password_hash: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_login_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())