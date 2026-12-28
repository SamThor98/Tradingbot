"""Regression tests for dashboard scoring, quote-age, and report formatting."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import data_health as dh
import engine_analysis as ea
from core.scoring_composite import trend_norm_from_price
from full_report import FullReport, MiroFishSection, _synthesize, report_to_markdown
from stage_analysis import compute_signal_components

ET = ZoneInfo("America/New_York")


def _price_frame(rows: int = 220) -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=rows, freq="B")
    close = [100.0 + (i * 0.2) for i in range(rows)]
    return pd.DataFrame(
        {
            "close": close,
            "high": [value + 1.0 for value in close],
            "low": [value - 1.0 for value in close],
            "volume": [1_000_000.0] * rows,
        },
        index=index,
    )


def _agent_json(*, bull: float, cont: float, sma: float = 0.2) -> str:
    return (
        '{"continuation_probability":%s,"bull_trap_probability":%s,'
        '"vcp_alignment":0.2,"sma_alignment":%s,"key_drivers":["ok"],'
        '"reason":"ok","horizon":"1-2 weeks"}' % (cont, bull, sma)
    )


def test_partial_timeout_excludes_silent_agents(monkeypatch, tmp_path: Path) -> None:
    calls = {"n": 0}

    def _fake_llm(prompt: str, system: str, _env: dict) -> str:
        calls["n"] += 1
        if "Mean-Reversion" in system:
            return _agent_json(bull=0.9, cont=0.1)
        if "Institutional" in system:
            return _agent_json(bull=0.2, cont=0.8, sma=0.6)
        return ""

    monkeypatch.setattr(ea, "_call_llm", _fake_llm)
    monkeypatch.setattr(ea, "_get_news_seed", lambda *_a, **_k: "No recent news available.")
    monkeypatch.setenv("MIROFISH_CACHE_DIR", str(tmp_path / "cache"))
    ea.reset_mirofish_llm_budget()
    result = ea.MarketSimulation("CDW", seed_df=_price_frame(), skill_dir=tmp_path).run()
    assert result["conviction_score"] is not None
    assert result["agents_responded"] == 2
    names = {vote["name"] for vote in result["agent_votes"]}
    assert names == {"institutional_trend", "mean_reversion"}
    weights = result["agent_weighting"]["weights"]
    # Dynamic weighting may be off; either way a silent agent must not vote.
    assert "retail_fomo" not in names
    # Mean-reversion weight must stay near 1.0, not 1 + 1.2 * 0.9.
    assert float(weights.get("mean_reversion", 1.0)) <= 1.35


def test_single_agent_timeout_marks_conviction_unavailable(monkeypatch, tmp_path: Path) -> None:
    def _fake_llm(prompt: str, system: str, _env: dict) -> str:
        if "Mean-Reversion" in system:
            return _agent_json(bull=0.95, cont=0.05)
        return ""

    monkeypatch.setattr(ea, "_call_llm", _fake_llm)
    monkeypatch.setattr(ea, "_get_news_seed", lambda *_a, **_k: "No recent news available.")
    monkeypatch.setenv("MIROFISH_CACHE_DIR", str(tmp_path / "cache"))
    ea.reset_mirofish_llm_budget()
    result = ea.MarketSimulation("TENB", seed_df=_price_frame(), skill_dir=tmp_path).run()
    assert result["conviction_score"] is None
    assert result["unavailable_reason"] == "insufficient_core_agents"


def test_mean_reversion_weight_is_not_amplified_when_bearish(monkeypatch, tmp_path: Path) -> None:
    def _fake_llm(prompt: str, system: str, _env: dict) -> str:
        if "Mean-Reversion" in system:
            return (
                '{"fade_score": 80, "exhaustion_probability": 0.95, "extension_alignment": 0.8, '
                '"key_drivers": ["extended"], "horizon": "1-2 weeks"}'
            )
        return _agent_json(bull=0.25, cont=0.75, sma=0.4)

    monkeypatch.setattr(ea, "_call_llm", _fake_llm)
    monkeypatch.setattr(ea, "_get_news_seed", lambda *_a, **_k: "Headline: beats estimates")
    monkeypatch.setenv("MIROFISH_CACHE_DIR", str(tmp_path / "cache"))
    ea.reset_mirofish_llm_budget()
    result = ea.MarketSimulation("AAA", seed_df=_price_frame(), skill_dir=tmp_path).run()
    assert result["conviction_score"] is not None
    mean_vote = next(v for v in result["agent_votes"] if v["name"] == "mean_reversion")
    inst_vote = next(v for v in result["agent_votes"] if v["name"] == "institutional_trend")
    # A lone bearish fade must not drag the blend below the institutional vote
    # by more than an equal-weight average would.
    assert result["conviction_score"] > mean_vote["score"]
    assert result["conviction_score"] < inst_vote["score"] + 5


def test_negative_conviction_earns_zero_mirofish_points() -> None:
    frame = _price_frame()
    neg = compute_signal_components(frame, mirofish_conviction=-22)
    zeroish = compute_signal_components(frame, mirofish_conviction=-1)
    pos = compute_signal_components(frame, mirofish_conviction=40)
    assert neg["pts_mirofish"] == 0.0
    assert zeroish["pts_mirofish"] == 0.0
    assert pos["pts_mirofish"] > 0.0


def test_trend_norm_does_not_saturate_at_twenty_percent() -> None:
    assert trend_norm_from_price(price=120.0, sma_200=100.0) < 100.0
    assert abs(trend_norm_from_price(price=140.0, sma_200=100.0) - 100.0) < 0.01


def test_christmas_holiday_session_does_not_use_live_quote_timer() -> None:
    # 2026-12-25 is a Friday NYSE holiday. Last session close is Thursday 20:00.
    now = datetime(2026, 12, 25, 11, 0, tzinfo=ET)
    budget = dh.scan_quote_max_age_sec(600.0, now=now)
    assert budget > 600.0
    last_close = dh.last_extended_close_et(now)
    assert last_close.date() == date(2026, 12, 24)


def test_scan_session_after_christmas_holiday_print_is_not_stale(monkeypatch, tmp_path: Path) -> None:
    # Saturday after the Friday 2026-12-25 holiday. Last real print is Thursday.
    now = datetime(2026, 12, 26, 12, 0, tzinfo=ET)
    print_ts = datetime(2026, 12, 24, 20, 0, tzinfo=ET)
    quote = {
        "symbol": "SPY",
        "lastPrice": 500.0,
        "quoteTimeInLong": int(print_ts.timestamp() * 1000),
    }
    daily = pd.DataFrame({"close": [500.0]}, index=pd.DatetimeIndex([pd.Timestamp(date(2026, 12, 24))]))
    monkeypatch.setattr("market_data.get_current_quote", lambda *a, **k: quote)
    monkeypatch.setattr("market_data.get_daily_history", lambda *a, **k: daily)
    monkeypatch.setattr("config.get_sec_enrichment_enabled", lambda *a, **k: False)
    monkeypatch.setattr("config.get_data_quote_max_age_sec", lambda *a, **k: 600.0)
    monkeypatch.setattr("config.get_data_bar_max_staleness_days", lambda *a, **k: 7)
    monkeypatch.setattr("config.get_data_crosscheck_enabled", lambda *a, **k: False)
    snap = dh.assess_scan_session_data_health(auth=None, skill_dir=tmp_path, now=now)
    assert snap["data_quality"] == "ok"
    assert not any(str(r).startswith("quote_stale") for r in snap["reasons"])


def test_report_synthesis_survives_none_conviction() -> None:
    report = FullReport(ticker="CDW")
    report.mirofish = MiroFishSection(
        conviction_score=None,
        summary="MiroFish unavailable",
        continuation_probability=None,
        bull_trap_probability=None,
    )
    text = _synthesize(report)
    assert "Conviction unavailable" in text
    md = report_to_markdown(report)
    assert "unavailable" in md.lower()
