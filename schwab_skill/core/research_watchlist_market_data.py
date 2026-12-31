"""Cached watchlist market fields from the local compact EOD store.

Research-only. Reads dated split-adjusted closes for explicitly requested
tickers. Never fetches, never opens a broker session, never reads holdings,
``.env``, or secrets, and never defaults to operator disk. Tenant callers
fail closed with no local reads. Compact ``close`` is price-only, not
certified total return, not a trade recommendation, and not a promotion.
"""

from __future__ import annotations

import csv
import hashlib
import logging
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_watchlist_market_data_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_REJECTED = "rejected"

COMPACT_RELATIVE = Path("data") / "eodhd" / "compact"
ALLOWED_SCOPE_KEYS = frozenset({"compact_dir"})
PRICE_FOLDERS = ("eod", "eod_extra")
PRICE_FIELD = "close"
PRICE_BASIS = "split_adjusted_close"
BENCHMARK = "SPY"
HORIZONS = (1, 5, 20)
MAX_TICKERS = 24
MAX_PRICE_ROWS = 20_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
REPO_ROOT = Path(__file__).resolve().parents[2]
TRUSTED_COMPACT_ROOT = (REPO_ROOT / COMPACT_RELATIVE).resolve()

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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

CAVEATS: tuple[str, ...] = (
    "Price-only cached closes. Not a trade recommendation.",
    "Compact close is split-adjusted and is not certified total return.",
    "1/5/20 figures use matched SPY sessions only. Missing sessions are not filled.",
    "User-entered watchlist notes stay separate from these measured cache fields.",
    "Promotion stays false. This adapter does not place orders.",
)


def research_watchlist_market_data_contract() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "max_tickers": MAX_TICKERS,
        "cutoff": "exact YYYY-MM-DD",
        "compact_relative": COMPACT_RELATIVE.as_posix(),
        "price_folders": list(PRICE_FOLDERS),
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "benchmark": BENCHMARK,
        "horizons": list(HORIZONS),
        "price_only": True,
        "promotion": False,
        "places_order": False,
        "alias_guessing": False,
        "trusted_compact_root": TRUSTED_COMPACT_ROOT.as_posix(),
        "reject_reparse": True,
        "caveats": list(CAVEATS),
    }


def parse_iso_as_of(value: str | date | datetime | None) -> date | None:
    """Parse an exact YYYY-MM-DD cutoff. Datetimes and trailing junk are rejected."""
    if isinstance(value, datetime) or value is None:
        return None
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.isoformat() == text else None


def assemble_watchlist_market_data(
    tickers: Sequence[str] | None,
    as_of: str | date | datetime | None,
    scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
) -> dict[str, Any]:
    """Return cached closes and matched SPY-relative samples for user tickers."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _closed(
            {**envelope, "as_of": as_of},
            status=STATUS_INVALID,
            reason="invalid_as_of",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    requested, request_error = _normalize_request(tickers)
    if request_error:
        return _closed(envelope, status=STATUS_REJECTED, reason=request_error, authorized=True)
    compact_dir, scope_error = _resolve_scope(scope)
    if compact_dir is None:
        return _closed(
            envelope, status=STATUS_UNAVAILABLE, reason=scope_error or "data_scope_required", authorized=False
        )

    spy = _load_series(compact_dir, BENCHMARK, cutoff)
    spy_dates = list(spy.get("dates") or [])
    spy_stale = None
    if spy.get("close_date"):
        spy_stale = str(spy["close_date"]) < cutoff.isoformat()
    rows = [
        _measure_ticker(compact_dir, ticker, cutoff, spy=spy, spy_dates=spy_dates, spy_stale=spy_stale)
        for ticker in requested
    ]
    measured = sum(1 for row in rows if row.get("close") is not None)
    partial_rows = any(row.get("status") == STATUS_PARTIAL for row in rows)
    complete = measured == len(rows) and rows and not partial_rows and spy_stale is not True
    status = STATUS_OK if complete else (STATUS_PARTIAL if measured else STATUS_UNAVAILABLE)
    if not rows:
        status = STATUS_UNAVAILABLE
    return {
        **envelope,
        "status": status,
        "reason": None if measured else "no_measured_closes",
        "authorized": True,
        "tickers": requested,
        "count": len(rows),
        "measured_count": measured,
        "benchmark": {
            "ticker": BENCHMARK,
            "status": spy.get("status"),
            "reason": spy.get("reason"),
            "close_date": spy.get("close_date"),
            "stale": spy_stale,
            "missing": spy.get("missing"),
            "aligned_to": "cached_spy_session",
            "provenance": spy.get("provenance"),
        },
        "rows": rows,
        "price_only": True,
        "promotion": False,
        "places_order": False,
        "caveats": list(CAVEATS),
    }


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _envelope(*, audience: str, as_of: Any) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of if isinstance(as_of, str) else as_of,
        "price_only": True,
        "promotion": False,
        "places_order": False,
    }


def _closed(
    envelope: Mapping[str, Any],
    *,
    status: str,
    reason: str,
    authorized: bool = False,
) -> dict[str, Any]:
    return {
        **dict(envelope),
        "status": status,
        "reason": reason,
        "authorized": authorized,
        "tickers": [],
        "count": 0,
        "measured_count": 0,
        "benchmark": None,
        "rows": [],
        "caveats": list(CAVEATS),
    }


def _normalize_ticker(value: Any) -> str:
    if not isinstance(value, str) and not isinstance(value, int):
        return ""
    symbol = str(value).strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def _normalize_request(tickers: Sequence[str] | None) -> tuple[list[str], str | None]:
    if tickers is None:
        return [], "tickers_required"
    if isinstance(tickers, (str, bytes)) or not isinstance(tickers, Sequence):
        return [], "tickers_must_be_a_list"
    ordered: list[str] = []
    seen: set[str] = set()
    for item in tickers:
        symbol = _normalize_ticker(item)
        if not symbol:
            return [], "invalid_ticker"
        if symbol in seen:
            continue
        seen.add(symbol)
        ordered.append(symbol)
    if not ordered:
        return [], "tickers_required"
    if len(ordered) > MAX_TICKERS:
        return [], "ticker_cap_exceeded"
    return ordered, None


def _path_forbidden(path: Path) -> bool:
    lowered = str(path).replace("\\", "/").lower()
    return any(token in lowered for token in FORBIDDEN_PATH_TOKENS)


def _resolve_scope(scope: Mapping[str, Any] | None) -> tuple[Path | None, str | None]:
    if not isinstance(scope, Mapping) or not scope:
        return None, "data_scope_required"
    extra = set(scope) - ALLOWED_SCOPE_KEYS
    if extra:
        return None, "invalid_scope"
    raw = scope.get("compact_dir")
    if raw in (None, ""):
        return None, "data_scope_required"
    compact_dir = Path(str(raw))
    if not compact_dir.is_absolute() or ".." in compact_dir.parts:
        return None, "invalid_scope"
    if _path_forbidden(compact_dir) or _is_reparse_or_symlink(compact_dir):
        return None, "invalid_scope"
    try:
        resolved = compact_dir.resolve()
    except OSError:
        return None, "invalid_scope"
    if not resolved.is_dir() or _path_forbidden(resolved) or _is_reparse_or_symlink(resolved):
        return None, "invalid_scope"
    eod = resolved / "eod"
    if _is_reparse_or_symlink(eod) or not eod.is_dir():
        return None, "compact_eod_missing"
    extra_dir = resolved / "eod_extra"
    if extra_dir.exists() and (_is_reparse_or_symlink(extra_dir) or not extra_dir.is_dir()):
        return None, "invalid_scope"
    return resolved, None


def _safe_join(root: Path, *parts: str) -> Path | None:
    for part in parts:
        text = str(part)
        if not text or text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            return None
    try:
        candidate = root.joinpath(*parts)
        if _is_reparse_or_symlink(candidate):
            return None
        resolved = candidate.resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected compact root")
        return None
    if _path_forbidden(candidate) or _path_forbidden(resolved) or _is_reparse_or_symlink(resolved):
        return None
    if candidate.name != parts[-1]:
        return None
    return candidate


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


def _exact_child(folder: Path, filename: str) -> Path | None:
    if _is_reparse_or_symlink(folder) or not folder.is_dir():
        return None
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    if filename not in names:
        return None
    return folder / filename


def resolve_ticker_path(compact_dir: Path, ticker: str) -> tuple[Path | None, str | None]:
    """Return the exact compact file for ``ticker``. No alias guessing."""
    symbol = _normalize_ticker(ticker)
    if not symbol:
        return None, "invalid_ticker"
    matches: list[Path] = []
    for folder_name in PRICE_FOLDERS:
        folder = compact_dir / folder_name
        if folder.exists() and _is_reparse_or_symlink(folder):
            return None, "price_file_symlink"
        for suffix in (".parquet", ".csv"):
            filename = f"{symbol}{suffix}"
            original = _exact_child(folder, filename)
            if original is None:
                continue
            if original.name != filename:
                return None, "price_file_name_mismatch"
            if _is_reparse_or_symlink(original):
                return None, "price_file_symlink"
            candidate = _safe_join(compact_dir, folder_name, filename)
            if candidate is None:
                return None, "price_file_symlink"
            if not _is_regular_file(candidate):
                return None, "price_file_not_regular"
            matches.append(candidate)
    if not matches:
        return None, "price_file_missing"
    if len(matches) > 1:
        return None, "price_file_ambiguous"
    return matches[0], None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_bar_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if len(text) >= 10 and ISO_DATE_RE.fullmatch(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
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


def _load_price_rows(path: Path) -> list[tuple[date, float]] | None:
    suffix = path.suffix.lower()
    rows: list[tuple[Any, Any]] = []
    try:
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    rows.append((row.get("date") or row.get("Date"), row.get(PRICE_FIELD) or row.get("Close")))
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else frame.columns[0]
            close_col = PRICE_FIELD if PRICE_FIELD in frame.columns else "Close" if "Close" in frame.columns else None
            if close_col is None:
                return None
            rows = list(zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False))
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable price cache %s: %s", path.name, exc)
        return None
    parsed: list[tuple[date, float]] = []
    seen: set[str] = set()
    for stamp_raw, close_raw in rows:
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


def _load_series(compact_dir: Path, ticker: str, cutoff: date) -> dict[str, Any]:
    path, reason = resolve_ticker_path(compact_dir, ticker)
    empty: dict[str, Any] = {
        "ticker": ticker,
        "status": STATUS_UNAVAILABLE,
        "reason": reason or "price_file_missing",
        "dates": [],
        "closes": {},
        "close": None,
        "close_date": None,
        "stale": None,
        "missing": True,
        "provenance": None,
    }
    if path is None:
        return empty
    loaded = _load_price_rows(path)
    if loaded is None:
        empty["reason"] = "price_file_unreadable"
        return empty
    usable = [(stamp, close) for stamp, close in loaded if stamp <= cutoff]
    if not usable:
        empty["reason"] = "price_unavailable_on_or_before_cutoff"
        empty["provenance"] = _provenance(compact_dir, path)
        return empty
    closes = {stamp.isoformat(): close for stamp, close in usable}
    last_date, last_close = usable[-1]
    return {
        "ticker": ticker,
        "status": STATUS_OK,
        "reason": None,
        "dates": [stamp.isoformat() for stamp, _close in usable],
        "closes": closes,
        "close": last_close,
        "close_date": last_date.isoformat(),
        "stale": None,
        "missing": False,
        "provenance": _provenance(compact_dir, path),
        "future_excluded": sum(1 for stamp, _close in loaded if stamp > cutoff),
    }


def _provenance(compact_dir: Path, path: Path) -> dict[str, Any]:
    relpath = path.relative_to(compact_dir).as_posix()
    return {
        "relpath": relpath,
        "sha256": _sha256_file(path),
        "field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "corporate_action_equivalence_certified": False,
        "abspath_omitted": True,
    }


def _simple_return_pct(start: float | None, end: float | None) -> float | None:
    if start is None or end is None or start <= 0:
        return None
    value = (end / start - 1.0) * 100.0
    return value if math.isfinite(value) else None


def _horizon_sample(
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
    horizon: int,
) -> dict[str, Any]:
    payload = {
        "horizon": horizon,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "return_pct": None,
        "spy_return_pct": None,
        "vs_spy_pp": None,
        "window_start": None,
        "window_end": None,
        "n_matched_dates": 0,
        "required_dates": horizon + 1,
        "price_only": True,
    }
    if spy.get("status") != STATUS_OK or not spy_dates:
        payload["reason"] = spy.get("reason") or "spy_unavailable"
        return payload
    required = horizon + 1
    if len(spy_dates) < required:
        payload["reason"] = "incomplete_spy_history"
        return payload
    window = list(spy_dates[-required:])
    payload["window_start"] = window[0]
    payload["window_end"] = window[-1]
    closes: Any = series.get("closes") if isinstance(series.get("closes"), Mapping) else {}
    spy_closes: Any = spy.get("closes") if isinstance(spy.get("closes"), Mapping) else {}
    missing = [stamp for stamp in window if stamp not in closes]
    spy_missing = [stamp for stamp in window if stamp not in spy_closes]
    payload["n_matched_dates"] = required - len(missing)
    if spy_missing:
        payload["reason"] = "spy_window_gap"
        return payload
    if missing:
        payload["reason"] = "missing_matched_session"
        return payload
    ret = _simple_return_pct(closes[window[0]], closes[window[-1]])
    spy_ret = _simple_return_pct(spy_closes[window[0]], spy_closes[window[-1]])
    if ret is None or spy_ret is None:
        payload["reason"] = "invalid_close"
        return payload
    payload.update(
        {
            "status": STATUS_OK,
            "reason": None,
            "return_pct": ret,
            "spy_return_pct": spy_ret,
            "vs_spy_pp": ret - spy_ret,
            "n_matched_dates": required,
        }
    )
    return payload


def _measure_ticker(
    compact_dir: Path,
    ticker: str,
    cutoff: date,
    *,
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
    spy_stale: bool | None,
) -> dict[str, Any]:
    series = _load_series(compact_dir, ticker, cutoff)
    spy_last = spy.get("close_date")
    stale = None
    if series.get("close_date") and spy_last:
        stale = str(series["close_date"]) < str(spy_last)
    elif series.get("missing") is True:
        stale = None
    horizons = {str(horizon): _horizon_sample(series, spy, spy_dates, horizon) for horizon in HORIZONS}
    horizons_complete = all(horizons[str(horizon)].get("status") == STATUS_OK for horizon in HORIZONS)
    status = series.get("status")
    reason = series.get("reason")
    if status == STATUS_OK and (not horizons_complete or stale is True or spy_stale is True):
        status = STATUS_PARTIAL
        if not horizons_complete and reason is None:
            reason = "horizon_incomplete"
        elif stale is True and reason is None:
            reason = "stale_versus_cached_spy"
        elif spy_stale is True and reason is None:
            reason = "benchmark_stale_versus_cutoff"
    return {
        "ticker": ticker,
        "status": status,
        "reason": reason,
        "close": series.get("close"),
        "close_date": series.get("close_date"),
        "missing": bool(series.get("missing")),
        "stale": stale,
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "price_only": True,
        "horizons": horizons,
        "provenance": series.get("provenance"),
        "future_excluded": series.get("future_excluded", 0),
        "cutoff": cutoff.isoformat(),
    }
