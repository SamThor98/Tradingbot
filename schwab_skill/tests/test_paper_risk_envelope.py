"""Paper risk envelope: size, heat, and the regime kill switch. No orders."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import config
from config import get_paper_risk_envelope_enabled, get_paper_risk_heat_cap, get_paper_risk_per_trade
from core.conviction_paper import apply_daily_pass, deliver_conviction_paper_alerts
from core.paper_risk_envelope import (
    RiskEnvelopeSettings,
    atr_asof,
    evaluate_kill_switch,
    position_heat_dollars,
    size_entry,
    wilder_atr,
)
from tests.test_conviction_paper import _fit_bars


def _flat(level: float, count: int, start: str = "2024-01-02") -> pd.DataFrame:
    index = pd.bdate_range(start, periods=count)
    close: np.ndarray = np.full(count, level, dtype=float)
    return pd.DataFrame(
        {"open": close, "high": close + 0.5, "low": close - 0.5, "close": close, "volume": np.full(count, 1_000_000.0)},
        index=index,
    )


def _regime(spy: float, qqq: float, vix: float, count: int = 60) -> dict[str, pd.DataFrame]:
    return {"SPY": _flat(spy, count), "QQQ": _flat(qqq, count), "VIX": _flat(vix, count)}


def test_envelope_defaults_off_and_clamps_the_band(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("PAPER_RISK_ENVELOPE_ENABLED", raising=False)
    monkeypatch.delenv("PAPER_RISK_PER_TRADE", raising=False)
    monkeypatch.delenv("PAPER_RISK_HEAT_CAP", raising=False)
    assert get_paper_risk_envelope_enabled(tmp_path) is False
    assert get_paper_risk_per_trade(tmp_path) == 0.0075
    assert get_paper_risk_heat_cap(tmp_path) == 0.06
    monkeypatch.setenv("PAPER_RISK_PER_TRADE", "0.2")
    monkeypatch.setenv("PAPER_RISK_HEAT_CAP", "0.01")
    assert get_paper_risk_per_trade(tmp_path) == 0.01
    assert get_paper_risk_heat_cap(tmp_path) == 0.05


def _last_close(frame: pd.DataFrame, level: float) -> pd.DataFrame:
    out = frame.copy()
    out.iloc[-1, out.columns.get_loc("close")] = level
    return out


def test_kill_switch_trips_on_either_index_or_a_vix_spike() -> None:
    asof = date(2024, 3, 29)
    clear = evaluate_kill_switch(_regime(100, 100, 15), asof, RiskEnvelopeSettings())
    assert clear.blocked is False
    assert clear.reason == "clear"
    calm = _regime(100, 100, 15)
    spy = evaluate_kill_switch(
        {"SPY": _last_close(calm["SPY"], 90), "QQQ": calm["QQQ"], "VIX": calm["VIX"]},
        asof,
        RiskEnvelopeSettings(),
    )
    assert spy.blocked is True
    assert spy.spy_below_sma is True
    qqq = evaluate_kill_switch(
        {"SPY": calm["SPY"], "QQQ": _last_close(calm["QQQ"], 90), "VIX": calm["VIX"]},
        asof,
        RiskEnvelopeSettings(),
    )
    assert qqq.blocked is True
    assert qqq.qqq_below_sma is True
    level = evaluate_kill_switch(
        {"SPY": calm["SPY"], "QQQ": calm["QQQ"], "VIX": _last_close(calm["VIX"], 31)},
        asof,
        RiskEnvelopeSettings(),
    )
    assert level.blocked is True
    assert level.vix_spike is True
    spiked = evaluate_kill_switch(
        {"SPY": calm["SPY"], "QQQ": calm["QQQ"], "VIX": _last_close(calm["VIX"], 20)},
        asof,
        RiskEnvelopeSettings(),
    )
    assert spiked.blocked is True
    assert spiked.reason == "vix_spike"
    missing = evaluate_kill_switch({"SPY": _flat(100, 60)}, asof, RiskEnvelopeSettings())
    assert missing.blocked is True
    assert missing.reason == "regime_data_missing"


def test_size_uses_atr_and_rejects_heat() -> None:
    settings = RiskEnvelopeSettings(enabled=True, account_equity=100_000, risk_fraction=0.0075, heat_cap=0.06)
    high = np.array([10, 11, 12, 13, 14, 15, 16, 15, 14, 13, 12, 13, 14, 15, 16], dtype=float)
    low = high - 1.0
    close = high - 0.4
    atr = wilder_atr(high, low, close, 5)
    assert np.isfinite(atr[-1])
    frame = pd.DataFrame(
        {"high": high, "low": low, "close": close}, index=pd.bdate_range("2024-01-02", periods=len(close))
    )
    last = atr_asof(frame, frame.index[-1], 5)
    assert last == float(atr[-1])
    clear = evaluate_kill_switch(_regime(100, 100, 15), date(2024, 3, 29), settings)
    # Stop is tight, so per-share risk is the ATR multiple.
    sized = size_entry(entry=100.0, stop=99.0, atr=2.0, heat_dollars=0.0, settings=settings, kill=clear)
    assert sized.accepted is True
    assert sized.per_share_risk == 2.0
    assert sized.shares == int(750 / 2.0)
    assert "Not an order" in sized.line
    blocked = size_entry(entry=100.0, stop=99.0, atr=2.0, heat_dollars=5_900.0, settings=settings, kill=clear)
    assert blocked.accepted is False
    assert blocked.reason == "heat_cap"
    assert (
        position_heat_dollars(
            {"risk_envelope": {"accepted": True, "risk_dollars": 750.0}, "shares_remaining": 2},
            swing=True,
        )
        == 500.0
    )


def test_envelope_blocks_the_locked_entry_when_regime_bars_are_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CONVICTION_PAPER_ALERTS_ENABLED", "1")
    monkeypatch.setenv("PAPER_RISK_ENVELOPE_ENABLED", "1")
    config.clear_env_cache()
    bars = _fit_bars()["ATEX"]
    plain = apply_daily_pass(None, {"ATEX": bars}, asof="2026-04-17")
    assert plain["paper_entries"] == ["ATEX"]

    def _send(embed: dict[str, object]) -> bool:
        return True

    def _fetch(symbol: str, moment: datetime) -> pd.DataFrame:
        del symbol, moment
        return pd.DataFrame()

    result = deliver_conviction_paper_alerts(
        tmp_path,
        now=datetime(2026, 4, 17, 16, 25, tzinfo=ZoneInfo("America/New_York")),
        bars_by_symbol={"ATEX": bars},
        send_embed=_send,
        fetch_bars=_fetch,
        universe=["ATEX"],
    )
    assert result["paper_entries"] == 0
    assert "kill switch" in str(result["mobile_text"]).lower()
    saved = (tmp_path / ".conviction_paper_book.json").read_text()
    assert '"symbol": "ATEX"' not in saved
