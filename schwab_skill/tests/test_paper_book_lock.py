"""Locked paper-book spec, honest ledger, display shares, and the one 12-1 shadow.

No test here places an order or calls the network. Fixture prices are constructed.
"""

from __future__ import annotations

import json
import logging
import math
import statistics
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import config
from core.conviction_paper import conviction_paper_job_due
from core.paper_book_ledger import (
    INSUFFICIENT,
    SAMPLE_READY,
    ledger_path,
    max_drawdown,
    record_book,
    score_book,
    sharpe_from_equity,
)
from core.paper_book_lock import fingerprint_diffs, load_spec, spec_path, warn_book_drift
from core.paper_display import paper_display_shares, paper_share_line
from core.swing_paper import rank_qualifiers
from core.swing_paper_shadow import momentum_12_1, rank_shadow_qualifiers
from tests.conftest import isolate_repo_dotenv

NY = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[2]
LOCK = datetime(2026, 11, 30).date()


def _bars(symbol: str, closes: list[float], start: str = "2026-12-01") -> dict[str, pd.DataFrame]:
    index = pd.bdate_range(start, periods=len(closes))
    frame = pd.DataFrame(
        {
            "open": closes,
            "high": [px + 1 for px in closes],
            "low": [px - 1 for px in closes],
            "close": closes,
            "volume": [1_000_000] * len(closes),
        },
        index=index,
    )
    return {symbol: frame}


def _closed(symbol: str, entry: str, exit_px: float, *, stop: float = 90.0, entry_px: float = 100.0) -> dict:
    return {
        "symbol": symbol,
        "side": "long",
        "entry_date": entry,
        "entry_price": entry_px,
        "cut_price": stop,
        "max_pain_pct": 10,
        "closed_date": "2026-12-03",
        "exit_price": exit_px,
        "last_close": exit_px,
    }


def test_spec_is_locked_on_2026_11_30_and_matches_the_code():
    spec = load_spec()
    assert spec["spec_id"] == "paper_book_rules_v1"
    assert spec["lock_date"] == "2026-11-30"
    assert spec["side"] == "long"
    assert spec["options"] is False
    assert spec["auto_tune"] is False
    assert spec["honest_tracker"]["min_closed_trades"] == 30
    assert spec["honest_tracker"]["verdict_when_below_min"] is None
    assert "starts at 0" in spec["honest_tracker"]["sharpe_convention"]
    assert "sqrt(252)" in spec["honest_tracker"]["sharpe_convention"]
    assert spec["equal_risk_display"]["env"] == "PAPER_ALERT_RISK_DOLLARS"
    assert spec["equal_risk_display"]["default"] == 1000
    assert spec["equal_risk_display"]["orders"] is False
    shadow = spec["swing_shadow_12_1"]
    assert shadow["only_test"] is True
    assert shadow["fingerprint"]["start_sessions"] == 252
    assert shadow["fingerprint"]["end_sessions"] == 21
    assert "other" in shadow["definition"]
    assert warn_book_drift("conviction") == []
    assert warn_book_drift("swing") == []
    assert warn_book_drift("swing_shadow") == []


def test_drift_warns_and_does_not_rewrite_the_spec(caplog, monkeypatch):
    before = spec_path().read_bytes()

    def _drifted(_book: str) -> dict:
        return {"ranking_id": "someone_changed_the_sort"}

    monkeypatch.setattr("core.paper_book_lock.live_fingerprint", _drifted)
    with caplog.at_level(logging.WARNING, logger="core.paper_book_lock"):
        diffs = warn_book_drift("swing")
    assert diffs
    assert any("ranking_id" in item for item in diffs)
    assert "was not changed" in caplog.text
    assert "no rule was auto-tuned" in caplog.text
    assert spec_path().read_bytes() == before
    assert fingerprint_diffs({"a": 1}, {"a": 1}) == []


def test_conviction_job_is_weekday_1625_new_york():
    friday = datetime(2026, 12, 4, 16, 25, tzinfo=NY)
    due, key = conviction_paper_job_due(friday, None)
    assert due is True
    assert conviction_paper_job_due(friday, key)[0] is False
    assert conviction_paper_job_due(friday.replace(minute=26), None)[0] is False
    saturday = datetime(2026, 12, 5, 16, 25, tzinfo=NY)
    assert conviction_paper_job_due(saturday, None)[0] is False
    sunday = datetime(2026, 11, 29, 16, 25, tzinfo=NY)
    assert conviction_paper_job_due(sunday, None)[0] is False


def test_runtime_ledgers_are_gitignored():
    text = (ROOT / ".gitignore").read_text()
    for name in (
        ".conviction_paper_ledger.json",
        ".swing_paper_ledger.json",
        ".swing_paper_shadow_book.json",
        ".swing_paper_shadow_ledger.json",
        ".swing_paper_shadow_log.json",
    ):
        assert name in text


def test_risk_dollars_default_and_display_shares(tmp_path, monkeypatch):
    isolate_repo_dotenv(
        monkeypatch,
        "PAPER_ALERT_RISK_DOLLARS",
        "CONVICTION_PAPER_ALERTS_ENABLED",
        "SWING_PAPER_ALERTS_ENABLED",
        "SCAN_ALLOW_BEAR_REGIME",
    )
    assert config.get_paper_alert_risk_dollars(tmp_path) == 1000.0
    assert config.get_conviction_paper_alerts_enabled(tmp_path) is False
    assert config.get_swing_paper_alerts_enabled(tmp_path) is False
    assert config.get_scan_allow_bear_regime(tmp_path) is False
    monkeypatch.setenv("PAPER_ALERT_RISK_DOLLARS", "2500")
    assert config.get_paper_alert_risk_dollars(tmp_path) == 2500.0
    monkeypatch.setenv("PAPER_ALERT_RISK_DOLLARS", "-5")
    assert config.get_paper_alert_risk_dollars(tmp_path) == 1000.0
    monkeypatch.setenv("PAPER_ALERT_RISK_DOLLARS", "0")
    assert config.get_paper_alert_risk_dollars(tmp_path) == 1000.0
    assert paper_display_shares(104.00, 96.72, 1000) == 137
    assert paper_display_shares(50, 45, 1000) == 200
    assert paper_display_shares(10, 10, 1000) is None
    assert paper_display_shares(10, 11, 1000) is None
    line = paper_share_line(104.00, 96.72, 1000)
    assert line.startswith("Paper display only: 137 shares")
    assert "Not an order" in line
    assert "Not a size sent anywhere" in line


def test_ledger_ignores_pre_lock_entries_and_withholds_a_verdict(tmp_path):
    positions = [_closed(f"T{i}", "2026-12-01", 110.0 if i % 2 == 0 else 90.0) for i in range(29)]
    positions.append(_closed("OLD", "2026-11-29", 500.0))
    scored = score_book("conviction", positions, {}, "2026-12-03", lock=LOCK, min_closed=30)
    assert scored["status"] == INSUFFICIENT
    assert scored["verdict"] is None
    assert scored["metrics"]["closed_trades"] == 29
    assert scored["metrics"]["scored_entries"] == 29
    assert all(not str(row["id"]).startswith("OLD") for row in scored["positions"])
    on_lock = score_book(
        "conviction",
        [_closed("ON", "2026-11-30", 110.0)],
        {},
        "2026-12-03",
        lock=LOCK,
        min_closed=30,
    )
    assert on_lock["metrics"]["scored_entries"] == 1
    assert on_lock["metrics"]["average_r"] == 1.0


def test_average_r_win_rate_drawdown_and_sharpe_use_the_stated_convention():
    curve = [0.0, 10.0, 10.0, -10.0]
    changes = [10.0, 0.0, -20.0]
    expected = statistics.mean(changes) / statistics.stdev(changes) * math.sqrt(252)
    assert sharpe_from_equity(curve) == expected
    assert sharpe_from_equity([0.0, 5.0]) is None
    assert sharpe_from_equity([0.0, 1.0, 2.0, 3.0]) is None
    assert max_drawdown(curve) == 20.0

    bars = _bars("AAA", [100.0, 110.0, 110.0, 90.0])
    open_pos = {
        "symbol": "AAA",
        "entry_date": "2026-12-01",
        "entry_price": 100.0,
        "cut_price": 90.0,
        "max_pain_pct": 10,
        "closed_date": None,
        "last_close": 90.0,
    }
    scored = score_book("conviction", [open_pos], bars, "2026-12-04", lock=LOCK, min_closed=30)
    assert scored["equity_curve"][0] == {"date": "2026-12-01", "equity": 0.0}
    assert scored["metrics"]["max_drawdown"] == 20.0
    assert scored["metrics"]["sharpe"] == expected
    assert scored["status"] == INSUFFICIENT
    assert scored["verdict"] is None

    swing = {
        "symbol": "SW",
        "entry_date": "2026-12-01",
        "entry_price": 100.0,
        "stop_price": 90.0,
        "target_1r": 110.0,
        "target_2r": 120.0,
        "partial_price": 120.0,
        "exit_price": 110.0,
        "closed_date": "2026-12-03",
        "shares_remaining": 0,
    }
    loser = {
        "symbol": "LOSS",
        "entry_date": "2026-12-01",
        "entry_price": 100.0,
        "stop_price": 90.0,
        "target_1r": 110.0,
        "target_2r": 120.0,
        "exit_price": 90.0,
        "closed_date": "2026-12-02",
        "shares_remaining": 0,
    }
    both = score_book("swing", [swing, loser], {}, "2026-12-03", lock=LOCK, min_closed=30)
    by_symbol = {row["symbol"]: row for row in both["positions"]}
    assert by_symbol["SW"]["r"] == (20.0 + 20.0) / 30.0
    assert by_symbol["LOSS"]["r"] == -1.0
    assert both["metrics"]["win_rate"] == 0.5
    assert both["metrics"]["average_r"] == (by_symbol["SW"]["r"] - 1.0) / 2
    assert both["metrics"]["worst_closed_r"] == -1.0


def test_thirty_closes_report_metrics_and_do_not_tune(tmp_path):
    positions = [_closed(f"T{i}", "2026-12-01", 110.0) for i in range(30)]
    before = spec_path().read_bytes()
    result = record_book(tmp_path, "conviction", {"positions": positions}, {}, "2026-12-03")
    assert result["ok"] is True
    assert result["status"] == SAMPLE_READY
    assert result["verdict"]["promote"] is False
    assert result["verdict"]["auto_tune"] is False
    assert result["verdict"]["closed_trades"] == 30
    assert result["metrics"]["average_r"] == 1.0
    stored = json.loads(ledger_path(tmp_path, "conviction").read_text())
    assert stored["starting_equity"] == 0
    assert stored["auto_tune"] is False
    assert stored["lock_date"] == "2026-11-30"
    assert "sqrt(252)" in stored["sharpe_convention"]
    assert spec_path().read_bytes() == before


def test_ledger_fails_soft(tmp_path, monkeypatch):
    quiet = record_book(tmp_path, "not-a-book", {"positions": []}, {}, "2026-12-01")
    assert quiet["ok"] is False
    assert quiet["verdict"] is None

    def _boom(*_args, **_kwargs):
        raise RuntimeError("disk")

    monkeypatch.setattr("core.paper_book_ledger._record_book", _boom)
    failed = record_book(tmp_path, "swing", {"positions": [{"symbol": "X"}]}, None, "2026-12-01")
    assert failed["ok"] is False
    assert failed["verdict"] is None
    assert failed["status"] == INSUFFICIENT


def test_shadow_12_1_is_a_tie_break_and_falls_back_without_touching_live_rank():
    short = pd.Series([float(i + 1) for i in range(252)])
    assert momentum_12_1(short) is None
    long = pd.Series([float(i + 1) for i in range(254)])
    assert momentum_12_1(long) == (233.0 / 2.0) - 1.0

    reads = [
        {"symbol": "CCC", "qualified": True, "base_range": 0.05, "relative_strength": 0.01, "momentum_12_1": 0.01},
        {"symbol": "AAA", "qualified": True, "base_range": 0.10, "relative_strength": 0.50, "momentum_12_1": 0.10},
        {"symbol": "BBB", "qualified": True, "base_range": 0.10, "relative_strength": 0.20, "momentum_12_1": 0.40},
        {
            "symbol": "DDD",
            "qualified": True,
            "base_range": 0.10,
            "relative_strength": 0.90,
            "momentum_12_1": None,
            "momentum_12_1_fallback": True,
        },
    ]
    assert [row["symbol"] for row in rank_qualifiers(reads)] == ["CCC", "DDD", "AAA", "BBB"]
    assert [row["symbol"] for row in rank_shadow_qualifiers(reads)] == ["CCC", "DDD", "BBB", "AAA"]
    wide = {
        "symbol": "ZZZ",
        "qualified": True,
        "base_range": 0.20,
        "relative_strength": 0.01,
        "momentum_12_1": 9.0,
    }
    ordered = rank_shadow_qualifiers(reads + [wide])
    assert ordered[-1]["symbol"] == "ZZZ"


def test_friday_shadow_is_log_only_and_a_failed_send_does_not_write_it(tmp_path, monkeypatch):
    isolate_repo_dotenv(monkeypatch, "SWING_PAPER_ALERTS_ENABLED", "PAPER_ALERT_RISK_DOLLARS")
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
    from core.swing_paper import deliver_swing_paper_alerts
    from tests.test_swing_paper import _frames, _payload

    payload = _payload()
    frames = _frames(payload["symbols"])
    moment = datetime(2025, 1, 27, 16, 30, tzinfo=NY)
    sent: list[dict] = []

    result = deliver_swing_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol=frames,
        send_embed=lambda embed: sent.append(embed) or True,
        sector_by_symbol=payload["sector_by_symbol"],
        sector_etfs=["XLK", "XLE"],
    )
    assert len(sent) == 1
    assert "SHADOW" not in json.dumps(sent[0])
    assert result["symbols"]["paper_entries"] == ["RSTRONG", "LAG", "TIGHT"]
    log = json.loads((tmp_path / ".swing_paper_shadow_log.json").read_text())
    assert log["passes"][0]["discord"] is False
    assert log["passes"][0]["test_id"] == "swing_12_1_tiebreak_v1"
    assert log["passes"][0]["live_picks"] == ["RSTRONG", "LAG", "TIGHT"]
    assert log["passes"][0]["open_cap"] == 3
    ledger = json.loads((tmp_path / ".swing_paper_ledger.json").read_text())
    assert ledger["status"] == INSUFFICIENT
    assert ledger["verdict"] is None
    assert ledger["metrics"]["scored_entries"] == 0

    failed = tmp_path / "failed"
    failed.mkdir()
    deliver_swing_paper_alerts(
        failed,
        now=moment,
        bars_by_symbol=frames,
        send_embed=lambda _embed: False,
        sector_by_symbol=payload["sector_by_symbol"],
        sector_etfs=["XLK", "XLE"],
    )
    assert not (failed / ".swing_paper_book.json").exists()
    assert not (failed / ".swing_paper_shadow_log.json").exists()
    assert not (failed / ".swing_paper_shadow_book.json").exists()


def test_open_shadow_names_are_read_with_the_live_book(tmp_path, monkeypatch):
    isolate_repo_dotenv(
        monkeypatch,
        "SWING_PAPER_ALERTS_ENABLED",
        "SWING_PAPER_MAX_HISTORY_FETCH",
        "PAPER_ALERT_RISK_DOLLARS",
    )
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("SWING_PAPER_MAX_HISTORY_FETCH", "1")
    (tmp_path / ".swing_paper_shadow_book.json").write_text(
        json.dumps({"version": 1, "positions": [{"symbol": "SHAD", "closed_date": None, "shares_remaining": 3}]})
    )
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    from core.swing_paper import deliver_swing_paper_alerts

    deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        universe=["AAA", "BBB"],
        sector_etfs=[],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert seen == ["SHAD", "AAA"]


def test_shadow_module_does_not_send_or_order():
    text = Path(rank_shadow_qualifiers.__code__.co_filename).read_text()
    for needle in ("yfinance", "place_order", "send_embed", "submit_order"):
        assert needle not in text
    assert "MOMENTUM_12_1_START = 252" in text
    assert "MOMENTUM_12_1_END = 21" in text
