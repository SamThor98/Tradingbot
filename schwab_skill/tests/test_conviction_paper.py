"""Paper conviction book: labeled charts, a hold plan, and Discord that stays off.

The price fixture is Sam's own daily bars around the dated entries he confirmed.
It is a fit check, not a backtest and not a profit claim.
"""

from __future__ import annotations

import gzip
import json
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import config
from core.conviction_paper import (
    ARCHETYPE_BREAKOUT,
    ARCHETYPE_PULLBACK,
    ARCHETYPE_RUNNING,
    ARCHETYPE_TURN,
    HOLD_PLAN,
    PAPER_CAVEAT,
    apply_daily_pass,
    assess_position,
    build_embed,
    deliver_conviction_paper_alerts,
    evaluate_symbol,
    format_mobile_text,
    load_max_pain_overrides,
    load_stories,
    max_pain_pct_for,
    paper_cut_price,
    select_handful,
)
from core.paper_display import paper_display_shares

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "conviction_paper_fit.json.gz"
NY = ZoneInfo("America/New_York")

# archetype, paper_entry, reject_reason
FIT = {
    ("ATEX", "2026-04-17"): (ARCHETYPE_BREAKOUT, True, None),
    ("PL", "2025-11-24"): (ARCHETYPE_PULLBACK, True, None),
    ("DFTX", "2025-10-20"): (ARCHETYPE_RUNNING, False, None),
    ("LQDA", "2025-06-24"): (ARCHETYPE_PULLBACK, True, None),
    ("TSSI", "2025-05-13"): (ARCHETYPE_TURN, True, None),
    ("PL", "2026-07-06"): (None, False, "parabolic_breakdown"),
    ("PAY", "2025-06-10"): (None, False, "no_archetype"),
    ("PDEX", "2025-07-29"): (None, False, "illiquid"),
    ("RKT", "2025-09-23"): (None, False, "no_archetype"),
    ("INVZ", "2025-10-06"): (None, False, "below_price_floor"),
    ("ASYS", "2026-06-15"): (None, False, "no_archetype"),
    ("RRX", "2026-07-13"): (None, False, "no_archetype"),
}


def _fit_bars() -> dict[str, pd.DataFrame]:
    with gzip.open(FIXTURE, "rt") as handle:
        raw = json.load(handle)
    frames: dict[str, pd.DataFrame] = {}
    for symbol, rows in raw.items():
        frame = pd.DataFrame(rows)
        frame["date"] = pd.to_datetime(frame["date"])
        frames[symbol] = frame.set_index("date")
    return frames


def _climb(start: float, end: float, count: int) -> list[float]:
    if count == 1:
        return [end]
    step = (end - start) / (count - 1)
    return [start + step * i for i in range(count)]


def _frame(closes: list[float], start: str = "2024-01-02") -> pd.DataFrame:
    index = pd.bdate_range(start, periods=len(closes))
    close = pd.Series(closes, index=index, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 1_000_000.0,
        },
        index=index,
    )


def test_flag_defaults_off_and_bear_regime_default_unchanged(tmp_path, monkeypatch):
    for key in [k for k in os.environ if k.startswith("CONVICTION_PAPER_")]:
        monkeypatch.delenv(key, raising=False)
    for key in ("CONVICTION_PAPER_ALERTS_ENABLED", "SCAN_ALLOW_BEAR_REGIME", "SEC_USER_AGENT", "EDGAR_USER_AGENT"):
        monkeypatch.delenv(key, raising=False)
    config.clear_env_cache()
    assert config.get_conviction_paper_alerts_enabled(tmp_path) is False
    assert config.get_conviction_paper_max_names(tmp_path) == 5
    assert config.get_conviction_paper_min_avg_dollar_volume(tmp_path) == 5_000_000.0
    assert config.get_conviction_paper_max_history_fetch(tmp_path) == 1500
    assert config.get_conviction_paper_max_pain_breakout(tmp_path) == 12.0
    assert config.get_conviction_paper_max_pain_pullback(tmp_path) == 15.0
    assert config.get_conviction_paper_max_pain_turn(tmp_path) == 15.0
    assert config.get_conviction_paper_max_pain_running(tmp_path) == 20.0
    assert config.get_conviction_paper_min_price(tmp_path) == 3.0
    assert config.get_sec_user_agent(tmp_path) == ""
    assert config.get_scan_allow_bear_regime(tmp_path) is False


def test_disabled_pass_does_not_fetch_or_send(tmp_path, monkeypatch):
    monkeypatch.delenv("CONVICTION_PAPER_ALERTS_ENABLED", raising=False)
    config.clear_env_cache()

    def _boom(*_args, **_kwargs):
        raise AssertionError("price fetch or Discord send ran while the flag is off")

    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        fetch_bars=_boom,
        send_embed=_boom,
        universe=["ATEX"],
    )
    assert result["enabled"] is False
    assert result["sent"] is False
    assert not (tmp_path / ".conviction_paper_book.json").exists()


def test_flag_off_does_not_load_the_watchlist(tmp_path, monkeypatch):
    monkeypatch.delenv("CONVICTION_PAPER_ALERTS_ENABLED", raising=False)
    config.clear_env_cache()

    def _boom(*_args, **_kwargs):
        raise AssertionError("watchlist, price fetch, or Discord ran while the flag is off")

    monkeypatch.setattr("watchlist_loader.load_full_watchlist", _boom)
    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        fetch_bars=_boom,
        send_embed=_boom,
        universe=[],
    )
    assert result["enabled"] is False
    assert result["sent"] is False
    assert not (tmp_path / ".conviction_paper_book.json").exists()


def test_empty_explicit_list_uses_the_scan_watchlist(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    config.clear_env_cache()
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        universe=[],
        scan_universe=["AAA", "BBB"],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert result["enabled"] is True
    assert result["reason"] != "scan watchlist empty"
    assert seen == ["AAA", "BBB"]
    assert result["diagnostics"]["universe_size"] == 2
    assert result["diagnostics"]["network_fetches"] == 2
    assert result["diagnostics"]["considered"] == 2


def test_explicit_tickers_override_the_watchlist(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    config.clear_env_cache()
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        universe=["ZZZ"],
        scan_universe=["AAA", "BBB"],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert seen == ["ZZZ"]


def test_price_cache_is_used_instead_of_a_network_fetch(tmp_path, monkeypatch):
    cache = tmp_path / "prices"
    cache.mkdir()
    pd.DataFrame(
        {
            "date": ["2024-01-02", "2024-01-03"],
            "open": [10.0, 10.5],
            "high": [11.0, 11.0],
            "low": [9.5, 10.0],
            "close": [10.5, 10.8],
            "volume": [1_000_000, 1_000_000],
        }
    ).to_csv(cache / "AAA.csv", index=False)
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))
    config.clear_env_cache()

    def _fetch(_symbol: str, _moment: datetime) -> pd.DataFrame:
        raise AssertionError("network history fetch ran even though bars were on disk")

    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        universe=[],
        scan_universe=["AAA"],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert result["diagnostics"]["cache_hits"] == 1
    assert result["diagnostics"]["network_fetches"] == 0
    assert result["diagnostics"]["considered"] == 1


def test_network_fetch_stops_at_the_hard_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("CONVICTION_PAPER_MAX_HISTORY_FETCH", "1")
    config.clear_env_cache()
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        universe=[],
        scan_universe=["AAA", "BBB", "CCC"],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert seen == ["AAA"]
    assert result["diagnostics"]["network_fetches"] == 1
    assert result["diagnostics"]["skipped_over_fetch_cap"] == 2
    assert result["diagnostics"]["universe_size"] == 3


def test_fit_check_on_sams_dated_entries():
    bars = _fit_bars()
    for (symbol, day), (archetype, paper_entry, reason) in FIT.items():
        read = evaluate_symbol(symbol, bars[symbol], day)
        assert read["archetype"] == archetype, (symbol, day, read["chart_line"], read["metrics"])
        assert read["paper_entry"] is paper_entry
        assert read["reject_reason"] == reason
        assert read["side"] == "long"
        assert read["story"] == "Sam to confirm"
        assert read["story_explicit"] is False


def test_running_near_highs_needs_an_explicit_story():
    bars = _fit_bars()
    plain = evaluate_symbol("DFTX", bars["DFTX"], "2025-10-20")
    assert plain["archetype"] == ARCHETYPE_RUNNING
    assert plain["paper_entry"] is False
    confirmed = evaluate_symbol(
        "DFTX",
        bars["DFTX"],
        "2025-10-20",
        stories={"DFTX": "clinical biotech Sam already wrote down"},
    )
    assert confirmed["paper_entry"] is True
    assert confirmed["story"] == "clinical biotech Sam already wrote down"
    assert "Sam to confirm" not in confirmed["story"]


def test_alert_text_is_paper_and_states_the_hold_plan():
    bars = _fit_bars()
    read = evaluate_symbol("ATEX", bars["ATEX"], "2026-04-17")
    embed = build_embed([read], [], [])
    text = format_mobile_text(embed)
    assert text.startswith("PAPER · Conviction book")
    assert "PAPER only. Not a live order." in text
    assert "not a proven SPY-beating mechanical system" in text
    assert HOLD_PLAN in text
    assert PAPER_CAVEAT in text
    assert "ATEX · PAPER entry" in text
    assert "breakout at highs" in text
    assert "Story: Sam to confirm" in text
    assert "Max pain 12% · paper cut below 37.13" in text
    assert "Paper display only" in text
    assert "Not a size sent anywhere" in text
    pain = max_pain_pct_for("ATEX", read["archetype"])
    stop = paper_cut_price(float(read["close"]), pain)
    shares = paper_display_shares(float(read["close"]), stop, 1000)
    assert shares is not None
    assert f"Paper display only: {shares} shares" in text
    assert "A smaller dip is not a cut" in text
    assert "live order" in text
    story = evaluate_symbol("DFTX", bars["DFTX"], "2025-10-20")
    story_text = format_mobile_text(build_embed([], [story], []))
    assert "DFTX · chart only" in story_text
    assert "Not a paper entry until that story is explicit" in story_text
    assert "Sam to confirm" in story_text
    assert "Max pain 20% · paper cut below 10.53" in story_text
    assert "Paper display only" not in story_text


def test_handful_is_round_robin_not_one_score():
    reads = []
    for i in range(4):
        reads.append(
            {
                "symbol": f"B{i}",
                "archetype": ARCHETYPE_BREAKOUT,
                "reject_reason": None,
                "avg_dollar_volume": 10_000_000 + i,
                "paper_entry": True,
            }
        )
    reads.append(
        {
            "symbol": "PULL",
            "archetype": ARCHETYPE_PULLBACK,
            "reject_reason": None,
            "avg_dollar_volume": 1.0,
            "paper_entry": True,
        }
    )
    selected = [item["symbol"] for item in select_handful(reads, max_names=3)]
    assert selected[0] == "B3"
    assert "PULL" in selected
    assert len(selected) == 3


def _paper(symbol: str, frame: pd.DataFrame, pain: float, archetype: str = ARCHETYPE_BREAKOUT) -> dict:
    entry_at = frame.index[219]
    return assess_position(
        {
            "symbol": symbol,
            "archetype": archetype,
            "entry_date": entry_at.date().isoformat(),
            "entry_price": 100.0,
            "max_pain_pct": pain,
            "status": "open",
            "suggestion": "hold",
            "suggested_adds": [],
        },
        frame,
        frame.index[-1],
    )


def test_max_pain_cuts_only_when_the_close_is_through_it():
    climb = _climb(40, 100, 220)
    # 10% under a 12% max-pain line is a sit, including while still above the 200-day.
    sat = _paper("ATEX", _frame(climb + [90] * 6), 12)
    assert sat["cut_price"] == 88.0
    assert sat["suggestion"] == "sit"
    assert sat["suggestion"] != "paper_cut"
    assert "not a paper cut" in sat["note"]
    # The printed cut price is the line. Equal to it is not through it.
    at_line = _paper("ATEX", _frame(climb + [88] * 6), 12)
    assert at_line["suggestion"] == "sit"
    through = _paper("ATEX", _frame(climb + [87.99] * 6), 12)
    assert through["suggestion"] == "paper_cut"
    assert through["status"] == "failing"
    assert through["closed_date"]

    working = _frame(climb + [112.0] * 12)
    working_pos = {
        "symbol": "WORK",
        "entry_date": working.index[219].date().isoformat(),
        "entry_price": 100.0,
        "status": "open",
        "suggestion": "hold",
        "suggested_adds": [],
    }
    added = assess_position(working_pos, working, working.index[-1])
    assert added["suggestion"] == "consider_add"
    assert added["status"] == "working"


def test_long_hold_that_never_worked_is_a_paper_cut():
    flat = _frame(_climb(40, 100, 220) + [95.0] * 50)
    position = {
        "symbol": "STALE",
        "entry_date": flat.index[219].date().isoformat(),
        "entry_price": 100.0,
        "status": "open",
        "suggestion": "hold",
        "suggested_adds": [],
    }
    stale = assess_position(position, flat, flat.index[-1])
    assert stale["days_held"] >= 60
    assert stale["status"] == "never_worked"
    assert stale["suggestion"] == "paper_cut"


def test_enabled_pass_sends_one_paper_alert_and_does_not_repeat_it(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    config.clear_env_cache()
    bars = _fit_bars()["ATEX"]
    sent: list[dict] = []

    def _send(embed: dict) -> bool:
        sent.append(embed)
        return True

    moment = datetime(2026, 4, 17, 16, 25, tzinfo=NY)
    first = deliver_conviction_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol={"ATEX": bars},
        send_embed=_send,
    )
    assert first["enabled"] is True
    assert first["sent"] is True
    assert first["paper_entries"] == 1
    text = first["mobile_text"]
    assert "PAPER" in text
    assert "Not a live order" in text
    assert "Sam to confirm" in text
    book = json.loads((tmp_path / ".conviction_paper_book.json").read_text())
    assert book["positions"][0]["symbol"] == "ATEX"
    assert book["positions"][0]["entry_alerted"] is True
    assert book["positions"][0]["side"] == "long"

    second = deliver_conviction_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol={"ATEX": bars},
        send_embed=_send,
    )
    assert second["sent"] is False
    assert len(sent) == 1


def test_failed_discord_send_does_not_consume_the_alert(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    config.clear_env_cache()
    bars = _fit_bars()["ATEX"]
    moment = datetime(2026, 4, 17, 16, 25, tzinfo=NY)
    missed = deliver_conviction_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol={"ATEX": bars},
        send_embed=lambda _embed: False,
    )
    assert missed["sent"] is False
    book = json.loads((tmp_path / ".conviction_paper_book.json").read_text())
    assert book["positions"] == []
    sent: list[dict] = []
    retried = deliver_conviction_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol={"ATEX": bars},
        send_embed=lambda embed: sent.append(embed) or True,
    )
    assert retried["sent"] is True
    assert len(sent) == 1


def test_paper_cut_cooldown_blocks_an_immediate_rebuy(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    config.clear_env_cache()
    bars = _fit_bars()["ATEX"]
    book_file = tmp_path / ".conviction_paper_book.json"
    book_file.write_text(
        json.dumps(
            {
                "version": 1,
                "positions": [
                    {
                        "symbol": "ATEX",
                        "side": "long",
                        "closed_date": "2026-04-10",
                        "suggestion": "paper_cut",
                        "entry_date": "2026-03-01",
                        "entry_price": 40.0,
                        "status": "failing",
                    }
                ],
                "alerted": [],
            }
        )
    )
    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=NY),
        bars_by_symbol={"ATEX": bars},
        send_embed=lambda _embed: True,
    )
    assert result["paper_entries"] == 0
    assert result["sent"] is False


def test_module_does_not_touch_orders_or_llm_settings():
    source = Path(__file__).resolve().parents[1].joinpath("core", "conviction_paper.py").read_text()
    for banned in (
        "place_order",
        "submit_order",
        "execution_service",
        "LLM_MODEL_NAME",
        "LLM_BASE_URL",
        "SCAN_ALLOW_BEAR_REGIME",
    ):
        assert banned not in source
    main = Path(__file__).resolve().parents[1].joinpath("main.py").read_text()
    assert "get_scan_allow_bear_regime" not in main
    assert "deliver_conviction_paper_alerts" in main


def test_apply_pass_records_a_suggested_add_without_ordering():
    climb = _climb(40, 100, 220)
    frame = _frame(climb + [112.0] * 12)
    entry_at = frame.index[219]
    book = {
        "version": 1,
        "positions": [
            {
                "symbol": "WORK",
                "side": "long",
                "archetype": ARCHETYPE_BREAKOUT,
                "entry_date": entry_at.date().isoformat(),
                "entry_price": 100.0,
                "story": "Sam to confirm",
                "status": "open",
                "suggestion": "hold",
                "suggested_adds": [],
                "closed_date": None,
            }
        ],
        "alerted": [],
    }
    result = apply_daily_pass(book, {"WORK": frame}, asof=frame.index[-1])
    pos = result["book"]["positions"][0]
    assert pos["suggestion"] == "consider_add"
    assert pos["suggested_adds"]
    assert pos["suggested_adds"][0]["kind"] == "consider_add"
    assert result["position_updates"] == ["WORK"]
    text = result["mobile_text"]
    assert "Not an order" in text
    assert "consider a paper add" in text.lower() or "Consider a paper add" in text
    assert "Max pain 12% · paper cut below 88.00" in text


def test_max_pain_config_clamps_and_story_file_can_override(tmp_path, monkeypatch):
    monkeypatch.setenv("CONVICTION_PAPER_MAX_PAIN_BREAKOUT", "30")
    monkeypatch.setenv("CONVICTION_PAPER_MAX_PAIN_PULLBACK", "5")
    config.clear_env_cache()
    assert config.get_conviction_paper_max_pain_breakout(tmp_path) == 20.0
    assert config.get_conviction_paper_max_pain_pullback(tmp_path) == 10.0
    (tmp_path / "conviction_paper_stories.json").write_text(
        json.dumps(
            {
                "ATEX": "900 MHz spectrum",
                "DFTX": {"story": "clinical biotech", "max_pain_pct": 18},
                "PL": {"max_pain_pct": 25},
            }
        )
    )
    stories = load_stories(tmp_path)
    assert stories["ATEX"] == "900 MHz spectrum"
    assert stories["DFTX"] == "clinical biotech"
    assert "PL" not in stories
    overrides = load_max_pain_overrides(tmp_path)
    defaults = {
        ARCHETYPE_BREAKOUT: config.get_conviction_paper_max_pain_breakout(tmp_path),
        ARCHETYPE_PULLBACK: config.get_conviction_paper_max_pain_pullback(tmp_path),
        ARCHETYPE_RUNNING: 20.0,
    }
    assert max_pain_pct_for("DFTX", ARCHETYPE_RUNNING, overrides, defaults) == 18.0
    assert max_pain_pct_for("PL", ARCHETYPE_PULLBACK, overrides, defaults) == 20.0
    assert max_pain_pct_for("ATEX", ARCHETYPE_BREAKOUT, overrides, defaults) == 20.0


def _first_through(rows: list[dict], entry: float, pain: float) -> str | None:
    cut = paper_cut_price(entry, pain)
    for row in rows:
        if float(row["close"]) < cut:
            return str(row["date"])
    return None


def test_max_pain_paths_on_the_dated_first_buys():
    """What the new defaults do to these first-buy closes. Not an edge claim.

    Paths are the uploaded daily closes, stored in the fixture. Entry labels
    are unchanged: DFTX is chart-only until a story exists, and PAY, RKT, and
    NBIS are not paper entries.
    """
    payload = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "conviction_paper_max_pain_paths.json").read_text()
    )
    # Running-near-highs default is 20%. DFTX's low close was 10.68, not through 10.53.
    assert _first_through(payload["DFTX"]["closes"], payload["DFTX"]["entry_close"], 20) is None
    # Pullback default is 15%. LQDA's low close was 12.00, not through 11.71.
    assert _first_through(payload["LQDA"]["closes"], payload["LQDA"]["entry_close"], 15) is None
    # NBIS is not classified (not enough history). A 15% line is not crossed; 12% is.
    assert _first_through(payload["NBIS"]["closes"], payload["NBIS"]["entry_close"], 15) is None
    assert _first_through(payload["NBIS"]["closes"], payload["NBIS"]["entry_close"], 12) == "2025-07-11"
    # PAY and RKT are not paper entries. From the first close, 10% is not hit in the first few days.
    assert _first_through(payload["PAY"]["closes"], payload["PAY"]["entry_close"], 10) == "2025-07-02"
    assert _first_through(payload["RKT"]["closes"], payload["RKT"]["entry_close"], 10) == "2025-10-06"
    assert _first_through(payload["RKT"]["closes"], payload["RKT"]["entry_close"], 20) == "2025-11-06"


def test_price_floor_rejects_invz_close_under_three():
    bars = _fit_bars()
    read = evaluate_symbol("INVZ", bars["INVZ"], "2025-10-06")
    assert read["close"] is not None and float(read["close"]) < 3
    assert read["reject_reason"] == "below_price_floor"
    assert read["paper_entry"] is False


def test_fact_block_uses_only_fixture_payloads_and_labels_sources():
    from core.conviction_paper_facts import build_fact_lines

    payload = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "conviction_paper_facts_atex.json").read_text()
    )
    bars = _fit_bars()["ATEX"]
    built = build_fact_lines(
        symbol="ATEX",
        close=42.19,
        as_of="2026-04-17",
        bars=bars,
        companyfacts=payload["companyfacts"],
        submissions=payload["submissions"],
        finra=payload["finra"],
        nasdaq=payload["nasdaq"],
    )
    block = built["fact_block"]
    assert block.splitlines()[0] == "**ATEX** · Fixture Anterix · Radiotelephone Communications"
    assert "Revenue −18% y/y" in block
    assert "Cash $50M" in block
    assert "op cash flow −$12M/yr" in block
    assert "runway ~50 months" in block
    assert "shares +5.6% (1y)" in block
    assert "S-3 filed 2026-01-15" in block
    assert "Short interest 5.0% of shares" in block
    assert "52w high" in block
    assert "as of" not in block
    assert block.splitlines()[-1].startswith("_") and "SEC filings" in block.splitlines()[-1]
    assert "Days to next earnings: 25 · Nasdaq earnings date · as of 2026-04-17" in built["earnings_line"]
    assert "Reply ✅ story holds · ❌ pass · ✏️ one-line story" in block
    read = evaluate_symbol("ATEX", bars, "2026-04-17")
    read["fact_block"] = block
    read["earnings_line"] = built["earnings_line"]
    text = format_mobile_text(build_embed([read], [], []))
    assert "PAPER only. Not a live order." in text
    assert "Max pain 12% · paper cut below 37.13" in text
    assert "Days to next earnings: 25" in text
    assert "ATEX · facts" in text
    assert "Reply ✅ story holds" in text
    artifact = Path("/opt/cursor/artifacts")
    if artifact.is_dir():
        (artifact / "conviction_paper_alert_atex.txt").write_text(text + "\n")


def test_sec_lines_are_omitted_without_a_real_user_agent(tmp_path, monkeypatch):
    from core.conviction_paper_facts import network_fact_lookup

    monkeypatch.setattr("config.get_sec_user_agent", lambda _skill=None: "")

    def _boom(*_args, **_kwargs):
        raise AssertionError("network fetch ran")

    monkeypatch.setattr("core.conviction_paper_facts._http_json", _boom)
    monkeypatch.setattr("core.conviction_paper_facts._nasdaq_profile", lambda _symbol: None)
    monkeypatch.setattr("core.conviction_paper_facts._finra_short_interest", lambda _symbol: None)
    built = network_fact_lookup(tmp_path, "ATEX", None, "2026-04-17", 42.19)
    assert "SEC companyfacts" not in built["fact_block"]
    assert "Reply ✅ story holds" in built["fact_block"]


def test_fact_cache_skips_a_second_load(tmp_path):
    from core.conviction_paper_facts import load_source

    calls = {"n": 0}

    def _load():
        calls["n"] += 1
        return {"ok": True}

    assert load_source(tmp_path, "demo", _load, now=1000.0, ttl_hours=12) == {"ok": True}
    assert load_source(tmp_path, "demo", _load, now=1001.0, ttl_hours=12) == {"ok": True}
    assert calls["n"] == 1


def test_story_reply_unlocks_and_pass_mutes(tmp_path):
    from core.conviction_paper_replies import apply_conviction_feedback, handle_conviction_text

    note = handle_conviction_text(tmp_path, "✏️ ATEX 900 MHz spectrum", today=date(2026, 4, 17))
    assert "900 MHz spectrum" in note
    stories = json.loads((tmp_path / "conviction_paper_stories.json").read_text())
    assert stories["ATEX"]["story"] == "900 MHz spectrum"
    confirmed = evaluate_symbol(
        "DFTX",
        _fit_bars()["DFTX"],
        "2025-10-20",
        stories={"DFTX": stories["ATEX"]["story"]},
    )
    assert confirmed["story_explicit"] is True
    assert confirmed["paper_entry"] is True
    ok = apply_conviction_feedback(tmp_path, "LQDA", "ok", today=date(2026, 4, 17))
    assert "story holds" in ok
    muted = apply_conviction_feedback(tmp_path, "PAY", "pass", today=date(2026, 4, 17), mute_days=30)
    assert "2026-05-17" in muted
    book = {
        "version": 1,
        "positions": [],
        "alerted": [],
        "muted": [{"symbol": "ATEX", "until": "2026-05-17"}],
    }
    bars = _fit_bars()["ATEX"]
    result = apply_daily_pass(book, {"ATEX": bars}, asof="2026-04-17")
    assert result["paper_entries"] == []
    assert result["diagnostics"]["muted"] == 1


def test_reply_parser_and_discord_hook_exist():
    from core.conviction_paper_replies import parse_conviction_feedback, ticker_from_alert_text

    assert parse_conviction_feedback("/story ATEX ok")["action"] == "ok"
    assert parse_conviction_feedback("/story ATEX pass")["action"] == "pass"
    assert parse_conviction_feedback("/story ATEX private wireless")["text"] == "private wireless"
    assert parse_conviction_feedback("✅", "atex")["ticker"] == "ATEX"
    assert parse_conviction_feedback("scan") is None
    assert ticker_from_alert_text("ATEX · PAPER entry") == "ATEX"
    source = Path(__file__).resolve().parents[1].joinpath("discord_confirm.py").read_text(encoding="utf-8")
    assert "on_raw_reaction_add" in source
    assert 'name="story"' in source
    root = Path(__file__).resolve().parents[1]
    facts = root.joinpath("core", "conviction_paper_facts.py").read_text(encoding="utf-8")
    replies = root.joinpath("core", "conviction_paper_replies.py").read_text(encoding="utf-8")
    for blob in (facts, replies):
        for banned in ("LLM_MODEL_NAME", "LLM_BASE_URL", "place_order", "submit_order", "SCAN_ALLOW_BEAR_REGIME"):
            assert banned not in blob


def test_nasdaq_profile_uses_browser_headers_and_assetclass(monkeypatch):
    from core import conviction_paper_facts as facts

    calls: list[tuple[str, dict[str, str], int]] = []

    def _fake_http(url, headers, *, method="GET", body=None, timeout=20, retries=0):
        calls.append((url, dict(headers), retries))
        if url.endswith("/info?assetclass=stocks"):
            return {"data": {"symbol": "SN", "companyName": "SharkNinja, Inc. Ordinary Shares"}}
        if url.endswith("/summary?assetclass=stocks"):
            return {
                "data": {
                    "summaryData": {
                        "MarketCap": {"label": "Market Cap", "value": "35,735,861,211"},
                        "EarningsDate": {"label": "Earnings", "value": "2026-05-07"},
                    }
                }
            }
        raise AssertionError(f"unexpected url {url}")

    monkeypatch.setattr(facts, "_http_json", _fake_http)
    out = facts._nasdaq_profile("sn")
    assert out is not None
    assert out["companyName"] == "SharkNinja, Inc. Ordinary Shares"
    assert out["description"] == "SharkNinja, Inc. Ordinary Shares"
    assert out["market_cap"] == 35735861211.0
    assert out["next_earnings_date"] == "2026-05-07"
    assert [c[0] for c in calls] == [
        "https://api.nasdaq.com/api/quote/SN/info?assetclass=stocks",
        "https://api.nasdaq.com/api/quote/SN/summary?assetclass=stocks",
    ]
    for _url, headers, retries in calls:
        assert "TradingBot" not in headers["User-Agent"]
        assert "Mozilla/5.0" in headers["User-Agent"]
        assert headers["Referer"] == "https://www.nasdaq.com/"
        assert headers["Origin"] == "https://www.nasdaq.com"
        assert headers["Connection"] == "close"
        assert retries == 2


def test_http_json_retries_on_remote_disconnect(monkeypatch):
    from types import SimpleNamespace

    import requests

    from core import conviction_paper_facts as facts

    attempts = {"n": 0}

    def _fake_request(method, url, headers=None, json=None, timeout=None):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise requests.exceptions.ConnectionError(
                "('Connection aborted.', RemoteDisconnected('Remote end closed connection without response'))"
            )
        return SimpleNamespace(status_code=200, json=lambda: {"ok": True})

    monkeypatch.setattr(requests, "request", _fake_request)
    monkeypatch.setattr("time.sleep", lambda _seconds: None)
    out = facts._http_json(
        "https://api.nasdaq.com/api/quote/SN/info?assetclass=stocks",
        {"Accept": "application/json"},
        retries=2,
    )
    assert out == {"ok": True}
    assert attempts["n"] == 3
