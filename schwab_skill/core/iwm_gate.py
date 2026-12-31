"""Read-only IWM close versus 200-day SMA gate.

Display and research only. Reads split-adjusted IWM closes from the local
compact cache or price cache. Never fetches, never opens a broker session,
never reads ``.env``, and never places or prepares an order.
"""

from __future__ import annotations

import csv
import logging
import math
import os
import stat
from datetime import date, datetime
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SYMBOL = "IWM"
SMA_WINDOW = 200
DEFAULT_HISTORY_DAYS = 60
MIN_HISTORY_DAYS = 10
MAX_HISTORY_DAYS = 252
MAX_PRICE_ROWS = 20_000
RULE_LABEL = "B0_IWM: Long-only when IWM >= 200-day SMA; 100% cash below"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
ENV_COMPACT_DIR = "IWM_GATE_COMPACT_DIR"

STATUS_OK = "ok"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INSUFFICIENT = "insufficient_history"

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_PATH_TOKENS: tuple[str, ...] = (
    ".env",
    "secret",
    "credential",
    "token",
    "oauth",
    "apikey",
    "api_key",
    "password",
)

DEFAULT_CANDIDATES: tuple[tuple[str, Path], ...] = (
    ("eod_extra", REPO_ROOT / "data" / "eodhd" / "compact" / "eod_extra" / "IWM.parquet"),
    ("eod_extra", REPO_ROOT / "data" / "eodhd" / "compact" / "eod_extra" / "IWM.csv"),
    ("eod", REPO_ROOT / "data" / "eodhd" / "compact" / "eod" / "IWM.parquet"),
    ("eod", REPO_ROOT / "data" / "eodhd" / "compact" / "eod" / "IWM.csv"),
    ("price_cache", SKILL_DIR / "price_cache" / "IWM.parquet"),
    ("price_cache", SKILL_DIR / "price_cache" / "IWM.csv"),
)


def clamp_history_days(value: Any) -> int:
    try:
        days = int(value)
    except (TypeError, ValueError):
        return DEFAULT_HISTORY_DAYS
    return max(MIN_HISTORY_DAYS, min(MAX_HISTORY_DAYS, days))


def build_iwm_gate(*, history_days: int = DEFAULT_HISTORY_DAYS) -> dict[str, Any]:
    """Return the display-only IWM gate payload from local cache files."""
    days = clamp_history_days(history_days)
    path, source, reason = resolve_iwm_path()
    if path is None:
        return _closed(status=STATUS_UNAVAILABLE, reason=reason or "cache_missing", history_days=days)
    rows = _load_price_rows(path)
    if rows is None:
        return _closed(
            status=STATUS_UNAVAILABLE,
            reason="cache_unreadable",
            history_days=days,
            source=source,
        )
    if not rows:
        return _closed(
            status=STATUS_UNAVAILABLE,
            reason="cache_empty",
            history_days=days,
            source=source,
        )
    return _measure(rows, history_days=days, source=source or "local_cache")


def resolve_iwm_path() -> tuple[Path | None, str | None, str | None]:
    override = (os.environ.get(ENV_COMPACT_DIR) or "").strip()
    if override:
        return _resolve_override(override)
    for source, candidate in DEFAULT_CANDIDATES:
        accepted = _accept_file(candidate)
        if accepted is not None:
            return accepted, source, None
    return None, None, "cache_missing"


def _resolve_override(raw: str) -> tuple[Path | None, str | None, str | None]:
    path = Path(raw)
    if not path.is_absolute() or ".." in path.parts or _path_forbidden(path):
        return None, None, "invalid_override"
    try:
        resolved = path.resolve()
    except OSError:
        return None, None, "invalid_override"
    if _path_forbidden(resolved) or _is_reparse_or_symlink(path) or _is_reparse_or_symlink(resolved):
        return None, None, "invalid_override"
    if resolved.is_file():
        accepted = _accept_file(resolved)
        if accepted is None:
            return None, None, "invalid_override"
        return accepted, "override", None
    if not resolved.is_dir():
        return None, None, "cache_missing"
    search = (
        resolved / "IWM.parquet",
        resolved / "IWM.csv",
        resolved / "eod_extra" / "IWM.parquet",
        resolved / "eod_extra" / "IWM.csv",
        resolved / "eod" / "IWM.parquet",
        resolved / "eod" / "IWM.csv",
    )
    for candidate in search:
        accepted = _accept_file(candidate)
        if accepted is not None:
            return accepted, "override", None
    return None, None, "cache_missing"


def _accept_file(path: Path) -> Path | None:
    if _path_forbidden(path) or _is_reparse_or_symlink(path):
        return None
    if not _is_regular_file(path):
        return None
    if path.suffix.lower() not in {".parquet", ".csv"}:
        return None
    if path.name.upper() not in {"IWM.PARQUET", "IWM.CSV"}:
        return None
    return path


def _closed(
    *,
    status: str,
    reason: str,
    history_days: int,
    source: str | None = None,
    as_of: str | None = None,
    close: float | None = None,
    bars: int = 0,
) -> dict[str, Any]:
    return {
        "status": status,
        "reason": reason,
        "symbol": SYMBOL,
        "as_of": as_of,
        "close": close,
        "sma200": None,
        "gap_pct": None,
        "gap_dollars": None,
        "gate_open": None,
        "state": None,
        "rule_label": RULE_LABEL,
        "history": [],
        "history_days": history_days,
        "days_in_current_state": None,
        "bars": bars,
        "source": source,
        "display_only": True,
        "places_order": False,
    }


def _measure(rows: list[tuple[date, float]], *, history_days: int, source: str) -> dict[str, Any]:
    last_date, last_close = rows[-1]
    bars = len(rows)
    if bars < SMA_WINDOW:
        return _closed(
            status=STATUS_INSUFFICIENT,
            reason="need_200_sessions",
            history_days=history_days,
            source=source,
            as_of=last_date.isoformat(),
            close=_round2(last_close),
            bars=bars,
        )

    sma_at = _rolling_sma(rows, SMA_WINDOW)
    last_sma = sma_at[-1]
    if last_sma is None or last_sma <= 0:
        return _closed(
            status=STATUS_UNAVAILABLE,
            reason="sma_unavailable",
            history_days=history_days,
            source=source,
            as_of=last_date.isoformat(),
            close=_round2(last_close),
            bars=bars,
        )

    gate_open = last_close >= last_sma
    history = _history(rows, sma_at, history_days)
    return {
        "status": STATUS_OK,
        "reason": None,
        "symbol": SYMBOL,
        "as_of": last_date.isoformat(),
        "close": _round2(last_close),
        "sma200": _round2(last_sma),
        "gap_pct": _round2(((last_close / last_sma) - 1.0) * 100.0),
        "gap_dollars": _round2(last_close - last_sma),
        "gate_open": gate_open,
        "state": "RISK_ON" if gate_open else "CASH",
        "rule_label": RULE_LABEL,
        "history": history,
        "history_days": history_days,
        "days_in_current_state": _days_in_current_state(rows, sma_at, gate_open),
        "bars": bars,
        "source": source,
        "display_only": True,
        "places_order": False,
    }


def _rolling_sma(rows: list[tuple[date, float]], window: int) -> list[float | None]:
    """Mean of each trailing window. Use fsum so 2-decimal rounding stays stable."""
    out: list[float | None] = [None] * len(rows)
    closes = [close for _stamp, close in rows]
    for idx in range(window - 1, len(rows)):
        out[idx] = math.fsum(closes[idx - window + 1 : idx + 1]) / float(window)
    return out


def _history(
    rows: list[tuple[date, float]],
    sma_at: list[float | None],
    history_days: int,
) -> list[dict[str, Any]]:
    start = max(SMA_WINDOW - 1, len(rows) - history_days)
    points: list[dict[str, Any]] = []
    for idx in range(start, len(rows)):
        sma = sma_at[idx]
        if sma is None or sma <= 0:
            continue
        stamp, close = rows[idx]
        points.append(
            {
                "date": stamp.isoformat(),
                "close": _round2(close),
                "sma200": _round2(sma),
                "gap_pct": _round2(((close / sma) - 1.0) * 100.0),
            }
        )
    return points


def _days_in_current_state(
    rows: list[tuple[date, float]],
    sma_at: list[float | None],
    gate_open: bool,
) -> int:
    count = 0
    for idx in range(len(rows) - 1, SMA_WINDOW - 2, -1):
        sma = sma_at[idx]
        if sma is None:
            break
        is_open = rows[idx][1] >= sma
        if is_open != gate_open:
            break
        count += 1
    return count


def _round2(value: float) -> float:
    rounded = round(float(value), 2)
    return 0.0 if rounded == 0.0 else rounded


def _load_price_rows(path: Path) -> list[tuple[date, float]] | None:
    suffix = path.suffix.lower()
    raw_rows: list[tuple[Any, Any]] = []
    try:
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    raw_rows.append(
                        (
                            row.get("date") or row.get("Date"),
                            row.get("close") or row.get("Close") or row.get("adjusted_close"),
                        )
                    )
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
            close_col = None
            for name in ("close", "Close", "adjusted_close", "Adj Close"):
                if name in frame.columns:
                    close_col = name
                    break
            if close_col is None:
                return None
            raw_rows = list(zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False))
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable IWM cache %s: %s", path.name, exc)
        return None

    parsed: list[tuple[date, float]] = []
    seen: set[str] = set()
    for stamp_raw, close_raw in raw_rows:
        stamp = _parse_bar_date(stamp_raw)
        close = _finite_close(close_raw)
        if stamp is None or close is None:
            return None
        key = stamp.isoformat()
        if key in seen:
            return None
        seen.add(key)
        parsed.append((stamp, close))
    parsed.sort(key=lambda item: item[0])
    return parsed


def _parse_bar_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if hasattr(value, "to_pydatetime"):
        try:
            converted = value.to_pydatetime()
        except Exception:
            converted = None
        if isinstance(converted, datetime):
            return converted.date()
        if isinstance(converted, date):
            return converted
    text = str(value or "").strip()
    if len(text) >= 10:
        try:
            parsed = date.fromisoformat(text[:10])
        except ValueError:
            return None
        return parsed if parsed.isoformat() == text[:10] else None
    return None


def _finite_close(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _path_forbidden(path: Path) -> bool:
    """Reject secret-like path components. Do not substring-match the whole path."""
    for part in Path(path).parts:
        lowered = str(part).lower()
        if lowered.startswith(".env") or lowered in FORBIDDEN_PATH_TOKENS:
            return True
        stem = lowered.split(".", 1)[0]
        if stem in FORBIDDEN_PATH_TOKENS:
            return True
    return False


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _is_regular_file(path: Path) -> bool:
    try:
        if _is_reparse_or_symlink(path):
            return False
        mode = path.lstat().st_mode
    except OSError:
        return False
    return stat.S_ISREG(mode)
