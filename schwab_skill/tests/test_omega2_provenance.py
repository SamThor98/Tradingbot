"""Omega II market provenance: separate clocks and session-aware freshness."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from core import cockpit_service
from core.providers import market_provider as mp
from core.trading_os import provenance as os_provenance

ROOT = Path(__file__).resolve().parents[1]


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def test_clocks_are_all_present_and_null_when_unrecorded() -> None:
    clocks = mp.build_clocks(scan_completed_at="2026-12-28T15:00:00Z", calculated_at="2026-12-28")
    assert tuple(clocks) == mp.CLOCK_NAMES
    assert clocks["scan_completed_at"] == "2026-12-28T15:00:00+00:00"
    assert clocks["calculated_at"] is None
    assert clocks["market_observed_at"] is None


@pytest.mark.parametrize(
    ("bar", "now", "state", "behind"),
    [
        ("2026-12-18", "2026-12-20T17:00:00", "fresh", 0),  # Sunday
        ("2026-12-18", "2026-12-21T14:00:00", "fresh", 0),  # Monday pre-open
        ("2026-12-18", "2026-12-21T21:30:00", "stale", 1),  # Monday after close
        ("2026-12-24", "2026-12-26T17:00:00", "fresh", 0),  # Christmas holiday
        ("2026-12-23", "2026-12-26T17:00:00", "stale", 1),
        ("2026-11-25", "2026-11-27T18:30:00", "stale", 1),  # early close passed
        ("2026-11-25", "2026-11-27T17:30:00", "fresh", 0),  # before early close
        ("2026-12-28", "2026-12-28T16:00:00", "fresh", 0),  # in-progress session
        ("2026-12-25", "2026-12-26T17:00:00", "unknown", None),  # holiday date
        ("2026-12-29", "2026-12-28T16:00:00", "unknown", None),  # future
        (None, "2026-12-28T16:00:00", "unknown", None),
    ],
)
def test_daily_bar_freshness_follows_sessions(bar, now, state, behind) -> None:
    verdict = mp.daily_bar_freshness(bar, _utc(now))
    assert verdict["state"] == state
    assert verdict["sessions_behind"] == behind


def test_nyse_calendar_matches_known_closures() -> None:
    from core.trading_os.data_watch import US_MARKET_HOLIDAYS

    ours = set().union(*(mp.nyse_holidays(y) for y in (2025, 2026, 2027)))
    assert ours == set(US_MARKET_HOLIDAYS)
    assert mp.is_session(date(2027, 12, 31))


def test_quote_live_requires_recent_in_session_print() -> None:
    now = _utc("2026-12-28T16:00:00")
    assert mp.quote_freshness(now - timedelta(seconds=30), now)["live"] is True
    old = mp.quote_freshness(now - timedelta(hours=2), now)
    assert old["state"] == "stale" and old["live"] is False
    weekend = _utc("2026-12-20T17:00:00")
    closed = mp.quote_freshness("2026-12-18T21:00:00Z", weekend)
    assert closed["state"] == "fresh" and closed["live"] is False
    assert mp.quote_freshness("2026-12-17T21:00:00Z", weekend)["state"] == "stale"
    assert mp.quote_freshness(None, now)["state"] == "unknown"


def test_regime_cutoff_is_separate_from_scan_and_retrieval() -> None:
    now = _utc("2026-12-28T16:00:00")
    diag = {
        "regime_bullish": True,
        "spy_price": 500.0,
        "regime_history_provider": "schwab",
        "regime_market_cutoff": "2026-12-22",
        "spy_retrieved_at": "2026-12-28T15:58:00Z",
        "regime_calculated_at": "2026-12-28T15:58:05Z",
    }
    out = cockpit_service.build_market(diag, as_of="2026-12-28T15:59:00Z", requested_at="2026-12-28T15:59:59Z", now=now)
    timeline = out["timeline"]
    clocks = timeline["clocks"]
    assert timeline["regime_cutoff"]["session"] == "2026-12-22"
    assert timeline["regime_cutoff"]["origin"] == "diagnostics"
    assert clocks["market_observed_at"] == "2026-12-22T21:00:00+00:00"
    assert clocks["last_completed_bar"] == "2026-12-22"
    assert clocks["provider_retrieved_at"] == "2026-12-28T15:58:00+00:00"
    assert clocks["calculated_at"] == "2026-12-28T15:58:05+00:00"
    assert clocks["scan_completed_at"] == "2026-12-28T15:59:00+00:00"
    assert clocks["snapshot_generated_at"] == now.isoformat()
    assert clocks["requested_at"] == "2026-12-28T15:59:59+00:00"
    assert timeline["state"] == "stale"
    assert timeline["live"] is False
    assert timeline["observations"]["scan"]["state"] == "fresh"
    assert timeline["observations"]["spy_price"]["source_at"] == "2026-12-22"
    assert timeline["observations"]["regime_v2"]["state"] == "unknown"
    assert out["provenance"]["is_stale"] is True
    assert out["provenance"]["kind"] == "computed"


def test_unrecorded_cutoff_is_unknown_even_with_a_fresh_scan() -> None:
    now = _utc("2026-12-28T16:00:00")
    diag = {
        "regime_bullish": True,
        "spy_price": 500.0,
        "session_data_health": {
            "data_quality": "ok",
            "assessed_at": "2026-12-28T15:50:00Z",
            "details": {"bar_last_date": "2026-12-28"},
        },
    }
    out = cockpit_service.build_market(diag, as_of="2026-12-28T15:59:00Z", now=now)
    timeline = out["timeline"]
    assert timeline["state"] == "unknown"
    assert timeline["regime_cutoff"]["session"] is None
    assert timeline["clocks"]["market_observed_at"] is None
    assert timeline["clocks"]["requested_at"] is None
    assert timeline["observations"]["session_health_spy"]["source_at"] == "2026-12-28"
    assert out["provenance"]["as_of"] is None
    assert out["provenance"]["is_stale"] is True


def test_cutoff_from_the_frame_actually_used_marks_partial_session() -> None:
    frame = pd.DataFrame({"close": [1.0, 2.0]}, index=pd.DatetimeIndex(["2026-12-24", "2026-12-28"]))
    now = _utc("2026-12-28T16:00:00")
    out = cockpit_service.build_market({"regime_bullish": True}, spy_bars=frame, as_of=now.isoformat(), now=now)
    cutoff = out["timeline"]["regime_cutoff"]
    assert cutoff["origin"] == "provider_frame"
    assert cutoff["session"] == "2026-12-28"
    assert cutoff["bar_complete"] is False
    assert cutoff["last_completed_bar"] == "2026-12-24"
    assert cutoff["market_observed_at"] is None
    assert out["timeline"]["state"] == "fresh"
    assert "2026-12-28 covers" not in out["timeline"]["reason"]
    assert out["timeline"]["reason"].startswith("Partial session bar 2026-12-28.")
    assert "2026-12-24 covers the latest completed session" in out["timeline"]["reason"]


def test_partial_session_bar_uses_last_completed_bar() -> None:
    now = _utc("2026-12-28T16:00:00")
    fresh = mp.bar_observation("regime", "2026-12-28", now, source="schwab", captured_at="2026-12-28T15:00:00Z")
    assert fresh["cutoff"]["bar_complete"] is False
    assert fresh["cutoff"]["last_completed_bar"] == "2026-12-24"
    assert fresh["state"] == "fresh"
    assert fresh["reason"].startswith("Partial session bar 2026-12-28.")
    assert "2026-12-28 covers" not in fresh["reason"]

    behind = mp.bar_observation("regime", "2026-12-28", now, source="schwab", previous_bar="2026-12-23")
    assert behind["cutoff"]["last_completed_bar"] == "2026-12-23"
    assert behind["state"] == "stale"
    assert behind["sessions_behind"] == 1


def test_hmm_cutoff_is_reported_on_its_own() -> None:
    now = _utc("2026-12-28T16:00:00")
    out = cockpit_service.build_market(
        {"regime_bullish": True}, hmm_regime={"status": "ok", "as_of": "2026-12-24"}, now=now
    )
    hmm = out["timeline"]["observations"]["hmm_regime"]
    assert hmm["source_at"] == "2026-12-24" and hmm["state"] == "fresh"
    assert out["timeline"]["state"] == "unknown"


def test_normalize_does_not_claim_live() -> None:
    snap = mp.MarketContextProvider.normalize(regime_ctx={"bullish": True})
    assert snap.provenance.kind == "computed"
    assert snap.provenance.as_of is None


def test_other_lanes_do_not_invent_observation_times() -> None:
    account = {"accounts": [{"securitiesAccount": {"currentBalances": {"liquidationValue": 1000.0}}}]}
    portfolio = cockpit_service.build_portfolio(account)
    assert portfolio["provenance"]["as_of"] is None
    assert portfolio["provenance"]["kind"] != "live"
    assert portfolio["timeline"]["state"] == "unknown"

    blotter = cockpit_service.build_blotter(
        [{"id": 1, "ticker": "AAPL", "status": "pending", "created_at": "2026-12-28T15:00:00"}]
    )
    assert blotter[0]["timeline"]["observations"]["order_record"]["source_at"] == "2026-12-28T15:00:00+00:00"
    assert blotter[0]["provenance"]["kind"] == "cached"

    cards = cockpit_service.build_opportunities([{"ticker": "AAPL", "price": 10.0, "data_provider": "schwab"}])
    assert cards[0]["provenance"]["kind"] != "live"
    assert cards[0]["timeline"]["state"] == "unknown"

    preview = cockpit_service.build_order_intent_preview(ticker="AAPL", qty=1, price=10.0)
    assert preview["provenance"]["as_of"] is None
    assert preview["timeline"]["clocks"]["calculated_at"]

    stamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    chain = {"callExpDateMap": {"2027-01-15:18": {"100.0": [{"quoteTimeInLong": stamp}]}}}
    options = cockpit_service.build_symbol_options(chain)
    assert options["timeline"]["clocks"]["market_observed_at"]


def test_os_provenance_records_content_hash(tmp_path: Path) -> None:
    from webapp.runtime_identity import runtime_identity

    payload = os_provenance.build_provenance(data_start="2020-01-01", data_end="2021-01-01", source="test")
    identity = runtime_identity()
    assert payload["code_version"]
    assert payload["code_content_hash"] == identity.backend_tree
    assert payload["source_identity"] == identity.source_identity

    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "a.py").write_text("x = 1\n", encoding="utf-8")
    first = os_provenance.code_identity(tmp_path)["code_content_hash"]
    (tmp_path / "core" / "a.py").write_text("x = 2\n", encoding="utf-8")
    assert os_provenance.code_identity(tmp_path)["code_content_hash"] != first


def test_os_provenance_identity_failure_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    import webapp.runtime_identity as ri

    def boom() -> None:
        raise OSError("disk")

    monkeypatch.setattr(ri, "runtime_identity", boom)
    assert os_provenance.code_identity()["code_content_hash"] is None


def test_frontend_calendar_matches_backend() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    assert node is not None
    cases: list[dict[str, Any]] = []
    start = _utc("2026-01-01T03:00:00")
    for step in range(0, 365 * 2, 3):
        now = start + timedelta(hours=12 * step)
        bar = mp.previous_session(now.date())
        cases.append({"now": int(now.timestamp() * 1000), "bar": bar.isoformat()})
    module = (ROOT / "webapp" / "static" / "modules" / "freshness.js").as_uri()
    script = f"""
import * as f from {json.dumps(module)};
const cases = JSON.parse(process.argv[1]);
const years = [2012, 2018, 2021, 2022, 2025, 2026, 2027, 2028, 2030];
console.log(JSON.stringify({{
  holidays: years.map((y) => [...f.nyseHolidays(y)].sort()),
  rows: cases.map((c) => [
    f.lastCompletedSession(c.now),
    f.marketPhase(c.now),
    f.sessionCloseMs(c.bar),
    f.dailyBarFreshness(c.bar, c.now).state,
    f.quoteFreshness(new Date(c.now - 3600e3).toISOString(), c.now).state,
  ]),
}}));
"""
    proc = subprocess.run(
        [node, "--input-type=module", "-e", script, json.dumps(cases)],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    out = json.loads(proc.stdout)
    years = [2012, 2018, 2021, 2022, 2025, 2026, 2027, 2028, 2030]
    assert out["holidays"] == [sorted(d.isoformat() for d in mp.nyse_holidays(y)) for y in years]
    for case, row in zip(cases, out["rows"], strict=True):
        now = datetime.fromtimestamp(case["now"] / 1000, tz=timezone.utc)
        bar = date.fromisoformat(case["bar"])
        assert row == [
            mp.last_completed_session(now).isoformat(),
            mp.market_phase(now),
            int(mp.session_close(bar).timestamp() * 1000),
            mp.daily_bar_freshness(bar, now)["state"],
            mp.quote_freshness(now - timedelta(hours=1), now)["state"],
        ]


def _bars(end: str, n: int = 260, close: float = 500.0) -> pd.DataFrame:
    idx = pd.bdate_range(end=end, periods=n)
    closes = [close * (1 + i / 1000) for i in range(n)]
    return pd.DataFrame(
        {"open": closes, "high": closes, "low": closes, "close": closes, "volume": [1e6] * n}, index=idx
    )


def test_regime_helpers_record_cutoffs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import time

    import market_data
    import sector_strength as ss

    frames = {"SPY": _bars("2026-12-24"), "VIX": _bars("2026-12-23", 20, 15.0), "XLK": _bars("2026-12-22")}

    def history(symbol: str, **_kw: Any) -> pd.DataFrame:
        return frames.get(symbol, _bars("2026-12-24", 30)).copy()

    monkeypatch.setattr(time, "sleep", lambda _s: None)
    monkeypatch.setattr(market_data, "get_daily_history", history)
    monkeypatch.setattr(
        market_data, "get_daily_history_with_meta", lambda s, **kw: (history(s), {"provider": "schwab"})
    )

    bullish, ctx = ss.is_market_regime_bullish(object(), tmp_path)
    assert bullish is True
    assert ctx["regime_market_cutoff"] == "2026-12-24"
    assert ctx["spy_prev_bar_date"] == "2026-12-23"
    assert ctx["spy_retrieved_at"] <= ctx["regime_calculated_at"]

    snap = ss.get_regime_v2_snapshot(object(), tmp_path)
    v2 = snap["context"]
    assert v2["regime_v2_market_cutoff"] == "2026-12-24"
    assert v2["vix_market_cutoff"] == "2026-12-23"
    assert v2["sector_market_cutoff"] == "2026-12-22"
    assert v2["regime_v2_calculated_at"]

    plain = ss.get_winning_sector_etfs(object(), tmp_path)
    with ss.capture_sector_cutoffs() as captured:
        assert ss.get_winning_sector_etfs(object(), tmp_path) == plain
    assert ss.sector_market_cutoff(captured) == "2026-12-22"
    assert ss.sector_market_cutoff({"XLK": "2026-12-22", "XLE": None}) is None
    assert ss._bar_date(pd.DataFrame({"close": [1.0]})) is None


def test_scanner_records_provenance_without_changing_signals(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import sys
    import types

    import sector_strength as ss
    import signal_scanner

    monkeypatch.setitem(sys.modules, "notifier", types.SimpleNamespace(send_alert=lambda *_a, **_k: None))
    monkeypatch.setitem(sys.modules, "schwab_auth", types.SimpleNamespace(DualSchwabAuth=lambda *_a, **_k: object()))
    monkeypatch.setitem(
        sys.modules,
        "data_health",
        types.SimpleNamespace(assess_scan_session_data_health=lambda *_a, **_k: {"data_quality": "ok"}),
    )
    monkeypatch.setattr(signal_scanner, "_record_quality_snapshot", lambda *_a, **_k: None)
    monkeypatch.setattr("core.options_scoring.apply_options_scoring", lambda s, d, skill_dir=None: s)
    monkeypatch.setattr("core.company_name_lookup.attach_company_names", lambda rows, skill_dir=None: None)
    frame = _bars("2026-12-24")
    record = {"on": True}

    def regime(*_a: Any, **_k: Any) -> tuple[bool, dict[str, Any]]:
        ctx: dict[str, Any] = {"spy_price": 500.0, "spy_sma_200": 490.0}
        if record["on"]:
            ctx.update(regime_market_cutoff="2026-12-24", spy_retrieved_at="2026-12-24T22:00:00+00:00")
        return True, ctx

    def sectors(*_a: Any, **_k: Any) -> set[str]:
        if record["on"]:
            ss._note_sector_cutoff("XLK", frame)
        return {"XLK"}

    def regime_v2(*_a: Any, **_k: Any) -> dict[str, Any]:
        ctx = {"regime_v2_market_cutoff": "2026-12-24", "vix_market_cutoff": "2026-12-23"} if record["on"] else {}
        return {"score": 80.0, "bucket": "high", "context": ctx}

    monkeypatch.setattr(ss, "is_market_regime_bullish", regime)
    monkeypatch.setattr(ss, "get_winning_sector_etfs", sectors)
    monkeypatch.setattr(ss, "get_regime_v2_snapshot", regime_v2)
    monkeypatch.setattr(ss, "get_unresolved_sector_symbols", lambda **_k: [])
    monkeypatch.setattr(ss, "get_ticker_sector_etf", lambda *_a, **_k: "XLK")
    monkeypatch.setattr(
        signal_scanner,
        "_scan_stage_a_one",
        lambda ticker, *_a, **_k: {
            "ok": True,
            "candidate": {
                "ticker": ticker,
                "df": frame,
                "stage_a_score": 80.0,
                "entry_family": "stage2",
                "sector_etf": "XLK",
                "executable": True,
                "data_provider_primary": True,
                "price": 100.0,
            },
        },
    )
    monkeypatch.setattr(
        signal_scanner,
        "_scan_stage_b_enrich",
        lambda c, *_a, **_k: {
            "ok": True,
            "signal": {"ticker": c["ticker"], "price": 100.0, "signal_score": 80.0, "entry_family": "stage2"},
            "diag": {},
        },
    )
    quiet = {
        key: "off"
        for key in (
            "EVENT_RISK_MODE",
            "RANK_FILTER_V2_MODE",
            "QUALITY_GATES_MODE",
            "CONFLUENCE_GATE_MODE",
            "CORRELATION_GUARD_MODE",
            "SIGNAL_EDGE_SHADOW_MODE",
            "NEUTRAL_RANK_MODE",
            "EXTENSION_SORT_MODE",
            "PEAD_EXTENSION_DROP_MODE",
            "HISTORICAL_RANK_MODE",
            "ANALOG_OVERLAY_MODE",
            "CONFIDENCE_RANK_MODE",
            "OPTIONS_SCORING_MODE",
            "PROB_RANK_MODE",
            "SELF_STUDY_MODE",
            "PRED_MARKET_MODE",
            "META_POLICY_MODE",
            "UNCERTAINTY_MODE",
            "DEBATE_GRADE_MODE",
            "DEBATE_COMMITTEE_MODE",
            "PTS_52W_CAP_MODE",
            "EARLY_STOP_GATE_MODE",
            "REGIME_V2_MODE",
        )
    }

    def run(name: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        root = tmp_path / name
        root.mkdir()
        return signal_scanner.scan_for_signals_detailed(skill_dir=root, env_overrides=quiet, watchlist_override=["AAA"])

    signals, diag = run("on")
    assert diag["regime_market_cutoff"] == "2026-12-24"
    assert diag["spy_retrieved_at"] == "2026-12-24T22:00:00+00:00"
    assert diag["regime_v2_market_cutoff"] == "2026-12-24"
    assert diag["vix_market_cutoff"] == "2026-12-23"
    assert diag["sector_market_cutoff"] == "2026-12-24"
    assert signals and signals[0]["bar_date"] == "2026-12-24"

    record["on"] = False
    plain, plain_diag = run("off")
    assert "regime_market_cutoff" not in plain_diag and "sector_market_cutoff" not in plain_diag
    assert json.dumps(signals, sort_keys=True, default=str) == json.dumps(plain, sort_keys=True, default=str)

    market = cockpit_service.build_market(diag, as_of="2026-12-24T22:05:00Z", now=_utc("2026-12-26T17:00:00"))
    assert market["timeline"]["regime_cutoff"]["session"] == "2026-12-24"
    assert market["timeline"]["state"] == "fresh"


def test_dashboard_routes_pass_provenance(monkeypatch: pytest.MonkeyPatch) -> None:
    import core.hmm_regime as hmm
    from webapp import main

    monkeypatch.setattr(hmm, "load_spy_hmm_view", lambda *_a, **_k: None)
    monkeypatch.setattr(main, "_load_state", lambda *_a, **_k: {"at": "2026-12-28T15:00:00Z"})
    monkeypatch.setattr(
        main,
        "_scan_snapshot",
        lambda: {
            "diagnostics": {"regime_bullish": True, "regime_market_cutoff": "2026-12-24"},
            "signals": [{"ticker": "AAPL", "price": 10.0, "bar_date": "2026-12-24"}],
            "finished_at": "2026-12-28T15:00:00Z",
        },
    )
    market = main.cockpit_market(db=None).data
    assert market["timeline"]["clocks"]["requested_at"]
    assert market["timeline"]["regime_cutoff"]["session"] == "2026-12-24"

    card = main.cockpit_opportunities().data["opportunities"][0]
    assert card["timeline"]["clocks"]["scan_completed_at"] == "2026-12-28T15:00:00+00:00"
    assert card["timeline"]["clocks"]["requested_at"]

    monkeypatch.setattr(main, "get_shared_auth", lambda: object())
    monkeypatch.setattr(main, "get_account_status", lambda **_k: {"accounts": []})
    monkeypatch.setattr(main, "_cockpit_sector_lookup", lambda: None)
    monkeypatch.setattr(main, "_cockpit_stop_lookup", lambda: None)
    portfolio = main.cockpit_portfolio().data["timeline"]["clocks"]
    assert portfolio["provider_retrieved_at"] >= portfolio["requested_at"]
    assert portfolio["market_observed_at"] is None

    stamp = int(_utc("2026-12-18T20:00:00").timestamp() * 1000)
    quote = {"quote": {"bidPrice": 9.99, "askPrice": 10.01, "quoteTimeInLong": stamp}}
    monkeypatch.setattr(main, "get_current_quote", lambda *_a, **_k: quote)
    payload = main.CreatePendingTrade(ticker="AAPL", qty=1, price=10.0, signal={"ticker": "AAPL", "price": 10.0})
    preview = main.cockpit_order_intent_preview(payload).data
    clocks = preview["timeline"]["clocks"]
    assert clocks["market_observed_at"] == "2026-12-18T20:00:00+00:00"
    assert clocks["provider_retrieved_at"] and clocks["requested_at"]
    assert preview["pre_trade"]["quote_fresh"] is None
