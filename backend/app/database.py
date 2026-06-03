import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Load backend/.env (if present) so EODHD_API_KEY / DSE_DATA_SOURCE etc. are
# available to every module without having to export them each run. This module
# is imported by main.py and scraper.py, so the env is ready before either reads it.
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # python-dotenv optional; fall back to real environment vars
    pass

DATABASE_URL = "sqlite:///./dse_platform.db"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
