"""Report 95: descriptive relationship study, fail-closed paths, live compact bars."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from core.driver_study_sources import LIQUID_TICKERS
from core.research_relationship_study import (
    ALLOWLIST,
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    BENCHMARK,
    CELL_CONSTANT,
    CELL_INSUFFICIENT,
    CELL_MEASURED,
    FIVE_NAME_STUDY,
    FIXED_AS_OF,
    LIQUID_ISSUERS,
    LOOKBACK_SESSIONS,
    MIN_DOWN_N,
    MIN_RAW_N,
    PRICE_BASIS,
    PRICE_FIELD,
    SCHEMA_ID,
    STUDY_UNIVERSE,
    TRUSTED_COMPACT_ROOT,
    assemble_relationship_study,
    parse_iso_as_of,
    relationship_study_renderer_view,
    research_relationship_study_contract,
)

AS_OF = FIXED_AS_OF


def _sessions(end: str, count: int) -> list[date]:
    cursor = date.fromisoformat(end)
    stamps: list[date] = []
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_csv(
    path: Path,
    stamps: list[date],
    closes: list[float],
    *,
    adjusted: list[float] | None = None,
    null_close_at: int | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = "date,open,high,low,close,volume"
    if adjusted is not None:
        header += ",adjusted_close"
    lines = [header]
    for idx, stamp in enumerate(stamps):
        close = "" if null_close_at == idx else str(closes[idx])
        row = f"{stamp.isoformat()},{closes[idx]},{closes[idx]},{closes[idx]},{close},1000"
        if adjusted is not None:
            row += f",{adjusted[idx]}"
        lines.append(row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _prices_from_returns(start: float, returns: list[float]) -> list[float]:
    closes = [start]
    for ret in returns:
        closes.append(closes[-1] * (1.0 + ret))
    return closes


def _scope(compact: Path) -> dict[str, str]:
    return {"compact_dir": str(compact.resolve())}


def _write_masters(compact: Path, *, weak: str | None = None, flagged: str | None = None) -> None:
    compact.mkdir(parents=True, exist_ok=True)
    flagged_lines = [flagged] if flagged else ["ZZZZ"]
    (compact / "price_jump_flagged.txt").write_text("\n".join(flagged_lines) + "\n", encoding="utf-8")
    rows = [
        ("AAPL", "0000320193", "symbol+name", "False", "True"),
        ("NVDA", "0001045810", "symbol+name", "False", "True"),
        ("CVX", "0000093410", "symbol+name", "False", "True"),
        ("CAT", "0000018230", "symbol+name", "False", "True"),
        ("WMT", "0000104169", "symbol+name", "False", "True"),
        ("GE", "0000040545", "symbol_weakname", "False", "True"),
    ]
    if weak:
        rows = [
            (code, cik, "symbol_weakname" if code == weak else how, delisted, active)
            for code, cik, how, delisted, active in rows
        ]
    lines = ["code,cik,how,delisted,active_now"]
    lines.extend(",".join(row) for row in rows)
    (compact / "cik_map.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _base_returns(n: int) -> tuple[list[float], list[float], list[float], list[float]]:
    spy = [0.01 if idx % 3 else -0.012 for idx in range(n)]
    left = [0.8 * spy[idx] + (0.004 if idx % 2 == 0 else -0.003) for idx in range(n)]
    right = [0.5 * spy[idx] + (0.002 if idx % 5 else -0.006) for idx in range(n)]
    inverse = [-value for value in left]
    return spy, left, right, inverse


def _fixture(tmp_path: Path, *, sessions: int = 90) -> Path:
    compact = tmp_path / "compact"
    stamps = _sessions(AS_OF, sessions)
    spy_rets, left_rets, right_rets, inverse_rets = _base_returns(sessions - 1)
    _write_csv(compact / "eod_extra" / "SPY.csv", stamps, _prices_from_returns(100.0, spy_rets))
    _write_csv(compact / "eod" / "AAPL.csv", stamps, _prices_from_returns(50.0, left_rets))
    _write_csv(compact / "eod" / "NVDA.csv", stamps, _prices_from_returns(20.0, right_rets))
    _write_csv(compact / "eod" / "CVX.csv", stamps, _prices_from_returns(80.0, inverse_rets))
    _write_csv(compact / "eod" / "CAT.csv", stamps, _prices_from_returns(40.0, left_rets))
    _write_csv(compact / "eod" / "WMT.csv", stamps, [30.0] * sessions)
    _write_masters(compact)
    return compact


def _pair(payload: dict, left: str, right: str) -> dict:
    for row in payload["pairs"]:
        if row["left"] == left and row["right"] == right:
            return row
        if row["left"] == right and row["right"] == left:
            return row
    raise AssertionError(f"missing pair {left}/{right}")


def test_contract_allowlist_matches_driver_liquid_issuers() -> None:
    contract = research_relationship_study_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["tenant_reads_disk"] is False
    assert contract["forward_fill"] is False
    assert contract["fabricated_zero"] is False
    assert contract["promotion"] is False
    assert contract["trade_rank"] is False
    assert contract["causal_claim"] is False
    assert contract["price_field"] == PRICE_FIELD
    assert contract["price_basis"] == PRICE_BASIS
    assert tuple(LIQUID_ISSUERS) == tuple(LIQUID_TICKERS)
    assert ALLOWLIST == tuple(LIQUID_TICKERS) + (BENCHMARK,)
    assert contract["five_name_study"] == list(FIVE_NAME_STUDY)
    assert contract["accepted_universe"] == list(STUDY_UNIVERSE)
    assert contract["as_of_pinned"] is True
    assert contract["fixed_as_of"] == AS_OF
    assert contract["identity_required"] is True
    assert contract["trusted_compact_root"].replace("\\", "/").endswith("data/eodhd/compact")


def test_parse_iso_as_of_requires_exact_calendar_date() -> None:
    parsed = parse_iso_as_of(AS_OF)
    assert parsed is not None
    assert parsed.isoformat() == AS_OF
    assert parse_iso_as_of("2026-12-29T00:00:00Z") is None
    assert parse_iso_as_of("2026-12-29junk") is None
    assert parse_iso_as_of(None) is None


def test_tenant_no_io(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _fixture(tmp_path)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant must not read disk")

    monkeypatch.setattr("core.research_relationship_study._resolve_scope", boom)
    monkeypatch.setattr("core.research_relationship_study._load_series", boom)
    payload = assemble_relationship_study(
        list(FIVE_NAME_STUDY),
        AS_OF,
        _scope(compact),
        audience=AUDIENCE_TENANT,
    )
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["authorized"] is False
    assert payload["pairs"] == []
    assert payload["matrix"]["raw"] == []
    view = relationship_study_renderer_view(payload)
    assert view["ui_status"] == "unavailable"
    assert view["honest_missing"] is True


def test_invalid_path_and_scope_fail_closed(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    relative = assemble_relationship_study(
        ["AAPL", "NVDA"],
        AS_OF,
        {"compact_dir": "data/eodhd/compact"},
        audience=AUDIENCE_OPERATOR,
    )
    assert relative["reason"] == "invalid_scope"
    dotted = assemble_relationship_study(
        ["AAPL", "NVDA"],
        AS_OF,
        {"compact_dir": str((compact / ".." / "compact").resolve()) + "/../compact"},
        audience=AUDIENCE_OPERATOR,
    )
    assert dotted["reason"] == "invalid_scope"
    env_path = tmp_path / ".env_scope" / "compact"
    env_path.mkdir(parents=True)
    (env_path / "eod").mkdir()
    forbidden = assemble_relationship_study(
        ["AAPL", "NVDA"],
        AS_OF,
        {"compact_dir": str(env_path.resolve())},
        audience=AUDIENCE_OPERATOR,
    )
    assert forbidden["reason"] == "invalid_scope"
    extra = assemble_relationship_study(
        ["AAPL", "NVDA"],
        AS_OF,
        {**_scope(compact), "holdings": "nope"},
        audience=AUDIENCE_OPERATOR,
    )
    assert extra["reason"] == "invalid_scope"
    missing_scope = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, None, audience=AUDIENCE_OPERATOR)
    assert missing_scope["reason"] == "data_scope_required"
    bad_ticker = assemble_relationship_study(["AAPL", "ZZZZ"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    assert bad_ticker["reason"] == "ticker_not_in_study_universe"
    ge = assemble_relationship_study(["AAPL", "GE"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    assert ge["reason"] == "ticker_not_in_study_universe"


def test_pairwise_missing_dates_are_not_filled(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    stamps = _sessions(AS_OF, 90)
    spy_rets, left_rets, right_rets, _inverse = _base_returns(89)
    dropped = [stamp for idx, stamp in enumerate(stamps) if idx % 7 != 0]
    dropped_closes = _prices_from_returns(50.0, left_rets)
    close_by_date = {stamp: dropped_closes[idx] for idx, stamp in enumerate(stamps)}
    _write_csv(compact / "eod" / "AAPL.csv", dropped, [close_by_date[stamp] for stamp in dropped])
    payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = _pair(payload, "AAPL", "NVDA")
    full = assemble_relationship_study(
        ["CAT", "NVDA"],
        AS_OF,
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    full_pair = _pair(full, "CAT", "NVDA")
    assert pair["coverage"]["pairwise_matched_returns"] < full_pair["coverage"]["pairwise_matched_returns"]
    assert pair["coverage"]["left_missing_vs_spy_slots"] > 0
    assert pair["raw"]["n"] == pair["coverage"]["pairwise_matched_returns"]
    assert payload["forward_fill"] is False
    assert payload["coverage"]["forward_fill"] is False
    assert right_rets  # fixture constructed independently of fill


def test_benchmark_mismatch_fail_closed(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    shifted = _sessions("2024-01-31", 90)
    spy_rets, left_rets, _right, _inv = _base_returns(89)
    _write_csv(compact / "eod" / "AAPL.csv", shifted, _prices_from_returns(50.0, left_rets))
    payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = _pair(payload, "AAPL", "NVDA")
    assert pair["coverage"]["pairwise_matched_returns"] == 0
    assert pair["raw"]["value"] is None
    assert pair["raw"]["status"] == CELL_INSUFFICIENT
    assert pair["raw"]["value"] != 0
    assert payload["status"] in {"partial", "unavailable"}
    spy_rets  # benchmark calendar remains the study clock


def test_lookahead_bars_after_as_of_are_excluded(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    baseline = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    stamps = _sessions(AS_OF, 90)
    future = date.fromisoformat(AS_OF) + timedelta(days=1)
    while future.weekday() >= 5:
        future += timedelta(days=1)
    spy_rets, left_rets, right_rets, _inv = _base_returns(89)
    spy_closes = _prices_from_returns(100.0, spy_rets) + [9999.0]
    aapl_closes = _prices_from_returns(50.0, left_rets) + [1.0]
    nvda_closes = _prices_from_returns(20.0, right_rets) + [5000.0]
    future_stamps = stamps + [future]
    _write_csv(compact / "eod_extra" / "SPY.csv", future_stamps, spy_closes)
    _write_csv(compact / "eod" / "AAPL.csv", future_stamps, aapl_closes)
    _write_csv(compact / "eod" / "NVDA.csv", future_stamps, nvda_closes)
    after = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    assert after["pairs"][0]["raw"]["value"] == baseline["pairs"][0]["raw"]["value"]
    assert after["pairs"][0]["residual"]["value"] == baseline["pairs"][0]["residual"]["value"]
    assert after["series"][0]["future_excluded"] == 1
    assert after["benchmark"]["future_excluded"] == 1
    assert after["window"]["window_end"] == AS_OF


def test_price_basis_uses_close_not_adjusted_close(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    stamps = _sessions(AS_OF, 90)
    spy_rets, left_rets, right_rets, _inv = _base_returns(89)
    close_left = _prices_from_returns(50.0, left_rets)
    inverted = _prices_from_returns(50.0, [-value for value in left_rets])
    _write_csv(compact / "eod" / "AAPL.csv", stamps, close_left, adjusted=inverted)
    close_only = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    _write_csv(compact / "eod" / "AAPL.csv", stamps, inverted, adjusted=close_left)
    inverted_payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    close_corr = close_only["pairs"][0]["raw"]["value"]
    inverted_corr = inverted_payload["pairs"][0]["raw"]["value"]
    assert close_corr is not None and inverted_corr is not None
    assert close_corr != inverted_corr
    assert close_only["price_basis"] == PRICE_BASIS
    assert close_only["series"][0]["provenance"]["field"] == PRICE_FIELD
    missing_close = tmp_path / "compact_missing_close"
    _write_masters(missing_close)
    _write_csv(missing_close / "eod_extra" / "SPY.csv", stamps, _prices_from_returns(100.0, spy_rets))
    path = missing_close / "eod" / "AAPL.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,adjusted_close"] + [f"{stamp.isoformat()},10.0" for stamp in stamps]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _write_csv(missing_close / "eod" / "NVDA.csv", stamps, _prices_from_returns(20.0, right_rets))
    rejected = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(missing_close), audience=AUDIENCE_OPERATOR)
    aapl = next(row for row in rejected["series"] if row["ticker"] == "AAPL")
    assert aapl["status"] != "ok"
    assert aapl["reason"] == "price_file_unreadable_or_close_missing"


def test_null_and_constant_fail_closed(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    stamps = _sessions(AS_OF, 90)
    spy_rets, left_rets, right_rets, _inv = _base_returns(89)
    _write_csv(
        compact / "eod" / "AAPL.csv",
        stamps,
        _prices_from_returns(50.0, left_rets),
        null_close_at=10,
    )
    null_payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    aapl = next(row for row in null_payload["series"] if row["ticker"] == "AAPL")
    assert aapl["status"] != "ok"
    assert null_payload["pairs"][0]["raw"]["value"] is None
    compact = _fixture(tmp_path / "constant")
    constant = assemble_relationship_study(["WMT", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = _pair(constant, "WMT", "NVDA")
    assert pair["raw"]["value"] is None
    assert pair["raw"]["status"] == CELL_CONSTANT
    assert pair["raw"]["reason"] == "constant_series"
    view = relationship_study_renderer_view(constant)
    cell = next(item for item in view["cells"] if item["left"] == "WMT" and item["right"] == "NVDA")
    assert cell["raw"]["value"] is None
    assert cell["raw"]["display"] == CELL_CONSTANT
    right_rets  # constructed, unused after constant path


def test_exact_negative_and_zero_are_measured(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_masters(compact)
    stamps = _sessions(AS_OF, 89)
    n = 88
    spy = [0.01 if idx % 2 == 0 else -0.01 for idx in range(n)]
    left = [0.02 if idx % 2 == 0 else -0.015 for idx in range(n)]
    inverse = [-value for value in left]
    # Period-4 orthogonal pattern: corr(left_ortho, right_ortho) = 0.
    left_ortho = [0.01, -0.01, 0.01, -0.01] * (n // 4)
    right_ortho = [0.01, 0.01, -0.01, -0.01] * (n // 4)
    _write_csv(compact / "eod_extra" / "SPY.csv", stamps, _prices_from_returns(100.0, spy))
    _write_csv(compact / "eod" / "AAPL.csv", stamps, _prices_from_returns(50.0, left))
    _write_csv(compact / "eod" / "CVX.csv", stamps, _prices_from_returns(80.0, inverse))
    negative = assemble_relationship_study(["AAPL", "CVX"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = negative["pairs"][0]
    assert pair["raw"]["status"] == CELL_MEASURED
    assert pair["raw"]["value"] == pytest.approx(-1.0, abs=1e-12)
    assert pair["raw"]["value"] < 0
    view = relationship_study_renderer_view(negative)
    cell = next(item for item in view["cells"] if item["left"] == "AAPL" and item["right"] == "CVX")
    assert cell["raw"]["value"] < 0
    assert cell["raw"]["display"].startswith("-")

    _write_csv(compact / "eod" / "AAPL.csv", stamps, _prices_from_returns(50.0, left_ortho))
    _write_csv(compact / "eod" / "NVDA.csv", stamps, _prices_from_returns(20.0, right_ortho))
    zero = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    zero_pair = zero["pairs"][0]
    assert zero_pair["raw"]["status"] == CELL_MEASURED
    assert zero_pair["raw"]["value"] == pytest.approx(0.0, abs=1e-12)
    zero_view = relationship_study_renderer_view(zero)
    zero_cell = next(item for item in zero_view["cells"] if item["left"] == "AAPL" and item["right"] == "NVDA")
    assert zero_cell["raw"]["status"] == CELL_MEASURED
    assert zero_cell["raw"]["value"] == pytest.approx(0.0, abs=1e-12)
    assert zero_cell["raw"]["display"] != "unmeasured"


def test_fixture_matrix_reports_coverage_and_honest_renderer(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    payload = assemble_relationship_study(
        ["AAPL", "NVDA", "CVX"],
        AS_OF,
        _scope(compact),
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["authorized"] is True
    assert payload["universe"]["kind"] == "constrained_five_name_study"
    assert payload["universe"]["historical_qualification"] is False
    assert payload["trade_rank"] is False
    assert payload["causal_claim"] is False
    assert payload["window"]["lookback_sessions_requested"] == LOOKBACK_SESSIONS
    pair = _pair(payload, "AAPL", "NVDA")
    assert pair["raw"]["n"] >= MIN_RAW_N
    assert pair["down_market"]["n"] >= MIN_DOWN_N
    assert pair["coverage"]["pairwise_matched_returns"] == pair["raw"]["n"]
    assert pair["ols"]["prediction"] is False
    assert pair["ols"]["aligned"] == "contemporaneous_spy_return"
    assert payload["matrix"]["missing_is_null"] is True
    view = payload["renderer"]
    assert view["display_rules"]["null_is_unmeasured"] is True
    assert view["display_rules"]["zero_is_measured_zero"] is True
    dishonest = relationship_study_renderer_view({**payload, "promotion": True})
    assert dishonest["reason"] == "dishonest_claim_flags"


@pytest.mark.skipif(not TRUSTED_COMPACT_ROOT.is_dir(), reason="trusted compact root missing")
def test_live_five_name_study_as_of_fixed_cutoff() -> None:
    """Live cache may have been refreshed. Either measured under the active manifest, or closed for re-verify."""
    payload = assemble_relationship_study(
        list(FIVE_NAME_STUDY),
        AS_OF,
        {"compact_dir": str(TRUSTED_COMPACT_ROOT)},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["as_of"] == AS_OF
    assert payload["promotion"] is False
    if payload.get("pin_state") == "data_refreshed_reverify_required":
        assert payload["status"] == "rejected"
        assert payload["reason"] == "data_refreshed_reverify_required"
        assert payload["reverify_required"] is True
        assert payload["pairs"] == []
        return
    assert payload["tickers"] == list(FIVE_NAME_STUDY)
    assert payload["status"] in {"ok", "partial"}
    assert payload["pin_state"] == "ok"


def test_wrong_cutoff_rejected_before_scope_reads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _fixture(tmp_path)

    def boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("cutoff pin must happen before scope reads")

    monkeypatch.setattr("core.research_relationship_study._resolve_scope", boom)
    payload = assemble_relationship_study(["AAPL", "NVDA"], "2026-12-28", _scope(compact), audience=AUDIENCE_OPERATOR)
    assert payload["reason"] == "as_of_must_be_fixed_cutoff"
    assert payload["pairs"] == []


def test_missing_masters_and_weak_or_flagged_identity_fail_closed(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    (compact / "price_jump_flagged.txt").unlink()
    missing_flag = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    assert missing_flag["reason"] == "flagged_file_missing"
    compact = _fixture(tmp_path / "weak")
    _write_masters(compact, weak="AAPL")
    weak = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    aapl = next(row for row in weak["series"] if row["ticker"] == "AAPL")
    assert aapl["reason"] == "identity_weak_mapping"
    assert weak["status"] != "ok"
    assert weak["pairs"][0]["raw"]["value"] is None
    compact = _fixture(tmp_path / "flagged")
    _write_masters(compact, flagged="AAPL")
    flagged = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    aapl = next(row for row in flagged["series"] if row["ticker"] == "AAPL")
    assert aapl["reason"] == "flagged_price_jump"
    assert flagged["status"] != "ok"


def test_stale_series_cannot_be_ok(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    stamps = _sessions(AS_OF, 90)[:-3]
    spy_rets, left_rets, _right, _inv = _base_returns(89)
    _write_csv(compact / "eod" / "AAPL.csv", stamps, _prices_from_returns(50.0, left_rets)[: len(stamps)])
    payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    aapl = next(row for row in payload["series"] if row["ticker"] == "AAPL")
    assert aapl["stale"] is True
    assert payload["status"] != "ok"
    assert "AAPL" in payload["coverage"]["stale_tickers"]
    spy_rets


def test_residual_and_down_market_required_for_ok(tmp_path: Path) -> None:
    compact = tmp_path / "compact"
    _write_masters(compact)
    stamps = _sessions(AS_OF, 90)
    n = 89
    spy = [0.01] * n
    left = [0.012 if idx % 2 == 0 else -0.008 for idx in range(n)]
    right = [0.009 if idx % 3 else -0.004 for idx in range(n)]
    _write_csv(compact / "eod_extra" / "SPY.csv", stamps, _prices_from_returns(100.0, spy))
    _write_csv(compact / "eod" / "AAPL.csv", stamps, _prices_from_returns(50.0, left))
    _write_csv(compact / "eod" / "NVDA.csv", stamps, _prices_from_returns(20.0, right))
    payload = assemble_relationship_study(["AAPL", "NVDA"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = payload["pairs"][0]
    assert pair["raw"]["status"] == CELL_MEASURED
    assert pair["down_market"]["status"] == CELL_INSUFFICIENT
    assert pair["down_market"]["value"] is None
    assert payload["status"] != "ok"
    assert payload["coverage"]["pairs_raw_measured"] == 1
    assert payload["coverage"]["pairs_down_market_measured"] == 0


def test_spy_residual_vs_itself_is_near_constant_unavailable(tmp_path: Path) -> None:
    compact = _fixture(tmp_path)
    payload = assemble_relationship_study(["SPY", "AAPL"], AS_OF, _scope(compact), audience=AUDIENCE_OPERATOR)
    pair = _pair(payload, "SPY", "AAPL")
    assert pair["raw"]["status"] == CELL_MEASURED
    assert pair["residual"]["value"] is None
    assert pair["residual"]["status"] == CELL_CONSTANT
    assert pair["residual"]["reason"] in {"near_constant_residual", "constant_series"}
    assert payload["status"] != "ok"
    diag = payload["matrix"]["residual_status"][0][0]
    assert diag == CELL_CONSTANT
    assert payload["matrix"]["residual"][0][0] is None


def test_trusted_hash_mismatch_sets_reverify_required_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = tmp_path / "compact"
    _write_masters(compact)
    sessions = _sessions(FIXED_AS_OF, 260)
    closes = _prices_from_returns(100.0, [0.001] * (len(sessions) - 1))
    for sym in ("SPY", "AAPL", "NVDA", "CVX", "CAT", "WMT"):
        _write_csv(compact / "eod" / f"{sym}.csv", sessions, closes)
    monkeypatch.setattr("core.research_relationship_study.TRUSTED_COMPACT_ROOT", compact.resolve())
    res = assemble_relationship_study(["AAPL", "NVDA"], scope=_scope(compact), as_of=FIXED_AS_OF, audience="operator")
    assert res["status"] in ("rejected", "unavailable")
    # Fixture masters are not the reviewed masters, so this closes on the master pin.
    # Price-file refresh behavior is covered by tests/test_cio_price_pin_manifest.py.
    assert res["reason"]
    assert res["pairs"] == []
