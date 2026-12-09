"""Database engine, sessions and the base class for tables."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

# Supabase: use the session pooler (port 5432). Its client limit is small and shared by the
# API, the worker and every laptop, so each process keeps a small pool. prepare_threshold=None
# turns off psycopg's prepared statements, which Supabase's transaction pooler (6543) breaks.
engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,
    pool_size=3,
    max_overflow=2,
    connect_args={"prepare_threshold": None},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all tables.

    Every table has an `org_id` column and every query filters on it, using the
    org from the server session (AGENTS.md rule 1).
    """


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]
