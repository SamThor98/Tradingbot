"""CSV catalyst journal: theme_watch exclusion, 20d excess vs SPY, Brier, first read at 24."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.catalyst_scorecard import (
    FIRST_READ_RESOLVED,
    excess_over_spy,
    load_scorecard,
    summarize_journal,
)
from webapp.routes.catalyst_scorecard import router

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "catalyst_journal_sample.csv"
CSV_COLUMNS = [
    "entry_id",
    "entry_type",
    "date_logged",
    "ticker",
    "catalyst_type",
    "catalyst_detail",
    "expected_date_or_window",
    "odds_bullish_pct",
    "price_action_into",
    "bought",
    "entry_date",
    "entry_price",
    "outcome",
    "outcome_bullish",
    "outcome_date",
    "ret_5d_pct",
    "ret_20d_pct",
    "spy_ret_20d_pct",
    "excess_20d_vs_spy_pct",
    "ret_60d_pct",
    "exit_date",
    "exit_price",
    "ret_exit_pct",
    "notes",
]
PILLAR_COLUMNS = [
    "pillar_capital_flows",
    "pillar_price_action",
    "pillar_catalyst_significance",
    "pillar_quality_growth",
    "sam_confidence",
    "p1_heavy_up_volume",
    "p1_key_levels_eaten",
    "p1_insider_form4",
    "p1_stock_personality",
]
PUBLIC_PILLAR_KEYS = (
    *PILLAR_COLUMNS,
    "pillar_business_inflection",
    "high_confidence",
    "all_four_high",
    "catalyst_tier",
    "catalyst_tier_label",
    "dip_buy_banned",
)


def _clear_journal_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CATALYST_JOURNAL_CSV_PATH", raising=False)
    monkeypatch.delenv("CATALYST_SCORECARD_PATH", raising=False)


def _resolved_row(index: int, excess_pct: float = 2.0, odds: float = 60.0, bullish: str = "true") -> dict[str, str]:
    day = f"{(index % 27) + 1:02d}"
    return {
        "entry_id": f"syn-{index:03d}",
        "entry_type": "call",
        "date_logged": f"2026-03-{day}",
        "ticker": f"T{index:02d}",
        "catalyst_type": "earnings",
        "catalyst_detail": "Synthetic resolved call",
        "expected_date_or_window": f"2026-03-{day}",
        "odds_bullish_pct": str(odds),
        "price_action_into": "up",
        "bought": "yes",
        "entry_date": f"2026-03-{day}",
        "entry_price": "10",
        "outcome": "up" if bullish == "true" else "down",
        "outcome_bullish": bullish,
        "outcome_date": f"2026-04-{day}",
        "ret_5d_pct": "1.0",
        "ret_20d_pct": str(excess_pct + 1.0),
        "spy_ret_20d_pct": "1.0",
        "excess_20d_vs_spy_pct": str(excess_pct),
        "ret_60d_pct": "",
        "exit_date": "",
        "exit_price": "",
        "ret_exit_pct": "",
        "notes": "synthetic",
    }


def _write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str] | None = None) -> None:
    columns = fieldnames or CSV_COLUMNS
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def test_fixture_csv_parses_and_excludes_theme_watch(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    assert payload["error"] == ""
    assert payload["source_kind"] == "csv"
    assert payload["call_count"] == 4
    assert payload["theme_watch_count"] == 1
    assert payload["theme_watches"]["count"] == 1
    assert payload["theme_watches"]["entries"][0]["ticker"] == "THM"
    tickers = {row["ticker"] for row in payload["entries"]}
    assert tickers == {"AAA", "BBB", "CCC", "DDD"}
    assert "THM" not in tickers
    assert payload["resolved_count"] == 3
    assert payload["first_read_threshold"] == FIRST_READ_RESOLVED
    assert payload["first_read_ready"] is False
    assert payload["remaining_for_first_read"] == 21
    assert payload["ready"] is False
    assert payload["mean_excess_return_20d"] is None


def test_primary_excess_uses_direct_column_and_return_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    by_ticker = {row["ticker"]: row for row in payload["entries"]}
    assert by_ticker["AAA"]["excess_20d_vs_spy_pct"] == pytest.approx(4.0)
    assert by_ticker["AAA"]["resolved"] is True
    # BBB has no excess column; 1.0 - 3.0 = -2.0 percentage points.
    assert by_ticker["BBB"]["excess_20d_vs_spy_pct"] == pytest.approx(-2.0)
    assert by_ticker["DDD"]["excess_20d_vs_spy_pct"] == pytest.approx(-3.0)
    assert by_ticker["CCC"]["resolved"] is False
    assert by_ticker["CCC"]["excess_20d_vs_spy_pct"] is None
    calls = {row["ticker"]: row for row in payload["calls"]}
    assert calls["AAA"]["excess_return_20d"] == pytest.approx(0.04)
    assert payload["excess_pct_unit"] == "percentage_points"
    assert payload["excess_return_unit"] == "decimal"


def test_theme_watch_does_not_change_excess_or_brier(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    rows = [_resolved_row(1, 4.0, 70.0, "true"), _resolved_row(2, -2.0, 40.0, "false")]
    poisoned = dict(rows[0])
    poisoned.update(
        {
            "entry_id": "syn-theme",
            "entry_type": "theme_watch",
            "ticker": "THM",
            "odds_bullish_pct": "99",
            "outcome_bullish": "true",
            "excess_20d_vs_spy_pct": "80.0",
            "ret_20d_pct": "80.0",
            "spy_ret_20d_pct": "0.0",
        }
    )
    clean_path = tmp_path / "clean.csv"
    dirty_path = tmp_path / "dirty.csv"
    _write_csv(clean_path, rows)
    _write_csv(dirty_path, rows + [poisoned])
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(clean_path))
    clean = load_scorecard()
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(dirty_path))
    dirty = load_scorecard()
    assert dirty["theme_watch_count"] == 1
    assert dirty["resolved_count"] == clean["resolved_count"] == 2
    assert dirty["brier"] == pytest.approx(clean["brier"])
    assert dirty["brier_count"] == clean["brier_count"] == 2
    # Mean stays gated until 24, so compare the resolved excess values instead.
    clean_excess = sorted(row["excess_20d_vs_spy_pct"] for row in clean["entries"] if row["resolved"])
    dirty_excess = sorted(row["excess_20d_vs_spy_pct"] for row in dirty["entries"] if row["resolved"])
    assert dirty_excess == clean_excess
    assert 80.0 not in dirty_excess


def test_brier_score_matches_manual_mean_squared_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    # AAA: (0.70-1)^2 = 0.09; BBB: (0.40-0)^2 = 0.16; DDD: (0.30-0)^2 = 0.09
    expected = (0.09 + 0.16 + 0.09) / 3
    assert payload["brier_count"] == 3
    assert payload["brier"] == pytest.approx(expected)
    assert payload["brier_coin_flip"] == 0.25
    theme = payload["theme_watches"]["entries"][0]
    assert theme["odds_bullish_pct"] == 90.0


def test_first_read_gate_at_23_vs_24_resolved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    early_path = tmp_path / "early.csv"
    full_path = tmp_path / "full.csv"
    _write_csv(early_path, [_resolved_row(i, 2.0) for i in range(23)])
    _write_csv(full_path, [_resolved_row(i, 2.0) for i in range(24)])
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(early_path))
    early = load_scorecard()
    assert early["resolved_count"] == 23
    assert early["first_read_ready"] is False
    assert early["remaining_for_first_read"] == 1
    assert early["mean_excess_return_20d"] is None
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(full_path))
    full = load_scorecard()
    assert full["resolved_count"] == 24
    assert full["first_read_ready"] is True
    assert full["remaining_for_first_read"] == 0
    assert full["ready"] is True
    assert full["mean_excess_return_20d"] == pytest.approx(0.02)
    assert full["mean_excess_20d_vs_spy_pct"] == pytest.approx(2.0)


def test_scorecard_path_accepts_csv_and_csv_env_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    csv_path = tmp_path / "journal.csv"
    json_path = tmp_path / "score.json"
    _write_csv(csv_path, [_resolved_row(1, 5.0)])
    json_path.write_text(
        json.dumps([{"ticker": "ZZZ", "event_date": "2026-01-02", "excess_return_20d": 0.9}]),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(csv_path))
    via_scorecard = load_scorecard()
    assert via_scorecard["source_kind"] == "csv"
    assert via_scorecard["entries"][0]["ticker"] == "T01"
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(json_path))
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(csv_path))
    preferred = load_scorecard()
    assert preferred["source_kind"] == "csv"
    assert preferred["entries"][0]["excess_20d_vs_spy_pct"] == pytest.approx(5.0)


def test_unsafe_paths_are_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(tmp_path / ".env"))
    refused = load_scorecard()
    assert refused["error"]
    assert "JSON" in refused["error"] or "CSV" in refused["error"]
    secret = tmp_path / "secrets.csv"
    secret.write_text("entry_id,ticker\n", encoding="utf-8")
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(secret))
    blocked = load_scorecard()
    assert blocked["error"]


def test_json_scorecard_still_loads_and_exposes_new_fields(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    path = tmp_path / "catalyst_scorecard.json"
    path.write_text(
        json.dumps({"calls": [{"ticker": "NVDA", "event_date": "2026-01-06", "excess_return_20d": 0.01}]}),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(path))
    payload = load_scorecard()
    assert payload["resolved_count"] == 1
    assert payload["calls"][0]["ticker"] == "NVDA"
    assert payload["first_read_ready"] is False
    assert payload["theme_watch_count"] == 0
    assert payload["brier"] is None
    assert payload["entries"][0]["ticker"] == "NVDA"
    assert payload["entries"][0]["pillar_capital_flows"] is None
    assert payload["entries"][0]["sam_confidence"] is None
    assert payload["entries"][0]["all_four_high"] is False
    assert payload["all_four_high_split"]["all_four_high"]["count"] == 0
    assert payload["all_four_high_split"]["not_all_four_high"]["count"] == 1


def test_both_routes_return_the_same_enriched_payload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    monkeypatch.delenv("RENDER", raising=False)
    _clear_journal_env(monkeypatch)
    csv_path = tmp_path / "journal.csv"
    csv_path.write_text(FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(csv_path))
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    scorecard = client.get("/api/catalyst-scorecard")
    journal = client.get("/api/catalyst-journal")
    assert scorecard.status_code == 200
    assert journal.status_code == 200
    left = scorecard.json()
    right = journal.json()
    assert left["ok"] is True
    assert right["ok"] is True
    assert left["data"]["resolved_count"] == right["data"]["resolved_count"] == 3
    assert left["data"]["theme_watch_count"] == 1
    assert right["data"]["brier_count"] == 3
    assert left["data"]["all_four_high_split"] == right["data"]["all_four_high_split"]
    assert client.post("/api/catalyst-journal").status_code == 405


@pytest.mark.raw_auth
def test_render_auth_is_required_for_both_routes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RENDER", "1")
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert client.get("/api/catalyst-scorecard").status_code == 401
    assert client.get("/api/catalyst-journal").status_code == 401
    headers = {"X-API-Key": "pytest-operator-key"}
    assert client.get("/api/catalyst-scorecard", headers=headers).status_code == 200
    assert client.get("/api/catalyst-journal", headers=headers).status_code == 200


def test_summarize_journal_public_entry_fields() -> None:
    rows = list(csv.DictReader(FIXTURE.open(encoding="utf-8")))
    payload = summarize_journal(rows, source="catalyst_journal_sample.csv")
    entry = payload["entries"][0]
    for key in (
        "entry_id",
        "entry_type",
        "date_logged",
        "ticker",
        "catalyst_type",
        "catalyst_detail",
        "expected_date_or_window",
        "odds_bullish_pct",
        "bought",
        "outcome",
        "outcome_bullish",
        "excess_20d_vs_spy_pct",
        "resolved",
        *PUBLIC_PILLAR_KEYS,
    ):
        assert key in entry


def test_legacy_csv_without_pillar_columns_defaults_to_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    path = tmp_path / "legacy.csv"
    _write_csv(path, [_resolved_row(1, 4.0, 70.0, "true")])
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(path))
    payload = load_scorecard()
    entry = payload["entries"][0]
    assert payload["error"] == ""
    for key in PILLAR_COLUMNS:
        assert entry[key] is None
    assert entry["high_confidence"] is False
    assert entry["all_four_high"] is False
    split = payload["all_four_high_split"]
    assert split["all_four_high"]["count"] == 0
    assert split["not_all_four_high"]["count"] == 1
    assert split["not_all_four_high"]["resolved_count"] == 1
    assert split["not_all_four_high"]["mean_excess_20d_vs_spy_pct"] == pytest.approx(4.0)


def test_csv_with_pillar_columns_parses_and_exposes_them(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    by_ticker = {row["ticker"]: row for row in payload["entries"]}
    aaa = by_ticker["AAA"]
    assert aaa["pillar_capital_flows"] == 5
    assert aaa["pillar_price_action"] == 4
    assert aaa["pillar_catalyst_significance"] == 5
    assert aaa["pillar_business_inflection"] == 4
    assert aaa["pillar_quality_growth"] == 4
    assert aaa["sam_confidence"] == "high"
    assert aaa["high_confidence"] is True
    assert aaa["p1_heavy_up_volume"] == 4
    assert aaa["p1_key_levels_eaten"] == "yes"
    assert aaa["p1_insider_form4"] == 2
    assert aaa["p1_stock_personality"] == 5
    assert aaa["all_four_high"] is True
    bbb = by_ticker["BBB"]
    assert bbb["pillar_capital_flows"] == 3
    assert bbb["sam_confidence"] == "medium"
    assert bbb["high_confidence"] is False
    assert bbb["all_four_high"] is False
    ccc = by_ticker["CCC"]
    assert ccc["sam_confidence"] == 5
    assert ccc["high_confidence"] is True
    assert ccc["all_four_high"] is True
    assert ccc["resolved"] is False
    theme = payload["theme_watches"]["entries"][0]
    assert theme["pillar_capital_flows"] == 5
    assert theme["all_four_high"] is False


def test_all_four_high_split_excludes_theme_watch_and_matches_manual_metrics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    split = payload["all_four_high_split"]
    high = split["all_four_high"]
    other = split["not_all_four_high"]
    # AAA resolved +4.0 / Brier 0.09; CCC is all-four-high but still pending.
    assert high["count"] == 2
    assert high["resolved_count"] == 1
    assert high["mean_excess_20d_vs_spy_pct"] == pytest.approx(4.0)
    assert high["brier_count"] == 1
    assert high["brier"] == pytest.approx(0.09)
    # BBB -2.0 Brier 0.16; DDD -3.0 Brier 0.09. Mean excess = -2.5.
    assert other["count"] == 2
    assert other["resolved_count"] == 2
    assert other["mean_excess_20d_vs_spy_pct"] == pytest.approx(-2.5)
    assert other["brier_count"] == 2
    assert other["brier"] == pytest.approx((0.16 + 0.09) / 2)
    tickers = {row["ticker"] for row in payload["entries"]}
    assert "THM" not in tickers
    assert payload["theme_watch_count"] == 1
    assert payload["resolved_count"] == 3
    assert payload["first_read_ready"] is False
    assert payload["mean_excess_return_20d"] is None
    assert payload["brier_count"] == 3


def test_json_journal_with_pillar_columns_and_numeric_confidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_journal_env(monkeypatch)
    path = tmp_path / "journal.json"
    path.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "entry_id": "syn-json-1",
                        "entry_type": "call",
                        "date_logged": "2026-01-06",
                        "ticker": "AAA",
                        "odds_bullish_pct": 70,
                        "outcome_bullish": "true",
                        "excess_20d_vs_spy_pct": 4.0,
                        "pillar_capital_flows": 4,
                        "pillar_price_action": 4,
                        "pillar_catalyst_significance": 4,
                        "pillar_quality_growth": 4,
                        "sam_confidence": 4,
                        "p1_heavy_up_volume": 5,
                        "p1_key_levels_eaten": "yes",
                        "p1_insider_form4": 1,
                        "p1_stock_personality": 4,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(path))
    payload = load_scorecard()
    entry = payload["entries"][0]
    assert payload["source_kind"] == "json"
    assert entry["pillar_quality_growth"] == 4
    assert entry["pillar_business_inflection"] == 4
    assert entry["sam_confidence"] == 4
    assert entry["high_confidence"] is True
    assert entry["all_four_high"] is True
    assert entry["p1_key_levels_eaten"] == "yes"
    assert payload["all_four_high_split"]["all_four_high"]["count"] == 1
    assert payload["all_four_high_split"]["all_four_high"]["mean_excess_20d_vs_spy_pct"] == pytest.approx(4.0)


def test_json_scorecard_keeps_legacy_excess_when_journal_markers_are_present(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_journal_env(monkeypatch)
    path = tmp_path / "catalyst_scorecard.json"
    path.write_text(
        json.dumps(
            {
                "calls": [
                    {
                        "ticker": "NVDA",
                        "event_date": "2026-01-06",
                        "event": "earnings",
                        "entry_type": "call",
                        "date_logged": "2026-01-05",
                        "odds_bullish_pct": 70,
                        "outcome_bullish": True,
                        "excess_return_20d": 0.04,
                    },
                    {
                        "ticker": "AMD",
                        "event_date": "2026-01-07",
                        "entry_type": "call",
                        "stock_returns": [0.01] * 20,
                        "spy_returns": [0.0] * 20,
                    },
                    {
                        "ticker": "SHORT",
                        "event_date": "2026-01-08",
                        "entry_type": "call",
                        "excess_return_20d": 0.10,
                        "sessions_observed": 7,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CATALYST_SCORECARD_PATH", str(path))
    payload = load_scorecard()
    by_ticker = {row["ticker"]: row for row in payload["calls"]}
    assert payload["source_kind"] == "json"
    assert payload["resolved_count"] == 2
    assert by_ticker["NVDA"]["resolved"] is True
    assert by_ticker["NVDA"]["excess_return_20d"] == pytest.approx(0.04)
    assert by_ticker["AMD"]["resolved"] is True
    assert by_ticker["AMD"]["excess_return_20d"] == pytest.approx(excess_over_spy([0.01] * 20, [0.0] * 20))
    assert by_ticker["SHORT"]["resolved"] is False
    assert payload["calls"][0]["event"] == "earnings"
    assert set(payload["calls"][0]) == {
        "ticker",
        "event_date",
        "event",
        "call",
        "excess_return_20d",
        "sessions",
        "resolved",
    }
    assert payload["brier_count"] == 1
    assert payload["brier"] == pytest.approx((0.70 - 1.0) ** 2)
    entries = {row["ticker"]: row for row in payload["entries"]}
    assert entries["NVDA"]["excess_20d_vs_spy_pct"] == pytest.approx(4.0)


def test_theme_watch_does_not_unlock_first_read_or_hit_rate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_journal_env(monkeypatch)
    rows = [_resolved_row(i, 2.0, 60.0, "true") for i in range(23)]
    poisoned = dict(rows[0])
    poisoned.update(
        {
            "entry_id": "syn-theme",
            "entry_type": " Theme_Watch ",
            "ticker": "THM",
            "odds_bullish_pct": "99",
            "outcome_bullish": "true",
            "excess_20d_vs_spy_pct": "80.0",
        }
    )
    path = tmp_path / "first-read.csv"
    _write_csv(path, rows + [poisoned])
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(path))
    payload = load_scorecard()
    assert payload["resolved_count"] == 23
    assert payload["first_read_ready"] is False
    assert payload["remaining_for_first_read"] == 1
    assert payload["mean_excess_return_20d"] is None
    assert payload["theme_watch_count"] == 1
    assert payload["brier_count"] == 23
    assert payload["hit_rate"] == pytest.approx(1.0)
    assert payload["all_four_high_split"]["all_four_high"]["count"] == 0
    assert payload["all_four_high_split"]["not_all_four_high"]["resolved_count"] == 23


def test_brier_accepts_yes_no_outcomes_and_skips_out_of_range_odds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_journal_env(monkeypatch)
    rows = [
        _resolved_row(1, 4.0, 70.0, "yes"),
        _resolved_row(2, -2.0, 40.0, "no"),
        _resolved_row(3, 1.0, 140.0, "true"),
    ]
    path = tmp_path / "brier.csv"
    _write_csv(path, rows)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(path))
    payload = load_scorecard()
    expected = ((0.70 - 1.0) ** 2 + (0.40 - 0.0) ** 2) / 2
    assert payload["resolved_count"] == 3
    assert payload["brier_count"] == 2
    assert payload["brier"] == pytest.approx(expected)


def test_all_four_high_requires_each_pillar_and_confidence_in_band(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_journal_env(monkeypatch)
    high = _resolved_row(1, 4.0, 70.0, "true")
    high.update(
        {
            "pillar_capital_flows": "4",
            "pillar_price_action": "5",
            "pillar_catalyst_significance": "4",
            "pillar_quality_growth": "4",
            "sam_confidence": "4",
        }
    )
    one_low = dict(high)
    one_low.update({"entry_id": "syn-002", "ticker": "T02", "pillar_price_action": "3"})
    medium = dict(high)
    medium.update({"entry_id": "syn-003", "ticker": "T03", "sam_confidence": "medium"})
    out_of_band = dict(high)
    out_of_band.update({"entry_id": "syn-004", "ticker": "T04", "pillar_capital_flows": "6", "sam_confidence": "6"})
    path = tmp_path / "pillars.csv"
    _write_csv(path, [high, one_low, medium, out_of_band], fieldnames=CSV_COLUMNS + PILLAR_COLUMNS)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(path))
    payload = load_scorecard()
    by_ticker = {row["ticker"]: row for row in payload["entries"]}
    assert by_ticker["T01"]["all_four_high"] is True
    assert by_ticker["T01"]["high_confidence"] is True
    assert by_ticker["T02"]["all_four_high"] is False
    assert by_ticker["T03"]["all_four_high"] is False
    assert by_ticker["T04"]["pillar_capital_flows"] == 6
    assert by_ticker["T04"]["high_confidence"] is False
    assert by_ticker["T04"]["all_four_high"] is False
    split = payload["all_four_high_split"]
    assert split["all_four_high"]["count"] == 1
    assert split["all_four_high"]["mean_excess_20d_vs_spy_pct"] == pytest.approx(4.0)
    assert split["not_all_four_high"]["count"] == 3


def test_journal_classifies_catalyst_tier_and_blocks_tier4_all_four_high(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_journal_env(monkeypatch)
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(FIXTURE))
    payload = load_scorecard()
    by_ticker = {row["ticker"]: row for row in payload["entries"]}
    assert by_ticker["AAA"]["catalyst_tier"] == 2
    assert by_ticker["AAA"]["catalyst_tier_label"]
    assert by_ticker["AAA"]["dip_buy_banned"] is False
    assert by_ticker["BBB"]["catalyst_tier"] == 1
    theme = payload["theme_watches"]["entries"][0]
    assert "catalyst_tier" in theme
    assert "dip_buy_banned" in theme

    high = _resolved_row(1, 4.0, 70.0, "true")
    high.update(
        {
            "catalyst_type": "upgrade",
            "catalyst_detail": "Analyst rating change: upgrade",
            "pillar_capital_flows": "5",
            "pillar_price_action": "5",
            "pillar_catalyst_significance": "5",
            "pillar_quality_growth": "5",
            "sam_confidence": "high",
        }
    )
    explicit = dict(high)
    explicit.update(
        {
            "entry_id": "syn-t4-explicit",
            "ticker": "T4X",
            "catalyst_type": "earnings",
            "catalyst_detail": "Looks like earnings",
            "catalyst_tier": "4",
        }
    )
    path = tmp_path / "tier4.csv"
    _write_csv(
        path,
        [high, explicit],
        fieldnames=CSV_COLUMNS + PILLAR_COLUMNS + ["catalyst_tier"],
    )
    monkeypatch.setenv("CATALYST_JOURNAL_CSV_PATH", str(path))
    blocked = load_scorecard()
    rows = {row["ticker"]: row for row in blocked["entries"]}
    auto = rows["T01"]
    assert auto["catalyst_tier"] == 4
    assert auto["dip_buy_banned"] is True
    assert auto["all_four_high"] is False
    forced = rows["T4X"]
    assert forced["catalyst_tier"] == 4
    assert forced["dip_buy_banned"] is True
    assert forced["all_four_high"] is False
    assert blocked["all_four_high_split"]["all_four_high"]["count"] == 0
