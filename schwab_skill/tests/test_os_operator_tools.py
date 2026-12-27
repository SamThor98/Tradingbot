"""OS operator tools: journal, risk check, data watchdog, drift, migration."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.trading_os.alerts import maybe_alert
from core.trading_os.data_watch import (
    assess_data_health,
    last_completed_trading_day,
    trading_days_after,
)
from core.trading_os.drift import assess_drift, classify_drift
from core.trading_os.journal import create_entry, list_journal, score_row
from core.trading_os.risk_check import run_risk_check
from webapp.db import Base
from webapp.models import OsCatalystJournal, PortfolioEquitySnapshot, User


def _bars(start: date, days: int, *, start_px: float = 100.0, step: float = 0.5) -> pd.DataFrame:
    rows = []
    price = start_px
    day = start
    written = 0
    while written < days:
        if day.weekday() < 5:
            rows.append(
                {
                    "date": day.isoformat(),
                    "open": price,
                    "high": price + 1,
                    "low": price - 1,
                    "close": price,
                    "volume": 1_000_000,
                }
            )
            price += step
            written += 1
        day += timedelta(days=1)
    return pd.DataFrame(rows)


def _write_cache(folder: Path, ticker: str, frame: pd.DataFrame) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    frame.to_csv(folder / f"{ticker}.csv", index=False)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    session.add(User(id="local", email=None, auth_provider="local_dashboard"))
    session.commit()
    yield session
    session.close()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    monkeypatch.setenv("WEB_API_KEY", "test-key-123")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("CATALYST_JOURNAL_CSV", str(tmp_path / "missing.csv"))
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(User(id="local", email=None, auth_provider="local_dashboard"))
    db.commit()
    db.close()

    from core.trading_os.local_db import get_os_db
    from webapp import main as webapp_main
    from webapp.db import get_db

    def override_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    webapp_main.app.dependency_overrides[get_db] = override_db
    webapp_main.app.dependency_overrides[get_os_db] = override_db
    with TestClient(webapp_main.app) as test_client:
        yield test_client
    webapp_main.app.dependency_overrides.clear()


def test_create_all_includes_operator_tables(db) -> None:
    tables = set(inspect(db.get_bind()).get_table_names())
    assert "os_catalyst_journal" in tables
    assert "os_alert_state" in tables


def test_alembic_saas012_creates_tables(tmp_path: Path) -> None:
    import importlib.util

    from alembic.operations import Operations
    from alembic.runtime.migration import MigrationContext

    mig_path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "saas012_os_operator_tools.py"
    spec = importlib.util.spec_from_file_location("saas012_os_operator_tools", mig_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    upgrade = module.upgrade
    downgrade = module.downgrade

    engine = create_engine(f"sqlite:///{(tmp_path / 'mig.db').as_posix()}")
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            upgrade()
    tables = set(inspect(engine).get_table_names())
    assert "os_catalyst_journal" in tables
    assert "os_alert_state" in tables
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            downgrade()
    tables = set(inspect(engine).get_table_names())
    assert "os_catalyst_journal" not in tables
    assert "os_alert_state" not in tables


def test_journal_pending_without_bars(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(tmp_path / "empty"))
    row = create_entry(
        db,
        {
            "ticker": "NVDA",
            "decision": "took",
            "reason": "earnings drift",
            "catalyst_type": "earnings",
            "decision_date": "2026-01-02",
        },
        skill_dir=tmp_path,
    )
    assert row["ret_10d"] is None
    assert row["ret_10d_display"] == "Pending"
    assert row["ret_30d_display"] == "Pending"
    assert row["below_10w_sma_display"] == "Pending"


def test_journal_scores_from_local_bars(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    frame = _bars(date(2025, 1, 2), 80, start_px=100.0, step=1.0)
    _write_cache(cache, "NVDA", frame)
    row = create_entry(
        db,
        {
            "ticker": "NVDA",
            "decision": "passed",
            "reason": "extended",
            "decision_date": "2025-01-02",
            "entry_price": 100.0,
        },
        skill_dir=tmp_path,
    )
    assert row["ret_10d"] is not None
    assert row["ret_10d"] > 0
    assert row["ret_10d_display"] != "Pending"
    stored = db.get(OsCatalystJournal, row["id"])
    assert stored is not None
    assert stored.scored_at is not None


def test_journal_csv_import(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    csv_path = tmp_path / "catalyst_journal.csv"
    csv_path.write_text(
        "ticker,decision,catalyst_type,reason,decision_date,entry_price\nAMD,took,product,chip launch,2026-02-02,120\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_JOURNAL_CSV", str(csv_path))
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(tmp_path / "empty"))
    entries = list_journal(db, skill_dir=tmp_path)
    assert len(entries) == 1
    assert entries[0]["ticker"] == "AMD"
    assert entries[0]["source"] == "csv"
    again = list_journal(db, skill_dir=tmp_path)
    assert len(again) == 1


def test_risk_check_wide_gap_and_pain(db) -> None:
    db.add(
        PortfolioEquitySnapshot(
            user_id="local",
            snapshot_date=date(2026, 12, 24),
            equity=100_000,
            cash=20_000,
            positions_json=json.dumps(
                [
                    {"ticker": "CRWD", "qty": 10, "market_value": 20_000, "weight_pct": 20.0, "sector_etf": "XLK"},
                    {"ticker": "NET", "qty": 10, "market_value": 20_000, "weight_pct": 20.0, "sector_etf": "XLK"},
                ]
            ),
            source="manual",
        )
    )
    db.commit()
    out = run_risk_check(db, ticker="PANW", slots=5, gap_pct=8.0)
    assert out["places_orders"] is False
    assert out["overlap"]["has_overlap"] is True
    assert "CRWD" in out["overlap"]["theme_hits"][0]["ticker"] or any(
        hit["ticker"] in {"CRWD", "NET"} for hit in out["overlap"]["theme_hits"]
    )
    # 5 slots -> 20% slot * 8% gap = 1.6% account risk, inside 2% cap
    assert out["wide_gap"]["ok"] is True
    tight = run_risk_check(db, ticker="PANW", slots=3, gap_pct=8.0)
    # 3 slots -> 33.3% * 8% = 2.67% > 2%
    assert tight["wide_gap"]["ok"] is False
    crash = run_risk_check(db, ticker="PANW", slots=5, gap_pct=60.0)
    assert crash["gap_drawdown"]["ok"] is False


def test_risk_check_pending_without_gap(db) -> None:
    out = run_risk_check(db, ticker="AAPL", slots=5, gap_pct=None)
    assert out["wide_gap"]["display"] == "Pending"
    assert out["gap_drawdown"]["display"] == "Pending"
    assert out["book"]["available"] is False


def test_drift_thresholds() -> None:
    assert classify_drift(drawdown_pct=-10.0, cumulative_r=1.0, n_trades=20) == "green"
    assert classify_drift(drawdown_pct=-15.0, cumulative_r=0.0, n_trades=4) == "yellow"
    assert classify_drift(drawdown_pct=-20.0, cumulative_r=0.0, n_trades=4) == "red"
    assert classify_drift(drawdown_pct=-5.0, cumulative_r=-8.0, n_trades=15) == "yellow"
    assert classify_drift(drawdown_pct=-5.0, cumulative_r=-8.0, n_trades=14) == "green"
    assert classify_drift(drawdown_pct=-5.0, cumulative_r=-12.0, n_trades=3) == "red"
    assert classify_drift(drawdown_pct=None, cumulative_r=None, n_trades=0) == "insufficient"


def test_drift_uses_snapshots_and_paper(db, tmp_path: Path) -> None:
    db.add(
        PortfolioEquitySnapshot(
            user_id="local",
            snapshot_date=date(2026, 12, 1),
            equity=100_000,
            cash=0,
            positions_json="[]",
        )
    )
    db.add(
        PortfolioEquitySnapshot(
            user_id="local",
            snapshot_date=date(2026, 12, 20),
            equity=84_000,
            cash=0,
            positions_json="[]",
        )
    )
    db.commit()
    ledger = {
        "positions": [
            {"id": "A|2026-12-01", "closed_date": "2026-12-10", "r": -4.0},
            {"id": "B|2026-12-02", "closed_date": "2026-12-11", "r": -5.0},
        ]
    }
    (tmp_path / ".conviction_paper_ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    sent: list[dict] = []

    def _send(embed: dict) -> bool:
        sent.append(embed)
        return True

    out = assess_drift(db, skill_dir=tmp_path, send_alerts=True, send=_send)
    assert out["drawdown_pct"] is not None
    assert out["drawdown_pct"] <= -15.0
    assert out["status"] in {"yellow", "red"}
    assert sent
    again = assess_drift(db, skill_dir=tmp_path, send_alerts=True, send=_send)
    assert again["alert"]["deduped"] is True
    assert len(sent) == 1


def test_watchdog_dedupes_outage(db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    stale = _bars(date(2026, 12, 1), 5)
    _write_cache(cache, "SPY", stale)
    sent: list[dict] = []

    def _send(embed: dict) -> bool:
        sent.append(embed)
        return True

    def _auth() -> dict:
        return {"status": "expired", "has_tokens": False, "usable": False, "last_refresh_at": None}

    now = datetime(2026, 12, 24, 18, 0, tzinfo=timezone.utc)
    first = assess_data_health(db, skill_dir=tmp_path, now=now, auth_probe=_auth, send_alerts=True, send=_send)
    assert first["level"] == "red"
    assert first["reauth_url"].endswith("/api/oauth/schwab/market/start")
    assert len(sent) == 1
    second = assess_data_health(db, skill_dir=tmp_path, now=now, auth_probe=_auth, send_alerts=True, send=_send)
    assert second["alert"]["deduped"] is True
    assert len(sent) == 1


def test_watchdog_clears_and_rearms(db) -> None:
    sent: list[str] = []

    def _send(embed: dict) -> bool:
        sent.append(embed.get("title") or "")
        return True

    maybe_alert(
        db, alert_id="watchdog", kind="watchdog", fingerprint="a", active=True, embed={"title": "x"}, send=_send
    )
    maybe_alert(
        db, alert_id="watchdog", kind="watchdog", fingerprint="a", active=False, embed={"title": "x"}, send=_send
    )
    maybe_alert(
        db, alert_id="watchdog", kind="watchdog", fingerprint="b", active=True, embed={"title": "y"}, send=_send
    )
    assert sent == ["x", "y"]


def test_trading_days_after_skips_weekend() -> None:
    assert trading_days_after(date(2026, 12, 17), date(2026, 12, 21)) == 2


def test_trading_days_after_skips_christmas() -> None:
    assert trading_days_after(date(2026, 12, 24), date(2026, 12, 28)) == 1
    stamp = datetime(2026, 12, 25, 21, 0, tzinfo=timezone.utc)
    assert last_completed_trading_day(stamp) == date(2026, 12, 24)


def _auth_ok() -> dict:
    return {"status": "ok", "has_tokens": True, "usable": True, "last_refresh_at": None}


def test_data_health_uses_fresher_compact_spy_when_price_cache_is_stale(
    db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    compact = tmp_path / "compact"
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    monkeypatch.setenv("EODHD_COMPACT_DIR", str(compact))
    _write_cache(cache, "SPY", _bars(date(2026, 12, 1), 8))
    _write_cache(compact, "SPY", _bars(date(2026, 12, 1), 18))
    now = datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc)
    out = assess_data_health(db, skill_dir=tmp_path, now=now, auth_probe=_auth_ok, send_alerts=False)
    assert out["bars"]["last_bar_date"] == "2026-12-24"
    assert out["bars"]["source"] == "eodhd_compact"
    assert out["bars"]["level"] == "green"
    assert out["level"] == "green"


def test_data_health_stays_red_when_cache_and_compact_are_stale(
    db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    compact = tmp_path / "compact"
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    monkeypatch.setenv("EODHD_COMPACT_DIR", str(compact))
    stale = _bars(date(2026, 12, 1), 5)
    _write_cache(cache, "SPY", stale)
    _write_cache(compact, "SPY", stale)
    now = datetime(2026, 12, 24, 22, 0, tzinfo=timezone.utc)
    out = assess_data_health(db, skill_dir=tmp_path, now=now, auth_probe=_auth_ok, send_alerts=False)
    assert out["bars"]["level"] == "red"
    assert out["level"] == "red"


def test_data_health_christmas_monday_is_current_with_thursday_bar(
    db, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    monkeypatch.delenv("EODHD_COMPACT_DIR", raising=False)
    _write_cache(cache, "SPY", _bars(date(2026, 12, 1), 18))
    now = datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc)
    out = assess_data_health(db, skill_dir=tmp_path, now=now, auth_probe=_auth_ok, send_alerts=False)
    assert out["bars"]["expected_session"] == "2026-12-28"
    assert out["bars"]["last_bar_date"] == "2026-12-24"
    assert out["bars"]["stale_trading_days"] == 1
    assert out["bars"]["level"] == "green"


def test_api_journal_risk_health_drift(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    headers = {"X-API-Key": "test-key-123"}
    created = client.post(
        "/api/os/journal",
        json={"ticker": "MSFT", "decision": "took", "reason": "breakout", "catalyst_type": "product"},
        headers=headers,
    )
    assert created.status_code == 200
    body = created.json()
    assert body["ok"] is True
    entry_id = body["data"]["id"]
    assert body["data"]["ret_10d_display"] == "Pending"

    listed = client.get("/api/os/journal")
    assert listed.json()["ok"] is True
    assert listed.json()["data"]["entries"]

    patched = client.patch(
        "/api/os/journal",
        json={"id": entry_id, "reason": "still a breakout", "decision": "passed"},
        headers=headers,
    )
    assert patched.json()["ok"] is True
    assert patched.json()["data"]["decision"] == "passed"

    risk = client.get("/api/os/risk-check", params={"ticker": "MSFT", "slots": 5, "gap_pct": 6})
    assert risk.json()["ok"] is True
    assert risk.json()["data"]["places_orders"] is False

    health = client.get("/api/os/data-health")
    assert health.json()["ok"] is True
    assert "reauth_url" in health.json()["data"]

    drift = client.get("/api/os/drift")
    assert drift.json()["ok"] is True
    assert drift.json()["data"]["status"] in {"green", "yellow", "red", "insufficient"}

    page = client.get("/os")
    assert 'id="osJournal"' in page.text
    assert 'id="osRiskCheck"' in page.text
    assert 'id="osDataHealth"' in page.text
    assert 'id="osDrift"' in page.text


def test_score_row_does_not_invent_returns(db) -> None:
    row = OsCatalystJournal(
        id="abc",
        ticker="ZZZZ",
        decision="took",
        catalyst_type="",
        reason="x",
        decision_date="2026-01-02",
    )
    db.add(row)
    db.commit()
    score_row(row, bars=pd.DataFrame())
    assert row.ret_10d is None
    assert row.ret_30d is None
