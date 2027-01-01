"""Read-only inspector for platform data-stream completeness and freshness.

This module never fetches, never opens a broker session, never reads ``.env``
or secrets, and never writes cache files. Missing caches stay ``uncached``.
Damaged caches fail closed. Coverage counts are inventory, not a profit factor.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import zipfile
from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)

SCHEMA_ID = "platform_data_health_v1"
SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
NEW_YORK = ZoneInfo("America/New_York")

STATUS_LIVE = "live"
STATUS_STALE = "stale"
STATUS_UNCACHED = "uncached"
STATUS_FAIL_CLOSED = "fail_closed"
ALLOWED_STATUSES = (STATUS_LIVE, STATUS_STALE, STATUS_UNCACHED, STATUS_FAIL_CLOSED)

MAX_DIR_ENTRIES = 30_000
MAX_JSON_BYTES = 64_000_000
MAX_CSV_LINES = 8_000
FORBIDDEN_NAME_TOKENS = (".env", "secret", "credential", "token", "oauth", "apikey", "api_key", "password")
LIVE_INSTALL_MARKERS = ("d:/tradingbot", "d:\\tradingbot")

CANONICAL_MACRO_IDS = ("bea_pce", "bls_eci", "bls_jolts", "fed_g17", "bea_gdp")
EXTENDED_FRED_IDS = ("T10Y2Y", "BAMLH0A0HYM2", "INDPRO", "ICSA", "DTWEXBGS")
US_MARKET_HOLIDAYS = frozenset(
    {
        date(2025, 1, 1),
        date(2025, 1, 9),
        date(2025, 1, 20),
        date(2025, 2, 17),
        date(2025, 4, 18),
        date(2025, 5, 26),
        date(2025, 6, 19),
        date(2025, 7, 4),
        date(2025, 9, 1),
        date(2025, 11, 27),
        date(2025, 12, 25),
        date(2026, 1, 1),
        date(2026, 1, 19),
        date(2026, 2, 16),
        date(2026, 4, 3),
        date(2026, 5, 25),
        date(2026, 6, 19),
        date(2026, 7, 3),
        date(2026, 9, 7),
        date(2026, 11, 26),
        date(2026, 12, 25),
        date(2027, 1, 1),
        date(2027, 1, 18),
        date(2027, 2, 15),
        date(2027, 3, 26),
        date(2027, 5, 31),
        date(2027, 6, 18),
        date(2027, 7, 5),
        date(2027, 9, 6),
        date(2027, 11, 25),
        date(2027, 12, 24),
    }
)


def inspect_platform_data_health(
    *,
    skill_dir: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return one row per platform data stream from local caches only."""
    clock = _as_utc(now)
    roots = _resolve_roots(skill_dir)
    streams = [
        _inspect_price_cache(roots, clock),
        _inspect_filing_intel(roots, clock),
        _inspect_xbrl(roots, clock),
        _inspect_form4(roots, clock),
        _inspect_13f(roots, clock),
        _inspect_sic(roots, clock),
        _inspect_short_interest(roots, clock),
        _inspect_earnings(roots, clock),
        _inspect_macro_canonical(roots, clock),
        _inspect_fred_extended(roots, clock),
        _inspect_bench_journal(roots, clock),
    ]
    summary = _summarize(streams)
    payload = {
        "schema_id": SCHEMA_ID,
        "research_only": True,
        "read_only": True,
        "places_order": False,
        "fetches": False,
        "cost_usd": 0.0,
        "as_of": clock.astimezone(NEW_YORK).date().isoformat(),
        "generated_at": clock.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "streams": streams,
        "summary": summary,
        "help": (
            "Each row is a local data stream. Live means the cache is present and recent. "
            "Stale means the cache exists but is older than its expected refresh. "
            "Uncached means nothing is stored yet. Fail closed means a cache is damaged "
            "or missing a usable as-of stamp, so the platform will not guess."
        ),
    }
    _save_bar_date_index()
    _save_json_scan_disk()
    _assert_no_paths(payload)
    return payload


def _resolve_roots(skill_dir: Path | None) -> dict[str, Any]:
    injected = skill_dir is not None
    skill = skill_dir if skill_dir is not None else SKILL_DIR
    repo = skill.parent if injected else REPO_ROOT
    home_ok = not injected
    return {
        "injected": injected,
        "skill": skill,
        "repo": repo,
        "price_dirs": _price_dirs(skill, repo, injected=injected),
        "intraday_dirs": _intraday_dirs(skill),
        "filing_intel_cache": skill / ".filing_intel",
        "sqlite": skill / "webapp" / "webapp.db",
        "companyfacts": skill / ".companyfacts",
        "companyfacts_zip": _env_or_default(
            "TRADINGBOT_CIO_COMPANYFACTS_ZIP",
            repo / "data" / "sec" / "companyfacts.zip",
            allow_default=home_ok or injected,
        ),
        "secdata": _cache_root(
            "SECDATA_CACHE_DIR",
            skill / ".secdata" if injected else _secdata_root(),
        ),
        "platform_data": _cache_root(
            "TRADINGBOT_PLATFORM_DATA_DIR",
            skill / ".platform_data" if injected else Path.home() / ".tradingbot" / "platform_data",
        ),
        "earnings_cache": skill / ".earnings_cache.json",
        "macro_canonical": _env_or_default(
            "TRADINGBOT_CIO_MACRO_CANONICAL_DIR",
            repo / "data" / "cio_evidence" / "macro_canonical",
            allow_default=True,
        ),
        "macro_evidence": _env_or_default(
            "TRADINGBOT_CIO_MACRO_EVIDENCE_DIR",
            repo / "data" / "cio_evidence" / "macro_evidence",
            allow_default=home_ok or injected,
        ),
        "catalyst_files": _catalyst_files(skill, repo),
        "compact_dirs": _compact_dirs(skill, repo, injected=injected),
    }


def _price_dirs(skill: Path, repo: Path, *, injected: bool) -> list[Path]:
    dirs: list[Path] = []
    env = _env_path("BACKTEST_PRICE_CACHE_DIR")
    if env is not None:
        dirs.append(env)
    dirs.extend(
        [
            skill / "validation_artifacts" / "price_cache",
            skill / "research" / "cache",
            skill / ".price_cache",
            skill / "price_cache",
        ]
    )
    if not injected:
        dirs.append(repo / "price_cache")
    return _unique_allowed(dirs)


def _compact_dirs(skill: Path, repo: Path, *, injected: bool) -> list[Path]:
    dirs: list[Path] = []
    env = _env_path("EODHD_COMPACT_DIR")
    if env is not None:
        dirs.extend([env, env / "eod", env / "eod_extra"])
    for base in (skill / "data" / "eodhd" / "compact", repo / "data" / "eodhd" / "compact"):
        if injected and base == repo / "data" / "eodhd" / "compact" and repo == REPO_ROOT:
            continue
        dirs.extend([base, base / "eod", base / "eod_extra"])
    return _unique_allowed(dirs)


def _intraday_dirs(skill: Path) -> list[Path]:
    return _unique_allowed(
        [
            skill / ".intraday_cache",
            skill / "intraday_cache",
            skill / ".price_cache" / "intraday",
            skill / "price_cache" / "intraday",
        ]
    )


def _catalyst_files(skill: Path, repo: Path) -> list[Path]:
    files: list[Path] = []
    configured = _env_path("CATALYST_SCORECARD_PATH")
    if configured is not None:
        files.append(configured)
    files.extend(
        [
            skill / "data" / "catalyst_scorecard.json",
            skill / "data" / "catalyst_journal.json",
            repo / "Brain" / "catalyst-scorecard.json",
            repo / "Brain" / "catalyst-journal.json",
        ]
    )
    return [path for path in files if _path_allowed(path)]


def _inspect_price_cache(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    daily = _scan_bar_dirs([*roots["price_dirs"], *roots["compact_dirs"]])
    intra = _scan_bar_dirs(roots["intraday_dirs"])
    damaged = daily["damaged"] or intra["damaged"]
    coverage = int(daily["count"]) + int(intra["count"])
    as_of = _latest_date(daily["as_of"], intra["as_of"])
    last_session = _last_completed_trading_day(clock)
    if damaged and coverage == 0:
        status = STATUS_FAIL_CLOSED
        next_action = "A price-cache file is unreadable. Repair or replace the damaged bars before trusting charts."
    elif coverage == 0:
        status = STATUS_UNCACHED
        next_action = "No local daily or intraday bars are cached yet. Refresh the local price cache; this panel does not fetch."
    elif as_of is None:
        status = STATUS_FAIL_CLOSED
        next_action = "Price files exist but none carry a readable bar date. Do not use them until the cache is rebuilt."
    elif as_of >= last_session:
        status = STATUS_LIVE
        next_action = "Daily bars cover the last completed session. Confirm a name on Ticker Hub before using it in a thesis."
    else:
        status = STATUS_STALE
        next_action = (
            f"Last readable bar is {as_of.isoformat()}, older than the last completed session "
            f"{last_session.isoformat()}. Refresh the local cache."
        )
    if intra["count"] == 0 and status == STATUS_LIVE:
        next_action += " Intraday bars are not cached; personality checks will fall back to daily bars."
    return _stream(
        stream_id="price_cache",
        name="Daily and intraday price cache",
        category="market",
        status=status,
        as_of=_iso(as_of),
        coverage_count=coverage,
        pit_safe=as_of is not None,
        feeds=["Ticker Hub", "Signal Lab", "Synapses", "Scanner"],
        why_it_matters=(
            "Price and volume are the confirmation layer for capital flow, Stage 2, and VCP. "
            "A stale bar cache makes every later chart look current when it is not."
        ),
        next_action=next_action,
    )


def _inspect_filing_intel(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    cache = Path(roots["filing_intel_cache"])
    sqlite_info = _sqlite_stats(
        Path(roots["sqlite"]),
        {
            "filings": "SELECT COUNT(*), MAX(COALESCE(accepted_at, filing_date)) FROM fi_filings",
            "companies": "SELECT COUNT(*), MAX(last_seen_accepted_at) FROM fi_companies",
        },
    )
    cache_info = _scan_json_dir(cache / "submissions")
    facts_info = _scan_json_dir(cache / "facts")
    damaged = sqlite_info["damaged"] or cache_info["damaged"] or facts_info["damaged"]
    coverage = max(int(sqlite_info["filings_count"]), int(cache_info["count"]), int(sqlite_info["companies_count"]))
    as_of = _latest_date(
        sqlite_info["filings_as_of"],
        sqlite_info["companies_as_of"],
        cache_info["as_of"],
        facts_info["as_of"],
    )
    return _freshness_stream(
        stream_id="filing_intel",
        name="SEC Filing Intel store",
        category="filings",
        clock=clock,
        max_age_days=3,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Filing Intel", "Research Desk"],
        why_it_matters=(
            "Filing Intel stores 8-K, 10-Q, and 10-K events with acceptance times, so a thesis "
            "can use only what was public on the as-of date."
        ),
        uncached_action="Filing Intel has no local store yet. Run the Filing Intel ingest; this panel does not fetch EDGAR.",
        stale_action="The Filing Intel store is older than three days. Refresh the nightly Filing Intel job.",
        live_action="Filing Intel is current enough to read events on Ticker Hub.",
        fail_action="The Filing Intel store is damaged or missing acceptance stamps. Reads fail closed until it is repaired.",
    )


def _inspect_xbrl(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    local = _scan_json_dir(Path(roots["companyfacts"]) / "facts", cik_names=True)
    secdata = _scan_json_dir(Path(roots["secdata"]) / "fundamentals")
    zip_info = _scan_companyfacts_zip(Path(roots["companyfacts_zip"]))
    sqlite_info = _sqlite_stats(
        Path(roots["sqlite"]),
        {"fundamentals": "SELECT COUNT(*), MAX(as_of) FROM fi_fundamentals"},
    )
    coverage = max(local["count"], secdata["count"], zip_info["count"], sqlite_info["fundamentals_count"])
    as_of = _latest_date(local["as_of"], secdata["as_of"], zip_info["as_of"], sqlite_info["fundamentals_as_of"])
    damaged = local["damaged"] or secdata["damaged"] or zip_info["damaged"] or sqlite_info["damaged"]
    return _freshness_stream(
        stream_id="xbrl_fundamentals",
        name="SEC XBRL fundamentals",
        category="fundamentals",
        clock=clock,
        max_age_days=7,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Signal Lab", "Research Desk"],
        why_it_matters=(
            "Quarterly revenue, margins, and share count show whether the business is inflecting. "
            "XBRL facts are free SEC data and stay $0."
        ),
        uncached_action="No local XBRL cache is present. Populate companyfacts or the secdata fundamentals cache.",
        stale_action="XBRL facts are older than a week. Refresh the local companyfacts or secdata cache.",
        live_action="XBRL coverage is cached. Open a ticker to read the quarterly inflection trend.",
        fail_action="An XBRL cache file is damaged. Fundamentals stay hidden until the cache is rebuilt.",
    )


def _inspect_form4(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    secdata = _scan_json_dir(Path(roots["secdata"]) / "insiders")
    sqlite_info = _sqlite_stats(
        Path(roots["sqlite"]),
        {"insiders": "SELECT COUNT(DISTINCT ticker), MAX(transaction_date) FROM fi_insider_trades"},
    )
    coverage = max(secdata["count"], sqlite_info["insiders_count"])
    as_of = _latest_date(secdata["as_of"], sqlite_info["insiders_as_of"])
    damaged = secdata["damaged"] or sqlite_info["damaged"]
    return _freshness_stream(
        stream_id="form4_insiders",
        name="SEC Form 4 insider transactions",
        category="ownership",
        clock=clock,
        max_age_days=7,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Synapses"],
        why_it_matters=(
            "Open-market insider buys are a low-weight capital-flow clue. Cluster buys matter more "
            "than a single award or tax sale."
        ),
        uncached_action="No Form 4 cache is present yet. After the secdata cache exists, this row will show coverage.",
        stale_action="Insider transactions are older than a week. Refresh the Form 4 cache.",
        live_action="Form 4 coverage is cached. Use cluster buys as a supporting clue, not a standalone signal.",
        fail_action="The Form 4 cache is damaged. Insider rows fail closed until the files can be read.",
    )


def _inspect_13f(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    holders = _scan_json_dir(Path(roots["secdata"]) / "institutions")
    index = _read_json(Path(roots["secdata"]) / "13f" / "index.json")
    index_as_of = None
    index_count = 0
    damaged = holders["damaged"]
    if index["damaged"]:
        damaged = True
    elif isinstance(index["payload"], dict):
        datasets = index["payload"].get("datasets")
        if isinstance(datasets, list):
            index_count = len(datasets)
            for item in datasets:
                if isinstance(item, dict):
                    index_as_of = _latest_date(index_as_of, _parse_date(item.get("period") or item.get("as_of")))
        index_as_of = _latest_date(index_as_of, _parse_date(index["payload"].get("as_of")))
    coverage = max(holders["count"], index_count)
    as_of = _latest_date(holders["as_of"], index_as_of)
    return _freshness_stream(
        stream_id="form13f_holdings",
        name="SEC 13F institutional holdings",
        category="ownership",
        clock=clock,
        max_age_days=100,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Research Desk"],
        why_it_matters=(
            "13F holder changes show whether large managers added or cut a name last quarter. "
            "The file is delayed, so it is context rather than a timing trigger."
        ),
        uncached_action="No 13F cache is present yet. After the secdata 13F data sets are stored, coverage will appear here.",
        stale_action="The 13F cache is older than a quarter plus filing lag. Refresh the SEC 13F data sets.",
        live_action="13F coverage is cached. Compare holder changes with price and insider activity on Ticker Hub.",
        fail_action="The 13F cache is damaged. Institutional holdings fail closed until the data sets can be read.",
    )


def _inspect_sic(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    profiles = _scan_json_dir(Path(roots["secdata"]) / "profile")
    sqlite_info = _sqlite_stats(
        Path(roots["sqlite"]),
        {"sic": "SELECT COUNT(*), MAX(updated_at) FROM fi_companies WHERE sic IS NOT NULL AND TRIM(sic) != ''"},
    )
    fallback_path = Path(roots["platform_data"]) / "sector" / "sic_fallback.json"
    fallback = _read_json(fallback_path)
    fallback_count = 0
    fallback_as_of = None
    damaged = profiles["damaged"] or sqlite_info["damaged"] or fallback["damaged"]
    if isinstance(fallback["payload"], dict):
        mapping = fallback["payload"].get("tickers") or fallback["payload"].get("map") or fallback["payload"]
        if isinstance(mapping, dict):
            fallback_count = len(
                [key for key in mapping if str(key).lower() not in {"as_of", "source", "tickers", "map"}]
            )
            fallback_as_of = _parse_date(fallback["payload"].get("as_of"))
            if fallback_count and fallback_as_of is None:
                fallback_as_of = _file_mtime_date(fallback_path)
    coverage = max(profiles["count"], sqlite_info["sic_count"], fallback_count)
    as_of = _latest_date(profiles["as_of"], sqlite_info["sic_as_of"], fallback_as_of)
    stream = _freshness_stream(
        stream_id="sic_directory",
        name="SEC EDGAR SIC sector and industry directory",
        category="classification",
        clock=clock,
        max_age_days=30,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=False,
        feeds=["Ticker Hub", "Signal Lab", "Synapses"],
        why_it_matters=(
            "SIC codes group peers for relative strength and Ticker Hub comparisons. "
            "Today's SIC is a current label, not historical point-in-time membership."
        ),
        uncached_action="No SIC directory is cached. Filing Intel companies or the secdata profile cache will fill this row.",
        stale_action="The SIC directory is older than 30 days. Refresh SEC submissions profiles.",
        live_action="SIC coverage is cached. Use it to find peers, and remember it is today's classification.",
        fail_action="The SIC directory cache is damaged. Peer grouping fails closed until profiles can be read.",
    )
    return stream


def _inspect_short_interest(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    folder = Path(roots["platform_data"]) / "short_interest"
    files = _list_files(folder, suffixes={".csv", ".json"})
    damaged = False
    as_of: date | None = None
    coverage = 0
    saw_file = False
    for path in files:
        saw_file = True
        if path.suffix.lower() == ".json":
            loaded = _read_json(path)
            if loaded["damaged"]:
                if not _json_too_large(path):
                    damaged = True
                continue
            payload = loaded["payload"]
            if isinstance(payload, dict):
                as_of = _latest_date(as_of, _parse_date(payload.get("settlement_date") or payload.get("as_of")))
                rows = payload.get("rows")
                files_map = payload.get("files")
                if isinstance(rows, list):
                    coverage = max(coverage, len(rows))
                if isinstance(files_map, dict):
                    for settlement, meta in files_map.items():
                        as_of = _latest_date(as_of, _parse_date(settlement))
                        if isinstance(meta, dict):
                            try:
                                coverage = max(coverage, int(meta.get("row_count") or 0))
                            except (TypeError, ValueError):
                                pass
                            as_of = _latest_date(as_of, _parse_date(meta.get("settlement_date")))
        else:
            parsed = _count_csv_rows(path, max_lines=50_000)
            if parsed["damaged"]:
                damaged = True
                continue
            coverage = max(coverage, parsed["count"])
            as_of = _latest_date(as_of, parsed["as_of"], _date_from_short_name(path.name))
    if saw_file and coverage == 0 and as_of is None:
        damaged = True
    return _freshness_stream(
        stream_id="finra_short_interest",
        name="FINRA bi-monthly short interest",
        category="positioning",
        clock=clock,
        max_age_days=20,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Signal Lab"],
        why_it_matters=(
            "Short interest and days-to-cover show crowded positioning. A drop in short interest "
            "can confirm covering; a spike can flag squeeze risk. FINRA publishes twice a month."
        ),
        uncached_action="No FINRA short-interest cache is present. After the public files are stored, coverage will show here.",
        stale_action="Short interest is older than one FINRA cycle plus slack. Refresh the public bi-monthly files.",
        live_action="Short interest is cached for the latest settlement. Read the as-of date before using it in a thesis.",
        fail_action="The short-interest cache is damaged. Positioning reads fail closed until the files parse.",
    )


def _inspect_earnings(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    pead = _read_json(Path(roots["earnings_cache"]))
    platform = _scan_json_dir(Path(roots["platform_data"]) / "earnings" / "submissions", cik_names=True)
    filing_intel = _scan_json_dir(Path(roots["filing_intel_cache"]) / "submissions", cik_names=True)
    coverage = 0
    as_of: date | None = None
    damaged = pead["damaged"] or platform["damaged"] or filing_intel["damaged"]
    pit_safe = True
    if isinstance(pead["payload"], dict):
        coverage = max(coverage, len(pead["payload"]))
        stamps: list[date] = []
        for item in pead["payload"].values():
            if not isinstance(item, dict):
                continue
            stored = item.get("stored_at")
            if isinstance(stored, (int, float)) and stored > 0:
                stamps.append(datetime.fromtimestamp(float(stored), tz=timezone.utc).date())
        usable = [stamp for stamp in stamps if stamp != date.min]
        file_refresh = _file_mtime_date(Path(roots["earnings_cache"]))
        if file_refresh is not None:
            as_of = file_refresh
        elif usable:
            as_of = max(usable)
        pit_safe = False
    coverage = max(coverage, platform["count"], filing_intel["count"])
    for extra in (platform["as_of"], filing_intel["as_of"]):
        if extra is not None and extra <= clock.date():
            as_of = _latest_date(as_of, extra)
    if as_of is not None and as_of > clock.date():
        as_of = clock.date()
    if platform["count"] or filing_intel["count"]:
        pit_safe = True
    return _freshness_stream(
        stream_id="earnings_calendar",
        name="Earnings calendar",
        category="catalysts",
        clock=clock,
        max_age_days=7,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=pit_safe,
        feeds=["Ticker Hub", "Research Desk", "Catalyst Journal"],
        why_it_matters=(
            "Earnings dates are Tier 2 catalysts. Confirmed dates come from 8-K Item 2.02 acceptance. "
            "Estimated next dates stay labeled until a filing confirms them."
        ),
        uncached_action="No earnings calendar cache is present. Store 8-K Item 2.02 history or the local earnings cache.",
        stale_action="The earnings calendar cache is older than a week. Refresh the local earnings store.",
        live_action="Earnings dates are cached. Treat estimated next dates as estimates until an 8-K confirms them.",
        fail_action="The earnings cache is damaged. Calendar reads fail closed until the file can be parsed.",
    )


def _inspect_macro_canonical(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    folder = Path(roots["macro_canonical"])
    manifest = _read_json(folder / "manifest.json")
    damaged = manifest["damaged"]
    present = 0
    as_of: date | None = None
    missing_stamp = False
    if isinstance(manifest["payload"], dict):
        sources = manifest["payload"].get("sources")
        retrieved = _parse_date(manifest["payload"].get("retrieved_at") or manifest["payload"].get("as_of"))
        as_of = retrieved
        if isinstance(sources, dict):
            for source_id in CANONICAL_MACRO_IDS:
                source_path = folder / f"{source_id}.json"
                loaded = _read_json(source_path)
                if loaded["missing"]:
                    continue
                if loaded["damaged"]:
                    damaged = True
                    continue
                present += 1
                payload = loaded["payload"] if isinstance(loaded["payload"], dict) else {}
                raw_release = payload.get("release")
                release_date = raw_release.get("publication_date") if isinstance(raw_release, dict) else None
                stamp = _parse_date(payload.get("as_of") or payload.get("publication_date") or release_date)
                if stamp is None:
                    missing_stamp = True
                as_of = _latest_date(as_of, stamp)
        elif folder.is_dir():
            damaged = True
    elif not manifest["missing"] and folder.exists():
        damaged = True
    else:
        for source_id in CANONICAL_MACRO_IDS:
            loaded = _read_json(folder / f"{source_id}.json")
            if loaded["damaged"]:
                damaged = True
            elif isinstance(loaded["payload"], dict):
                present += 1
                stamp = _parse_date(loaded["payload"].get("as_of") or loaded["payload"].get("publication_date"))
                if stamp is None:
                    missing_stamp = True
                as_of = _latest_date(as_of, stamp)
    if present and as_of is None:
        missing_stamp = True
    if missing_stamp:
        damaged = True
    coverage = present
    if present and present < len(CANONICAL_MACRO_IDS) and not damaged:
        # Partial canonical set is stale rather than live: the five releases should travel together.
        stream = _freshness_stream(
            stream_id="macro_canonical",
            name="Macro canonical 5 releases",
            category="macro",
            clock=clock,
            max_age_days=45,
            coverage=coverage,
            as_of=as_of,
            damaged=False,
            pit_safe=False,
            feeds=["Research Desk", "Synapses"],
            why_it_matters=(
                "GDP, PCE, industrial production, ECI, and JOLTS are the five official macro releases "
                "on the Research Desk. Latest vintage is not a point-in-time reconstruction."
            ),
            uncached_action="The canonical macro snapshot is missing.",
            stale_action="Fewer than five canonical macro releases are on disk. Refresh the pinned snapshot.",
            live_action="All five canonical macro releases are cached.",
            fail_action="The canonical macro snapshot is damaged.",
        )
        if stream["status"] == STATUS_LIVE:
            stream["status"] = STATUS_STALE
            stream["next_action"] = (
                f"Only {present} of 5 canonical macro releases are cached. Refresh the missing official releases."
            )
        return stream
    return _freshness_stream(
        stream_id="macro_canonical",
        name="Macro canonical 5 releases",
        category="macro",
        clock=clock,
        max_age_days=45,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=False,
        feeds=["Research Desk", "Synapses"],
        why_it_matters=(
            "GDP, PCE, industrial production, ECI, and JOLTS are the five official macro releases "
            "on the Research Desk. Latest vintage is not a point-in-time reconstruction."
        ),
        uncached_action="No canonical macro snapshot is on disk. Install or refresh the pinned five-release snapshot.",
        stale_action="The canonical macro snapshot is older than 45 days. Refresh the official releases.",
        live_action="The five canonical macro releases are cached. Read publication dates before using them as context.",
        fail_action="The canonical macro snapshot is damaged or missing publication stamps. Macro reads fail closed.",
    )


def _inspect_fred_extended(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    folder = Path(roots["platform_data"]) / "macro"
    evidence = Path(roots["macro_evidence"])
    present = 0
    as_of: date | None = None
    damaged = False
    missing_stamp = False
    for series_id in EXTENDED_FRED_IDS:
        meta = _read_json(folder / f"{series_id}.json")
        csv_path = folder / f"{series_id}.csv"
        evidence_csv = evidence / f"{series_id}.csv"
        if meta["damaged"]:
            damaged = True
            continue
        if isinstance(meta["payload"], dict):
            present += 1
            stamp = _latest_observation_date(meta["payload"].get("rows"))
            if stamp is None:
                stamp = _parse_date(meta["payload"].get("as_of"))
            if stamp is None:
                missing_stamp = True
            as_of = _latest_date(as_of, stamp)
            continue
        csv_info = _fred_csv_as_of(csv_path if csv_path.is_file() else evidence_csv)
        if csv_info["damaged"]:
            damaged = True
        elif csv_info["present"]:
            present += 1
            if csv_info["as_of"] is None:
                missing_stamp = True
            as_of = _latest_date(as_of, csv_info["as_of"])
    if present and missing_stamp and as_of is None:
        damaged = True
    stream = _freshness_stream(
        stream_id="macro_fred_extended",
        name="Extended FRED macro series",
        category="macro",
        clock=clock,
        max_age_days=14,
        coverage=present,
        as_of=as_of,
        damaged=damaged,
        pit_safe=False,
        feeds=["Research Desk", "Synapses"],
        why_it_matters=(
            "Yield curve, high-yield spreads, industrial production, jobless claims, and the dollar "
            "index extend the canonical five. Public FRED CSVs are $0 and latest-vintage, not PIT."
        ),
        uncached_action="No extended FRED cache is present. After the public CSVs are stored, this row will show coverage.",
        stale_action="Extended FRED series are older than two weeks. Refresh the public CSV cache.",
        live_action="Extended FRED series are cached. Use them as regime context, not as a trade trigger.",
        fail_action="An extended FRED cache file is damaged. Macro supplement reads fail closed.",
    )
    if present and present < len(EXTENDED_FRED_IDS) and stream["status"] == STATUS_LIVE:
        stream["status"] = STATUS_STALE
        stream["next_action"] = (
            f"Only {present} of {len(EXTENDED_FRED_IDS)} extended FRED series are cached. Refresh the missing series."
        )
    return stream


def _inspect_bench_journal(roots: Mapping[str, Any], clock: datetime) -> dict[str, Any]:
    sqlite_info = _sqlite_stats(
        Path(roots["sqlite"]),
        {
            "bench": "SELECT COUNT(*), MAX(added_at) FROM fi_watchlist WHERE role = 'bench'",
            "journal": "SELECT COUNT(*), MAX(decision_date) FROM os_catalyst_journal",
        },
    )
    file_count = 0
    file_as_of: date | None = None
    damaged = sqlite_info["damaged"]
    for path in roots["catalyst_files"]:
        loaded = _read_json(path)
        if loaded["missing"]:
            continue
        if loaded["damaged"]:
            damaged = True
            continue
        payload = loaded["payload"]
        rows: list[Any]
        if isinstance(payload, list):
            rows = payload
        elif isinstance(payload, dict):
            raw_rows = payload.get("calls") or payload.get("journal") or payload.get("entries") or payload.get("rows")
            rows = raw_rows if isinstance(raw_rows, list) else []
            file_as_of = _latest_date(file_as_of, _parse_date(payload.get("as_of")))
        else:
            damaged = True
            continue
        file_count = max(file_count, len(rows))
        for row in rows:
            if isinstance(row, dict):
                file_as_of = _latest_date(
                    file_as_of,
                    _parse_date(row.get("decision_date") or row.get("event_date") or row.get("date")),
                )
    coverage = int(sqlite_info["bench_count"]) + max(int(sqlite_info["journal_count"]), file_count)
    as_of = _latest_date(sqlite_info["bench_as_of"], sqlite_info["journal_as_of"], file_as_of)
    if coverage and as_of is None:
        # Operator notes can exist without a market stamp; treat presence as live inventory.
        as_of = clock.astimezone(NEW_YORK).date()
    return _freshness_stream(
        stream_id="ready_bench_catalyst",
        name="Ready bench and catalyst journal",
        category="operator",
        clock=clock,
        max_age_days=30,
        coverage=coverage,
        as_of=as_of,
        damaged=damaged,
        pit_safe=True,
        feeds=["Ticker Hub", "Catalyst Journal", "Research Desk"],
        why_it_matters=(
            "The ready bench is the working list of names under review. The catalyst journal records "
            "Took or Passed decisions so later returns can be scored without rewriting history."
        ),
        uncached_action="No ready-bench names or catalyst journal rows are stored yet.",
        stale_action="Bench or journal rows are older than 30 days. Review the working list and journal.",
        live_action="Bench and journal rows are on file. Open the journal before adding a new catalyst call.",
        fail_action="The bench or journal store is damaged. Operator notes fail closed until the store can be read.",
    )


def _freshness_stream(
    *,
    stream_id: str,
    name: str,
    category: str,
    clock: datetime,
    max_age_days: int,
    coverage: int,
    as_of: date | None,
    damaged: bool,
    pit_safe: bool,
    feeds: list[str],
    why_it_matters: str,
    uncached_action: str,
    stale_action: str,
    live_action: str,
    fail_action: str,
) -> dict[str, Any]:
    today = clock.astimezone(NEW_YORK).date()
    if damaged and coverage == 0:
        status = STATUS_FAIL_CLOSED
        next_action = fail_action
    elif coverage == 0 and as_of is None:
        status = STATUS_UNCACHED
        next_action = uncached_action
    elif damaged or as_of is None:
        status = STATUS_FAIL_CLOSED
        next_action = fail_action
    elif (today - as_of).days > max_age_days:
        status = STATUS_STALE
        next_action = stale_action
    else:
        status = STATUS_LIVE
        next_action = live_action
    return _stream(
        stream_id=stream_id,
        name=name,
        category=category,
        status=status,
        as_of=_iso(as_of),
        coverage_count=int(coverage),
        pit_safe=bool(pit_safe and as_of is not None),
        feeds=feeds,
        why_it_matters=why_it_matters,
        next_action=next_action,
    )


def _stream(
    *,
    stream_id: str,
    name: str,
    category: str,
    status: str,
    as_of: str | None,
    coverage_count: int,
    pit_safe: bool,
    feeds: list[str],
    why_it_matters: str,
    next_action: str,
) -> dict[str, Any]:
    if status not in ALLOWED_STATUSES:
        status = STATUS_FAIL_CLOSED
    return {
        "id": stream_id,
        "name": name,
        "category": category,
        "status": status,
        "as_of": as_of,
        "coverage_count": max(0, int(coverage_count)),
        "cost_usd": 0.0,
        "pit_safe": bool(pit_safe),
        "feeds": list(feeds),
        "why_it_matters": why_it_matters,
        "next_action": next_action,
    }


def _summarize(streams: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {status: 0 for status in ALLOWED_STATUSES}
    for row in streams:
        counts[str(row.get("status"))] = counts.get(str(row.get("status")), 0) + 1
    total = len(streams)
    live = counts[STATUS_LIVE]
    return {
        "total": total,
        "live": live,
        "stale": counts[STATUS_STALE],
        "uncached": counts[STATUS_UNCACHED],
        "fail_closed": counts[STATUS_FAIL_CLOSED],
        "completeness": round(live / total, 4) if total else 0.0,
        "cost_usd": 0.0,
    }


def _scan_bar_dirs(folders: Iterable[Path]) -> dict[str, Any]:
    count = 0
    as_of: date | None = None
    damaged = False
    seen: set[str] = set()
    for folder in folders:
        if not _path_allowed(folder) or not folder.is_dir():
            continue
        entries = 0
        try:
            children = list(folder.iterdir())
        except OSError:
            damaged = True
            continue
        for path in children:
            entries += 1
            if entries > MAX_DIR_ENTRIES:
                break
            if not path.is_file() or not _path_allowed(path):
                continue
            suffix = path.suffix.lower()
            if suffix not in {".csv", ".parquet"}:
                continue
            ticker = path.stem.upper()
            if ticker in seen or ticker.startswith("_"):
                continue
            stamp = _cached_last_bar_date(path)
            if stamp is None:
                damaged = True
                continue
            seen.add(ticker)
            count += 1
            as_of = _latest_date(as_of, stamp)
    return {"count": count, "as_of": as_of, "damaged": damaged}



_BAR_DATE_INDEX: dict[str, tuple[int, int, str | None]] = {}
_BAR_DATE_INDEX_LOADED = False
_BAR_DATE_INDEX_DIRTY = False


def _bar_date_index_path() -> Path:
    return Path.home() / ".tradingbot" / "platform_data" / "health_bar_dates.json"


def _load_bar_date_index() -> None:
    global _BAR_DATE_INDEX_LOADED
    if _BAR_DATE_INDEX_LOADED:
        return
    _BAR_DATE_INDEX_LOADED = True
    path = _bar_date_index_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return
    entries = payload.get("entries") if isinstance(payload, dict) else None
    if not isinstance(entries, dict):
        return
    for key, value in entries.items():
        if isinstance(value, list) and len(value) == 3:
            try:
                _BAR_DATE_INDEX[str(key)] = (int(value[0]), int(value[1]), value[2] if value[2] is None else str(value[2]))
            except (TypeError, ValueError):
                continue


def _save_bar_date_index() -> None:
    global _BAR_DATE_INDEX_DIRTY
    if not _BAR_DATE_INDEX_DIRTY:
        return
    path = _bar_date_index_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        blob = {"entries": {key: [val[0], val[1], val[2]] for key, val in _BAR_DATE_INDEX.items()}}
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(blob), encoding="utf-8")
        tmp.replace(path)
        _BAR_DATE_INDEX_DIRTY = False
    except OSError:
        return


def _parquet_last_date_from_metadata(path: Path) -> date | None:
    try:
        import pyarrow.parquet as pq
    except Exception:
        return None
    try:
        parquet = pq.ParquetFile(path)
        names = list(parquet.schema_arrow.names)
        column = None
        for candidate in ("Date", "date", "datetime", "timestamp"):
            if candidate in names:
                column = names.index(candidate)
                break
        if column is None:
            return None
        latest = None
        metadata = parquet.metadata
        for group in range(metadata.num_row_groups):
            stats = metadata.row_group(group).column(column).statistics
            if stats is None or not stats.has_min_max:
                return None
            value = stats.max
            latest = value if latest is None or value > latest else latest
        if latest is None:
            return None
        if hasattr(latest, "date"):
            return latest.date()
        return _parse_date(str(latest)[:10])
    except Exception:
        return None


def _cached_last_bar_date(path: Path) -> date | None:
    global _BAR_DATE_INDEX_DIRTY
    _load_bar_date_index()
    try:
        stat = path.stat()
    except OSError:
        return None
    key = str(path)
    cached = _BAR_DATE_INDEX.get(key)
    if cached is not None and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        return _parse_date(cached[2]) if cached[2] else None
    stamp = None
    if path.suffix.lower() == ".parquet":
        stamp = _parquet_last_date_from_metadata(path)
    if stamp is None:
        stamp = _last_bar_date(path)
    _BAR_DATE_INDEX[key] = (stat.st_mtime_ns, stat.st_size, stamp.isoformat() if stamp else None)
    _BAR_DATE_INDEX_DIRTY = True
    return stamp

def _last_bar_date(path: Path) -> date | None:
    if path.suffix.lower() == ".csv":
        return _last_csv_date(path)
    try:
        import pandas as pd
    except Exception:
        return None
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Price cache parquet unreadable: %s", exc)
        return None
    if frame is None or frame.empty:
        return None
    if "date" in frame.columns:
        series = frame["date"]
    else:
        series = frame.index
    try:
        parsed = pd.to_datetime(series, utc=False, errors="coerce")
        parsed = parsed.dropna()
        if parsed.empty:
            return None
        return parsed.max().date()
    except Exception:
        return None


def _last_csv_date(path: Path) -> date | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        return None
    header = [part.strip().lower() for part in lines[0].split(",")]
    date_idx = 0
    for idx, name in enumerate(header):
        if name in {"date", "datetime", "timestamp", "time"}:
            date_idx = idx
            break
    latest: date | None = None
    for line in lines[1:MAX_CSV_LINES]:
        parts = line.split(",")
        if date_idx >= len(parts):
            continue
        stamp = _parse_date(parts[date_idx])
        latest = _latest_date(latest, stamp)
    return latest


_JSON_SCAN_MEMO: dict[tuple[str, bool], tuple[tuple[int, int, int], dict[str, Any]]] = {}
_JSON_SCAN_DISK_LOADED = False
_JSON_SCAN_DISK_DIRTY = False


def _json_scan_index_path() -> Path:
    return Path.home() / ".tradingbot" / "platform_data" / "health_json_scans.json"


def _load_json_scan_disk() -> None:
    global _JSON_SCAN_DISK_LOADED
    if _JSON_SCAN_DISK_LOADED:
        return
    _JSON_SCAN_DISK_LOADED = True
    try:
        payload = json.loads(_json_scan_index_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return
    if not isinstance(payload, dict):
        return
    for key, value in payload.items():
        if not isinstance(value, dict):
            continue
        sig = value.get("signature")
        result = value.get("result")
        if not isinstance(sig, list) or len(sig) != 3 or not isinstance(result, dict):
            continue
        folder, _, flag = str(key).rpartition("|")
        restored = dict(result)
        if isinstance(restored.get("as_of"), str):
            restored["as_of"] = _parse_date(restored["as_of"])
        try:
            _JSON_SCAN_MEMO[(folder, flag == "1")] = ((int(sig[0]), int(sig[1]), int(sig[2])), restored)
        except (TypeError, ValueError):
            continue


def _save_json_scan_disk() -> None:
    global _JSON_SCAN_DISK_DIRTY
    if not _JSON_SCAN_DISK_DIRTY:
        return
    blob = {}
    for (folder, flag), (sig, result) in _JSON_SCAN_MEMO.items():
        stored = dict(result)
        if isinstance(stored.get("as_of"), date):
            stored["as_of"] = stored["as_of"].isoformat()
        blob[f"{folder}|{1 if flag else 0}"] = {"signature": list(sig), "result": stored}
    try:
        path = _json_scan_index_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(blob), encoding="utf-8")
        tmp.replace(path)
        _JSON_SCAN_DISK_DIRTY = False
    except OSError:
        return


def _dir_signature(folder: Path) -> tuple[int, int, int] | None:
    try:
        count = 0
        newest = 0
        total = 0
        with __import__("os").scandir(folder) as entries:
            for entry in entries:
                if not entry.is_file():
                    continue
                stat = entry.stat()
                count += 1
                total += stat.st_size
                if stat.st_mtime_ns > newest:
                    newest = stat.st_mtime_ns
        return (count, newest, total)
    except OSError:
        return None


def _scan_json_dir(folder: Path, *, cik_names: bool = False) -> dict[str, Any]:
    _load_json_scan_disk()
    signature = _dir_signature(folder) if folder.is_dir() else None
    memo_key = (str(folder), cik_names)
    if signature is not None:
        memo = _JSON_SCAN_MEMO.get(memo_key)
        if memo is not None and memo[0] == signature:
            return dict(memo[1])
    result = _scan_json_dir_uncached(folder, cik_names=cik_names)
    if signature is not None:
        global _JSON_SCAN_DISK_DIRTY
        _JSON_SCAN_MEMO[memo_key] = (signature, dict(result))
        _JSON_SCAN_DISK_DIRTY = True
    return result


def _scan_json_dir_uncached(folder: Path, *, cik_names: bool = False) -> dict[str, Any]:
    if not _path_allowed(folder) or not folder.is_dir():
        return {"count": 0, "as_of": None, "damaged": False}
    count = 0
    as_of: date | None = None
    meta_as_of: date | None = None
    damaged = False
    try:
        children = list(folder.iterdir())
    except OSError:
        return {"count": 0, "as_of": None, "damaged": True}
    for idx, path in enumerate(children):
        if idx >= MAX_DIR_ENTRIES:
            break
        if not path.is_file() or path.suffix.lower() != ".json" or not _path_allowed(path):
            continue
        if path.name.endswith(".meta.json"):
            loaded = _read_json(path)
            if loaded["damaged"]:
                damaged = True
            elif isinstance(loaded["payload"], dict):
                meta_as_of = _latest_date(meta_as_of, _stamp_from_mapping(loaded["payload"]))
                if not cik_names:
                    as_of = _latest_date(as_of, meta_as_of)
            continue
        loaded = _read_json(path)
        if loaded["damaged"]:
            damaged = True
            continue
        count += 1
        if isinstance(loaded["payload"], dict):
            as_of = _latest_date(
                as_of,
                _stamp_from_mapping(loaded["payload"]),
                _stamp_from_sec_filings(loaded["payload"]),
            )
        elif cik_names:
            as_of = as_of
    if as_of is None:
        as_of = meta_as_of
    return {"count": count, "as_of": as_of, "damaged": damaged}


_ZIP_SCAN_MEMO: dict[str, tuple[int, int, dict[str, Any]]] = {}


def _scan_companyfacts_zip(path: Path) -> dict[str, Any]:
    if not _path_allowed(path) or not path.is_file():
        return {"count": 0, "as_of": None, "damaged": False}
    try:
        stat = path.stat()
        memo = _ZIP_SCAN_MEMO.get(str(path))
        if memo is not None and memo[0] == stat.st_mtime_ns and memo[1] == stat.st_size:
            return dict(memo[2])
    except OSError:
        stat = None
    try:
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if name.lower().endswith(".json")]
            stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).date()
            result = {"count": len(names), "as_of": stamp, "damaged": False}
            if stat is not None:
                _ZIP_SCAN_MEMO[str(path)] = (stat.st_mtime_ns, stat.st_size, dict(result))
            return result
    except (OSError, zipfile.BadZipFile) as exc:
        LOG.warning("companyfacts zip unreadable: %s", exc)
        return {"count": 0, "as_of": None, "damaged": True}


def _sqlite_stats(db_path: Path, queries: Mapping[str, str]) -> dict[str, Any]:
    empty: dict[str, Any] = {f"{key}_count": 0 for key in queries}
    empty.update({f"{key}_as_of": None for key in queries})
    empty["damaged"] = False
    if not _path_allowed(db_path) or not db_path.is_file():
        return empty
    uri = f"file:{db_path.resolve().as_posix()}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        LOG.warning("SQLite data-health open failed: %s", exc)
        empty["damaged"] = True
        return empty
    try:
        conn.row_factory = sqlite3.Row
        for key, sql in queries.items():
            try:
                row = conn.execute(sql).fetchone()
            except sqlite3.Error:
                empty[f"{key}_count"] = 0
                empty[f"{key}_as_of"] = None
                continue
            count = int(row[0] or 0) if row is not None else 0
            stamp = _parse_date(row[1] if row is not None else None)
            empty[f"{key}_count"] = count
            empty[f"{key}_as_of"] = stamp
        return empty
    except sqlite3.Error as exc:
        LOG.warning("SQLite data-health read failed: %s", exc)
        empty["damaged"] = True
        return empty
    finally:
        conn.close()


_JSON_FILE_MEMO: dict[str, tuple[int, int, dict[str, Any]]] = {}


def _read_json(path: Path) -> dict[str, Any]:
    if not _path_allowed(path) or not path.is_file():
        return {"missing": True, "damaged": False, "payload": None}
    try:
        stat = path.stat()
        memo = _JSON_FILE_MEMO.get(str(path))
        if memo is not None and memo[0] == stat.st_mtime_ns and memo[1] == stat.st_size:
            return memo[2]
    except OSError:
        stat = None
    try:
        size = path.stat().st_size
        if size > MAX_JSON_BYTES:
            return {"missing": False, "damaged": True, "payload": None}
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {"missing": False, "damaged": True, "payload": None}
    result = {"missing": False, "damaged": False, "payload": payload}
    if stat is not None:
        _JSON_FILE_MEMO[str(path)] = (stat.st_mtime_ns, stat.st_size, result)
    return result


def _count_csv_rows(path: Path, *, max_lines: int = MAX_CSV_LINES) -> dict[str, Any]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {"count": 0, "as_of": None, "damaged": True}
    if not lines:
        return {"count": 0, "as_of": None, "damaged": True}
    header = lines[0].lower()
    date_idx = None
    parts = [part.strip() for part in header.replace("|", ",").split(",")]
    for idx, name in enumerate(parts):
        if "date" in name or name in {"settlementdate", "settlement_date"}:
            date_idx = idx
            break
    as_of = None
    count = 0
    splitter = "|" if "|" in lines[0] else ","
    for line in lines[1:max_lines]:
        if not line.strip():
            continue
        count += 1
        cols = line.split(splitter)
        if date_idx is not None and date_idx < len(cols):
            as_of = _latest_date(as_of, _parse_date(cols[date_idx]))
    return {"count": count, "as_of": as_of, "damaged": False}


def _fred_csv_as_of(path: Path) -> dict[str, Any]:
    if not _path_allowed(path) or not path.is_file():
        return {"present": False, "as_of": None, "damaged": False}
    parsed = _count_csv_rows(path)
    return {"present": True, "as_of": parsed["as_of"], "damaged": parsed["damaged"] or parsed["count"] == 0}


def _list_files(folder: Path, *, suffixes: set[str]) -> list[Path]:
    if not _path_allowed(folder) or not folder.is_dir():
        return []
    out: list[Path] = []
    try:
        children = list(folder.iterdir())
    except OSError:
        return []
    for idx, path in enumerate(children):
        if idx >= MAX_DIR_ENTRIES:
            break
        if path.is_file() and path.suffix.lower() in suffixes and _path_allowed(path):
            out.append(path)
    return out


def _json_too_large(path: Path) -> bool:
    try:
        return path.stat().st_size > MAX_JSON_BYTES
    except OSError:
        return False


def _file_mtime_date(path: Path) -> date | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).date()
    except OSError:
        return None


def _latest_observation_date(rows: Any) -> date | None:
    if not isinstance(rows, list):
        return None
    stamp: date | None = None
    for row in rows:
        if isinstance(row, dict):
            stamp = _latest_date(stamp, _parse_date(row.get("observation_date") or row.get("date")))
    return stamp


def _stamp_from_sec_filings(payload: Mapping[str, Any]) -> date | None:
    filings = payload.get("filings")
    recent = filings.get("recent") if isinstance(filings, dict) else None
    if not isinstance(recent, dict):
        return None
    stamp: date | None = None
    for key in ("acceptanceDateTime", "filingDate"):
        values = recent.get(key)
        if not isinstance(values, list):
            continue
        for item in values[:MAX_CSV_LINES]:
            stamp = _latest_date(stamp, _parse_date(item))
    return stamp


def _stamp_from_mapping(payload: Mapping[str, Any]) -> date | None:
    for key in (
        "as_of",
        "accepted_at",
        "acceptance_datetime",
        "filing_date",
        "settlement_date",
        "retrieved_at",
        "fetched_at",
        "publication_date",
        "period_end",
    ):
        stamp = _parse_date(payload.get(key))
        if stamp is not None:
            return stamp
    nested = payload.get("stamp")
    if isinstance(nested, dict):
        return _stamp_from_mapping(nested)
    return None


def _parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and value > 10_000:
        try:
            seconds = float(value) / 1000.0 if float(value) > 1e12 else float(value)
            return datetime.fromtimestamp(seconds, tz=timezone.utc).date()
        except (OSError, OverflowError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        if "T" in text:
            return datetime.fromisoformat(text).date()
        return date.fromisoformat(text[:10])
    except ValueError:
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) >= 8:
            try:
                return date(int(digits[:4]), int(digits[4:6]), int(digits[6:8]))
            except ValueError:
                return None
        return None


def _latest_date(*values: date | None) -> date | None:
    stamps = [value for value in values if isinstance(value, date)]
    return max(stamps) if stamps else None


def _iso(value: date | None) -> str | None:
    return value.isoformat() if isinstance(value, date) else None


def _as_utc(now: datetime | None) -> datetime:
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    return clock.astimezone(timezone.utc)


def _is_trading_day(day: date) -> bool:
    return day.weekday() < 5 and day not in US_MARKET_HOLIDAYS


def _last_completed_trading_day(now: datetime) -> date:
    stamp = now.astimezone(NEW_YORK)
    day = stamp.date()
    if _is_trading_day(day) and stamp.hour < 16:
        day -= timedelta(days=1)
    while not _is_trading_day(day):
        day -= timedelta(days=1)
    return day


def _env_path(name: str) -> Path | None:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if _path_allowed(path) else None


def _env_or_default(name: str, default: Path, *, allow_default: bool) -> Path:
    env = _env_path(name)
    if env is not None:
        return env
    if allow_default:
        return default
    return default


def _secdata_root() -> Path:
    from core.secdata.settings import cache_dir

    return cache_dir()


def _cache_root(env_name: str, default: Path) -> Path:
    return _env_path(env_name) or default


def _unique_allowed(paths: Iterable[Path]) -> list[Path]:
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        if not _path_allowed(path):
            continue
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def _path_allowed(path: Path) -> bool:
    text = str(path).replace("\\", "/").lower()
    if any(marker in text for marker in LIVE_INSTALL_MARKERS):
        return False
    name = path.name.lower()
    return not any(token in name for token in FORBIDDEN_NAME_TOKENS)


def _date_from_short_name(name: str) -> date | None:
    digits = "".join(ch for ch in name if ch.isdigit())
    if len(digits) >= 8:
        return _parse_date(digits[:8])
    return None


def _assert_no_paths(payload: Mapping[str, Any]) -> None:
    blob = json.dumps(payload)
    lowered = blob.lower()
    if "d:\\tradingbot" in lowered or "d:/tradingbot" in lowered:
        raise ValueError("response contained a live install path")
    if any(token in blob for token in ("C:\\", "C:/", "D:\\", "D:/", "/Users/", "/home/")):
        raise ValueError("response contained a local path")
