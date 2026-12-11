import numpy as np
import pandas as pd

from research.stage2_breakout_v2 import find_retest, group_stage2_table, hvn_levels, stage2_flags


def test_hvn_levels_pick_volume_peaks_only() -> None:
    # baseline volume across the whole range, two heavy shelves, a slope with no peak
    high = np.array([21.0] * 40 + [11.0] * 20 + [21.0] * 20)
    low = np.array([10.0] * 40 + [10.0] * 20 + [20.0] * 20)
    vol = np.array([100.0] * 40 + [1000.0] * 20 + [1000.0] * 20)
    levels = hvn_levels(high, low, vol, bins=22, percentile=70)
    assert levels and all(10.0 <= x <= 11.0 or 20.0 <= x <= 21.0 for x in levels)
    assert any(10.0 <= x <= 11.0 for x in levels) and any(20.0 <= x <= 21.0 for x in levels)


def _series(closes, lows, vols, avg):
    return np.array(closes, float), np.array(lows, float), np.array(vols, float), np.full(len(closes), avg)


def test_retest_signal_cancel_and_volume_rule() -> None:
    close, low, vol, avg = _series([105, 104, 102, 103], [100, 103, 101, 102], [300, 200, 50, 50], 100)
    assert find_retest(
        t=0, close=close, low=low, volume=vol, vol_avg=avg, base_high=100.0, support=None, days=15, band=0.02
    ) == ("signal", 2, "base_high")
    close, low, vol, avg = _series([105, 99, 103], [100, 98, 101], [300, 50, 50], 100)
    assert (
        find_retest(
            t=0, close=close, low=low, volume=vol, vol_avg=avg, base_high=100.0, support=None, days=15, band=0.02
        )[0]
        == "cancelled"
    )
    close, low, vol, avg = _series([105, 104, 104], [100, 101, 101], [300, 150, 150], 100)
    assert (
        find_retest(
            t=0, close=close, low=low, volume=vol, vol_avg=avg, base_high=100.0, support=None, days=15, band=0.02
        )[0]
        == "none"
    )


def test_group_index_uses_only_point_in_time_members() -> None:
    idx = pd.bdate_range("2020-01-01", periods=300)
    up = pd.Series(np.linspace(10, 30, 300), index=idx)
    down = pd.Series(np.linspace(30, 10, 300), index=idx)
    closes = pd.DataFrame({f"U{i}": up for i in range(5)} | {f"D{i}": down for i in range(5)})
    members = pd.DataFrame(True, index=idx, columns=closes.columns)
    members.loc[:, [f"D{i}" for i in range(5)]] = False
    sic = {c: "3571" for c in closes.columns}
    f3, n3, _, _ = group_stage2_table(closes, members, sic)
    assert int(n3["357"].iloc[-1]) == 5
    assert bool(f3["357"].iloc[-1])
    assert bool(stage2_flags(up).iloc[-1]) and not bool(stage2_flags(down).iloc[-1])


def test_v3_catalyst_stand_in_and_no_extension_cap() -> None:
    from research.paper_book_clean_replay import _features
    from research.stage2_breakout_v2 import Stage2V2Spec, new_stats, stage2_v2_signals

    n = 420
    idx = pd.bdate_range("2020-01-01", periods=n)
    close = np.linspace(20.0, 40.0, n)
    close[250:350] = 40.0 + 0.6 * np.sin(np.arange(100) / 6.0)  # base
    close[350:] = 41.0 + np.arange(n - 350) * 0.05
    frame = pd.DataFrame(
        {"open": close, "high": close * 1.004, "low": close * 0.996, "close": close, "volume": 3_000_000.0}, index=idx
    )
    t = 400
    frame.iloc[t, frame.columns.get_loc("close")] = 56.0  # strong breakout, extended vs 50-day
    frame.iloc[t, frame.columns.get_loc("high")] = 56.1
    frame.iloc[t, frame.columns.get_loc("low")] = 52.0
    frame.iloc[t, frame.columns.get_loc("open")] = 53.0
    frame.iloc[t, frame.columns.get_loc("volume")] = 12_000_000.0
    feat = _features(frame)
    base = dict(
        use_fundamentals=False, tailwind="none", min_dollar_volume=0.0, min_bars=0, max_daily_move=0.99, min_high_age=0
    )
    window = (idx[0].date(), None)

    def run(spec):
        stats = new_stats()
        out = stage2_v2_signals(
            feat, spec, symbol="X", fundamentals=None, allows=lambda *_: True, window=window, stats=stats, tailwind=None
        )
        return out, stats

    out, stats = run(Stage2V2Spec(**base))
    assert stats["failed_extension"] >= 1 and not out  # v2 cap blocks the extended breakout
    out, stats = run(Stage2V2Spec(**base, max_extension=None))
    assert idx[t].date() in out
    # catalyst: the breakout day itself is a >=8% close on 4x volume, so it counts
    out, stats = run(Stage2V2Spec(**base, max_extension=None, catalyst_days=20))
    assert idx[t].date() in out and stats["failed_catalyst"] == 0
    frame.iloc[t, frame.columns.get_loc("volume")] = 4_500_000.0  # 1.5x but under 3x
    feat = _features(frame)
    out, stats = run(Stage2V2Spec(**base, max_extension=None, catalyst_days=20))
    assert not out and stats["failed_catalyst"] >= 1


def test_v4_config_is_v3_minus_the_clean_base_rule() -> None:
    from dataclasses import asdict

    from research.stage2_v4_config import FORWARD_START, STAGE2_V4
    from scripts.run_stage2_breakout_v3_us_all import MAIN as V3

    a, b = asdict(V3), asdict(STAGE2_V4)
    diff = {k for k in a if a[k] != b[k]}
    assert diff == {"name", "max_daily_move"}
    assert STAGE2_V4.max_daily_move is None and STAGE2_V4.max_depth == 0.60 and STAGE2_V4.max_extension is None
    assert FORWARD_START.isoformat() == "2026-12-11"
