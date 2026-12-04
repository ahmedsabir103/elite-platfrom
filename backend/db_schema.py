from sqlalchemy import inspect, text

from database import Base, engine


def ensure_schema():
    Base.metadata.create_all(bind=engine)
    columns = [c["name"] for c in inspect(engine).get_columns("files")]
    if "local_name" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE files ADD COLUMN local_name VARCHAR(300)"))
    if "hidden" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE files ADD COLUMN hidden BOOLEAN NOT NULL DEFAULT FALSE"))