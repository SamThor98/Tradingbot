"""Hermetic world for the CIO acceptance harness.

Builds a throwaway repo root with SYNTHETIC evidence (seeded arithmetic, not
market data) and points the real dashboard app at it. Nothing here is a price,
a filing, or a result.

The evidence loaders pin reviewed bytes by SHA-256. The world re-pins them to
the synthetic files, so the hash checks still execute and a tampered fixture is
still rejected. No loader is replaced.

Two modes:

* ``fixture``: evidence present, broker and vendor boundaries return fixtures.
* ``missing``: empty repo root, broker and vendor boundaries raise.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

AS_OF = "2026-12-29"
EARLIER_AS_OF = "2026-06-30"
FIRST_SESSION = date(2023, 1, 3)
MODE_FIXTURE = "fixture"
MODE_MISSING = "missing"

STUDY_FIVE = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
CIKS = {
    "AAPL": "0000320193",
    "NVDA": "0001045810",
    "CVX": "0000093410",
    "CAT": "0000018230",
    "WMT": "0000104169",
}
RAISING_BOUNDARY = "acceptance harness: external boundary is unavailable"
LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost"})

_REPO_SKILL_DIR = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trading_sessions(first: date = FIRST_SESSION, last: str = AS_OF) -> list[date]:
    """Weekdays only. The synthetic calendar has no exchange holidays."""
    end = date.fromisoformat(last)
    days = (end - first).days
    return [day for day in (first + timedelta(days=n) for n in range(days + 1)) if day.weekday() < 5]


def _write_csv(path: Path, header: list[str], rows: list[list[Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8", newline="\n")


def _bar_rows(ticker: str, sessions: list[date]) -> list[list[Any]]:
    rng = random.Random(f"cio-acceptance:{ticker}")
    market = random.Random("cio-acceptance:market")
    level = 60.0 + rng.random() * 140.0
    beta = 0.6 + rng.random() * 0.8
    rows: list[list[Any]] = []
    for index, day in enumerate(sessions):
        move = beta * market.gauss(0.0003, 0.008) + rng.gauss(0.0, 0.009) + 0.0005 * math.sin(index / 40.0)
        opened = level * (1.0 + rng.gauss(0.0, 0.002))
        level *= 1.0 + move
        high = max(opened, level) * 1.004
        low = min(opened, level) * 0.996
        volume = 1_000_000 + rng.randrange(500_000)
        rows.append([day.isoformat(), *(round(v, 4) for v in (opened, high, low, level)), volume])
    return rows


def _build_compact(compact: Path) -> None:
    from core.driver_study_sources import ALLOWLIST

    sessions = trading_sessions()
    header = ["date", "open", "high", "low", "close", "volume"]
    for ticker in sorted({*ALLOWLIST, *STUDY_FIVE}):
        _write_csv(compact / "eod" / f"{ticker}.csv", header, _bar_rows(ticker, sessions))
    (compact / "eod_extra").mkdir()
    (compact / "price_jump_flagged.txt").write_text("ZZZZ\n", encoding="utf-8", newline="\n")
    _write_csv(
        compact / "cik_map.csv",
        ["code", "cik", "how", "sp_names", "sec_name", "indices", "delisted", "active_now"],
        [[code, cik, "symbol+name", code, code, "sp500", "False", "True"] for code, cik in CIKS.items()],
    )
    _write_csv(
        compact / "membership_sp1500.csv",
        ["ticker", "start_date", "end_date", "index"],
        [[code, "2015-01-02", "", "sp500"] for code in CIKS],
    )
    basis = "open/high/low/close are split-adjusted and not dividend-adjusted"
    (compact / "README.md").write_text(f"Synthetic acceptance fixture. {basis}.\n", encoding="utf-8", newline="\n")
    _write_json(compact / "build_summary.json", {"price_basis": "split-adjusted OHLC, not dividend-adjusted"})


def _build_macro(evidence: Path) -> None:
    from core import research_macro_sources as macro

    sessions = trading_sessions(date.fromisoformat(macro.WINDOW_COSD), macro.WINDOW_COED)
    downloads = []
    for offset, series_id in enumerate(macro.SERIES_IDS):
        _write_csv(
            evidence / "csv" / f"{series_id}.csv",
            ["observation_date", series_id],
            [[day.isoformat(), round(4.0 + offset + 0.01 * n, 2)] for n, day in enumerate(sessions)],
        )
        page = evidence / "series" / f"{series_id}.html"
        page.parent.mkdir(exist_ok=True)
        page.write_text(f"<html>{series_id} {macro.LICENSE_TAG}</html>\n", encoding="utf-8", newline="\n")
    for relpath, pin in macro.REVIEWED_FILES.items():
        path = evidence / relpath
        is_csv = pin["kind"] == "csv"
        url = (macro.expected_csv_url if is_csv else macro.expected_series_url)(pin["series_id"])
        downloads.append(
            {
                "series_id": pin["series_id"],
                "kind": pin["kind"],
                "url": url,
                "final_url": url,
                "ok": True,
                "status": 200,
                "content_type": pin["content_type"],
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
                "retrieved_at": macro.REVIEWED_CLOCK,
                "saved_as": relpath,
            }
        )
    _write_json(
        evidence / "metadata.json",
        {
            "schema_id": macro.METADATA_SCHEMA_ID,
            "allowed_host": macro.FRED_HOST,
            "window": {"cosd": macro.WINDOW_COSD, "coed": macro.WINDOW_COED},
            "series": list(macro.SERIES_IDS),
            "downloads": downloads,
            "retrieved_clock_utc": macro.REVIEWED_CLOCK,
        },
    )


@dataclass
class _Filing:
    fy: int
    fp: str
    form: str
    start: date
    year_start: date
    end: date

    @property
    def filed(self) -> str:
        return (self.end + timedelta(days=33)).isoformat()

    @property
    def accn(self) -> str:
        return f"0000320193-{self.filed[2:4]}-{self.fy % 100:02d}000{('Q1', 'Q2', 'Q3', 'FY').index(self.fp) + 1}"


def _filings() -> list[_Filing]:
    out: list[_Filing] = []
    for fy in (2024, 2025, 2026):
        start = date(fy - 1, 10, 1)
        quarters = (
            ("Q1", start, date(fy - 1, 12, 31)),
            ("Q2", date(fy, 1, 1), date(fy, 3, 31)),
            ("Q3", date(fy, 4, 1), date(fy, 6, 30)),
        )
        out.extend(_Filing(fy, fp, "10-Q", first, start, last) for fp, first, last in quarters)
        out.append(_Filing(fy, "FY", "10-K", start, start, date(fy, 9, 30)))
    return out


def _company_documents() -> tuple[dict[str, Any], dict[str, Any]]:
    """Synthetic AAPL-shaped companyfacts and submissions. Amounts are arithmetic, not filings."""
    filings = _filings()

    def meta(item: _Filing) -> dict[str, Any]:
        return {"accn": item.accn, "fy": item.fy, "fp": item.fp, "form": item.form, "filed": item.filed}

    def flow(quarter_value: int, *, ytd_only: bool) -> dict[str, Any]:
        rows = []
        for item in filings:
            count = {"Q1": 1, "Q2": 2, "Q3": 3, "FY": 4}[item.fp]
            ytd = {"start": item.year_start.isoformat(), "end": item.end.isoformat(), "val": quarter_value * count}
            rows.append({**ytd, **meta(item)})
            if not ytd_only and item.fp in {"Q2", "Q3"}:
                quarter = {"start": item.start.isoformat(), "end": item.end.isoformat(), "val": quarter_value}
                rows.append({**quarter, **meta(item)})
        return {"units": {"USD": rows}}

    def instant(value: int, unit: str = "USD") -> dict[str, Any]:
        return {"units": {unit: [{"end": item.end.isoformat(), "val": value, **meta(item)} for item in filings]}}

    facts = {
        "cik": 320193,
        "entityName": "Synthetic Acceptance Fixture Inc.",
        "facts": {
            "us-gaap": {
                "RevenueFromContractWithCustomerExcludingAssessedTax": flow(100_000_000, ytd_only=False),
                "OperatingIncomeLoss": flow(30_000_000, ytd_only=False),
                "NetIncomeLoss": flow(24_000_000, ytd_only=False),
                "NetCashProvidedByUsedInOperatingActivities": flow(28_000_000, ytd_only=True),
                "PaymentsToAcquirePropertyPlantAndEquipment": flow(4_000_000, ytd_only=True),
                "CashAndCashEquivalentsAtCarryingValue": instant(50_000_000),
                "LongTermDebtNoncurrent": instant(80_000_000),
                "LongTermDebtCurrent": instant(10_000_000),
            },
            "dei": {
                "DocumentPeriodEndDate": {
                    "units": {
                        "dei": [
                            {"end": item.end.isoformat(), "val": item.end.isoformat(), **meta(item)} for item in filings
                        ]
                    }
                },
                "EntityCommonStockSharesOutstanding": instant(1_000_000, "shares"),
            },
        },
    }
    submissions = {
        "cik": "320193",
        "filings": {
            "recent": {
                "accessionNumber": [item.accn for item in filings],
                "form": [item.form for item in filings],
                "filingDate": [item.filed for item in filings],
                "reportDate": [item.end.isoformat() for item in filings],
                "acceptanceDateTime": [f"{item.filed}T21:01:00.000Z" for item in filings],
            }
        },
    }
    return facts, submissions


def _build_company_history(repo: Path) -> None:
    facts, submissions = _company_documents()
    sec = repo / "data" / "sec"
    sec.mkdir(parents=True)
    with zipfile.ZipFile(sec / "companyfacts.zip", "w") as archive:
        archive.writestr(f"CIK{CIKS['AAPL']}.json", json.dumps(facts, sort_keys=True))
    _write_json(submissions_dir(repo) / f"CIK{CIKS['AAPL']}.json", submissions)


def submissions_dir(repo: Path) -> Path:
    omega = repo / "schwab_skill" / "validation_artifacts" / "omega2"
    return omega / "report93_company_operating_history" / "sec_submissions"


def _build_unreviewed_archives(evidence: Path) -> None:
    """Right names, unreviewed bytes. These loaders must reject them, not read them.

    The benchmark, locked industry, and data-repair archives cannot be
    synthesized without inventing the reviewed study, so only their rejection
    path is exercised.
    """
    from core import industry_total_return_evidence as industry
    from core import research_benchmark_qualification_evidence as benchmark
    from core import research_data_repair_readiness as repair

    for name in industry.ALLOWLIST_FILES:
        _write_json(evidence / "industry_tr" / name, {"synthetic": name})
    for relpath in benchmark.PINNED_FILES.values():
        _write_json(evidence / "benchmark_qual" / relpath, {"synthetic": relpath})
    for key in repair.ALLOWED_SCOPE_KEYS:
        if key != "compact_dir":
            _write_json(evidence / "repair" / key / "placeholder.json", {"synthetic": key})


def _build_skill_dir(skill: Path) -> None:
    """Copy the tracked research records the foundations view reads. Originals are not touched."""
    from core.research_foundations import ALLOWED_RELPATHS

    for relpath in sorted(ALLOWED_RELPATHS):
        source = _REPO_SKILL_DIR / relpath
        if source.is_file():
            target = skill / relpath
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def build_fixture_repo(root: Path) -> Path:
    """Write the full synthetic repo root and return it."""
    from core import research_cached_screener as screener

    repo = root.resolve() / "repo"
    evidence = repo / "data" / "cio_evidence"
    compact = repo / "data" / "eodhd" / "compact"
    _build_skill_dir(repo / "schwab_skill")
    _build_compact(compact)
    _build_macro(evidence / "macro_evidence")
    _build_company_history(repo)
    _build_unreviewed_archives(evidence)
    built = screener.build_cached_screener_snapshot(
        AS_OF,
        {"compact_dir": str(compact), "snapshot_dir": str(evidence / "screener")},
        audience="operator",
    )
    assert built["row_count"] == len(CIKS), built
    return repo


def build_missing_repo(root: Path) -> Path:
    """A repo root with no evidence at all."""
    repo = root.resolve() / "repo"
    (repo / "schwab_skill").mkdir(parents=True)
    return repo


@dataclass
class World:
    """Handle on a running acceptance world."""

    mode: str
    repo: Path
    app: Any
    desk: Any
    order_calls: list[str] = field(default_factory=list)
    network_attempts: list[str] = field(default_factory=list)

    @property
    def skill_dir(self) -> Path:
        return self.repo / "schwab_skill"

    @property
    def compact(self) -> Path:
        return self.repo / "data" / "eodhd" / "compact"

    @property
    def evidence(self) -> Path:
        return self.repo / "data" / "cio_evidence"

    def clear_caches(self) -> None:
        from core import driver_study_service, market_terrain, research_cached_screener

        for name in (
            "_FEED_CACHE",
            "_BAR_CACHE",
            "_SOURCE_COVERAGE_CACHE",
            "_MARKET_TERRAIN_CACHE",
            "_VALUATION_PREFILL_CACHE",
        ):
            getattr(self.desk, name).clear()
        market_terrain._SERIES_CACHE.clear()
        driver_study_service.reset_study_memos()
        research_cached_screener._reset_folder_cache()


_IMPORT_DB_DIR: tempfile.TemporaryDirectory[str] | None = None
_CHECKOUT_DB = (_REPO_SKILL_DIR / "webapp" / "webapp.db").resolve()


def _engine_sqlite_path(url: Any) -> Path | None:
    database = getattr(url, "database", None)
    if not database:
        return None
    text = str(database)
    if text.startswith("file:"):
        text = text[5:]
    try:
        return Path(text).resolve()
    except OSError:
        return None


def _points_at_checkout_db(url: Any) -> bool:
    path = _engine_sqlite_path(url)
    return path is not None and path == _CHECKOUT_DB


def _rebind_import_db(webapp_db: Any) -> None:
    """Redirect an already-imported checkout engine to a temporary SQLite database."""
    global _IMPORT_DB_DIR
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    _IMPORT_DB_DIR = tempfile.TemporaryDirectory(prefix="cio-acceptance-db-", ignore_cleanup_errors=True)
    db_url = f"sqlite:///{Path(_IMPORT_DB_DIR.name, 'import.db').as_posix()}"
    try:
        webapp_db.engine.dispose()
    except Exception:
        pass
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    webapp_db.Base.metadata.create_all(bind=engine)
    webapp_db.DATABASE_URL = db_url
    webapp_db.engine = engine
    webapp_db.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def load_dashboard_app() -> Any:
    """Import webapp.main without letting the import touch the operator database."""
    global _IMPORT_DB_DIR
    if "webapp.main" in sys.modules:
        import webapp.db as webapp_db

        if _points_at_checkout_db(webapp_db.engine.url):
            _rebind_import_db(webapp_db)
        return sys.modules["webapp.main"]
    with pytest.MonkeyPatch.context() as env:
        if "webapp.db" in sys.modules:
            import webapp.db as webapp_db

            if _points_at_checkout_db(webapp_db.engine.url):
                _rebind_import_db(webapp_db)
        else:
            _IMPORT_DB_DIR = tempfile.TemporaryDirectory(prefix="cio-acceptance-db-", ignore_cleanup_errors=True)
            env.setenv("DATABASE_URL", f"sqlite:///{Path(_IMPORT_DB_DIR.name, 'import.db').as_posix()}")
        env.setenv("WEBAPP_SKIP_ALEMBIC", "1")
        import webapp.db as webapp_db
        import webapp.main  # noqa: F401

        if _points_at_checkout_db(webapp_db.engine.url):
            _rebind_import_db(webapp_db)
    return sys.modules["webapp.main"]


def _seed_database(session_factory: Any) -> None:
    from webapp.models import AppState, PendingTrade, User

    signals = [
        {"ticker": code, "signal_score": 70 - n, "sector_etf": "XLK", "price": 100.0 + n}
        for n, code in enumerate(STUDY_FIVE)
    ]
    with session_factory() as db:
        db.add(User(id="local", auth_provider="local"))
        db.flush()
        db.add(
            AppState(
                user_id="local",
                key="last_scan",
                value_json={"at": f"{AS_OF}T21:00:00+00:00", "signals": signals, "diagnostics": {}},
            )
        )
        db.add(PendingTrade(id="acceptance-1", user_id="local", ticker="AAPL", qty=1, status="pending"))
        db.commit()


def _bind_database(patch: pytest.MonkeyPatch, root: Path) -> Any:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import webapp.db as webapp_db

    engine = create_engine(
        f"sqlite:///{(root / 'acceptance.db').as_posix()}", connect_args={"check_same_thread": False}
    )
    webapp_db.Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    original_factory, original_engine = webapp_db.SessionLocal, webapp_db.engine
    for module in list(sys.modules.values()):
        if getattr(module, "SessionLocal", None) is original_factory:
            patch.setattr(module, "SessionLocal", factory)
        if getattr(module, "engine", None) is original_engine:
            patch.setattr(module, "engine", engine)
    _seed_database(factory)
    return engine


def _guard_network(patch: pytest.MonkeyPatch, world: World) -> None:
    """Refuse every non-loopback connection and record it, so a swallowed error still fails the run."""
    real_connect = socket.socket.connect
    real_lookup = socket.getaddrinfo

    def blocked(target: Any) -> OSError:
        world.network_attempts.append(str(target))
        return OSError(f"acceptance harness blocked network access to {target}")

    def connect(self: socket.socket, address: Any) -> Any:
        if isinstance(address, tuple) and address[0] not in LOOPBACK:
            raise blocked(address)
        return real_connect(self, address)

    def lookup(host: Any, *args: Any, **kwargs: Any) -> Any:
        name = host.decode() if isinstance(host, bytes) else host
        if name is not None and name not in LOOPBACK:
            raise blocked(name)
        return real_lookup(host, *args, **kwargs)

    patch.setattr(socket.socket, "connect", connect)
    patch.setattr(socket, "getaddrinfo", lookup)


def _guard_orders(patch: pytest.MonkeyPatch, world: World) -> None:
    import execution

    original = execution.place_order

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        world.order_calls.append("place_order")
        raise AssertionError("acceptance harness: place_order must never be called")

    for module in list(sys.modules.values()):
        if getattr(module, "place_order", None) is original:
            patch.setattr(module, "place_order", refuse)


def _stub_boundaries(patch: pytest.MonkeyPatch, world: World, main: Any) -> None:
    """Replace broker and vendor entry points only. Everything behind them stays real."""
    import market_data
    import schwab_auth
    import sector_strength
    import sharadar_data

    def unavailable(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError(RAISING_BOUNDARY)

    for name in (
        "get_daily_history",
        "get_daily_history_with_meta",
        "get_intraday_history_with_meta",
        "get_current_quote",
        "get_current_quote_with_status",
        "get_market_movers_with_status",
        "get_options_chain_with_status",
        "get_instrument_with_status",
    ):
        original = getattr(market_data, name)
        for module in list(sys.modules.values()):
            if getattr(module, name, None) is original:
                patch.setattr(module, name, unavailable)
    patch.setattr(schwab_auth.DualSchwabAuth, "__init__", unavailable)
    patch.setattr(main, "get_shared_auth", unavailable)

    def slow_unavailable() -> Any:
        # An instant failure deadlocks /api/sectors and would keep the served app from stopping.
        # test_sectors_survives_an_instant_heatmap pins that defect.
        time.sleep(0.25)
        raise RuntimeError(RAISING_BOUNDARY)

    patch.setattr(main, "_compute_sector_heatmap", slow_unavailable)
    patch.setattr(sharadar_data, "get_sharadar_research_snapshot", unavailable)
    patch.setattr(sector_strength, "get_ticker_sector_etf", lambda *_a, **_k: "XLK")
    patch.setattr(world.desk, "_fetch_theme_stage2", unavailable)
    if world.mode == MODE_MISSING:
        patch.setattr(world.desk, "_fetch_heatmap", unavailable)
        return
    sectors = [{"etf": etf, "name": etf, "perf_1m": 1.0, "vs_spy": 0.5} for etf in ("XLK", "XLE", "XLF")]
    heatmap = {"as_of": f"{AS_OF}T21:00:00+00:00", "sectors": sectors, "rows": sectors}
    book = {"positions": [{"symbol": "AAPL", "qty": 1, "market_value": 100.0}], "total_market_value": 100.0}
    patch.setattr(world.desk, "_fetch_heatmap", lambda: dict(heatmap))
    patch.setattr(world.desk, "_portfolio", lambda: (dict(book), False))


def _pin(patch: pytest.MonkeyPatch, module: Any, name: str, path: Path) -> None:
    patch.setattr(module, f"REVIEWED_{name}_SHA256", sha256(path))
    patch.setattr(module, f"REVIEWED_{name}_BYTES", path.stat().st_size)


def _repin_fixture(patch: pytest.MonkeyPatch, world: World) -> None:
    from core import research_cached_screener as screener
    from core import research_company_operating_history as history
    from core import research_macro_sources as macro
    from core import research_relationship_study as relationship
    from core import research_tail_risk_evidence as tail

    compact = world.compact
    bars = {ticker: compact / "eod" / f"{ticker}.csv" for ticker in (*STUDY_FIVE, "SPY")}
    for module in (relationship, tail):
        _pin(patch, module, "FLAGGED", compact / "price_jump_flagged.txt")
        _pin(patch, module, "CIK", compact / "cik_map.csv")
        patch.setattr(module, "REVIEWED_SOURCE_SHA256", {k: sha256(p) for k, p in bars.items()})
        patch.setattr(module, "REVIEWED_SOURCE_BYTES", {k: p.stat().st_size for k, p in bars.items()})
    pin_manifest_path = world.evidence / "compact_price_pins_fixture.json"
    _write_json(
        pin_manifest_path,
        {
            "schema_id": "compact_price_pin_manifest_v1",
            "version": 1,
            "reviewed_as_of": AS_OF,
            "sources": {
                ticker: {
                    "relpath": f"eod/{ticker}.csv",
                    "sha256": sha256(p),
                    "bytes": p.stat().st_size,
                }
                for ticker, p in bars.items()
            },
        },
    )
    patch.setenv("TRADINGBOT_COMPACT_PIN_MANIFEST", str(pin_manifest_path))
    _pin(patch, tail, "SPY", bars["SPY"])
    _pin(patch, tail, "README", compact / "README.md")
    _pin(patch, tail, "BUILD_SUMMARY", compact / "build_summary.json")
    _pin(patch, screener, "SNAPSHOT", world.evidence / "screener" / "snapshot.json")
    _pin(patch, screener, "METADATA", world.evidence / "screener" / "metadata.json")

    evidence = world.evidence / "macro_evidence"
    _pin(patch, macro, "METADATA", evidence / "metadata.json")
    patch.setattr(
        macro,
        "REVIEWED_FILES",
        {
            relpath: {**pin, "bytes": (evidence / relpath).stat().st_size, "sha256": sha256(evidence / relpath)}
            for relpath, pin in macro.REVIEWED_FILES.items()
        },
    )

    member_name = f"CIK{CIKS['AAPL']}.json"
    with zipfile.ZipFile(world.repo / "data" / "sec" / "companyfacts.zip") as archive:
        member = archive.read(member_name)
    submissions = submissions_dir(world.repo) / member_name
    pin = {
        "cik": CIKS["AAPL"],
        "submissions_sha256": sha256(submissions),
        "submissions_bytes": submissions.stat().st_size,
        "member_sha256": hashlib.sha256(member).hexdigest(),
        "member_bytes": len(member),
    }
    patch.setattr(history, "REVIEWED_PINS", {**history.REVIEWED_PINS, "AAPL": pin})


def _point_at_repo(patch: pytest.MonkeyPatch, world: World) -> None:
    """Redirect every server-owned path. A path left behind would read the operator's checkout."""
    from core import industry_total_return_evidence as industry
    from core import research_benchmark_qualification_evidence as benchmark
    from core import research_cached_screener as screener
    from core import research_data_repair_readiness as repair
    from core import research_macro_sources as macro
    from core import research_relationship_study as relationship
    from core import research_tail_risk_evidence as tail
    from core import research_watchlist_market_data as watchlist

    desk, repo, skill, compact, evidence = world.desk, world.repo, world.skill_dir, world.compact, world.evidence
    old_repo, old_skill = desk._REPO_ROOT, desk.SKILL_DIR
    candidates = {
        key: skill / path.relative_to(old_skill)
        if path.is_relative_to(old_skill)
        else repo / path.relative_to(old_repo)
        for key, path in desk._SOURCE_COVERAGE_CANDIDATES.items()
    }
    repair_dirs = {key: evidence / "repair" / key for key in desk._DATA_REPAIR_EXTERNAL_DIRS}
    for name, value in {
        "_REPO_ROOT": repo,
        "SKILL_DIR": skill,
        "_SOURCE_COVERAGE_CANDIDATES": candidates,
        "_DATA_REPAIR_EXTERNAL_DIRS": repair_dirs,
        "_MACRO_EVIDENCE_DIR": evidence / "macro_evidence",
        "_CACHED_SCREENER_SNAPSHOT_DIR": evidence / "screener",
        "_OPERATING_HISTORY_COMPACT_DIR": compact,
        "_OPERATING_HISTORY_COMPANYFACTS_ZIP": repo / "data" / "sec" / "companyfacts.zip",
        "_OPERATING_HISTORY_SUBMISSIONS_DIR": submissions_dir(repo),
        "_RELATIONSHIP_STUDY_COMPACT_DIR": compact,
        "_TAIL_RISK_COMPACT_DIR": compact,
        "_BENCHMARK_QUAL_ROOT": evidence / "benchmark_qual",
    }.items():
        patch.setattr(desk, name, value)
    for module in (relationship, tail, watchlist, screener):
        patch.setattr(module, "TRUSTED_COMPACT_ROOT", compact)
    patch.setattr(screener, "TRUSTED_SNAPSHOT_ROOT", evidence / "screener")
    patch.setattr(macro, "REVIEWED_EVIDENCE_ROOT", evidence / "macro_evidence")
    patch.setattr(benchmark, "CANONICAL_ROOT", evidence / "benchmark_qual")
    patch.setattr(industry, "LOCKED_ARTIFACT_DIR", evidence / "industry_tr")
    patch.setattr(repair, "canonical_evidence_roots", lambda: {**repair_dirs, "compact_dir": compact})
    patch.delenv("TRADINGBOT_COMPACT_PIN_MANIFEST", raising=False)
    # The rest of the dashboard writes small state files under its own SKILL_DIR.
    for module_name, module in list(sys.modules.items()):
        if module_name.startswith(("webapp.", "core.")) and getattr(module, "SKILL_DIR", None) == _REPO_SKILL_DIR:
            patch.setattr(module, "SKILL_DIR", skill)


# pytest-xdist sibling workers write gitignored runtime files while the CIO
# snapshot is open. Desk-route writes to tracked or unignored files still fail.
_CHECKOUT_SKIP_DIRS = frozenset(
    {
        "__pycache__",
        ".hypothesis",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "htmlcov",
    }
)
_CHECKOUT_SKIP_FILES = frozenset(
    {
        "trading_bot.log",
        "webapp.db",
        "webapp.db-wal",
        "webapp.db-shm",
        ".coverage",
    }
)


def _checkout_relpath_skipped(relpath: str) -> bool:
    parts = Path(relpath).parts
    if not parts:
        return True
    if any(part in _CHECKOUT_SKIP_DIRS or part.endswith("_cache") for part in parts[:-1]):
        return True
    name = parts[-1]
    if name in _CHECKOUT_SKIP_FILES or name.endswith(".pyc"):
        return True
    normalized = relpath.replace("\\", "/")
    return normalized.startswith("data/shadow_setup_filter/")


def _stat_checkout_file(relpath: str) -> tuple[int, int] | None:
    path = _REPO_SKILL_DIR / relpath
    try:
        stat = path.stat()
    except OSError:
        return None
    if not path.is_file():
        return None
    return (stat.st_size, stat.st_mtime_ns)


def _git_checkout_relpaths() -> list[str] | None:
    repo = _REPO_SKILL_DIR.parent
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "ls-files",
                "-z",
                "-co",
                "--exclude-standard",
                "--",
                _REPO_SKILL_DIR.name,
            ],
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    prefix = _REPO_SKILL_DIR.name + "/"
    found: list[str] = []
    for raw in proc.stdout.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode("utf-8", "surrogateescape").replace("\\", "/")
        if rel.startswith(prefix):
            found.append(rel[len(prefix) :])
    return found


def _walk_checkout_files() -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for folder, names, files in os.walk(_REPO_SKILL_DIR):
        names[:] = [
            name
            for name in names
            if name not in _CHECKOUT_SKIP_DIRS and not name.endswith("_cache")
        ]
        for name in files:
            path = os.path.join(folder, name)
            relpath = os.path.relpath(path, _REPO_SKILL_DIR)
            if _checkout_relpath_skipped(relpath):
                continue
            stamped = _stat_checkout_file(relpath)
            if stamped is not None:
                found[relpath] = stamped
    return found


def checkout_files() -> dict[str, tuple[int, int]]:
    """Size and mtime of checkout files, to prove a desk run changed none of them."""
    listed = _git_checkout_relpaths()
    if listed is None:
        return _walk_checkout_files()
    found: dict[str, tuple[int, int]] = {}
    for relpath in listed:
        if _checkout_relpath_skipped(relpath):
            continue
        stamped = _stat_checkout_file(relpath)
        if stamped is not None:
            found[os.path.normpath(relpath)] = stamped
    return found


def _join_desk_threads(timeout: float = 5.0) -> None:
    """Background refreshes must finish while the stubs are still installed."""
    for thread in threading.enumerate():
        if thread.name.startswith("research-desk-"):
            thread.join(timeout)


@contextmanager
def acceptance_world(mode: str, root: Path, *, repo: Path | None = None) -> Iterator[World]:
    """Run the real dashboard app against a throwaway repo root and database.

    ``repo`` reuses an already built fixture root. Callers that write to it must
    pass their own copy.
    """
    root = root.resolve()
    main = load_dashboard_app()
    from webapp.routes import research_desk as desk

    if repo is None:
        repo = build_fixture_repo(root) if mode == MODE_FIXTURE else build_missing_repo(root)
    world = World(mode=mode, repo=repo, app=main.app, desk=desk)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("WEB_API_KEY", os.environ.get("WEB_API_KEY") or "pytest-operator-key")
        patch.setenv("WEB_LOCAL_USER_ID", "local")
        engine = _bind_database(patch, root)
        _guard_network(patch, world)
        _guard_orders(patch, world)
        _stub_boundaries(patch, world, main)
        _point_at_repo(patch, world)
        if mode == MODE_FIXTURE:
            _repin_fixture(patch, world)
        world.clear_caches()
        try:
            yield world
        finally:
            _join_desk_threads()
            world.clear_caches()
            engine.dispose()
