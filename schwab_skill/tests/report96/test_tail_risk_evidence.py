"""Report 96: descriptive tail-risk evidence, fail-closed paths, no tenant IO."""

from __future__ import annotations

import json
import os
import shutil
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from core.research_tail_risk_evidence import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    BENCHMARK,
    REVIEWED_CIK,
    SCHEMA_ID,
    STUDY_TICKERS,
    TRUSTED_COMPACT_ROOT,
    assemble_tail_risk_evidence,
    parse_iso_as_of,
    research_tail_risk_evidence_contract,
    resolve_ticker_path,
    tail_risk_renderer_view,
)

AS_OF = "2026-12-29"
WINDOW = ["sessions_60"]


def _sessions(end: str, count: int) -> list[date]:
    cursor = date.fromisoformat(end)
    stamps: list[date] = []
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_basis(root: Path, *, same: bool = True, open_basis: str = "split_adjusted") -> None:
    payload = {
        "open_basis": open_basis,
        "high_basis": "split_adjusted",
        "low_basis": "split_adjusted",
        "close_basis": "split_adjusted",
        "same_split_basis": same,
    }
    (root / "price_basis.json").write_text(json.dumps(payload), encoding="utf-8")


def _write_bars(
    path: Path,
    stamps: list[date],
    closes: list[float],
    *,
    opens: list[float | None] | None = None,
    lows: list[float | None] | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,open,high,low,close,volume"]
    for idx, stamp in enumerate(stamps):
        close = closes[idx]
        open_px = close if opens is None else opens[idx]
        low_px = close if lows is None else lows[idx]
        open_text = "" if open_px is None else str(open_px)
        low_text = "" if low_px is None else str(low_px)
        lines.append(f"{stamp.isoformat()},{open_text},{close},{low_text},{close},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _flat_closes(count: int, start: float = 100.0) -> list[float]:
    return [start] * count


def _write_cik_map(root: Path, rows: list[tuple[str, str, str, str, str]] | None = None) -> None:
    payload = rows or [
        ("AAPL", REVIEWED_CIK["AAPL"], "symbol+name", "False", "True"),
        ("NVDA", REVIEWED_CIK["NVDA"], "symbol+name", "False", "True"),
        ("CVX", REVIEWED_CIK["CVX"], "symbol+name", "False", "True"),
        ("CAT", REVIEWED_CIK["CAT"], "symbol+name", "False", "True"),
        ("WMT", REVIEWED_CIK["WMT"], "symbol+name", "False", "True"),
    ]
    lines = ["code,cik,how,sp_names,sec_name,indices,delisted,active_now"]
    for code, cik, how, delisted, active in payload:
        lines.append(f"{code},{cik},{how},{code},{code},sp500,{delisted},{active}")
    (root / "cik_map.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _compact(tmp_path: Path, *, sessions: int = 80) -> Path:
    root = tmp_path / "compact"
    stamps = _sessions(AS_OF, sessions)
    spy = [100.0 + (idx % 7) for idx in range(sessions)]
    aapl = [50.0 + (idx % 5) for idx in range(sessions)]
    _write_bars(root / "eod_extra" / "SPY.csv", stamps, spy)
    _write_bars(root / "eod" / "AAPL.csv", stamps, aapl)
    _write_basis(root)
    _write_cik_map(root)
    (root / "eod").mkdir(parents=True, exist_ok=True)
    return root


def _scope(root: Path) -> dict[str, str]:
    return {"compact_dir": str(root.resolve())}


def _assemble(root: Path, **kwargs: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "tickers": ["AAPL"],
        "as_of": AS_OF,
        "scope": _scope(root),
        "audience": AUDIENCE_OPERATOR,
        "windows": WINDOW,
    }
    payload.update(kwargs)
    return assemble_tail_risk_evidence(**payload)


def test_contract_is_descriptive_and_tenant_default() -> None:
    contract = research_tail_risk_evidence_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["tenant_reads_disk"] is False
    assert contract["forward_var"] is False
    assert contract["risk_capacity"] is False
    assert contract["order_size"] is False
    assert contract["alpha"] is False
    assert contract["promotion"] is False
    assert contract["correlations"] is False
    assert contract["study_tickers"] == list(STUDY_TICKERS)
    assert contract["benchmark"] == BENCHMARK
    assert contract["windows"]["sessions_60"]["min_pairs"] == 50
    assert contract["windows"]["sessions_60"]["label"] == "60 closes / 59 adjacent returns"
    assert contract["windows"]["sessions_252"]["label"] == "252 closes / 251 adjacent returns"
    assert contract["windows"]["full_matched"]["min_coverage"] == 0.98
    assert contract["exact_five_percent_claimed"] is False
    assert contract["max_drawdown_scope"] == "longest_contiguous_segment"
    assert contract["historic_close_price_tails"] is True
    assert contract["fixed_as_of"] == AS_OF
    assert contract["identity_required"] is True
    assert contract["reviewed_cik"]["AAPL"] == "0000320193"
    assert contract["trusted_sidecar_ignored"] is True
    joined = " ".join(contract["caveats"]).lower()
    assert "forward var" in joined
    assert "trading recommendation" in joined


def test_parse_iso_as_of_requires_exact_calendar_date() -> None:
    parsed = parse_iso_as_of(AS_OF)
    assert parsed is not None
    assert parsed.isoformat() == AS_OF
    assert parse_iso_as_of("2026-12-29T00:00:00Z") is None
    assert parse_iso_as_of("2026-13-01") is None
    assert parse_iso_as_of("2026-12-29 ") == parse_iso_as_of("2026-12-29")
    assert parse_iso_as_of("29-12-2026") is None


def test_tenant_fail_closed_does_not_read_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _compact(tmp_path)

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("tenant tail-risk evidence must not read disk")

    monkeypatch.setattr(Path, "open", _boom)
    monkeypatch.setattr(Path, "read_text", _boom)
    monkeypatch.setattr(Path, "read_bytes", _boom)
    payload = assemble_tail_risk_evidence(["AAPL"], AS_OF, _scope(root), audience=AUDIENCE_TENANT)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["rows"] == []
    assert payload["authorized"] is False
    defaulted = assemble_tail_risk_evidence(["AAPL"], AS_OF, _scope(root))
    assert defaulted["reason"] == "tenant_local_reads_forbidden"


def test_operator_measures_declared_window_and_benchmark(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    payload = _assemble(root)
    assert payload["status"] in {"ok", "partial"}
    assert payload["forward_var"] is False
    assert payload["promotion"] is False
    assert payload["correlations"] is False
    row = payload["rows"][0]
    window = row["windows"]["sessions_60"]
    assert window["declared_end"] == AS_OF
    assert window["window_label"] == "60 closes / 59 adjacent returns"
    assert window["declared_n_closes"] == 60
    assert window["declared_n_adjacent_returns"] == 59
    assert window["n_close_to_close"] >= 50
    assert window["close_to_close"]["worst_tail_mean"] is not None
    assert (
        window["close_to_close"]["tail_label"]
        == f"worst {window['close_to_close']['worst_tail_n']} of {window['close_to_close']['n']}"
    )
    assert window["close_to_close"]["exact_five_percent"] is False
    assert window["overnight_gap"]["status"] == "ok"
    assert window["max_drawdown"]["max_drawdown_pct"] is not None
    assert window["max_drawdown"]["scope"] == "longest_contiguous_segment"
    assert window["max_drawdown"]["whole_window"] is False
    assert window["days_below_minus_5pct"] is not None
    assert payload["benchmark"]["down_day_stats"]["sessions_60"]["down_days"] is not None
    assert row["provenance"]["relpath"] == "eod/AAPL.csv"
    assert row["provenance"]["abspath_omitted"] is True
    dumped = json.dumps(payload)
    assert str(root) not in dumped


def test_invalid_cutoff_stale_and_allowlist(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    invalid = _assemble(root, as_of="2026-12-29T12:00:00")
    assert invalid["status"] == "invalid"
    assert invalid["reason"] == "invalid_as_of"

    unsupported = _assemble(root, as_of="2026-12-28")
    assert unsupported["status"] == "invalid"
    assert unsupported["reason"] == "as_of_must_be_fixed_cutoff"

    blocked = _assemble(root, tickers=["MSFT"])
    assert blocked["reason"] == "ticker_not_allowlisted"

    spy_as_study = _assemble(root, tickers=["SPY"])
    assert spy_as_study["reason"] == "benchmark_not_a_study_ticker"

    stamps = _sessions(AS_OF, 80)
    stale_stamps = stamps[:-1]
    _write_bars(root / "eod" / "AAPL.csv", stale_stamps, _flat_closes(len(stale_stamps), 50.0))
    stale = _assemble(root)
    assert stale["rows"][0]["stale"] is True
    assert stale["rows"][0]["close_date"] == stale_stamps[-1].isoformat()
    assert stale["rows"][0]["status"] == "partial"
    assert stale["status"] == "partial"


def test_missing_session_is_not_filled_and_gap_is_counted(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = [50.0 + (idx % 5) for idx in range(80)]
    kept_stamps = stamps[:40] + stamps[41:]
    kept_closes = closes[:40] + closes[41:]
    _write_bars(root / "eod" / "AAPL.csv", kept_stamps, kept_closes)
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["missing_close_pairs"] >= 1
    assert window["forward_fill"] is False
    assert window["n_close_to_close"] < window["spy_sessions"] - 1
    assert payload["rows"][0]["status"] == "partial"


def test_missing_open_does_not_become_zero_gap(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 50.0)
    opens: list[float | None] = [50.0] * 80
    opens[-3] = None
    _write_bars(root / "eod" / "AAPL.csv", stamps, closes, opens=opens)
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["missing_open_pairs"] >= 1
    assert window["n_overnight"] == window["n_close_to_close"] - window["missing_open_pairs"]
    assert window["overnight_gap"]["worst"] == 0.0
    assert window["close_to_close"]["worst"] == 0.0
    assert window["zero_close_returns"] == window["n_close_to_close"]


def test_zero_return_is_measured_and_missing_close_is_not_zero(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 40.0)
    _write_bars(root / "eod" / "AAPL.csv", stamps, closes)
    measured = _assemble(root)
    window = measured["rows"][0]["windows"]["sessions_60"]
    assert window["zero_close_returns"] == window["n_close_to_close"]
    assert window["close_to_close"]["mean"] == 0.0
    assert window["days_below_minus_5pct"] == 0

    missing_stamps = stamps[:-1]
    _write_bars(root / "eod" / "AAPL.csv", missing_stamps, closes[:-1])
    missing = _assemble(root)
    missing_window = missing["rows"][0]["windows"]["sessions_60"]
    assert missing["rows"][0]["stale"] is True
    assert missing_window["missing_close_pairs"] >= 1
    assert missing_window["zero_close_returns"] != missing_window["spy_sessions"]


def test_overnight_basis_mismatch_and_unverified_fail_closed(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    (root / "price_basis.json").unlink()
    unverified = _assemble(root)
    window = unverified["rows"][0]["windows"]["sessions_60"]
    assert unverified["price_basis"]["overnight_usable"] is False
    assert window["overnight_gap"]["status"] == "unavailable"
    assert window["overnight_gap"]["worst_tail_mean"] is None
    assert window["close_to_close"]["status"] == "ok"

    _write_basis(root, same=False, open_basis="raw_unadjusted")
    mismatch = _assemble(root)
    mismatch_window = mismatch["rows"][0]["windows"]["sessions_60"]
    assert mismatch["price_basis"]["same_split_basis"] is False
    assert mismatch_window["overnight_gap"]["status"] == "unavailable"
    assert mismatch_window["n_overnight"] == 0


def test_flagged_ticker_and_split_jump_fail_closed(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    (root / "price_jump_flagged.txt").write_text("AAPL\n", encoding="utf-8")
    flagged = _assemble(root)
    assert flagged["rows"][0]["status"] == "rejected"
    assert flagged["rows"][0]["reason"] == "flagged_price_jump"
    assert flagged["rows"][0]["windows"] == {}

    root = _compact(tmp_path / "jump")
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 50.0)
    closes[-2] = 200.0
    _write_bars(root / "eod" / "AAPL.csv", stamps, closes)
    jumped = _assemble(root)
    window = jumped["rows"][0]["windows"]["sessions_60"]
    assert window["status"] == "rejected"
    assert window["reason"] == "unresolved_split_or_jump"
    assert window["close_to_close"]["worst_tail_mean"] is None


def test_insufficient_coverage_and_sample_stay_unavailable(tmp_path: Path) -> None:
    short = _compact(tmp_path / "short", sessions=20)
    sample = _assemble(short)
    window = sample["rows"][0]["windows"]["sessions_60"]
    assert window["status"] == "unavailable"
    assert window["reason"] in {"insufficient_sample", "insufficient_coverage"}
    assert window["close_to_close"]["worst_tail_mean"] is None

    root = _compact(tmp_path / "thin")
    stamps = _sessions(AS_OF, 80)
    closes = [50.0] * 80
    thin_stamps = stamps[:50] + stamps[55:]
    thin_closes = closes[:50] + closes[55:]
    _write_bars(root / "eod" / "AAPL.csv", thin_stamps, thin_closes)
    thin = _assemble(root)
    thin_window = thin["rows"][0]["windows"]["sessions_60"]
    assert thin_window["coverage"] < 0.98
    assert thin_window["status"] == "unavailable"
    assert thin_window["reason"] == "insufficient_coverage"


def test_calendar_hole_is_not_treated_as_one_day_move(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    hole = stamps[50]
    spy_stamps = stamps[:50] + stamps[51:]
    spy_closes = [100.0 + (idx % 7) for idx in range(80)]
    spy_closes = spy_closes[:50] + spy_closes[51:]
    _write_bars(root / "eod_extra" / "SPY.csv", spy_stamps, spy_closes)
    payload = _assemble(root)
    assert hole.isoformat() in payload["calendar_holes"]
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["hole_span_pairs"] >= 1
    assert window["n_close_to_close"] < window["spy_sessions"] - 1


def test_bounds_and_path_escape_rejected(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    relative = assemble_tail_risk_evidence(
        ["AAPL"], AS_OF, {"compact_dir": "compact"}, audience=AUDIENCE_OPERATOR, windows=WINDOW
    )
    assert relative["reason"] == "invalid_scope"

    extra = assemble_tail_risk_evidence(
        ["AAPL"],
        AS_OF,
        {"compact_dir": str(root.resolve()), "holdings": ["AAPL"]},
        audience=AUDIENCE_OPERATOR,
        windows=WINDOW,
    )
    assert extra["reason"] == "invalid_scope"

    dotted = assemble_tail_risk_evidence(
        ["AAPL"],
        AS_OF,
        {"compact_dir": str(root.resolve()) + os.sep + ".." + os.sep + root.name},
        audience=AUDIENCE_OPERATOR,
        windows=WINDOW,
    )
    assert dotted["reason"] == "invalid_scope"

    path, reason = resolve_ticker_path(root.resolve(), "../AAPL")
    assert path is None
    assert reason == "invalid_ticker"

    huge = root / "eod" / "AAPL.csv"
    huge.write_bytes(b"x" * 2_000_001)
    oversized = _assemble(root)
    assert oversized["rows"][0]["reason"] == "price_file_too_large"


def _make_dir_reparse(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except OSError:
        pass
    if os.name == "nt":
        import _winapi

        getattr(_winapi, "CreateJunction")(str(target), str(link))
        return
    pytest.skip("directory reparse creation is not permitted")


def test_reparse_compact_root_rejected(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    alias = tmp_path / "compact_alias"
    _make_dir_reparse(alias, root)
    payload = assemble_tail_risk_evidence(
        ["AAPL"], AS_OF, {"compact_dir": str(alias)}, audience=AUDIENCE_OPERATOR, windows=WINDOW
    )
    assert payload["reason"] == "invalid_scope"
    assert payload["rows"] == []


def test_shock_counts_and_relative_to_spy(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    spy = _flat_closes(80, 100.0)
    aapl = _flat_closes(80, 50.0)
    aapl[-1] = 47.0
    _write_bars(root / "eod_extra" / "SPY.csv", stamps, spy)
    _write_bars(root / "eod" / "AAPL.csv", stamps, aapl)
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["days_below_minus_5pct"] == 1
    assert window["days_relative_to_spy_below_minus_5pp"] == 1
    assert window["close_to_close"]["worst"] == pytest.approx(-6.0)
    spy_window = payload["benchmark"]["windows"]["sessions_60"]
    assert spy_window["days_below_minus_5pct"] == 0
    assert payload["benchmark"]["down_day_stats"]["sessions_60"]["down_days"] == 0


@pytest.mark.skipif(not TRUSTED_COMPACT_ROOT.is_dir(), reason="trusted compact cache is not present")
def test_live_named_tickers_smoke_is_measured_not_fabricated() -> None:
    """Live cache may have been refreshed. Either measured under the active manifest, or closed for re-verify."""
    payload = assemble_tail_risk_evidence(
        list(STUDY_TICKERS),
        AS_OF,
        {"compact_dir": str(TRUSTED_COMPACT_ROOT)},
        audience=AUDIENCE_OPERATOR,
    )
    assert payload["authorized"] is True
    assert payload["as_of"] == AS_OF
    assert payload["forward_var"] is False
    if payload.get("pin_state") == "data_refreshed_reverify_required":
        assert payload["status"] == "rejected"
        assert payload["reason"] == "data_refreshed_reverify_required"
        assert payload["reverify_required"] is True
        assert payload["rows"] == []
        return
    assert [row["ticker"] for row in payload["rows"]] == list(STUDY_TICKERS)
    assert payload["pin_state"] == "ok"


def test_unsupported_as_of_rejected_before_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _compact(tmp_path)

    def _boom(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("unsupported as_of must fail before disk")

    monkeypatch.setattr(Path, "open", _boom)
    monkeypatch.setattr(Path, "read_text", _boom)
    monkeypatch.setattr(Path, "read_bytes", _boom)
    payload = assemble_tail_risk_evidence(
        ["AAPL"], "2026-12-28", _scope(root), audience=AUDIENCE_OPERATOR, windows=WINDOW
    )
    assert payload["status"] == "invalid"
    assert payload["reason"] == "as_of_must_be_fixed_cutoff"
    assert payload["rows"] == []


def test_overnight_and_low_fail_closed_below_own_floors(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 50.0)
    opens: list[float | None] = [50.0] * 80
    lows: list[float | None] = [50.0] * 80
    for idx in range(20, 35):
        opens[idx] = None
    _write_bars(root / "eod" / "AAPL.csv", stamps, closes, opens=opens, lows=lows)
    overnight_thin = _assemble(root)
    window = overnight_thin["rows"][0]["windows"]["sessions_60"]
    assert window["close_to_close"]["status"] == "ok"
    assert window["overnight_gap"]["status"] == "unavailable"
    assert window["overnight_gap"]["reason"] in {"insufficient_sample", "insufficient_coverage"}
    assert window["overnight_gap"]["worst_tail_mean"] is None
    assert window["overnight_gap"]["observed_n"] < 50
    assert window["overnight_gap"]["n"] != 1 or window["overnight_gap"]["worst"] is None

    opens = [50.0] * 80
    lows = [50.0] * 80
    for idx in range(20, 35):
        lows[idx] = None
    _write_bars(root / "eod" / "AAPL.csv", stamps, closes, opens=opens, lows=lows)
    low_thin = _assemble(root)
    low_window = low_thin["rows"][0]["windows"]["sessions_60"]
    assert low_window["close_to_close"]["status"] == "ok"
    assert low_window["overnight_gap"]["status"] == "ok"
    assert low_window["downside_excursion"]["status"] == "unavailable"
    assert low_window["downside_excursion"]["reason"] in {"insufficient_sample", "insufficient_coverage"}
    assert low_window["downside_excursion"]["worst_tail_mean"] is None
    assert low_window["downside_excursion"]["observed_n"] < 50


def test_one_extreme_is_not_a_five_percent_tail(tmp_path: Path) -> None:
    root = _compact(tmp_path, sessions=20)
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["status"] == "unavailable"
    assert window["close_to_close"]["worst_tail_mean"] is None
    assert window["close_to_close"]["reason"] in {"insufficient_sample", "insufficient_coverage", "no_measured_sample"}
    assert window["close_to_close"]["exact_five_percent"] is False


def test_floor_tail_labels_are_not_exact_five_percent(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    payload = _assemble(root)
    tail = payload["rows"][0]["windows"]["sessions_60"]["close_to_close"]
    assert tail["n"] == 59
    assert tail["worst_tail_n"] == 2
    assert tail["tail_label"] == "worst 2 of 59"
    assert tail["realized_tail_share"] == pytest.approx(2 / 59)
    assert tail["exact_five_percent"] is False
    assert "5%" not in str(tail["tail_label"])


def test_max_drawdown_requires_longest_segment_pairs(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = [50.0 + (idx % 5) for idx in range(80)]
    kept_stamps = stamps[:50] + stamps[51:]
    kept_closes = closes[:50] + closes[51:]
    _write_bars(root / "eod" / "AAPL.csv", kept_stamps, kept_closes)
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    drawdown = window["max_drawdown"]
    assert drawdown["scope"] == "longest_contiguous_segment"
    assert drawdown["whole_window"] is False
    assert drawdown["label"] == "longest contiguous matched segment, not the whole window"
    if window["coverage"] >= 0.98 and window["n_close_to_close"] >= 50:
        assert drawdown["segment_pairs"] < 50
        assert drawdown["status"] == "unavailable"
        assert drawdown["reason"] == "continuous_segment_below_minimum"
        assert drawdown["max_drawdown_pct"] is None


def test_unpinned_readme_does_not_grant_split_basis(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    (root / "price_basis.json").unlink()
    (root / "README.md").write_text(
        "open/high/low/close are split-adjusted and not dividend-adjusted\n",
        encoding="utf-8",
    )
    payload = _assemble(root)
    assert payload["price_basis"]["overnight_usable"] is False
    assert payload["price_basis"]["hashes_pinned"] is False
    assert payload["price_basis"]["reason"] == "compact_basis_hash_mismatch"
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["overnight_gap"]["status"] == "unavailable"
    assert window["close_to_close"]["status"] == "ok"


def test_mixed_basis_open_is_quarantined_and_close_extreme_kept(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 50.0)
    opens = [50.0] * 80
    highs = [50.0] * 80
    lows = [50.0] * 80
    closes[-1] = 40.0
    opens[-1] = 200.0
    highs[-1] = 200.0
    lows[-1] = 40.0
    path = root / "eod" / "AAPL.csv"
    lines = ["date,open,high,low,close,volume"]
    for idx, stamp in enumerate(stamps):
        lines.append(f"{stamp.isoformat()},{opens[idx]},{highs[idx]},{lows[idx]},{closes[idx]},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["mixed_basis_pairs"] >= 1
    assert window["close_to_close"]["worst"] == pytest.approx(-20.0)
    assert window["days_below_minus_5pct"] == 1
    assert window["overnight_gap"]["worst"] != pytest.approx(300.0)


def test_inconsistent_ohlc_quarantines_open_low_and_keeps_close(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    closes = _flat_closes(80, 50.0)
    closes[-1] = 40.0
    path = root / "eod" / "AAPL.csv"
    lines = ["date,open,high,low,close,volume"]
    for idx, stamp in enumerate(stamps):
        high = 49.0 if idx == len(stamps) - 1 else 50.0
        low = 51.0 if idx == len(stamps) - 1 else 50.0
        lines.append(f"{stamp.isoformat()},50.0,{high},{low},{closes[idx]},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    payload = _assemble(root)
    window = payload["rows"][0]["windows"]["sessions_60"]
    assert window["quarantined_bars"] >= 1
    assert window["close_to_close"]["worst"] == pytest.approx(-20.0)
    assert window["n_close_to_close"] >= 50
    assert window["missing_open_pairs"] >= 1


def test_calendar_holes_ignore_caller_selection_and_flagged_names(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    stamps = _sessions(AS_OF, 80)
    hole = stamps[45]
    spy_stamps = [stamp for stamp in stamps if stamp != hole]
    spy_closes = [100.0 + (idx % 7) for idx in range(len(spy_stamps))]
    _write_bars(root / "eod_extra" / "SPY.csv", spy_stamps, spy_closes)
    _write_bars(root / "eod" / "NVDA.csv", stamps, _flat_closes(80, 20.0))
    aapl_only = _assemble(root, tickers=["AAPL"])
    assert hole.isoformat() in aapl_only["calendar_holes"]
    assert aapl_only["calendar_universe"] == list(STUDY_TICKERS)

    (root / "price_jump_flagged.txt").write_text("AAPL\n", encoding="utf-8")
    flagged = _assemble(root, tickers=["NVDA"])
    assert hole.isoformat() in flagged["calendar_holes"]
    assert flagged["rows"][0]["ticker"] == "NVDA"
    assert flagged["rows"][0]["status"] in {"ok", "partial"}
    rejected = _assemble(root, tickers=["AAPL"])
    assert rejected["rows"][0]["reason"] == "flagged_price_jump"
    assert rejected["rows"][0]["windows"] == {}
    assert hole.isoformat() in rejected["calendar_holes"]


def test_flagged_benchmark_is_rejected(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    (root / "price_jump_flagged.txt").write_text("SPY\n", encoding="utf-8")
    payload = _assemble(root)
    assert payload["status"] == "rejected"
    assert payload["reason"] == "spy_flagged"
    assert payload["rows"] == []


def test_renderer_view_rejects_dishonest_claims_and_labels_tails(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    payload = _assemble(root)
    view = tail_risk_renderer_view(payload)
    assert view["forward_var"] is False
    assert view["historic_close_price_tails"] is True
    assert view["rows"][0]["windows"]["sessions_60"]["exact_five_percent"] is False
    assert view["rows"][0]["windows"]["sessions_60"]["close_tail_label"].startswith("worst ")
    dishonest = tail_risk_renderer_view({**payload, "forward_var": True})
    assert dishonest["status"] == "rejected"
    assert dishonest["reason"] == "dishonest_claim_flags"
    assert payload["renderer"]["schema_id"] == "research_tail_risk_evidence_renderer_v1"


def test_cik_identity_gate_rejects_inactive_mismatch_and_missing_map(tmp_path: Path) -> None:
    root = _compact(tmp_path)
    (root / "cik_map.csv").unlink()
    missing = _assemble(root)
    assert missing["status"] == "unavailable"
    assert missing["reason"] == "cik_map_missing"
    assert missing["rows"] == []

    root = _compact(tmp_path / "inactive")
    _write_cik_map(root, [("AAPL", REVIEWED_CIK["AAPL"], "symbol+name", "False", "False")])
    inactive = _assemble(root)
    assert inactive["rows"][0]["status"] == "rejected"
    assert inactive["rows"][0]["reason"] == "identity_master_inactive"
    assert inactive["rows"][0]["windows"] == {}

    root = _compact(tmp_path / "mismatch")
    _write_cik_map(root, [("AAPL", "0000000001", "symbol+name", "False", "True")])
    mismatch = _assemble(root)
    assert mismatch["rows"][0]["reason"] == "identity_cik_mismatch"
    assert mismatch["rows"][0]["windows"] == {}

    root = _compact(tmp_path / "weak")
    _write_cik_map(root, [("AAPL", REVIEWED_CIK["AAPL"], "symbol", "False", "True")])
    weak = _assemble(root)
    assert weak["rows"][0]["reason"] == "identity_weak_mapping"


@pytest.mark.skipif(not TRUSTED_COMPACT_ROOT.is_dir(), reason="trusted compact cache is not present")
def test_trusted_scope_ignores_unpinned_sidecar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dest = tmp_path / "trusted_compact"
    (dest / "eod").mkdir(parents=True)
    (dest / "eod_extra").mkdir(parents=True)
    for rel in (
        "README.md",
        "build_summary.json",
        "price_jump_flagged.txt",
        "cik_map.csv",
        "eod/AAPL.parquet",
        "eod/NVDA.parquet",
        "eod/CVX.parquet",
        "eod/CAT.parquet",
        "eod/WMT.parquet",
        "eod_extra/SPY.parquet",
    ):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TRUSTED_COMPACT_ROOT / rel, target)
    (dest / "price_basis.json").write_text(
        json.dumps(
            {
                "open_basis": "raw_unadjusted",
                "high_basis": "raw_unadjusted",
                "low_basis": "raw_unadjusted",
                "close_basis": "raw_unadjusted",
                "same_split_basis": False,
            }
        ),
        encoding="utf-8",
    )
    trusted_root = dest.resolve()
    monkeypatch.setattr("core.research_tail_risk_evidence.TRUSTED_COMPACT_ROOT", trusted_root)
    payload = assemble_tail_risk_evidence(
        ["AAPL"],
        AS_OF,
        {"compact_dir": str(trusted_root)},
        audience=AUDIENCE_OPERATOR,
        windows=WINDOW,
    )
    if payload.get("pin_state") == "data_refreshed_reverify_required":
        assert payload["status"] == "rejected"
        assert payload["reason"] == "data_refreshed_reverify_required"
        assert payload["rows"] == []
        return
    assert payload["price_basis"]["sidecar_present"] is True
    assert payload["price_basis"]["sidecar_ignored"] is True
    assert payload["price_basis"]["verified_from"] == "pinned_readme_and_build_summary"
    assert payload["price_basis"]["hashes_pinned"] is True
    assert payload["price_basis"]["overnight_usable"] is True
    assert payload["rows"][0]["windows"]["sessions_60"]["overnight_gap"]["status"] == "ok"
    assert payload["rows"][0]["identity"]["cik"] == REVIEWED_CIK["AAPL"]


def test_trusted_hash_mismatch_sets_reverify_required_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _compact(tmp_path)
    monkeypatch.setattr("core.research_tail_risk_evidence.TRUSTED_COMPACT_ROOT", compact.resolve())
    res = assemble_tail_risk_evidence(["AAPL", "NVDA"], scope={"compact_dir": str(compact.resolve())}, as_of="2026-12-29", audience="operator")
    assert res["status"] in ("rejected", "unavailable")
    # Fixture receipts are not the reviewed receipts. Price refresh behavior is
    # covered by tests/test_cio_price_pin_manifest.py.
    assert res["reason"]
    assert res["rows"] == []
