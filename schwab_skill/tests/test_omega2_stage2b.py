from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pytest

from core.entry_timing_live_compare import (
    EMPIRICAL_BAND_QUANTILES,
    attribute_stage_a_observations,
    compare_live_to_offline,
    evidence_record_from_compare_report,
    exempt_stage_a_admits,
    extract_live_entry_shadow_metrics,
    load_stage_a_feature_rows,
)

PROFILE = "breakout_buffer_only_0.010"


def _failing_scan() -> dict[str, Any]:
    return {
        "stage_a_candidates": 911,
        "entry_shadow_would_filter_any": 876,
        "entry_shadow_stage2_evaluated": 239,
        "entry_shadow_stage2_would_filter_any": 231,
        "entry_timing_blocked": 231,
        "entry_timing_live_enforced": 1,
        "entry_timing_shadow_mode": "live",
        "entry_timing_shadow_profile": PROFILE,
        "horizon_admitted": 905,
        "pead_primary_admitted": 0,
        "overlap_with_stage2": 0,
        "scan_arm_flags": {"want_stage2": True, "want_breakout_quotes": False},
    }


def _offline() -> dict[str, Any]:
    return {
        "would_filter_pct_offline": 58.1,
        "would_filter_band_low": 29.9,
        "would_filter_band_high": 90.0,
        "pooled_would_filter_pct": 58.1,
        "expected_profile": PROFILE,
    }


def test_live_enforcement_excludes_exempt_horizon_admits() -> None:
    live = extract_live_entry_shadow_metrics(_failing_scan())
    assert live["rate_source"] == "live_enforcement"
    assert live["compare_would_filter"] == 231
    assert live["compare_denominator"] == 237
    assert live["would_filter_pct"] == pytest.approx(231 / 237 * 100)
    assert live["exempt_stage_a_admits"] == 905
    assert live["enforceable_stage_a_candidates"] == 6
    assert live["legacy_compare_denominator"] == 1142
    assert live["legacy_would_filter_pct"] == pytest.approx(231 / 1142 * 100)
    assert live["breakout_confirm_arm"] is False


def test_corrected_rate_still_fails_unchanged_band() -> None:
    assert EMPIRICAL_BAND_QUANTILES == (0.10, 0.95)
    result = compare_live_to_offline(extract_live_entry_shadow_metrics(_failing_scan()), _offline())
    assert result["verdict"] == "fail"
    assert any("97.5% outside band [30,90]" in err for err in result["errors"])


def test_exempt_counts_include_trimmed_horizon_and_pead_only() -> None:
    diag = {
        "horizon_admitted": 10,
        "horizon_cross_section_trimmed": 4,
        "pead_primary_admitted": 9,
        "overlap_with_stage2": 3,
    }
    assert exempt_stage_a_admits(diag) == {"horizon": 14, "pead_only": 6, "total": 20}


def test_no_exempt_admits_keeps_original_rate() -> None:
    live = extract_live_entry_shadow_metrics(
        {"stage_a_candidates": 47, "entry_timing_blocked": 41, "entry_timing_shadow_mode": "live"}
    )
    assert live["compare_denominator"] == 88
    assert live["would_filter_pct"] == live["legacy_would_filter_pct"]
    assert live["breakout_confirm_arm"] is None


def test_live_zero_blocks_ignores_research_would_filters() -> None:
    live = extract_live_entry_shadow_metrics(
        {
            "stage_a_candidates": 60,
            "horizon_admitted": 40,
            "entry_shadow_would_filter_any": 35,
            "entry_timing_blocked": 0,
            "entry_timing_shadow_mode": "live",
        }
    )
    assert live["rate_source"] == "live_enforcement"
    assert live["compare_denominator"] == 20
    assert live["would_filter_pct"] == 0.0


def test_shadow_mode_warns_on_mixed_population() -> None:
    live = extract_live_entry_shadow_metrics(
        {
            "stage_a_candidates": 100,
            "horizon_admitted": 40,
            "entry_shadow_would_filter_any": 50,
            "entry_timing_shadow_mode": "shadow",
            "entry_timing_shadow_profile": PROFILE,
        }
    )
    assert live["would_filter_pct"] == 50.0
    result = compare_live_to_offline(live, _offline())
    assert result["verdict"] == "warn"
    assert any("research admits" in w for w in result["warnings"])


def test_evidence_record_keeps_denominator_and_legacy_rate() -> None:
    live = extract_live_entry_shadow_metrics(_failing_scan())
    rec = evidence_record_from_compare_report({"live": live, "comparison": {"verdict": "fail"}, "live_meta": {}})
    assert rec["entry_timing_blocked"] == 231
    assert rec["compare_denominator"] == 237
    assert rec["exempt_stage_a_admits"] == 905
    assert rec["legacy_would_filter_pct"] == pytest.approx(20.2277, abs=1e-3)


def _row(ticker: str, decision: str, buffer: float | None = None, **extra: Any) -> dict[str, Any]:
    shadow = None if buffer is None else {"would_filter": buffer < 0.01, "breakout_buffer_pct": buffer}
    raw = {"record_type": "stage_a", "entry_timing_shadow": shadow, "horizon_hits": extra.pop("hits", [])}
    return {"ticker": ticker, "decision": decision, "raw_features_json": json.dumps(raw), **extra}


def _rows() -> list[dict[str, Any]]:
    return [
        _row("AAA", "entry_timing_blocked"),
        _row("BBB", "pass", 0.02, price=10.0),
        _row("CCC", "stage2_fail"),
        _row("DDD", "stage2_fail"),
        _row("EEE", "pts_52w_cap_blocked"),
        _row("FFF", "df_empty"),
        _row("GGG", "breakout_not_confirmed"),
        _row("HHH", "pass", 0.001),
        _row("CCC", "pass", -0.01, hits=["tsmom_12m"]),
        {"ticker": "BBB", "decision": "pass", "signal_score": 50, "raw_features_json": '{"record_type": "stage_b"}'},
    ]


def test_attribution_classifies_each_ticker_once() -> None:
    out = {r["ticker"]: r for r in attribute_stage_a_observations(_rows())}
    assert len(out) == 8
    assert {t: r["outcome"] for t, r in out.items()} == {
        "AAA": "blocked",
        "BBB": "passed",
        "CCC": "exempt_would_filter",
        "DDD": "excluded_not_stage2",
        "EEE": "passed_then_blocked_later",
        "FFF": "excluded_data_or_error",
        "GGG": "excluded_before_entry_timing",
        "HHH": "exempt_would_filter",
    }
    assert out["CCC"]["entry_family"] == "horizon"
    assert out["CCC"]["horizon_hits"] == ["tsmom_12m"]
    assert out["HHH"]["entry_family"] == "pead_only_inferred"
    assert out["AAA"]["buffer_recorded"] is False
    assert sum(r["in_legacy_denominator"] for r in out.values()) == 4
    assert sum(r["in_corrected_denominator"] for r in out.values()) == 2
    assert sum(r["in_numerator"] for r in out.values()) == 1


def test_attribution_shadow_mode_counts_would_filter() -> None:
    (row,) = attribute_stage_a_observations([_row("AAA", "pass", 0.002)], mode="shadow")
    assert row["outcome"] == "would_filter"
    assert row["in_numerator"] and row["in_corrected_denominator"]


def _feature_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE feature_store (scan_id TEXT, ticker TEXT, scan_ts TEXT, decision TEXT, "
        "price REAL, signal_score REAL, raw_features_json TEXT)"
    )
    for i, r in enumerate(_rows()):
        conn.execute(
            "INSERT INTO feature_store VALUES (?,?,?,?,?,?,?)",
            (
                "s1",
                r["ticker"],
                f"2026-12-28 18:00:{i:02d}",
                r["decision"],
                r.get("price"),
                r.get("signal_score"),
                r["raw_features_json"],
            ),
        )
    conn.commit()
    conn.close()


def test_cli_writes_attribution_without_touching_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts import compare_live_entry_shadow_to_offline as cli

    db = tmp_path / "web app.db"
    _feature_db(db)
    assert len(load_stage_a_feature_rows(db, "s1")) == 10

    art = tmp_path / "validation_artifacts"
    art.mkdir()
    (art / "entry_timing_shadow_counterfactual_control_legacy_aug.json").write_text(
        json.dumps({"breakout_buffer_only_sweep": [{"min_breakout_buffer_pct": 0.01, "retention_pct": 41.9}]}),
        encoding="utf-8",
    )
    diag = tmp_path / "diag.json"
    diag.write_text(json.dumps({"diagnostics": {**_failing_scan(), "scan_id": "s1"}}), encoding="utf-8")
    out = tmp_path / "obs" / "rows.jsonl"
    monkeypatch.setattr(cli, "SKILL_DIR", tmp_path)
    monkeypatch.setattr(
        sys,
        "argv",
        ["cli", "--sqlite", str(db), "--diagnostics-json", str(diag), "--attribution-out", str(out)],
    )
    assert cli.main() == 1
    printed = capsys.readouterr().out
    assert "231/237" in printed
    assert "legacy rate 231/1142 (20.2%)" in printed
    assert len(out.read_text(encoding="utf-8").splitlines()) == 8
    assert not (art / "live_entry_shadow_compare_control_legacy_aug.json").exists()
