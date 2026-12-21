import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Load the backend's own .env file regardless of the terminal's current directory.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

_IS_PRODUCTION = os.getenv("ENVIRONMENT", "").strip().lower() == "production"
_DEFAULT_DEV_URL = "mysql+pymysql://root:change_me@127.0.0.1:3306/maatram_student_lifecycle?charset=utf8mb4"

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if _IS_PRODUCTION:
    if not DATABASE_URL or "change_me" in DATABASE_URL or "YOUR_MYSQL_PASSWORD" in DATABASE_URL:
        raise RuntimeError("Set a real, non-placeholder DATABASE_URL before running in production.")
    if DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("SQLite is not permitted in production. Configure MySQL in DATABASE_URL.")
elif not DATABASE_URL:
    DATABASE_URL = _DEFAULT_DEV_URL

engine_kwargs = {"pool_pre_ping": True, "pool_recycle": 3600}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs.update({"pool_size": 10, "max_overflow": 20, "pool_timeout": 10})
    connect_args: dict = {"connect_timeout": 5}
    if os.getenv("DB_SSL_CA", "").strip():
        connect_args["ssl"] = {"ca": os.getenv("DB_SSL_CA").strip()}
    engine_kwargs["connect_args"] = connect_args

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
