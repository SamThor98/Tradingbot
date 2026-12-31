"""Descriptive historical tail-risk evidence from local vetted compact bars.

Research-only. Reads injected compact OHLC for an allowlisted ticker set and
the SPY session calendar. Never fetches, never opens a broker session, never
reads holdings, ``.env``, or secrets, and never defaults to operator disk.
Tenant callers fail closed with no local reads.

Statistics are historically observed overnight gaps, close-to-close tails,
downside excursions, and drawdowns on explicitly continuous matched series.
They are not a forward VaR guarantee, risk capacity, order size, causal
catalyst, alpha, or a trading recommendation. Missing bars are not filled.
Overnight open-versus-prior-close is used only when both fields share a
verified split basis; otherwise overnight metrics stay unavailable.
Promotion stays false.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import os
import re
import stat
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any

from core import research_compact_price_pins as price_pins

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_tail_risk_evidence_v1"
RENDERER_SCHEMA_ID = "research_tail_risk_evidence_renderer_v1"
FIXED_AS_OF = "2026-12-29"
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
PRICE_FIELD_CLOSE = "close"
PRICE_FIELD_OPEN = "open"
PRICE_FIELD_LOW = "low"
PRICE_BASIS = "split_adjusted_ohlc"
BENCHMARK = "SPY"
STUDY_TICKERS: tuple[str, ...] = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
ALLOWLIST: tuple[str, ...] = STUDY_TICKERS + (BENCHMARK,)

WINDOW_FULL = "full_matched"
WINDOW_252 = "sessions_252"
WINDOW_60 = "sessions_60"
DECLARED_WINDOWS: tuple[str, ...] = (WINDOW_FULL, WINDOW_252, WINDOW_60)
WINDOW_SPECS: dict[str, dict[str, Any]] = {
    WINDOW_FULL: {
        "kind": "all_matched_spy_sessions",
        "n_sessions": None,
        "n_closes": None,
        "n_adjacent_returns": None,
        "label": "all matched SPY closes / adjacent returns",
        "min_pairs": 252,
        "min_coverage": 0.98,
    },
    WINDOW_252: {
        "kind": "last_n_spy_sessions",
        "n_sessions": 252,
        "n_closes": 252,
        "n_adjacent_returns": 251,
        "label": "252 closes / 251 adjacent returns",
        "min_pairs": 200,
        "min_coverage": 0.98,
    },
    WINDOW_60: {
        "kind": "last_n_spy_sessions",
        "n_sessions": 60,
        "n_closes": 60,
        "n_adjacent_returns": 59,
        "label": "60 closes / 59 adjacent returns",
        "min_pairs": 50,
        "min_coverage": 0.98,
    },
}

TAIL_FRACTION = 0.05
SHOCK_PCT = -5.0
RELATIVE_SHOCK_PP = -5.0
SPLIT_JUMP_RATIO = 3.0
MAX_TICKERS = 5
MAX_PRICE_ROWS = 20_000
MAX_PRICE_FILE_BYTES = 2_000_000
MAX_FLAGGED_BYTES = 16_384
MAX_README_BYTES = 16_384
MAX_BUILD_SUMMARY_BYTES = 64_000
MAX_BASIS_BYTES = 4_096
MAX_CIK_BYTES = 1_000_000
MAX_CIK_ROWS = 20_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
REPO_ROOT = Path(__file__).resolve().parents[2]
TRUSTED_COMPACT_ROOT = (REPO_ROOT / COMPACT_RELATIVE).resolve()
REVIEWED_SPY_SHA256 = "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94"
REVIEWED_SPY_BYTES = 184996
REVIEWED_FLAGGED_SHA256 = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9"
REVIEWED_FLAGGED_BYTES = 277
REVIEWED_README_SHA256 = "0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a"
REVIEWED_README_BYTES = 1438
REVIEWED_BUILD_SUMMARY_SHA256 = "7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d"
REVIEWED_BUILD_SUMMARY_BYTES = 7293
REVIEWED_CIK_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
REVIEWED_CIK_BYTES = 246697
REVIEWED_SOURCE_SHA256: dict[str, str] = {
    "AAPL": "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93",
    "NVDA": "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7",
    "CVX": "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7",
    "CAT": "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8",
    "WMT": "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f",
    "SPY": REVIEWED_SPY_SHA256,
}
REVIEWED_SOURCE_BYTES: dict[str, int] = {
    "AAPL": 248554,
    "NVDA": 231807,
    "CVX": 174602,
    "CAT": 188439,
    "WMT": 231606,
    "SPY": REVIEWED_SPY_BYTES,
}
REVIEWED_CIK: dict[str, str] = {
    "AAPL": "0000320193",
    "NVDA": "0001045810",
    "CVX": "0000093410",
    "CAT": "0000018230",
    "WMT": "0000104169",
}
STRONG_IDENTITY_HOW = frozenset({"symbol+name", "name_exact"})
MASTER_FLAG_TRUE = "true"
MASTER_FLAG_FALSE = "false"
FLAGGED_FILE = "price_jump_flagged.txt"
README_FILE = "README.md"
BUILD_SUMMARY_FILE = "build_summary.json"
CIK_MAP_FILE = "cik_map.csv"
BASIS_FILE = "price_basis.json"
SPLIT_BASIS_TOKEN = "split_adjusted"
TAIL_METHOD = "worst_floor_fraction_order_statistics"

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
    "Historically observed descriptive statistics only. Not a forward VaR guarantee.",
    "Not risk capacity, order size, a causal catalyst, alpha, or a trading recommendation.",
    "Compact OHLC is split-adjusted price, not certified dividend total return.",
    "Matched consecutive SPY sessions only. Missing bars are not filled. Zero return is not missing.",
    "Overnight open versus prior close is used only when both share a verified split basis.",
    "SPY calendar holes that skip a ticker session are not treated as one-day moves.",
    "Worst-tail means use floor(0.05*n) order statistics and are not labeled exact 5% unless that count equals 5%.",
    "Max drawdown is the longest contiguous matched segment, not a spliced whole-window path.",
    "Historic close-price tails are not VaR.",
    "Correlations are out of scope for this study.",
    "Promotion stays false. This adapter does not place orders.",
)


def research_tail_risk_evidence_contract() -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience_default": AUDIENCE_TENANT,
        "tenant_reads_disk": False,
        "study_tickers": list(STUDY_TICKERS),
        "allowlist": list(ALLOWLIST),
        "benchmark": BENCHMARK,
        "windows": {name: dict(spec) for name, spec in WINDOW_SPECS.items()},
        "tail_fraction": TAIL_FRACTION,
        "shock_pct": SHOCK_PCT,
        "relative_shock_pp": RELATIVE_SHOCK_PP,
        "cutoff": "exact YYYY-MM-DD",
        "fixed_as_of": FIXED_AS_OF,
        "compact_relative": COMPACT_RELATIVE.as_posix(),
        "price_basis": PRICE_BASIS,
        "forward_fill": False,
        "overnight_requires_same_split_basis": True,
        "tail_method": TAIL_METHOD,
        "exact_five_percent_claimed": False,
        "max_drawdown_scope": "longest_contiguous_segment",
        "forward_var": False,
        "historic_close_price_tails": True,
        "risk_capacity": False,
        "order_size": False,
        "alpha": False,
        "promotion": False,
        "places_order": False,
        "correlations": False,
        "trusted_compact_root": TRUSTED_COMPACT_ROOT.as_posix(),
        "reject_reparse": True,
        "identity_required": True,
        "identity_basis": "latest_known_cik_map",
        "reviewed_cik": dict(REVIEWED_CIK),
        "trusted_basis_sources": ["README.md", "build_summary.json"],
        "trusted_sidecar_ignored": True,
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


def assemble_tail_risk_evidence(
    tickers: Sequence[str] | None = None,
    as_of: str | date | datetime | None = None,
    scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    windows: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return historically observed tail statistics for allowlisted tickers."""
    role = _audience(audience)
    envelope = _envelope(audience=role, as_of=as_of)
    if role not in ALLOWED_AUDIENCES:
        return _closed(envelope, status=STATUS_INVALID, reason="invalid_audience")
    if role != AUDIENCE_OPERATOR:
        return _closed(envelope, status=STATUS_UNAVAILABLE, reason="tenant_local_reads_forbidden")
    cutoff = parse_iso_as_of(as_of)
    if cutoff is None:
        return _closed(
            {**envelope, "as_of": as_of if isinstance(as_of, str) else None},
            status=STATUS_INVALID,
            reason="invalid_as_of",
            authorized=True,
        )
    envelope = _envelope(audience=role, as_of=cutoff.isoformat())
    if cutoff.isoformat() != FIXED_AS_OF:
        return _closed(envelope, status=STATUS_INVALID, reason="as_of_must_be_fixed_cutoff", authorized=True)
    requested, request_error = _normalize_request(tickers)
    if request_error:
        return _closed(envelope, status=STATUS_REJECTED, reason=request_error, authorized=True)
    window_names, window_error = _normalize_windows(windows)
    if window_error:
        return _closed(envelope, status=STATUS_REJECTED, reason=window_error, authorized=True)
    compact_dir, scope_error = _resolve_scope(scope)
    if compact_dir is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=scope_error or "data_scope_required",
            authorized=False,
        )

    trusted = compact_dir == TRUSTED_COMPACT_ROOT
    if trusted:
        pin_error = _pin_trusted_receipts(compact_dir)
        if pin_error:
            return _closed(envelope, status=STATUS_REJECTED, reason=pin_error, authorized=True)
    flagged, flagged_prov, flagged_error = _load_flagged(compact_dir, trusted=trusted)
    if flagged is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=flagged_error or "flagged_unreadable",
            authorized=True,
        )
    if BENCHMARK in flagged:
        return _closed(envelope, status=STATUS_REJECTED, reason="spy_flagged", authorized=True)

    cik_map, cik_prov, cik_error = _load_cik_map(compact_dir, trusted=trusted)
    if cik_map is None:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=cik_error or "cik_map_unreadable",
            authorized=True,
        )

    basis = _verify_price_basis(compact_dir, trusted=trusted)
    spy = _load_bars(compact_dir, BENCHMARK, cutoff)
    if spy.get("status") != STATUS_OK:
        return _closed(
            envelope,
            status=STATUS_UNAVAILABLE,
            reason=str(spy.get("reason") or "spy_unavailable"),
            authorized=True,
        )
    spy_prov = spy.get("provenance") if isinstance(spy.get("provenance"), Mapping) else {}
    if trusted:
        pin_check = price_pins.check_price_pin(BENCHMARK, spy_prov or None, series_reason=str(spy.get("reason") or "") or None, compact_dir=compact_dir)
        if not pin_check.ok:
            return _closed_pin(envelope, pin_check)

    spy_dates = list(spy.get("dates") or [])
    spy_last = spy.get("close_date")
    if not spy_last or parse_iso_as_of(str(spy_last)) is None or str(spy_last) > cutoff.isoformat():
        return _closed(envelope, status=STATUS_INVALID, reason="spy_dates_invalid", authorized=True)
    benchmark_stale = str(spy_last) < cutoff.isoformat()

    calendar_series: dict[str, dict[str, Any]] = {}
    calendar_holes: set[str] = set()
    spy_date_set = set(spy_dates)
    for ticker in STUDY_TICKERS:
        series = _load_bars(compact_dir, ticker, cutoff)
        calendar_series[ticker] = series
        if trusted:
            pin_check = _pin_trusted_ticker_check(ticker, series, compact_dir=compact_dir)
            if not pin_check.ok:
                return _closed_pin(envelope, pin_check)
        for stamp in series.get("dates") or []:
            if stamp not in spy_date_set:
                calendar_holes.add(str(stamp))

    hole_list = sorted(calendar_holes)
    rows = [
        _measure_ticker(
            ticker,
            cutoff,
            series=calendar_series[ticker],
            spy=spy,
            spy_dates=spy_dates,
            spy_stale=benchmark_stale,
            flagged=flagged,
            basis=basis,
            windows=window_names,
            calendar_holes=hole_list,
            identity=_identity_record(ticker, cik_map),
        )
        for ticker in requested
    ]
    benchmark = _measure_benchmark(
        spy,
        spy_dates=spy_dates,
        cutoff=cutoff,
        stale=benchmark_stale,
        basis=basis,
        windows=window_names,
        calendar_holes=hole_list,
    )

    measured = sum(
        1 for row in rows if row.get("status") in {STATUS_OK, STATUS_PARTIAL} and row.get("n_close_sessions")
    )
    any_partial = any(row.get("status") == STATUS_PARTIAL for row in rows) or benchmark.get("status") == STATUS_PARTIAL
    any_unavailable = any(row.get("status") in {STATUS_UNAVAILABLE, STATUS_REJECTED, STATUS_INVALID} for row in rows)
    if measured == 0:
        status = STATUS_UNAVAILABLE
        reason = "no_measured_tickers"
    elif any_partial or any_unavailable or benchmark_stale:
        status = STATUS_PARTIAL
        reason = "partial_coverage_or_stale"
    else:
        status = STATUS_OK
        reason = None
    return {
        **envelope,
        "status": status,
        "reason": reason,
        "authorized": True,
        "tickers": requested,
        "windows": window_names,
        "window_specs": {name: dict(WINDOW_SPECS[name]) for name in window_names},
        "count": len(rows),
        "measured_count": measured,
        "price_basis": basis,
        "flagged": flagged_prov,
        "cik_map": cik_prov,
        "identity_basis": "latest_known_cik_map",
        "calendar_holes": hole_list,
        "calendar_universe": list(STUDY_TICKERS),
        "fixed_as_of": FIXED_AS_OF,
        "forward_fill": False,
        "forward_var": False,
        "historic_close_price_tails": True,
        "risk_capacity": False,
        "order_size": False,
        "alpha": False,
        "correlations": False,
        "benchmark": benchmark,
        "rows": rows,
        "price_only": True,
        "promotion": False,
        "places_order": False,
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
        "pin_state": "ok" if not trusted else "ok",
        "reverify_required": False,
        **(price_pins.manifest_summary() if trusted else {}),
        **({"pin_manifest_sources": price_pins.active_manifest_sources()} if trusted else {}),
        "renderer": tail_risk_renderer_view(
            {
                "status": status,
                "reason": reason,
                "as_of": cutoff.isoformat(),
                "calendar_holes": hole_list,
                "rows": rows,
                "benchmark": benchmark,
                "forward_var": False,
                "promotion": False,
                "places_order": False,
            }
        ),
    }


def _audience(audience: str) -> str:
    text = str(audience or AUDIENCE_TENANT).strip().lower()
    return text if text in ALLOWED_AUDIENCES else "invalid"


def _envelope(*, audience: str, as_of: Any) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of if isinstance(as_of, str) else as_of,
        "price_only": True,
        "forward_var": False,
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
        "reverify_required": False,
        "pin_state": "ok",
        "tickers": [],
        "windows": [],
        "count": 0,
        "measured_count": 0,
        "benchmark": None,
        "rows": [],
        "calendar_holes": [],
        "forward_fill": False,
        "correlations": False,
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }


def _normalize_ticker(value: Any) -> str:
    if not isinstance(value, str) and not isinstance(value, int):
        return ""
    symbol = str(value).strip().upper()
    return symbol if TICKER_RE.fullmatch(symbol) else ""


def _normalize_request(tickers: Sequence[str] | None) -> tuple[list[str], str | None]:
    source: Sequence[str] = STUDY_TICKERS if tickers is None else tickers
    if isinstance(source, (str, bytes)) or not isinstance(source, Sequence):
        return [], "tickers_must_be_a_list"
    ordered: list[str] = []
    seen: set[str] = set()
    for item in source:
        symbol = _normalize_ticker(item)
        if not symbol:
            return [], "invalid_ticker"
        if symbol == BENCHMARK:
            return [], "benchmark_not_a_study_ticker"
        if symbol not in STUDY_TICKERS:
            return [], "ticker_not_allowlisted"
        if symbol in seen:
            continue
        seen.add(symbol)
        ordered.append(symbol)
    if not ordered:
        return [], "tickers_required"
    if len(ordered) > MAX_TICKERS:
        return [], "ticker_cap_exceeded"
    return ordered, None


def _normalize_windows(windows: Sequence[str] | None) -> tuple[list[str], str | None]:
    source: Sequence[str] = DECLARED_WINDOWS if windows is None else windows
    if isinstance(source, (str, bytes)) or not isinstance(source, Sequence):
        return [], "windows_must_be_a_list"
    ordered: list[str] = []
    seen: set[str] = set()
    for item in source:
        name = str(item or "").strip()
        if name not in WINDOW_SPECS:
            return [], "window_not_declared"
        if name in seen:
            continue
        seen.add(name)
        ordered.append(name)
    if not ordered:
        return [], "windows_required"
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


def _read_bounded_text(path: Path, max_bytes: int) -> str | None:
    try:
        size = path.stat().st_size
    except OSError:
        return None
    if size > max_bytes:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _pin_trusted_file(path: Path | None, *, sha256: str, size: int, reason: str) -> str | None:
    if path is None or not _is_regular_file(path):
        return reason
    try:
        actual_size = path.stat().st_size
    except OSError:
        return reason
    if actual_size != size or _sha256_file(path) != sha256:
        return reason
    return None


def _pin_trusted_receipts(compact_dir: Path) -> str | None:
    checks = (
        (_safe_join(compact_dir, README_FILE), REVIEWED_README_SHA256, REVIEWED_README_BYTES, "readme_hash_mismatch"),
        (
            _safe_join(compact_dir, BUILD_SUMMARY_FILE),
            REVIEWED_BUILD_SUMMARY_SHA256,
            REVIEWED_BUILD_SUMMARY_BYTES,
            "build_summary_hash_mismatch",
        ),
        (
            _safe_join(compact_dir, FLAGGED_FILE),
            REVIEWED_FLAGGED_SHA256,
            REVIEWED_FLAGGED_BYTES,
            "flagged_hash_mismatch",
        ),
        (_safe_join(compact_dir, CIK_MAP_FILE), REVIEWED_CIK_SHA256, REVIEWED_CIK_BYTES, "cik_map_hash_mismatch"),
    )
    for path, digest, size, reason in checks:
        error = _pin_trusted_file(path, sha256=digest, size=size, reason=reason)
        if error:
            return error
    return None


def _pin_trusted_ticker_check(
    ticker: str, series: Mapping[str, Any], *, compact_dir: Path | None = None
) -> price_pins.PinCheck:
    provenance = series.get("provenance") if isinstance(series.get("provenance"), Mapping) else None
    return price_pins.check_price_pin(
        ticker,
        provenance,
        series_reason=str(series.get("reason") or "") or None,
        compact_dir=compact_dir,
    )


def _closed_pin(envelope: Mapping[str, Any], check: price_pins.PinCheck) -> dict[str, Any]:
    missing = check.state in {price_pins.PIN_MISSING, "price_file_unavailable"}
    status = STATUS_UNAVAILABLE if missing else STATUS_REJECTED
    payload = _closed(envelope, status=status, reason=price_pins.closed_reason_for(check), authorized=True)
    payload.update(price_pins.pin_fields(check))
    return payload


def _load_flagged(compact_dir: Path, *, trusted: bool) -> tuple[set[str] | None, dict[str, Any], str | None]:
    path = _safe_join(compact_dir, FLAGGED_FILE)
    empty_prov = {"relpath": FLAGGED_FILE, "present": False, "sha256": None, "bytes": None}
    if path is None or not _is_regular_file(path):
        if trusted:
            return None, empty_prov, "flagged_file_missing"
        return set(), empty_prov, None
    try:
        size = path.stat().st_size
    except OSError:
        return None, empty_prov, "flagged_unreadable"
    if size > MAX_FLAGGED_BYTES:
        return None, empty_prov, "flagged_too_large"
    digest = _sha256_file(path)
    if trusted and (size != REVIEWED_FLAGGED_BYTES or digest != REVIEWED_FLAGGED_SHA256):
        return None, empty_prov, "flagged_hash_mismatch"
    text = _read_bounded_text(path, MAX_FLAGGED_BYTES)
    if text is None:
        return None, empty_prov, "flagged_unreadable"
    exact: set[str] = set()
    for line in text.splitlines():
        token = line.strip()
        if not token or token.startswith("#"):
            continue
        ticker = _normalize_ticker(token.split()[0])
        if ticker:
            exact.add(ticker)
    provenance = {
        "relpath": FLAGGED_FILE,
        "present": True,
        "sha256": digest,
        "bytes": size,
        "count": len(exact),
        "abspath_omitted": True,
    }
    return exact, provenance, None


def _load_cik_map(
    compact_dir: Path, *, trusted: bool
) -> tuple[dict[str, dict[str, str]] | None, dict[str, Any], str | None]:
    path = _safe_join(compact_dir, CIK_MAP_FILE)
    empty_prov = {"relpath": CIK_MAP_FILE, "present": False, "sha256": None, "bytes": None}
    if path is None or not _is_regular_file(path):
        return None, empty_prov, "cik_map_missing"
    try:
        size = path.stat().st_size
    except OSError:
        return None, empty_prov, "cik_map_unreadable"
    if size > MAX_CIK_BYTES:
        return None, empty_prov, "cik_map_too_large"
    digest = _sha256_file(path)
    if trusted and (size != REVIEWED_CIK_BYTES or digest != REVIEWED_CIK_SHA256):
        return None, empty_prov, "cik_map_hash_mismatch"
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = {str(name or "").strip() for name in (reader.fieldnames or [])}
            required = {"code", "cik", "how", "delisted", "active_now"}
            if not required.issubset(headers):
                return None, empty_prov, "cik_map_schema_invalid"
            out: dict[str, dict[str, str]] = {}
            for idx, raw in enumerate(reader):
                if idx >= MAX_CIK_ROWS:
                    return None, empty_prov, "cik_map_too_large"
                ticker = _normalize_ticker(raw.get("code"))
                if not ticker:
                    continue
                if ticker in out:
                    return None, empty_prov, "cik_map_duplicate"
                out[ticker] = {
                    "cik": str(raw.get("cik") or "").strip(),
                    "how": str(raw.get("how") or "").strip().lower(),
                    "delisted": str(raw.get("delisted") or "").strip(),
                    "active_now": str(raw.get("active_now") or "").strip(),
                }
    except OSError:
        return None, empty_prov, "cik_map_unreadable"
    provenance = {
        "relpath": CIK_MAP_FILE,
        "present": True,
        "sha256": digest,
        "bytes": size,
        "count": len(out),
        "abspath_omitted": True,
        "hashes_pinned": trusted,
    }
    return out, provenance, None


def _identity_reason(ticker: str, cik_map: Mapping[str, Mapping[str, str]]) -> str | None:
    if ticker == BENCHMARK:
        return None
    if ticker not in STUDY_TICKERS:
        return "ticker_not_allowlisted"
    expected_cik = REVIEWED_CIK.get(ticker)
    if not expected_cik:
        return "identity_cik_unpinned"
    record = cik_map.get(ticker)
    if record is None:
        return "identity_cik_row_missing"
    how = str(record.get("how") or "")
    cik = str(record.get("cik") or "")
    active = str(record.get("active_now") or "").strip().lower()
    delisted = str(record.get("delisted") or "").strip().lower()
    if how == "ambiguous":
        return "identity_ambiguous"
    if how == "unmatched" or not cik:
        return "identity_unresolved"
    if how not in STRONG_IDENTITY_HOW:
        return "identity_weak_mapping"
    if cik != expected_cik:
        return "identity_cik_mismatch"
    if active not in {MASTER_FLAG_TRUE, MASTER_FLAG_FALSE} or delisted not in {MASTER_FLAG_TRUE, MASTER_FLAG_FALSE}:
        return "identity_master_flags_invalid"
    if active == MASTER_FLAG_TRUE and delisted == MASTER_FLAG_TRUE:
        return "identity_master_contradiction"
    if active != MASTER_FLAG_TRUE or delisted != MASTER_FLAG_FALSE:
        return "identity_master_inactive"
    return None


def _identity_record(ticker: str, cik_map: Mapping[str, Mapping[str, str]]) -> dict[str, Any]:
    if ticker == BENCHMARK:
        return {
            "ticker": ticker,
            "required": False,
            "basis": "benchmark_session_calendar",
            "status": STATUS_OK,
            "reason": None,
            "cik": None,
        }
    reason = _identity_reason(ticker, cik_map)
    record = cik_map.get(ticker) if isinstance(cik_map.get(ticker), Mapping) else {}
    return {
        "ticker": ticker,
        "required": True,
        "basis": "latest_known_cik_map",
        "status": STATUS_OK if reason is None else STATUS_REJECTED,
        "reason": reason,
        "cik": record.get("cik") if reason is None else record.get("cik") or None,
        "how": record.get("how") or None,
        "active_now": record.get("active_now") or None,
        "delisted": record.get("delisted") or None,
        "reviewed_cik": REVIEWED_CIK.get(ticker),
    }


def _verify_price_basis(compact_dir: Path, *, trusted: bool) -> dict[str, Any]:
    payload = {
        "open_basis": None,
        "high_basis": None,
        "low_basis": None,
        "close_basis": None,
        "same_split_basis": False,
        "overnight_usable": False,
        "downside_low_usable": False,
        "verified_from": None,
        "reason": "overnight_price_basis_unverified",
        "hashes_pinned": False,
        "sources": [],
    }
    sidecar = _safe_join(compact_dir, BASIS_FILE)
    sidecar_present = sidecar is not None and _is_regular_file(sidecar)
    if trusted:
        payload["sidecar_ignored"] = sidecar_present
        payload["sidecar_present"] = sidecar_present
    elif sidecar_present:
        parsed = _parse_basis_sidecar(sidecar)
        payload["sources"].append(_file_receipt(compact_dir, sidecar, MAX_BASIS_BYTES))
        if parsed is None:
            payload["reason"] = "price_basis_sidecar_invalid"
            return payload
        payload.update(parsed)
        payload["verified_from"] = BASIS_FILE
        payload["hashes_pinned"] = False
        payload["sidecar_ignored"] = False
        return payload

    readme = _safe_join(compact_dir, README_FILE)
    summary = _safe_join(compact_dir, BUILD_SUMMARY_FILE)
    readme_text = None
    summary_basis = None
    readme_receipt = None
    summary_receipt = None
    if readme is not None and _is_regular_file(readme):
        readme_receipt = _file_receipt(compact_dir, readme, MAX_README_BYTES)
        payload["sources"].append(readme_receipt)
        readme_text = _read_bounded_text(readme, MAX_README_BYTES)
    if summary is not None and _is_regular_file(summary):
        summary_receipt = _file_receipt(compact_dir, summary, MAX_BUILD_SUMMARY_BYTES)
        payload["sources"].append(summary_receipt)
        raw = _read_bounded_text(summary, MAX_BUILD_SUMMARY_BYTES)
        if raw is not None:
            try:
                loaded = json.loads(raw)
            except json.JSONDecodeError:
                loaded = None
            if isinstance(loaded, Mapping):
                summary_basis = str(loaded.get("price_basis") or "")
    readme_hash_ok = bool(
        readme_receipt
        and readme_receipt.get("sha256") == REVIEWED_README_SHA256
        and readme_receipt.get("bytes") == REVIEWED_README_BYTES
    )
    summary_hash_ok = bool(
        summary_receipt
        and summary_receipt.get("sha256") == REVIEWED_BUILD_SUMMARY_SHA256
        and summary_receipt.get("bytes") == REVIEWED_BUILD_SUMMARY_BYTES
    )
    readme_ok = bool(
        readme_text
        and "open/high/low/close are split-adjusted" in readme_text
        and "not dividend-adjusted" in readme_text
    )
    summary_ok = bool(
        summary_basis
        and "split-adjusted" in summary_basis
        and "OHLC" in summary_basis
        and "not dividend-adjusted" in summary_basis
    )
    if not (readme_hash_ok and summary_hash_ok):
        payload["reason"] = (
            "compact_basis_hash_mismatch"
            if (readme_receipt or summary_receipt)
            else ("overnight_price_basis_unverified")
        )
        return payload
    if not (readme_ok and summary_ok):
        payload["reason"] = "compact_basis_unverified"
        return payload
    if readme_hash_ok and summary_hash_ok and readme_ok and summary_ok:
        payload.update(
            {
                "open_basis": SPLIT_BASIS_TOKEN,
                "high_basis": SPLIT_BASIS_TOKEN,
                "low_basis": SPLIT_BASIS_TOKEN,
                "close_basis": SPLIT_BASIS_TOKEN,
                "same_split_basis": True,
                "overnight_usable": True,
                "downside_low_usable": True,
                "verified_from": "pinned_readme_and_build_summary",
                "reason": None,
                "hashes_pinned": True,
            }
        )
        return payload
    return payload


def _parse_basis_sidecar(path: Path) -> dict[str, Any] | None:
    raw = _read_bounded_text(path, MAX_BASIS_BYTES)
    if raw is None:
        return None
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(loaded, Mapping):
        return None
    open_basis = str(loaded.get("open_basis") or "").strip()
    high_basis = str(loaded.get("high_basis") or "").strip()
    low_basis = str(loaded.get("low_basis") or "").strip()
    close_basis = str(loaded.get("close_basis") or "").strip()
    declared_same = loaded.get("same_split_basis") is True
    same = (
        declared_same
        and open_basis == SPLIT_BASIS_TOKEN
        and close_basis == SPLIT_BASIS_TOKEN
        and open_basis == close_basis
    )
    low_same = same and low_basis == SPLIT_BASIS_TOKEN
    return {
        "open_basis": open_basis or None,
        "high_basis": high_basis or None,
        "low_basis": low_basis or None,
        "close_basis": close_basis or None,
        "same_split_basis": same,
        "overnight_usable": same,
        "downside_low_usable": low_same,
        "reason": None if same else "overnight_price_basis_mismatch",
    }


def _file_receipt(compact_dir: Path, path: Path, max_bytes: int) -> dict[str, Any]:
    try:
        size = path.stat().st_size
    except OSError:
        size = None
    digest = _sha256_file(path) if size is not None and size <= max_bytes else None
    try:
        relpath = path.relative_to(compact_dir).as_posix()
    except ValueError:
        relpath = path.name
    return {
        "relpath": relpath,
        "sha256": digest,
        "bytes": size,
        "abspath_omitted": True,
    }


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


def _finite_positive(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def _optional_positive(value: Any) -> tuple[float | None, bool]:
    """Return (price, missing). Zero and non-positive are invalid, not measured zero."""
    if value is None or value == "":
        return None, True
    number = _finite_positive(value)
    if number is None:
        return None, False
    return number, False


def _load_bars(compact_dir: Path, ticker: str, cutoff: date) -> dict[str, Any]:
    path, reason = resolve_ticker_path(compact_dir, ticker)
    empty = {
        "ticker": ticker,
        "status": STATUS_UNAVAILABLE,
        "reason": reason or "price_file_missing",
        "dates": [],
        "bars": {},
        "close": None,
        "close_date": None,
        "missing": True,
        "provenance": None,
        "future_excluded": 0,
        "open_missing_count": 0,
        "low_missing_count": 0,
    }
    if path is None:
        return empty
    try:
        size = path.stat().st_size
    except OSError:
        empty["reason"] = "price_file_unreadable"
        return empty
    if size > MAX_PRICE_FILE_BYTES:
        empty["status"] = STATUS_REJECTED
        empty["reason"] = "price_file_too_large"
        return empty
    loaded = _load_price_rows(path)
    if loaded is None:
        empty["status"] = STATUS_INVALID
        empty["reason"] = "price_file_unreadable"
        return empty
    usable = [row for row in loaded if row["date"] <= cutoff]
    future_excluded = sum(1 for row in loaded if row["date"] > cutoff)
    provenance = _provenance(compact_dir, path)
    if not usable:
        empty["reason"] = "price_unavailable_on_or_before_cutoff"
        empty["provenance"] = provenance
        empty["future_excluded"] = future_excluded
        return empty
    bars = {row["date"].isoformat(): row for row in usable}
    last = usable[-1]
    return {
        "ticker": ticker,
        "status": STATUS_OK,
        "reason": None,
        "dates": [row["date"].isoformat() for row in usable],
        "bars": bars,
        "close": last["close"],
        "close_date": last["date"].isoformat(),
        "missing": False,
        "provenance": provenance,
        "future_excluded": future_excluded,
        "open_missing_count": sum(1 for row in usable if row.get("open") is None),
        "low_missing_count": sum(1 for row in usable if row.get("low") is None),
        "open_invalid_count": sum(1 for row in usable if row.get("open_invalid")),
        "low_invalid_count": sum(1 for row in usable if row.get("low_invalid")),
        "ohlc_quarantine_count": sum(1 for row in usable if row.get("ohlc_quarantined")),
    }


def _load_price_rows(path: Path) -> list[dict[str, Any]] | None:
    suffix = path.suffix.lower()
    raw_rows: list[tuple[Any, Any, Any, Any, Any]] = []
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
                            row.get("open") or row.get("Open"),
                            row.get("high") or row.get("High"),
                            row.get("low") or row.get("Low"),
                            row.get(PRICE_FIELD_CLOSE) or row.get("Close"),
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
            close_col = (
                PRICE_FIELD_CLOSE
                if PRICE_FIELD_CLOSE in frame.columns
                else "Close"
                if "Close" in frame.columns
                else None
            )
            if close_col is None:
                return None
            open_col = "open" if "open" in frame.columns else "Open" if "Open" in frame.columns else None
            high_col = "high" if "high" in frame.columns else "High" if "High" in frame.columns else None
            low_col = "low" if "low" in frame.columns else "Low" if "Low" in frame.columns else None
            opens = frame[open_col].tolist() if open_col else [None] * len(frame)
            highs = frame[high_col].tolist() if high_col else [None] * len(frame)
            lows = frame[low_col].tolist() if low_col else [None] * len(frame)
            raw_rows = list(zip(frame[date_col].tolist(), opens, highs, lows, frame[close_col].tolist(), strict=False))
        else:
            return None
    except Exception as exc:
        LOG.warning("Unreadable price cache %s: %s", path.name, exc)
        return None
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for stamp_raw, open_raw, high_raw, low_raw, close_raw in raw_rows:
        stamp = _parse_bar_date(stamp_raw)
        close = _finite_positive(close_raw)
        if stamp is None or close is None:
            return None
        key = stamp.isoformat()
        if key in seen:
            return None
        seen.add(key)
        open_px, open_missing = _optional_positive(open_raw)
        high_px, high_missing = _optional_positive(high_raw)
        low_px, low_missing = _optional_positive(low_raw)
        quarantined = not _ohlc_consistent(open_px, high_px, low_px, close)
        parsed.append(
            {
                "date": stamp,
                "open": None if quarantined else open_px,
                "high": None if quarantined else high_px,
                "low": None if quarantined else low_px,
                "close": close,
                "open_missing": open_missing,
                "high_missing": high_missing,
                "low_missing": low_missing,
                "open_invalid": (not open_missing) and open_px is None,
                "high_invalid": (not high_missing) and high_px is None,
                "low_invalid": (not low_missing) and low_px is None,
                "ohlc_quarantined": quarantined,
            }
        )
    parsed.sort(key=lambda item: item["date"])
    return parsed


def _provenance(compact_dir: Path, path: Path) -> dict[str, Any]:
    relpath = path.relative_to(compact_dir).as_posix()
    return {
        "relpath": relpath,
        "sha256": _sha256_file(path),
        "bytes": path.stat().st_size,
        "close_field": PRICE_FIELD_CLOSE,
        "open_field": PRICE_FIELD_OPEN,
        "low_field": PRICE_FIELD_LOW,
        "price_basis": PRICE_BASIS,
        "corporate_action_equivalence_certified": False,
        "abspath_omitted": True,
    }


def _ohlc_consistent(open_px: float | None, high_px: float | None, low_px: float | None, close: float) -> bool:
    if high_px is not None and low_px is not None and high_px < low_px:
        return False
    if low_px is not None and close < low_px:
        return False
    if high_px is not None and close > high_px:
        return False
    if open_px is not None and low_px is not None and open_px < low_px:
        return False
    if open_px is not None and high_px is not None and open_px > high_px:
        return False
    return True


def _split_like(ratio: float | None) -> bool:
    return ratio is not None and (ratio >= SPLIT_JUMP_RATIO or ratio <= 1.0 / SPLIT_JUMP_RATIO)


def _pct_change(start: float | None, end: float | None) -> float | None:
    if start is None or end is None or start <= 0:
        return None
    value = (end / start - 1.0) * 100.0
    return value if math.isfinite(value) else None


def _window_spy_dates(spy_dates: Sequence[str], spec: Mapping[str, Any]) -> list[str]:
    if spec.get("kind") == "last_n_spy_sessions":
        count = int(spec.get("n_sessions") or 0)
        if count <= 0 or len(spy_dates) < count:
            return list(spy_dates)
        return list(spy_dates[-count:])
    return list(spy_dates)


def _pair_spans_hole(prev_stamp: str, stamp: str, holes: Sequence[str]) -> bool:
    return any(prev_stamp < hole < stamp for hole in holes)


def _collect_pairs(
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    window_dates: Sequence[str],
    calendar_holes: Sequence[str],
    *,
    overnight_usable: bool,
    low_usable: bool,
) -> dict[str, Any]:
    bars = series.get("bars") if isinstance(series.get("bars"), Mapping) else {}
    spy_bars = spy.get("bars") if isinstance(spy.get("bars"), Mapping) else {}
    close_returns: list[float] = []
    overnight_gaps: list[float] = []
    downside_excursions: list[float] = []
    relative_pp: list[float] = []
    shock_days = 0
    relative_shock_days = 0
    zero_close_returns = 0
    missing_close_pairs = 0
    missing_open_pairs = 0
    missing_low_pairs = 0
    hole_span_pairs = 0
    spy_missing_pairs = 0
    jump_pairs = 0
    mixed_basis_pairs = 0
    quarantined_bars = 0
    observations: list[dict[str, Any]] = []
    matched_sessions = [
        stamp
        for stamp in window_dates
        if stamp in bars and isinstance(bars.get(stamp), Mapping) and isinstance(bars[stamp].get("close"), float)
    ]
    coverage = (len(matched_sessions) / len(window_dates)) if window_dates else 0.0

    for idx in range(1, len(window_dates)):
        prev_stamp = window_dates[idx - 1]
        stamp = window_dates[idx]
        if _pair_spans_hole(prev_stamp, stamp, calendar_holes):
            hole_span_pairs += 1
            continue
        prev_bar = bars.get(prev_stamp) if isinstance(bars.get(prev_stamp), Mapping) else None
        bar = bars.get(stamp) if isinstance(bars.get(stamp), Mapping) else None
        prev_spy = spy_bars.get(prev_stamp) if isinstance(spy_bars.get(prev_stamp), Mapping) else None
        spy_bar = spy_bars.get(stamp) if isinstance(spy_bars.get(stamp), Mapping) else None
        if prev_bar is None or bar is None:
            missing_close_pairs += 1
            continue
        if prev_bar.get("ohlc_quarantined") or bar.get("ohlc_quarantined"):
            quarantined_bars += 1
        prev_close = prev_bar.get("close")
        close = bar.get("close")
        ret = _pct_change(
            prev_close if isinstance(prev_close, float) else None, close if isinstance(close, float) else None
        )
        if ret is None:
            missing_close_pairs += 1
            continue
        ratio = (
            (close / prev_close)
            if isinstance(close, float) and isinstance(prev_close, float) and prev_close > 0
            else None
        )
        if _split_like(ratio):
            jump_pairs += 1
            continue
        close_returns.append(ret)
        if ret == 0.0:
            zero_close_returns += 1
        if ret < SHOCK_PCT:
            shock_days += 1
        spy_ret = None
        if prev_spy is None or spy_bar is None:
            spy_missing_pairs += 1
        else:
            spy_ret = _pct_change(
                prev_spy.get("close") if isinstance(prev_spy.get("close"), float) else None,
                spy_bar.get("close") if isinstance(spy_bar.get("close"), float) else None,
            )
            if spy_ret is None:
                spy_missing_pairs += 1
            else:
                rel = ret - spy_ret
                relative_pp.append(rel)
                if rel < RELATIVE_SHOCK_PP:
                    relative_shock_days += 1
        overnight = None
        mixed_basis = False
        if overnight_usable:
            open_px = bar.get("open")
            if bar.get("ohlc_quarantined") or not isinstance(open_px, float):
                missing_open_pairs += 1
            else:
                overnight = _pct_change(prev_close if isinstance(prev_close, float) else None, open_px)
                open_ratio = (open_px / prev_close) if isinstance(prev_close, float) and prev_close > 0 else None
                if overnight is None:
                    missing_open_pairs += 1
                    overnight = None
                elif _split_like(open_ratio) and not _split_like(ratio):
                    mixed_basis = True
                    overnight = None
                else:
                    overnight_gaps.append(overnight)
        excursion = None
        if low_usable:
            low_px = bar.get("low")
            if bar.get("ohlc_quarantined") or not isinstance(low_px, float):
                missing_low_pairs += 1
            else:
                excursion = _pct_change(prev_close if isinstance(prev_close, float) else None, low_px)
                low_ratio = (low_px / prev_close) if isinstance(prev_close, float) and prev_close > 0 else None
                if excursion is None:
                    missing_low_pairs += 1
                    excursion = None
                elif _split_like(low_ratio) and not _split_like(ratio):
                    mixed_basis = True
                    excursion = None
                else:
                    downside_excursions.append(excursion)
        if mixed_basis:
            mixed_basis_pairs += 1
            if overnight is not None:
                overnight_gaps.pop()
            if excursion is not None:
                downside_excursions.pop()
            overnight = None
            excursion = None
        observations.append(
            {
                "date": stamp,
                "prev_date": prev_stamp,
                "close_to_close_pct": ret,
                "overnight_gap_pct": overnight,
                "downside_excursion_pct": excursion,
                "vs_spy_pp": None if spy_ret is None else ret - spy_ret,
            }
        )
    return {
        "matched_sessions": matched_sessions,
        "coverage": coverage,
        "close_returns": close_returns,
        "overnight_gaps": overnight_gaps,
        "downside_excursions": downside_excursions,
        "relative_pp": relative_pp,
        "shock_days": shock_days,
        "relative_shock_days": relative_shock_days,
        "zero_close_returns": zero_close_returns,
        "missing_close_pairs": missing_close_pairs,
        "missing_open_pairs": missing_open_pairs,
        "missing_low_pairs": missing_low_pairs,
        "hole_span_pairs": hole_span_pairs,
        "spy_missing_pairs": spy_missing_pairs,
        "jump_pairs": jump_pairs,
        "mixed_basis_pairs": mixed_basis_pairs,
        "quarantined_bars": quarantined_bars,
        "observations": observations,
    }


def _tail_unavailable(
    *,
    n: int,
    unit: str,
    reason: str,
    min_n: int,
    coverage: float | None,
    min_coverage: float,
) -> dict[str, Any]:
    tail_n = int(n * TAIL_FRACTION) if n else 0
    return {
        "n": n,
        "observed_n": n,
        "unit": unit,
        "worst": None,
        "best": None,
        "mean": None,
        "worst_tail_n": tail_n,
        "worst_tail_mean": None,
        "tail_fraction": TAIL_FRACTION,
        "tail_method": TAIL_METHOD,
        "tail_label": None,
        "realized_tail_share": (tail_n / n) if n else None,
        "exact_five_percent": False,
        "min_n": min_n,
        "coverage": coverage,
        "min_coverage": min_coverage,
        "historic_close_price_tail": True,
        "forward_var": False,
        "status": STATUS_UNAVAILABLE,
        "reason": reason,
    }


def _tail_block(
    values: Sequence[float],
    *,
    unit: str,
    min_n: int,
    coverage: float | None,
    min_coverage: float,
    blocked_reason: str | None = None,
) -> dict[str, Any]:
    n = len(values)
    if blocked_reason:
        return _tail_unavailable(
            n=n,
            unit=unit,
            reason=blocked_reason,
            min_n=min_n,
            coverage=coverage,
            min_coverage=min_coverage,
        )
    if n == 0:
        return _tail_unavailable(
            n=0,
            unit=unit,
            reason="no_measured_sample",
            min_n=min_n,
            coverage=coverage,
            min_coverage=min_coverage,
        )
    if coverage is not None and coverage < min_coverage:
        return _tail_unavailable(
            n=n,
            unit=unit,
            reason="insufficient_coverage",
            min_n=min_n,
            coverage=coverage,
            min_coverage=min_coverage,
        )
    if n < min_n:
        return _tail_unavailable(
            n=n,
            unit=unit,
            reason="insufficient_sample",
            min_n=min_n,
            coverage=coverage,
            min_coverage=min_coverage,
        )
    tail_n = int(n * TAIL_FRACTION)
    if tail_n < 1:
        return _tail_unavailable(
            n=n,
            unit=unit,
            reason="tail_count_below_one",
            min_n=min_n,
            coverage=coverage,
            min_coverage=min_coverage,
        )
    ordered = sorted(values)
    tail = ordered[:tail_n]
    realized = tail_n / n
    return {
        "n": n,
        "observed_n": n,
        "unit": unit,
        "worst": ordered[0],
        "best": ordered[-1],
        "mean": sum(values) / n,
        "worst_tail_n": tail_n,
        "worst_tail_mean": sum(tail) / tail_n,
        "tail_fraction": TAIL_FRACTION,
        "tail_method": TAIL_METHOD,
        "tail_label": f"worst {tail_n} of {n}",
        "realized_tail_share": realized,
        "exact_five_percent": realized == TAIL_FRACTION,
        "min_n": min_n,
        "coverage": coverage,
        "min_coverage": min_coverage,
        "historic_close_price_tail": True,
        "forward_var": False,
        "status": STATUS_OK,
        "reason": None,
    }


def _continuous_segments(window_dates: Sequence[str], bars: Mapping[str, Any], holes: Sequence[str]) -> list[list[str]]:
    segments: list[list[str]] = []
    current: list[str] = []
    prev_stamp: str | None = None
    prev_present = False
    for stamp in window_dates:
        bar = bars.get(stamp) if isinstance(bars.get(stamp), Mapping) else None
        present = bool(bar) and isinstance(bar.get("close"), float)
        if not present:
            if current:
                segments.append(current)
            current = []
            prev_stamp = stamp
            prev_present = False
            continue
        hole_break = bool(prev_present and prev_stamp is not None and _pair_spans_hole(prev_stamp, stamp, holes))
        if current and prev_present and not hole_break:
            current.append(stamp)
        else:
            if current:
                segments.append(current)
            current = [stamp]
        prev_stamp = stamp
        prev_present = True
    if current:
        segments.append(current)
    return segments


def _max_drawdown(closes: Sequence[float]) -> dict[str, Any]:
    if len(closes) < 2:
        return {
            "status": STATUS_UNAVAILABLE,
            "reason": "continuous_series_too_short",
            "max_drawdown_pct": None,
            "peak_index": None,
            "trough_index": None,
        }
    peak = closes[0]
    peak_idx = 0
    max_dd = 0.0
    max_peak_idx = 0
    max_trough_idx = 0
    for idx, close in enumerate(closes):
        if close > peak:
            peak = close
            peak_idx = idx
        drawdown = (close / peak - 1.0) * 100.0
        if drawdown < max_dd:
            max_dd = drawdown
            max_peak_idx = peak_idx
            max_trough_idx = idx
    return {
        "status": STATUS_OK,
        "reason": None,
        "max_drawdown_pct": max_dd,
        "peak_index": max_peak_idx,
        "trough_index": max_trough_idx,
        "unit": "percent",
    }


def _measure_window(
    *,
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
    window_name: str,
    calendar_holes: Sequence[str],
    overnight_usable: bool,
    low_usable: bool,
    as_benchmark: bool = False,
) -> dict[str, Any]:
    spec = WINDOW_SPECS[window_name]
    window_dates = _window_spy_dates(spy_dates, spec)
    declared_start = window_dates[0] if window_dates else None
    declared_end = window_dates[-1] if window_dates else None
    bars = series.get("bars") if isinstance(series.get("bars"), Mapping) else {}
    pairs = _collect_pairs(
        series,
        spy,
        window_dates,
        calendar_holes,
        overnight_usable=overnight_usable,
        low_usable=low_usable,
    )
    min_pairs = int(spec["min_pairs"])
    min_coverage = float(spec["min_coverage"])
    n_pairs = len(pairs["close_returns"])
    n_overnight = len(pairs["overnight_gaps"])
    n_low = len(pairs["downside_excursions"])
    n_relative = len(pairs["relative_pp"])
    eligible_pairs = max(len(window_dates) - 1 - int(pairs["hole_span_pairs"]), 0)
    close_coverage = pairs["coverage"]
    overnight_coverage = (n_overnight / eligible_pairs) if eligible_pairs else 0.0
    low_coverage = (n_low / eligible_pairs) if eligible_pairs else 0.0
    relative_coverage = (n_relative / eligible_pairs) if eligible_pairs else 0.0
    coverage_ok = close_coverage >= min_coverage
    sample_ok = n_pairs >= min_pairs
    jump_blocked = pairs["jump_pairs"] > 0
    segments = _continuous_segments(window_dates, bars, calendar_holes)
    longest = max(segments, key=len) if segments else []
    fully_continuous = len(segments) == 1 and bool(longest) and len(longest) == len(window_dates)
    segment_pairs = max(len(longest) - 1, 0)
    drawdown = {
        "status": STATUS_UNAVAILABLE,
        "reason": "continuous_series_unavailable",
        "max_drawdown_pct": None,
        "scope": "longest_contiguous_segment",
        "whole_window": False,
        "segment_start": longest[0] if longest else None,
        "segment_end": longest[-1] if longest else None,
        "segment_sessions": len(longest),
        "segment_pairs": segment_pairs,
        "min_pairs": min_pairs,
        "window_fully_continuous": fully_continuous and bool(longest),
        "continuous_segment_count": len(segments),
        "unit": "percent",
        "label": "longest contiguous matched segment, not the whole window",
    }
    if longest and segment_pairs >= min_pairs:
        closes = [bars[stamp]["close"] for stamp in longest if isinstance(bars.get(stamp), Mapping)]
        measured_dd = _max_drawdown(closes)
        drawdown.update(measured_dd)
        drawdown["peak_date"] = (
            longest[measured_dd["peak_index"]] if measured_dd.get("peak_index") is not None else None
        )
        drawdown["trough_date"] = (
            longest[measured_dd["trough_index"]] if measured_dd.get("trough_index") is not None else None
        )
        drawdown["scope"] = "longest_contiguous_segment"
        drawdown["whole_window"] = False
        drawdown["label"] = "longest contiguous matched segment, not the whole window"
    elif longest:
        drawdown["reason"] = "continuous_segment_below_minimum"

    close_block_reason = None
    if jump_blocked:
        close_block_reason = "unresolved_split_or_jump"
    elif not coverage_ok:
        close_block_reason = "insufficient_coverage"
    elif not sample_ok:
        close_block_reason = "insufficient_sample"

    close_tail = _tail_block(
        pairs["close_returns"],
        unit="percent",
        min_n=min_pairs,
        coverage=close_coverage,
        min_coverage=min_coverage,
        blocked_reason=close_block_reason,
    )
    overnight_reason = None if overnight_usable else "overnight_price_basis_unavailable"
    overnight_tail = _tail_block(
        pairs["overnight_gaps"] if overnight_usable else [],
        unit="percent",
        min_n=min_pairs,
        coverage=overnight_coverage if overnight_usable else 0.0,
        min_coverage=min_coverage,
        blocked_reason=overnight_reason or close_block_reason,
    )
    overnight_tail["observed_n"] = n_overnight
    overnight_tail["mixed_basis_pairs"] = pairs["mixed_basis_pairs"]
    low_reason = None if low_usable else "downside_low_basis_unverified"
    excursion_tail = _tail_block(
        pairs["downside_excursions"] if low_usable else [],
        unit="percent",
        min_n=min_pairs,
        coverage=low_coverage if low_usable else 0.0,
        min_coverage=min_coverage,
        blocked_reason=low_reason or close_block_reason,
    )
    excursion_tail["observed_n"] = n_low
    excursion_tail["mixed_basis_pairs"] = pairs["mixed_basis_pairs"]
    relative_tail = _tail_block(
        pairs["relative_pp"],
        unit="percentage_points",
        min_n=min_pairs,
        coverage=relative_coverage,
        min_coverage=min_coverage,
        blocked_reason=close_block_reason,
    )
    worst_excursion = (
        min(pairs["downside_excursions"])
        if pairs["downside_excursions"] and excursion_tail.get("status") == STATUS_OK
        else None
    )

    status = STATUS_OK
    reason = None
    if jump_blocked:
        status = STATUS_REJECTED
        reason = "unresolved_split_or_jump"
        drawdown = {**drawdown, "status": STATUS_UNAVAILABLE, "reason": reason, "max_drawdown_pct": None}
    elif not coverage_ok:
        status = STATUS_UNAVAILABLE
        reason = "insufficient_coverage"
        drawdown = {**drawdown, "status": STATUS_UNAVAILABLE, "reason": reason, "max_drawdown_pct": None}
    elif not sample_ok:
        status = STATUS_UNAVAILABLE
        reason = "insufficient_sample"
        drawdown = {**drawdown, "status": STATUS_UNAVAILABLE, "reason": reason, "max_drawdown_pct": None}
    elif overnight_usable and overnight_tail.get("status") != STATUS_OK:
        status = STATUS_PARTIAL
        reason = str(overnight_tail.get("reason") or "overnight_open_incomplete")
    elif low_usable and excursion_tail.get("status") != STATUS_OK:
        status = STATUS_PARTIAL
        reason = str(excursion_tail.get("reason") or "downside_low_incomplete")
    elif pairs["missing_close_pairs"] or pairs["hole_span_pairs"] or pairs["quarantined_bars"]:
        status = STATUS_PARTIAL
        reason = "gaps_excluded_not_filled"

    n_closes = spec.get("n_closes")
    n_adjacent = spec.get("n_adjacent_returns")
    payload = {
        "window": window_name,
        "window_label": spec.get("label"),
        "declared_n_closes": n_closes if n_closes is not None else len(window_dates),
        "declared_n_adjacent_returns": n_adjacent if n_adjacent is not None else max(len(window_dates) - 1, 0),
        "declared_start": declared_start,
        "declared_end": declared_end,
        "spy_sessions": len(window_dates),
        "matched_close_sessions": len(pairs["matched_sessions"]),
        "coverage": close_coverage,
        "overnight_coverage": overnight_coverage,
        "low_coverage": low_coverage,
        "min_coverage": min_coverage,
        "min_pairs": min_pairs,
        "n_close_to_close": n_pairs if status not in {STATUS_UNAVAILABLE, STATUS_REJECTED} else n_pairs,
        "n_overnight": n_overnight,
        "n_low": n_low,
        "n_relative": n_relative if status not in {STATUS_UNAVAILABLE, STATUS_REJECTED} else n_relative,
        "missing_close_pairs": pairs["missing_close_pairs"],
        "missing_open_pairs": pairs["missing_open_pairs"],
        "missing_low_pairs": pairs["missing_low_pairs"],
        "hole_span_pairs": pairs["hole_span_pairs"],
        "jump_pairs": pairs["jump_pairs"],
        "mixed_basis_pairs": pairs["mixed_basis_pairs"],
        "quarantined_bars": pairs["quarantined_bars"],
        "zero_close_returns": pairs["zero_close_returns"] if status not in {STATUS_UNAVAILABLE, STATUS_REJECTED} else 0,
        "days_below_minus_5pct": pairs["shock_days"] if status not in {STATUS_UNAVAILABLE, STATUS_REJECTED} else None,
        "days_relative_to_spy_below_minus_5pp": (
            None if as_benchmark or status in {STATUS_UNAVAILABLE, STATUS_REJECTED} else pairs["relative_shock_days"]
        ),
        "close_to_close": close_tail,
        "overnight_gap": overnight_tail,
        "downside_excursion": {
            **excursion_tail,
            "worst_excursion_pct": worst_excursion,
            "coverage": low_coverage,
        },
        "relative_to_spy": None if as_benchmark else relative_tail,
        "max_drawdown": drawdown,
        "status": status,
        "reason": reason,
        "forward_fill": False,
        "forward_var": False,
        "historic_close_price_tails": True,
    }
    return payload


def _measure_ticker(
    ticker: str,
    cutoff: date,
    *,
    series: Mapping[str, Any],
    spy: Mapping[str, Any],
    spy_dates: Sequence[str],
    spy_stale: bool,
    flagged: set[str],
    basis: Mapping[str, Any],
    windows: Sequence[str],
    calendar_holes: Sequence[str],
    identity: Mapping[str, Any],
) -> dict[str, Any]:
    base = {
        "ticker": ticker,
        "status": STATUS_UNAVAILABLE,
        "reason": None,
        "close": None,
        "close_date": None,
        "n_close_sessions": 0,
        "missing": True,
        "stale": None,
        "flagged": ticker in flagged,
        "identity": dict(identity),
        "price_basis": PRICE_BASIS,
        "overnight_usable": bool(basis.get("overnight_usable")),
        "windows": {},
        "provenance": series.get("provenance"),
        "cutoff": cutoff.isoformat(),
        "forward_var": False,
        "promotion": False,
    }
    if ticker in flagged:
        return {**base, "status": STATUS_REJECTED, "reason": "flagged_price_jump", "missing": series.get("missing")}
    if identity.get("status") != STATUS_OK:
        return {
            **base,
            "status": STATUS_REJECTED,
            "reason": str(identity.get("reason") or "identity_unresolved"),
            "missing": series.get("missing"),
        }
    if series.get("status") != STATUS_OK:
        return {
            **base,
            "status": series.get("status") or STATUS_UNAVAILABLE,
            "reason": series.get("reason") or "price_unavailable",
            "close_date": series.get("close_date"),
        }
    spy_last = spy.get("close_date")
    close_date = series.get("close_date")
    stale = bool(close_date and spy_last and str(close_date) < str(spy_last))
    window_payloads = {
        name: _measure_window(
            series=series,
            spy=spy,
            spy_dates=spy_dates,
            window_name=name,
            calendar_holes=calendar_holes,
            overnight_usable=bool(basis.get("overnight_usable")),
            low_usable=bool(basis.get("downside_low_usable")),
        )
        for name in windows
    }
    measured_windows = [item for item in window_payloads.values() if item.get("status") in {STATUS_OK, STATUS_PARTIAL}]
    rejected_windows = [item for item in window_payloads.values() if item.get("status") == STATUS_REJECTED]
    if rejected_windows and not measured_windows:
        status = STATUS_REJECTED
        reason = rejected_windows[0].get("reason")
    elif not measured_windows:
        status = STATUS_UNAVAILABLE
        reason = next(
            (item.get("reason") for item in window_payloads.values() if item.get("reason")), "insufficient_sample"
        )
    elif stale or spy_stale or any(item.get("status") != STATUS_OK for item in window_payloads.values()):
        status = STATUS_PARTIAL
        if stale:
            reason = "stale_versus_cached_spy"
        elif spy_stale:
            reason = "benchmark_stale_versus_cutoff"
        else:
            reason = "partial_window_coverage"
    else:
        status = STATUS_OK
        reason = None
    return {
        **base,
        "status": status,
        "reason": reason,
        "close": series.get("close"),
        "close_date": close_date,
        "n_close_sessions": len(series.get("dates") or []),
        "missing": False,
        "stale": stale,
        "open_missing_count": series.get("open_missing_count"),
        "low_missing_count": series.get("low_missing_count"),
        "windows": window_payloads,
        "future_excluded": series.get("future_excluded", 0),
    }


def _measure_benchmark(
    spy: Mapping[str, Any],
    *,
    spy_dates: Sequence[str],
    cutoff: date,
    stale: bool,
    basis: Mapping[str, Any],
    windows: Sequence[str],
    calendar_holes: Sequence[str],
) -> dict[str, Any]:
    window_payloads = {
        name: _measure_window(
            series=spy,
            spy=spy,
            spy_dates=spy_dates,
            window_name=name,
            calendar_holes=calendar_holes,
            overnight_usable=bool(basis.get("overnight_usable")),
            low_usable=bool(basis.get("downside_low_usable")),
            as_benchmark=True,
        )
        for name in windows
    }
    down_days = {}
    for name, payload in window_payloads.items():
        returns_ok = payload.get("status") in {STATUS_OK, STATUS_PARTIAL}
        n = int(payload.get("n_close_to_close") or 0)
        close_tail = payload.get("close_to_close") if isinstance(payload.get("close_to_close"), Mapping) else {}
        down_days[name] = {
            "n": n if returns_ok else 0,
            "down_days": None,
            "down_day_share": None,
            "days_below_minus_5pct": payload.get("days_below_minus_5pct") if returns_ok else None,
            "worst_tail_mean_pct": close_tail.get("worst_tail_mean") if returns_ok else None,
        }
        if returns_ok:
            # Recompute down-day count from the measured window without storing every return on the payload.
            measured = _collect_pairs(
                spy,
                spy,
                _window_spy_dates(spy_dates, WINDOW_SPECS[name]),
                calendar_holes,
                overnight_usable=False,
                low_usable=False,
            )
            downs = sum(1 for value in measured["close_returns"] if value < 0.0)
            zeros = sum(1 for value in measured["close_returns"] if value == 0.0)
            down_days[name]["down_days"] = downs
            down_days[name]["zero_days"] = zeros
            down_days[name]["down_day_share"] = (
                (downs / len(measured["close_returns"])) if measured["close_returns"] else None
            )
    status = (
        STATUS_PARTIAL
        if stale or any(item.get("status") != STATUS_OK for item in window_payloads.values())
        else STATUS_OK
    )
    return {
        "ticker": BENCHMARK,
        "status": status,
        "reason": "benchmark_stale_versus_cutoff" if stale else None,
        "close": spy.get("close"),
        "close_date": spy.get("close_date"),
        "stale": stale,
        "cutoff": cutoff.isoformat(),
        "aligned_to": "cached_spy_session",
        "windows": window_payloads,
        "down_day_stats": down_days,
        "provenance": spy.get("provenance"),
        "price_basis": PRICE_BASIS,
        "forward_var": False,
        "flagged": False,
        "identity": {
            "ticker": BENCHMARK,
            "required": False,
            "basis": "benchmark_session_calendar",
            "status": STATUS_OK,
            "reason": None,
            "cik": None,
        },
        "historic_close_price_tails": True,
    }


def tail_risk_renderer_view(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Pure renderer contract. No I/O. Historic close-price tails are not VaR."""
    closed = {
        "schema_id": RENDERER_SCHEMA_ID,
        "status": STATUS_UNAVAILABLE,
        "reason": "payload_required",
        "as_of": None,
        "rows": [],
        "benchmark": None,
        "forward_var": False,
        "historic_close_price_tails": True,
        "promotion": False,
        "caveats": list(CAVEATS),
    }
    if not isinstance(payload, Mapping):
        return closed
    if payload.get("promotion") is True or payload.get("forward_var") is True or payload.get("places_order") is True:
        return {**closed, "status": STATUS_REJECTED, "reason": "dishonest_claim_flags"}
    rows = []
    for row in payload.get("rows") or []:
        if not isinstance(row, Mapping):
            continue
        windows = {}
        raw_windows = row.get("windows") if isinstance(row.get("windows"), Mapping) else {}
        for name, window in raw_windows.items():
            if not isinstance(window, Mapping):
                continue
            close_tail = window.get("close_to_close") if isinstance(window.get("close_to_close"), Mapping) else {}
            overnight = window.get("overnight_gap") if isinstance(window.get("overnight_gap"), Mapping) else {}
            drawdown = window.get("max_drawdown") if isinstance(window.get("max_drawdown"), Mapping) else {}
            windows[str(name)] = {
                "label": window.get("window_label"),
                "status": window.get("status"),
                "reason": window.get("reason"),
                "n_closes": window.get("declared_n_closes"),
                "n_adjacent_returns": window.get("declared_n_adjacent_returns"),
                "close_tail_label": close_tail.get("tail_label"),
                "close_tail_mean": close_tail.get("worst_tail_mean") if close_tail.get("status") == STATUS_OK else None,
                "overnight_tail_label": overnight.get("tail_label") if overnight.get("status") == STATUS_OK else None,
                "max_drawdown_pct": drawdown.get("max_drawdown_pct") if drawdown.get("status") == STATUS_OK else None,
                "max_drawdown_scope": drawdown.get("scope"),
                "exact_five_percent": False,
            }
        rows.append(
            {
                "ticker": row.get("ticker"),
                "status": row.get("status"),
                "reason": row.get("reason"),
                "windows": windows,
            }
        )
    return {
        "schema_id": RENDERER_SCHEMA_ID,
        "status": payload.get("status"),
        "reason": payload.get("reason"),
        "as_of": payload.get("as_of"),
        "calendar_holes": list(payload.get("calendar_holes") or []),
        "rows": rows,
        "benchmark": {
            "ticker": BENCHMARK,
            "status": (payload.get("benchmark") or {}).get("status")
            if isinstance(payload.get("benchmark"), Mapping)
            else None,
            "flagged": (payload.get("benchmark") or {}).get("flagged")
            if isinstance(payload.get("benchmark"), Mapping)
            else None,
        },
        "forward_var": False,
        "historic_close_price_tails": True,
        "promotion": False,
        "caveats": list(CAVEATS),
    }
