"""Driver-study memo: path identity, mid-compute mutation, and cache eligibility."""

from __future__ import annotations

import json
import os
import shutil
import threading
import time
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from core.driver_study_cache import BoundedStudyMemo, compact_source_identity
from core.driver_study_delivery import deliver_driver_study_payload, deliver_industry_study_payload
from core.driver_study_service import (
    build_driver_study_payload,
    build_industry_study_payload,
    driver_source_tickers,
    reset_study_memos,
)
from core.driver_study_sources import ALLOWLIST, SECTOR_ETF_TICKERS

COMPACT_DIR = Path(__file__).resolve().parents[2] / "data" / "eodhd" / "compact"
JOIN_TIMEOUT_SEC = 15.0


def _write_bars(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(path, index=False)


def _session_rows(start: date, n: int, px0: float, drift: float, shock: float = 0.0) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    day = start
    price = px0
    written = 0
    while written < n:
        if day.weekday() < 5:
            phase = (written * (3 + int(abs(shock) * 10))) % 11
            wave = shock * ((phase - 5) * 0.0015)
            price = price * (1.0 + drift + wave)
            rows.append(
                {
                    "date": day.isoformat(),
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "volume": 1000,
                    "adjusted_close": price,
                }
            )
            written += 1
        day += timedelta(days=1)
    return rows


def _seed_driver_cache(root: Path, *, n: int = 320) -> Path:
    compact = root / "compact"
    start = date(2024, 1, 2)
    files = {
        "SPY": (100.0, 0.0010, 0.2),
        "XLE": (80.0, 0.0014, 1.0),
        "CVX": (90.0, 0.0015, 1.3),
        "XOM": (85.0, 0.0013, 0.8),
        "CAT": (75.0, 0.0008, 0.3),
        "GE": (60.0, 0.0006, -0.2),
        "WMT": (55.0, 0.0004, 0.1),
    }
    for ticker, (px0, drift, shock) in files.items():
        folder = compact / ("eod_extra" if ticker in {"SPY", "XLE"} else "eod")
        _write_bars(folder / f"{ticker}.parquet", _session_rows(start, n, px0, drift, shock))
    return compact


def _month_end_rows(year: int, month: int, close: float) -> dict[str, object]:
    if month == 12:
        stamp = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        stamp = date(year, month + 1, 1) - timedelta(days=1)
    return {
        "date": stamp.isoformat(),
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 1000,
        "adjusted_close": close,
    }


def _seed_industry_cache(root: Path) -> Path:
    compact = root / "compact"
    months: list[tuple[int, int]] = []
    year, month = 2023, 1
    for _ in range(30):
        months.append((year, month))
        month += 1
        if month == 13:
            month = 1
            year += 1
    for idx, ticker in enumerate(SECTOR_ETF_TICKERS):
        rows = []
        close = 50.0 + idx
        for year, month in months:
            close *= 1.01 + (idx * 0.0005)
            rows.append(_month_end_rows(year, month, close))
        _write_bars(compact / "eod_extra" / f"{ticker}.parquet", rows)
    spy_rows = [_month_end_rows(year, month, 100.0 + i) for i, (year, month) in enumerate(months)]
    _write_bars(compact / "eod_extra" / "SPY.parquet", spy_rows)
    return compact


def _stable_payload(payload: dict[str, Any]) -> dict[str, Any]:
    cloned = json.loads(json.dumps(payload))
    compute = cloned.get("compute")
    if isinstance(compute, dict):
        compute.pop("elapsed_sec", None)
    return cloned


def _join_all(threads: list[threading.Thread], timeout: float = JOIN_TIMEOUT_SEC) -> None:
    deadline = time.monotonic() + timeout
    for thread in threads:
        remaining = deadline - time.monotonic()
        thread.join(max(0.0, remaining))
        assert not thread.is_alive(), "concurrent study request exceeded join timeout"


@pytest.fixture(autouse=True)
def _clear_memos() -> Iterator[None]:
    reset_study_memos()
    yield
    reset_study_memos()


def test_driver_source_tickers_are_allowlisted_reads_only() -> None:
    tickers = driver_source_tickers()
    assert tickers
    assert set(tickers) <= set(ALLOWLIST)
    assert "SPY" in tickers
    assert "XLE" in tickers
    assert "USO" in tickers
    assert "COP" not in tickers
    assert "EOG" not in tickers
    assert "VLO" not in tickers
    assert "DAL" not in tickers


def test_warm_payload_matches_cold_and_full_export_keeps_rolling(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    cold = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    warm = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    fresh = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=False)
    assert cold["status"] == "ok"
    assert warm == cold
    assert _stable_payload(warm) == _stable_payload(fresh)
    full = deliver_driver_study_payload(warm, view="full")
    summary = deliver_driver_study_payload(warm, view="summary")
    assert full["compute"]["rolling_exported"] == "full"
    for raw, exported in zip(warm["exposures"], full["exposures"], strict=True):
        assert exported["rolling"] == raw["rolling"]
        assert exported["rolling_n"] == len(raw["rolling"])
        assert exported["coefficient"] == raw["coefficient"]
    for exported, compact_row in zip(full["exposures"], summary["exposures"], strict=True):
        assert compact_row["coefficient"] == exported["coefficient"]
        assert compact_row["n"] == exported["n"]
        assert compact_row["sample_start"] == exported["sample_start"]
        assert compact_row["sample_end"] == exported["sample_end"]
        full_count = compact_row.get("rolling_full_count", len(exported["rolling"]))
        assert full_count == len(exported["rolling"])
        display_count = compact_row.get("rolling_display_count", len(compact_row.get("rolling") or []))
        assert display_count <= full_count
        if full_count > 320:
            assert display_count <= 320
            assert display_count < full_count


def test_source_mutation_invalidates_cached_driver_payload(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    first = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    cvx_first = next(row["coefficient"] for row in first["exposures"] if row["ticker"] == "CVX")
    mutated = _session_rows(date(2024, 1, 2), 320, 90.0, 0.0002, -2.8)
    _write_bars(compact / "eod" / "CVX.parquet", mutated)
    second = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    cvx_second = next(row["coefficient"] for row in second["exposures"] if row["ticker"] == "CVX")
    uncached = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=False)
    assert cvx_second != cvx_first
    assert _stable_payload(second) == _stable_payload(uncached)


def test_same_bytes_higher_priority_path_changes_identity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    before = compact_source_identity(compact, driver_source_tickers())
    assert before is not None
    cvx_before = next(row for row in before[1] if row[0] == "CVX")
    assert cvx_before[1] == "eod/CVX.parquet"
    first = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert first["status"] == "ok"
    extra = compact / "eod_extra" / "CVX.parquet"
    extra.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(compact / "eod" / "CVX.parquet", extra)
    after = compact_source_identity(compact, driver_source_tickers())
    assert after is not None
    cvx_after = next(row for row in after[1] if row[0] == "CVX")
    assert cvx_after[1] == "eod_extra/CVX.parquet"
    assert cvx_after[2] == cvx_before[2]
    assert after != before
    calls = {"n": 0}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload

    def _wrapped(**kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        return original(**kwargs)

    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _wrapped)
    second = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert calls["n"] == 1
    assert second["status"] == "ok"
    assert second["exposures"][0]["coefficient"] == first["exposures"][0]["coefficient"]


def test_daily_weekly_and_as_of_do_not_cross_keys(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    daily = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    weekly = build_driver_study_payload(frequency="weekly", as_of="2025-03-31", data_scope=scope, use_cache=True)
    earlier = build_driver_study_payload(frequency="daily", as_of="2025-01-31", data_scope=scope, use_cache=True)
    assert daily["frequency"] == "daily"
    assert weekly["frequency"] == "weekly"
    assert earlier["as_of"] == "2025-01-31"
    assert daily["as_of"] == "2025-03-31"
    daily_n = next(row["n"] for row in daily["exposures"] if row["ticker"] == "CVX")
    weekly_n = next(row["n"] for row in weekly["exposures"] if row["ticker"] == "CVX")
    earlier_end = next(row["sample_end"] for row in earlier["exposures"] if row["ticker"] == "CVX")
    daily_end = next(row["sample_end"] for row in daily["exposures"] if row["ticker"] == "CVX")
    assert daily_n != weekly_n
    assert earlier_end != daily_end
    again = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert again["frequency"] == "daily"
    assert again["as_of"] == "2025-03-31"
    assert next(row["n"] for row in again["exposures"] if row["ticker"] == "CVX") == daily_n


def test_industry_parameters_do_not_cross_keys(tmp_path: Path) -> None:
    compact = _seed_industry_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    base = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=12,
        skip=1,
        trading_cost_bps=10,
        annual_borrow_bps=50,
        as_of="2025-06-30",
        data_scope=scope,
        use_cache=True,
    )
    other = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=6,
        skip=1,
        trading_cost_bps=10,
        annual_borrow_bps=50,
        as_of="2025-06-30",
        data_scope=scope,
        use_cache=True,
    )
    assert base["ok"] is True
    assert other["ok"] is True
    assert base["form"]["lookback"] == 12
    assert other["form"]["lookback"] == 6
    assert base["summary"]["ending_equity_net"] != other["summary"]["ending_equity_net"]
    warm = build_industry_study_payload(
        dataset="local_sector_etf_proxy",
        signal="momentum",
        lookback=12,
        skip=1,
        trading_cost_bps=10,
        annual_borrow_bps=50,
        as_of="2025-06-30",
        data_scope=scope,
        use_cache=True,
    )
    full = deliver_industry_study_payload(warm, view="full")
    summary = deliver_industry_study_payload(warm, view="summary")
    assert warm["form"]["lookback"] == 12
    assert warm["summary"]["ending_equity_net"] == base["summary"]["ending_equity_net"]
    assert full["summary"]["ending_equity_net"] == warm["summary"]["ending_equity_net"]
    assert summary["industry"]["result"]["ending_equity_net"] == warm["summary"]["ending_equity_net"]


def test_invalid_inputs_are_not_cached_as_success(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    bad_freq = build_driver_study_payload(frequency="hourly", as_of="2025-03-31", data_scope=scope, use_cache=True)
    bad_as_of = build_driver_study_payload(
        frequency="daily", as_of="2025-03-31 extra", data_scope=scope, use_cache=True
    )
    bad_industry = build_industry_study_payload(dataset="csv", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert bad_freq["status"] == "invalid"
    assert bad_as_of["status"] == "invalid"
    assert bad_industry["status"] == "invalid"
    ok = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert ok["status"] == "ok"
    assert ok["frequency"] == "daily"


def test_concurrent_requests_single_flight(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    calls = {"n": 0}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload

    def _wrapped(**kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        time.sleep(0.15)
        return original(**kwargs)

    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _wrapped)
    results: list[dict[str, Any]] = []
    errors: list[BaseException] = []

    def _worker() -> None:
        try:
            results.append(
                build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
            )
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    _join_all(threads)
    assert errors == []
    assert calls["n"] == 1
    assert len(results) == 4
    first = results[0]
    for payload in results[1:]:
        assert payload["as_of"] == first["as_of"]
        assert payload["frequency"] == first["frequency"]
        assert [row["coefficient"] for row in payload["exposures"]] == [
            row["coefficient"] for row in first["exposures"]
        ]


def test_mutation_during_compute_never_returns_mixed_payload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload
    calls = {"n": 0}

    def _wrapped(**kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        payload = original(**kwargs)
        if calls["n"] == 1:
            mutated = _session_rows(date(2024, 1, 2), 320, 90.0, 0.0002, -2.8)
            _write_bars(compact / "eod" / "CVX.parquet", mutated)
        return payload

    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _wrapped)
    results: list[dict[str, Any]] = []
    errors: list[BaseException] = []

    def _worker() -> None:
        try:
            results.append(
                build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
            )
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker) for _ in range(3)]
    for thread in threads:
        thread.start()
    _join_all(threads)
    assert errors == []
    assert len(results) == 3
    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", original)
    reset_study_memos()
    fresh = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=False)
    for payload in results:
        if payload.get("reason") == "source_identity_changed_during_compute":
            assert payload["ok"] is False
            assert payload["exposures"] == []
            continue
        assert payload["status"] == "ok"
        assert _stable_payload(payload) == _stable_payload(fresh)
        mixed_first = next(row["coefficient"] for row in payload["exposures"] if row["ticker"] == "CVX")
        fresh_cvx = next(row["coefficient"] for row in fresh["exposures"] if row["ticker"] == "CVX")
        assert mixed_first == fresh_cvx


def test_bound_hit_and_unreadable_are_not_cached(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    monkeypatch.setattr("core.driver_study_service.COLD_COMPUTE_BUDGET_SEC", 0.0)
    calls = {"n": 0}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload

    def _count(**kwargs: Any) -> dict[str, Any]:
        calls["n"] += 1
        return original(**kwargs)

    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _count)
    first = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    second = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert first["compute"]["bound_hit"] is True
    assert second["compute"]["bound_hit"] is True
    assert calls["n"] == 2
    monkeypatch.setattr("core.driver_study_service.COLD_COMPUTE_BUDGET_SEC", 45.0)
    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", original)
    reset_study_memos()

    from core import driver_study_service as service

    real_load = service.load_driver_study_daily_bars
    seen = {"n": 0}

    def _flaky(ticker: str, **kwargs: Any) -> dict[str, Any]:
        payload = real_load(ticker, **kwargs)
        if ticker == "CVX" and seen["n"] == 0:
            seen["n"] += 1
            broken = dict(payload)
            broken["status"] = "unavailable"
            broken["reason"] = "local_cache_unreadable"
            broken["dates"] = []
            broken["values"] = []
            return broken
        return payload

    monkeypatch.setattr(service, "load_driver_study_daily_bars", _flaky)
    unread = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    recovered = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert unread["status"] != "ok"
    assert recovered["status"] == "ok"
    assert any(row.get("coefficient") is not None for row in recovered["exposures"])


def test_returned_payload_mutation_does_not_poison_cache(tmp_path: Path) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    first = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    first["exposures"][0]["coefficient"] = 999.0
    second = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert second["exposures"][0]["coefficient"] != 999.0


def test_memo_bounds_completed_and_inflight_keys(tmp_path: Path) -> None:
    memo = BoundedStudyMemo(max_entries=2, max_inflight=1, slot_wait_sec=0.2, flight_wait_sec=2.0)
    memo.get_or_compute(("a",), lambda: {"k": "a"})
    memo.get_or_compute(("b",), lambda: {"k": "b"})
    memo.get_or_compute(("c",), lambda: {"k": "c"})
    recomputed = {"n": 0}

    def _again() -> dict[str, str]:
        recomputed["n"] += 1
        return {"k": "a"}

    payload = memo.get_or_compute(("a",), _again)
    assert payload["k"] == "a"
    assert recomputed["n"] == 1

    started = threading.Event()
    release = threading.Event()

    def _slow() -> dict[str, str]:
        started.set()
        release.wait(2.0)
        return {"k": "slow"}

    leader_result: list[dict[str, Any]] = []

    def _leader() -> None:
        leader_result.append(memo.get_or_compute(("slow",), _slow))

    thread = threading.Thread(target=_leader)
    thread.start()
    assert started.wait(2.0)
    blocked = memo.get_or_compute(
        ("other",),
        lambda: {"k": "other"},
        fail_closed_fn=lambda reason: {"k": reason, "status": "unknown"},
    )
    assert blocked["status"] == "unknown"
    assert blocked["k"] == "inflight_key_bound"
    release.set()
    thread.join(JOIN_TIMEOUT_SEC)
    assert not thread.is_alive()
    assert leader_result[0]["k"] == "slow"

    compact = _seed_driver_cache(tmp_path)
    before = compact_source_identity(compact, ("USO", "XLE", "SPY", "CVX"))
    assert before is not None
    assert before[0] == str(compact.resolve())
    assert before[1][0] == ("USO", None, None)
    (compact / "eod" / "CVX.parquet").unlink()
    after = compact_source_identity(compact, ("USO", "XLE", "SPY", "CVX"))
    assert after is not None
    assert after != before
    assert after[1][-1][0] == "CVX"
    assert after[1][-1][1] is None
    assert after[1][-1][2] is None


def test_present_compact_dir_identity_none_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    compute_calls = {"n": 0}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload

    def _count(**kwargs: Any) -> dict[str, Any]:
        compute_calls["n"] += 1
        return original(**kwargs)

    monkeypatch.setattr("core.driver_study_service.compact_source_identity", lambda *_args, **_kwargs: None)
    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _count)
    cached = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    uncached = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=False)
    industry = build_industry_study_payload(as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert cached["reason"] == "source_identity_unavailable"
    assert cached["ok"] is False
    assert cached["exposures"] == []
    assert uncached["reason"] == "source_identity_unavailable"
    assert uncached["exposures"] == []
    assert industry["reason"] == "source_identity_unavailable"
    assert industry.get("result") is None
    assert compute_calls["n"] == 0
    assert "CVX" not in json.dumps(cached)


def test_identity_good_changed_then_none_returns_no_measurements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    compact = _seed_driver_cache(tmp_path)
    scope = {"compact_dir": str(compact)}
    good = compact_source_identity(compact, driver_source_tickers())
    assert good is not None
    changed_rows = tuple((ticker, relpath, ("0" * 64 if digest else digest)) for ticker, relpath, digest in good[1])
    changed = (good[0], changed_rows)
    calls = {"n": 0}
    compute_calls = {"n": 0}
    original = __import__("core.driver_study_service", fromlist=["_run_driver_study_payload"])._run_driver_study_payload

    def _identity(_compact_dir: Any, _tickers: Any) -> Any:
        calls["n"] += 1
        if calls["n"] <= 2:
            return good
        if calls["n"] == 3:
            return changed
        return None

    def _count(**kwargs: Any) -> dict[str, Any]:
        compute_calls["n"] += 1
        return original(**kwargs)

    monkeypatch.setattr("core.driver_study_service.compact_source_identity", _identity)
    monkeypatch.setattr("core.driver_study_service._run_driver_study_payload", _count)
    payload = build_driver_study_payload(frequency="daily", as_of="2025-03-31", data_scope=scope, use_cache=True)
    assert payload["reason"] == "source_identity_unavailable"
    assert payload["ok"] is False
    assert payload["status"] == "unknown"
    assert payload["exposures"] == []
    assert compute_calls["n"] == 1
    assert "coefficient" not in json.dumps(payload)


def test_missing_compact_dir_scope_keeps_unavailable_compute(tmp_path: Path) -> None:
    payload = build_driver_study_payload(
        frequency="daily",
        as_of="2025-03-31",
        data_scope={},
        use_cache=True,
    )
    assert payload.get("reason") != "source_identity_unavailable"
    assert payload["status"] in {"unknown", "unavailable", "partial"}
    measured = [row for row in payload.get("exposures") or [] if row.get("coefficient") is not None]
    assert measured == []


@pytest.mark.skipif(
    os.environ.get("DRIVER_STUDY_ACTUAL_CACHE") != "1" or not COMPACT_DIR.is_dir(),
    reason="actual compact regression is opt-in via DRIVER_STUDY_ACTUAL_CACHE=1",
)
def test_actual_compact_daily_weekly_industry_cache_match() -> None:
    scope = {"compact_dir": str(COMPACT_DIR)}
    identity = compact_source_identity(COMPACT_DIR, driver_source_tickers())
    assert identity is not None
    assert identity[0] == str(COMPACT_DIR.resolve())
    hashed = {row[0]: row[2] for row in identity[1] if row[2]}
    assert hashed
    daily_cold = build_driver_study_payload(frequency="daily", as_of="2026-12-29", data_scope=scope, use_cache=True)
    daily_warm = build_driver_study_payload(frequency="daily", as_of="2026-12-29", data_scope=scope, use_cache=True)
    daily_fresh = build_driver_study_payload(frequency="daily", as_of="2026-12-29", data_scope=scope, use_cache=False)
    weekly = build_driver_study_payload(frequency="weekly", as_of="2026-12-29", data_scope=scope, use_cache=True)
    industry = build_industry_study_payload(as_of="2026-12-29", data_scope=scope, use_cache=True)
    industry_warm = build_industry_study_payload(as_of="2026-12-29", data_scope=scope, use_cache=True)
    assert daily_cold["status"] == "ok"
    assert daily_warm == daily_cold
    assert _stable_payload(daily_warm) == _stable_payload(daily_fresh)
    assert weekly["frequency"] == "weekly"
    full = deliver_driver_study_payload(daily_warm, view="full")
    summary = deliver_driver_study_payload(daily_warm, view="summary")
    for raw, exported, compact_row in zip(
        daily_warm["exposures"], full["exposures"], summary["exposures"], strict=True
    ):
        assert exported["rolling"] == raw["rolling"]
        assert len(exported["rolling"]) == raw["rolling_n"]
        assert compact_row["coefficient"] == exported["coefficient"]
        assert compact_row["rolling_full_count"] == len(exported["rolling"])
        assert compact_row["rolling_display_count"] <= 320
        assert compact_row["rolling_display_count"] < compact_row["rolling_full_count"]
    assert industry["ok"] is True
    assert industry_warm["summary"]["ending_equity_net"] == industry["summary"]["ending_equity_net"]
    identity_after = compact_source_identity(COMPACT_DIR, driver_source_tickers())
    assert identity_after == identity
