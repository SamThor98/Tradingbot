"""Process stored filings into sections, diffs, 8-K, Form 4, and dilution events."""

from __future__ import annotations

import logging
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import case, func, insert, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.point_in_time import market_today
from webapp.models import FiEvent, FiFiling, FiInsiderTrade, FiLlmCache, FiSectionDiff, FiWatchlist

from .diff import diff_sections
from .dilution import detect_dilution
from .eightk import classify_8k
from .form4 import parse_form4
from .llm import (
    CHANGE_PROMPT_VERSION,
    coerce_amount,
    coerce_severity,
    complete_json,
    deterministic_change_summary,
    reset_run_stats,
    run_stats,
)
from .sections import extract_sections
from .settings import NEW_YORK, cache_root, event_key, sha256_text
from .store import BENCH, WATCH, model_to_dict, upsert_diff, upsert_event, upsert_section, utcnow

LOG = logging.getLogger(__name__)

PROCESSING_VERSION = "2"
EVENT_LOOKBACK_DAYS = 1095
_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
UTC = timezone.utc
MAX_SUMMARY_RETRY_ATTEMPTS = 3
RETRY_LIMIT = 100
MAX_CONSECUTIVE_UNREACHABLE = 3
_RETRY_KIND = "summary_retry"
_RETRY_LEASE = timedelta(minutes=30)

CHANGE_SYSTEM = (
    "Classify material filing changes. Return compact JSON only with keys changes (list) and "
    "section_summary (string). Each change needs change_type, direction, severity, "
    "summary, and evidence copied verbatim from the supplied passages. "
    "Use at most 4 changes and keep each evidence quote under 240 characters."
)
# Dec 31 retries failed invalid_json on MDA/legal/liquidity diffs whose first
# 12+12 passages were 5k-25k characters. Keep the live prompt inside a budget
# that a 700-token completion can finish as valid JSON.
_MAX_PROMPT_PASSAGE_CHARS = 420
_MAX_PROMPT_SIDE_PASSAGES = 8
_MAX_PROMPT_PASSAGE_BUDGET = 5200
_RETRY_PRIORITY_BENCH = 0
_RETRY_PRIORITY_WATCH = 1
_RETRY_PRIORITY_OTHER = 2
_TRANSIENT_RETRY_REASONS = frozenset({"llm_unreachable", "invalid_json", "retry_error"})
_PERMANENT_RETRY_REASONS = frozenset({"missing_diff", "empty_passages", "conflicting_fallback"})


def _read_text(path: str | None) -> str:
    if not path:
        return ""
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return ""


def _form_family(form: str) -> str:
    if form.startswith("10-K"):
        return "10-K"
    if form.startswith("10-Q"):
        return "10-Q"
    return form


def canonicalize_clock(value: Any) -> dict[str, Any]:
    """Parse a filing or as-of clock. Date-only values are not precise availability."""
    raw = "" if value is None else str(value).strip()
    empty = {
        "ok": False,
        "kind": "missing",
        "raw": raw,
        "canonical": None,
        "date": None,
        "precise": False,
        "instant": None,
    }
    if not raw:
        return empty
    if _DATE_ONLY_RE.match(raw):
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            return {**empty, "kind": "invalid"}
        iso = parsed.isoformat()
        return {
            "ok": True,
            "kind": "date_only",
            "raw": raw,
            "canonical": iso,
            "date": iso,
            "precise": False,
            "instant": None,
        }
    text = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        instant = datetime.fromisoformat(text)
    except ValueError:
        return {**empty, "kind": "invalid"}
    if instant.tzinfo is None:
        return {**empty, "kind": "naive"}
    utc_instant = instant.astimezone(UTC).replace(microsecond=0)
    ny_date = utc_instant.astimezone(NEW_YORK).date().isoformat()
    canonical = utc_instant.isoformat().replace("+00:00", "Z")
    return {
        "ok": True,
        "kind": "aware",
        "raw": raw,
        "canonical": canonical,
        "date": ny_date,
        "precise": True,
        "instant": utc_instant,
    }


def _is_amendment(form: str) -> bool:
    return str(form or "").strip().upper().endswith("/A")


def filing_availability(filing: FiFiling) -> dict[str, Any]:
    """Return the stored availability clock. Missing or malformed clocks fail closed."""
    accepted_raw = str(getattr(filing, "accepted_at", None) or "").strip()
    filed_raw = str(getattr(filing, "filing_date", None) or "").strip()
    if accepted_raw:
        accepted = canonicalize_clock(accepted_raw)
        if not accepted["ok"]:
            return {
                "ok": False,
                "precise": False,
                "reason": "malformed_accepted_at",
                "clock": accepted,
                "source": "accepted_at",
            }
        if accepted["precise"]:
            return {
                "ok": True,
                "precise": True,
                "reason": None,
                "clock": accepted,
                "source": "accepted_at",
            }
        return {
            "ok": True,
            "precise": False,
            "reason": "date_only_not_precise",
            "clock": accepted,
            "source": "accepted_at",
        }
    filed = canonicalize_clock(filed_raw)
    if not filed_raw:
        return {
            "ok": False,
            "precise": False,
            "reason": "missing_filing_date",
            "clock": filed,
            "source": "filing_date",
        }
    if not filed["ok"] or filed["kind"] != "date_only":
        return {
            "ok": False,
            "precise": False,
            "reason": "malformed_filing_date",
            "clock": filed,
            "source": "filing_date",
        }
    return {
        "ok": True,
        "precise": False,
        "reason": "date_only_not_precise",
        "clock": filed,
        "source": "filing_date",
    }


def available_as_of(filing: FiFiling, as_of_clock: dict[str, Any]) -> bool:
    """True only when the filing is proven available at the supplied cutoff."""
    if not as_of_clock.get("ok"):
        return False
    avail = filing_availability(filing)
    if not avail["ok"]:
        return False
    clock = avail["clock"]
    if as_of_clock["kind"] == "date_only":
        return str(clock.get("date") or "") <= str(as_of_clock.get("date") or "")
    if as_of_clock["kind"] != "aware" or as_of_clock.get("instant") is None:
        return False
    if avail["precise"] and clock.get("instant") is not None:
        return clock["instant"] <= as_of_clock["instant"]
    as_of_ny = as_of_clock["instant"].astimezone(NEW_YORK).date().isoformat()
    return str(clock.get("date") or "") < as_of_ny


def visible_events(
    session: Session, as_of: str, *, ticker: str | None = None, limit: int | None = None
) -> list[FiEvent]:
    """Stored events whose filing was public by ``as_of``, newest first.

    The filing's acceptance clock decides. An event without a stored filing
    falls back to its own date, and an undated event is not returned.
    """
    as_of_clock = canonicalize_clock(as_of)
    query = select(FiEvent, FiFiling).outerjoin(FiFiling, FiFiling.accession == FiEvent.accession)
    if ticker is not None:
        query = query.where(FiEvent.ticker == ticker)
    events: list[FiEvent] = []
    for event, filing in session.execute(query.order_by(FiEvent.event_date.desc(), FiEvent.id.asc())):
        if limit is not None and len(events) >= limit:
            break
        if filing is not None:
            visible = available_as_of(filing, as_of_clock)
        else:
            stored = canonicalize_clock(event.event_date)
            visible = stored["ok"] and as_of_clock["ok"] and stored["date"] <= as_of_clock["date"]
        if visible:
            events.append(event)
    return events


def _calendar_end_date(as_of_clock: dict[str, Any] | None) -> str | None:
    if as_of_clock is None:
        return market_today()
    if not as_of_clock.get("ok"):
        return None
    if as_of_clock["kind"] == "date_only":
        return str(as_of_clock["date"])
    instant = as_of_clock.get("instant")
    if instant is None:
        return None
    return instant.astimezone(NEW_YORK).date().isoformat()


def _has_text(filing: FiFiling) -> bool:
    return bool(filing.text_path) and Path(str(filing.text_path)).is_file()


def _prior_filing(session: Session, filing: FiFiling) -> FiFiling | None:
    form = str(filing.form or "")
    family = _form_family(form)
    rows = session.scalars(
        select(FiFiling)
        .where(FiFiling.ticker == filing.ticker, FiFiling.filing_date < filing.filing_date)
        .order_by(FiFiling.filing_date.desc())
    ).all()
    for row in rows:
        other = str(row.form or "")
        if family == "10-K" and other.startswith("10-K") and _has_text(row):
            return row
        if family == "10-Q" and (other.startswith("10-Q") or other.startswith("10-K")) and _has_text(row):
            return row
    return None


def _latest_periodic(filings: list[FiFiling]) -> dict[tuple[str, str], str]:
    latest: dict[tuple[str, str], tuple[str, str]] = {}
    for filing in filings:
        form = str(filing.form or "")
        family = _form_family(form)
        if family not in {"10-K", "10-Q"} or _is_amendment(form) or not _has_text(filing):
            continue
        avail = filing_availability(filing)
        if not avail["ok"]:
            continue
        key = (filing.ticker, family)
        current = latest.get(key)
        stamp = (str(avail["clock"].get("date") or ""), filing.accession)
        if current is None or stamp > current:
            latest[key] = stamp
    return {key: accession for key, (_date, accession) in latest.items()}


def _store_insider_trade(session: Session, trade: dict[str, Any]) -> None:
    existing = session.scalar(
        select(FiInsiderTrade).where(
            FiInsiderTrade.accession == trade.get("accession"),
            FiInsiderTrade.owner_cik == trade.get("owner_cik"),
            FiInsiderTrade.transaction_date == trade.get("transaction_date"),
            FiInsiderTrade.code == trade.get("code"),
            FiInsiderTrade.shares == trade.get("shares"),
            FiInsiderTrade.price == trade.get("price"),
        )
    )
    if existing is not None:
        return
    session.add(FiInsiderTrade(**{k: trade.get(k) for k in trade}))


def _clip_passage(text: str, limit: int = _MAX_PROMPT_PASSAGE_CHARS) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    clipped = cleaned[:limit].rsplit(" ", 1)[0].strip()
    return clipped or cleaned[:limit]


def compact_change_passages(added: list[str], removed: list[str]) -> tuple[list[str], list[str], int]:
    """Keep enough excerpted passages for a JSON summary without overflowing completion."""
    clipped_added = [_clip_passage(item) for item in added if str(item or "").strip()][:_MAX_PROMPT_SIDE_PASSAGES]
    clipped_removed = [_clip_passage(item) for item in removed if str(item or "").strip()][:_MAX_PROMPT_SIDE_PASSAGES]
    omitted = max(0, len([item for item in added if str(item or "").strip()]) - len(clipped_added))
    omitted += max(0, len([item for item in removed if str(item or "").strip()]) - len(clipped_removed))

    def _total(left: list[str], right: list[str]) -> int:
        return sum(len(item) for item in left) + sum(len(item) for item in right)

    while (clipped_added or clipped_removed) and _total(clipped_added, clipped_removed) > _MAX_PROMPT_PASSAGE_BUDGET:
        if len(clipped_removed) > len(clipped_added) and clipped_removed:
            clipped_removed.pop()
        elif clipped_added:
            clipped_added.pop()
        elif clipped_removed:
            clipped_removed.pop()
        omitted += 1
    return clipped_added, clipped_removed, omitted


def change_user_prompt(ticker: str, section_key: str, added: list[str], removed: list[str]) -> str:
    clipped_added, clipped_removed, omitted = compact_change_passages(added, removed)
    omitted_line = f"\nOmitted later passages: {omitted}" if omitted else ""
    return (
        f"Ticker {ticker} section {section_key}\n"
        "Passages may be excerpted. Quote evidence only from the supplied text."
        f"{omitted_line}\nAdded:\n" + "\n".join(clipped_added) + "\nRemoved:\n" + "\n".join(clipped_removed)
    )


def _nonempty_passages(added: list[str], removed: list[str]) -> bool:
    return any(str(item or "").strip() for item in list(added or []) + list(removed or []))


def _section_summary(
    *,
    session: Session,
    filing: FiFiling,
    section_key: str,
    added: list[str],
    removed: list[str],
    diff_sha256: str,
    skill_dir: Path,
    use_llm: bool,
    change_ratio: float | None = None,
    llm_caller: Callable[..., tuple[str, int, int]] | None = None,
) -> dict[str, Any]:
    passages = "\n".join(added + removed)
    if not _nonempty_passages(added, removed):
        summary = deterministic_change_summary(added, removed, change_ratio=change_ratio)
        summary["reason"] = "empty_passages"
        return summary
    if use_llm:
        summary = complete_json(
            session=session,
            kind="change",
            prompt_version=CHANGE_PROMPT_VERSION,
            accession=filing.accession,
            section_key=section_key,
            diff_sha256=diff_sha256,
            system=CHANGE_SYSTEM,
            user=change_user_prompt(filing.ticker, section_key, added, removed),
            passages=passages,
            skill_dir=skill_dir,
            caller=llm_caller,
            fallback_added=added,
            fallback_removed=removed,
            change_ratio=change_ratio,
        )
    else:
        summary = deterministic_change_summary(added, removed, change_ratio=change_ratio)
    return summary


def _events_from_summary(
    filing: FiFiling,
    section_key: str,
    added: list[str],
    removed: list[str],
    summary: dict[str, Any],
    change_ratio: float | None = None,
) -> list[dict[str, Any]]:
    if not (summary.get("changes") or []):
        summary = deterministic_change_summary(added, removed, change_ratio=change_ratio)
    events = []
    for item in summary.get("changes") or []:
        change_type = str(item.get("change_type") or "other")
        evidence = str(item.get("evidence") or "")[:400]
        tags = [str(tag) for tag in (item.get("tags") or [change_type]) if tag]
        statement_kind = str(item.get("statement_kind") or summary.get("statement_kind") or "")
        if statement_kind == "inference" and "inference" not in tags:
            tags.append("inference")
        verified_claim = bool(item.get("evidence_verified")) and statement_kind != "inference"
        if not verified_claim and "evidence_unverified" not in tags:
            tags.append("evidence_unverified")
        events.append(
            {
                "event_key": event_key(filing.accession, "diff", section_key, change_type, evidence[:80]),
                "ticker": filing.ticker,
                "cik": filing.cik,
                "accession": filing.accession,
                "event_date": filing.filing_date,
                "source": "diff",
                "section_key": section_key,
                "change_type": change_type,
                "direction": str(item.get("direction") or "neutral")[:8],
                "severity": coerce_severity(item.get("severity"), 2),
                "summary": str(item.get("summary") or evidence)[:300],
                "evidence": evidence,
                "amount_usd": coerce_amount(item.get("amount_usd")),
                "tags_json": tags,
                "llm_used": bool(summary.get("llm_used")),
            }
        )
    return list({event["event_key"]: event for event in events}.values())


def _section_events(
    *,
    session: Session,
    filing: FiFiling,
    section_key: str,
    added: list[str],
    removed: list[str],
    diff_sha256: str,
    skill_dir: Path,
    use_llm: bool,
    change_ratio: float | None = None,
    llm_caller: Callable[..., tuple[str, int, int]] | None = None,
) -> list[dict[str, Any]]:
    if not (added or removed):
        return []
    summary = _section_summary(
        session=session,
        filing=filing,
        section_key=section_key,
        added=added,
        removed=removed,
        diff_sha256=diff_sha256,
        skill_dir=skill_dir,
        use_llm=use_llm,
        change_ratio=change_ratio,
        llm_caller=llm_caller,
    )
    return _events_from_summary(filing, section_key, added, removed, summary, change_ratio)


def summary_event_counts(session: Session) -> dict[str, int]:
    """Count only periodic section-diff summaries, not deterministic 8-K/Form 4 events."""
    rows = session.execute(
        select(FiEvent.llm_used, func.count(FiEvent.id)).where(FiEvent.source == "diff").group_by(FiEvent.llm_used)
    )
    counts = {bool(used): int(count) for used, count in rows}
    return {"fallback_count": counts.get(False, 0), "ai_event_count": counts.get(True, 0)}


def _semantic_key(event: FiEvent) -> str:
    return event_key(
        event.accession, "diff", str(event.section_key or ""), event.change_type, (event.evidence or "")[:80]
    )


def _fallback_key(filing: FiFiling, diff: FiSectionDiff) -> str | None:
    added = diff.added_json or []
    removed = diff.removed_json or []
    if not isinstance(added, list) or not isinstance(removed, list):
        return None
    if not all(isinstance(passage, str) for passage in added + removed) or not (added or removed):
        return None
    if sha256_text("\n".join(added + removed)) != diff.diff_sha256:
        return None
    fallback = deterministic_change_summary(added, removed, change_ratio=diff.change_ratio)
    rows = _events_from_summary(filing, diff.section_key, added, removed, fallback)
    return rows[0]["event_key"] if rows else None


def _retry_key(event: FiEvent, diff: FiSectionDiff) -> str:
    return sha256_text(f"summary-retry-v1|{event.accession}|{event.section_key}|{diff.diff_sha256}")


def _claim_retry(session: Session, key: str) -> datetime | None:
    """Reserve a durable, expiring single-flight attempt before invoking any model.

    The cache table has a unique key and existing integer columns. Retry control
    rows use a distinct kind/key namespace; they are not model output records.
    """
    now = utcnow()
    try:
        session.execute(
            insert(FiLlmCache).values(
                cache_key=key,
                kind=_RETRY_KIND,
                response_json={"last_reason": "in_progress"},
                prompt_tokens=1,
                completion_tokens=1,
                cost_usd=0,
                created_at=now,
            )
        )
        session.commit()
        return now
    except IntegrityError:
        session.rollback()
    result = session.execute(
        update(FiLlmCache)
        .where(
            FiLlmCache.cache_key == key,
            FiLlmCache.kind == _RETRY_KIND,
            FiLlmCache.prompt_tokens < MAX_SUMMARY_RETRY_ATTEMPTS,
            or_(FiLlmCache.completion_tokens == 0, FiLlmCache.created_at <= now - _RETRY_LEASE),
        )
        .values(
            prompt_tokens=FiLlmCache.prompt_tokens + 1,
            completion_tokens=1,
            created_at=now,
            response_json={"last_reason": "in_progress"},
        )
    )
    session.commit()
    return now if getattr(result, "rowcount", 0) == 1 else None


def _finish_retry(session: Session, key: str, lease: datetime, reason: str, *, deferred: bool = False) -> None:
    # Unavailable/capped requests never started an actual model attempt. Do
    # not exhaust a healthy future retry merely because today's budget was spent.
    values: dict[str, Any] = {"completion_tokens": 0, "response_json": {"last_reason": reason}}
    if deferred:
        values["prompt_tokens"] = FiLlmCache.prompt_tokens - 1
    session.execute(
        update(FiLlmCache)
        .where(FiLlmCache.cache_key == key, FiLlmCache.kind == _RETRY_KIND, FiLlmCache.created_at == lease)
        .values(**values)
    )
    session.commit()


def _upgrade_events(session: Session, fallback: FiEvent, events: list[dict[str, Any]]) -> bool:
    """Replace a deterministic placeholder without changing detection time or
    overwriting genuine AI rows. Additional changes inherit its timestamp."""
    current = session.scalars(
        select(FiEvent).where(
            FiEvent.accession == fallback.accession,
            FiEvent.section_key == fallback.section_key,
            FiEvent.source == "diff",
        )
    ).all()
    good_keys = {key for row in current if row.llm_used for key in (row.event_key, _semantic_key(row))}
    conflicting_keys = {row.event_key for row in current if not row.llm_used and row.id != fallback.id}
    if any(event["event_key"] in conflicting_keys for event in events):
        return False
    fresh = [event for event in events if event["event_key"] not in good_keys]
    if not fresh:
        # A successful response is already fully represented by genuine AI
        # events. Remove only the now-redundant deterministic placeholder.
        session.delete(fallback)
        return True
    fresh.sort(key=lambda event: event["event_key"] != fallback.event_key)
    stamp = fallback.created_at
    if stamp is None:
        stamp = datetime.fromisoformat(fallback.event_date).replace(tzinfo=timezone.utc)
    fields = ("change_type", "direction", "severity", "summary", "evidence", "amount_usd", "tags_json", "llm_used")
    for field in fields:
        setattr(fallback, field, fresh[0][field])
    for event in fresh[1:]:
        session.add(
            FiEvent(
                **{
                    **event,
                    "created_at": stamp,
                    "event_date": fallback.event_date,
                    "ticker": fallback.ticker,
                    "cik": fallback.cik,
                }
            )
        )
    return True


def _retry_payload_is_ai(summary: dict[str, Any], passages: str) -> bool:
    rows = summary.get("changes")
    return bool(
        summary.get("llm_used") is True
        and isinstance(rows, list)
        and rows
        and all(
            isinstance(row, dict)
            and isinstance(row.get("summary"), str)
            and row["summary"].strip()
            and isinstance(row.get("evidence"), str)
            for row in rows
        )
    )


def retry_summaries(
    session: Session,
    *,
    skill_dir: Path,
    dry_run: bool = False,
    use_llm: bool = True,
    limit: int = RETRY_LIMIT,
    as_of: str | None = None,
    before: datetime | None = None,
    llm_caller: Callable[..., tuple[str, int, int]] | None = None,
) -> dict[str, Any]:
    """Recover only persisted fallback diff events; no EDGAR/price fetching.

    The original deterministic event key binds a fallback to its comparable
    stored section diff. Ambiguous/missing matches fail closed instead of
    guessing which filing comparison produced the event.
    """
    reset_run_stats()
    as_of_clock = canonicalize_clock(as_of) if as_of is not None else None
    query = select(FiEvent).where(FiEvent.source == "diff", FiEvent.llm_used.is_(False))
    if before is not None:
        query = query.where(or_(FiEvent.created_at.is_(None), FiEvent.created_at < before))
    result: dict[str, Any] = {
        "retry_candidates": 0,
        "retry_attempted": 0,
        "retry_upgraded": 0,
        "retry_failed": 0,
        "retry_exhausted": 0,
        "retry_unmatched": 0,
        "retry_deferred": 0,
        "retry_busy": 0,
        "retry_stopped": None,
        "retry_fail_reasons": {},
        "dry_run": dry_run,
    }
    if as_of_clock is not None and not as_of_clock["ok"]:
        LOG.warning("Filing Intelligence summary retries skipped: malformed as_of clock")
        return {
            **result,
            **summary_event_counts(session),
            "llm_calls": 0,
            "llm_cost_usd": 0.0,
            "llm_cache_hits": 0,
            "as_of_valid": False,
            "reason": "malformed_as_of",
        }
    watch_rows = list(session.scalars(select(FiWatchlist)))
    bench = {row.ticker for row in watch_rows if row.role == "bench"} or set(BENCH)
    watch = {row.ticker for row in watch_rows if row.role != "bench"} or set(WATCH)
    query = query.order_by(
        case((FiEvent.ticker.in_(tuple(sorted(bench))), 0), (FiEvent.ticker.in_(tuple(sorted(watch))), 1), else_=2),
        FiEvent.event_date.desc(),
        FiEvent.id.asc(),
    )
    fallbacks = list(session.scalars(query))
    candidates: list[tuple[int, str, int, str, int, str]] = []
    fail_reasons: dict[str, int] = {}
    for fallback in fallbacks:
        filing = session.get(FiFiling, fallback.accession)
        if filing is None:
            result["retry_unmatched"] += 1
            continue
        if as_of_clock is not None and not available_as_of(filing, as_of_clock):
            continue
        matches = [
            diff
            for diff in session.scalars(
                select(FiSectionDiff).where(
                    FiSectionDiff.accession == fallback.accession,
                    FiSectionDiff.section_key == fallback.section_key,
                )
            )
            if diff.diff_sha256 and _fallback_key(filing, diff) == fallback.event_key
        ]
        if not matches or len({row.diff_sha256 for row in matches}) != 1:
            result["retry_unmatched"] += 1
            continue
        diff = matches[0]
        added, removed = diff.added_json or [], diff.removed_json or []
        if not _nonempty_passages(added, removed):
            result["retry_unmatched"] += 1
            fail_reasons["empty_passages"] = fail_reasons.get("empty_passages", 0) + 1
            continue
        key = _retry_key(fallback, diff)
        marker = session.get(FiLlmCache, key)
        if marker is not None and int(marker.prompt_tokens or 0) >= MAX_SUMMARY_RETRY_ATTEMPTS:
            result["retry_exhausted"] += 1
            continue
        priority = (
            _RETRY_PRIORITY_BENCH
            if fallback.ticker in bench
            else _RETRY_PRIORITY_WATCH
            if fallback.ticker in watch
            else _RETRY_PRIORITY_OTHER
        )
        candidates.append((priority, fallback.event_date or "", fallback.id, filing.accession, diff.id, key))
    candidates.sort(key=lambda item: item[2])
    candidates.sort(key=lambda item: item[1], reverse=True)
    candidates.sort(key=lambda item: item[0])
    result["retry_candidates"] = len(candidates)
    if not dry_run and use_llm:
        unreachable = 0
        for _priority, _event_date, fallback_id, accession, diff_id, key in candidates[: max(0, limit)]:
            if unreachable >= MAX_CONSECUTIVE_UNREACHABLE:
                # The provider is down. Each further try would spend one of the
                # row's lifetime attempts and hold a budget reservation.
                result["retry_stopped"] = "llm_unreachable"
                break
            lease = _claim_retry(session, key)
            if lease is None:
                result["retry_busy"] += 1
                continue
            reason = "retry_failed"
            deferred = False
            try:
                fallback = session.get(FiEvent, fallback_id)
                filing = session.get(FiFiling, accession)
                diff = session.get(FiSectionDiff, diff_id)
                if fallback is None or fallback.llm_used:
                    reason, deferred = "already_upgraded", True
                    continue
                if filing is None or diff is None or not diff.diff_sha256:
                    reason = "missing_diff"
                    result["retry_failed"] += 1
                    fail_reasons[reason] = fail_reasons.get(reason, 0) + 1
                    continue
                result["retry_attempted"] += 1
                added, removed = diff.added_json or [], diff.removed_json or []
                summary = _section_summary(
                    session=session,
                    filing=filing,
                    section_key=diff.section_key,
                    added=added,
                    removed=removed,
                    diff_sha256=diff.diff_sha256,
                    skill_dir=skill_dir,
                    use_llm=True,
                    change_ratio=diff.change_ratio,
                    llm_caller=llm_caller,
                )
                unreachable = unreachable + 1 if summary.get("reason") == "llm_unreachable" else 0
                if not _retry_payload_is_ai(summary, "\n".join(added + removed)):
                    reason = str(summary.get("reason") or "invalid_ai_summary")
                    deferred = reason in {
                        "llm_unavailable",
                        "llm_unavailable_or_unpriced",
                        "llm_cap_reached",
                    } and not summary.get("attempts")
                    result["retry_deferred" if deferred else "retry_failed"] += 1
                    if not deferred:
                        fail_reasons[reason] = fail_reasons.get(reason, 0) + 1
                    if reason == "llm_cap_reached":
                        result["retry_stopped"] = "llm_cap_reached"
                        break
                    continue
                events = _events_from_summary(filing, diff.section_key, added, removed, summary)
                # complete_json may commit its cache; re-read identity after it returns.
                session.refresh(fallback)
                if fallback.llm_used:
                    reason, deferred = "already_upgraded", True
                    continue
                if not _upgrade_events(session, fallback, events):
                    reason = "conflicting_fallback"
                    result["retry_failed"] += 1
                    fail_reasons[reason] = fail_reasons.get(reason, 0) + 1
                    continue
                session.commit()
                reason = "upgraded"
                result["retry_upgraded"] += 1
            except Exception:
                session.rollback()
                # Don't log model exceptions, prompt contents, or environment values.
                result["retry_failed"] += 1
                reason = "retry_error"
                fail_reasons[reason] = fail_reasons.get(reason, 0) + 1
            finally:
                _finish_retry(session, key, lease, reason, deferred=deferred)
                if reason in _PERMANENT_RETRY_REASONS:
                    session.execute(
                        update(FiLlmCache)
                        .where(FiLlmCache.cache_key == key, FiLlmCache.kind == _RETRY_KIND)
                        .values(prompt_tokens=MAX_SUMMARY_RETRY_ATTEMPTS)
                    )
                    session.commit()
                marker = session.get(FiLlmCache, key)
                if (
                    reason != "upgraded"
                    and marker is not None
                    and int(marker.prompt_tokens or 0) >= MAX_SUMMARY_RETRY_ATTEMPTS
                ):
                    result["retry_exhausted"] += 1
    stats = run_stats()
    result["retry_fail_reasons"] = fail_reasons
    result["retry_fail_class"] = {
        "transient": sum(count for reason, count in fail_reasons.items() if reason in _TRANSIENT_RETRY_REASONS),
        "permanent": sum(count for reason, count in fail_reasons.items() if reason in _PERMANENT_RETRY_REASONS),
    }
    result.update(summary_event_counts(session))
    result.update(
        llm_calls=int(stats.get("calls") or 0),
        llm_cost_usd=float(stats.get("cost_usd") or 0),
        llm_cache_hits=int(stats.get("cache_hits") or 0),
    )
    LOG.info(
        "Filing Intelligence summary retries candidates=%s attempted=%s upgraded=%s failed=%s exhausted=%s fallback_count=%s",
        result["retry_candidates"],
        result["retry_attempted"],
        result["retry_upgraded"],
        result["retry_failed"],
        result["retry_exhausted"],
        result["fallback_count"],
    )
    return result


def _mark_processed(filing: FiFiling) -> None:
    filing.processed_at = utcnow()
    filing.processing_version = PROCESSING_VERSION


def process_filing(
    session: Session,
    filing: FiFiling,
    *,
    skill_dir: Path,
    use_llm: bool = True,
    diff_sections_enabled: bool = True,
    llm_caller: Callable[..., tuple[str, int, int]] | None = None,
) -> dict[str, Any]:
    form = str(filing.form or "")
    text = _read_text(filing.text_path)
    events: list[dict[str, Any]] = []
    if form.startswith("10-") and text:
        sections = extract_sections(text, form)
        prior = _prior_filing(session, filing) if diff_sections_enabled else None
        prior_text = _read_text(prior.text_path) if prior is not None else ""
        prior_sections = {row["section_key"]: row for row in extract_sections(prior_text, prior.form)} if prior else {}
        root = cache_root(skill_dir) / "sections" / filing.cik
        root.mkdir(parents=True, exist_ok=True)
        for section in sections:
            body = str(section.get("text") or "")
            dest = root / f"{filing.accession}_{section['section_key']}.txt"
            if body:
                dest.write_text(body, encoding="utf-8")
            upsert_section(
                session,
                {
                    "accession": filing.accession,
                    "section_key": section["section_key"],
                    "start_char": section.get("start_char"),
                    "end_char": section.get("end_char"),
                    "char_count": section.get("char_count"),
                    "section_sha256": sha256_text(body) if body else None,
                    "extractor": section.get("extractor") or "missing",
                    "text_path": str(dest) if body else None,
                },
            )
            prior_body = str((prior_sections.get(section["section_key"]) or {}).get("text") or "")
            if prior is None or not body or not diff_sections_enabled:
                continue
            diff = diff_sections(body, prior_body, section["section_key"])
            upsert_diff(
                session,
                {
                    "accession": filing.accession,
                    "prior_accession": prior.accession,
                    "section_key": section["section_key"],
                    "added_json": diff["added"],
                    "removed_json": diff["removed"],
                    "change_ratio": diff["change_ratio"],
                    "diff_sha256": diff["diff_sha256"],
                },
            )
            if diff.get("no_material_change"):
                continue
            section_events = _section_events(
                session=session,
                filing=filing,
                section_key=section["section_key"],
                added=diff["added"],
                removed=diff["removed"],
                diff_sha256=diff["diff_sha256"],
                skill_dir=skill_dir,
                use_llm=use_llm,
                change_ratio=diff.get("change_ratio"),
                llm_caller=llm_caller,
            )
            existing = list(
                session.scalars(
                    select(FiEvent).where(
                        FiEvent.accession == filing.accession,
                        FiEvent.section_key == section["section_key"],
                        FiEvent.source == "diff",
                    )
                )
            )
            fallback_events = _events_from_summary(
                filing,
                section["section_key"],
                diff["added"],
                diff["removed"],
                deterministic_change_summary(diff["added"], diff["removed"], change_ratio=diff["change_ratio"]),
            )
            deterministic_key = fallback_events[0]["event_key"] if fallback_events else None
            fallback = next((row for row in existing if not row.llm_used and row.event_key == deterministic_key), None)
            if fallback is not None and section_events and all(event["llm_used"] for event in section_events):
                # Unverified AI quotes are still AI summaries; the event tags
                # carry evidence_unverified from the dot's re-verification.
                if all(str(event["summary"]).strip() for event in section_events) and _upgrade_events(
                    session, fallback, section_events
                ):
                    events.extend(section_events)
                continue
            marker = session.get(
                FiLlmCache,
                sha256_text(f"summary-retry-v1|{filing.accession}|{section['section_key']}|{diff['diff_sha256']}"),
            )
            if (
                marker is not None
                and marker.kind == _RETRY_KIND
                and (marker.response_json or {}).get("last_reason") == "upgraded"
            ):
                # A previous recovery may have removed a redundant placeholder
                # if every result was already represented by a genuine AI row.
                if any(row.llm_used for row in existing) and not any(event["llm_used"] for event in section_events):
                    continue
            good_keys = {key for row in existing if row.llm_used for key in (row.event_key, _semantic_key(row))}
            for event in section_events:
                if event["event_key"] not in good_keys:
                    upsert_event(session, event)
                    events.append(event)
    elif form.startswith("8-K"):
        exhibit = ""
        if filing.text_path:
            ex_path = Path(str(filing.text_path).replace(".txt", "_ex99.txt"))
            exhibit = _read_text(str(ex_path))
        for event in classify_8k(
            ticker=filing.ticker,
            cik=filing.cik,
            accession=filing.accession,
            filing_date=filing.filing_date,
            items=filing.items,
            text=text,
            exhibit_text=exhibit,
        ):
            upsert_event(session, event)
            events.append(event)
    elif form in {"4", "4/A"} and text:
        parsed = parse_form4(
            text,
            ticker=filing.ticker,
            cik=filing.cik,
            accession=filing.accession,
            filing_date=filing.filing_date,
        )
        for trade in parsed.get("trades") or []:
            _store_insider_trade(session, trade)
        for event in parsed.get("events") or []:
            upsert_event(session, event)
            events.append(event)
    _mark_processed(filing)
    session.commit()
    return {"accession": filing.accession, "events": len(events)}


def _needs_processing(filing: FiFiling, *, full: bool) -> bool:
    if full:
        return True
    if filing.processed_at is None:
        return True
    return str(filing.processing_version or "") != PROCESSING_VERSION


def _in_event_window(filing: FiFiling, as_of: str | None) -> bool:
    avail = filing_availability(filing)
    if not avail["ok"]:
        return False
    if as_of is None:
        as_of_clock = canonicalize_clock(market_today())
    else:
        as_of_clock = canonicalize_clock(as_of)
        if not as_of_clock["ok"]:
            return False
    if not available_as_of(filing, as_of_clock):
        return False
    end = _calendar_end_date(as_of_clock)
    if not end:
        return False
    try:
        cutoff = (date.fromisoformat(end) - timedelta(days=EVENT_LOOKBACK_DAYS)).isoformat()
    except ValueError:
        return False
    filed_date = str(avail["clock"].get("date") or "")
    return bool(filed_date) and filed_date >= cutoff


def process_changes(
    session: Session,
    *,
    skill_dir: Path,
    tickers: list[str] | None = None,
    as_of: str | None = None,
    use_llm: bool = True,
    full: bool = False,
    llm_caller: Callable[..., tuple[str, int, int]] | None = None,
) -> dict[str, Any]:
    reset_run_stats()
    as_of_clock: dict[str, Any] | None = None
    if as_of is not None:
        as_of_clock = canonicalize_clock(as_of)
        if not as_of_clock["ok"]:
            LOG.warning("Filing Intelligence changes skipped: malformed as_of clock")
            stats = run_stats()
            return {
                "processed": 0,
                "skipped": 0,
                "events": 0,
                "dilution": 0,
                "llm_calls": int(stats.get("calls") or 0),
                "llm_cost_usd": float(stats.get("cost_usd") or 0.0),
                "llm_cache_hits": int(stats.get("cache_hits") or 0),
                "processing_version": PROCESSING_VERSION,
                "full": full,
                "as_of_valid": False,
                "reason": "malformed_as_of",
            }
    query = select(FiFiling)
    if tickers:
        query = query.where(FiFiling.ticker.in_([t.upper() for t in tickers]))
    filings = list(session.scalars(query.order_by(FiFiling.filing_date.asc())).all())
    cutoff_clock = as_of_clock or canonicalize_clock(market_today())
    available = [filing for filing in filings if available_as_of(filing, cutoff_clock)]
    latest = _latest_periodic(available)
    latest_accessions = set(latest.values())
    processed = 0
    skipped = 0
    events = 0
    available_ids = {filing.accession for filing in available}
    for filing in filings:
        if filing.accession not in available_ids:
            continue
        if filing.parse_status not in {"ok", None, ""} and not filing.text_path:
            continue
        if not _needs_processing(filing, full=full):
            skipped += 1
            continue
        form = str(filing.form or "")
        family = _form_family(form)
        is_latest_periodic = filing.accession in latest_accessions
        in_window = _in_event_window(filing, as_of)
        if not full and not in_window and not is_latest_periodic:
            _mark_processed(filing)
            skipped += 1
            continue
        diff_enabled = full or is_latest_periodic or family not in {"10-K", "10-Q"}
        if family in {"10-K", "10-Q"} and not full and not is_latest_periodic:
            # Keep historical section extraction cheap: mark done without diffs.
            _mark_processed(filing)
            skipped += 1
            continue
        result = process_filing(
            session,
            filing,
            skill_dir=skill_dir,
            use_llm=use_llm,
            diff_sections_enabled=diff_enabled if family in {"10-K", "10-Q"} else False,
            llm_caller=llm_caller,
        )
        processed += 1
        events += int(result["events"])
    session.commit()
    by_ticker: dict[str, list[dict[str, Any]]] = {}
    for filing in available:
        if not full and not _in_event_window(filing, as_of):
            continue
        by_ticker.setdefault(filing.ticker, []).append(model_to_dict(filing))
    dilution_n = 0
    cutoff = _calendar_end_date(as_of_clock) if as_of_clock is not None else None
    if cutoff is None and available:
        last_avail = filing_availability(available[-1])
        cutoff = str((last_avail.get("clock") or {}).get("date") or "") or None
    if cutoff:
        for ticker, rows in by_ticker.items():
            cik = str(rows[0].get("cik") or "").zfill(10)
            for event in detect_dilution(rows, ticker=ticker, cik=cik, as_of=cutoff):
                upsert_event(session, event)
                dilution_n += 1
        session.commit()
    stats = run_stats()
    llm_calls = int(stats.get("calls") or 0)
    llm_cost = float(stats.get("cost_usd") or 0.0)
    LOG.info(
        "Filing Intelligence changes processed=%s skipped=%s events=%s llm_calls=%s llm_cost_usd=%.6f",
        processed,
        skipped,
        events,
        llm_calls,
        llm_cost,
    )
    return {
        **summary_event_counts(session),
        "processed": processed,
        "skipped": skipped,
        "events": events,
        "dilution": dilution_n,
        "llm_calls": llm_calls,
        "llm_cost_usd": llm_cost,
        "llm_cache_hits": int(stats.get("cache_hits") or 0),
        "processing_version": PROCESSING_VERSION,
        "full": full,
    }
