from __future__ import annotations

from discord_confirm import discord_approval_denial, place_discord_approved_order
from env_overrides import temporary_env


def test_discord_approval_requires_typed_ticker() -> None:
    trade = {"trade_id": "abc", "ticker": "AAPL", "status": "pending"}
    assert discord_approval_denial(trade, None) is not None
    assert "typed_ticker" in (discord_approval_denial(trade, "") or "")
    assert discord_approval_denial(trade, "MSFT") is not None
    assert discord_approval_denial(trade, "aapl") is None


def test_discord_approval_rejects_replay_and_modified_state() -> None:
    assert discord_approval_denial(None, "AAPL") is not None
    filled = {"trade_id": "abc", "ticker": "AAPL", "status": "filled"}
    assert "filled" in (discord_approval_denial(filled, "AAPL") or "")
    mismatched = {"trade_id": "zzz", "ticker": "AAPL", "status": "pending"}
    assert discord_approval_denial(mismatched, "AAPL", expected_trade_id="abc") is not None


def test_discord_order_refuses_while_research_override_is_active(monkeypatch) -> None:
    called = {"n": 0}

    def _fake_place_order(*_args, **_kwargs):
        called["n"] += 1
        return {"orderId": "should-not-place"}

    monkeypatch.setattr("execution.place_order", _fake_place_order)
    trade = {"ticker": "AAPL", "qty": 1, "skill_dir": ".", "price": 100.0, "signal": {}}
    with temporary_env({"EXIT_MANAGER_MODE": "off"}, source="local_backtest"):
        result = place_discord_approved_order(trade)
    assert called["n"] == 0
    assert isinstance(result, dict)
    assert result.get("blocked") is True
    assert result.get("blocked_by") == "env_override_interlock"
