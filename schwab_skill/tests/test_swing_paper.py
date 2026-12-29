"""Paper swing book: selection, stops, and exits on recorded bars.

The fixture is constructed. It is a fit check, not a backtest and not a claim
the book beats SPY. No test in this file calls the network.
"""

from __future__ import annotations

import gzip
import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import config
from core.swing_paper import (
    PAPER_CAVEAT,
    apply_weekly_pass,
    build_embed,
    deliver_swing_paper_alerts,
    format_mobile_text,
    rules_as_coded,
    stop_for_base,
    swing_paper_job_due,
    walk_position,
)
from tests.conftest import isolate_repo_dotenv

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "swing_paper_cases.json.gz"
NY = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[2]
SWING_KEYS = (
    "SWING_PAPER_ALERTS_ENABLED",
    "SWING_PAPER_MAX_NAMES",
    "SWING_PAPER_MIN_PRICE",
    "SWING_PAPER_MIN_AVG_DOLLAR_VOLUME",
    "SWING_PAPER_TOP_SECTORS",
    "SWING_PAPER_MAX_BASE_RANGE",
    "SWING_PAPER_NEAR_HIGH_PCT",
    "SWING_PAPER_VOLUME_MULTIPLE",
    "SWING_PAPER_STOP_MIN_PCT",
    "SWING_PAPER_STOP_MAX_PCT",
    "SWING_PAPER_BASE_MIN_DAYS",
    "SWING_PAPER_BASE_MAX_DAYS",
    "SWING_PAPER_MAX_HISTORY_FETCH",
    "BACKTEST_PRICE_CACHE_DIR",
    "SCAN_ALLOW_BEAR_REGIME",
)

RSTRONG_ALERT = "\n".join(
    [
        "PAPER · Swing book",
        "PAPER only. Not a live order. System Sam confirmed these rules; they are not proven.",
        "",
        "RSTRONG · PAPER entry",
        "Sector XLK rank 1 of 2",
        "Paper reference close 104.00 on 2025-01-27.",
        "Stop 96.72 (7.0% below the reference close). The base low was inside 7%, so the paper stop is the 7% floor.",
        "Paper display only: 137 shares risk $1,000 from 104.00 to the stop 96.72. Not an order. Not a size sent anywhere.",
        "2R target 118.56. Paper-sell one third there.",
        "Trail the remaining two thirds on a close below the 21-day average.",
        "Time stop: paper-exit after 8 weeks (56 calendar days) if the close never reached +1R (111.28).",
        "",
        "Paper sleeve · not a live order · not proven",
    ]
)


def _quiet(monkeypatch) -> None:
    isolate_repo_dotenv(monkeypatch, *SWING_KEYS)


def _payload() -> dict:
    with gzip.open(FIXTURE, "rt") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise AssertionError("fixture is not an object")
    return payload


def _frames(raw: dict) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for symbol, rows in raw.items():
        frame = pd.DataFrame(rows)
        frame["date"] = pd.to_datetime(frame["date"])
        frames[str(symbol)] = frame.set_index("date")
    return frames


def _selection(payload: dict, **kwargs):
    frames = _frames(payload["symbols"])
    return apply_weekly_pass(
        kwargs.pop("book", None),
        frames,
        asof=kwargs.pop("asof", payload["asof"]),
        sector_by_symbol=kwargs.pop("sector_by_symbol", payload["sector_by_symbol"]),
        sector_etfs=kwargs.pop("sector_etfs", ["XLK", "XLE"]),
        **kwargs,
    )


def _read(result: dict, symbol: str) -> dict:
    return next(row for row in result["reads"] if row["symbol"] == symbol)


def _exit_case(payload: dict, name: str):
    case = payload["exits"][name]
    frame = _frames({name: case["rows"]})[name]
    updated, events = walk_position(case["position"], frame, case["asof"])
    return case, updated, events


def test_flag_defaults_off_and_bear_regime_unchanged(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    assert config.get_swing_paper_alerts_enabled(tmp_path) is False
    assert config.get_swing_paper_max_names(tmp_path) == 3
    assert config.get_swing_paper_min_price(tmp_path) == 3.0
    assert config.get_swing_paper_min_avg_dollar_volume(tmp_path) == 5_000_000.0
    assert config.get_swing_paper_top_sectors(tmp_path) == 3
    assert config.get_swing_paper_max_base_range(tmp_path) == 0.15
    assert config.get_swing_paper_near_high_pct(tmp_path) == 0.05
    assert config.get_swing_paper_volume_multiple(tmp_path) == 1.5
    assert config.get_swing_paper_stop_min_pct(tmp_path) == 0.07
    assert config.get_swing_paper_stop_max_pct(tmp_path) == 0.10
    assert config.get_swing_paper_base_min_days(tmp_path) == 15
    assert config.get_swing_paper_base_max_days(tmp_path) == 40
    assert config.get_swing_paper_max_history_fetch(tmp_path) == 1500
    assert config.get_scan_allow_bear_regime(tmp_path) is False


def test_config_caps(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_MAX_NAMES", "9")
    monkeypatch.setenv("SWING_PAPER_TOP_SECTORS", "40")
    monkeypatch.setenv("SWING_PAPER_MAX_HISTORY_FETCH", "9000")
    assert config.get_swing_paper_max_names(tmp_path) == 5
    assert config.get_swing_paper_top_sectors(tmp_path) == 11
    assert config.get_swing_paper_max_history_fetch(tmp_path) == 1500


def test_rules_text_says_confirmed_and_not_proven():
    text = rules_as_coded()
    assert "System Sam confirmed" in text
    assert "not proven" in text
    assert "were not searched" in text
    assert "7%" in text and "10%" in text
    assert "15%" in text
    assert "top 3" in text
    assert "Nothing here places" in text


def test_book_file_is_gitignored():
    assert ".swing_paper_book.json" in (ROOT / ".gitignore").read_text()


def test_module_does_not_place_orders():
    text = Path(deliver_swing_paper_alerts.__code__.co_filename).read_text()
    for needle in ("place_order", "submit_order", "create_order", "get_account"):
        assert needle not in text


def test_disabled_pass_does_not_fetch_or_send(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    (tmp_path / ".swing_paper_book.json").write_text("{")

    def _boom(*_args, **_kwargs):
        raise AssertionError("watchlist, price fetch, or Discord ran while the flag is off")

    monkeypatch.setattr("watchlist_loader.load_full_watchlist", _boom)
    result = deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        fetch_bars=_boom,
        send_embed=_boom,
        universe=["TIGHT"],
    )
    assert result["enabled"] is False
    assert result["sent"] is False
    assert result["reason"] == "SWING_PAPER_ALERTS_ENABLED is off"
    assert (tmp_path / ".swing_paper_book.json").read_text() == "{"


def test_friday_job_is_430_et_only():
    friday = datetime(2026, 1, 2, 16, 30, tzinfo=NY)
    due, key = swing_paper_job_due(friday, None)
    assert due is True
    assert friday.weekday() == 4
    assert swing_paper_job_due(friday, key)[0] is False
    assert swing_paper_job_due(friday.replace(minute=31), None)[0] is False
    assert swing_paper_job_due(friday.replace(hour=9, minute=30), None)[0] is False
    thursday = datetime(2026, 1, 1, 16, 30, tzinfo=NY)
    assert thursday.weekday() == 3
    assert swing_paper_job_due(thursday, None)[0] is False


def test_selection_ranks_tightest_base_then_relative_strength():
    result = _selection(_payload())
    assert result["asof"] == "2025-01-27"
    assert result["ranked"] == ["RSTRONG", "LAG", "TIGHT", "BAND"]
    assert result["paper_entries"] == ["RSTRONG", "LAG", "TIGHT"]
    assert result["diagnostics"]["qualifiers"] == 4
    assert result["diagnostics"]["paper_entries"] == 3
    assert [(row["symbol"], row["rank"]) for row in result["sectors"]] == [("XLK", 1), ("XLE", 2)]

    strong = _read(result, "RSTRONG")
    tight = _read(result, "TIGHT")
    lag = _read(result, "LAG")
    band = _read(result, "BAND")
    assert strong["base_range"] == tight["base_range"] == lag["base_range"] == 0.02
    assert strong["base_days"] == 15
    assert strong["relative_strength"] > tight["relative_strength"]
    assert lag["relative_strength"] == tight["relative_strength"]
    assert band["base_range"] > tight["base_range"]
    assert strong["stop_basis"] == "min_floor"
    assert strong["stop_price"] == 96.72
    assert strong["stop_pct"] == 0.07
    assert strong["target_1r"] == 111.28
    assert strong["target_2r"] == 118.56
    assert band["stop_basis"] == "base_low"
    assert band["stop_price"] == 99.99
    assert abs(band["stop_pct"] - 0.09918918918918923) < 1e-12
    assert band["target_2r"] == 133.02


def test_stop_rules_on_the_fixture_and_on_the_boundaries():
    result = _selection(_payload())
    wide = _read(result, "WIDE")
    assert wide["qualified"] is False
    assert wide["reject_reason"] == "stop_too_wide"
    assert "12.3%" in wide["chart_line"]
    assert _read(result, "CHEAP")["reject_reason"] == "below_min_price"
    assert _read(result, "THIN")["reject_reason"] == "illiquid"
    assert _read(result, "SOFT")["reject_reason"] == "volume_light"

    # Exactly 10% keeps the one-cent-under-base stop. Just over 10% is skipped.
    at_cap = stop_for_base(100, 90.01)
    assert at_cap["ok"] is True
    assert at_cap["stop_basis"] == "base_low"
    assert at_cap["stop_price"] == 90.00
    over = stop_for_base(100, 90.00)
    assert over["ok"] is False
    assert over["reason"] == "stop_too_wide"
    # Exactly 7% stays on the base. Inside 7% widens to the 7% floor.
    at_floor = stop_for_base(100, 93.01)
    assert at_floor["ok"] is True
    assert at_floor["stop_basis"] == "base_low"
    assert at_floor["stop_price"] == 93.00
    inside = stop_for_base(100, 93.02)
    assert inside["ok"] is True
    assert inside["stop_basis"] == "min_floor"
    assert inside["stop_price"] == 93.00


def test_top_sector_cut_drops_the_weaker_sector():
    result = _selection(_payload(), top_sectors=1)
    assert _read(result, "LAG")["reject_reason"] == "sector_not_top"
    assert result["ranked"] == ["RSTRONG", "TIGHT", "BAND"]
    assert result["paper_entries"] == ["RSTRONG", "TIGHT", "BAND"]


def test_open_name_is_not_reopened_and_a_second_pass_is_quiet():
    payload = _payload()
    first = _selection(payload, max_names=1)
    assert first["paper_entries"] == ["RSTRONG"]
    assert format_mobile_text(first["embed"]) == RSTRONG_ALERT
    assert PAPER_CAVEAT in first["mobile_text"]
    second = _selection(payload, book=first["book"], max_names=3)
    assert second["paper_entries"] == ["LAG", "TIGHT", "BAND"]
    assert "RSTRONG" not in second["paper_entries"]
    third = _selection(payload, book=second["book"])
    assert third["paper_entries"] == []
    assert third["events"] == []
    assert third["embed"] is None


def test_missing_pass_date_does_not_reuse_an_older_bar():
    result = _selection(_payload(), asof="2025-01-28")
    assert result["paper_entries"] == []
    assert result["diagnostics"]["no_signal_bar"] == 8


def test_partial_then_trail_stop_and_time_stop():
    payload = _payload()

    _case, updated, events = _exit_case(payload, "partial_then_trail")
    assert [event["kind"] for event in events] == ["partial", "trailed_out"]
    assert events[0]["date"] == "2024-07-16"
    assert events[0]["close"] == 130.0
    assert events[1]["date"] == "2024-07-17"
    assert events[1]["close"] == 100.0
    assert updated["status"] == "trailed_out"
    assert updated["shares_remaining"] == 0
    text = format_mobile_text(build_embed([], events))
    assert "HELD · partial hit" in text
    assert "Close 130.00 on 2024-07-16 reached the 2R target 120.00." in text
    assert "Paper-sold one third. Two thirds remain." in text
    assert "HELD · trailed out" in text
    assert "Close 100.00 on 2024-07-17 is below the 21-day average 101.43." in text
    assert "Not a live order. Not proven." in text

    _case, updated, events = _exit_case(payload, "stopped")
    assert [event["kind"] for event in events] == ["stopped"]
    assert events[0]["date"] == "2024-07-16"
    assert events[0]["close"] == 92.0
    assert updated["status"] == "stopped"
    text = format_mobile_text(build_embed([], events))
    assert "Close 92.00 on 2024-07-16 is at or under the stop 93.00." in text
    assert "Paper-exit the paper position." in text

    _case, updated, events = _exit_case(payload, "no_trail_before_partial")
    assert events == []
    assert updated["status"] == "open"
    assert updated["shares_remaining"] == 3
    assert updated["last_close"] == 90.0

    case, updated, events = _exit_case(payload, "time_stop")
    assert [event["kind"] for event in events] == ["time_stop"]
    assert events[0]["date"] == "2024-09-09"
    assert events[0]["close"] == 103.0
    assert events[0]["best_close"] < case["position"]["target_1r"]
    held = date.fromisoformat(events[0]["date"]) - date.fromisoformat(case["position"]["entry_date"])
    assert held.days == 56
    assert updated["status"] == "time_stop"
    text = format_mobile_text(build_embed([], events))
    assert "HELD · time stop" in text
    assert "8 weeks after 2024-07-15 the best close was 103.00, under +1R at 110.00." in text
    assert "Not a live order. Not proven." in text


def test_enabled_pass_sends_once_and_a_failed_send_does_not_save(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
    payload = _payload()
    frames = _frames(payload["symbols"])
    moment = datetime(2025, 1, 27, 16, 30, tzinfo=NY)
    sent: list[dict] = []

    def _send(embed: dict) -> bool:
        sent.append(embed)
        return True

    result = deliver_swing_paper_alerts(
        tmp_path,
        now=moment,
        bars_by_symbol=frames,
        send_embed=_send,
        sector_by_symbol=payload["sector_by_symbol"],
        sector_etfs=["XLK", "XLE"],
    )
    assert result["enabled"] is True
    assert result["sent"] is True
    assert result["symbols"]["paper_entries"] == ["RSTRONG", "LAG", "TIGHT"]
    assert "not proven" in result["mobile_text"]
    book = json.loads((tmp_path / ".swing_paper_book.json").read_text())
    assert [pos["symbol"] for pos in book["positions"]] == ["RSTRONG", "LAG", "TIGHT"]

    failed = tmp_path / "failed"
    failed.mkdir()

    def _no(_embed: dict) -> bool:
        return False

    result = deliver_swing_paper_alerts(
        failed,
        now=moment,
        bars_by_symbol=frames,
        send_embed=_no,
        sector_by_symbol=payload["sector_by_symbol"],
        sector_etfs=["XLK", "XLE"],
    )
    assert result["sent"] is False
    assert result["reason"] == "discord send failed"
    assert not (failed / ".swing_paper_book.json").exists()


def test_price_cache_beats_a_network_fetch(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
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
    monkeypatch.setenv("BACKTEST_PRICE_CACHE_DIR", str(cache))

    def _boom(*_args, **_kwargs):
        raise AssertionError("network fetch ran for a cached symbol")

    result = deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        universe=["AAA"],
        sector_etfs=[],
        fetch_bars=_boom,
        send_embed=lambda _embed: True,
    )
    assert result["diagnostics"]["cache_hits"] == 1
    assert result["diagnostics"]["network_fetches"] == 0
    assert result["diagnostics"]["considered"] == 1


def test_history_fetch_is_capped_and_sector_etfs_go_first(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("SWING_PAPER_MAX_HISTORY_FETCH", "1")
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    result = deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        scan_universe=["AAA", "BBB"],
        sector_etfs=["XLK"],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert seen == ["XLK"]
    assert result["diagnostics"]["network_fetches"] == 1
    assert result["diagnostics"]["skipped_over_fetch_cap"] == 2
    assert result["diagnostics"]["universe_size"] == 2


def test_open_names_are_fetched_past_the_cap(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("SWING_PAPER_MAX_HISTORY_FETCH", "1")
    (tmp_path / ".swing_paper_book.json").write_text(
        json.dumps({"version": 1, "positions": [{"symbol": "HELD", "closed_date": None, "shares_remaining": 3}]})
    )
    seen: list[str] = []

    def _fetch(symbol: str, _moment: datetime) -> pd.DataFrame:
        seen.append(symbol)
        return pd.DataFrame()

    result = deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        universe=["AAA", "BBB"],
        sector_etfs=[],
        fetch_bars=_fetch,
        send_embed=lambda _embed: True,
    )
    assert seen == ["HELD", "AAA"]
    assert result["diagnostics"]["network_fetches"] == 2
    assert result["diagnostics"]["skipped_over_fetch_cap"] == 1


def test_empty_watchlist_does_not_fetch(tmp_path, monkeypatch):
    _quiet(monkeypatch)
    monkeypatch.setenv("SWING_PAPER_ALERTS_ENABLED", "1")

    def _boom(*_args, **_kwargs):
        raise AssertionError("fetch ran on an empty watchlist")

    monkeypatch.setattr("watchlist_loader.load_full_watchlist", lambda: [])
    result = deliver_swing_paper_alerts(
        tmp_path,
        now=datetime(2026, 1, 2, 16, 30, tzinfo=NY),
        fetch_bars=_boom,
        send_embed=_boom,
        sector_etfs=[],
    )
    assert result["reason"] == "scan watchlist empty"
    assert result["sent"] is False


def test_fit_report_script_is_one_pass_and_does_not_fetch(tmp_path):
    script = ROOT / "schwab_skill" / "scripts" / "swing_paper_fit_report.py"
    source = script.read_text(encoding="utf-8")
    assert "get_daily_history" not in source
    assert "place_order" not in source
    import os
    import subprocess
    import sys

    out = tmp_path / "fit.md"
    env = {key: value for key, value in os.environ.items() if key != "BACKTEST_PRICE_CACHE_DIR"}
    proc = subprocess.run(
        [sys.executable, str(script), "--out", str(out), "--skill-dir", str(tmp_path)],
        env=env,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(ROOT / "schwab_skill"),
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text(encoding="utf-8")
    assert "These thresholds were not searched." in text
    assert "Qualifiers: 4." in text
    assert "Paper entries: RSTRONG, LAG, TIGHT." in text
    assert "stop_too_wide: 1." in text
    assert "not proven" in text
    assert "no prices were fetched" in text
    assert "RSTRONG · PAPER entry" in text
