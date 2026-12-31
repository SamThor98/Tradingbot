"""Hand-calculated checks for the research-only industry study engine."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from core.industry_study import (
    IndustryStudyError,
    PanelRow,
    StudySpec,
    add_months,
    default_etf_cache_dir,
    export_result_json,
    load_local_sector_etf_monthly,
    load_monthly_csv,
    parse_iso_date,
    parse_monthly_rows,
    run_industry_study,
    ui_contract,
)


def _row(month: str, group: str, ret: float, known: str | None = None) -> PanelRow:
    month_end = date.fromisoformat(month)
    published = date.fromisoformat(known) if known else month_end
    return PanelRow(month_end=month_end, group=group, ret=ret, publication_known=published)


def _panel(rows: list[tuple[str, str, float]]) -> list[PanelRow]:
    return [_row(month, group, ret) for month, group, ret in rows]


def _five_group_panel() -> list[PanelRow]:
    # Formation uses January ranks: A best, E worst.
    # February holding: long A +0.50, short E -0.50.
    # Gross = 0.50*0.04 + (-0.50)*(-0.02) = 0.03
    return _panel(
        [
            ("2020-01-31", "A", 0.10),
            ("2020-01-31", "B", 0.05),
            ("2020-01-31", "C", 0.00),
            ("2020-01-31", "D", -0.05),
            ("2020-01-31", "E", -0.10),
            ("2020-02-29", "A", 0.04),
            ("2020-02-29", "B", 0.01),
            ("2020-02-29", "C", 0.00),
            ("2020-02-29", "D", -0.01),
            ("2020-02-29", "E", -0.02),
            ("2020-03-31", "A", 0.02),
            ("2020-03-31", "B", 0.00),
            ("2020-03-31", "C", 0.00),
            ("2020-03-31", "D", 0.00),
            ("2020-03-31", "E", 0.00),
        ]
    )


def test_hand_calculated_gross_return_zero_cost() -> None:
    spec = StudySpec(signal="momentum", lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0)
    result = run_industry_study(_five_group_panel(), spec)
    assert result["ok"] is True
    assert result["promotion"] is False
    assert result["profitability_claim"] is False
    first = result["months"][0]
    assert first["formation_date"] == "2020-01-31"
    assert first["holding_date"] == "2020-02-29"
    assert first["longs"] == ["A"]
    assert first["shorts"] == ["E"]
    assert first["weights"] == {"A": 0.50, "E": -0.50}
    assert first["gross_exposure"] == pytest.approx(1.0)
    assert first["net_exposure"] == pytest.approx(0.0)
    assert first["gross_return"] == pytest.approx(0.03)
    assert first["net_return"] == pytest.approx(0.03)
    second = result["months"][1]
    assert second["holding_date"] == "2020-03-31"
    assert second["longs"] == ["A"]
    assert second["shorts"] == ["E"]
    assert second["gross_return"] == pytest.approx(0.01)


def test_skip_uses_lagged_month_not_latest() -> None:
    rows = _panel(
        [
            ("2020-01-31", "A", 0.10),
            ("2020-01-31", "B", 0.05),
            ("2020-01-31", "C", 0.00),
            ("2020-01-31", "D", -0.05),
            ("2020-01-31", "E", -0.10),
            # February reverses the ranking. skip=1 must ignore February at the
            # February formation and keep the January ranking into March.
            ("2020-02-29", "A", -0.10),
            ("2020-02-29", "B", -0.05),
            ("2020-02-29", "C", 0.00),
            ("2020-02-29", "D", 0.05),
            ("2020-02-29", "E", 0.10),
            ("2020-03-31", "A", 0.04),
            ("2020-03-31", "B", 0.00),
            ("2020-03-31", "C", 0.00),
            ("2020-03-31", "D", 0.00),
            ("2020-03-31", "E", -0.02),
            ("2020-04-30", "A", 0.00),
            ("2020-04-30", "B", 0.00),
            ("2020-04-30", "C", 0.00),
            ("2020-04-30", "D", 0.00),
            ("2020-04-30", "E", 0.00),
        ]
    )
    skipped = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=1, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    unskipped = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert skipped["ok"] is True
    first_skip = skipped["months"][0]
    assert first_skip["formation_date"] == "2020-02-29"
    assert first_skip["holding_date"] == "2020-03-31"
    assert first_skip["longs"] == ["A"]
    assert first_skip["shorts"] == ["E"]
    assert first_skip["gross_return"] == pytest.approx(0.03)
    first_plain = next(row for row in unskipped["months"] if row["holding_date"] == "2020-03-31")
    assert first_plain["longs"] == ["E"]
    assert first_plain["shorts"] == ["A"]
    # Opposite book: 0.50*(-0.02) + (-0.50)*0.04 = -0.03
    assert first_plain["gross_return"] == pytest.approx(-0.03)


def test_trading_cost_on_initial_notional_and_borrow() -> None:
    spec = StudySpec(lookback=1, skip=0, trading_cost_bps=10.0, annual_borrow_bps=120.0)
    result = run_industry_study(_five_group_panel(), spec)
    first = result["months"][0]
    # From cash, traded notional is 1.0. 10 bps = 0.001.
    # Borrow: 50% short * 120 bps / 12 = 0.0005.
    assert first["turnover"] == pytest.approx(1.0)
    assert first["trading_cost"] == pytest.approx(0.001)
    assert first["borrow_cost"] == pytest.approx(0.0005)
    assert first["gross_return"] == pytest.approx(0.03)
    assert first["net_return"] == pytest.approx(0.0285)


def test_drift_changes_next_turnover() -> None:
    spec = StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0)
    result = run_industry_study(_five_group_panel(), spec)
    first = result["months"][0]
    second = result["months"][1]
    # After February: A 0.50*1.04=0.52, E -0.50*0.98=-0.49, NAV=1.03
    # Drifted A=0.52/1.03, E=-0.49/1.03
    # March targets stay A +0.50 / E -0.50
    drifted_a = 0.52 / 1.03
    drifted_e = -0.49 / 1.03
    expected_turnover = abs(0.50 - drifted_a) + abs(-0.50 - drifted_e)
    assert first["turnover"] == pytest.approx(1.0)
    assert second["turnover"] == pytest.approx(expected_turnover)
    assert second["turnover"] < 1.0


def test_missing_selected_return_fails_closed() -> None:
    rows = [row for row in _five_group_panel() if not (row.month_end.isoformat() == "2020-02-29" and row.group == "E")]
    result = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is False
    assert result["status"] == "failed"
    assert result["reason"] == "missing_selected_return"
    assert result["summary"]["cagr_net"] is None
    assert result["months"] == []


def test_insufficient_groups_after_start_holds_cash() -> None:
    rows = _five_group_panel()
    rows.extend(
        [
            # March ranks long A and short B (B/C/D/E tie at 0). April holding
            # needs those two names. Only three April returns remain, so May
            # formation is cash after trading has already started.
            _row("2020-04-30", "A", 0.01),
            _row("2020-04-30", "B", 0.00),
            _row("2020-04-30", "C", -0.01),
            _row("2020-05-31", "A", 0.03),
            _row("2020-05-31", "B", 0.00),
            _row("2020-05-31", "C", -0.01),
        ]
    )
    result = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is True
    april = next(row for row in result["months"] if row["holding_date"] == "2020-04-30")
    may = next(row for row in result["months"] if row["holding_date"] == "2020-05-31")
    assert april["action"] == "rebalance"
    assert may["action"] == "cash_insufficient_groups"
    assert may["weights"] == {}
    assert may["gross_return"] == pytest.approx(0.0)
    assert may["eligible_count"] == 3


def test_duplicate_date_group_fails_closed() -> None:
    with pytest.raises(IndustryStudyError) as exc:
        parse_monthly_rows(
            [
                {"date": "2020-01-31", "group": "A", "return": 0.1},
                {"date": "2020-01-15", "group": "A", "return": 0.2},
            ]
        )
    assert exc.value.reason == "duplicate_row"


def test_malformed_and_unknown_csv_fields(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("date,group,return\nnot-a-date,A,0.1\n", encoding="utf-8")
    with pytest.raises(IndustryStudyError) as exc:
        load_monthly_csv(bad)
    assert exc.value.reason == "malformed_date"

    missing = tmp_path / "missing.csv"
    missing.write_text("date,group\n2020-01-31,A\n", encoding="utf-8")
    with pytest.raises(IndustryStudyError) as missing_exc:
        load_monthly_csv(missing)
    assert missing_exc.value.reason == "missing_fields"

    good = tmp_path / "good.csv"
    good.write_text(
        "date,group,return,publication_known,note\n"
        "2020-01-31,A,0.10,2020-01-31,ignore-me\n"
        "2020-01-31,B,0.05,2020-01-31,ignore-me\n",
        encoding="utf-8",
    )
    panel, source = load_monthly_csv(good)
    assert len(panel) == 2
    assert source["kind"] == "csv_monthly_panel"
    assert source["french_industry_dataset"] is False


def test_publication_known_blocks_lookahead() -> None:
    rows = _panel(
        [
            ("2020-01-31", "A", 0.12),
            ("2020-01-31", "B", 0.08),
            ("2020-01-31", "C", 0.04),
            ("2020-01-31", "D", 0.00),
            ("2020-01-31", "E", -0.04),
            ("2020-01-31", "F", -0.08),
            ("2020-02-29", "A", 0.20),
            ("2020-02-29", "B", 0.03),
            ("2020-02-29", "C", 0.02),
            ("2020-02-29", "D", 0.01),
            ("2020-02-29", "E", -0.01),
            ("2020-02-29", "F", -0.05),
            ("2020-03-31", "A", 0.50),
            ("2020-03-31", "B", 0.04),
            ("2020-03-31", "C", 0.00),
            ("2020-03-31", "D", 0.00),
            ("2020-03-31", "E", 0.00),
            ("2020-03-31", "F", -0.02),
        ]
    )
    delayed = []
    for row in rows:
        if row.month_end.isoformat() == "2020-02-29" and row.group == "A":
            delayed.append(_row("2020-02-29", "A", 0.20, known="2020-03-15"))
        else:
            delayed.append(row)
    result = run_industry_study(
        delayed,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is True
    february = next(row for row in result["months"] if row["formation_date"] == "2020-02-29")
    # A's February return is unpublished at formation, so B is the top known name.
    # Lookahead would have longed A and captured the 0.50 March return.
    assert "A" not in february["eligible_groups"]
    assert february["longs"] == ["B"]
    assert february["shorts"] == ["F"]
    assert february["gross_return"] == pytest.approx(0.03)


def test_sparse_group_is_ineligible_not_imputed() -> None:
    rows = [row for row in _five_group_panel() if not (row.month_end.isoformat() == "2020-01-31" and row.group == "C")]
    result = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is True
    assert result["months"][0]["formation_date"] == "2020-02-29"
    assert result["months"][0]["holding_date"] == "2020-03-31"
    assert "C" in result["months"][0]["eligible_groups"]


def test_acceleration_uses_prior_window() -> None:
    rows = _panel(
        [
            ("2020-01-31", "A", 0.00),
            ("2020-01-31", "B", 0.00),
            ("2020-01-31", "C", 0.00),
            ("2020-01-31", "D", 0.00),
            ("2020-01-31", "E", 0.00),
            ("2020-02-29", "A", 0.10),
            ("2020-02-29", "B", 0.04),
            ("2020-02-29", "C", 0.00),
            ("2020-02-29", "D", -0.04),
            ("2020-02-29", "E", -0.10),
            ("2020-03-31", "A", 0.02),
            ("2020-03-31", "B", 0.00),
            ("2020-03-31", "C", 0.00),
            ("2020-03-31", "D", 0.00),
            ("2020-03-31", "E", -0.02),
        ]
    )
    result = run_industry_study(
        rows,
        StudySpec(signal="acceleration", lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is True
    first = result["months"][0]
    assert first["formation_date"] == "2020-02-29"
    assert first["longs"] == ["A"]
    assert first["shorts"] == ["E"]
    assert first["gross_return"] == pytest.approx(0.02)


def test_export_json_and_ui_contract(tmp_path: Path) -> None:
    result = run_industry_study(
        _five_group_panel(),
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    path = export_result_json(result, tmp_path / "industry_study.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["promotion"] is False
    assert payload["profitability_claim"] is False
    assert payload["months"][0]["weights"]["A"] == 0.50
    contract = ui_contract()
    assert contract["research_only"] is True
    assert "lookback" in {item["id"] for item in contract["controls"]}


def test_local_etf_proxy_when_cache_present() -> None:
    cache = default_etf_cache_dir()
    if not cache.is_dir():
        pytest.skip("local sector ETF cache is not on this machine")
    panel, source = load_local_sector_etf_monthly(cache)
    assert source["etf_proxy"] is True
    assert source["label"] == "ETF proxy"
    assert source["french_industry_dataset"] is False
    assert "XLK" in source["tickers_loaded"]
    assert panel
    result = run_industry_study(
        panel,
        StudySpec(lookback=12, skip=1, trading_cost_bps=10.0, annual_borrow_bps=50.0, start="2019-01-31"),
        source,
    )
    assert result["research_only"] is True
    assert result["promotion"] is False
    assert "ETF proxy" in " ".join(result["caveats"])
    if result["ok"]:
        assert result["summary"]["cagr_net"] is not None
        assert result["months"][0]["gross_exposure"] in (0.0, 1.0)
        assert result["summary"]["terminal_positions_open"] is True
        assert result["summary"]["terminal_liquidation_charged"] is False
        assert source["price_field"] == "close"
        assert source["price_basis"] == "split_adjusted_close"


def test_malformed_date_suffix_fails_closed() -> None:
    with pytest.raises(IndustryStudyError) as exc:
        parse_monthly_rows([{"date": "2020-01-31xyz", "group": "A", "return": 0.1}])
    assert exc.value.reason == "malformed_date"
    with pytest.raises(IndustryStudyError) as extra:
        parse_iso_date("2020-01-31 extra", "date")
    assert extra.value.reason == "malformed_date"
    assert parse_iso_date("2020-01-31", "date").isoformat() == "2020-01-31"
    assert parse_iso_date("2020-01", "start").isoformat() == "2020-01-31"


def test_global_missing_month_fails_closed() -> None:
    rows = _panel(
        [
            ("2020-01-31", "A", 0.10),
            ("2020-01-31", "B", 0.05),
            ("2020-01-31", "C", 0.00),
            ("2020-01-31", "D", -0.05),
            ("2020-01-31", "E", -0.10),
            ("2020-02-29", "A", 0.04),
            ("2020-02-29", "B", 0.01),
            ("2020-02-29", "C", 0.00),
            ("2020-02-29", "D", -0.01),
            ("2020-02-29", "E", -0.02),
            ("2020-04-30", "A", 0.50),
            ("2020-04-30", "B", 0.00),
            ("2020-04-30", "C", 0.00),
            ("2020-04-30", "D", 0.00),
            ("2020-04-30", "E", -0.50),
            ("2020-05-31", "A", 0.01),
            ("2020-05-31", "B", 0.00),
            ("2020-05-31", "C", 0.00),
            ("2020-05-31", "D", 0.00),
            ("2020-05-31", "E", 0.00),
        ]
    )
    result = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is False
    assert result["reason"] == "missing_month"
    assert result["months"] == []
    consecutive = run_industry_study(
        _five_group_panel(),
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    for row in consecutive["months"]:
        formation = date.fromisoformat(row["formation_date"])
        holding = date.fromisoformat(row["holding_date"])
        assert holding == add_months(formation, 1)


def test_in_memory_duplicate_month_group_fails_closed() -> None:
    rows = _five_group_panel()
    rows.append(_row("2020-01-31", "A", -0.99))
    result = run_industry_study(
        rows,
        StudySpec(lookback=1, skip=0, trading_cost_bps=0.0, annual_borrow_bps=0.0),
    )
    assert result["ok"] is False
    assert result["reason"] == "duplicate_row"
    assert result["months"] == []


def test_etf_loader_uses_close_not_adjusted_close(tmp_path: Path) -> None:
    import pandas as pd

    idx = pd.to_datetime(["2020-01-31", "2020-02-28"])
    frame = pd.DataFrame({"close": [10.0, 20.0], "adjusted_close": [10.0, 10.0]}, index=idx)
    frame.index.name = "Date"
    frame.to_parquet(tmp_path / "XLB.parquet")
    panel, source = load_local_sector_etf_monthly(tmp_path, tickers=("XLB",))
    assert source["etf_proxy"] is True
    assert source["price_field"] == "close"
    assert source["price_basis"] == "split_adjusted_close"
    assert len(panel) == 1
    assert panel[0].ret == pytest.approx(1.0)

    missing_close = pd.DataFrame({"adjusted_close": [10.0, 11.0]}, index=idx)
    missing_close.index.name = "Date"
    missing_close.to_parquet(tmp_path / "XLE.parquet")
    with pytest.raises(IndustryStudyError) as exc:
        load_local_sector_etf_monthly(tmp_path, tickers=("XLE",))
    assert exc.value.reason in {"malformed_price_cache", "missing_source"}


def test_terminal_positions_stay_open_and_liquidation_is_uncharged() -> None:
    spec = StudySpec(lookback=1, skip=0, trading_cost_bps=10.0, annual_borrow_bps=120.0)
    result = run_industry_study(_five_group_panel(), spec)
    assert result["ok"] is True
    last = result["months"][-1]
    assert last["action"] == "rebalance"
    assert last["weights"] == {"A": 0.50, "E": -0.50}
    assert all(row.get("action") != "flatten_terminal" for row in result["months"])
    summary = result["summary"]
    assert summary["terminal_positions_open"] is True
    assert summary["terminal_liquidation_charged"] is False
    assert summary["terminal_open_gross"] > 0.0
    assert summary["terminal_estimated_liquidation_cost"] == pytest.approx(
        summary["terminal_estimated_liquidation_turnover"] * 10.0 / 10000.0
    )
    # Baseline equity stays on the open book. After-close is a separate diagnostic.
    assert summary["ending_equity_net"] == pytest.approx(last["equity_net"])
    assert summary["ending_equity_net_after_estimated_close"] == pytest.approx(
        summary["ending_equity_net"] * (1.0 - summary["terminal_estimated_liquidation_cost"])
    )
    assert summary["ending_equity_net_after_estimated_close"] < summary["ending_equity_net"]
    assert result["promotion"] is False
    assert result["profitability_claim"] is False
    assert "remain open" in " ".join(result["caveats"]).lower()
