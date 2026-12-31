"""Locked sector total-return diagnostic: actual artifacts, fail-closed, no network."""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import socket
import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from cio_evidence_support import repin_locked_bundle, synthetic_locked_bundle

SKILL_DIR = Path(__file__).resolve().parents[1]
SRC = SKILL_DIR / "core" / "industry_total_return_evidence.py"
ORDER_ONLY_DATES = (
    "2024-06-30",
    "2026-05-31",
    "2026-06-30",
    "2026-07-31",
    "2026-11-30",
)


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError("dotenv blocked: %s" % name)

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


def _block_network(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("network blocked in industry total-return evidence test")




from core.industry_total_return_evidence import (  # noqa: E402
    AUDIENCE_OPERATOR,
    AUDIENCE_TENANT,
    LOCKED_ARTIFACT_DIR,
    LOCKED_MEMBERSHIP_OR_WEIGHT_CHANGES,
    LOCKED_N_MONTHS,
    LOCKED_ORDERED_BOOK_LIST_CHANGES,
    PINNED_ISSUER_WORKBOOK_SHA256,
    PINNED_SHA256,
    SCHEMA_ID,
    STATUS_OK,
    industry_total_return_evidence_contract,
    load_industry_total_return_evidence,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _independent_change_counts() -> dict[str, Any]:
    price = json.loads((LOCKED_ARTIFACT_DIR / "study_price_only.json").read_text(encoding="utf-8"))
    cash = json.loads((LOCKED_ARTIFACT_DIR / "study_cash_reinvested.json").read_text(encoding="utf-8"))
    ordered = 0
    membership = 0
    order_only: list[str] = []
    for left, right in zip(price["months"], cash["months"], strict=True):
        list_changed = (left["longs"], left["shorts"]) != (right["longs"], right["shorts"])
        membership_changed = (set(left["longs"]), set(left["shorts"])) != (
            set(right["longs"]),
            set(right["shorts"]),
        )
        weight_changed = left["weights"] != right["weights"]
        if list_changed:
            ordered += 1
        if membership_changed or weight_changed:
            membership += 1
        if list_changed and not membership_changed and not weight_changed:
            order_only.append(left["holding_date"])
    return {
        "ordered": ordered,
        "membership": membership,
        "order_only": tuple(order_only),
    }



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _block_network)
    monkeypatch.setattr(socket, "create_connection", _block_network)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())

def test_public_loader_rejects_arbitrary_path_arguments() -> None:
    signature = inspect.signature(load_industry_total_return_evidence)
    assert list(signature.parameters) == ["audience"]
    assert signature.parameters["audience"].kind is inspect.Parameter.KEYWORD_ONLY
    contract = industry_total_return_evidence_contract()
    assert contract["defaults"]["arbitrary_paths"] is False
    assert contract["defaults"]["tenant_local_reads"] is False
    assert contract["defaults"]["data_replacement"] is False
    assert contract["promotion"] is False
    assert contract["alpha_claim"] is False
    assert contract["qualification"] is False
    with pytest.raises(TypeError):
        load_industry_total_return_evidence(LOCKED_ARTIFACT_DIR)


def test_tenant_rejection_does_not_read_or_leak_baseline_or_direction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("tenant loader must not read locked artifacts")

    monkeypatch.setattr(Path, "read_bytes", _boom)
    monkeypatch.setattr(Path, "is_dir", _boom)
    monkeypatch.setattr(os, "lstat", _boom)
    payload = load_industry_total_return_evidence(audience=AUDIENCE_TENANT)
    dumped = json.dumps(payload)
    assert payload["ok"] is False
    assert payload["status"] == "rejected"
    assert payload["reason"] == "tenant_access_denied"
    assert payload.get("matched") is None
    assert payload["authorized"] is False
    assert "prior_price_only_178" not in payload
    assert "coverage_notes" not in payload
    assert payload["caveats"] == []
    assert "178" not in dumped
    assert "2012-02-29" not in dumped
    assert "0.6481" not in dumped
    assert "cash_reinvested" not in dumped
    assert "reverse" not in dumped.lower()
    defaulted = load_industry_total_return_evidence()
    assert defaulted["reason"] == "tenant_access_denied"
    assert "prior_price_only_178" not in defaulted


def test_invalid_audience_fail_closed() -> None:
    payload = load_industry_total_return_evidence(audience="public")
    assert payload["ok"] is False
    assert payload["reason"] == "invalid_audience"
    assert payload.get("matched") is None
    assert "prior_price_only_178" not in payload


@pytest.mark.skipif(not LOCKED_ARTIFACT_DIR.is_dir(), reason="locked sector total-return artifact is absent")
def test_actual_locked_artifact_loads_matched_88_month_diagnostic() -> None:
    for name, expected in PINNED_SHA256.items():
        assert _sha256(LOCKED_ARTIFACT_DIR / name) == expected
    derived = _independent_change_counts()
    assert derived["ordered"] == 34
    assert derived["membership"] == 29
    assert derived["order_only"] == ORDER_ONLY_DATES
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is True
    assert payload["schema_id"] == SCHEMA_ID
    assert payload["status"] == STATUS_OK
    assert payload["authorized"] is True
    assert payload["audience"] == AUDIENCE_OPERATOR
    assert payload["research_only"] is True
    assert payload["promotion"] is False
    assert payload["profitability_claim"] is False
    assert payload["alpha_claim"] is False
    assert payload["qualification"] is False
    matched = payload["matched"]
    assert matched["n_months"] == LOCKED_N_MONTHS
    assert matched["changed_books"] == LOCKED_ORDERED_BOOK_LIST_CHANGES
    assert matched["ordered_book_list_changes"] == derived["ordered"]
    assert matched["membership_or_weight_changes"] == LOCKED_MEMBERSHIP_OR_WEIGHT_CHANGES
    assert matched["membership_or_weight_changes"] == derived["membership"]
    assert tuple(matched["order_only_holding_dates"]) == ORDER_ONLY_DATES
    assert matched["price_only"]["cagr_net"] == 0.006481466626434784
    assert matched["cash_reinvested"]["cagr_net"] == -0.012345493998746182
    prior = payload["prior_price_only_178"]
    assert prior["n_months"] == 178
    assert prior["comparable_to_matched_88"] is False
    assert prior["remeasured_by_this_loader"] is False
    assert prior["verified_by_locked_artifact"] is False
    assert "ending_equity_net" not in prior
    assert "cagr_net" not in prior
    coverage = payload["coverage_notes"]
    assert coverage["issuer_workbook_sha256"] == PINNED_ISSUER_WORKBOOK_SHA256
    assert coverage["issuer_total_rows"] == 515
    assert coverage["candidate_rows"] == 506
    assert coverage["excluded_candidate_rows"] == 9
    assert coverage["common_panel_distribution_rows"] == 365
    assert coverage["xly_strict_0_006_amount_pass"] is False
    assert coverage["xly_annual_amount_abs_error_usd"] == 0.00620950000000009
    dumped = json.dumps(payload)
    assert str(LOCKED_ARTIFACT_DIR) not in dumped
    assert payload["receipts"]["issuer_workbook_sha256"] == PINNED_ISSUER_WORKBOOK_SHA256
    assert payload["receipts"]["manifest_sha256"] == PINNED_SHA256["manifest.json"]


def test_synthetic_bundle_reaches_the_locked_book_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The fail-closed tests below start from a bundle whose only defect is its books."""
    synthetic_locked_bundle(tmp_path, monkeypatch)
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "ordered_book_list_changes_mismatch"


def test_tampered_study_bytes_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    target = copy_dir / "study_price_only.json"
    blob = bytearray(target.read_bytes())
    blob[-2] = blob[-2] ^ 0x01
    target.write_bytes(bytes(blob))
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["status"] == "invalid"
    assert payload["reason"] == "sha256_mismatch:study_price_only.json"
    assert payload["matched"] is None
    assert payload["promotion"] is False


def test_redirected_root_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    if not hasattr(os.lstat(copy_dir), "st_file_attributes"):
        pytest.skip("reparse attribute is unavailable")
    real_lstat = os.lstat

    def _lstat(path: str | os.PathLike[str], *args: Any, **kwargs: Any) -> os.stat_result:
        result = real_lstat(path, *args, **kwargs)
        if Path(path) == copy_dir:
            return os.stat_result(tuple(result), {"st_file_attributes": 0x400})
        return result

    monkeypatch.setattr(os, "lstat", _lstat)
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "locked_root_redirected"
    assert payload["matched"] is None


def test_child_bounded_read_rejects_oversize(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    synthetic_locked_bundle(tmp_path, monkeypatch)
    monkeypatch.setitem(
        __import__("core.industry_total_return_evidence", fromlist=["MAX_BYTES"]).MAX_BYTES,
        "manifest.json",
        16,
    )
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "bounded_size_rejected:manifest.json"
    assert payload["matched"] is None


def test_non_regular_child_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    target = copy_dir / "manifest.json"
    target.unlink()
    target.mkdir()
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "not_regular_file:manifest.json"
    assert payload["matched"] is None


def test_malformed_manifest_json_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    (copy_dir / "manifest.json").write_text("{not-json", encoding="utf-8")
    digest = hashlib.sha256((copy_dir / "manifest.json").read_bytes()).hexdigest()
    monkeypatch.setitem(
        __import__("core.industry_total_return_evidence", fromlist=["PINNED_SHA256"]).PINNED_SHA256,
        "manifest.json",
        digest,
    )
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "malformed_json:manifest.json"
    assert payload["matched"] is None


def test_missing_allowlisted_file_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    (copy_dir / "study_cash_reinvested.json").unlink()
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["reason"] == "missing_file:study_cash_reinvested.json"
    assert payload["matched"] is None


def test_basis_or_period_mismatch_fail_closed_even_if_sha_repinned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy_dir = synthetic_locked_bundle(tmp_path, monkeypatch)
    study_path = copy_dir / "study_cash_reinvested.json"
    study = json.loads(study_path.read_text(encoding="utf-8"))
    study["source"]["return_basis"] = "price_only"
    study_path.write_text(json.dumps(study, indent=2) + "\n", encoding="utf-8")
    repin_locked_bundle(copy_dir, monkeypatch)
    payload = load_industry_total_return_evidence(audience=AUDIENCE_OPERATOR)
    assert payload["ok"] is False
    assert payload["matched"] is None
    assert payload["reason"] == "basis_mismatch:cash_reinvested"


def test_module_does_not_import_network_config_or_secrets() -> None:
    text = SRC.read_text(encoding="utf-8")
    forbidden = (
        "import requests",
        "import urllib",
        "import socket",
        "import config",
        "from config",
        "load_dotenv",
        "schwab-py",
        "schwab.client",
    )
    lowered = text.lower()
    assert "no network, schwab, orders, or ``.env`` reads" in lowered
    for token in forbidden:
        assert token not in lowered
    assert "http://" not in text
    assert "artifact_root" not in text
    assert "data_scope" not in text
    assert "limit + 1" in text
    assert "S_ISREG" in text
    assert "FILE_ATTRIBUTE_REPARSE_POINT" in text
    assert stat.S_ISREG(stat.S_IFREG)
