"""validate_backtest: the fixture run is offline and isolated, the stored run is unchanged."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import backtest  # noqa: E402
from scripts import validate_backtest as vb  # noqa: E402


@pytest.fixture
def results_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "results.json"
    monkeypatch.setattr(vb, "RESULTS_FILE", path)
    return path


def _argv(monkeypatch: pytest.MonkeyPatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["validate_backtest.py", *args])


def test_fixture_run_trades_offline_and_leaves_stored_results(
    monkeypatch: pytest.MonkeyPatch, results_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import yfinance as yf

    def _no_yahoo(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("fixture replay must not call yfinance")

    monkeypatch.setattr(yf, "Ticker", _no_yahoo)
    remote = backtest._fetch_remote_history
    captured: list[dict[str, Any]] = []
    real_run = vb.run_fixture_backtest
    monkeypatch.setattr(vb, "run_fixture_backtest", lambda: captured.append(real_run()) or captured[-1])  # type: ignore[func-returns-value]
    _argv(monkeypatch, "--fixtures")

    assert vb.main() == 0
    result = captured[0]
    assert result["total_trades"] > 0
    assert result["data_integrity"]["history_cache_hit"] == len(vb.FIXTURE_TICKERS)
    assert result["execution_clock"] == "next_open_pending"
    assert not results_file.exists()
    assert backtest._fetch_remote_history is remote
    assert "not evidence of edge" in capsys.readouterr().out


def test_fixture_run_raises_instead_of_fetching_remote_history(monkeypatch: pytest.MonkeyPatch) -> None:
    remote = backtest._fetch_remote_history
    monkeypatch.setattr(backtest, "read_price_cache_frame", lambda *_a, **_k: None)
    with pytest.raises(RuntimeError, match="remote history"):
        vb.run_fixture_backtest()
    assert backtest._fetch_remote_history is remote


def test_fixture_bars_are_deterministic() -> None:
    pd.testing.assert_frame_equal(vb._fixture_bars(100, 0.0016), vb._fixture_bars(100, 0.0016))


def test_fixture_errors_reject_a_run_that_did_not_trade_on_fixtures() -> None:
    n = len(vb.FIXTURE_TICKERS)
    good = {"total_trades": 3, "data_integrity": {"history_fetch_total": n, "history_cache_hit": n}}
    assert vb.fixture_errors(good) == []
    assert len(vb.fixture_errors({**good, "total_trades": 0})) == 1
    assert len(vb.fixture_errors({**good, "data_integrity": {"history_fetch_total": n, "history_cache_hit": 1}})) == 1


@pytest.mark.parametrize("flag", ["--promotion", "--warn-on-regression"])
def test_fixtures_cannot_back_a_gate(monkeypatch: pytest.MonkeyPatch, flag: str) -> None:
    _argv(monkeypatch, "--fixtures", flag)
    with pytest.raises(SystemExit) as exc:
        vb.main()
    assert exc.value.code == 2


def test_stored_run_keeps_its_inputs_and_regression_check(monkeypatch: pytest.MonkeyPatch, results_file: Path) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []

    def _fake(tickers: list[str], **kwargs: Any) -> dict[str, Any]:
        calls.append((tickers, kwargs))
        return {"total_trades": 10, "win_rate": 40.0, "total_return_net_pct": 1.0, "findings": "stub"}

    monkeypatch.setattr(backtest, "run_backtest", _fake)
    results_file.write_text(
        json.dumps({"run_at": "2026-01-01T00:00:00Z", "win_rate": 60.0, "total_return_net_pct": 1.0}), encoding="utf-8"
    )
    _argv(monkeypatch, "--tickers", "2", "--warn-on-regression")

    assert vb.main() == 1
    assert calls == [
        (
            ["AAPL", "MSFT"],
            {
                "start_date": "2015-01-01",
                "slippage_bps_per_side": 15.0,
                "fee_per_share": 0.005,
                "min_fee_per_order": 1.0,
                "max_adv_participation": 0.02,
            },
        )
    ]
    assert json.loads(results_file.read_text(encoding="utf-8"))["win_rate"] == 40.0
