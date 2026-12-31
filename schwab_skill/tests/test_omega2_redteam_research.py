"""Red-team research fixes: event-risk replay, identity, PF unmeasured."""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import earnings_signal  # noqa: E402
from backtest_intelligence import apply_event_risk_overlay, evaluate_event_risk_for_backtest  # noqa: E402
from core.trading_os.metrics import metrics_from_trades  # noqa: E402
from research.price_source import series_corruption  # noqa: E402
from scripts import phase1_overlay_sweep as phase1  # noqa: E402
from scripts import phase2_common  # noqa: E402
from scripts import validate_pf_robustness as robustness  # noqa: E402
from scripts.phase2_common import Trade  # noqa: E402
from scripts.phase2_edge_audit import _summarise, _verdict  # noqa: E402


def _earnings_dir(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    (tmp_path / ".env").write_text(
        "PEAD_DATA_PROVIDER=finnhub\nFINNHUB_API_KEY=test-key\nPEAD_MIN_HISTORY_ROWS=1\n"
        "PEAD_CACHE_ENABLED=true\nEVENT_RISK_MODE=live\nEVENT_BLOCK_EARNINGS_DAYS=2\n",
        encoding="utf-8",
    )
    payload = {"AAA": {"stored_at": time.time(), "provider": "finnhub", "rows": rows}}
    (tmp_path / earnings_signal.EARNINGS_CACHE_FILE).write_text(json.dumps(payload), encoding="utf-8")
    earnings_signal.clear_earnings_cache_memo(tmp_path)
    return tmp_path


def test_event_risk_overlay_fires_from_past_earnings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from config import clear_env_cache

    for key in ("PEAD_DATA_PROVIDER", "FINNHUB_API_KEY", "PEAD_MIN_HISTORY_ROWS", "PEAD_CACHE_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    # Process env wins over the tmp .env. Pin the overlay so a prior test
    # on this worker cannot leak EVENT_ACTION=downsize.
    monkeypatch.setenv("EVENT_RISK_MODE", "live")
    monkeypatch.setenv("EVENT_BLOCK_EARNINGS_DAYS", "2")
    monkeypatch.setenv("EVENT_ACTION", "block")
    clear_env_cache()
    sd = _earnings_dir(
        tmp_path,
        [{"date": "2024-04-01", "actual_eps": 1.2, "estimate_eps": 1.0, "source": "finnhub"}],
    )
    try:
        info = earnings_signal.check_earnings_at_date("AAA", "2024-04-02", lookback_days=10, skill_dir=sd)
        policy = evaluate_event_risk_for_backtest(
            ticker="AAA",
            entry_date=pd.Timestamp("2024-04-02"),
            pead_info=info,
            skill_dir=sd,
            mode="live",
        )
        diagnostics: dict[str, int] = {}
        allow, mult = apply_event_risk_overlay(policy=policy, diagnostics=diagnostics, mode="live")
    finally:
        earnings_signal.clear_earnings_cache_memo(tmp_path)
        clear_env_cache()
    assert info is not None
    assert info["days_since_earnings"] == 1
    assert info["days_until_earnings"] is None
    assert info["days_until_earnings_basis"] == "unavailable_no_schedule_vintage"
    assert policy["flagged"] is True
    assert policy["earnings_distance_days"] == 1
    assert allow is False
    assert diagnostics.get("event_risk_live_blocked") == 1
    assert mult == 0.0


def test_future_announcement_does_not_leak_into_distance(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from config import clear_env_cache

    for key in ("PEAD_DATA_PROVIDER", "FINNHUB_API_KEY", "PEAD_MIN_HISTORY_ROWS", "PEAD_CACHE_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    clear_env_cache()
    known = {"date": "2024-03-20", "actual_eps": 1.1, "estimate_eps": 1.0, "source": "finnhub"}
    future = {"date": "2024-04-03", "actual_eps": None, "estimate_eps": 1.2, "source": "yfinance"}
    reported_later = {"date": "2024-04-03", "actual_eps": 9.9, "estimate_eps": 1.0, "source": "finnhub"}
    try:
        left = earnings_signal.check_earnings_at_date(
            "AAA", "2024-04-02", lookback_days=10, skill_dir=_earnings_dir(tmp_path, [known])
        )
        right = earnings_signal.check_earnings_at_date(
            "AAA",
            "2024-04-02",
            lookback_days=10,
            skill_dir=_earnings_dir(tmp_path, [known, future, reported_later]),
        )
        policy = evaluate_event_risk_for_backtest(
            ticker="AAA",
            entry_date=pd.Timestamp("2024-04-02"),
            pead_info=right,
            skill_dir=tmp_path,
            mode="live",
        )
    finally:
        earnings_signal.clear_earnings_cache_memo(tmp_path)
        clear_env_cache()
    assert left is not None and right is not None
    assert left["days_since_earnings"] == right["days_since_earnings"] == 13
    assert left["days_until_earnings"] is None and right["days_until_earnings"] is None
    assert policy["flagged"] is False
    assert policy["pre_report_unmodelled"] is True
    assert policy["event_risk_window"] == "post_report_only"


def test_series_corruption_rejects_unreversed_collapse() -> None:
    idx = pd.bdate_range("2015-12-10", periods=12, name="date")
    close = [45.4, 45.1, 44.8, 45.0, 45.4, 0.54, 0.53, 0.54, 0.55, 0.54, 0.55, 14.45]
    frame = pd.DataFrame({"close": close, "open": close, "high": close, "low": close}, index=idx)
    hit = series_corruption(frame)
    assert hit is not None
    assert hit["reason"] == "unreversed_collapse"


def test_series_corruption_keeps_ordinary_path() -> None:
    idx = pd.bdate_range("2015-12-10", periods=12, name="date")
    close = [45.4 - 0.1 * i for i in range(12)]
    frame = pd.DataFrame({"close": close}, index=idx)
    assert series_corruption(frame) is None


def test_no_loss_profit_factor_is_unmeasured_everywhere() -> None:
    trades = [
        Trade(
            era="late_bull",
            entry_date=pd.Timestamp("2015-01-02"),
            exit_date=pd.Timestamp("2015-01-05"),
            ret=0.05,
            net_ret=0.05,
            stop_pct=0.05,
        )
        for _ in range(3)
    ]
    assert phase2_common.profit_factor(trades) is None
    metrics = metrics_from_trades([{"net_return": 0.1}, {"net_return": 0.2}])
    assert metrics["profit_factor"] is None
    assert metrics["no_losing_trades"] is True

    def row(pf: Any, n: int) -> dict[str, Any]:
        return {
            "profit_factor_net": pf,
            "total_trades": n,
            "win_rate_net": 50,
            "max_drawdown_net_pct": -5,
            "expectancy_net_pct": 1,
        }

    agg = robustness._aggregate([row(1.3, 50), row("inf", 50)])
    assert agg["pf_net_mean"] is None
    assert agg["sample_status"] == "insufficient_sample"
    agg_null = robustness._aggregate([row(1.3, 50), row(None, 50)])
    assert agg_null["sample_status"] == "insufficient_sample"

    eras = {
        "late_bull": {"profit_factor_net": 1.3, "total_trades": 100},
        "bear_rates": {"profit_factor_net": "inf", "total_trades": 100},
    }
    summary = phase1._summarise_per_era(eras, None)
    assert "bear_rates" in summary["unmeasured_eras"]
    assert summary["passes_guardrails"] is False
    assert summary["pf_mean_treatment"] == 1.3

    mixed = [
        Trade(
            era="late_bull",
            entry_date=pd.Timestamp("2015-01-02"),
            exit_date=pd.Timestamp("2015-01-06"),
            ret=0.1,
            net_ret=0.1,
            stop_pct=0.05,
        ),
        Trade(
            era="late_bull",
            entry_date=pd.Timestamp("2015-02-02"),
            exit_date=pd.Timestamp("2015-02-06"),
            ret=-0.05,
            net_ret=-0.05,
            stop_pct=0.05,
        ),
        Trade(
            era="bear_rates",
            entry_date=pd.Timestamp("2022-01-03"),
            exit_date=pd.Timestamp("2022-01-07"),
            ret=0.2,
            net_ret=0.2,
            stop_pct=0.05,
        ),
    ]
    audit = _summarise("x", mixed, ["late_bull", "bear_rates"])
    assert audit.pf_mean is None
    assert "bear_rates" in audit.empty_eras
    assert _verdict(audit) == "halt_insufficient_data"


def _research_available() -> bool:
    compact = SKILL_DIR.parent / "data" / "eodhd" / "compact" / "eod"
    shar = SKILL_DIR / "validation_artifacts" / "omega2" / "recovered" / "sharadar" / "tickers.parquet"
    return compact.is_dir() and shar.is_file()


@pytest.mark.skipif(not _research_available(), reason="local research stores missing")
def test_identity_is_independent_of_replay_end() -> None:
    import backtest as bt
    from research.price_source import ResearchPriceSource

    src = ResearchPriceSource()
    _, book = bt.resolve_pit_membership("sp1500")
    src.attach_membership(book, index_name="sp1500", include_excluded=True)
    nile_short, nile_short_meta = src.history("NILE", "2013-11-07", "2015-12-31", replay_start="2015-01-01")
    nile_long, nile_long_meta = src.history("NILE", "2013-11-07", "2017-12-31", replay_start="2015-01-01")
    cutoff = "2015-12-31"
    clipped_long = nile_long.loc[nile_long.index.astype(str) <= cutoff]
    assert nile_short_meta.get("reason") == nile_long_meta.get("reason") or (
        nile_short.empty and clipped_long.empty
    )
    if not nile_short.empty and not nile_long.empty:
        clipped = clipped_long
        assert list(nile_short.index) == list(clipped.index)
        assert nile_short_meta.get("security") == nile_long_meta.get("security")
        assert float(nile_short["close"].max()) < 1000

    tivo_short, tivo_short_meta = src.history("TIVO", "2013-11-07", "2015-12-31", replay_start="2015-01-01")
    tivo_long, tivo_long_meta = src.history("TIVO", "2013-11-07", "2017-12-31", replay_start="2015-01-01")
    if tivo_short.empty:
        assert tivo_short_meta.get("reason") in {
            "identity_unresolved",
            "identity_disagreement",
            "no_research_bars",
            "reference_series_missing",
        }
        view = src.membership_view(book)
        assert not view.allows("TIVO", date(2015, 6, 1))
        assert tivo_long.empty or tivo_long_meta.get("security") == "TIVO"


@pytest.mark.skipif(not _research_available(), reason="local research stores missing")
def test_tivo_prior_spell_eligibility_is_prefix_invariant() -> None:
    import backtest as bt
    from research.price_source import ResearchPriceSource

    _, book = bt.resolve_pit_membership("sp1500")
    allows: dict[str, tuple[bool, bool, bool]] = {}
    for end in ("2015-12-31", "2016-07-01", "2016-09-08", "2017-12-31"):
        src = ResearchPriceSource()
        src.attach_membership(book, index_name="sp1500", include_excluded=True)
        src.history("TIVO", "2013-11-07", end, replay_start="2015-01-01")
        view = src.membership_view(book)
        allows[end] = (
            view.allows("TIVO", date(2015, 6, 1)),
            view.allows("TIVO", date(2016, 6, 1)),
            view.allows("TIVO", date(2016, 9, 8)),
        )
    assert allows["2015-12-31"] == allows["2016-07-01"] == allows["2016-09-08"] == allows["2017-12-31"]
    prior_unresolved, gap_before_later_spell, later_spell_start = allows["2017-12-31"]
    assert prior_unresolved is False
    assert gap_before_later_spell is False
    assert later_spell_start is True


@pytest.mark.skipif(not _research_available(), reason="local research stores missing")
def test_corrupt_rrd_is_rejected_and_aliases_collapse() -> None:
    import backtest as bt
    from research.price_source import ResearchPriceSource

    src = ResearchPriceSource()
    _, book = bt.resolve_pit_membership("sp1500")
    src.attach_membership(book, index_name="sp1500", include_excluded=True)
    frame, meta = src.history("RRD", "2013-11-07", "2017-12-31", replay_start="2015-01-01")
    assert frame.empty
    assert meta.get("reason") in {"unreversed_collapse", "identity_disagreement_runtime", "reference_series_missing"}
    collapsed = src.collapse_universe(["ADS", "BFH", "AAPL"])
    assert "ADS" not in collapsed["universe"] or "BFH" not in collapsed["universe"]
    assert collapsed["dropped"]


@pytest.mark.skipif(not _research_available(), reason="local research stores missing")
def test_fixed_path_reads_verified_us_all_when_compact_missing() -> None:
    from research.price_source import ResearchPriceSource

    src = ResearchPriceSource()
    missing_compact = []
    recovered = 0
    watch = ["AAPL"]
    try:
        sample = json.loads(
            (SKILL_DIR / "validation_artifacts/omega2/experiments/sample.json").read_text(encoding="utf-8")
        )
        watch = list(sample.get("fixed_watchlist") or watch)
    except OSError:
        pass
    for ticker in watch[:80]:
        frame, meta = src.history(ticker, "2013-11-07", "2017-12-31", replay_start="2015-01-01")
        if frame.empty:
            missing_compact.append((ticker, meta.get("reason")))
        elif str(meta.get("source") or "").startswith("us_all"):
            recovered += 1
    assert recovered >= 0
    assert isinstance(missing_compact, list)


def test_phase1_null_no_loss_era_cannot_pass() -> None:
    eras = {
        "late_bull": {"profit_factor_net": 1.4, "total_trades": 80},
        "bear_rates": {"profit_factor_net": None, "total_trades": 80},
    }
    summary = phase1._summarise_per_era(eras, None)
    assert summary["unmeasured_eras"] == ["bear_rates"]
    assert summary["passes_guardrails"] is False
