from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from research.three_minds_paper import (
    FILL_MODEL,
    FORWARD_START,
    METHODOLOGY_VERSION,
    empty_snapshot,
    read_snapshot,
    write_snapshot,
)
from scripts.update_us_all_session import append_bar, split_ratio


def test_forward_start_is_after_the_scored_holdout() -> None:
    assert FORWARD_START == date(2026, 12, 21)


def test_missing_snapshot_is_waiting(tmp_path: Path) -> None:
    payload = read_snapshot(tmp_path / "missing.json")
    assert payload["status"] == "waiting"
    assert payload["n_closed"] == 0
    assert payload["methodology_version"] == METHODOLOGY_VERSION
    assert payload["fill_model"] == FILL_MODEL
    assert payload["profit_factor"] is None


def test_snapshot_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    write_snapshot(path, empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting"))
    assert read_snapshot(path)["last_bar"] == "2026-12-18"


def test_empty_book_profit_factor_zero_is_read_as_null(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    payload = empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting")
    payload["profit_factor"] = 0
    write_snapshot(path, payload)
    loaded = read_snapshot(path)
    assert loaded["profit_factor"] is None
    assert loaded["profit_factor_status"] == "unavailable"


def test_all_losing_closed_book_keeps_profit_factor_zero(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    payload = empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting")
    payload["n_closed"] = 4
    payload["profit_factor"] = 0
    write_snapshot(path, payload)
    loaded = read_snapshot(path)
    assert loaded["profit_factor"] == 0
    assert loaded["profit_factor_status"] == "zero"


def test_legacy_zero_without_closed_count_is_ambiguous(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    payload = empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting")
    payload.pop("n_closed", None)
    payload["profit_factor"] = 0
    write_snapshot(path, payload)
    loaded = read_snapshot(path)
    assert loaded["profit_factor"] == 0.0
    assert loaded["profit_factor_status"] == "ambiguous"


def test_string_zero_empty_book_is_unavailable(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    payload = empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting")
    payload["n_closed"] = 0
    payload["profit_factor"] = "0"
    write_snapshot(path, payload)
    loaded = read_snapshot(path)
    assert loaded["profit_factor"] is None
    assert loaded["profit_factor_status"] == "unavailable"


def test_string_zero_all_losing_book_stays_zero(tmp_path: Path) -> None:
    path = tmp_path / "snap.json"
    payload = empty_snapshot(last_bar=date(2026, 12, 18), reason="waiting")
    payload["n_closed"] = 3
    payload["profit_factor"] = "0"
    write_snapshot(path, payload)
    loaded = read_snapshot(path)
    assert loaded["profit_factor"] == 0.0
    assert loaded["profit_factor_status"] == "zero"


def test_split_ratio_and_append(tmp_path: Path) -> None:
    assert split_ratio("2.000000/1.000000") == 2.0
    path = tmp_path / "AAA.parquet"
    frame = pd.DataFrame(
        {"open": [10.0], "high": [11.0], "low": [9.0], "close": [10.0], "volume": [100.0]},
        index=pd.DatetimeIndex(["2026-12-18"], name="Date"),
    )
    frame.to_parquet(path)
    append_bar(
        path,
        {"date": "2026-12-21", "open": 5.0, "high": 5.5, "low": 4.5, "close": 5.2, "volume": 200.0},
        2.0,
    )
    out = pd.read_parquet(path)
    assert float(out.loc["2026-12-18", "close"]) == 5.0
    assert float(out.loc["2026-12-18", "volume"]) == 200.0
    assert float(out.loc["2026-12-21", "close"]) == 5.2
