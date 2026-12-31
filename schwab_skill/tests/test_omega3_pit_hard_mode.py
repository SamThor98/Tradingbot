"""Point-in-time hard-mode enforcement and temporal invariance."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

# tests.test_omega2_properties, imported below for its helpers, needs hypothesis.
# exc_type covers Smart App Control blocking the installed DLL, which is a plain ImportError.
pytest.importorskip("hypothesis", exc_type=ImportError)

from research.pit_fundamentals import FUNDAMENTAL_RAW_FIELDS, attach_fundamentals_asof
from sharadar_data import art_row_asof, get_sharadar_research_snapshot
from sharadar_research import forensic_snapshot_asof
from tests.omega2_replay_helpers import _limits, _replay
from tests.test_next_open_clock import _ohlc
from tests.test_omega2_temporal import _art, _enable_forensic, replay  # noqa: F401


def test_filing_published_before_decision_is_verified() -> None:
    snap = forensic_snapshot_asof("AAA", "2020-06-03", [_art("2020-06-02", 12.0)])
    assert snap["ok"] is True
    assert snap["pit_status"] == "available"
    assert snap["filed"] == "2020-06-02"
    assert snap["data_lineage"] == "sharadar_art_asof"


def test_filing_published_after_decision_is_unavailable() -> None:
    snap = forensic_snapshot_asof("AAA", "2020-06-03", [_art("2020-06-04", 12.0)])
    assert snap["ok"] is False
    assert snap["pit_status"] == "unavailable"
    assert snap["sloan"] is None and snap["beneish"] is None and snap["altman"] is None


def test_missing_publication_timestamp_is_unavailable() -> None:
    rows = [{"dimension": "ART", "calendardate": "2020-03-31", "netinc": 12.0, "ncfo": 10.0, "assets": 100.0}]
    snap = forensic_snapshot_asof("AAA", "2020-06-03", rows)
    assert snap["ok"] is False
    assert snap["data_lineage"] == "pit_forensic_unavailable"


def test_missing_historical_records_are_unavailable() -> None:
    snap = forensic_snapshot_asof("AAA", "2020-06-03", [])
    assert snap["ok"] is False
    assert snap["filed"] is None


def test_restated_financial_statements_are_ignored() -> None:
    rows = [
        {**_art("2020-05-01", 90.0), "dimension": "MRT"},
        {**_art("2020-05-15", 80.0), "dimension": "MRQ"},
    ]
    snap = forensic_snapshot_asof("AAA", "2020-06-03", rows)
    assert snap["ok"] is False
    later = forensic_snapshot_asof("AAA", "2020-06-03", [*rows, _art("2020-05-20", 12.0)])
    assert later["ok"] is True
    assert later["filed"] == "2020-05-20"


def test_present_day_fallback_is_not_used_in_replay(replay, monkeypatch) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(203, open_px=100.0, close_px=100.0)
    _enable_forensic(monkeypatch, {"KNOWN": [_art("2020-09-01", 12.0)]}, mode="hard")
    out, decisions = _replay(replay, {"KNOWN": frame, "GAP": frame.copy()})
    names = {t for t, *_ in decisions}
    assert names == {"KNOWN"}
    assert out["diagnostics"]["forensic_pit_unavailable_rejected"] >= 1


def test_hard_mode_rejects_missing_pit(replay, monkeypatch) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(203, open_px=100.0, close_px=100.0)
    _enable_forensic(monkeypatch, {}, mode="hard")
    out, decisions = _replay(replay, {"AAA": frame})
    assert decisions == []
    assert out["diagnostics"]["forensic_pit_policy"] == "filed_before_signal_else_rejected"
    assert out["diagnostics"]["forensic_pit_unavailable_rejected"] == out["diagnostics"]["forensic_pit_unavailable"]


def test_research_only_incomplete_evaluation_withholds_without_rejecting(replay, monkeypatch) -> None:  # noqa: F811
    _limits(monkeypatch)
    frame = _ohlc(203, open_px=100.0, close_px=100.0)
    _enable_forensic(monkeypatch, {}, mode="shadow")
    out, decisions = _replay(replay, {"AAA": frame})
    assert decisions
    trade = out["trades"][0]
    assert trade["forensic_pit_status"] == "unavailable"
    assert trade["forensic_sloan"] is None
    assert out["diagnostics"]["forensic_pit_unavailable_rejected"] == 0
    assert out["diagnostics"]["forensic_pit_policy"] == "filed_before_signal_else_withheld"


def test_appending_future_fundamentals_cannot_alter_prior_attach() -> None:
    trades = pd.DataFrame({"ticker": ["AAA"], "signal_date": ["2020-06-03"], "entry_date": ["2020-06-04"]})
    known = pd.DataFrame(
        [{"ticker": "AAA", "pit_date": "2020-05-01", **{field: 10.0 for field in FUNDAMENTAL_RAW_FIELDS}}]
    )
    future = known.copy()
    future["pit_date"] = "2020-06-10"
    future["revenue"] = 999.0
    left = attach_fundamentals_asof(trades, known).iloc[0]
    right = attach_fundamentals_asof(trades, pd.concat([known, future], ignore_index=True)).iloc[0]
    assert left["fund_revenue"] == right["fund_revenue"] == 10.0


def test_historical_research_snapshot_excludes_same_day_filings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SHARADAR_ENABLED", "true")
    monkeypatch.setenv("SHARADAR_API_KEY", "test-key")
    monkeypatch.setenv("SHARADAR_CACHE_ENABLED", "false")
    tables = {
        "tickers": (200, [{"ticker": "AAPL", "name": "Apple Inc"}]),
        "daily": (200, [{"ticker": "AAPL", "date": "2020-06-03", "marketcap": 1.0}]),
        "fundamentals": (
            200,
            [
                {
                    "ticker": "AAPL",
                    "dimension": "ART",
                    "datekey": "2020-06-03",
                    "calendardate": "2020-03-31",
                    "revenueusd": 9e11,
                    "roe": 9.0,
                },
                {
                    "ticker": "AAPL",
                    "dimension": "ART",
                    "datekey": "2020-05-01",
                    "calendardate": "2020-03-31",
                    "revenueusd": 4e11,
                    "roe": 1.47,
                },
            ],
        ),
    }

    def fake_get(self, table: str, params: dict) -> tuple[int, object]:
        if table not in tables:
            return 200, []
        return tables[table]

    monkeypatch.setattr("sharadar_data.SharadarClient.get_table", fake_get)
    payload = get_sharadar_research_snapshot("AAPL", skill_dir=tmp_path, asof="2020-06-03")
    assert payload["fundamentals"]["datekey"] == "2020-05-01"
    assert payload["fundamentals"]["revenue"] == pytest.approx(4e11)
    assert all(row.get("datekey") != "2020-06-03" for row in payload.get("fundamentals_history") or [])


def test_art_row_asof_same_day_remains_available_for_contemporary_lookup() -> None:
    rows = [{"datekey": "2020-06-03", "roe": 1.0}, {"datekey": "2020-05-01", "roe": 0.2}]
    picked = art_row_asof(rows, "2020-06-03")
    assert picked["datekey"] == "2020-06-03"
