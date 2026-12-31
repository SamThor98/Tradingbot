"""Fixed-scope DGS10 yield-change driver study. Read-only, fail-closed.

Research-only. Recomputes ordinary OLS of daily split-adjusted close returns
against SPY and adjacent official-session DGS10 changes. Never fetches, never
forward-fills, never reads .env, and never accepts caller-asserted provenance.
Not TLT. Not causal, predictive, or alpha. Promotion stays false.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import stat
from datetime import date, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_rate_driver_v1"
RENDERER_SCHEMA_ID = "research_rate_driver_renderer_v1"
FIXED_AS_OF = "2026-12-29"
WINDOW_START = "2026-09-01"
WINDOW_END = "2026-12-29"
EXPECTED_SESSIONS = 83
EXPECTED_NUMERIC_YIELDS = 80
EXPECTED_PAIRS = 77
EXPECTED_RANK = 3
EXPECTED_DF = 74
EXPECTED_MISSING_YIELDS = ("2026-10-12", "2026-11-11", "2026-12-29")
PAIR_END_SHA256 = "9f32722d65d02b8f4147294fa545e8208b7e59875be4f731876508c64867a622"
FRED_RETRIEVAL_CLOCK = "2026-12-30T03:36:54.940318Z"
FRED_SHA256 = "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531"
FRED_BYTES = 1363
FRED_METADATA_SHA256 = "3138a78f0c034c40c6d36ace6526d676acf890c75047a3ed7cbb4fc5a73f9285"
FRED_METADATA_BYTES = 5647
CALENDAR_SHA256 = "7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de"
CALENDAR_BYTES = 1977
README_SHA256 = "0d572187ccce545c74ce456843af5f261403c48e27a4f1e52c4dc06b45a8be4a"
README_BYTES = 1438
BUILD_SUMMARY_SHA256 = "7c0b40a3f63b1b5c0907a4d99690af0bbe2d3885ad5c6946583b0232baef0c7d"
BUILD_SUMMARY_BYTES = 7293
FLAGGED_SHA256 = "f743bdee9a8f4ac13b4775e98e2ca621779a9f9ebfc43e47776337655eb200b9"
FLAGGED_BYTES = 277
CIK_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
CIK_BYTES = 246697
PRICE_FIELD = "close"
PRICE_BASIS = "split_adjusted_close"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
MAX_PRICE_FILE_BYTES = 2_000_000
MAX_PRICE_ROWS = 20_000
MAX_FRED_BYTES = 8_192
MAX_CALENDAR_BYTES = 8_192
MAX_METADATA_BYTES = 16_384
ISO_DATE_LEN = 10

PREVIEW_ROOT = Path(__file__).resolve().parent
from core.cio_evidence_paths import compact_dir as _compact_dir
TRUSTED_COMPACT_ROOT = _compact_dir()
TRUSTED_FRED_CSV = PREVIEW_ROOT / "data" / "rate_driver" / "DGS10.csv"
TRUSTED_FRED_METADATA = PREVIEW_ROOT / "data" / "rate_driver" / "metadata.json"
TRUSTED_CALENDAR = PREVIEW_ROOT / "official_nyse_calendar_2026_2027.json"

STUDY_NAMES: tuple[str, ...] = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
BENCHMARK = "SPY"
ALL_TICKERS: tuple[str, ...] = STUDY_NAMES + (BENCHMARK,)
REVIEWED_CIK: dict[str, str] = {
    "AAPL": "0000320193",
    "NVDA": "0001045810",
    "CVX": "0000093410",
    "CAT": "0000018230",
    "WMT": "0000104169",
}
REVIEWED_SOURCE_SHA256: dict[str, str] = {
    "AAPL": "314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93",
    "NVDA": "8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7",
    "CVX": "e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7",
    "CAT": "c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8",
    "WMT": "c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f",
    "SPY": "f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94",
}
REVIEWED_SOURCE_BYTES: dict[str, int] = {
    "AAPL": 248554,
    "NVDA": 231807,
    "CVX": 174602,
    "CAT": 188439,
    "WMT": 231606,
    "SPY": 184996,
}
REVIEWED_RELPATH: dict[str, str] = {
    "AAPL": "eod/AAPL.parquet",
    "NVDA": "eod/NVDA.parquet",
    "CVX": "eod/CVX.parquet",
    "CAT": "eod/CAT.parquet",
    "WMT": "eod/WMT.parquet",
    "SPY": "eod_extra/SPY.parquet",
}
CALENDAR_RECEIPTS: tuple[tuple[str, str, int], ...] = (
    (
        "receipts/ice_nyse_holiday_calendar_2026_2028.html",
        "6e21ae9d3f823a539c021cb835b78239a33db2a76a4703e64f94c7f4294deb00",
        78160,
    ),
    (
        "receipts/nyse_hours_calendars.html",
        "c7f175cb6e98194f4cfda014d7f655dd376fac5ece1c568ceef9733e0faf07d2",
        170399,
    ),
    (
        "receipts/nyse_2026_yearly_trading_calendar.pdf",
        "70f5577eb43e60a9dbbecaae3cec23d0f02028c05c7f175013bb3e97816d394f",
        232670,
    ),
)
PARITY_BETA_PER_BP: dict[str, tuple[float, float, float]] = {
    "AAPL": (-0.041383939, -0.094076997, 0.011309119),
    "NVDA": (0.040755316, -0.099850881, 0.181361513),
    "CVX": (0.067722603, -0.002576102, 0.138021307),
    "CAT": (0.086683680, 0.000328105, 0.173039254),
    "WMT": (-0.103207597, -0.159870100, -0.046545093),
}
CAVEATS: tuple[str, ...] = (
    "Daily stock return percent equals intercept plus SPY return percent plus DGS10 change in basis points.",
    "Ordinary 95 percent t intervals, rank 3, df 74. Not HAC and not multiple-test adjusted.",
    "Latest-vintage public FRED DGS10, not point-in-time. Retrieval clock is the CSV receipt.",
    "Adjacent official NYSE sessions only. Missing yields are not forward-filled.",
    "Compact close is split-adjusted price, not dividend-adjusted total return. Not Sharadar.",
    "Descriptive contemporaneous association only. Not causal, predictive, or alpha.",
    "This card is Treasury yield change, not TLT. Driver ETF coverage stays 22 of 28.",
    "Promotion stays false. This adapter does not place orders.",
)


def closed_payload(
    *,
    status: str,
    reason: str,
    as_of: str | None = None,
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "renderer_schema_id": RENDERER_SCHEMA_ID,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "authorized": False,
        "promotion": False,
        "places_order": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "forward_fill": False,
        "tlt_proxy": False,
        "driver": "DGS10",
        "names": [],
        "missing_yield_dates": [],
        "n": None,
        "rank": None,
        "df": None,
        "window_start": WINDOW_START,
        "window_end": WINDOW_END,
        "source_clock": None,
        "pair_end_sha256": None,
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }


def assemble_rate_driver(as_of: str | None = FIXED_AS_OF) -> dict[str, Any]:
    """Return the pinned DGS10 driver study from trusted local sources."""
    if as_of != FIXED_AS_OF:
        return closed_payload(status="invalid", reason="as_of_must_be_fixed_cutoff", as_of=as_of)
    try:
        return _assemble_trusted()
    except Exception as exc:  # noqa: BLE001
        LOG.warning("rate driver failed closed: %s", exc)
        return closed_payload(status="unavailable", reason="rate_driver_unavailable", as_of=FIXED_AS_OF)


def _assemble_trusted() -> dict[str, Any]:
    compact = _trusted_dir(TRUSTED_COMPACT_ROOT)
    if compact is None:
        return closed_payload(status="unavailable", reason="compact_root_unavailable", as_of=FIXED_AS_OF)
    pin_error = _pin_compact_masters(compact)
    if pin_error:
        return closed_payload(status="rejected", reason=pin_error, as_of=FIXED_AS_OF)
    calendar, calendar_error = _load_calendar()
    if calendar is None:
        return closed_payload(status="rejected", reason=calendar_error or "calendar_unavailable", as_of=FIXED_AS_OF)
    yields, yield_error = _load_fred_yields()
    if yields is None:
        return closed_payload(status="rejected", reason=yield_error or "fred_unavailable", as_of=FIXED_AS_OF)
    sessions = _official_sessions(calendar)
    if len(sessions) != EXPECTED_SESSIONS:
        return closed_payload(status="rejected", reason="official_session_count_mismatch", as_of=FIXED_AS_OF)
    numeric = [stamp for stamp in sessions if yields.get(stamp) is not None]
    missing = [stamp for stamp in sessions if yields.get(stamp) is None]
    if len(numeric) != EXPECTED_NUMERIC_YIELDS or tuple(missing) != EXPECTED_MISSING_YIELDS:
        return closed_payload(status="rejected", reason="yield_coverage_mismatch", as_of=FIXED_AS_OF)
    closes: dict[str, dict[str, float]] = {}
    provenance: dict[str, dict[str, Any]] = {}
    for ticker in ALL_TICKERS:
        series, series_error = _load_closes(compact, ticker)
        if series is None:
            return closed_payload(
                status="rejected",
                reason=series_error or f"{ticker.lower()}_unavailable",
                as_of=FIXED_AS_OF,
            )
        closes[ticker] = series["closes"]
        provenance[ticker] = series["provenance"]
    pairs: list[tuple[str, str]] = []
    for start, end in pairwise(sessions):
        if yields.get(start) is None or yields.get(end) is None:
            continue
        if any(closes[ticker].get(start) is None or closes[ticker].get(end) is None for ticker in ALL_TICKERS):
            return closed_payload(status="rejected", reason="matched_price_missing", as_of=FIXED_AS_OF)
        pairs.append((start, end))
    if len(pairs) != EXPECTED_PAIRS:
        return closed_payload(status="rejected", reason="pair_count_mismatch", as_of=FIXED_AS_OF)
    pair_sha = _pair_end_sha(pairs)
    if pair_sha != PAIR_END_SHA256:
        return closed_payload(status="rejected", reason="pair_end_sha_mismatch", as_of=FIXED_AS_OF)
    spy_ret: list[float] = []
    rate_bp: list[float] = []
    stock_ret: dict[str, list[float]] = {name: [] for name in STUDY_NAMES}
    for start, end in pairs:
        spy_ret.append(_pct_return(closes[BENCHMARK][start], closes[BENCHMARK][end]))
        rate_bp.append((yields[end] - yields[start]) * 100.0)
        for name in STUDY_NAMES:
            stock_ret[name].append(_pct_return(closes[name][start], closes[name][end]))
    fit_x = _design(spy_ret, rate_bp)
    rank = _rank(fit_x)
    if rank != EXPECTED_RANK:
        return closed_payload(status="rejected", reason="rank_mismatch", as_of=FIXED_AS_OF)
    df = len(pairs) - rank
    if df != EXPECTED_DF:
        return closed_payload(status="rejected", reason="df_mismatch", as_of=FIXED_AS_OF)
    names: list[dict[str, Any]] = []
    for name in STUDY_NAMES:
        fitted = _ols_rate_beta(fit_x, stock_ret[name], df)
        if fitted is None:
            return closed_payload(status="rejected", reason=f"{name.lower()}_ols_failed", as_of=FIXED_AS_OF)
        beta, lo, hi = fitted
        if not _parity_ok(name, beta, lo, hi):
            return closed_payload(status="rejected", reason=f"{name.lower()}_parity_mismatch", as_of=FIXED_AS_OF)
        names.append(
            {
                "ticker": name,
                "cik": REVIEWED_CIK[name],
                "status": "measured",
                "beta_per_bp": beta,
                "ci95_low_per_bp": lo,
                "ci95_high_per_bp": hi,
                "beta_per_10bp": beta * 10.0,
                "ci95_low_per_10bp": lo * 10.0,
                "ci95_high_per_10bp": hi * 10.0,
                "n": len(pairs),
                "rank": rank,
                "df": df,
            }
        )
    return {
        "schema_id": SCHEMA_ID,
        "renderer_schema_id": RENDERER_SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "as_of": FIXED_AS_OF,
        "authorized": True,
        "promotion": False,
        "places_order": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "forward_fill": False,
        "tlt_proxy": False,
        "hac": False,
        "multiple_test_adjusted": False,
        "interval": "ordinary_95_t",
        "driver": "DGS10",
        "driver_label": "Treasury 10-year yield change",
        "model": "stock_return_pct = intercept + spy_return_pct + dgs10_change_bp",
        "window_start": WINDOW_START,
        "window_end": WINDOW_END,
        "official_sessions": EXPECTED_SESSIONS,
        "numeric_yields": EXPECTED_NUMERIC_YIELDS,
        "missing_yield_dates": list(EXPECTED_MISSING_YIELDS),
        "n": EXPECTED_PAIRS,
        "rank": rank,
        "df": df,
        "pair_end_sha256": pair_sha,
        "source_clock": FRED_RETRIEVAL_CLOCK,
        "source_clock_kind": "latest_vintage_non_pit",
        "price_field": PRICE_FIELD,
        "price_basis": PRICE_BASIS,
        "names": names,
        "sources": {
            "fred_csv": {"sha256": FRED_SHA256, "bytes": FRED_BYTES, "series": "DGS10"},
            "fred_metadata": {"sha256": FRED_METADATA_SHA256, "bytes": FRED_METADATA_BYTES},
            "calendar": {"sha256": CALENDAR_SHA256, "bytes": CALENDAR_BYTES},
            "compact_readme": {"sha256": README_SHA256, "bytes": README_BYTES},
            "compact_build_summary": {"sha256": BUILD_SUMMARY_SHA256, "bytes": BUILD_SUMMARY_BYTES},
            "flagged": {"sha256": FLAGGED_SHA256, "bytes": FLAGGED_BYTES},
            "cik_map": {"sha256": CIK_SHA256, "bytes": CIK_BYTES},
            "prices": provenance,
        },
        "etf_coverage_unchanged": {"allowlist_present": 22, "allowlist_requested": 28},
        "caveats": list(CAVEATS),
        "abspath_omitted": True,
    }


def _parity_ok(name: str, beta: float, lo: float, hi: float) -> bool:
    expected = PARITY_BETA_PER_BP[name]
    return (
        abs(beta - expected[0]) < 5e-10
        and abs(lo - expected[1]) < 5e-10
        and abs(hi - expected[2]) < 5e-10
    )


def _pct_return(prev_close: float, close: float) -> float:
    return (close / prev_close - 1.0) * 100.0


def _design(spy_ret: list[float], rate_bp: list[float]) -> list[list[float]]:
    return [[1.0, spy, rate] for spy, rate in zip(spy_ret, rate_bp, strict=True)]


def _rank(matrix: list[list[float]]) -> int:
    import numpy as np

    return int(np.linalg.matrix_rank(np.asarray(matrix, dtype=float)))


def _ols_rate_beta(
    matrix: list[list[float]], y_values: list[float], df: int
) -> tuple[float, float, float] | None:
    import numpy as np
    from scipy.stats import t as student_t

    x = np.asarray(matrix, dtype=float)
    y = np.asarray(y_values, dtype=float)
    if x.shape != (len(y_values), 3) or df <= 0:
        return None
    try:
        xtx_inv = np.linalg.inv(x.T @ x)
    except np.linalg.LinAlgError:
        return None
    beta = xtx_inv @ (x.T @ y)
    resid = y - x @ beta
    sse = float(resid @ resid)
    sigma2 = sse / float(df)
    se = math.sqrt(sigma2 * float(xtx_inv[2, 2]))
    crit = float(student_t.ppf(0.975, df))
    rate_beta = float(beta[2])
    if not all(math.isfinite(value) for value in (rate_beta, se, crit)):
        return None
    return rate_beta, rate_beta - crit * se, rate_beta + crit * se


def _pair_end_sha(pairs: list[tuple[str, str]]) -> str:
    blob = "".join(f"{end}\n" for _start, end in pairs).encode("ascii")
    return hashlib.sha256(blob).hexdigest()


def _official_sessions(calendar: dict[str, Any]) -> list[str]:
    holidays = set(calendar.get("holidays", {}).get("2026") or [])
    sessions: list[str] = []
    cursor = date.fromisoformat(WINDOW_START)
    last = date.fromisoformat(WINDOW_END)
    while cursor <= last:
        stamp = cursor.isoformat()
        if cursor.weekday() < 5 and stamp not in holidays:
            sessions.append(stamp)
        cursor += timedelta(days=1)
    return sessions


def _load_calendar() -> tuple[dict[str, Any] | None, str | None]:
    path = _regular_file(TRUSTED_CALENDAR, PREVIEW_ROOT, MAX_CALENDAR_BYTES)
    if path is None:
        return None, "calendar_missing"
    digest, size = _digest(path)
    if digest != CALENDAR_SHA256 or size != CALENDAR_BYTES:
        return None, "calendar_hash_mismatch"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, "calendar_unreadable"
    if not isinstance(payload, dict):
        return None, "calendar_shape"
    sources = payload.get("sources")
    if not isinstance(sources, list) or len(sources) != 3:
        return None, "calendar_receipts_missing"
    for relpath, expected_sha, expected_bytes in CALENDAR_RECEIPTS:
        receipt = _regular_file(PREVIEW_ROOT / relpath, PREVIEW_ROOT, 400_000)
        if receipt is None:
            return None, "calendar_receipt_missing"
        sha, nbytes = _digest(receipt)
        if sha != expected_sha or nbytes != expected_bytes:
            return None, "calendar_receipt_mismatch"
        matched = False
        for row in sources:
            if not isinstance(row, dict):
                return None, "calendar_receipt_shape"
            if row.get("receipt") == relpath:
                if row.get("sha256") != expected_sha or row.get("bytes") != expected_bytes:
                    return None, "calendar_receipt_pin_mismatch"
                matched = True
        if not matched:
            return None, "calendar_receipt_unlisted"
    holidays = payload.get("holidays", {}).get("2026")
    if not isinstance(holidays, list) or not all(_iso_date(item) for item in holidays):
        return None, "calendar_holidays_invalid"
    return payload, None


def _load_fred_yields() -> tuple[dict[str, float | None] | None, str | None]:
    csv_path = _regular_file(TRUSTED_FRED_CSV, PREVIEW_ROOT, MAX_FRED_BYTES)
    meta_path = _regular_file(TRUSTED_FRED_METADATA, PREVIEW_ROOT, MAX_METADATA_BYTES)
    if csv_path is None or meta_path is None:
        return None, "fred_missing"
    csv_sha, csv_bytes = _digest(csv_path)
    meta_sha, meta_bytes = _digest(meta_path)
    if csv_sha != FRED_SHA256 or csv_bytes != FRED_BYTES:
        return None, "fred_csv_hash_mismatch"
    if meta_sha != FRED_METADATA_SHA256 or meta_bytes != FRED_METADATA_BYTES:
        return None, "fred_metadata_hash_mismatch"
    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, "fred_metadata_unreadable"
    clock_error = _fred_metadata_error(metadata)
    if clock_error:
        return None, clock_error
    try:
        text = csv_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None, "fred_csv_unreadable"
    rows = list(csv.reader(text.splitlines()))
    if not rows or rows[0] != ["observation_date", "DGS10"]:
        return None, "fred_csv_header"
    yields: dict[str, float | None] = {}
    for row in rows[1:]:
        if len(row) != 2:
            return None, "fred_csv_shape"
        stamp = _iso_date(row[0])
        if stamp is None:
            return None, "fred_csv_date"
        if stamp in yields:
            return None, "fred_csv_duplicate_date"
        raw = row[1]
        if raw == "":
            yields[stamp] = None
            continue
        value = _finite_number(raw)
        if value is None:
            return None, "fred_csv_value"
        yields[stamp] = value
    return yields, None


def _fred_metadata_error(metadata: Any) -> str | None:
    if not isinstance(metadata, dict):
        return "fred_metadata_shape"
    downloads = metadata.get("downloads")
    if not isinstance(downloads, list):
        return "fred_metadata_downloads"
    match = None
    for row in downloads:
        if isinstance(row, dict) and row.get("series_id") == "DGS10" and row.get("kind") == "csv":
            match = row
            break
    if match is None:
        return "fred_csv_receipt_missing"
    if match.get("sha256") != FRED_SHA256 or match.get("bytes") != FRED_BYTES:
        return "fred_csv_receipt_mismatch"
    if match.get("retrieved_at") != FRED_RETRIEVAL_CLOCK:
        return "fred_clock_mismatch"
    if match.get("status") != 200 or match.get("ok") is not True:
        return "fred_receipt_status"
    url = str(match.get("url") or "")
    if url != "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=2026-09-01&coed=2026-12-29":
        return "fred_receipt_url"
    return None


def _pin_compact_masters(compact: Path) -> str | None:
    checks = (
        (compact / "README.md", README_SHA256, README_BYTES, "readme_hash_mismatch"),
        (compact / "build_summary.json", BUILD_SUMMARY_SHA256, BUILD_SUMMARY_BYTES, "build_summary_hash_mismatch"),
        (compact / "price_jump_flagged.txt", FLAGGED_SHA256, FLAGGED_BYTES, "flagged_hash_mismatch"),
        (compact / "cik_map.csv", CIK_SHA256, CIK_BYTES, "cik_map_hash_mismatch"),
    )
    for path, expected_sha, expected_bytes, reason in checks:
        regular = _regular_file(path, compact, max(expected_bytes, 1) + 16)
        if regular is None:
            return reason.replace("hash_mismatch", "missing")
        digest, size = _digest(regular)
        if digest != expected_sha or size != expected_bytes:
            return reason
    flagged = {
        line.strip().split()[0].upper()
        for line in (compact / "price_jump_flagged.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    if any(ticker in flagged for ticker in ALL_TICKERS):
        return "reviewed_name_flagged"
    cik_error = _cik_error(compact / "cik_map.csv")
    if cik_error:
        return cik_error
    return None


def _cik_error(path: Path) -> str | None:
    found: dict[str, str] = {}
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            for row in reader:
                if len(row) < 8:
                    continue
                ticker = str(row[0]).strip().upper()
                if ticker in REVIEWED_CIK:
                    found[ticker] = str(row[1]).strip()
                    how = str(row[2]).strip()
                    active = str(row[7]).strip()
                    if how not in {"symbol+name", "name_exact"}:
                        return f"{ticker.lower()}_identity_weak"
                    if active != "True":
                        return f"{ticker.lower()}_inactive"
    except (OSError, UnicodeError, csv.Error):
        return "cik_map_unreadable"
    for ticker, cik in REVIEWED_CIK.items():
        if found.get(ticker) != cik:
            return f"{ticker.lower()}_cik_mismatch"
    return None


def _load_closes(compact: Path, ticker: str) -> tuple[dict[str, Any] | None, str | None]:
    relpath = REVIEWED_RELPATH[ticker]
    path = _regular_file(compact / relpath, compact, MAX_PRICE_FILE_BYTES)
    if path is None:
        return None, f"{ticker.lower()}_missing"
    digest, size = _digest(path)
    if digest != REVIEWED_SOURCE_SHA256[ticker] or size != REVIEWED_SOURCE_BYTES[ticker]:
        return None, f"{ticker.lower()}_hash_mismatch"
    rows = _parquet_closes(path)
    if rows is None:
        return None, f"{ticker.lower()}_unreadable"
    return {
        "closes": rows,
        "provenance": {
            "relpath": relpath,
            "sha256": digest,
            "bytes": size,
            "field": PRICE_FIELD,
            "price_basis": PRICE_BASIS,
            "source": "eodhd_compact_local",
            "abspath_omitted": True,
        },
    }, None


def _parquet_closes(path: Path) -> dict[str, float] | None:
    try:
        import pandas as pd

        frame = pd.read_parquet(path)
    except Exception as exc:  # noqa: BLE001
        LOG.warning("Unreadable compact parquet %s: %s", path.name, exc)
        return None
    if len(frame) > MAX_PRICE_ROWS:
        return None
    if "date" not in frame.columns and "Date" not in frame.columns:
        frame = frame.reset_index()
    date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else None
    if date_col is None or PRICE_FIELD not in frame.columns:
        return None
    closes: dict[str, float] = {}
    for stamp_raw, close_raw in zip(frame[date_col].tolist(), frame[PRICE_FIELD].tolist(), strict=False):
        stamp = _bar_date(stamp_raw)
        close = _finite_close(close_raw)
        if stamp is None or close is None:
            return None
        if stamp in closes:
            return None
        closes[stamp] = close
    return closes


def _bar_date(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    if len(text) >= 10 and _iso_date(text[:10]) and (len(text) == 10 or text[10] in {" ", "T"}):
        return text[:10]
    return None


def _iso_date(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) != ISO_DATE_LEN:
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value if parsed.isoformat() == value else None


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number):
        return None
    return number


def _finite_close(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    number = _finite_number(value)
    if number is None or number <= 0:
        return None
    return number


def _trusted_dir(path: Path) -> Path | None:
    try:
        if path.is_symlink() or _is_reparse(path) or not path.is_dir():
            return None
        resolved = path.resolve()
    except OSError:
        return None
    if resolved != TRUSTED_COMPACT_ROOT.resolve():
        return None
    return resolved


def _regular_file(path: Path, root: Path, max_bytes: int) -> Path | None:
    try:
        if path.is_symlink() or root.is_symlink() or _is_reparse(path) or _is_reparse(root):
            return None
        resolved = path.resolve()
        root_resolved = root.resolve()
        resolved.relative_to(root_resolved)
        info = resolved.lstat()
    except (OSError, ValueError):
        return None
    if _is_reparse(resolved) or not stat.S_ISREG(info.st_mode):
        return None
    if info.st_size > max_bytes:
        return None
    return resolved


def _is_reparse(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return False
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _digest(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)
