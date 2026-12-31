"""Hermetic generator: synthetic sources, companion pin, and the operator route."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from alpha_disposition_sources import write_synthetic_sources
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import alpha_disposition_evidence as evidence
from core.alpha_disposition_builder import (
    FailClosed,
    build_alpha_disposition_envelope,
    serialize_json,
    write_envelope_bundle,
)
from scripts.build_alpha_disposition_evidence import main as build_main
from webapp.routes.alpha_disposition_evidence import router

ROUTE = "/api/research-desk/alpha-disposition-evidence"
SKILL_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def generated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    skill_dir = tmp_path / "skill"
    alpha_dir = tmp_path / "alpha"
    validation_dir = tmp_path / "validation"
    output_dir = tmp_path / "out"
    write_synthetic_sources(skill_dir, alpha_dir, validation_dir)
    envelope = build_alpha_disposition_envelope(skill_dir=skill_dir, alpha_dir=alpha_dir, validation_dir=validation_dir)
    write_envelope_bundle(output_dir, envelope)
    monkeypatch.setattr(evidence, "SKILL_DIR", skill_dir)
    monkeypatch.setenv(evidence.ENVELOPE_DIR_ENV, str(output_dir))
    monkeypatch.setenv(evidence.ALPHA_EVIDENCE_DIR_ENV, str(alpha_dir))
    monkeypatch.setenv("TRADINGBOT_VALIDATION_ARTIFACTS_DIR", str(validation_dir))
    return {
        "skill": skill_dir,
        "alpha": alpha_dir,
        "validation": validation_dir,
        "output": output_dir,
    }


@pytest.fixture
def client(generated: dict[str, Path]) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_builder_quotes_stored_counts_and_hashes(generated: dict[str, Path]) -> None:
    envelope = json.loads((generated["output"] / evidence.ENVELOPE_FILENAME).read_text(encoding="utf-8"))
    assert envelope["schema_id"] == "alpha_disposition_v1"
    assert envelope["promotion"] is False
    assert envelope["counts"]["rejected"] >= 1
    assert envelope["counts"]["future_unmeasured"] >= 2
    by_id = {item["id"]: item for item in envelope["items"]}
    assert by_id["prospective:E1_eps_consensus_surprise"]["measured"]["snapshot_count"] == 2
    assert by_id["prospective:E1_eps_consensus_surprise"]["measured"]["event_count"] == 0
    ledger = generated["skill"] / "research/out/prospective/evidence_ledger.json"
    cited = next(source for source in envelope["sources"] if source["id"] == "evidence_ledger")
    assert cited["sha256"] == hashlib.sha256(ledger.read_bytes()).hexdigest()
    pin = json.loads((generated["output"] / evidence.PIN_FILENAME).read_text(encoding="utf-8"))
    raw = (generated["output"] / evidence.ENVELOPE_FILENAME).read_bytes()
    assert pin["envelope_sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["schema_id"] == evidence.PIN_SCHEMA_ID


def test_builder_is_deterministic(generated: dict[str, Path]) -> None:
    first = build_alpha_disposition_envelope(
        skill_dir=generated["skill"],
        alpha_dir=generated["alpha"],
        validation_dir=generated["validation"],
    )
    second = build_alpha_disposition_envelope(
        skill_dir=generated["skill"],
        alpha_dir=generated["alpha"],
        validation_dir=generated["validation"],
    )
    assert serialize_json(first) == serialize_json(second)


def test_missing_source_fails_closed(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skill"
    alpha_dir = tmp_path / "alpha"
    validation_dir = tmp_path / "validation"
    write_synthetic_sources(skill_dir, alpha_dir, validation_dir)
    (skill_dir / "research/out/prospective/evidence_ledger.json").unlink()
    with pytest.raises(FailClosed, match="missing source: evidence_ledger"):
        build_alpha_disposition_envelope(skill_dir=skill_dir, alpha_dir=alpha_dir, validation_dir=validation_dir)


def test_route_serves_generated_envelope(client: TestClient, generated: dict[str, Path]) -> None:
    response = client.get(ROUTE)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["ok"] is True
    assert data["status"] == "ok"
    assert data["reason"] is None
    assert data["research_only"] is True
    assert data["promotion"] is False
    assert len(data["items"]) == 34
    assert data["counts"]["unknown"] == 1
    assert data["changed_source_ids"] == []
    assert data["unverified_source_ids"] == []
    raw = (generated["output"] / evidence.ENVELOPE_FILENAME).read_bytes()
    assert data["envelope_sha256"] == hashlib.sha256(raw).hexdigest()


def test_generated_tamper_fails_closed(client: TestClient, generated: dict[str, Path]) -> None:
    path = generated["output"] / evidence.ENVELOPE_FILENAME
    path.write_bytes(path.read_bytes() + b" ")
    data = client.get(ROUTE).json()["data"]
    assert data["ok"] is False
    assert data["reason"] == "evidence_hash_mismatch"
    assert data["items"] == []


def test_script_writes_temp_bundle(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skill"
    alpha_dir = tmp_path / "alpha"
    validation_dir = tmp_path / "validation"
    output_dir = tmp_path / "script_out"
    write_synthetic_sources(skill_dir, alpha_dir, validation_dir)
    code = build_main(
        [
            "--output-dir",
            str(output_dir),
            "--skill-dir",
            str(skill_dir),
            "--alpha-dir",
            str(alpha_dir),
            "--validation-dir",
            str(validation_dir),
        ]
    )
    assert code == 0
    assert (output_dir / evidence.ENVELOPE_FILENAME).is_file()
    assert (output_dir / evidence.PIN_FILENAME).is_file()


def test_script_missing_source_exits_nonzero(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skill"
    alpha_dir = tmp_path / "alpha"
    validation_dir = tmp_path / "validation"
    write_synthetic_sources(skill_dir, alpha_dir, validation_dir)
    (alpha_dir / "price_momentum_continuity/results.json").unlink()
    code = build_main(
        [
            "--output-dir",
            str(tmp_path / "out"),
            "--skill-dir",
            str(skill_dir),
            "--alpha-dir",
            str(alpha_dir),
            "--validation-dir",
            str(validation_dir),
        ]
    )
    assert code == 1
    assert not (tmp_path / "out" / evidence.ENVELOPE_FILENAME).exists()


def test_builder_and_script_have_no_sibling_paths() -> None:
    for path in (
        SKILL_DIR / "core" / "alpha_disposition_builder.py",
        SKILL_DIR / "scripts" / "build_alpha_disposition_evidence.py",
    ):
        source = path.read_text(encoding="utf-8")
        assert "TradingBot_" not in source
        assert "D:/TradingBot" not in source
        assert r"D:\TradingBot" not in source
