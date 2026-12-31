"""Interactive driver-study delivery: compact summary, untouched full export."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from cio_evidence_support import study_payload

from core.driver_study_delivery import (
    DOWNSAMPLE_METHOD,
    ROLLING_DISPLAY_CAP,
    compact_driver_study_payload,
    compact_industry_study_payload,
    deliver_driver_study_payload,
    deliver_industry_study_payload,
    downsample_rolling_windows,
    full_driver_study_export,
    full_industry_study_export,
    payload_utf8_bytes,
)
from core.driver_study_service import (
    tenant_driver_studies_unavailable,
    tenant_industry_study_unavailable,
)

FIXTURE_DIR = Path(r"D:/TradingBot_alpha_evidence_20261229/driver_studies_repaired_smoke")
DAILY_PATH = FIXTURE_DIR / "daily.json"
WEEKLY_PATH = FIXTURE_DIR / "weekly.json"
INDUSTRY_PATH = FIXTURE_DIR / "industry.json"
EXPECTED_BYTES = {
    "daily": 4_987_694,
    "weekly": 1_026_290,
    "industry": 804_834,
}
METRIC_KEYS = (
    "coefficient",
    "exposure_per_1pct",
    "ci_low",
    "ci_high",
    "ci95_low",
    "ci95_high",
    "partial_r2",
    "n",
    "sample_start",
    "sample_end",
    "status",
    "reason",
)
HOLDINGS_KEYS = ("weights", "longs", "shorts", "signals", "eligible_groups")


def _load(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def _savings(original: Any, compact: Any) -> float:
    before = payload_utf8_bytes(original)
    after = payload_utf8_bytes(compact)
    assert before > 0
    return 1.0 - (after / before)


def _assert_metric_identity(original: dict[str, Any], compact: dict[str, Any]) -> None:
    assert compact["status"] == original["status"]
    assert compact["ok"] == original["ok"]
    assert compact["as_of"] == original["as_of"]
    assert compact["frequency"] == original["frequency"]
    assert compact["source"] == original["source"]
    assert compact["driver"] == original["driver"]
    assert compact["cohort"] == original["cohort"]
    assert compact["period"] == original["period"]
    assert compact["finding"] == original["finding"]
    assert compact["methods"] == original["methods"]
    assert compact["units"] == original["units"]
    assert compact["load_gaps"] == original["load_gaps"]
    for left, right in zip(original["exposures"], compact["exposures"], strict=True):
        for key in METRIC_KEYS:
            assert right.get(key) == left.get(key)
        assert right["holdout"] == left["holdout"]
        assert right["period"] == left["period"]
        assert right["name"] == left["name"]
        assert right["role"] == left["role"]
        assert right["rolling_full_count"] == len(left["rolling"])
        assert right["rolling_display_count"] == len(right["rolling"])
        assert right["rolling_display_count"] <= ROLLING_DISPLAY_CAP
        ends = [row.get("end") for row in right["rolling"]]
        assert ends == sorted(ends)
        if left["rolling"]:
            assert right["rolling"][0]["end"] == left["rolling"][0]["end"]
            assert right["rolling"][-1]["end"] == left["rolling"][-1]["end"]
            assert right["rolling"][0]["coefficient"] == left["rolling"][0]["coefficient"]
            assert right["rolling"][-1]["coefficient"] == left["rolling"][-1]["coefficient"]


@pytest.mark.skipif(not FIXTURE_DIR.is_dir(), reason="repaired driver-study smoke evidence is absent")
def test_repaired_smoke_fixture_sizes_match_root_measurement() -> None:
    assert DAILY_PATH.stat().st_size == EXPECTED_BYTES["daily"]
    assert WEEKLY_PATH.stat().st_size == EXPECTED_BYTES["weekly"]
    assert INDUSTRY_PATH.stat().st_size == EXPECTED_BYTES["industry"]
    daily = _load(DAILY_PATH)
    weekly = _load(WEEKLY_PATH)
    industry = _load(INDUSTRY_PATH)
    assert payload_utf8_bytes(daily) == EXPECTED_BYTES["daily"]
    assert payload_utf8_bytes(weekly) == EXPECTED_BYTES["weekly"]
    assert payload_utf8_bytes(industry) == EXPECTED_BYTES["industry"]
    assert [row["ticker"] for row in daily["exposures"]] == ["CVX", "XOM", "CAT", "GE", "WMT"]
    assert all(len(row["rolling"]) >= 3900 for row in daily["exposures"])
    assert all(len(row["rolling"]) == 808 for row in weekly["exposures"])
    summary = compact_industry_study_payload(industry)["summary"]
    assert summary["ending_equity_net"] == 0.8834003081789282
    assert summary["terminal_estimated_liquidation_cost"] == 0.001024326995656837


def test_daily_and_weekly_compact_preserve_metrics_and_cut_bytes() -> None:
    for frequency, minimum in (("daily", 0.85), ("weekly", 0.50)):
        original = study_payload(frequency)
        frozen = copy.deepcopy(original)
        compact = compact_driver_study_payload(original)
        again = compact_driver_study_payload(original)
        assert original == frozen
        assert compact == again
        _assert_metric_identity(original, compact)
        for row in compact["exposures"]:
            assert row["display_count"] <= ROLLING_DISPLAY_CAP
            assert "Raw full export is available" in row["chart_label"]
            if row["display_count"] != row["full_count"]:
                assert row["downsample_method"] == DOWNSAMPLE_METHOD
                assert "Not all points are shown" in row["chart_label"]
                assert "All " not in row["chart_label"]
        saved = _savings(original, compact)
        assert saved >= minimum, f"{frequency} savings {saved:.4f} < {minimum}"
        exported = full_driver_study_export(original)
        assert exported == frozen
        assert payload_utf8_bytes(exported) == payload_utf8_bytes(original)
        assert deliver_driver_study_payload(original, view="full") == frozen
        assert deliver_driver_study_payload(original, view="summary") == compact


def test_industry_compact_keeps_metrics_curve_and_terminal_disclosure() -> None:
    original = study_payload("industry")
    frozen = copy.deepcopy(original)
    compact = compact_industry_study_payload(original)
    again = compact_industry_study_payload(original)
    assert original == frozen
    assert compact == again
    assert compact["status"] == original["status"]
    assert compact["source"] == original["source"]
    assert compact["spec"] == original["spec"]
    assert compact["as_of"] == original["as_of"]
    assert compact["summary"] == original["summary"]
    canonical = compact["industry"]["result"]
    assert canonical["metrics"] == original["result"]["metrics"]
    assert compact["result"]["metrics"] == original["result"]["metrics"]
    assert compact["result"]["ending_equity_net"] == original["result"]["ending_equity_net"]
    assert compact["result"]["cagr_net"] == original["result"]["cagr_net"]
    assert compact["result"]["max_drawdown_net"] == original["result"]["max_drawdown_net"]
    assert canonical["ending_equity_net"] == original["industry"]["result"]["ending_equity_net"]
    assert compact["summary"]["terminal_positions_open"] is True
    assert compact["summary"]["terminal_liquidation_charged"] is False
    assert (
        compact["summary"]["terminal_estimated_liquidation_cost"]
        == original["summary"]["terminal_estimated_liquidation_cost"]
    )
    for caveat in original["caveats"]:
        assert caveat in compact["caveats"]
    assert any("Terminal positions remain open" in item for item in compact["caveats"])
    assert compact["months"] == []
    assert compact["result"]["months"] == []
    assert compact["industry"]["months"] == []
    assert compact["industry"]["result"]["months"] == []
    assert "series" not in compact["result"]
    series = canonical["series"]
    assert isinstance(series, list)
    assert len(series) == len(original["result"]["series"])
    for left, right in zip(original["result"]["series"], series, strict=True):
        assert right["date"] == left["date"]
        assert right["value"] == left["value"]
        assert right["equity_net"] == left["equity_net"]
        assert right["net_return"] == left["net_return"]
        assert set(right) <= {"date", "value", "equity_net", "net_return"}
    dumped = json.dumps(
        {
            "months": compact["months"],
            "result_months": compact["result"]["months"],
            "industry_months": compact["industry"]["months"],
            "industry_result_months": compact["industry"]["result"]["months"],
            "series": series,
        }
    )
    for key in HOLDINGS_KEYS:
        assert f'"{key}"' not in dumped
    saved = _savings(original, compact)
    assert saved >= 0.70, f"industry savings {saved:.4f} < 0.70"
    exported = full_industry_study_export(original)
    assert exported == frozen
    assert exported["months"][0]["weights"] == original["months"][0]["weights"]
    assert deliver_industry_study_payload(original, view="full")["months"][0]["weights"]
    assert deliver_industry_study_payload(original, view="summary") == compact


def test_downsample_is_deterministic_and_keeps_bucket_extremes() -> None:
    rows: list[dict[str, Any]] = []
    for idx in range(400):
        coef = float((idx * 17) % 53) - 20.0
        rows.append(
            {
                "start": f"2020-01-{(idx % 28) + 1:02d}",
                "end": f"2021-{(idx // 28) + 1:02d}-{(idx % 28) + 1:02d}",
                "coefficient": coef,
                "ci_low": coef - 1.5,
                "ci_high": coef + 1.5,
            }
        )
    first = downsample_rolling_windows(rows)
    second = downsample_rolling_windows(copy.deepcopy(rows))
    assert first == second
    assert first["full_count"] == 400
    assert first["display_count"] <= ROLLING_DISPLAY_CAP
    assert first["downsample_method"] == DOWNSAMPLE_METHOD
    display_coefs = [row["coefficient"] for row in first["rolling"]]
    assert min(row["coefficient"] for row in rows) in display_coefs
    assert max(row["coefficient"] for row in rows) in display_coefs
    assert first["rolling"][0] == rows[0]
    assert first["rolling"][-1] == rows[-1]
    ends = [row["end"] for row in first["rolling"]]
    assert ends == sorted(ends)


def test_pathological_rolling_samples_preserve_unknown_and_zero() -> None:
    empty = downsample_rolling_windows([])
    assert empty["full_count"] == 0
    assert empty["display_count"] == 0
    one = downsample_rolling_windows([{"end": "2020-01-02", "coefficient": 0.0, "ci_low": 0.0, "ci_high": 0.0}])
    assert one["display_count"] == 1
    assert one["rolling"][0]["coefficient"] == 0.0
    two = downsample_rolling_windows(
        [
            {"end": "2020-01-03", "coefficient": None, "ci_low": None, "ci_high": None},
            {"end": "2020-01-02", "coefficient": 0.0, "ci_low": -0.1, "ci_high": 0.1},
        ]
    )
    assert [row["end"] for row in two["rolling"]] == ["2020-01-02", "2020-01-03"]
    assert two["rolling"][0]["coefficient"] == 0.0
    assert two["rolling"][1]["coefficient"] is None
    unknown = [
        {"end": f"2020-02-{idx + 1:02d}", "coefficient": None, "ci_low": None, "ci_high": None} for idx in range(40)
    ]
    sampled_unknown = downsample_rolling_windows(unknown, cap=10)
    assert sampled_unknown["display_count"] <= 10
    assert all(row["coefficient"] is None for row in sampled_unknown["rolling"])
    over = [{"end": "2022-01-01", "start": str(idx), "coefficient": float(idx)} for idx in range(321)]
    sampled = downsample_rolling_windows(over)
    assert sampled["full_count"] == 321
    assert sampled["display_count"] <= ROLLING_DISPLAY_CAP
    payload: dict[str, Any] = {
        "ok": True,
        "status": "ok",
        "exposures": [
            {
                "ticker": "ZZZ",
                "coefficient": 0.0,
                "ci_low": None,
                "partial_r2": 0.0,
                "n": 0,
                "rolling": [
                    {"end": "2020-01-02", "coefficient": 0.0, "ci_low": 0.0, "ci_high": 0.0},
                    {"end": "2020-01-03", "exposure_per_1pct": None, "ci95_low": None, "ci95_high": None},
                ],
            }
        ],
        "caveats": [],
    }
    compact = compact_driver_study_payload(payload)
    row = compact["exposures"][0]
    assert row["coefficient"] == 0.0
    assert row["ci_low"] is None
    assert row["partial_r2"] == 0.0
    assert row["n"] == 0
    assert row["rolling"][0]["coefficient"] == 0.0
    assert row["rolling"][1]["coefficient"] is None
    assert payload["exposures"][0]["rolling"][1].get("coefficient") is None


def test_error_and_tenant_gaps_add_no_private_data() -> None:
    tenant_driver = tenant_driver_studies_unavailable()
    tenant_industry = tenant_industry_study_unavailable()
    compact_driver = compact_driver_study_payload(tenant_driver)
    compact_industry = compact_industry_study_payload(tenant_industry)
    blob = json.dumps(compact_driver) + json.dumps(compact_industry)
    assert compact_driver["status"] == "unavailable"
    assert compact_driver["authorized"] is False
    assert compact_driver["exposures"] == []
    assert compact_industry["status"] == "unavailable"
    assert "eodhd" not in blob
    assert "CVX" not in blob
    assert "compact_dir" not in blob
    invalid = compact_driver_study_payload(
        {
            "ok": False,
            "status": "invalid",
            "reason": "invalid_as_of",
            "detail": "as_of must be an ISO date",
            "exposures": [],
        }
    )
    assert invalid["reason"] == "invalid_as_of"
    assert invalid["detail"] == "as_of must be an ISO date"
    assert "XLE" not in json.dumps(invalid)
    missing = compact_driver_study_payload(None)
    assert missing["status"] == "invalid"
    assert missing["private_artifacts"] == []
    industry_invalid = compact_industry_study_payload(
        {"ok": False, "status": "invalid", "reason": "dataset_not_allowed", "detail": "rejected"}
    )
    assert industry_invalid["reason"] == "dataset_not_allowed"
    assert "weights" not in json.dumps(industry_invalid)


def test_both_endpoints_default_summary_and_full_view() -> None:
    daily = study_payload("daily")
    industry = study_payload("industry")
    summary_driver = deliver_driver_study_payload(daily)
    full_driver = deliver_driver_study_payload(daily, view="full")
    summary_industry = deliver_industry_study_payload(industry)
    full_industry = deliver_industry_study_payload(industry, view="full")
    assert summary_driver["delivery"]["view"] == "summary"
    assert full_driver == daily
    assert "delivery" not in full_driver
    assert len(full_driver["exposures"][0]["rolling"]) == len(daily["exposures"][0]["rolling"])
    assert summary_industry["delivery"]["view"] == "summary"
    assert full_industry == industry
    assert "weights" in full_industry["months"][0]
    assert payload_utf8_bytes(summary_driver) < payload_utf8_bytes(full_driver)
    assert payload_utf8_bytes(summary_industry) < payload_utf8_bytes(full_industry)
