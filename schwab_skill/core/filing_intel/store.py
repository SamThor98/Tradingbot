"""SQLAlchemy persistence for Filing Intelligence."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from webapp.models import (
    Base,
    FiCompany,
    FiEvent,
    FiFiling,
    FiSection,
    FiSectionDiff,
    FiWatchlist,
)

BENCH = ("NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM")
WATCH = ("ATEX", "NPK", "COLM", "UFPI", "BOOT")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_filing_columns(engine) -> None:
    """Add processed_at / processing_version on existing SQLite filing tables."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    if "fi_filings" not in insp.get_table_names():
        return
    cols = {col["name"] for col in insp.get_columns("fi_filings")}
    statements = []
    if "processed_at" not in cols:
        statements.append("ALTER TABLE fi_filings ADD COLUMN processed_at DATETIME")
    if "processing_version" not in cols:
        statements.append("ALTER TABLE fi_filings ADD COLUMN processing_version VARCHAR(16)")
    if not statements:
        return
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def make_session(db_url: str) -> Session:
    engine = create_engine(db_url, future=True)
    Base.metadata.create_all(bind=engine)
    _ensure_filing_columns(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return factory()


def seed_watchlist(session: Session) -> None:
    existing = {row.ticker for row in session.scalars(select(FiWatchlist)).all()}
    now = utcnow()
    for ticker in BENCH:
        if ticker not in existing:
            session.add(FiWatchlist(ticker=ticker, role="bench", added_at=now, note="ready-bench seed"))
    for ticker in WATCH:
        if ticker not in existing:
            session.add(FiWatchlist(ticker=ticker, role="watch", added_at=now, note="base-watch seed"))
    session.commit()


def upsert_company(session: Session, payload: dict[str, Any]) -> FiCompany:
    cik = str(payload["cik"]).zfill(10)
    row = session.get(FiCompany, cik)
    if row is None:
        row = FiCompany(cik=cik, ticker=str(payload.get("ticker") or "").upper())
        session.add(row)
    for key in (
        "ticker",
        "name",
        "sic",
        "in_universe",
        "universe_reason",
        "bench_role",
        "last_seen_accession",
        "last_seen_accepted_at",
        "facts_refreshed_at",
    ):
        if key in payload and payload[key] is not None:
            setattr(row, key, payload[key])
    row.updated_at = utcnow()
    return row


def upsert_filing(session: Session, payload: dict[str, Any]) -> tuple[FiFiling, bool]:
    accession = str(payload["accession"])
    row = session.get(FiFiling, accession)
    created = row is None
    if row is None:
        row = FiFiling(accession=accession, cik=str(payload["cik"]).zfill(10), ticker=str(payload["ticker"]).upper())
        session.add(row)
    previous_sha = row.text_sha256
    for key in (
        "cik",
        "ticker",
        "form",
        "items",
        "filing_date",
        "accepted_at",
        "report_date",
        "primary_document",
        "filing_url",
        "text_path",
        "text_sha256",
        "fetched_at",
        "parse_status",
        "processed_at",
        "processing_version",
    ):
        if key in payload:
            setattr(row, key, payload[key])
    new_sha = payload.get("text_sha256")
    if new_sha and previous_sha and new_sha != previous_sha:
        row.processed_at = None
        row.processing_version = None
    return row, created


def upsert_event(session: Session, payload: dict[str, Any]) -> FiEvent:
    key = str(payload["event_key"])
    row = session.scalar(select(FiEvent).where(FiEvent.event_key == key))
    if row is None:
        row = FiEvent(event_key=key)
        session.add(row)
    for field, value in payload.items():
        if field == "id":
            continue
        setattr(row, field, value)
    if row.created_at is None:
        row.created_at = utcnow()
    return row


def upsert_section(session: Session, payload: dict[str, Any]) -> FiSection:
    row = session.scalar(
        select(FiSection).where(
            FiSection.accession == payload["accession"],
            FiSection.section_key == payload["section_key"],
        )
    )
    if row is None:
        row = FiSection(accession=payload["accession"], section_key=payload["section_key"])
        session.add(row)
    for field, value in payload.items():
        setattr(row, field, value)
    return row


def upsert_diff(session: Session, payload: dict[str, Any]) -> FiSectionDiff:
    row = session.scalar(
        select(FiSectionDiff).where(
            FiSectionDiff.accession == payload["accession"],
            FiSectionDiff.prior_accession == payload["prior_accession"],
            FiSectionDiff.section_key == payload["section_key"],
        )
    )
    if row is None:
        row = FiSectionDiff(
            accession=payload["accession"],
            prior_accession=payload["prior_accession"],
            section_key=payload["section_key"],
        )
        session.add(row)
    for field, value in payload.items():
        setattr(row, field, value)
    return row


def model_to_dict(row: Any, fields: Iterable[str] | None = None) -> dict[str, Any]:
    mapper = row.__table__.columns
    names = list(fields) if fields is not None else [col.name for col in mapper]
    out: dict[str, Any] = {}
    for name in names:
        value = getattr(row, name)
        if isinstance(value, datetime):
            out[name] = value.isoformat()
        else:
            out[name] = value
    return out


def watchlist_roles(session: Session) -> dict[str, str]:
    return {row.ticker: row.role for row in session.scalars(select(FiWatchlist)).all()}
