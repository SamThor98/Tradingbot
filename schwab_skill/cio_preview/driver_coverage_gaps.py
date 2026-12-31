"""Measured Driver Studies gaps for the six missing allowlist ETFs.

Read-only local inventory. Never fetches, never invents bars, and never
relabels a distinct public series as USO, GLD, SLV, TLT, HYG, or UUP.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

WANTED_MISSING: tuple[str, ...] = ("USO", "GLD", "SLV", "TLT", "HYG", "UUP")
CUTOFF = "2026-12-29"
from core.cio_evidence_paths import compact_dir as _compact_dir, evidence_dir as _evidence_dir, price_cache_dir as _price_cache_dir, us_all_compact_dir as _us_all_compact_dir, us_all_eod_dir as _us_all_eod_dir
COMPACT_ROOT = _compact_dir()
US_ALL_COMPACT = _us_all_compact_dir()
US_ALL_EOD = _us_all_eod_dir()
PRICE_CACHE = _price_cache_dir()
FRED_ROOT = _evidence_dir("macro_evidence")
WTI_EQUITY = COMPACT_ROOT / "eod_extra" / "WTI.parquet"

GAP_SPECS: dict[str, dict[str, Any]] = {
    "USO": {
        "label": "United States Oil Fund crude ETF",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["DCOILWTICO", "XLE"],
        "related_distinct": {
            "id": "DCOILWTICO",
            "label": "WTI Cushing spot, not USO",
            "relpath": "csv/DCOILWTICO.csv",
        },
        "minimum_evidence": (
            "Local USO daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the USO ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. DCOILWTICO, XLE, and local ticker WTI "
            "are distinct series and cannot fill this gap."
        ),
    },
    "GLD": {
        "label": "SPDR Gold Shares ETF",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["GOLD_SPOT", "XLB"],
        "related_distinct": None,
        "minimum_evidence": (
            "Local GLD daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the GLD ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. No gold spot or gold ETF file is stored."
        ),
    },
    "SLV": {
        "label": "iShares Silver Trust ETF",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["SILVER_SPOT", "XLB"],
        "related_distinct": None,
        "minimum_evidence": (
            "Local SLV daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the SLV ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. No silver spot or silver ETF file is stored."
        ),
    },
    "TLT": {
        "label": "iShares 20+ Year Treasury Bond ETF",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["DGS10", "DGS2"],
        "related_distinct": {
            "id": "DGS10",
            "label": "10-year Treasury yield, not TLT",
            "relpath": "csv/DGS10.csv",
        },
        "minimum_evidence": (
            "Local TLT daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the TLT ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. DGS10 and DGS2 are yield prints, not TLT."
        ),
    },
    "HYG": {
        "label": "iShares iBoxx High Yield Corporate Bond ETF",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["XLF", "CREDIT_SPREAD"],
        "related_distinct": None,
        "minimum_evidence": (
            "Local HYG daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the HYG ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. XLF is a financial-equity basket, not HYG."
        ),
    },
    "UUP": {
        "label": "Invesco DB US Dollar Index Bullish Fund",
        "wanted_kind": "price_proxy",
        "not_equivalent_to": ["DTWEXBGS"],
        "related_distinct": {
            "id": "DTWEXBGS",
            "label": "Nominal broad U.S. dollar index, not UUP",
            "relpath": "csv/DTWEXBGS.csv",
        },
        "minimum_evidence": (
            "Local UUP daily split-adjusted close bars through cutoff 2026-12-29, "
            "identified as the UUP ETF, consecutive with the SPY session calendar, "
            "USD prices, no forward fill. DTWEXBGS is a dollar index, not UUP."
        ),
    },
}

SEARCHED_STORES: tuple[tuple[str, Path], ...] = (
    ("eodhd_compact_eod", COMPACT_ROOT / "eod"),
    ("eodhd_compact_eod_extra", COMPACT_ROOT / "eod_extra"),
    ("eodhd_us_all_compact", US_ALL_COMPACT),
    ("eodhd_us_all_eod", US_ALL_EOD),
    ("price_cache", PRICE_CACHE),
)


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _bar_names(ticker: str) -> tuple[str, ...]:
    return (f"{ticker}.parquet", f"{ticker}.csv", f"{ticker}.US.parquet", f"{ticker}.US.csv")


def _store_hits(ticker: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for store_id, folder in SEARCHED_STORES:
        accessible = False
        present = False
        relpath = None
        sha256 = None
        try:
            accessible = folder.is_dir()
        except OSError:
            accessible = False
        if accessible:
            for name in _bar_names(ticker):
                path = folder / name
                try:
                    exists = path.is_file()
                except OSError:
                    accessible = False
                    present = False
                    relpath = None
                    sha256 = None
                    break
                if exists:
                    present = True
                    relpath = f"{store_id}/{name}"
                    sha256 = _sha256_file(path)
                    break
        hits.append(
            {
                "store": store_id,
                "accessible": accessible,
                "present": present if accessible else None,
                "status": (
                    "present"
                    if accessible and present
                    else "absent"
                    if accessible
                    else "inaccessible"
                ),
                "relpath": relpath,
                "sha256": sha256,
            }
        )
    return hits


def _fred_receipt(spec: dict[str, Any] | None) -> dict[str, Any] | None:
    if not spec:
        return None
    path = FRED_ROOT / str(spec["relpath"])
    last_date = None
    n_rows = None
    accessible = False
    present = False
    try:
        accessible = FRED_ROOT.is_dir()
        present = accessible and path.is_file()
    except OSError:
        accessible = False
        present = False
    if present:
        lines = path.read_text(encoding="utf-8").splitlines()
        n_rows = max(len(lines) - 1, 0)
        for line in reversed(lines[1:]):
            stamp = line.split(",", 1)[0].strip()
            if stamp:
                last_date = stamp
                break
    return {
        "id": spec["id"],
        "label": spec["label"],
        "accessible": accessible,
        "present": present if accessible else None,
        "status": "present" if present else "absent" if accessible else "inaccessible",
        "relpath": spec["relpath"],
        "sha256": _sha256_file(path) if present else None,
        "n_rows": n_rows,
        "last_observation_date": last_date,
        "cutoff": CUTOFF,
        "usable_as_wanted_driver": False,
        "reason": "distinct_series_not_the_wanted_etf",
    }


def _wti_receipt() -> dict[str, Any]:
    accessible = False
    present = False
    try:
        accessible = WTI_EQUITY.parent.is_dir()
        present = accessible and WTI_EQUITY.is_file()
    except OSError:
        accessible = False
        present = False
    return {
        "id": "WTI",
        "accessible": accessible,
        "present": present if accessible else None,
        "status": "present" if present else "absent" if accessible else "inaccessible",
        "relpath": "eod_extra/WTI.parquet" if present else None,
        "sha256": _sha256_file(WTI_EQUITY) if present else None,
        "usable_as_uso": False,
        "reason": "local_wti_ticker_is_equity_not_crude",
    }


def build_driver_coverage_gaps() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    wti = _wti_receipt()
    for ticker in WANTED_MISSING:
        spec = GAP_SPECS[ticker]
        hits = _store_hits(ticker)
        present = any(item["present"] is True for item in hits)
        inaccessible = any(item["status"] == "inaccessible" for item in hits)
        related = _fred_receipt(spec.get("related_distinct"))
        rejected = list(spec["not_equivalent_to"])
        if ticker == "USO":
            rejected.append("WTI")
        if present:
            reason = "wanted_etf_file_present_but_not_validated"
        elif inaccessible:
            reason = "wanted_etf_store_inaccessible"
        else:
            reason = "wanted_etf_absent_from_authorized_local_stores"
        rows.append(
            {
                "id": ticker,
                "label": spec["label"],
                "status": "present_unvalidated" if present else "unavailable",
                "coefficient": None,
                "sample_count": None,
                "uncertainty": None,
                "source_receipt": None,
                "reason": reason,
                "searched": hits,
                "rejected_substitutes": rejected,
                "related_distinct_series": related,
                "minimum_evidence": spec["minimum_evidence"],
                "cutoff": CUTOFF,
                "causal_claim": False,
                "alpha_claim": False,
            }
        )
    missing = [row["id"] for row in rows if row["status"] != "ok"]
    return {
        "schema_id": "driver_coverage_gaps_v1",
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "qualification": False,
        "cutoff": CUTOFF,
        "allowlist_requested": 28,
        "allowlist_present": 22,
        "missing_count": len(missing),
        "filled_from_new_source": 0,
        "missing_ids": missing,
        "wti_equity_rejected": wti,
        "rows": rows,
        "note": (
            "No new valid local source exists for the six missing driver ETFs. "
            "Coefficients stay unmeasured. Distinct FRED prints are not ETF substitutes."
        ),
    }


def attach_driver_coverage_gaps(payload: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    gaps = build_driver_coverage_gaps()
    study_as_of = payload.get("as_of")
    gaps["inventory_scope"] = "latest_local_inventory"
    gaps["historical_pit"] = False
    gaps["descriptive_only"] = True
    gaps["inventory_is_study_as_of"] = False
    gaps["study_as_of"] = study_as_of if isinstance(study_as_of, str) else None
    out["driver_gaps"] = gaps
    return out
