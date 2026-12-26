"""Local SQLite session for TradingBot OS. No DATABASE_URL or Supabase required."""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from webapp.db import DEFAULT_SQLITE_PATH, configure_sqlite_connection
from webapp.models import Base


def os_sqlite_path() -> Path:
    override = (os.getenv("OS_SQLITE_PATH") or "").strip()
    if override:
        return Path(override)
    return Path(DEFAULT_SQLITE_PATH)


def os_database_url() -> str:
    """SQLite by default. Set OS_USE_DATABASE_URL=1 only if you later want DATABASE_URL."""
    flag = (os.getenv("OS_USE_DATABASE_URL") or "").strip().lower()
    if flag in {"1", "true", "yes", "on"}:
        from webapp.db import DATABASE_URL

        return DATABASE_URL
    return f"sqlite:///{os_sqlite_path().as_posix()}"


def make_os_engine():
    url = os_database_url()
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:  # type: ignore[no-untyped-def]
            configure_sqlite_connection(dbapi_conn)

    return engine


ENGINE = make_os_engine()
SessionLocal = sessionmaker(bind=ENGINE, autoflush=False, autocommit=False)


def ensure_os_schema() -> None:
    Base.metadata.create_all(bind=ENGINE)


def get_os_db():
    ensure_os_schema()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
