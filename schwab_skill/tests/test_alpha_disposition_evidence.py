"""Alpha disposition evidence: pinned envelope, cited-source recheck, and the operator route.

Hermetic. Every file is synthetic and lives in ``tmp_path``; the real envelope,
the real ledgers, and ``webapp.main`` are never loaded.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import alpha_disposition_evidence as evidence
from webapp.routes.alpha_disposition_evidence import router

ROUTE = "/api/research-desk/alpha-disposition-evidence"
SKILL_DIR = Path(__file__).resolve().parents[1]
RESPONSE_FIXTURE = Path(__file__).parent / "fixtures" / "alpha_disposition" / "response.json"

# relpath -> bytes at review time. The first two live in the repo tree, the third
# in the evidence folder, and the fourth is never written.
CITED = {
    "research/ledger.json": b'{"snapshots": 2}',
    "research/study.json": b'{"rows": 3}',
    "reports/cash.json": b'{"months": 4}',
    "research/absent.json": b'{"rows": 0}',
}
SOURCE_IDS = {
    "ledger": "research/ledger.json",
    "study": "research/study.json",
    "cash": "reports/cash.json",
    "absent": "research/absent.json",
}


def _item(item_id: str, disposition: str, source_ids: list[str], **extra: Any) -> dict[str, Any]:
    return {
        "id": item_id,
        "disposition": disposition,
        "why": f"Synthetic reason for {item_id}.",
        "actionable_when": f"Synthetic condition for {item_id}.",
        "source_result": None,
        "holdout_status": "not_scored",
        "measured": None,
        "scope": None,
        "unknown_reason": None,
        "promotion": False,
        "source_ids": source_ids,
        **extra,
    }


def _envelope() -> dict[str, Any]:
    return {
        "schema_id": "alpha_disposition_v1",
        "ok": True,
        "status": "ok",
        "research_only": True,
        "read_only": True,
        "promotion": False,
        "alpha_claim": False,
        "profitability_claim": False,
        "cross_strategy_ranking": None,
        "gate": {"pf_mean": 1.2, "worst_era_pf": 1.0},
        "ledger_quote": {"note": "synthetic"},
        "counts": {
            "rejected": 1,
            "data_blocked": 1,
            "future_unmeasured": 1,
            "diagnostic_not_actionable": 1,
            "unknown": 1,
        },
        "items": [
            _item(
                "synthetic:rejected",
                "rejected",
                ["study"],
                source_result="floors_missed",
                measured={
                    "clears_floors": False,
                    "mean_excess": -0.0123456,
                    "cells": [{"cell_id": "c1", "trades": 3}],
                },
                scope={"benchmark": "synthetic <b>benchmark</b>"},
            ),
            _item("synthetic:blocked", "data_blocked", ["absent"]),
            _item(
                "synthetic:future",
                "future_unmeasured",
                ["ledger", "study"],
                source_result="UNMEASURED",
                measured={"snapshot_count": 2, "event_count": 0, "verified": None},
            ),
            _item("synthetic:diagnostic", "diagnostic_not_actionable", ["cash"]),
            _item("synthetic:unknown", "unknown", ["study"], actionable_when=None, unknown_reason="not_in_ledger"),
        ],
        "sources": [
            {
                "id": source_id,
                "relpath": relpath,
                "sha256": hashlib.sha256(CITED[relpath]).hexdigest(),
                "bytes": len(CITED[relpath]),
                "source_clock": "2026-12-20" if source_id != "ledger" else "2026-12-30T01:43:20Z",
                "source_clock_kind": "as_of" if source_id != "ledger" else "updated_at",
                "filesystem_mtime_utc": "2026-12-21T12:00:00Z",
            }
            for source_id, relpath in SOURCE_IDS.items()
        ],
    }


class Workspace:
    """A throwaway repo tree, evidence folder, and pinned envelope."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.skill_dir = root / "skill"
        self.alpha_dir = root / "alpha_evidence"
        self.envelope_file = root / "envelope" / evidence.ENVELOPE_FILENAME
        self._monkeypatch = monkeypatch
        for relpath, base in (
            ("research/ledger.json", self.skill_dir),
            ("research/study.json", self.skill_dir),
            ("reports/cash.json", self.alpha_dir),
        ):
            target = base / relpath
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(CITED[relpath])
        self.envelope_file.parent.mkdir()
        monkeypatch.setattr(evidence, "SKILL_DIR", self.skill_dir)
        monkeypatch.setenv(evidence.ENVELOPE_DIR_ENV, str(self.envelope_file.parent))
        monkeypatch.setenv(evidence.ALPHA_EVIDENCE_DIR_ENV, str(self.alpha_dir))
        self.install(_envelope())

    def install(self, envelope: Any) -> None:
        """Write the envelope and pin the exact bytes, as a new review would."""
        self.install_bytes(json.dumps(envelope, sort_keys=True).encode("utf-8"))

    def install_bytes(self, raw: bytes) -> None:
        self.envelope_file.write_bytes(raw)
        sources: list[dict[str, Any]] = []
        try:
            parsed = json.loads(raw)
        except ValueError:
            parsed = None
        if isinstance(parsed, dict) and isinstance(parsed.get("sources"), list):
            sources = [
                {"id": row.get("id"), "relpath": row.get("relpath"), "sha256": row.get("sha256")}
                for row in parsed["sources"]
                if isinstance(row, dict)
            ]
        pin = {
            "schema_id": evidence.PIN_SCHEMA_ID,
            "envelope_filename": evidence.ENVELOPE_FILENAME,
            "envelope_sha256": hashlib.sha256(raw).hexdigest(),
            "envelope_bytes": len(raw),
            "sources": sources,
        }
        self.envelope_file.with_name(evidence.PIN_FILENAME).write_text(
            json.dumps(pin, sort_keys=True) + "\n", encoding="utf-8"
        )


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Workspace:
    return Workspace(tmp_path, monkeypatch)


@pytest.fixture
def client(workspace: Workspace) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _get(client: TestClient, query: str = "") -> dict[str, Any]:
    response = client.get(f"{ROUTE}{query}")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    return body["data"]


def _assert_closed(data: dict[str, Any], reason: str, status: str = "unavailable") -> None:
    assert (data["ok"], data["status"], data["reason"]) == (False, status, reason)
    assert data["items"] == [] and data["sources"] == []
    assert data["counts"] is None and data["as_of"] is None
    _assert_research_only(data)


def _assert_research_only(data: dict[str, Any]) -> None:
    assert data["research_only"] is True and data["read_only"] is True
    assert data["promotion"] is False and data["alpha_claim"] is False and data["profitability_claim"] is False
    assert data["cross_strategy_ranking"] is None


def test_serves_every_candidate_with_its_evidence(client: TestClient) -> None:
    data = _get(client)

    assert (data["ok"], data["status"], data["reason"]) == (True, "partial", "sources_not_rechecked")
    _assert_research_only(data)
    expected = _envelope()
    assert [item["id"] for item in data["items"]] == [item["id"] for item in expected["items"]]
    assert data["items"][0]["measured"] == expected["items"][0]["measured"]
    assert data["counts"] == expected["counts"]
    # 01:43 UTC on the 30th is still the 29th in New York.
    assert (data["as_of"], data["evidence_clock"]) == ("2026-12-29", "2026-12-30T01:43:20Z")
    states = {source["id"]: source["current_state"] for source in data["sources"]}
    assert states == {"ledger": "unchanged", "study": "unchanged", "cash": "unchanged", "absent": "not_present"}


def test_status_is_ok_only_when_every_source_was_rechecked(client: TestClient, workspace: Workspace) -> None:
    (workspace.skill_dir / "research" / "absent.json").write_bytes(CITED["research/absent.json"])

    data = _get(client)

    assert (data["status"], data["reason"]) == ("ok", None)
    assert data["changed_source_ids"] == data["unverified_source_ids"] == []


def test_missing_source_flags_the_candidates_that_cite_it(client: TestClient, workspace: Workspace) -> None:
    (workspace.alpha_dir / "reports" / "cash.json").unlink()

    data = _get(client)

    assert (data["status"], data["reason"]) == ("partial", "sources_not_rechecked")
    assert data["unverified_source_ids"] == ["cash", "absent"]
    flagged = {item["id"]: item["unverified_source_ids"] for item in data["items"] if item["unverified_source_ids"]}
    assert flagged == {"synthetic:blocked": ["absent"], "synthetic:diagnostic": ["cash"]}


def test_source_too_large_to_hash_is_not_reported_as_absent(
    client: TestClient, workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The live prospective ledger keeps growing, so a cited file can outgrow the read limit."""
    monkeypatch.setattr(evidence, "_MAX_FILE_BYTES", workspace.envelope_file.stat().st_size)
    (workspace.skill_dir / "research" / "ledger.json").write_bytes(b"x" * (evidence._MAX_FILE_BYTES + 1))

    data = _get(client)

    states = {source["id"]: source["current_state"] for source in data["sources"]}
    assert states["ledger"] == "unreadable"
    assert "ledger" in data["unverified_source_ids"]


def test_changed_source_flags_only_the_candidates_that_cite_it(client: TestClient, workspace: Workspace) -> None:
    (workspace.skill_dir / "research" / "ledger.json").write_bytes(b'{"snapshots": 9}')

    data = _get(client)

    assert (data["ok"], data["status"], data["reason"]) == (True, "partial", "sources_changed_since_review")
    assert data["changed_source_ids"] == ["ledger"]
    flagged = {item["id"]: item["changed_source_ids"] for item in data["items"] if item["changed_source_ids"]}
    assert flagged == {"synthetic:future": ["ledger"]}


def test_js_response_fixture_matches_the_route(client: TestClient, workspace: Workspace) -> None:
    """The node tests render this file, so it has to be what the route returns."""
    (workspace.skill_dir / "research" / "ledger.json").write_bytes(b'{"snapshots": 9}')

    assert json.loads(RESPONSE_FIXTURE.read_text(encoding="utf-8")) == _get(client)


def test_missing_envelope_is_unavailable_and_leaks_no_path(client: TestClient, workspace: Workspace) -> None:
    workspace.envelope_file.unlink()

    data = _get(client)

    _assert_closed(data, "evidence_file_missing")
    assert str(workspace.envelope_file.parent).replace("\\", "/") not in json.dumps(data).replace("\\\\", "/")


def test_missing_pin_is_unavailable(client: TestClient, workspace: Workspace) -> None:
    workspace.envelope_file.with_name(evidence.PIN_FILENAME).unlink()
    _assert_closed(_get(client), "evidence_pin_missing")


def test_tampered_envelope_is_never_served(client: TestClient, workspace: Workspace) -> None:
    workspace.envelope_file.write_bytes(workspace.envelope_file.read_bytes() + b" ")
    _assert_closed(_get(client), "evidence_hash_mismatch")


def test_truncated_envelope_is_never_served(client: TestClient, workspace: Workspace) -> None:
    raw = workspace.envelope_file.read_bytes()
    workspace.envelope_file.write_bytes(raw[: max(1, len(raw) // 2)])
    _assert_closed(_get(client), "evidence_hash_mismatch")


def test_tampered_pin_sources_fail_closed(client: TestClient, workspace: Workspace) -> None:
    pin_file = workspace.envelope_file.with_name(evidence.PIN_FILENAME)
    pin = json.loads(pin_file.read_text(encoding="utf-8"))
    pin["sources"][0]["sha256"] = "0" * 64
    pin_file.write_text(json.dumps(pin, sort_keys=True) + "\n", encoding="utf-8")
    _assert_closed(_get(client), "evidence_pin_mismatch")


def test_malformed_pin_fails_closed(client: TestClient, workspace: Workspace) -> None:
    pin_file = workspace.envelope_file.with_name(evidence.PIN_FILENAME)
    pin_file.write_text("{not json", encoding="utf-8")
    _assert_closed(_get(client), "evidence_pin_invalid")


def test_pin_that_is_not_an_object_fails_closed(client: TestClient, workspace: Workspace) -> None:
    pin_file = workspace.envelope_file.with_name(evidence.PIN_FILENAME)
    pin_file.write_text("[]\n", encoding="utf-8")
    _assert_closed(_get(client), "evidence_pin_invalid")


def test_pin_missing_envelope_bytes_fails_closed(client: TestClient, workspace: Workspace) -> None:
    pin_file = workspace.envelope_file.with_name(evidence.PIN_FILENAME)
    pin = json.loads(pin_file.read_text(encoding="utf-8"))
    del pin["envelope_bytes"]
    pin_file.write_text(json.dumps(pin, sort_keys=True) + "\n", encoding="utf-8")
    _assert_closed(_get(client), "evidence_pin_invalid")


def test_pin_wrong_schema_fails_closed(client: TestClient, workspace: Workspace) -> None:
    pin_file = workspace.envelope_file.with_name(evidence.PIN_FILENAME)
    pin = json.loads(pin_file.read_text(encoding="utf-8"))
    pin["schema_id"] = "other"
    pin_file.write_text(json.dumps(pin, sort_keys=True) + "\n", encoding="utf-8")
    _assert_closed(_get(client), "evidence_pin_invalid")


def test_oversized_envelope_is_unreadable(
    client: TestClient, workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(evidence, "_MAX_FILE_BYTES", 10)
    _assert_closed(_get(client), "evidence_file_unreadable")


def test_malformed_json_fails_closed_even_when_pinned(client: TestClient, workspace: Workspace) -> None:
    workspace.install_bytes(b"{not json")
    _assert_closed(_get(client), "evidence_malformed")


def _set(path: list[Any], value: Any) -> Callable[[dict[str, Any]], None]:
    def _apply(envelope: dict[str, Any]) -> None:
        target: Any = envelope
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return _apply


@pytest.mark.parametrize(
    "mutate",
    [
        _set(["promotion"], True),
        _set(["cross_strategy_ranking"], ["synthetic:rejected"]),
        _set(["counts", "rejected"], 2),
        _set(["items"], []),
        _set(["items", 0, "promotion"], True),
        _set(["items", 0, "disposition"], "promoted"),
        _set(["items", 0, "why"], ""),
        _set(["items", 0, "source_ids"], ["not_a_source"]),
        _set(["items", 1, "id"], "synthetic:rejected"),
        _set(["sources", 0, "relpath"], "../outside.json"),
        _set(["sources", 0, "relpath"], "D:/elsewhere/file.json"),
        _set(["sources", 0, "sha256"], "abc"),
        _set(["sources", 0, "source_clock"], "2026-12-30T01:43:20"),
        _set(["sources", 0, "filesystem_mtime_utc"], "2027-01-05T00:00:00"),
        _set(["sources", 0, "filesystem_mtime_utc"], None),
    ],
)
def test_contract_violations_fail_closed(
    client: TestClient, workspace: Workspace, mutate: Callable[[dict[str, Any]], None]
) -> None:
    envelope = _envelope()
    mutate(envelope)
    workspace.install(envelope)
    _assert_closed(_get(client), "evidence_contract_mismatch")


def test_as_of_cutoff_withholds_later_evidence(client: TestClient) -> None:
    early = _get(client, "?as_of=2026-12-28")
    _assert_closed(early, "evidence_after_as_of")
    assert early["requested_as_of"] == "2026-12-28"

    same_day = _get(client, "?as_of=2026-12-29")
    assert (same_day["ok"], same_day["as_of"], same_day["requested_as_of"]) == (True, "2026-12-29", "2026-12-29")


@pytest.mark.parametrize("value", ["2026-02-30", "20261229", "today", ""])
def test_invalid_as_of_is_rejected(client: TestClient, value: str) -> None:
    _assert_closed(_get(client, f"?as_of={value}"), "invalid_as_of", status="invalid")


@pytest.mark.parametrize("query", ["?path=x", "?as_of=2026-12-29&path=x", "?as_of=2026-12-29&as_of=2026-12-30"])
def test_unexpected_query_is_rejected(client: TestClient, query: str) -> None:
    _assert_closed(_get(client, query), "unexpected_query_parameter", status="invalid")


def test_loading_writes_nothing(client: TestClient, tmp_path: Path) -> None:
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    _get(client)
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before


@pytest.mark.raw_auth
def test_route_requires_the_operator_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "synthetic-key")
    assert client.get(ROUTE).status_code == 401
    assert client.get(ROUTE, headers={"X-API-Key": "synthetic-key"}).status_code == 200


def test_route_is_read_only(client: TestClient) -> None:
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)(ROUTE).status_code == 405


def test_paths_default_inside_the_repo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(evidence.ENVELOPE_DIR_ENV, raising=False)
    monkeypatch.setenv(evidence.ALPHA_EVIDENCE_DIR_ENV, "  ")
    base = SKILL_DIR.parent / "data" / "cio_evidence"
    assert evidence.envelope_path() == base / "alpha_disposition" / "alpha_disposition.json"
    assert evidence.source_roots() == (SKILL_DIR, base / "alpha_evidence")


def test_parse_as_of() -> None:
    assert evidence.parse_as_of("2026-12-29") == date(2026, 12, 29)
    assert evidence.parse_as_of("2026-13-01") is None


def test_mounted_for_the_operator_only_and_free_of_sibling_paths() -> None:
    """Source checks, because importing the apps would touch their databases."""
    webapp = SKILL_DIR / "webapp"
    assert "app.include_router(alpha_disposition_evidence_router)" in (webapp / "main.py").read_text(encoding="utf-8")
    assert "alpha_disposition" not in (webapp / "main_saas.py").read_text(encoding="utf-8")
    for path in (SKILL_DIR / "core", webapp / "routes"):
        source = (path / "alpha_disposition_evidence.py").read_text(encoding="utf-8")
        assert "sys.path" not in source and "TradingBot_" not in source
