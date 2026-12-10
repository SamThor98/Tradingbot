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
