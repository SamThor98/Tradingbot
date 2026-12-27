"""SQLite catalyst journal: Took / Passed decisions and local-bar outcomes."""

from __future__ import annotations

import csv
import hashlib
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.local_bars import close_on_or_after, load_local_bars, session_close_after
from core.trading_os.paths import SKILL_DIR
from core.weekly_bars import with_sma
from webapp.models import OsCatalystJournal

DECISIONS = frozenset({"took", "passed"})
PENDING = "Pending"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def csv_candidates(skill_dir: Path | None = None) -> list[Path]:
    root = skill_dir or SKILL_DIR
    paths: list[Path] = []
    configured = (os.getenv("CATALYST_JOURNAL_CSV") or "").strip()
    if configured:
        paths.append(Path(configured))
    paths.extend(
        [
            Path("/workspace/playbook/catalyst_journal.csv"),
            root.parent / "playbook" / "catalyst_journal.csv",
            root / "playbook" / "catalyst_journal.csv",
        ]
    )
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def _clean_ticker(value: Any) -> str:
    ticker = str(value or "").strip().upper()
    if not ticker or len(ticker) > 16:
        raise ValueError("ticker is required")
    return ticker


def _clean_decision(value: Any) -> str:
    decision = str(value or "").strip().lower()
    if decision not in DECISIONS:
        raise ValueError("decision must be took or passed")
    return decision


def _clean_date(value: Any) -> str:
    text = str(value or "").strip()[:10]
    if not text:
        return date.today().isoformat()
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValueError("decision_date must be YYYY-MM-DD") from exc


def _clean_price(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        price = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("entry_price must be a number") from exc
    if price != price or price <= 0:
        raise ValueError("entry_price must be a positive number")
    return price


def _import_key(ticker: str, decision: str, decision_date: str, reason: str, catalyst_type: str) -> str:
    blob = "|".join([ticker, decision, decision_date, catalyst_type, reason])
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _display_return(value: float | None) -> str:
    if value is None:
        return PENDING
    return f"{value * 100:.2f}%"


def row_to_dict(row: OsCatalystJournal) -> dict[str, Any]:
    return {
        "id": row.id,
        "ticker": row.ticker,
        "decision": row.decision,
        "catalyst_type": row.catalyst_type,
        "reason": row.reason,
        "entry_price": row.entry_price,
        "decision_date": row.decision_date,
        "ret_10d": row.ret_10d,
        "ret_30d": row.ret_30d,
        "ret_10d_display": _display_return(row.ret_10d),
        "ret_30d_display": _display_return(row.ret_30d),
        "below_10w_sma_date": row.below_10w_sma_date,
        "below_10w_sma_display": row.below_10w_sma_date or PENDING,
        "scored_at": row.scored_at.isoformat() if row.scored_at else None,
        "source": row.source,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _below_10w_sma_date(frame: Any, decision_date: str) -> str | None:
    weekly = with_sma(frame)
    if weekly is None or weekly.empty or "sma_10w" not in weekly.columns:
        return None
    start = date.fromisoformat(decision_date)
    for stamp, item in weekly.iterrows():
        day = stamp.date() if hasattr(stamp, "date") else None
        if day is None or day < start:
            continue
        sma = item.get("sma_10w")
        close = item.get("close")
        try:
            if sma is None or close is None:
                continue
            if float(sma) != float(sma) or float(close) != float(close):
                continue
            if float(close) < float(sma):
                return day.isoformat()
        except (TypeError, ValueError):
            continue
    return None


def score_row(
    row: OsCatalystJournal,
    *,
    skill_dir: Path | None = None,
    bars: Any = None,
) -> OsCatalystJournal:
    """Fill outcome columns from local bars. Leave null (Pending) when bars are missing."""
    frame = bars if bars is not None else load_local_bars(row.ticker, skill_dir)
    if frame is None:
        return row
    try:
        decision_day = date.fromisoformat(row.decision_date)
    except ValueError:
        return row

    entry = row.entry_price
    if entry is None:
        found = close_on_or_after(frame, decision_day)
        if found is None:
            return row
        entry = found[1]

    ret_10 = session_close_after(frame, decision_day, 10)
    ret_30 = session_close_after(frame, decision_day, 30)
    changed = False
    if ret_10 is not None and entry:
        row.ret_10d = (ret_10 / float(entry)) - 1.0
        changed = True
    if ret_30 is not None and entry:
        row.ret_30d = (ret_30 / float(entry)) - 1.0
        changed = True
    below = _below_10w_sma_date(frame, row.decision_date)
    if below:
        row.below_10w_sma_date = below
        changed = True
    if changed:
        row.scored_at = _utcnow()
        row.updated_at = _utcnow()
    return row


def import_csv_if_present(db: Session, skill_dir: Path | None = None) -> dict[str, Any]:
    imported = 0
    source_path = None
    for path in csv_candidates(skill_dir):
        if not path.is_file():
            continue
        source_path = str(path)
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for raw in reader:
                if not isinstance(raw, dict):
                    continue
                try:
                    ticker = _clean_ticker(raw.get("ticker") or raw.get("symbol"))
                    decision = _clean_decision(raw.get("decision") or raw.get("action"))
                    decision_date = _clean_date(raw.get("decision_date") or raw.get("date"))
                    catalyst_type = str(raw.get("catalyst_type") or raw.get("catalyst") or "").strip()
                    reason = str(raw.get("reason") or raw.get("why") or "").strip()
                    entry_price = _clean_price(raw.get("entry_price") or raw.get("price"))
                except ValueError:
                    continue
                key = _import_key(ticker, decision, decision_date, reason, catalyst_type)
                existing = db.query(OsCatalystJournal).filter(OsCatalystJournal.import_key == key).one_or_none()
                if existing is not None:
                    continue
                row = OsCatalystJournal(
                    id=uuid.uuid4().hex[:16],
                    ticker=ticker,
                    decision=decision,
                    catalyst_type=catalyst_type,
                    reason=reason,
                    entry_price=entry_price,
                    decision_date=decision_date,
                    source="csv",
                    import_key=key,
                )
                db.add(row)
                imported += 1
        db.commit()
        break
    return {"imported": imported, "path": source_path}


def list_journal(db: Session, *, skill_dir: Path | None = None, score: bool = True) -> list[dict[str, Any]]:
    import_csv_if_present(db, skill_dir)
    rows = (
        db.query(OsCatalystJournal)
        .order_by(OsCatalystJournal.decision_date.desc(), OsCatalystJournal.created_at.desc())
        .all()
    )
    out: list[dict[str, Any]] = []
    dirty = False
    for row in rows:
        if score:
            before = (row.ret_10d, row.ret_30d, row.below_10w_sma_date, row.scored_at)
            score_row(row, skill_dir=skill_dir)
            after = (row.ret_10d, row.ret_30d, row.below_10w_sma_date, row.scored_at)
            if after != before:
                dirty = True
        out.append(row_to_dict(row))
    if dirty:
        db.commit()
    return out


def create_entry(db: Session, payload: dict[str, Any], *, skill_dir: Path | None = None) -> dict[str, Any]:
    row = OsCatalystJournal(
        id=uuid.uuid4().hex[:16],
        ticker=_clean_ticker(payload.get("ticker")),
        decision=_clean_decision(payload.get("decision")),
        catalyst_type=str(payload.get("catalyst_type") or "").strip(),
        reason=str(payload.get("reason") or "").strip(),
        entry_price=_clean_price(payload.get("entry_price")),
        decision_date=_clean_date(payload.get("decision_date")),
        source="dashboard",
    )
    if not row.reason:
        raise ValueError("reason is required")
    score_row(row, skill_dir=skill_dir)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row_to_dict(row)


def patch_entry(
    db: Session,
    entry_id: str,
    payload: dict[str, Any],
    *,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    row = db.get(OsCatalystJournal, entry_id)
    if row is None:
        raise KeyError(entry_id)
    if "ticker" in payload:
        row.ticker = _clean_ticker(payload.get("ticker"))
    if "decision" in payload:
        row.decision = _clean_decision(payload.get("decision"))
    if "catalyst_type" in payload:
        row.catalyst_type = str(payload.get("catalyst_type") or "").strip()
    if "reason" in payload:
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise ValueError("reason is required")
        row.reason = reason
    if "entry_price" in payload:
        row.entry_price = _clean_price(payload.get("entry_price"))
    if "decision_date" in payload:
        row.decision_date = _clean_date(payload.get("decision_date"))
    row.ret_10d = None
    row.ret_30d = None
    row.below_10w_sma_date = None
    row.scored_at = None
    score_row(row, skill_dir=skill_dir)
    row.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    return row_to_dict(row)
