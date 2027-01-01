"""Read-only research source coverage from injected snapshots or allowlisted caches.

This module never fetches, never opens a broker session, never reads ``.env``
or secrets, and never defaults to operator disk. Tenant callers fail closed
until a tenant-scoped snapshot is injected. Source health is not predictive
validity and is not impact validation.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timezone
from itertools import islice
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from core.point_in_time import market_today

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_source_coverage_v1"
AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_STALE = "stale"
STATUS_MISSING = "missing"
STATUS_UNAVAILABLE = "unavailable"
STATUS_UNCHECKED = "unchecked"
STATUS_INVALID = "invalid"
STATUS_EMPTY = "empty"

SECTION_PRICE = "price_cache"
SECTION_PIT = "pit_membership"
SECTION_SEC = "sec_filing"
SECTION_EARNINGS = "earnings_expectations"
SECTION_DRIVERS = "driver_sources"
SECTION_BENCHMARK = "benchmark_basis"
SECTIONS: tuple[str, ...] = (
    SECTION_PRICE,
    SECTION_PIT,
    SECTION_SEC,
    SECTION_EARNINGS,
    SECTION_DRIVERS,
    SECTION_BENCHMARK,
)

ALLOWED_SCOPE_KEYS: tuple[str, ...] = (
    "compact_dir",
    "us_all_compact_dir",
    "price_cache_dir",
    "sec_dir",
    "filing_intel_dir",
    "earnings_cache_path",
    "sp500_pit_path",
)

COMPACT_ALLOWLIST_FILES: tuple[str, ...] = (
    "membership_sp1500.csv",
    "membership_sp500.csv",
    "membership_sp400_sp600.csv",
    "membership_russell3000.csv",
    "membership_spells.csv",
    "excluded_spells.csv",
    "cik_map.csv",
    "sector_map.csv",
    "build_summary.json",
    "refresh/status.json",
)
COMPACT_ALLOWLIST_DIRS: tuple[str, ...] = ("eod", "eod_extra", "export", "refresh")
SEC_ALLOWLIST_FILES: tuple[str, ...] = (
    "eps_facts.parquet",
    "eps_facts_us_all.parquet",
    "balance_facts.parquet",
)
PRICE_CACHE_META = "_meta.json"

DRIVER_MARKET: tuple[str, ...] = ("SPY", "QQQ", "IWM")
DRIVER_SECTOR: tuple[str, ...] = (
    "XLB",
    "XLC",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLRE",
    "XLU",
    "XLV",
    "XLY",
)
DRIVER_THEME: tuple[str, ...] = ("SMH", "SOXX", "XBI", "CIBR", "HACK", "ITA", "QTUM")
DRIVER_WANTED_MISSING: tuple[str, ...] = ("USO", "GLD", "SLV", "TLT", "HYG", "UUP")
DRIVER_INDEX: tuple[str, ...] = ("VIX",)
DRIVER_ALLOWLIST: tuple[str, ...] = tuple(
    dict.fromkeys(DRIVER_MARKET + DRIVER_SECTOR + DRIVER_THEME + DRIVER_WANTED_MISSING + DRIVER_INDEX)
)

MAX_JSON_BYTES = 20_000_000
MAX_CSV_ROWS = 20_000
MAX_DIR_ENTRIES = 30_000
MAX_EXPORT_DIRS = 40
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9._-]{0,15}$")
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
NO_BARS_AS_OF = "no_bars_on_or_before_as_of"
NO_BAR_DATES = "no_readable_bar_dates"
UNDATED_INVENTORY_NOTE = "File counts are the current inventory. They carry no dates, so they are not as-of counts."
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

ORIGINAL_SOURCE_LINKS: dict[str, str] = {
    "sec_edgar": "https://www.sec.gov/edgar/search/",
    "sec_companyfacts": "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip",
    "eodhd": "https://eodhd.com/",
    "yahoo_finance": "https://finance.yahoo.com/",
    "sp500_pit": "https://github.com/fja05680/sp500",
}

STANDING_CAVEATS: tuple[str, ...] = (
    "Source health is not predictive validity and is not a profit-factor result.",
    "Coverage counts are input completeness, not impact validation.",
    "Missing values stay unknown. A measured zero stays zero.",
    "No network, live API, Schwab, scheduler, or dashboard live check is used.",
    "Tenant callers never receive operator artifacts.",
    "Compact close is split-adjusted price, not certified dividend total return.",
    "Earnings cache stored_at is cache write time, not estimate vintage.",
    "Today's GICS map is not point-in-time sector membership.",
)


def research_source_coverage_contract() -> dict[str, Any]:
    """Pure JSON contract for a later isolated route and nav host."""
    return {
        "schema_id": SCHEMA_ID,
        "module": "core.research_source_coverage",
        "functions": {
            "build_research_source_coverage": {
                "kwargs": ["snapshot", "data_scope", "audience", "as_of"],
                "returns": "JSON coverage payload with sections, sources, counts, and caveats",
            },
            "research_source_coverage_contract": {
                "returns": "This contract",
            },
        },
        "audience_default": AUDIENCE_TENANT,
        "fail_closed_without_scope": True,
        "tenant_reads_disk": False,
        "allowed_scope_keys": list(ALLOWED_SCOPE_KEYS),
        "sections": list(SECTIONS),
        "network": False,
        "live_api": False,
        "live_check": False,
        "predictive_validity": False,
        "integration": {
            "host_id": "researchSourceCoverageBody",
            "css_href": "/static/researchSourceCoverage.css",
            "js_module": "/static/modules/researchSourceCoverage.js",
            "html_export": "researchSourceCoverageHtml",
            "bind_export": "bindResearchSourceCoverage",
            "route_later": "GET /api/research-desk/source-coverage",
            "nav_aliases_later": ["source-coverage", "data-sources"],
            "tenant_rule": "Do not pass operator compact, cache, filing, or earnings paths to tenants.",
        },
    }


def build_research_source_coverage(
    *,
    snapshot: Mapping[str, Any] | None = None,
    data_scope: Mapping[str, Any] | None = None,
    audience: str = AUDIENCE_TENANT,
    as_of: Any = None,
) -> dict[str, Any]:
    """Build a coverage payload from an injected snapshot or allowlisted caches.

    Bars, filings, membership spells, and cache stamps dated after ``as_of`` are
    left out. A measured scope without ``as_of`` uses today.
    """
    role = _audience(audience)
    cutoff = _parse_as_of(as_of)
    envelope = _envelope(audience=role, as_of=cutoff)
    if role not in ALLOWED_AUDIENCES:
        return {
            **envelope,
            "status": STATUS_INVALID,
            "reason": "invalid_audience",
            "authorized": False,
            "authorization": "not_authorized",
        }
    if cutoff is None and as_of not in (None, ""):
        return {
            **envelope,
            "status": STATUS_INVALID,
            "reason": "invalid_as_of",
            "authorized": False,
            "authorization": "not_authorized",
        }
    if snapshot is not None:
        if not isinstance(snapshot, Mapping):
            return {
                **envelope,
                "status": STATUS_INVALID,
                "reason": "snapshot_not_object",
                "authorized": False,
                "authorization": "not_authorized",
            }
        if role == AUDIENCE_TENANT and not _tenant_snapshot_allowed(snapshot):
            return _closed_payload(envelope, reason="tenant_operator_artifact_forbidden")
        if cutoff is not None and _snapshot_after(snapshot, cutoff):
            return _closed_payload(envelope, reason="snapshot_after_as_of")
        return _normalize_snapshot(snapshot, envelope=envelope, audience=role, as_of=cutoff)
    if role == AUDIENCE_TENANT:
        return _closed_payload(envelope, reason="tenant_scope_required")
    if not isinstance(data_scope, Mapping) or not data_scope:
        return _closed_payload(envelope, reason="data_scope_required")
    scope_error = _validate_scope(data_scope)
    if scope_error:
        return {
            **envelope,
            "status": STATUS_INVALID,
            "reason": scope_error,
            "authorized": False,
            "authorization": "not_authorized",
        }
    cutoff = cutoff or date.fromisoformat(market_today())
    return _measure_scope(data_scope, envelope=_envelope(audience=role, as_of=cutoff), as_of=cutoff)


def _measure_scope(
    data_scope: Mapping[str, Any],
    *,
    envelope: dict[str, Any],
    as_of: date,
) -> dict[str, Any]:
    checked_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = []
    sections: dict[str, dict[str, Any]] = {key: _empty_section(key) for key in SECTIONS}

    compact_dir = _injected_dir(data_scope, "compact_dir")
    us_all_dir = _injected_dir(data_scope, "us_all_compact_dir")
    price_cache_dir = _injected_dir(data_scope, "price_cache_dir")
    sec_dir = _injected_dir(data_scope, "sec_dir")
    filing_dir = _injected_dir(data_scope, "filing_intel_dir")
    earnings_path = _injected_file(data_scope, "earnings_cache_path")
    pit_path = _injected_file(data_scope, "sp500_pit_path")

    price_sources, price_uncovered = _measure_price_section(
        compact_dir=compact_dir,
        us_all_dir=us_all_dir,
        price_cache_dir=price_cache_dir,
        as_of=as_of,
        checked_at=checked_at,
    )
    pit_sources, pit_uncovered = _measure_pit_section(
        compact_dir=compact_dir,
        pit_path=pit_path,
        as_of=as_of,
        checked_at=checked_at,
    )
    sec_sources, sec_uncovered = _measure_sec_section(
        compact_dir=compact_dir,
        sec_dir=sec_dir,
        filing_dir=filing_dir,
        as_of=as_of,
        checked_at=checked_at,
    )
    earn_sources, earn_uncovered = _measure_earnings_section(
        earnings_path=earnings_path,
        as_of=as_of,
        checked_at=checked_at,
    )
    driver_sources, driver_uncovered = _measure_driver_section(
        compact_dir=compact_dir,
        as_of=as_of,
        checked_at=checked_at,
    )
    bench_sources, bench_uncovered = _measure_benchmark_section(
        compact_dir=compact_dir,
        price_cache_dir=price_cache_dir,
        as_of=as_of,
        checked_at=checked_at,
    )

    grouped = {
        SECTION_PRICE: price_sources,
        SECTION_PIT: pit_sources,
        SECTION_SEC: sec_sources,
        SECTION_EARNINGS: earn_sources,
        SECTION_DRIVERS: driver_sources,
        SECTION_BENCHMARK: bench_sources,
    }
    uncovered.extend(price_uncovered)
    uncovered.extend(pit_uncovered)
    uncovered.extend(sec_uncovered)
    uncovered.extend(earn_uncovered)
    uncovered.extend(driver_uncovered)
    uncovered.extend(bench_uncovered)

    for section_id, rows in grouped.items():
        sources.extend(rows)
        sections[section_id] = _section_from_sources(section_id, rows)

    counts = _count_sources(sources)
    status = _payload_status(counts)
    return {
        **envelope,
        "status": status,
        "reason": None,
        "authorized": True,
        "authorization": "injected_scope",
        "checked_at": checked_at,
        "abspath_omitted": True,
        "counts": counts,
        "sections": sections,
        "sources": sources,
        "uncovered": uncovered,
        "manual_sources": [row for row in uncovered if row.get("manual") is True],
        "impact_validation": _impact_block(),
        "caveats": list(STANDING_CAVEATS),
        "documentation": _documentation(),
    }


def _measure_price_section(
    *,
    compact_dir: Path | None,
    us_all_dir: Path | None,
    price_cache_dir: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = []

    if compact_dir is None:
        sources.append(_unchecked_source("eodhd_compact", SECTION_PRICE, "EODHD compact daily bars", "pricing"))
        uncovered.append(_uncovered("eodhd_compact", "compact_dir_not_injected", SECTION_PRICE))
    elif not compact_dir.is_dir():
        sources.append(
            _source(
                source_id="eodhd_compact",
                section=SECTION_PRICE,
                role="pricing",
                label="EODHD compact daily bars",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                original_url=ORIGINAL_SOURCE_LINKS["eodhd"],
                reason="compact_dir_missing",
            )
        )
    else:
        eod_count = _count_parquet(compact_dir / "eod")
        extra_count = _count_parquet(compact_dir / "eod_extra")
        refresh_now = _read_json_allowlisted(compact_dir, "refresh/status.json")
        refresh = _dated_through(refresh_now, ("latest_bar_date", "last_run_end"), as_of)
        refresh_withheld = refresh_now is not None and refresh is None
        build_now = _read_json_allowlisted(compact_dir, "build_summary.json")
        build = _dated_through(build_now, ("built",), as_of)
        export = _latest_export_manifest(compact_dir, as_of)
        latest_bar = _text((refresh or {}).get("latest_bar_date"))
        last_success = _visible(
            _text((refresh or {}).get("last_run_end")) or _text((export or {}).get("written")), as_of
        )
        only_later_bars = False
        if latest_bar is None:
            sample = _sample_bar_span(compact_dir / "eod", ("AAPL", "A", "MSFT"), as_of)
            # A withheld export can leave an older session behind, so the measured bars also count.
            known = [day for day in (_text((export or {}).get("session")), (sample or {}).get("last")) if day]
            latest_bar = max(known) if known else None
            only_later_bars = latest_bar is None and _only_after_cutoff(sample)
        universe = _int_or_none((refresh or {}).get("universe_size"))
        updated = _int_or_none((refresh or {}).get("tickers_updated"))
        missing_export = _int_or_none((export or {}).get("missing"))
        failures = _int_or_none((refresh or {}).get("failures_count"))
        stale_active = (refresh or {}).get("stale_active")
        stale_n = len(stale_active) if isinstance(stale_active, list) else None
        status = _bar_store_status(eod_count, latest_bar, only_later_bars, as_of)
        if status == STATUS_OK and (refresh_withheld or missing_export not in (None, 0) or failures not in (None, 0)):
            status = STATUS_PARTIAL
        sector_coverage = None
        if isinstance((refresh or {}).get("universe_by_source"), Mapping):
            sector_coverage = {
                str(key): _int_or_none(value) for key, value in (refresh or {}).get("universe_by_source", {}).items()
            }
        sources.append(
            _source(
                source_id="eodhd_compact",
                section=SECTION_PRICE,
                role="pricing",
                label="EODHD compact daily bars",
                status=status,
                checked=True,
                last_check=_mtime_iso(compact_dir / "refresh" / "status.json") or checked_at,
                last_success=last_success,
                last_bar=latest_bar,
                original_url=ORIGINAL_SOURCE_LINKS["eodhd"],
                relpath="compact",
                coverage={
                    "eod_files": eod_count,
                    "eod_extra_files": extra_count,
                    "universe_size": universe,
                    "tickers_updated": updated,
                    "export_missing": missing_export,
                    "failures_count": failures,
                    "stale_active": stale_n,
                    "build_tickers": _int_or_none((build or {}).get("tickers")),
                    "build_no_file": len((build or {}).get("no_file") or [])
                    if isinstance((build or {}).get("no_file"), list)
                    else None,
                },
                sector_coverage=sector_coverage,
                missing_fields=_missing_fields(
                    {
                        "latest_bar_date": latest_bar,
                        "universe_size": universe,
                        "refresh_status": refresh,
                    }
                ),
                price_basis=_text((build_now or {}).get("price_basis")) or "split_adjusted_close",
                notes=_inventory_notes(
                    "Refresh status is cached metadata. This is not a live Schwab check."
                    + (" The stored refresh ran after as_of, so its counts are withheld." if refresh_withheld else ""),
                    as_of,
                ),
                reason=_bar_store_reason(eod_count, latest_bar, only_later_bars),
            )
        )

    if us_all_dir is None:
        sources.append(_unchecked_source("eodhd_us_all", SECTION_PRICE, "EODHD us_all daily bars", "pricing"))
        uncovered.append(_uncovered("eodhd_us_all", "us_all_compact_dir_not_injected", SECTION_PRICE))
    elif not us_all_dir.is_dir():
        sources.append(
            _source(
                source_id="eodhd_us_all",
                section=SECTION_PRICE,
                role="pricing",
                label="EODHD us_all daily bars",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                reason="us_all_compact_dir_missing",
            )
        )
    else:
        file_count = _count_parquet(us_all_dir)
        sample = _sample_bar_span(us_all_dir, ("AAPL", "A", "MSFT"), as_of)
        last_bar = sample.get("last") if sample else None
        status = _bar_store_status(file_count, last_bar, _only_after_cutoff(sample), as_of)
        sources.append(
            _source(
                source_id="eodhd_us_all",
                section=SECTION_PRICE,
                role="pricing",
                label="EODHD us_all daily bars",
                status=status,
                checked=True,
                last_check=_mtime_iso(us_all_dir) or checked_at,
                last_success=last_bar,
                last_bar=last_bar,
                original_url=ORIGINAL_SOURCE_LINKS["eodhd"],
                relpath="us_all/compact",
                coverage={
                    "files": file_count,
                    "sample_ticker": sample.get("ticker") if sample else None,
                    "sample_bars": sample.get("n") if sample else None,
                    "sample_first": sample.get("first") if sample else None,
                    "sample_last": last_bar,
                },
                missing_fields=_missing_fields({"sample_last": last_bar, "files": file_count}),
                notes=_inventory_notes(
                    "us_all last bar is sampled from an allowlisted file. Full-universe last-bar scan is not run.",
                    as_of,
                ),
                reason=_bar_store_reason(file_count, last_bar, _only_after_cutoff(sample)),
            )
        )

    if price_cache_dir is None:
        sources.append(_unchecked_source("backtest_price_cache", SECTION_PRICE, "Backtest price cache", "pricing"))
        uncovered.append(_uncovered("backtest_price_cache", "price_cache_dir_not_injected", SECTION_PRICE))
    elif not price_cache_dir.is_dir():
        sources.append(
            _source(
                source_id="backtest_price_cache",
                section=SECTION_PRICE,
                role="pricing",
                label="Backtest price cache",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                reason="price_cache_dir_missing",
            )
        )
    else:
        file_count = _count_parquet(price_cache_dir)
        meta = _read_json_file(price_cache_dir / PRICE_CACHE_META, root=price_cache_dir)
        spy_span = _bar_span(price_cache_dir / "SPY.parquet", root=price_cache_dir, as_of=as_of)
        meta_spy_last = None
        if isinstance((meta or {}).get("tickers"), Mapping):
            spy_meta = (meta or {}).get("tickers", {}).get("SPY")
            if isinstance(spy_meta, Mapping):
                meta_spy_last = _visible(_text(spy_meta.get("last")), as_of)
        measured_last = spy_span.get("last") if spy_span else None
        status = _bar_store_status(file_count, measured_last, _only_after_cutoff(spy_span), as_of)
        notes = "price_cache close basis comes from _meta.json when present."
        if meta_spy_last and measured_last and meta_spy_last != measured_last:
            notes = "Measured SPY last bar differs from _meta.json. File bars are authoritative."
            if status == STATUS_OK:
                status = STATUS_PARTIAL
        sources.append(
            _source(
                source_id="backtest_price_cache",
                section=SECTION_PRICE,
                role="pricing",
                label="Backtest price cache",
                status=status,
                checked=True,
                last_check=_mtime_iso(price_cache_dir / PRICE_CACHE_META) or checked_at,
                last_success=_visible(_text((meta or {}).get("fetched_at")), as_of),
                last_bar=measured_last,
                original_url=ORIGINAL_SOURCE_LINKS["yahoo_finance"],
                relpath="price_cache",
                coverage={
                    "files": file_count,
                    "meta_tickers": len((meta or {}).get("tickers") or {})
                    if isinstance((meta or {}).get("tickers"), Mapping)
                    else None,
                    "meta_spy_last": meta_spy_last,
                    "measured_spy_last": measured_last,
                    "measured_spy_bars": spy_span.get("n") if spy_span else None,
                },
                missing_fields=_missing_fields({"measured_spy_last": measured_last, "files": file_count}),
                price_basis="total_return_adjusted" if (meta or {}).get("auto_adjust") is True else "unknown",
                notes=_inventory_notes(notes, as_of),
                reason=_bar_store_reason(file_count, measured_last, _only_after_cutoff(spy_span)),
            )
        )
    return sources, uncovered


def _measure_pit_section(
    *,
    compact_dir: Path | None,
    pit_path: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = []
    membership_files = (
        ("membership_sp1500", "membership_sp1500.csv", "S&P 1500 PIT membership"),
        ("membership_sp500", "membership_sp500.csv", "S&P 500 compact membership"),
        ("membership_russell3000", "membership_russell3000.csv", "Russell 3000 membership"),
    )
    if compact_dir is None:
        for source_id, _name, label in membership_files:
            sources.append(_unchecked_source(source_id, SECTION_PIT, label, "pit_membership"))
            uncovered.append(_uncovered(source_id, "compact_dir_not_injected", SECTION_PIT))
    elif not compact_dir.is_dir():
        for source_id, _name, label in membership_files:
            sources.append(
                _source(
                    source_id=source_id,
                    section=SECTION_PIT,
                    role="pit_membership",
                    label=label,
                    status=STATUS_MISSING,
                    checked=True,
                    last_check=checked_at,
                    reason="compact_dir_missing",
                )
            )
    else:
        for source_id, filename, label in membership_files:
            path = _safe_join(compact_dir, filename)
            measured = _measure_membership_csv(path, as_of) if path is not None else None
            if measured is None:
                sources.append(
                    _source(
                        source_id=source_id,
                        section=SECTION_PIT,
                        role="pit_membership",
                        label=label,
                        status=STATUS_MISSING,
                        checked=True,
                        last_check=checked_at,
                        relpath=filename,
                        reason="membership_file_missing",
                    )
                )
                continue
            status = STATUS_OK
            if measured["blank_start"] or measured["inverted"] or measured["unparseable_dates"]:
                status = STATUS_PARTIAL
            if measured["rows"] == 0:
                status = STATUS_MISSING
            sources.append(
                _source(
                    source_id=source_id,
                    section=SECTION_PIT,
                    role="pit_membership",
                    label=label,
                    status=status,
                    checked=True,
                    last_check=_mtime_iso(path) or checked_at,
                    last_success=_visible(_mtime_iso(path), as_of),
                    relpath=filename,
                    coverage=measured,
                    missing_fields=["verified_start_dates"] if measured["blank_start"] else [],
                    notes="Blank start dates stay unverified. First bar dates are not used to fill membership.",
                )
            )
        excluded = _safe_join(compact_dir, "excluded_spells.csv")
        excluded_measured = _measure_membership_csv(excluded, as_of) if excluded is not None else None
        if excluded_measured is None:
            sources.append(
                _source(
                    source_id="excluded_spells",
                    section=SECTION_PIT,
                    role="pit_membership",
                    label="Excluded membership spells",
                    status=STATUS_MISSING,
                    checked=True,
                    last_check=checked_at,
                    reason="excluded_spells_missing",
                )
            )
        else:
            sources.append(
                _source(
                    source_id="excluded_spells",
                    section=SECTION_PIT,
                    role="pit_membership",
                    label="Excluded membership spells",
                    status=STATUS_PARTIAL,
                    checked=True,
                    last_check=_mtime_iso(excluded) or checked_at,
                    last_success=_visible(_mtime_iso(excluded), as_of),
                    relpath="excluded_spells.csv",
                    coverage=excluded_measured,
                    notes="Excluded spells are omitted from compact prices. Coverage of those spells is not assumed.",
                )
            )

    if pit_path is None:
        sources.append(
            _unchecked_source("sp500_pit_history", SECTION_PIT, "S&P 500 PIT ticker history", "pit_membership")
        )
        uncovered.append(_uncovered("sp500_pit_history", "sp500_pit_path_not_injected", SECTION_PIT, manual=True))
    elif not pit_path.is_file():
        sources.append(
            _source(
                source_id="sp500_pit_history",
                section=SECTION_PIT,
                role="pit_membership",
                label="S&P 500 PIT ticker history",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                original_url=ORIGINAL_SOURCE_LINKS["sp500_pit"],
                reason="sp500_pit_missing",
            )
        )
    else:
        measured = _measure_membership_csv(pit_path, as_of)
        if measured is None:
            sources.append(
                _source(
                    source_id="sp500_pit_history",
                    section=SECTION_PIT,
                    role="pit_membership",
                    label="S&P 500 PIT ticker history",
                    status=STATUS_UNAVAILABLE,
                    checked=True,
                    last_check=checked_at,
                    original_url=ORIGINAL_SOURCE_LINKS["sp500_pit"],
                    reason="sp500_pit_unreadable",
                )
            )
        else:
            sources.append(
                _source(
                    source_id="sp500_pit_history",
                    section=SECTION_PIT,
                    role="pit_membership",
                    label="S&P 500 PIT ticker history",
                    status=STATUS_MISSING
                    if measured["rows"] == 0
                    else (STATUS_PARTIAL if measured["blank_start"] or measured["unparseable_dates"] else STATUS_OK),
                    checked=True,
                    last_check=_mtime_iso(pit_path) or checked_at,
                    last_success=_visible(_mtime_iso(pit_path), as_of),
                    original_url=ORIGINAL_SOURCE_LINKS["sp500_pit"],
                    relpath=pit_path.name,
                    coverage=measured,
                )
            )

    uncovered.append(
        _uncovered(
            "pit_gics_history",
            "historical_gics_membership_not_stored",
            SECTION_PIT,
            manual=True,
        )
    )
    uncovered.append(
        _uncovered(
            "permanent_security_id",
            "no_dated_permanent_id_crosswalk",
            SECTION_PIT,
            manual=True,
        )
    )
    return sources, uncovered


def _measure_sec_section(
    *,
    compact_dir: Path | None,
    sec_dir: Path | None,
    filing_dir: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = []

    if compact_dir is None:
        sources.append(_unchecked_source("cik_map", SECTION_SEC, "Ticker to CIK map", "filings"))
        sources.append(_unchecked_source("sector_map", SECTION_SEC, "Sector map", "filings"))
    elif compact_dir.is_dir():
        cik_path = _safe_join(compact_dir, "cik_map.csv")
        cik = _measure_cik_map(cik_path) if cik_path is not None else None
        if cik is None:
            sources.append(
                _source(
                    source_id="cik_map",
                    section=SECTION_SEC,
                    role="filings",
                    label="Ticker to CIK map",
                    status=STATUS_MISSING,
                    checked=True,
                    last_check=checked_at,
                    original_url=ORIGINAL_SOURCE_LINKS["sec_edgar"],
                    reason="cik_map_missing",
                )
            )
        else:
            status = STATUS_OK if cik["blank_cik"] == 0 else STATUS_PARTIAL
            if cik["rows"] == 0:
                status = STATUS_MISSING
            sources.append(
                _source(
                    source_id="cik_map",
                    section=SECTION_SEC,
                    role="filings",
                    label="Ticker to CIK map",
                    status=status,
                    checked=True,
                    last_check=_mtime_iso(cik_path) or checked_at,
                    last_success=_visible(_mtime_iso(cik_path), as_of),
                    original_url=ORIGINAL_SOURCE_LINKS["sec_edgar"],
                    relpath="cik_map.csv",
                    coverage=cik,
                    missing_fields=["cik"] if cik["blank_cik"] else [],
                    notes=_inventory_notes(None, as_of),
                )
            )
        sector_path = _safe_join(compact_dir, "sector_map.csv")
        sector = _measure_sector_map(sector_path) if sector_path is not None else None
        if sector is None:
            sources.append(
                _source(
                    source_id="sector_map",
                    section=SECTION_SEC,
                    role="filings",
                    label="Sector map",
                    status=STATUS_MISSING,
                    checked=True,
                    last_check=checked_at,
                    reason="sector_map_missing",
                )
            )
        else:
            sources.append(
                _source(
                    source_id="sector_map",
                    section=SECTION_SEC,
                    role="filings",
                    label="Sector map",
                    status=STATUS_PARTIAL,
                    checked=True,
                    last_check=_mtime_iso(sector_path) or checked_at,
                    last_success=_visible(_mtime_iso(sector_path), as_of),
                    relpath="sector_map.csv",
                    coverage=sector,
                    sector_coverage=sector.get("by_etf"),
                    notes=_inventory_notes("gics_today is current membership, not point-in-time GICS.", as_of),
                    missing_fields=["etf"] if sector.get("blank_etf") else [],
                )
            )

    if sec_dir is None:
        sources.append(_unchecked_source("sec_xbrl_facts", SECTION_SEC, "SEC XBRL fact cache", "filings"))
        uncovered.append(_uncovered("sec_xbrl_facts", "sec_dir_not_injected", SECTION_SEC))
    elif not sec_dir.is_dir():
        sources.append(
            _source(
                source_id="sec_xbrl_facts",
                section=SECTION_SEC,
                role="filings",
                label="SEC XBRL fact cache",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                original_url=ORIGINAL_SOURCE_LINKS["sec_companyfacts"],
                reason="sec_dir_missing",
            )
        )
    else:
        facts = []
        latest_filed = None
        total_rows = 0
        any_file = False
        for name in SEC_ALLOWLIST_FILES:
            path = _safe_join(sec_dir, name)
            measured = _measure_sec_parquet(path, as_of) if path is not None and path.is_file() else None
            if measured is None:
                facts.append({"file": name, "present": False, "rows": None, "unique_cik": None, "filed_max": None})
                continue
            any_file = True
            total_rows += measured["rows"] or 0
            filed_max = measured.get("filed_max")
            if filed_max and (latest_filed is None or filed_max > latest_filed):
                latest_filed = filed_max
            facts.append({"file": name, "present": True, **measured})
        no_filings = any_file and latest_filed is None and as_of < date.fromisoformat(market_today())
        status = STATUS_OK if any_file and not no_filings else STATUS_MISSING
        if status == STATUS_OK and latest_filed is None:
            status = STATUS_PARTIAL
        if latest_filed and latest_filed < as_of.isoformat():
            status = STATUS_STALE
        sources.append(
            _source(
                source_id="sec_xbrl_facts",
                section=SECTION_SEC,
                role="filings",
                label="SEC XBRL fact cache",
                status=status,
                checked=True,
                last_check=_mtime_iso(sec_dir) or checked_at,
                last_success=latest_filed,
                last_bar=latest_filed,
                original_url=ORIGINAL_SOURCE_LINKS["sec_companyfacts"],
                relpath="sec",
                coverage={"files": facts, "rows_total": total_rows if any_file else None, "filed_max": latest_filed},
                missing_fields=_missing_fields({"filed_max": latest_filed}),
                notes="companyfacts.zip is not opened. Fact parquet files are the measured cache.",
                reason="no_filings_on_or_before_as_of" if no_filings else None,
            )
        )

    if filing_dir is None:
        sources.append(_unchecked_source("filing_intel_cache", SECTION_SEC, "Filing Intelligence cache", "filings"))
        uncovered.append(_uncovered("filing_intel_cache", "filing_intel_dir_not_injected", SECTION_SEC))
    elif not filing_dir.is_dir():
        sources.append(
            _source(
                source_id="filing_intel_cache",
                section=SECTION_SEC,
                role="filings",
                label="Filing Intelligence cache",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                original_url=ORIGINAL_SOURCE_LINKS["sec_edgar"],
                reason="filing_intel_dir_missing",
            )
        )
    else:
        counts = {
            "submissions": _count_entries(filing_dir / "submissions"),
            "facts": _count_entries(filing_dir / "facts"),
            "filings": _count_entries(filing_dir / "filings"),
            "sections": _count_entries(filing_dir / "sections"),
            "daily_index": _count_entries(filing_dir / "daily_index"),
            "pending": _count_entries(filing_dir / "pending"),
        }
        submissions = counts["submissions"]
        status = STATUS_OK if submissions else STATUS_MISSING
        if submissions is not None and submissions > 0 and (counts["daily_index"] == 0 or (counts["pending"] or 0) > 0):
            status = STATUS_PARTIAL
        sources.append(
            _source(
                source_id="filing_intel_cache",
                section=SECTION_SEC,
                role="filings",
                label="Filing Intelligence cache",
                status=status,
                checked=True,
                last_check=_mtime_iso(filing_dir) or checked_at,
                last_success=_visible(_mtime_iso(filing_dir / "submissions") or _mtime_iso(filing_dir), as_of),
                original_url=ORIGINAL_SOURCE_LINKS["sec_edgar"],
                relpath=".filing_intel",
                coverage=counts,
                missing_fields=_missing_fields({"submissions": submissions, "daily_index": counts["daily_index"]}),
                notes=_inventory_notes("Cache counts are local files. They are not a live EDGAR pull.", as_of),
            )
        )
    uncovered.append(
        _uncovered("sec_filing_text_universe", "full_universe_filing_text_not_cached", SECTION_SEC, manual=True)
    )
    return sources, uncovered


def _measure_earnings_section(
    *,
    earnings_path: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = [
        _uncovered("estimate_vintage", "pre_release_estimate_vintage_not_stored", SECTION_EARNINGS, manual=True),
        _uncovered("earnings_hour_basis", "release_hour_and_eps_basis_not_stored", SECTION_EARNINGS, manual=True),
    ]
    if earnings_path is None:
        sources.append(_unchecked_source("earnings_cache", SECTION_EARNINGS, "Earnings expectations cache", "earnings"))
        uncovered.append(_uncovered("earnings_cache", "earnings_cache_path_not_injected", SECTION_EARNINGS))
        return sources, uncovered
    if not earnings_path.is_file():
        sources.append(
            _source(
                source_id="earnings_cache",
                section=SECTION_EARNINGS,
                role="earnings",
                label="Earnings expectations cache",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                reason="earnings_cache_missing",
            )
        )
        return sources, uncovered
    measured = _measure_earnings_cache(earnings_path, as_of)
    if measured is None:
        sources.append(
            _source(
                source_id="earnings_cache",
                section=SECTION_EARNINGS,
                role="earnings",
                label="Earnings expectations cache",
                status=STATUS_UNAVAILABLE,
                checked=True,
                last_check=checked_at,
                reason="earnings_cache_unreadable",
            )
        )
        return sources, uncovered
    last_success = measured.get("stored_at_max")
    status = STATUS_OK
    if measured.get("rows_with_hour") == 0 or measured.get("rows_with_basis") == 0:
        status = STATUS_PARTIAL
    if last_success:
        last_day = last_success[:10]
        if DATE_RE.match(last_day) and last_day < as_of.isoformat():
            status = STATUS_STALE
    no_entries = measured.get("tickers") == 0 and as_of < date.fromisoformat(market_today())
    if no_entries:
        status = STATUS_MISSING
    sources.append(
        _source(
            source_id="earnings_cache",
            section=SECTION_EARNINGS,
            role="earnings",
            label="Earnings expectations cache",
            status=status,
            checked=True,
            last_check=_mtime_iso(earnings_path) or checked_at,
            last_success=last_success,
            relpath=earnings_path.name,
            coverage=measured,
            missing_fields=_missing_fields(
                {
                    "hour": measured.get("rows_with_hour"),
                    "eps_basis": measured.get("rows_with_basis"),
                    "estimate_vintage": None,
                }
            ),
            notes="estimate_eps is a stored cache field. It is not a verified pre-release vintage.",
            reason="no_entries_stored_on_or_before_as_of" if no_entries else None,
        )
    )
    return sources, uncovered


def _measure_driver_section(
    *,
    compact_dir: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = [
        _uncovered("wti_spot", "wti_spot_not_a_local_series", SECTION_DRIVERS, manual=True),
        _uncovered("french_industry", "kenneth_french_industry_files_not_bundled", SECTION_DRIVERS, manual=True),
    ]
    if compact_dir is None:
        sources.append(_unchecked_source("driver_allowlist", SECTION_DRIVERS, "Driver study allowlist", "drivers"))
        uncovered.append(_uncovered("driver_allowlist", "compact_dir_not_injected", SECTION_DRIVERS))
        return sources, uncovered
    if not compact_dir.is_dir():
        sources.append(
            _source(
                source_id="driver_allowlist",
                section=SECTION_DRIVERS,
                role="drivers",
                label="Driver study allowlist",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                reason="compact_dir_missing",
            )
        )
        return sources, uncovered
    present: list[str] = []
    missing: list[str] = []
    last_bars: dict[str, str | None] = {}
    for ticker in DRIVER_ALLOWLIST:
        path = _resolve_compact_bar(compact_dir, ticker)
        if path is None:
            missing.append(ticker)
            last_bars[ticker] = None
            continue
        last = (_bar_span(path, root=compact_dir, as_of=as_of) or {}).get("last")
        last_bars[ticker] = last
        (present if last else missing).append(ticker)
    wanted_missing = [ticker for ticker in DRIVER_WANTED_MISSING if ticker in missing]
    status = STATUS_OK if not missing else STATUS_PARTIAL
    sample_last = last_bars.get("SPY")
    if sample_last and sample_last < as_of.isoformat():
        status = STATUS_STALE
    sources.append(
        _source(
            source_id="driver_allowlist",
            section=SECTION_DRIVERS,
            role="drivers",
            label="Driver study allowlist",
            status=status,
            checked=True,
            last_check=checked_at,
            last_success=sample_last,
            last_bar=sample_last,
            original_url=ORIGINAL_SOURCE_LINKS["eodhd"],
            relpath="compact",
            coverage={
                "requested": len(DRIVER_ALLOWLIST),
                "present": len(present),
                "missing": len(missing),
                "missing_tickers": missing,
                "wanted_missing_proxies": wanted_missing,
                "groups": {
                    "market": _group_count(DRIVER_MARKET, present),
                    "sector_etf": _group_count(DRIVER_SECTOR, present),
                    "theme_proxy": _group_count(DRIVER_THEME, present),
                    "wanted_missing_proxies": _group_count(DRIVER_WANTED_MISSING, present),
                    "index_proxy": _group_count(DRIVER_INDEX, present),
                },
            },
            notes="USO, when absent, stays a gap. XLE is an energy-equity proxy, not WTI spot. Local WTI equity is rejected.",
        )
    )
    for ticker in wanted_missing:
        uncovered.append(_uncovered(ticker, "wanted_driver_proxy_missing", SECTION_DRIVERS, manual=True))
    return sources, uncovered


def _measure_benchmark_section(
    *,
    compact_dir: Path | None,
    price_cache_dir: Path | None,
    as_of: date,
    checked_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    uncovered: list[dict[str, Any]] = [
        _uncovered("total_return_benchmark", "certified_total_return_index_not_stored", SECTION_BENCHMARK, manual=True)
    ]
    if compact_dir is None:
        sources.append(
            _unchecked_source("compact_benchmarks", SECTION_BENCHMARK, "Compact benchmark ETFs", "benchmark")
        )
        uncovered.append(_uncovered("compact_benchmarks", "compact_dir_not_injected", SECTION_BENCHMARK))
    elif not compact_dir.is_dir():
        sources.append(
            _source(
                source_id="compact_benchmarks",
                section=SECTION_BENCHMARK,
                role="benchmark",
                label="Compact benchmark ETFs",
                status=STATUS_MISSING,
                checked=True,
                last_check=checked_at,
                reason="compact_dir_missing",
            )
        )
    else:
        rows = []
        missing = []
        latest = None
        for ticker in DRIVER_MARKET:
            path = _resolve_compact_bar(compact_dir, ticker)
            span = _bar_span(path, root=compact_dir, as_of=as_of) if path is not None else None
            if path is None or span is None or span.get("last") is None:
                missing.append(ticker)
                rows.append(
                    {
                        "ticker": ticker,
                        "present": False,
                        "n": None,
                        "first": None,
                        "last": None,
                        "close_basis": None,
                        "adjusted_close_distinct": None,
                    }
                )
                continue
            basis = _benchmark_basis(path, root=compact_dir, as_of=as_of)
            last = span.get("last")
            if last and (latest is None or last > latest):
                latest = last
            rows.append(
                {
                    "ticker": ticker,
                    "present": True,
                    "n": span.get("n"),
                    "first": span.get("first"),
                    "last": last,
                    "close_basis": basis.get("close_basis"),
                    "adjusted_close_distinct": basis.get("adjusted_close_distinct"),
                    "price_only": basis.get("price_only"),
                }
            )
        status = STATUS_OK if not missing else STATUS_PARTIAL
        if latest and latest < as_of.isoformat():
            status = STATUS_STALE
        sources.append(
            _source(
                source_id="compact_benchmarks",
                section=SECTION_BENCHMARK,
                role="benchmark",
                label="Compact benchmark ETFs",
                status=status,
                checked=True,
                last_check=checked_at,
                last_success=latest,
                last_bar=latest,
                original_url=ORIGINAL_SOURCE_LINKS["eodhd"],
                relpath="compact/eod_extra",
                coverage={"benchmarks": rows, "missing": missing, "present": len(DRIVER_MARKET) - len(missing)},
                notes="SPY/QQQ/IWM compact close is a split-adjusted price proxy, not a certified total-return index.",
            )
        )

    if price_cache_dir is None:
        sources.append(
            _unchecked_source("price_cache_spy", SECTION_BENCHMARK, "Price-cache SPY benchmark", "benchmark")
        )
    elif price_cache_dir.is_dir():
        span = _bar_span(price_cache_dir / "SPY.parquet", root=price_cache_dir, as_of=as_of)
        only_later_bars = _only_after_cutoff(span)
        meta = _read_json_file(price_cache_dir / PRICE_CACHE_META, root=price_cache_dir)
        last = span.get("last") if span else None
        status = STATUS_OK if last else STATUS_MISSING
        if last and last < as_of.isoformat():
            status = STATUS_STALE
        sources.append(
            _source(
                source_id="price_cache_spy",
                section=SECTION_BENCHMARK,
                role="benchmark",
                label="Price-cache SPY benchmark",
                status=status,
                checked=True,
                last_check=_mtime_iso(price_cache_dir / "SPY.parquet") or checked_at,
                last_success=last,
                last_bar=last,
                original_url=ORIGINAL_SOURCE_LINKS["yahoo_finance"],
                relpath="price_cache/SPY.parquet",
                coverage={
                    "present": last is not None,
                    "n": span.get("n") if span else None,
                    "first": span.get("first") if span else None,
                    "last": last,
                    "auto_adjust": (meta or {}).get("auto_adjust") if isinstance(meta, Mapping) else None,
                },
                price_basis="total_return_adjusted"
                if isinstance(meta, Mapping) and meta.get("auto_adjust") is True
                else "unknown",
                notes="price_cache SPY uses the cache meta basis. It is a different store from compact split-adjusted close.",
                reason=_bar_store_reason(1 if span else 0, last, only_later_bars),
            )
        )
    return sources, uncovered


def _normalize_snapshot(
    snapshot: Mapping[str, Any],
    *,
    envelope: dict[str, Any],
    audience: str,
    as_of: date | None,
) -> dict[str, Any]:
    sources_in = snapshot.get("sources")
    sources: list[dict[str, Any]] = []
    if isinstance(sources_in, Sequence) and not isinstance(sources_in, (str, bytes)):
        for raw in sources_in:
            if isinstance(raw, Mapping):
                sources.append(_sanitize_source(raw, audience=audience))
    uncovered_in = snapshot.get("uncovered")
    uncovered: list[dict[str, Any]] = []
    if isinstance(uncovered_in, Sequence) and not isinstance(uncovered_in, (str, bytes)):
        for raw in uncovered_in:
            if isinstance(raw, Mapping):
                uncovered.append(_sanitize_uncovered(raw))
    sections: dict[str, dict[str, Any]] = {}
    raw_sections = snapshot.get("sections")
    for section_id in SECTIONS:
        rows = [row for row in sources if row.get("section") == section_id]
        if isinstance(raw_sections, Mapping) and isinstance(raw_sections.get(section_id), Mapping):
            sections[section_id] = _section_from_sources(section_id, rows)
        else:
            sections[section_id] = _section_from_sources(section_id, rows)
    counts = _count_sources(sources)
    status = _text(snapshot.get("status")) or _payload_status(counts)
    if status not in {
        STATUS_OK,
        STATUS_PARTIAL,
        STATUS_STALE,
        STATUS_MISSING,
        STATUS_UNAVAILABLE,
        STATUS_UNCHECKED,
        STATUS_INVALID,
        STATUS_EMPTY,
    }:
        status = _payload_status(counts)
    return {
        **envelope,
        "status": status,
        "reason": _text(snapshot.get("reason")),
        "authorized": True,
        "authorization": "injected_snapshot",
        "checked_at": _text(snapshot.get("checked_at")),
        "as_of": as_of.isoformat() if as_of else _text(snapshot.get("as_of")) or envelope.get("as_of"),
        "abspath_omitted": True,
        "counts": counts,
        "sections": sections,
        "sources": sources,
        "uncovered": uncovered,
        "manual_sources": [row for row in uncovered if row.get("manual") is True],
        "impact_validation": _impact_block(),
        "caveats": list(STANDING_CAVEATS),
        "documentation": _documentation(),
        "snapshot": True,
    }


def _sanitize_source(raw: Mapping[str, Any], *, audience: str) -> dict[str, Any]:
    coverage = raw.get("coverage")
    sanitized_coverage = _sanitize_coverage(coverage) if isinstance(coverage, Mapping) else {}
    original_url = _safe_https_url(raw.get("original_url") or raw.get("url"))
    relpath = _safe_relpath(raw.get("relpath"))
    if audience == AUDIENCE_TENANT:
        relpath = None
    return _source(
        source_id=_safe_id(raw.get("id") or raw.get("source_id")) or "unknown_source",
        section=_safe_section(raw.get("section")),
        role=_text(raw.get("role")) or "unknown",
        label=_text(raw.get("label")) or "Unknown source",
        status=_safe_status(raw.get("status")),
        checked=bool(raw.get("checked")) if raw.get("checked") is not None else False,
        last_check=_text(raw.get("last_check")),
        last_success=_text(raw.get("last_success")),
        last_bar=_text(raw.get("last_bar")),
        original_url=original_url,
        relpath=relpath,
        coverage=sanitized_coverage,
        sector_coverage=raw.get("sector_coverage") if isinstance(raw.get("sector_coverage"), Mapping) else None,
        missing_fields=_string_list(raw.get("missing_fields")),
        price_basis=_text(raw.get("price_basis")),
        notes=_text(raw.get("notes")),
        reason=_text(raw.get("reason")),
        stale=raw.get("stale") if isinstance(raw.get("stale"), bool) else None,
    )


def _sanitize_coverage(coverage: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in coverage.items():
        name = str(key)
        if name.lower() in {"path", "abspath", "full_path", "token", "secret"}:
            continue
        if isinstance(value, bool) or value is None:
            out[name] = value
        elif isinstance(value, int) and not isinstance(value, bool):
            out[name] = value
        elif isinstance(value, float):
            out[name] = value if math.isfinite(value) else None
        elif isinstance(value, str):
            out[name] = value
        elif isinstance(value, Mapping):
            out[name] = _sanitize_coverage(value)
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            items: list[Any] = []
            for item in list(value)[:200]:
                if isinstance(item, Mapping):
                    items.append(_sanitize_coverage(item))
                elif isinstance(item, (str, int, float, bool)) or item is None:
                    items.append(item)
            out[name] = items
    return out


def _sanitize_uncovered(raw: Mapping[str, Any]) -> dict[str, Any]:
    return _uncovered(
        _safe_id(raw.get("id") or raw.get("source_id")) or "unknown_gap",
        _text(raw.get("reason")) or "uncovered",
        _safe_section(raw.get("section")),
        manual=bool(raw.get("manual")),
    )


def _closed_payload(envelope: dict[str, Any], *, reason: str) -> dict[str, Any]:
    sources = [
        _unchecked_source("eodhd_compact", SECTION_PRICE, "EODHD compact daily bars", "pricing"),
        _unchecked_source("membership_sp1500", SECTION_PIT, "S&P 1500 PIT membership", "pit_membership"),
        _unchecked_source("sec_xbrl_facts", SECTION_SEC, "SEC XBRL fact cache", "filings"),
        _unchecked_source("earnings_cache", SECTION_EARNINGS, "Earnings expectations cache", "earnings"),
        _unchecked_source("driver_allowlist", SECTION_DRIVERS, "Driver study allowlist", "drivers"),
        _unchecked_source("compact_benchmarks", SECTION_BENCHMARK, "Compact benchmark ETFs", "benchmark"),
    ]
    return {
        **envelope,
        "status": STATUS_UNAVAILABLE,
        "reason": reason,
        "authorized": False,
        "authorization": "not_authorized",
        "abspath_omitted": True,
        "counts": _count_sources(sources),
        "sections": {
            key: _section_from_sources(key, [row for row in sources if row["section"] == key]) for key in SECTIONS
        },
        "sources": sources,
        "uncovered": [
            _uncovered("operator_artifacts", reason, SECTION_PRICE),
        ],
        "manual_sources": [],
        "impact_validation": _impact_block(),
        "caveats": list(STANDING_CAVEATS),
        "documentation": _documentation(),
    }


def _source(
    *,
    source_id: str,
    section: str,
    role: str,
    label: str,
    status: str,
    checked: bool,
    last_check: str | None = None,
    last_success: str | None = None,
    last_bar: str | None = None,
    original_url: str | None = None,
    relpath: str | None = None,
    coverage: Mapping[str, Any] | None = None,
    sector_coverage: Mapping[str, Any] | None = None,
    missing_fields: Sequence[str] | None = None,
    price_basis: str | None = None,
    notes: str | None = None,
    reason: str | None = None,
    stale: bool | None = None,
) -> dict[str, Any]:
    stale_flag = stale if isinstance(stale, bool) else status == STATUS_STALE
    return {
        "id": source_id,
        "section": section,
        "role": role,
        "label": label,
        "checked": checked,
        "status": status,
        "stale": stale_flag,
        "last_check": last_check,
        "last_success": last_success,
        "last_bar": last_bar,
        "original_url": original_url,
        "relpath": relpath,
        "coverage": dict(coverage or {}),
        "sector_coverage": dict(sector_coverage) if isinstance(sector_coverage, Mapping) else None,
        "missing_fields": list(missing_fields or []),
        "price_basis": price_basis,
        "notes": notes,
        "reason": reason,
        "predictive_validity": False,
    }


def _unchecked_source(source_id: str, section: str, label: str, role: str) -> dict[str, Any]:
    return _source(
        source_id=source_id,
        section=section,
        role=role,
        label=label,
        status=STATUS_UNCHECKED,
        checked=False,
        reason="not_injected",
    )


def _uncovered(source_id: str, reason: str, section: str, *, manual: bool = False) -> dict[str, Any]:
    return {
        "id": source_id,
        "section": section,
        "reason": reason,
        "manual": manual,
        "status": STATUS_MISSING,
        "coverage": None,
    }


def _empty_section(section_id: str) -> dict[str, Any]:
    return {
        "id": section_id,
        "status": STATUS_UNCHECKED,
        "checked": 0,
        "unchecked": 0,
        "stale": 0,
        "missing": 0,
        "sources": [],
    }


def _section_from_sources(section_id: str, rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    checked = sum(1 for row in rows if row.get("checked") is True)
    unchecked = sum(1 for row in rows if row.get("checked") is not True)
    stale = sum(1 for row in rows if row.get("stale") is True or row.get("status") == STATUS_STALE)
    missing = sum(1 for row in rows if row.get("status") in {STATUS_MISSING, STATUS_UNAVAILABLE})
    status = STATUS_UNCHECKED
    if rows:
        if any(row.get("status") == STATUS_STALE for row in rows):
            status = STATUS_STALE
        elif any(row.get("status") in {STATUS_MISSING, STATUS_UNAVAILABLE, STATUS_PARTIAL} for row in rows):
            status = STATUS_PARTIAL
        elif all(row.get("status") == STATUS_UNCHECKED for row in rows):
            status = STATUS_UNCHECKED
        else:
            status = STATUS_OK
    return {
        "id": section_id,
        "status": status,
        "checked": checked,
        "unchecked": unchecked,
        "stale": stale,
        "missing": missing,
        "source_ids": [str(row.get("id")) for row in rows],
    }


def _count_sources(sources: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    checked = sum(1 for row in sources if row.get("checked") is True)
    unchecked = sum(1 for row in sources if row.get("checked") is not True)
    stale = sum(1 for row in sources if row.get("stale") is True or row.get("status") == STATUS_STALE)
    missing = sum(1 for row in sources if row.get("status") == STATUS_MISSING)
    unavailable = sum(1 for row in sources if row.get("status") == STATUS_UNAVAILABLE)
    return {
        "sources": len(sources),
        "checked": checked,
        "unchecked": unchecked,
        "stale": stale,
        "missing": missing,
        "unavailable": unavailable,
        "partial": sum(1 for row in sources if row.get("status") == STATUS_PARTIAL),
        "ok": sum(1 for row in sources if row.get("status") == STATUS_OK),
    }


def _payload_status(counts: Mapping[str, Any]) -> str:
    if not counts.get("sources"):
        return STATUS_EMPTY
    if counts.get("checked") == 0:
        return STATUS_UNAVAILABLE
    if counts.get("stale"):
        return STATUS_STALE
    if counts.get("missing") or counts.get("unavailable") or counts.get("partial") or counts.get("unchecked"):
        return STATUS_PARTIAL
    return STATUS_OK


def _impact_block() -> dict[str, Any]:
    return {
        "status": "not_run",
        "reason": "source_health_is_not_predictive_validity",
        "profit_factor": None,
        "promotion": False,
    }


def _documentation() -> dict[str, Any]:
    return {
        "heading": "What research inputs are actually present?",
        "summary": (
            "This panel inventories cached research inputs: prices, point-in-time membership, "
            "filings, earnings expectations, driver series, and benchmark return basis."
        ),
        "limits": list(STANDING_CAVEATS),
    }


def _envelope(*, audience: str, as_of: date | None) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "as_of": as_of.isoformat() if as_of else None,
        "network": False,
        "live_api": False,
        "live_check": False,
        "portfolio_read": False,
        "predictive_validity": False,
        "promotion": False,
    }


def _validate_scope(data_scope: Mapping[str, Any]) -> str | None:
    unknown = [key for key in data_scope.keys() if str(key) not in ALLOWED_SCOPE_KEYS]
    if unknown:
        return "scope_key_not_allowlisted"
    for key in ALLOWED_SCOPE_KEYS:
        raw = data_scope.get(key)
        if raw is None or str(raw).strip() == "":
            continue
        path = Path(str(raw))
        if _path_forbidden(path):
            return "forbidden_path"
    if not any(str(data_scope.get(key) or "").strip() for key in ALLOWED_SCOPE_KEYS):
        return "data_scope_required"
    return None


def _injected_dir(data_scope: Mapping[str, Any], key: str) -> Path | None:
    raw = data_scope.get(key)
    if raw is None or str(raw).strip() == "":
        return None
    path = Path(str(raw))
    if _path_forbidden(path):
        LOG.warning("Rejected forbidden directory for %s", key)
        return None
    return path


def _injected_file(data_scope: Mapping[str, Any], key: str) -> Path | None:
    return _injected_dir(data_scope, key)


def _path_forbidden(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    joined = "/".join(parts)
    if any(part.startswith(".env") or part == ".env" for part in parts):
        return True
    return any(token in joined for token in FORBIDDEN_PATH_TOKENS)


def _safe_join(root: Path, *parts: str) -> Path | None:
    try:
        candidate = root.joinpath(*parts).resolve()
        root_resolved = root.resolve()
        candidate.relative_to(root_resolved)
    except (OSError, ValueError):
        LOG.warning("Rejected path outside injected root")
        return None
    if _path_forbidden(candidate):
        return None
    return candidate


def _read_json_allowlisted(root: Path, rel: str) -> dict[str, Any] | None:
    path = _safe_join(root, *rel.split("/"))
    if path is None:
        return None
    return _read_json_file(path, root=root)


def _read_json_file(path: Path, *, root: Path) -> dict[str, Any] | None:
    safe = _safe_join(root, path.name) if path.parent == root else None
    if path.parent != root:
        try:
            path.resolve().relative_to(root.resolve())
        except (OSError, ValueError):
            return None
        safe = path
    if safe is None or not safe.is_file():
        return None
    try:
        size = safe.stat().st_size
        if size > MAX_JSON_BYTES:
            LOG.warning("JSON source exceeds size cap: %s", safe.name)
            return None
        payload = json.loads(safe.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Unreadable JSON source %s: %s", safe.name, exc)
        return None
    return payload if isinstance(payload, dict) else None


def _latest_export_manifest(compact_dir: Path, as_of: date) -> dict[str, Any] | None:
    """Newest export whose session and write time are both on or before ``as_of``."""
    export_root = _safe_join(compact_dir, "export")
    if export_root is None or not export_root.is_dir():
        return None
    try:
        dated = [
            child
            for child in islice(export_root.iterdir(), MAX_DIR_ENTRIES)
            if DATE_RE.match(child.name) and child.name <= as_of.isoformat() and child.is_dir()
        ]
    except OSError as exc:
        LOG.warning("Unable to list export manifests: %s", exc)
        return None
    for folder in sorted(dated, key=lambda item: item.name, reverse=True)[:MAX_EXPORT_DIRS]:
        manifest = _read_json_file(folder / "manifest.json", root=folder)
        if manifest is None:
            # An unreadable newest export is unknown. An older one must not stand in for it.
            return None
        kept = _dated_through(manifest, ("session", "written"), as_of)
        if kept is not None:
            return kept
    return None


def _count_parquet(path: Path) -> int | None:
    return _count_entries(path, suffix=".parquet")


def _count_entries(path: Path, *, suffix: str | None = None) -> int | None:
    if not path.is_dir():
        return 0 if path.parent.is_dir() else None
    count = 0
    try:
        for child in path.iterdir():
            if suffix and child.suffix.lower() != suffix:
                continue
            count += 1
            if count > MAX_DIR_ENTRIES:
                LOG.warning("Directory listing exceeded cap: %s", path.name)
                return None
    except OSError as exc:
        LOG.warning("Unable to list %s: %s", path.name, exc)
        return None
    return count


def _measure_membership_csv(path: Path | None, as_of: date) -> dict[str, Any] | None:
    """Count spells known on ``as_of``: later joins are skipped and later exits stay open.

    A start date that is not ISO cannot be placed before the cutoff, so its spell is left out.
    """
    if path is None or not path.is_file():
        return None
    scanned = 0
    rows = 0
    blank_start = 0
    blank_end = 0
    inverted = 0
    unparseable = 0
    tickers: set[str] = set()
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                scanned += 1
                if scanned > MAX_CSV_ROWS:
                    LOG.warning("Membership CSV exceeded row cap: %s", path.name)
                    return None
                start = str(row.get("start_date") or "").strip()
                end = str(row.get("end_date") or "").strip()
                start_day = _local_day(start)
                end_day = _local_day(end)
                if (start and start_day is None) or (end and end_day is None):
                    unparseable += 1
                if start and (start_day is None or start_day > as_of):
                    continue
                if end_day is not None and end_day > as_of:
                    end, end_day = "", None
                rows += 1
                ticker = str(row.get("ticker") or row.get("code") or "").strip()
                if ticker:
                    tickers.add(ticker)
                if not start:
                    blank_start += 1
                if not end:
                    blank_end += 1
                if start_day is not None and end_day is not None and start_day > end_day:
                    inverted += 1
    except (OSError, UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable membership CSV %s: %s", path.name, exc)
        return None
    return {
        "rows": rows,
        "tickers": len(tickers),
        "blank_start": blank_start,
        "blank_end": blank_end,
        "inverted": inverted,
        "unparseable_dates": unparseable,
    }


def _measure_cik_map(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    rows = 0
    blank = 0
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                rows += 1
                if rows > MAX_CSV_ROWS:
                    return None
                if not str(row.get("cik") or "").strip():
                    blank += 1
    except (OSError, UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable CIK map %s: %s", path.name, exc)
        return None
    return {"rows": rows, "with_cik": rows - blank, "blank_cik": blank}


def _measure_sector_map(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    rows = 0
    blank_etf = 0
    by_source: dict[str, int] = {}
    by_etf: dict[str, int] = {}
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                rows += 1
                if rows > MAX_CSV_ROWS:
                    return None
                source = str(row.get("source") or "").strip() or "unknown"
                by_source[source] = by_source.get(source, 0) + 1
                etf = str(row.get("etf") or "").strip()
                if not etf:
                    blank_etf += 1
                else:
                    by_etf[etf] = by_etf.get(etf, 0) + 1
    except (OSError, UnicodeError, csv.Error) as exc:
        LOG.warning("Unreadable sector map %s: %s", path.name, exc)
        return None
    return {"rows": rows, "blank_etf": blank_etf, "by_source": by_source, "by_etf": by_etf}


def _measure_sec_parquet(path: Path | None, as_of: date) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    try:
        import pandas as pd
        import pyarrow.parquet as pq
    except ImportError:
        LOG.warning("pandas or pyarrow unavailable for SEC parquet coverage")
        return None
    try:
        names = pq.read_schema(path).names
        frame = pd.read_parquet(path, columns=[name for name in ("cik", "filed") if name in names])
    except Exception as exc:
        LOG.warning("Unreadable SEC parquet %s: %s", path.name, exc)
        return None
    # An undated fact cannot be shown to predate a past cutoff.
    past_cutoff = as_of < date.fromisoformat(market_today())
    if "filed" not in frame.columns:
        return {"rows": None, "unique_cik": None, "filed_min": None, "filed_max": None, "sha256": _sha256_file(path)}
    days = frame["filed"].astype("string").str.slice(0, 10)
    keep = (days <= as_of.isoformat()).fillna(not past_cutoff).astype(bool)
    frame = frame[keep]
    text = frame["filed"].astype("string")
    days = text.str.slice(0, 10).where(text.str.match(r"\d{4}-\d{2}-\d{2}").fillna(False).astype(bool))
    keep = (days <= as_of.isoformat()).fillna(not past_cutoff).astype(bool)
    frame, days = frame[keep], days[keep].dropna()
    return {
        "rows": int(len(frame)),
        "unique_cik": int(frame["cik"].nunique(dropna=True)) if "cik" in frame.columns else None,
        "filed_min": None if days.empty else str(days.min()),
        "filed_max": None if days.empty else str(days.max()),
        "sha256": _sha256_file(path),
    }


def _measure_earnings_cache(path: Path, as_of: date) -> dict[str, Any] | None:
    try:
        size = path.stat().st_size
        if size > MAX_JSON_BYTES:
            LOG.warning("Earnings cache exceeds size cap")
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        LOG.warning("Unreadable earnings cache: %s", exc)
        return None
    if not isinstance(payload, dict):
        return None
    tickers = 0
    rows = 0
    estimate_rows = 0
    actual_rows = 0
    both_rows = 0
    hour_rows = 0
    basis_rows = 0
    sources: dict[str, int] = {}
    providers: dict[str, int] = {}
    stored: list[str] = []
    for item in payload.values():
        if not isinstance(item, dict):
            continue
        stored_at = _stored_at_iso(item.get("stored_at"))
        stored_day = _local_day(stored_at)
        # An entry stored later, or never stamped, was not known at a past cutoff.
        if stored_day is None and as_of < date.fromisoformat(market_today()):
            continue
        if stored_day is not None and stored_day > as_of:
            continue
        tickers += 1
        provider = str(item.get("provider") or "").strip() or "unknown"
        providers[provider] = providers.get(provider, 0) + 1
        if stored_at:
            stored.append(stored_at)
        for row in item.get("rows") or []:
            if not isinstance(row, dict):
                continue
            rows += 1
            source = str(row.get("source") or "").strip() or "unknown"
            sources[source] = sources.get(source, 0) + 1
            has_est = row.get("estimate_eps") not in (None, "")
            has_act = row.get("actual_eps") not in (None, "")
            if has_est:
                estimate_rows += 1
            if has_act:
                actual_rows += 1
            if has_est and has_act:
                both_rows += 1
            if row.get("hour") not in (None, ""):
                hour_rows += 1
            if row.get("eps_basis") or row.get("accounting_basis"):
                basis_rows += 1
    return {
        "tickers": tickers,
        "rows": rows,
        "rows_with_estimate": estimate_rows,
        "rows_with_actual": actual_rows,
        "rows_with_estimate_and_actual": both_rows,
        "rows_with_hour": hour_rows,
        "rows_with_basis": basis_rows,
        "providers": providers,
        "row_sources": sources,
        "stored_at_min": min(stored) if stored else None,
        "stored_at_max": max(stored) if stored else None,
        "stored_at_is_cache_write_time_not_estimate_vintage": True,
    }


def _resolve_compact_bar(compact_dir: Path, ticker: str) -> Path | None:
    symbol = str(ticker or "").strip().upper()
    if not TICKER_RE.match(symbol):
        return None
    for folder in ("eod_extra", "eod"):
        path = _safe_join(compact_dir, folder, f"{symbol}.parquet")
        if path is not None and path.is_file():
            return path
    return None


def _sample_bar_span(root: Path, tickers: Sequence[str], as_of: date) -> dict[str, Any] | None:
    later_only: dict[str, Any] | None = None
    for ticker in tickers:
        path = _safe_join(root, f"{ticker}.parquet")
        if path is None or not path.is_file():
            continue
        span = _bar_span(path, root=root, as_of=as_of)
        if _only_after_cutoff(span):
            later_only = later_only or {"ticker": ticker, **(span or {})}
            continue
        if span and span.get("last"):
            return {"ticker": ticker, **span}
    if later_only is not None:
        return later_only
    try:
        for child in root.iterdir():
            if child.suffix.lower() != ".parquet":
                continue
            span = _bar_span(child, root=root, as_of=as_of)
            if span:
                return {"ticker": child.stem, **span}
            break
    except OSError:
        return None
    return None


def _bar_span(path: Path, *, root: Path, as_of: date) -> dict[str, Any] | None:
    """Span of the bars dated on or before ``as_of``. ``later`` counts the bars left out."""
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return None
    if not path.is_file() or _path_forbidden(path):
        return None
    try:
        import pandas as pd
    except ImportError:
        return None
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable bar file %s: %s", path.name, exc)
        return None
    if frame is None or frame.empty:
        return {"n": 0, "first": None, "last": None, "later": 0}
    stamps = _bar_stamps(frame).dropna()
    if stamps.empty:
        return {"n": None, "first": None, "last": None, "later": 0}
    kept = stamps[_on_or_before(stamps, as_of)]
    later = int(len(stamps) - len(kept))
    if kept.empty:
        return {"n": 0, "first": None, "last": None, "later": later}
    return {
        "n": int(len(kept)),
        "first": kept.min().date().isoformat(),
        "last": kept.max().date().isoformat(),
        "later": later,
    }


def _bar_stamps(frame: Any) -> Any:
    import pandas as pd

    column = next((name for name in ("date", "Date") if name in frame.columns), None)
    raw = pd.Series(frame[column] if column else frame.index).reset_index(drop=True)
    if pd.api.types.is_numeric_dtype(raw):
        # A row number is not a date. pandas would read it as 1970, before every cutoff.
        return pd.Series(pd.NaT, index=raw.index, dtype="datetime64[ns]")
    if pd.api.types.is_datetime64_any_dtype(raw):
        return raw
    return pd.to_datetime(raw.astype("string"), errors="coerce", format="ISO8601", utc=True).dt.tz_localize(None)


def _on_or_before(stamps: Any, as_of: date) -> Any:
    import pandas as pd

    if stamps.dt.tz is not None:
        stamps = stamps.dt.tz_localize(None)
    return stamps < pd.Timestamp(as_of) + pd.Timedelta(days=1)


def _only_after_cutoff(span: Mapping[str, Any] | None) -> bool:
    return bool(span) and (span or {}).get("n") == 0 and bool((span or {}).get("later"))


def _bar_store_status(files: int | None, last_bar: str | None, only_later: bool, as_of: date) -> str:
    """Status of a directory of bar files. Files without a readable bar date are never ``ok``."""
    if files is None:
        return STATUS_UNAVAILABLE
    if files == 0 or only_later:
        return STATUS_MISSING
    if last_bar is None:
        return STATUS_PARTIAL
    return STATUS_STALE if last_bar < as_of.isoformat() else STATUS_OK


def _bar_store_reason(files: int | None, last_bar: str | None, only_later: bool) -> str | None:
    if only_later:
        return NO_BARS_AS_OF
    return NO_BAR_DATES if files and last_bar is None else None


def _benchmark_basis(path: Path, *, root: Path, as_of: date) -> dict[str, Any]:
    try:
        import pandas as pd
    except ImportError:
        return {"close_basis": "unknown", "adjusted_close_distinct": None, "price_only": True}
    try:
        path.resolve().relative_to(root.resolve())
        frame = pd.read_parquet(path)
        frame = frame[_on_or_before(_bar_stamps(frame), as_of).to_numpy()]
    except Exception:
        return {"close_basis": "unknown", "adjusted_close_distinct": None, "price_only": True}
    distinct = None
    if "close" in frame.columns and "adjusted_close" in frame.columns:
        close = pd.to_numeric(frame["close"], errors="coerce")
        adj = pd.to_numeric(frame["adjusted_close"], errors="coerce")
        distinct = bool(((close - adj).abs() > 1e-9).fillna(False).any())
    return {
        "close_basis": "split_adjusted_close",
        "adjusted_close_distinct": distinct,
        "price_only": distinct is not True,
    }


def _group_count(tickers: Sequence[str], present: Sequence[str]) -> dict[str, Any]:
    have = set(present)
    found = [ticker for ticker in tickers if ticker in have]
    missing = [ticker for ticker in tickers if ticker not in have]
    return {"requested": len(tickers), "present": len(found), "missing": len(missing), "missing_tickers": missing}


def _mtime_iso(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return None
    return datetime.fromtimestamp(stamp, timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str | None:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _stored_at_iso(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        try:
            return (
                datetime.fromtimestamp(float(value), timezone.utc)
                .replace(microsecond=0)
                .isoformat()
                .replace("+00:00", "Z")
            )
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    return text or None


def _parse_as_of(value: Any) -> date | None:
    """Parse an exact ISO date or datetime. Trailing junk is rejected."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not DATE_RE.match(text[:10]):
        return None
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


def _local_day(value: Any) -> date | None:
    """New York calendar day of a stored stamp."""
    text = _text(value)
    if text is None:
        return None
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is not None:
        return stamp.astimezone(ZoneInfo("America/New_York")).date()
    return stamp.date()


def _visible(value: str | None, as_of: date) -> str | None:
    """Return the stamp only when it is provably on or before ``as_of``."""
    day = _local_day(value)
    return value if day is not None and day <= as_of else None


def _dated_through(payload: dict[str, Any] | None, stamp_keys: Sequence[str], as_of: date) -> dict[str, Any] | None:
    """Drop a stored summary unless its own stamps place it on or before ``as_of``.

    A summary with a missing or unreadable stamp is kept only when ``as_of`` is not in the past.
    """
    if payload is None:
        return None
    days = [_local_day(payload.get(key)) for key in stamp_keys]
    if as_of < date.fromisoformat(market_today()) and None in days:
        return None
    return None if any(day is not None and day > as_of for day in days) else payload


def _inventory_notes(notes: str | None, as_of: date) -> str | None:
    if as_of >= date.fromisoformat(market_today()):
        return notes
    return f"{notes} {UNDATED_INVENTORY_NOTE}" if notes else UNDATED_INVENTORY_NOTE


def _snapshot_after(snapshot: Mapping[str, Any], as_of: date) -> bool:
    """A snapshot cannot be re-measured, so later or unreadable dates close the whole view."""
    stamps = [snapshot.get("as_of")]
    nested: list[str] = []
    sources = snapshot.get("sources")
    if isinstance(sources, Sequence) and not isinstance(sources, (str, bytes)):
        for row in sources:
            if isinstance(row, Mapping):
                stamps.extend((row.get("last_bar"), row.get("last_success")))
                nested.extend(_strings_in(row.get("coverage")))
    days = [_local_day(stamp) for stamp in stamps if _text(stamp) is not None]
    days.extend(_local_day(text) for text in nested if DATE_RE.match(text[:10]))
    return any(day is None or day > as_of for day in days)


def _strings_in(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        return [text for item in value.values() for text in _strings_in(item)]
    if isinstance(value, Sequence) and not isinstance(value, bytes):
        return [text for item in value for text in _strings_in(item)]
    return []


def _audience(audience: str) -> str:
    return str(audience or AUDIENCE_TENANT).strip().lower() or AUDIENCE_TENANT


def _tenant_snapshot_allowed(snapshot: Mapping[str, Any]) -> bool:
    if snapshot.get("tenant_scoped") is True:
        return True
    audience = str(snapshot.get("audience") or "").strip().lower()
    return audience == AUDIENCE_TENANT and snapshot.get("operator_artifact") is not True


def _safe_https_url(value: Any) -> str | None:
    text = _text(value)
    if not text:
        return None
    parsed = urlparse(text)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return text


def _safe_relpath(value: Any) -> str | None:
    text = _text(value)
    if not text:
        return None
    if text.startswith("/") or ":" in text or ".." in Path(text).parts:
        return None
    return text.replace("\\", "/")


def _safe_id(value: Any) -> str | None:
    text = _text(value)
    if not text:
        return None
    if not re.match(r"^[A-Za-z0-9._:-]{1,64}$", text):
        return None
    return text


def _safe_section(value: Any) -> str:
    text = _text(value) or SECTION_PRICE
    return text if text in SECTIONS else SECTION_PRICE


def _safe_status(value: Any) -> str:
    text = (_text(value) or STATUS_UNAVAILABLE).lower()
    allowed = {
        STATUS_OK,
        STATUS_PARTIAL,
        STATUS_STALE,
        STATUS_MISSING,
        STATUS_UNAVAILABLE,
        STATUS_UNCHECKED,
        STATUS_INVALID,
        STATUS_EMPTY,
    }
    return text if text in allowed else STATUS_UNAVAILABLE


def _missing_fields(values: Mapping[str, Any]) -> list[str]:
    missing: list[str] = []
    for key, value in values.items():
        if value is None or value == "":
            missing.append(str(key))
    return missing


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        return int(value.strip())
    return None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    out: list[str] = []
    for item in value:
        text = _text(item)
        if text:
            out.append(text)
    return out
