"""FRED macro sources: cutoff, no imputation, tenant fail-closed, no aliases."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from core.research_macro_sources import (
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    REVIEWED_EVIDENCE_ROOT,
    SCHEMA_ID,
    SERIES_IDS,
    build_research_macro_sources,
    expected_csv_url,
    expected_series_url,
    parse_iso_as_of,
    research_macro_sources_contract,
)

AS_OF = "2026-12-29"
LIVE_EVIDENCE = REVIEWED_EVIDENCE_ROOT
FIXTURE_CLOCK = "2026-12-30T03:36:56Z"
HTML_TYPE = "text/html; charset=UTF-8"
CSV_TYPE = "application/csv"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_csv(path: Path, series_id: str, rows: list[tuple[str, str]]) -> tuple[str, int]:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"observation_date,{series_id}"]
    lines.extend(f"{stamp},{value}" for stamp, value in rows)
    payload = ("\n".join(lines) + "\n").encode("utf-8")
    path.write_bytes(payload)
    return _sha256_bytes(payload), len(payload)


def _write_html(path: Path, series_id: str) -> tuple[str, int]:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = f"<html><body>public domain: citation requested {series_id}</body></html>".encode("utf-8")
    path.write_bytes(payload)
    return _sha256_bytes(payload), len(payload)


def _receipt(
    *,
    series_id: str,
    kind: str,
    digest: str,
    size: int,
    url: str,
    saved_as: str,
    content_type: str,
) -> dict[str, object]:
    return {
        "url": url,
        "final_url": url,
        "ok": True,
        "status": 200,
        "content_type": content_type,
        "bytes": size,
        "sha256": digest,
        "retrieved_at": FIXTURE_CLOCK,
        "series_id": series_id,
        "kind": kind,
        "saved_as": saved_as,
    }


def _fixture_rows() -> dict[str, list[tuple[str, str]]]:
    return {
        "DGS10": [
            ("2026-12-21", "5.02"),
            ("2026-12-22", "5.02"),
            ("2026-12-23", "5.03"),
            ("2026-12-24", "5.04"),
            ("2026-12-25", ""),
            ("2026-12-28", "5.04"),
            ("2026-12-30", "9.99"),
        ],
        "DGS2": [
            ("2026-12-21", "4.86"),
            ("2026-12-22", "4.85"),
            ("2026-12-23", "4.86"),
            ("2026-12-24", "4.85"),
            ("2026-12-25", ""),
            ("2026-12-28", "4.85"),
        ],
        "DCOILWTICO": [
            ("2026-12-16", "80.10"),
            ("2026-12-17", "83.67"),
            ("2026-12-18", "83.67"),
            ("2026-12-21", "84.47"),
            ("2026-12-22", "86.64"),
        ],
        "DTWEXBGS": [
            ("2026-12-18", "125.8799"),
            ("2026-12-21", "125.6953"),
            ("2026-12-22", "125.6654"),
            ("2026-12-23", "125.7082"),
            ("2026-12-24", "125.3748"),
        ],
    }


def _evidence(tmp_path: Path, *, rows: dict[str, list[tuple[str, str]]] | None = None) -> Path:
    root = tmp_path / "evidence"
    csv_dir = root / "csv"
    series_dir = root / "series"
    series_dir.mkdir(parents=True)
    downloads: list[dict[str, object]] = []
    source_rows = rows or _fixture_rows()
    for series_id in SERIES_IDS:
        csv_digest, csv_size = _write_csv(csv_dir / f"{series_id}.csv", series_id, source_rows[series_id])
        html_digest, html_size = _write_html(series_dir / f"{series_id}.html", series_id)
        downloads.append(
            _receipt(
                series_id=series_id,
                kind="series_page",
                digest=html_digest,
                size=html_size,
                url=expected_series_url(series_id),
                saved_as=f"series/{series_id}.html",
                content_type=HTML_TYPE,
            )
        )
        downloads.append(
            _receipt(
                series_id=series_id,
                kind="csv",
                digest=csv_digest,
                size=csv_size,
                url=expected_csv_url(series_id),
                saved_as=f"csv/{series_id}.csv",
                content_type=CSV_TYPE,
            )
        )
    (root / "metadata.json").write_text(
        json.dumps(
            {
                "schema_id": "macro_evidence_fred_20261229_v1",
                "retrieved_clock_utc": FIXTURE_CLOCK,
                "window": {"cosd": "2026-09-01", "coed": "2026-12-29"},
                "allowed_host": "fred.stlouisfed.org",
                "series": list(SERIES_IDS),
                "downloads": downloads,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return root


def _scope(root: Path, *, fixture_mode: bool = True) -> dict[str, object]:
    scope: dict[str, object] = {"evidence_dir": str(root)}
    if fixture_mode:
        scope["fixture_mode"] = True
    return scope


def _series(payload: dict, series_id: str) -> dict:
    return next(row for row in payload["series"] if row["id"] == series_id)


def _refresh_csv_receipt(root: Path, series_id: str) -> None:
    csv_path = root / "csv" / f"{series_id}.csv"
    payload = csv_path.read_bytes()
    meta = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    for row in meta["downloads"]:
        if row["series_id"] == series_id and row["kind"] == "csv":
            row["sha256"] = _sha256_bytes(payload)
            row["bytes"] = len(payload)
    (root / "metadata.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")


def test_contract_is_tenant_default_and_non_pit() -> None:
    contract = research_macro_sources_contract()
    assert contract["schema_id"] == SCHEMA_ID
    assert contract["audience_default"] == AUDIENCE_TENANT
    assert contract["tenant_reads_disk"] is False
    assert contract["vintage"] == "latest_vintage_non_pit"
    assert contract["missing_imputed"] is False
    assert contract["fetches"] is False
    assert contract["promotion"] is False
    assert contract["rate_change_basis"] == "basis_points"
    assert contract["oil_dollar_change_basis"] == "percent"
    assert contract["series"] == list(SERIES_IDS)
    assert contract["fixture_mode_default"] is False


def test_parse_iso_as_of_requires_exact_calendar_date() -> None:
    parsed = parse_iso_as_of(AS_OF)
    assert parsed is not None
    assert parsed.isoformat() == AS_OF
    assert parse_iso_as_of("2026-12-29T00:00:00Z") is None
    assert parse_iso_as_of("2026-13-01") is None
    assert parse_iso_as_of("2026-12-29 ") == parse_iso_as_of("2026-12-29")
    assert parse_iso_as_of("29-12-2026") is None


def test_tenant_fail_closed_does_not_read_injected_evidence(tmp_path: Path) -> None:
    root = _evidence(tmp_path)
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_TENANT)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["series"] == []
    assert payload["authorized"] is False
    defaulted = build_research_macro_sources(AS_OF, _scope(root))
    assert defaulted["reason"] == "tenant_local_reads_forbidden"


def test_operator_measures_levels_cutoff_and_observed_session_changes(tmp_path: Path) -> None:
    root = _evidence(tmp_path)
    unpinned = build_research_macro_sources(AS_OF, _scope(root, fixture_mode=False), audience=AUDIENCE_OPERATOR)
    assert unpinned["status"] == "unavailable"
    assert unpinned["series"] == []

    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert payload["status"] == "ok"
    assert payload["vintage"] == "latest_vintage_non_pit"
    assert payload["retrieved_at"] == FIXTURE_CLOCK
    assert payload["retrieval_date"] == "2026-12-30"
    assert payload["abspath_omitted"] is True
    assert payload["promotion"] is False
    assert payload["missing_imputed"] is False
    assert payload["audience"] == AUDIENCE_OPERATOR
    assert payload["authorized"] is True

    ten = _series(payload, "DGS10")
    assert ten["level"] == 5.04
    assert ten["observation_date"] == "2026-12-28"
    assert ten["retrieval_date"] == "2026-12-30"
    assert ten["stale"] is True
    assert ten["future_excluded"] == 1
    assert "2026-12-25" in ten["missing_dates"]
    assert ten["n_missing"] == 1
    assert ten["change_basis"] == "basis_points"
    assert ten["horizons"]["1"]["change_bp"] == 0.0
    assert ten["horizons"]["1"]["start_date"] == "2026-12-24"
    assert ten["horizons"]["1"]["end_date"] == "2026-12-28"
    assert ten["horizons"]["1"]["change_pct"] is None
    assert "TLT" in ten["not_equivalent_to"]
    assert ten["license_verified"] is True
    dumped = json.dumps(payload)
    assert str(root) not in dumped
    assert ten["provenance"]["abspath_omitted"] is True

    two = _series(payload, "DGS2")
    assert two["level"] == 4.85
    assert two["observation_date"] == "2026-12-28"
    assert two["horizons"]["1"]["change_bp"] == 0.0

    oil = _series(payload, "DCOILWTICO")
    assert oil["level"] == 86.64
    assert oil["observation_date"] == "2026-12-22"
    assert oil["change_basis"] == "percent"
    assert oil["horizons"]["1"]["change_bp"] is None
    expected_pct = round((86.64 / 84.47 - 1.0) * 100.0, 8)
    assert oil["horizons"]["1"]["change_pct"] == expected_pct
    assert "USO" in oil["not_equivalent_to"]

    dollar = _series(payload, "DTWEXBGS")
    assert dollar["level"] == 125.3748
    assert dollar["observation_date"] == "2026-12-24"
    expected_dollar = round((125.3748 / 125.7082 - 1.0) * 100.0, 8)
    assert dollar["horizons"]["1"]["change_pct"] == expected_dollar
    assert "UUP" in dollar["not_equivalent_to"]


def test_missing_blank_is_not_imputed_into_horizon(tmp_path: Path) -> None:
    rows = _fixture_rows()
    rows["DGS10"] = [
        ("2026-12-23", "5.03"),
        ("2026-12-24", "5.04"),
        ("2026-12-25", ""),
        ("2026-12-28", "5.10"),
    ]
    root = _evidence(tmp_path, rows=rows)
    payload = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    ten = _series(payload, "DGS10")
    assert ten["horizons"]["1"]["start_level"] == 5.04
    assert ten["horizons"]["1"]["end_level"] == 5.10
    assert ten["horizons"]["1"]["change_bp"] == 6.0
    assert ten["horizons"]["5"]["status"] == "unavailable"
    assert ten["horizons"]["5"]["change_bp"] is None


def test_invalid_scope_hash_mismatch_and_series_mismatch(tmp_path: Path) -> None:
    root = _evidence(tmp_path)
    invalid_cutoff = build_research_macro_sources("2026-12-29T12:00:00", _scope(root), AUDIENCE_OPERATOR)
    assert invalid_cutoff["status"] == "invalid"
    assert invalid_cutoff["reason"] == "invalid_as_of"

    extra = build_research_macro_sources(
        AS_OF,
        {"evidence_dir": str(root), "fixture_mode": True, "compact_dir": str(root)},
        AUDIENCE_OPERATOR,
    )
    assert extra["reason"] == "invalid_scope"

    missing_scope = build_research_macro_sources(AS_OF, None, AUDIENCE_OPERATOR)
    assert missing_scope["reason"] == "evidence_scope_required"

    forbidden = build_research_macro_sources(AS_OF, {"evidence_dir": str(tmp_path / ".env")}, AUDIENCE_OPERATOR)
    assert forbidden["reason"] == "invalid_scope"

    csv_path = root / "csv" / "DGS10.csv"
    csv_path.write_text("observation_date,DGS10\n2026-12-28,5.04\n", encoding="utf-8")
    mismatched = build_research_macro_sources(AS_OF, _scope(root), audience=AUDIENCE_OPERATOR)
    assert mismatched["status"] == "unavailable"
    assert mismatched["series"] == []
    assert mismatched["measured_count"] == 0
    assert "5.04" not in json.dumps(mismatched)

    root2 = _evidence(tmp_path / "other")
    swapped = root2 / "csv" / "DGS10.csv"
    _write_csv(swapped, "USO", [("2026-12-28", "70.00")])
    _refresh_csv_receipt(root2, "DGS10")
    alias = build_research_macro_sources(AS_OF, _scope(root2), audience=AUDIENCE_OPERATOR)
    assert _series(alias, "DGS10")["reason"] == "csv_series_mismatch"
    assert _series(alias, "DGS10")["level"] is None


def test_live_evidence_matches_root_verified_latest() -> None:
    if not LIVE_EVIDENCE.is_dir():
        pytest.skip("isolated FRED evidence directory is not present")
    blocked = build_research_macro_sources(
        AS_OF,
        {"evidence_dir": str(LIVE_EVIDENCE), "fixture_mode": True},
        audience=AUDIENCE_OPERATOR,
    )
    assert blocked["reason"] == "fixture_mode_forbidden"
    assert blocked["series"] == []

    payload = build_research_macro_sources(AS_OF, _scope(LIVE_EVIDENCE, fixture_mode=False), audience=AUDIENCE_OPERATOR)
    assert payload["status"] in {"ok", "partial"}
    assert _series(payload, "DGS10")["level"] == 5.04
    assert _series(payload, "DGS10")["observation_date"] == "2026-12-28"
    assert _series(payload, "DGS2")["level"] == 4.85
    assert _series(payload, "DGS2")["observation_date"] == "2026-12-28"
    assert _series(payload, "DCOILWTICO")["level"] == 86.64
    assert _series(payload, "DCOILWTICO")["observation_date"] == "2026-12-22"
    assert _series(payload, "DTWEXBGS")["level"] == 125.3748
    assert _series(payload, "DTWEXBGS")["observation_date"] == "2026-12-24"
    assert _series(payload, "DGS10")["future_excluded"] == 0
    assert _series(payload, "DCOILWTICO")["license_verified"] is True
    assert payload["vintage"] == "latest_vintage_non_pit"
