"""Operator-facing provenance for dashboard payloads.

``kind`` is the label Sam should read. ``as_of`` is the data's own timestamp
when one exists. ``fetched_at`` is when this process built the payload.
A missing ``as_of`` stays null. Callers must not substitute the request clock.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

OPERATOR_KINDS = (
    "live",
    "delayed",
    "cached",
    "paper",
    "backtest",
    "synthetic",
    "example",
    "computed",
    "llm",
    "vendor",
    "manual",
    "missing",
)

_EXPLICIT = {
    "paper",
    "backtest",
    "synthetic",
    "example",
    "computed",
    "llm",
    "manual",
    "vendor",
    "cached",
    "live",
    "delayed",
    "missing",
}
_VENDORS = {"yfinance", "polygon", "eodhd", "finnhub", "sharadar"}


def infer_operator_kind(
    *,
    source: str | None,
    is_stale: bool = False,
    used_fallback: bool = False,
) -> str:
    """Map a provider name onto the dashboard badge vocabulary."""
    src = str(source or "").strip().lower()
    if src in _EXPLICIT:
        return src
    if src in _VENDORS or (used_fallback and src != "schwab"):
        return "delayed" if is_stale else "vendor"
    if src == "cache":
        return "cached"
    if src == "schwab":
        return "delayed" if is_stale or used_fallback else "live"
    if src in {"", "unknown", "none"}:
        return "missing"
    return "computed"


def _parse_stamp(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def operator_provenance(
    *,
    source: str,
    kind: str | None = None,
    as_of: str | None = None,
    fetched_at: str | None = None,
    stale: bool | None = None,
    stale_after_sec: int | None = None,
    note: str | None = None,
    fallback: str | None = None,
    used_fallback: bool = False,
) -> dict[str, Any]:
    """Build the badge payload. ``stale`` is computed only when a budget is set."""
    resolved = kind or infer_operator_kind(
        source=source,
        is_stale=bool(stale),
        used_fallback=used_fallback or bool(fallback),
    )
    if resolved not in OPERATOR_KINDS:
        resolved = "computed"
    resolved_stale = stale
    if resolved_stale is None and stale_after_sec and as_of:
        stamp = _parse_stamp(as_of)
        if stamp is None:
            resolved_stale = None
        else:
            age = (datetime.now(timezone.utc) - stamp.astimezone(timezone.utc)).total_seconds()
            resolved_stale = age > float(stale_after_sec)
    return {
        "kind": resolved,
        "source": source,
        "as_of": as_of,
        "fetched_at": fetched_at or datetime.now(timezone.utc).isoformat(),
        "stale": resolved_stale,
        "stale_after_sec": stale_after_sec,
        "note": note,
        "fallback": fallback,
    }


def oldest_iso(stamps: list[str | None]) -> str | None:
    """Earliest parseable timestamp, so a panel is only as fresh as its oldest input."""
    best: datetime | None = None
    best_raw: str | None = None
    for raw in stamps:
        stamp = _parse_stamp(raw)
        if stamp is None:
            continue
        if best is None or stamp < best:
            best = stamp
            best_raw = raw
    return best_raw
