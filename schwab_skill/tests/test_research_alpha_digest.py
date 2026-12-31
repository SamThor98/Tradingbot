"""Alpha digest: pinned statement, per-source rechecks, fail-closed reasons, route.

Hermetic. Sources are small files written to tmp_path. The reviewed hashes
cannot be reproduced by fixtures, so most cases exercise the reread path; the
hash-match path runs against the tracked ledger and a stand-in receipt.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import research_alpha_digest as digest

ROUTE = "/api/research-desk/alpha-digest"
LEDGER: dict[str, Any] = {
    "updated": "2026-10-08",
    "plugin_live": "regime_v2_only",
    "promotion_floors": {"pf_mean": 1.2, "worst_era_pf": 1.0},
    "books": [
        {"role": "bare", "run_id": "book_a", "pf_mean": 1.1, "worst_era_pf": 1.0, "clears_floors": False},
        {"role": "capped", "run_id": "book_b", "pf_mean": 1.21, "worst_era_pf": 1.1, "clears_floors": True},
    ],
}
GATE = {"ranking": [{"config_id": "control_legacy", "pf_mean_treatment": 1.089, "worst_era_pf_treatment": 0.903}]}
PROSPECTIVE = {"consensus_snapshots": [{}] * 140, "real_events_stored": 2}


def _put(root: Path, source_id: str, content: Any) -> None:
    path = root / digest.SOURCE_PATHS[source_id][1]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")


@pytest.fixture
def skill(tmp_path: Path) -> Path:
    root = tmp_path / "skill"
    _put(root, "signal_edge_ledger", LEDGER)
    _put(root, "phase1_gate", GATE)
    _put(root, "prospective_ledger", PROSPECTIVE)
    _put(root, "stage2b_forensics", "rewritten since the review\n")
    return root


@pytest.fixture
def roots(skill: Path, tmp_path: Path) -> dict[str, Path]:
    return {"skill": skill} | {name: tmp_path / name for name in ("alpha_evidence", "benchmark_qual", "digest")}


def _build(roots: dict[str, Path]) -> dict[str, Any]:
    return digest.build_alpha_digest(audience="operator", roots=roots)


def _rows(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {row["id"]: row for rows in payload["sections"].values() for row in rows}


def test_repo_pin_matches_the_reviewed_digest() -> None:
    data = digest.DIGEST_PIN_DEFAULT.read_bytes()
    assert (len(data), hashlib.sha256(data).hexdigest()) == (digest.DIGEST_BYTES, digest.DIGEST_SHA256)
    assert set(json.loads(data)["source_receipts"]) == set(digest.SOURCE_PATHS)


def test_rows_report_confirmed_changed_and_withheld_figures(roots: dict[str, Path]) -> None:
    payload = _build(roots)
    rows = _rows(payload)
    assert (payload["status"], payload["reason"]) == ("partial", "some_sources_unavailable")
    assert payload["as_of"] == "2026-12-30"
    assert payload["headline"] == "No alpha is qualified."
    assert (rows["control_legacy"]["state"], rows["control_legacy"]["value"]) == (
        "confirmed_live",
        "PF mean 1.089 / worst era 0.903",
    )
    assert rows["e1_m1"]["state"] == "changed_since_review"
    assert rows["e1_m1"]["value"] == "140 consensus snapshots / 2 real events"
    assert rows["e1_m1"]["reviewed_value"] == "136 consensus snapshots / 0 real events"
    assert (rows["stage2b"]["state"], rows["stage2b"]["value"]) == ("source_changed", None)
    assert (rows["fip20"]["state"], rows["fip20"]["value"]) == ("source_missing", None)
    assert "E1/M1 prospective changed since the review." in payload["review_gaps"]


def test_ledger_books_are_quoted_and_a_clearing_book_is_flagged(roots: dict[str, Path]) -> None:
    payload = _build(roots)
    assert [(book["run_id"], book["pf_mean"]) for book in payload["ledger_books"]] == [
        ("book_a", 1.1),
        ("book_b", 1.21),
    ]
    assert any("book_b" in gap for gap in payload["review_gaps"])
    assert not any("book_a" in gap for gap in payload["review_gaps"])


@pytest.mark.parametrize("books", [None, [], {"book_b": {}}])
def test_ledger_without_books_is_reported_not_skipped(roots: dict[str, Path], books: Any) -> None:
    _put(roots["skill"], "signal_edge_ledger", LEDGER | {"books": books})
    payload = _build(roots)
    assert payload["ledger_books"] == []
    assert any("lists no books" in gap for gap in payload["review_gaps"])


def test_oversized_source_is_unreadable_not_missing(roots: dict[str, Path]) -> None:
    target = roots["alpha_evidence"] / digest.SOURCE_PATHS["fip_report"][1]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"x" * (digest.MAX_SOURCE_BYTES + 1))
    payload = _build(roots)
    row = _rows(payload)["fip20"]
    assert (row["state"], row["value"]) == ("source_unreadable", None)


def test_directory_source_is_unreadable_not_missing(roots: dict[str, Path]) -> None:
    target = roots["alpha_evidence"] / digest.SOURCE_PATHS["fip_report"][1]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir()
    payload = _build(roots)
    row = _rows(payload)["fip20"]
    assert (row["state"], row["value"]) == ("source_unreadable", None)


def test_oversized_ledger_closes_the_digest_as_unreadable(roots: dict[str, Path]) -> None:
    target = roots["skill"] / digest.SOURCE_PATHS["signal_edge_ledger"][1]
    target.write_bytes(b"x" * (digest.MAX_SOURCE_BYTES + 1))
    payload = _build(roots)
    assert (payload["status"], payload["reason"], payload["headline"]) == (
        "unavailable",
        "signal_edge_ledger_unreadable",
        None,
    )


def test_hash_match_verifies_across_line_endings(roots: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    text = "line one\r\nline two\r\n"
    receipt = {"sha256": hashlib.sha256(text.encode()).hexdigest()}
    target = roots["skill"] / digest.SOURCE_PATHS["stage2b_forensics"][1]
    for data in (text.encode(), text.replace("\r\n", "\n").encode()):
        target.write_bytes(data)
        checks = digest._check_sources({"stage2b_forensics": receipt}, roots)
        assert checks["stage2b_forensics"].state == "verified"
    target.write_bytes(b"line one\nline 2\n")
    assert digest._check_sources({"stage2b_forensics": receipt}, roots)["stage2b_forensics"].state == "source_changed"


def test_e2_needs_both_of_its_sources() -> None:
    sealed = {"id": "e2", "label": "E2", "status": "unmeasured", "value": "16 scenarios", "source_id": "e2_real_status"}
    verified = digest.SourceCheck("verified", b"{}")
    one = digest._digest_row(sealed, {"e2_real_status": verified})
    both = digest._digest_row(sealed, {"e2_real_status": verified, "e2_fixture_results": verified})
    assert (one["state"], one["value"]) == ("source_missing", None)
    assert (both["state"], both["value"]) == ("verified", "16 scenarios")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"plugin_live": "none"}, "digest_outdated_versus_ledger"),
        ({"promotion_floors": {"pf_mean": 1.3, "worst_era_pf": 1.0}}, "digest_outdated_versus_ledger"),
        ({"promotion_floors": None}, "digest_outdated_versus_ledger"),
        ("{not json", "signal_edge_ledger_unreadable"),
        (None, "signal_edge_ledger_missing"),
    ],
)
def test_ledger_problems_close_the_whole_digest(roots: dict[str, Path], change: Any, reason: str) -> None:
    if change is None:
        (roots["skill"] / "signal_edge_ledger.json").unlink()
    else:
        _put(roots["skill"], "signal_edge_ledger", change if isinstance(change, str) else LEDGER | change)
    payload = _build(roots)
    assert (payload["status"], payload["reason"], payload["headline"]) == ("unavailable", reason, None)
    assert _rows(payload) == {} and payload["ledger_books"] == []


def test_pin_problems_close_the_whole_digest(roots: dict[str, Path], tmp_path: Path) -> None:
    missing = digest.build_alpha_digest(audience="operator", roots=roots, pin_path=tmp_path / "none.json")
    assert missing["reason"] == "digest_pin_missing"
    tampered = tmp_path / "pin.json"
    tampered.write_bytes(digest.DIGEST_PIN_DEFAULT.read_bytes().replace(b"No alpha", b"An alpha"))
    payload = digest.build_alpha_digest(audience="operator", roots=roots, pin_path=tampered)
    assert (payload["reason"], payload["headline"]) == ("digest_pin_mismatch", None)
    oversized = tmp_path / "huge.json"
    oversized.write_bytes(b"x" * (digest.MAX_SOURCE_BYTES + 1))
    unread = digest.build_alpha_digest(audience="operator", roots=roots, pin_path=oversized)
    assert (unread["reason"], unread["headline"]) == ("digest_pin_unreadable", None)


def test_tenant_reads_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(digest, "_read_bounded", lambda _path: pytest.fail("tenant read a digest source"))
    payload = digest.build_alpha_digest()
    assert (payload["audience"], payload["reason"]) == ("tenant", "tenant_local_reads_forbidden")


@pytest.fixture
def client(roots: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    from webapp.routes import research_stage_digest as routes

    monkeypatch.setattr(digest, "source_roots", lambda: roots)
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as test_client:
        yield test_client


def test_route_is_read_only_and_leaks_no_paths(client: TestClient, roots: dict[str, Path]) -> None:
    before = {path: path.read_bytes() for path in roots["skill"].rglob("*") if path.is_file()}
    body = client.get(ROUTE).json()
    payload = body["data"]
    assert body["ok"] is True
    assert payload["research_only"] is True and payload["read_only"] is True
    assert payload["promotion"] is False and payload["alpha_claim"] is False and payload["qualification"] is False
    blob = json.dumps(payload)
    assert "TradingBot" not in blob and roots["skill"].as_posix() not in blob
    assert {path: path.read_bytes() for path in roots["skill"].rglob("*") if path.is_file()} == before
    assert client.post(ROUTE).status_code == 405


def test_route_rejects_query_parameters(client: TestClient) -> None:
    payload = client.get(ROUTE, params={"path": "x"}).json()["data"]
    assert (payload["status"], payload["reason"], payload["headline"]) == ("invalid", "unexpected_query", None)


def test_env_vars_move_the_pin_and_evidence_folders(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in (digest.DIGEST_PIN_ENV, digest.EVIDENCE_DIR_ENV, "TRADINGBOT_CIO_EVIDENCE_ROOT"):
        monkeypatch.delenv(name, raising=False)
    repo_root = digest.SKILL_DIR.parent
    assert all(path.is_relative_to(repo_root) for path in (digest.digest_pin_path(), *digest.source_roots().values()))
    monkeypatch.setenv(digest.DIGEST_PIN_ENV, str(tmp_path / "pin.json"))
    monkeypatch.setenv(digest.EVIDENCE_DIR_ENV, str(tmp_path / "receipts"))
    monkeypatch.setenv("TRADINGBOT_CIO_EVIDENCE_ROOT", str(tmp_path / "alpha"))
    assert digest.digest_pin_path() == tmp_path / "pin.json"
    assert digest.source_roots()["digest"] == tmp_path / "receipts"
    assert digest.source_roots()["alpha_evidence"] == tmp_path / "alpha"
