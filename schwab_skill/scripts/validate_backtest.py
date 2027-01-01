#!/usr/bin/env python3
"""
Backtest-driven validation: run backtest, save results, compare to previous run.

Run before enabling new params or periodically to validate strategy.
Usage: python scripts/validate_backtest.py [--warn-on-regression]

``--fixtures`` replays a small synthetic universe from a temp directory instead.
It needs no network, tokens or ``.env``, finishes in seconds, and never reads or
writes the stored results. It proves the replay path runs, not that there is edge.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
RESULTS_FILE = SKILL_DIR / ".backtest_results.json"

# Same cost assumptions for the stored run and the fixture run.
REPLAY_COSTS: dict[str, float] = {
    "slippage_bps_per_side": 15.0,
    "fee_per_share": 0.005,
    "min_fee_per_order": 1.0,
    "max_adv_participation": 0.02,
}

FIXTURE_HISTORY_START = "2021-06-01"
FIXTURE_START = "2023-03-01"
FIXTURE_END = "2024-03-29"
FIXTURE_TICKERS = ("FXAAA", "FXBBB", "FXCCC", "FXDDD", "FXEEE", "FXFFF")


def load_previous() -> dict | None:
    if not RESULTS_FILE.exists():
        return None
    try:
        return json.loads(RESULTS_FILE.read_text())
    except Exception:
        return None


def save_results(result: dict) -> None:
    out = {
        "run_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "total_trades": result.get("total_trades", 0),
        "win_rate": result.get("win_rate", 0),
        "win_rate_net": result.get("win_rate_net", 0),
        "avg_return_pct": result.get("avg_return_pct", 0),
        "avg_return_net_pct": result.get("avg_return_net_pct", 0),
        "total_return_pct": result.get("total_return_pct", 0),
        "total_return_net_pct": result.get("total_return_net_pct", 0),
        "max_drawdown_net_pct": result.get("max_drawdown_net_pct", 0),
        "findings": result.get("findings", ""),
    }
    RESULTS_FILE.write_text(json.dumps(out, indent=2))
    print(f"Results saved to {RESULTS_FILE}")


def _fixture_bars(seed: int, drift: float) -> Any:
    """Deterministic daily bars: a drifting walk with volume dry-ups and a late fade."""
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(FIXTURE_HISTORY_START, FIXTURE_END, name="date")
    n = len(idx)
    steps = rng.normal(drift, 0.009, n)
    steps[int(n * 0.88) :] -= 2.5 * drift
    close = 40.0 * np.exp(np.cumsum(steps))
    open_ = np.concatenate([[close[0]], close[:-1]]) * (1.0 + rng.normal(0.0, 0.001, n))
    high = np.maximum(open_, close) * (1.0 + rng.uniform(0.0, 0.002, n))
    low = np.minimum(open_, close) * (1.0 - rng.uniform(0.0, 0.002, n))
    volume = rng.uniform(1.5e6, 2.5e6, n)
    for k in range(0, n, 30):
        volume[k : k + 12] *= 0.5
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=idx)


def write_fixture_universe(root: Path) -> tuple[Path, Path]:
    """Write synthetic bars and a resolved sector map. Returns (skill_dir, price_cache_dir)."""
    from sector_strength import SECTOR_CACHE_FILE, SECTOR_ETFS

    skill_dir, cache_dir = root / "skill", root / "prices"
    skill_dir.mkdir(parents=True)
    cache_dir.mkdir()
    etfs = sorted(SECTOR_ETFS)
    for i, ticker in enumerate(FIXTURE_TICKERS):
        _fixture_bars(100 + i, 0.0016).to_parquet(cache_dir / f"{ticker}.parquet")
    for i, symbol in enumerate([*etfs, "SPY", "IWM"]):
        _fixture_bars(500 + i, 0.0006).to_parquet(cache_dir / f"{symbol}.parquet")
    # An unmapped ticker is looked up through yfinance, so every fixture name is mapped.
    mapping = {ticker: etfs[i % len(etfs)] for i, ticker in enumerate(FIXTURE_TICKERS)}
    (skill_dir / SECTOR_CACHE_FILE).write_text(
        json.dumps({"sector_etf_by_ticker": mapping, "unresolved": []}), encoding="utf-8"
    )
    return skill_dir, cache_dir


def run_fixture_backtest() -> dict[str, Any]:
    """Run the real replay on synthetic bars. Any history request outside them raises."""
    import backtest

    def _no_remote(symbol: str, start_date: str, end_date: str, schwab_auth: Any = None) -> Any:
        raise RuntimeError(f"fixture replay asked for remote history: {symbol} {start_date}..{end_date}")

    original = backtest._fetch_remote_history
    with tempfile.TemporaryDirectory(prefix="validate-backtest-") as tmp:
        skill_dir, cache_dir = write_fixture_universe(Path(tmp))
        backtest._fetch_remote_history = _no_remote
        try:
            return backtest.run_backtest(
                list(FIXTURE_TICKERS),
                start_date=FIXTURE_START,
                end_date=FIXTURE_END,
                skill_dir=skill_dir,
                env_overrides={
                    "BACKTEST_PRICE_SOURCE": "default",
                    "BACKTEST_PRICE_CACHE_DIR": str(cache_dir),
                    "SCHWAB_ONLY_DATA": "true",
                    "PEAD_DATA_PROVIDER": "off",
                    "LIQUID_OVERLAY_MODE": "off",
                },
                **REPLAY_COSTS,
            )
        finally:
            backtest._fetch_remote_history = original


def fixture_errors(result: dict[str, Any]) -> list[str]:
    """Reasons the fixture replay did not exercise the path it is meant to."""
    errors: list[str] = []
    if int(result.get("total_trades", 0) or 0) <= 0:
        errors.append("no trades: the replay did not reach entries and exits")
    integrity = result.get("data_integrity") or {}
    total = int(integrity.get("history_fetch_total", 0) or 0)
    hits = int(integrity.get("history_cache_hit", 0) or 0)
    if total != len(FIXTURE_TICKERS) or hits != total:
        errors.append(f"fixture bars not used: {hits} cache hits, {total} fetches, {len(FIXTURE_TICKERS)} tickers")
    return errors


def _print_result(result: dict[str, Any]) -> None:
    print("\n--- BACKTEST RESULTS ---")
    for k, v in result.items():
        if k not in ("trades_sample", "findings"):
            print(f"  {k}: {v}")
    print("\n--- FINDINGS ---")
    print(result.get("findings", ""))


def _run_fixture_validation() -> int:
    print("Running backtest on synthetic fixtures (not evidence of edge)...")
    started = time.perf_counter()
    result = run_fixture_backtest()
    _print_result(result)
    print(f"\nFixture replay finished in {time.perf_counter() - started:.1f}s. Stored results were not touched.")
    errors = fixture_errors(result)
    for error in errors:
        print(f"FAIL: {error}")
    return 1 if errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run backtest and validate")
    parser.add_argument("--warn-on-regression", action="store_true", help="Exit 1 if metrics regress vs previous")
    parser.add_argument("--tickers", type=int, default=40, help="Number of tickers to test")
    parser.add_argument("--start", default="2015-01-01", help="Backtest start date")
    parser.add_argument("--promotion", action="store_true", help="Enforce promotion-grade net-performance gates.")
    parser.add_argument(
        "--promotion-max-fallback-ratio",
        type=float,
        default=0.25,
        help="Maximum allowed fallback provider share in promotion mode.",
    )
    parser.add_argument(
        "--promotion-min-primary-ratio",
        type=float,
        default=0.50,
        help="Minimum required primary-provider share in promotion mode.",
    )
    parser.add_argument(
        "--fixtures",
        action="store_true",
        help="Fast offline replay on synthetic bars. Does not read or write the stored results.",
    )
    args = parser.parse_args()
    if args.fixtures and (args.promotion or args.warn_on_regression):
        parser.error("--fixtures is synthetic and cannot be used with --promotion or --warn-on-regression")

    sys.path.insert(0, str(SKILL_DIR))
    if args.fixtures:
        return _run_fixture_validation()
    from backtest import run_backtest

    tickers = [
        "AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA", "JPM", "V", "UNH",
        "HD", "PG", "MA", "DIS", "BAC", "XOM", "CVX", "KO", "PEP", "WMT",
        "IBM", "ORCL", "CRM", "ADBE", "NFLX", "INTC", "AMD", "QCOM", "TXN", "AVGO",
        "CSCO", "ACN", "NOW", "INTU", "AMAT", "LRCX", "KLAC", "MU", "SBUX", "NKE",
    ][: args.tickers]

    print("Running backtest...")
    result = run_backtest(
        tickers,
        start_date=args.start,
        **REPLAY_COSTS,
    )

    _print_result(result)

    prev = load_previous()
    save_results(result)

    if args.warn_on_regression and prev and "run_at" in prev:
        prev_win = prev.get("win_rate", 0)
        prev_ret = prev.get("total_return_net_pct", prev.get("total_return_pct", 0))
        curr_win = result.get("win_rate", 0)
        curr_ret = result.get("total_return_net_pct", result.get("total_return_pct", 0))
        if curr_win < prev_win - 5 or curr_ret < prev_ret - 10:
            print(f"\nWARNING: Metrics regressed. Win: {prev_win}% -> {curr_win}%, Return: {prev_ret}% -> {curr_ret}%")
            return 1

    if args.promotion:
        errors: list[str] = []
        if int(result.get("total_trades", 0) or 0) < 150:
            errors.append(f"total_trades {int(result.get('total_trades', 0) or 0)} < 150")
        pf_raw = result.get("profit_factor_net")
        if pf_raw is None:
            errors.append("profit_factor_net missing — empty books are not a measured profit factor")
        elif float(pf_raw) < 1.05:
            errors.append(f"profit_factor_net {float(pf_raw):.3f} < 1.050")
        if float(result.get("max_drawdown_net_pct", 0.0) or 0.0) < -45.0:
            errors.append(f"max_drawdown_net_pct {float(result.get('max_drawdown_net_pct', 0.0) or 0.0):.2f}% < -45.00%")
        if float(result.get("win_rate_net", 0.0) or 0.0) < 50.0:
            errors.append(f"win_rate_net {float(result.get('win_rate_net', 0.0) or 0.0):.2f}% < 50.00%")
        data_integrity = result.get("data_integrity") or {}
        total_hist = int(data_integrity.get("history_fetch_total", 0) or 0)
        fallback_hist = int(data_integrity.get("history_fallback_used", 0) or 0)
        primary_hist = int(data_integrity.get("history_provider_schwab", 0) or 0)
        if total_hist > 0:
            fallback_ratio = float(fallback_hist) / float(total_hist)
            primary_ratio = float(primary_hist) / float(total_hist)
            if fallback_ratio > float(args.promotion_max_fallback_ratio):
                errors.append(
                    "fallback_ratio_too_high:"
                    f"{fallback_ratio:.3f}>{float(args.promotion_max_fallback_ratio):.3f}"
                )
            if primary_ratio < float(args.promotion_min_primary_ratio):
                errors.append(
                    "primary_ratio_too_low:"
                    f"{primary_ratio:.3f}<{float(args.promotion_min_primary_ratio):.3f}"
                )
        score_stack = result.get("score_stack_metrics") or {}
        rank_metrics = score_stack.get("rank_score") or {}
        rank_auc = rank_metrics.get("auc_upside")
        if rank_auc is not None and float(rank_auc) < 0.51:
            errors.append(f"rank_auc_upside {float(rank_auc):.4f} < 0.5100")
        pcal = score_stack.get("p_up_calibrated") or {}
        brier = pcal.get("brier")
        if brier is not None and float(brier) > 0.255:
            errors.append(f"p_up_brier {float(brier):.4f} > 0.2550")
        if errors:
            print("\nFAIL: promotion backtest gates not met:")
            for e in errors:
                print(f"  - {e}")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
