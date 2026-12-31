"""CVX static mount checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import cvx_reconciled_static as static
import test_preview as tp
from cvx_reconciled_route import unexpected_query

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
HOLD = Path(r"D:/TradingBot_cio_cvx_mount_20261230")
GUARDED = Path(r"D:/TradingBot_cio_cvx_mount_guarded_20261230")
RECONCILE = Path(r"D:/TradingBot_cio_cvx_revenue_reconcile_20261230")
ASOF = "2026-12-29"
ROUTE = f"/api/research-desk/reconciled-cvx-operating-history?ticker=CVX&as_of={ASOF}"
ORIGINAL = (
    ROOT
    / "out"
    / "acceptance_asgi"
    / "company-operating-history__ticker=CVX&as_of=2026-12-29.json"
)


class _Query:
    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self._pairs = pairs

    def keys(self):
        return [key for key, _value in self._pairs]

    def getlist(self, key: str) -> list[str]:
        return [value for item_key, value in self._pairs if item_key == key]


class _Request:
    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self.query_params = _Query(pairs)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_parent_and_reconcile_pins_unchanged() -> None:
    assert _sha(PARENT / "RELEASE_REPORT.md") == (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 5952
    assert _sha(PARENT / "SOURCE_MANIFEST.json") == (
        "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 4067
    assert _sha(HOLD / "RELEASE_REPORT.md") == (
        "27d693966a0d537e1637cc66bb71f08a809d5196a6fb9aff10cd629827d59e57"
    )
    assert (HOLD / "RELEASE_REPORT.md").stat().st_size == 4967
    assert _sha(HOLD / "SOURCE_MANIFEST.json") == (
        "db4a7779283dd93b37705c6d00cd04ec19f6a1b4d7e2888e66dcb58c7626128e"
    )
    assert (HOLD / "SOURCE_MANIFEST.json").stat().st_size == 3363
    assert _sha(GUARDED / "RELEASE_REPORT.md") == (
        "7c4e0cc250c980081bd4e5c8cd7b8a023272508bfd25fd775f5a5de148ab102c"
    )
    assert (GUARDED / "RELEASE_REPORT.md").stat().st_size == 4033
    assert _sha(GUARDED / "SOURCE_MANIFEST.json") == (
        "8a3caee16efcea7e5d42c71c9849fd008aec5a825a6db82d50c4b4b8856a431f"
    )
    assert (GUARDED / "SOURCE_MANIFEST.json").stat().st_size == 3608
    assert _sha(ROOT / "cvx_reconciled_static.py") == (
        "5eb67a0f51e8c64af72f7e9031e9d3edc8e9b6c1b5de7f1e8763c592d89ff3e4"
    )
    assert _sha(ROOT / "cvx_reconciled_route.py") == (
        "0e888dcb31d003cbc4423b44d19626b6b4c9d8cab960ae7febe2932c1ebe6b85"
    )
    assert _sha(ROOT / "cvxReconciledCanonical.js") == (
        "5e01c03cb6b452338ea8f60d6f507a4059af211ee5261acea3d32675d67c6b64"
    )
    assert _sha(ROOT / "researchCvxReconciledHistory.js") == (
        "95b690c476eda2d5a28e65f6a159a9c040bc82b044f8b2b81790fed77a65a8ac"
    )
    assert _sha(RECONCILE / "RELEASE_REPORT.md") == (
        "efa8e6b0e895b16a18ffea3a4ca2d9f8e58cc3c7749c58d948f6b8ebdce1d8e5"
    )
    assert (RECONCILE / "RELEASE_REPORT.md").stat().st_size == 3990
    assert _sha(RECONCILE / "SOURCE_MANIFEST.json") == (
        "746b9a290082a0818bdc0450bea86cbaf76cde89e693b8f625fc6c37818c69a1"
    )
    pinned = ROOT / "out" / "cvx" / "cvx_reconciled_result.json"
    source = RECONCILE / "out" / "cvx_reconciled_result.json"
    assert _sha(pinned) == _sha(source) == static.PIN_SHA256
    assert pinned.stat().st_size == source.stat().st_size == static.PIN_BYTES
    assert _sha(ORIGINAL) == static.REVIEWED_HISTORY_SHA256
    assert ORIGINAL.stat().st_size == 113583


def test_canonical_load_freeze_and_values() -> None:
    frozen = static.load_canonical()
    assert frozen is not None
    assert isinstance(frozen, MappingProxyType)
    try:
        frozen["status"] = "tampered"  # type: ignore[index]
        raise AssertionError("frozen payload mutated")
    except TypeError:
        pass
    payload = static.assemble_cvx_reconciled("CVX", ASOF)
    assert payload["status"] == "ok"
    assert payload["receipt_count"] == 75
    assert payload["base_receipt_count"] == 45
    assert payload["new_receipt_count"] == 30
    latest = payload["quarters"][0]
    assert latest["revenue_lines"]["us_gaap_revenues"]["raw"] == 67798000000
    assert (
        latest["revenue_lines"]["us_gaap_contract_revenue_excluding_assessed_tax"]["raw"]
        == 65237000000
    )
    prior = payload["quarters"][4]
    assert prior["revenue_lines"]["us_gaap_revenues"]["raw"] == 49726000000
    inversion = payload["quarters"][11]
    assert inversion["end"] == "2023-12-31"
    assert inversion["revenue_lines"]["us_gaap_revenues"]["raw"] == 47180000000
    assert (
        inversion["revenue_lines"]["us_gaap_contract_revenue_excluding_assessed_tax"][
            "raw"
        ]
        == 48933000000
    )
    assert all(row["operating_income"]["raw"] is None for row in payload["quarters"])
    assert payload["issuer_face_captions_available"] is False
    dumped = json.dumps(payload)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    assert "companyfacts.zip" not in dumped


def test_query_and_tenant_rejected_before_disk() -> None:
    before = static.DISK_READS
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/reconciled-cvx-operating-history"
        "?ticker=CVX&as_of=2026-12-29&tenant=desk",
    )
    assert status == 200
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, missing = tp.asgi_json(
        "GET",
        "/api/research-desk/reconciled-cvx-operating-history?as_of=2026-12-29",
    )
    assert missing["data"]["reason"] == "unexpected_query_parameter"
    status, dup = tp.asgi_json(
        "GET",
        "/api/research-desk/reconciled-cvx-operating-history"
        "?ticker=CVX&ticker=AAPL&as_of=2026-12-29",
    )
    assert dup["data"]["reason"] == "unexpected_query_parameter"
    assert unexpected_query(_Request([("ticker", "CVX"), ("tenant", "desk")])) is True
    other = static.assemble_cvx_reconciled("AAPL", ASOF)
    cutoff = static.assemble_cvx_reconciled("CVX", "2026-12-28")
    assert other["reason"] == "ticker_not_reviewed"
    assert cutoff["reason"] == "as_of_must_be_fixed_cutoff"
    assert static.DISK_READS == before
    dumped = json.dumps(bad)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_route_serves_canonical_and_original_cvx_stays_unknown() -> None:
    status, body = tp.asgi_json("GET", ROUTE)
    assert status == 200 and body["ok"] is True
    data = body["data"]
    assert data["schema_id"] == static.SCHEMA_ID
    assert data["latest_yoy"]["us_gaap_revenues"]["ratio"] == (
        "0.3634316051964766922736596549"
    )
    original_status, original = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-operating-history?ticker=CVX&as_of={ASOF}",
    )
    assert original_status == 200 and original["ok"] is True
    quarters = original["data"]["quarters"]
    assert all(
        row["revenue"]["reason"] == "alias_same_period_conflict" for row in quarters
    )
    sealed = json.loads(ORIGINAL.read_text(encoding="utf-8"))
    assert original["data"]["quarters"][0]["revenue"]["reason"] == (
        sealed["data"]["quarters"][0]["revenue"]["reason"]
    )


def test_tampered_static_fails_closed() -> None:
    target = ROOT / "out" / "cvx" / "cvx_reconciled_result.json"
    original = target.read_bytes()
    try:
        target.write_bytes(original[:-1] + b" ")
        payload = static.assemble_cvx_reconciled("CVX", ASOF)
        assert payload["reason"] == "canonical_static_unavailable"
    finally:
        target.write_bytes(original)
    restored = static.assemble_cvx_reconciled("CVX", ASOF)
    assert restored["status"] == "ok"
