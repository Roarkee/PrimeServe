import os
from pathlib import Path
from typing import Annotated, Generator
from dotenv import load_dotenv
from fastapi import Depends
from sqlmodel import Session, create_engine

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")
load_dotenv()

db_url = (
    os.getenv("LOCAL_DATABASE_URL")
    or os.getenv("DATABASE_URL")
    or os.getenv("DB_URL")
)

if not db_url:
    raise RuntimeError(
        "Database URL is not configured. Please set LOCAL_DATABASE_URL, DATABASE_URL, or DB_URL in the environment."
    )

engine = create_engine(
    url=db_url,
    pool_size=5,
    max_overflow=5,
    pool_timeout=30,
    pool_pre_ping=True,
)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
