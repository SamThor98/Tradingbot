"""Report 90 red-team: pinned FRED receipts, clocks, audience, and basis."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from core.research_macro_sources import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    CHANGE_BP,
    CHANGE_PCT,
    REVIEWED_CLOCK,
    REVIEWED_EVIDENCE_ROOT,
    REVIEWED_METADATA_SHA256,
    _horizon_change,
    build_research_macro_sources,
    parse_aware_retrieval_clock,
    parse_iso_as_of,
)

AS_OF = "2026-12-29"
LIVE_EVIDENCE = REVIEWED_EVIDENCE_ROOT


def _scope(root: Path) -> dict[str, str]:
    return {"evidence_dir": str(root)}


def _copy_live(tmp_path: Path) -> Path:
    if not LIVE_EVIDENCE.is_dir():
        pytest.skip("isolated FRED evidence directory is not present")
    dest = tmp_path / "evidence"
    shutil.copytree(LIVE_EVIDENCE, dest)
    return dest


def _series(payload: dict, series_id: str) -> dict:
    return next(row for row in payload["series"] if row["id"] == series_id)


def _assert_closed_no_prints(payload: dict) -> None:
    assert payload["series"] == []
    assert payload["measured_count"] == 0
    dumped = json.dumps(payload)
    assert "5.04" not in dumped
    assert "4.85" not in dumped
    assert "86.64" not in dumped
    assert "125.3748" not in dumped


def test_retrieval_clock_requires_exact_timezone_aware_iso() -> None:
    assert parse_aware_retrieval_clock(REVIEWED_CLOCK) is not None
    assert parse_aware_retrieval_clock("2026-12-30junk") is None
    assert parse_aware_retrieval_clock("2026-12-30") is None
    assert parse_aware_retrieval_clock("2026-12-30T03:36:56") is None
    assert parse_aware_retrieval_clock("2026-12-30T03:36:56.907914") is None
    assert parse_iso_as_of("2026-12-29junk") is None


def test_unknown_change_basis_is_not_treated_as_percent() -> None:
    observed = [
        {"date": parse_iso_as_of("2026-12-21"), "value": 84.47},
        {"date": parse_iso_as_of("2026-12-22"), "value": 86.64},
    ]
    unknown = _horizon_change(observed, 1, change_basis="native")
    assert unknown["status"] == "unavailable"
    assert unknown["reason"] == "unknown_change_basis"
    assert unknown["change_pct"] is None
    assert unknown["change_bp"] is None
    yields = _horizon_change(
        [
            {"date": parse_iso_as_of("2026-12-24"), "value": 5.04},
            {"date": parse_iso_as_of("2026-12-28"), "value": 5.04},
        ],
        1,
        change_basis=CHANGE_BP,
    )
    assert yields["change_bp"] == 0.0
    assert yields["change_pct"] is None
    oil = _horizon_change(observed, 1, change_basis=CHANGE_PCT)
    assert oil["change_pct"] == round((86.64 / 84.47 - 1.0) * 100.0, 8)
    assert oil["change_bp"] is None


def test_tenant_and_invalid_audience_return_no_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    tenant = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_TENANT)
    assert tenant["reason"] == "tenant_local_reads_forbidden"
    assert tenant["authorized"] is False
    _assert_closed_no_prints(tenant)
    defaulted = build_research_macro_sources(AS_OF, _scope(root))
    _assert_closed_no_prints(defaulted)
    invalid = build_research_macro_sources(AS_OF, _scope(root), audience="admin")
    assert invalid["reason"] == "invalid_audience"
    _assert_closed_no_prints(invalid)


def test_live_reviewed_artifact_keeps_dated_stale_prints() -> None:
    if not LIVE_EVIDENCE.is_dir():
        pytest.skip("isolated FRED evidence directory is not present")
    payload = build_research_macro_sources(AS_OF, _scope(LIVE_EVIDENCE), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "ok"
    assert payload["authorized"] is True
    assert payload["audience"] == AUDIENCE_OPERATOR
    assert payload["promotion"] is False
    assert payload["retrieved_at"] == REVIEWED_CLOCK
    assert payload["retrieval_date"] == "2026-12-30"
    ten = _series(payload, "DGS10")
    two = _series(payload, "DGS2")
    oil = _series(payload, "DCOILWTICO")
    dollar = _series(payload, "DTWEXBGS")
    assert ten["level"] == 5.04
    assert ten["observation_date"] == "2026-12-28"
    assert ten["stale"] is True
    assert ten["change_basis"] == CHANGE_BP
    assert two["level"] == 4.85
    assert two["observation_date"] == "2026-12-28"
    assert two["stale"] is True
    assert two["change_basis"] == CHANGE_BP
    assert oil["level"] == 86.64
    assert oil["observation_date"] == "2026-12-22"
    assert oil["stale"] is True
    assert oil["change_basis"] == CHANGE_PCT
    assert dollar["level"] == 125.3748
    assert dollar["observation_date"] == "2026-12-24"
    assert dollar["stale"] is True
    assert dollar["change_basis"] == CHANGE_PCT
    assert ten["license_verified"] is True
    assert oil["csv_url"] == (
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILWTICO&cosd=2026-09-01&coed=2026-12-29"
    )
    dumped = json.dumps(payload)
    assert str(LIVE_EVIDENCE) not in dumped
    assert REVIEWED_METADATA_SHA256


def test_invalid_clock_fails_closed_without_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    meta_path = root / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    metadata["retrieved_clock_utc"] = "2026-12-30junk"
    meta_path.write_text(json.dumps(metadata) + "\n", encoding="utf-8")
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "invalid_retrieval_clock"
    _assert_closed_no_prints(payload)


def test_tampered_csv_receipt_fails_closed_without_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    csv_path = root / "csv" / "DGS10.csv"
    csv_path.write_bytes(csv_path.read_bytes() + b"\n")
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] in {"receipt_bytes_mismatch", "receipt_hash_mismatch"}
    _assert_closed_no_prints(payload)


def test_tampered_receipt_url_fails_closed_without_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    meta_path = root / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    for row in metadata["downloads"]:
        if row.get("series_id") == "DGS10" and row.get("kind") == "csv":
            row["url"] = "https://example.invalid/graph/fredgraph.csv?id=DGS10"
            row["final_url"] = row["url"]
    meta_path.write_text(json.dumps(metadata) + "\n", encoding="utf-8")
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] in {"receipt_url_invalid", "metadata_hash_mismatch"}
    _assert_closed_no_prints(payload)


def test_absolute_receipt_path_fails_closed_without_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    meta_path = root / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    for row in metadata["downloads"]:
        if row.get("series_id") == "DGS2" and row.get("kind") == "csv":
            row["saved_as"] = str((root / "csv" / "DGS2.csv").resolve())
    meta_path.write_text(json.dumps(metadata) + "\n", encoding="utf-8")
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] in {"receipt_path_invalid", "metadata_hash_mismatch"}
    _assert_closed_no_prints(payload)


def test_tampered_html_does_not_verify_license_or_emit_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    html_path = root / "series" / "DGS10.html"
    html_path.write_bytes(html_path.read_bytes() + b"<!-- tamper -->")
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] in {"receipt_bytes_mismatch", "receipt_hash_mismatch"}
    _assert_closed_no_prints(payload)


def test_missing_receipt_fails_closed_without_prints(tmp_path: Path) -> None:
    root = _copy_live(tmp_path)
    (root / "csv" / "DTWEXBGS.csv").unlink()
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "receipt_file_missing"
    _assert_closed_no_prints(payload)
