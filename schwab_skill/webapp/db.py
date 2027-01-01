from __future__ import annotations

import json
import math
import os
import socket
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = BASE_DIR / "webapp.db"


def _json_safe(value: Any) -> Any:
    """Recursively replace non-finite floats (NaN/Infinity) with None.

    Postgres ``json``/``jsonb`` rejects NaN/Infinity tokens with
    ``invalid input syntax for type json``. A single such value anywhere in a
    payload (e.g. an indicator that came back NaN in a scan result) poisons the
    whole transaction, which then rolls back unrelated writes flushed in the
    same session — including refreshed Schwab token persistence. Sanitizing at
    the serialization boundary keeps every JSON/JSONB column write valid.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def _json_serializer(value: Any) -> str:
    """Engine-wide JSON serializer for all JSON/JSONB columns (NaN/Inf-safe)."""
    return json.dumps(_json_safe(value), default=_json_default)


def _strip_invalid_host_brackets(url: str) -> str:
    """Unwrap [host] when brackets wrap a normal hostname instead of IPv6."""
    try:
        urlparse(url)
    except ValueError:
        if "[" not in url:
            return url
        scheme, sep, tail = url.partition("://")
        if not sep:
            return url
        authority = tail
        suffix = ""
        for marker in ("/", "?", "#"):
            idx = authority.find(marker)
            if idx != -1:
                authority, suffix = authority[:idx], authority[idx:]
                break
        userinfo = ""
        host_port = authority
        if "@" in authority:
            userinfo, _, host_port = authority.rpartition("@")
        if not host_port.startswith("[") or "]" not in host_port:
            return url
        host, sep, host_suffix = host_port[1:].partition("]")
        if not sep:
            return url
        if ":" in host:
            return url
        auth = f"{userinfo}@" if userinfo else ""
        return f"{scheme}://{auth}{host}{host_suffix}{suffix}"
    except Exception:
        return url
    return url
def _reject_http_database_url(url: str) -> None:
    """
    SQLAlchemy treats the URL scheme as a dialect name. If DATABASE_URL is mistakenly set to
    a Supabase REST URL (https://...supabase.co) or any https:// URL, you get:
    NoSuchModuleError: Can't load plugin: sqlalchemy.dialects:https
    """
    u = (url or "").strip()
    if u.startswith(("http://", "https://")):
        raise RuntimeError(
            "DATABASE_URL must be a SQLAlchemy database URI (e.g. postgresql+psycopg2://... or "
            "sqlite:///...), not an HTTP(S) API URL. On Supabase use Settings, Database, "
            "Connection string (URI) or the pooler URI; on Render use your Postgres service "
            "Internal or External Database URL. SUPABASE_URL (https://...) belongs in SUPABASE_URL, "
            "not DATABASE_URL."
        )
def _normalize_database_url(url: str) -> str:
    """Render/Heroku often use postgres://; SQLAlchemy 2 + psycopg2 expect postgresql+psycopg2://."""
    u = _strip_invalid_host_brackets(url.strip())
    if u.startswith("sqlite"):
        return u
    if u.startswith("postgres://"):
        return "postgresql+psycopg2://" + u[len("postgres://") :]
    if u.startswith("postgresql://") and not u.split("://", 1)[0].endswith("psycopg2"):
        return "postgresql+psycopg2://" + u[len("postgresql://") :]
    if u.startswith(("http://", "https://")):
        # Some hosts copy/paste or rewrite DSNs with an http(s) scheme. If the
        # value otherwise looks like a Postgres DSN, coerce it safely.
        try:
            parsed = urlparse(u)
            has_db_name = bool(parsed.path and parsed.path != "/")
            if parsed.username and parsed.hostname and has_db_name:
                return urlunparse(
                    (
                        "postgresql+psycopg2",
                        parsed.netloc,
                        parsed.path,
                        parsed.params,
                        parsed.query,
                        parsed.fragment,
                    )
                )
        except Exception:
            return u
    return u


def _validate_database_url(url: str) -> str:
    sanitized_url = _strip_invalid_host_brackets(url)
    scheme = sanitized_url.split("://", 1)[0].strip().lower() if "://" in sanitized_url else ""
    if scheme.startswith("sqlite") or scheme.startswith("postgresql"):
        return sanitized_url
    if scheme in {"http", "https"}:
        raise ValueError(
            "Invalid DATABASE_URL: got an http(s) URL. Use a Postgres DSN "
            "(postgres:// or postgresql://), or Render's database "
            "connectionString env binding."
        )
    return sanitized_url


def _maybe_require_ssl_for_render(url: str) -> str:
    """Render Postgres often needs sslmode=require; missing it causes OperationalError (sqlalche.me/e/20/e3q8)."""
    if not url.startswith("postgresql"):
        return url
    flag = (os.getenv("DATABASE_SSLMODE") or "").strip().lower()
    if flag in ("disable", "0", "false", "off", "no"):
        return url
    if "sslmode=" in url:
        return url
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
    except Exception:
        return url
    if not host.endswith(".render.com"):
        return url
    q = list(parse_qsl(parsed.query, keep_blank_values=True))
    if not any(k == "sslmode" for k, _ in q):
        q.append(("sslmode", "require"))
    new_query = urlencode(q)
    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


def _maybe_force_ipv4_for_supabase(url: str) -> str:
    """Set libpq hostaddr to IPv4 for Supabase hosts in IPv6-limited networks."""
    if not url.startswith("postgresql"):
        return url
    flag = (os.getenv("DATABASE_FORCE_IPV4") or "1").strip().lower()
    if flag in ("disable", "0", "false", "off", "no"):
        return url
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
    except Exception:
        return url
    if not host.endswith(".supabase.co"):
        return url
    q = list(parse_qsl(parsed.query, keep_blank_values=True))
    if any(k == "hostaddr" and v.strip() for k, v in q):
        return url
    try:
        ipv4_addrs = {
            info[4][0]
            for info in socket.getaddrinfo(host, parsed.port or 5432, socket.AF_INET, socket.SOCK_STREAM)
            if info and info[4]
        }
    except OSError:
        return url
    if not ipv4_addrs:
        return url
    q.append(("hostaddr", str(sorted(ipv4_addrs)[0])))
    new_query = urlencode(q)
    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            new_query,
            parsed.fragment,
        )
    )


_raw_db_url = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}")
DATABASE_URL = _validate_database_url(
    _maybe_force_ipv4_for_supabase(_maybe_require_ssl_for_render(_normalize_database_url(_raw_db_url)))
)
_reject_http_database_url(DATABASE_URL)


def configure_sqlite_connection(dbapi_conn: Any) -> None:
    """Let a long read share the file with the rest of the local dashboard.

    The backtest hub loads many stored results. Without WAL that read holds
    the database and every other panel waits until it finishes. File-backed
    connections use WAL; ``:memory:`` databases keep the default journal.
    """
    cursor = dbapi_conn.cursor()
    try:
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA database_list")
        file_backed = any(len(row) >= 3 and row[2] for row in cursor.fetchall())
        if file_backed:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()


def _sqlite_file_database(url: str) -> bool:
    """True for a file-backed SQLite URL, false for the default memory database."""
    if not url.startswith("sqlite"):
        return False
    tail = url.split("://", 1)[-1]
    return bool(tail) and ":memory:" not in tail


def _sqlite_disk_io_is_disconnect(context: Any) -> None:
    """Drop a SQLite connection after a disk I/O error instead of reusing it.

    SQLAlchemy does not treat ``disk I/O error`` as a disconnect, so a pooled
    connection that has already failed is handed out again and every later
    read fails the same way. Marking it as a disconnect invalidates that
    connection. File databases also use ``NullPool`` so a connection is never
    shared across the dashboard's worker threads.
    """
    original = getattr(context, "original_exception", None)
    if original is not None and "disk i/o error" in str(original).lower():
        context.is_disconnect = True


engine_kwargs: dict[str, object] = {}
if _sqlite_file_database(DATABASE_URL):
    # QueuePool shares pysqlite connections across FastAPI worker threads.
    # On this process that sharing left the pool returning dead connections
    # (sqlite3 disk I/O error) while a new process could still read the file.
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    engine_kwargs["poolclass"] = NullPool
elif DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
else:
    engine_kwargs.update(
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
        pool_pre_ping=True,
        pool_timeout=int(os.getenv("DB_POOL_TIMEOUT", "30")),
    )

engine = create_engine(DATABASE_URL, json_serializer=_json_serializer, **engine_kwargs)
if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _on_sqlite_connect(dbapi_conn: Any, _connection_record: Any) -> None:
        configure_sqlite_connection(dbapi_conn)

    @event.listens_for(engine, "handle_error")
    def _on_sqlite_error(context: Any) -> None:
        _sqlite_disk_io_is_disconnect(context)


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency: yield a SessionLocal and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

