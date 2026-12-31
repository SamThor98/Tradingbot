"""Company YoY operating-income bridge checks. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
import os
from fractions import Fraction
from pathlib import Path

import pytest

import test_preview as tp
from alphabet_issuer_static import bounded_read
from company_profit_bridge import (
    ALLOWLIST_NAMES,
    SOURCE_PINS,
    assemble_company_profit_bridge,
    canonical_allowlisted,
    load_pinned_source,
)
from company_profit_bridge_route import unexpected_query
from profit_bridge import assemble_profit_bridge
from rate_driver import assemble_rate_driver
from spread_2s10s import assemble_spread_2s10s

ROOT = Path(__file__).resolve().parent
ASOF = "2026-12-29"
SCOPE = Path(r"D:/TradingBot_cio_profit_bridge_scope_20261230")
VERIFIED = Path(r"D:/TradingBot_cio_profit_bridge_verified_20261230")
HOLD = Path(r"D:/TradingBot_cio_profit_bridge_20261230")
PARENT = Path(r"D:/TradingBot_cio_data_consolidated_20261230")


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


def test_parent_seals_and_source_pins_unchanged() -> None:
    assert hashlib.sha256((SCOPE / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "8dce544d1cad0b8f504c493d393095cc8f9e0d3df2aa17c3c1d8536fc264c6ac"
    )
    assert hashlib.sha256((SCOPE / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "110de068bf61e63b206270c7cef13a044733247b76a6ad1e9b659f53b057d4d4"
    )
    assert hashlib.sha256((VERIFIED / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "65af6a61df290ad2002f8d0f4c0d0afaa9ac3bc9d1eff1dce45924bdbcd2360c"
    )
    assert hashlib.sha256((VERIFIED / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "a32595d4981f2b8f323fd22e9a912cc9feb04d51ee7f0b4a8417c115cac70da0"
    )
    assert hashlib.sha256((HOLD / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "b7c2f6b803282c0dd9e31ef998c959d2495cd808e8cf704d90b085fd32666f4a"
    )
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "466975b48bc712d513f7a929b38213120177c6b44598591c9ae6afeebf3101bb"
    )
    for ticker, pin in SOURCE_PINS.items():
        path = canonical_allowlisted(Path(pin["relpath"]).name)
        assert path is not None
        raw = bounded_read(path, pin["bytes"])
        assert raw is not None and len(raw) == pin["bytes"]
        assert hashlib.sha256(raw).hexdigest() == pin["sha256"]
        payload = json.loads(raw.decode("utf-8"))
        assert len(payload["data"]["receipts"]) == pin["receipt_count"]
        loaded = load_pinned_source(ticker)
        assert loaded is not None
        assert loaded["ticker"] == ticker


def test_sixteen_measured_pairs_and_headlines() -> None:
    aapl = assemble_company_profit_bridge("AAPL", ASOF)
    nvda = assemble_company_profit_bridge("NVDA", ASOF)
    assert aapl["status"] == "ok" and nvda["status"] == "ok"
    assert aapl["pair_count"] == nvda["pair_count"] == 8
    assert aapl["pairs"][0]["display"]["delta_operating_income_usd_bn"] == "+3.204"
    assert aapl["pairs"][0]["display"]["revenue_effect_usd_bn"] == "+3.80107"
    assert aapl["pairs"][0]["display"]["margin_effect_usd_bn"] == "-0.59707"
    assert aapl["pairs"][0]["current_period_end"] == "2026-09-26"
    assert aapl["pairs"][0]["prior_period_end"] == "2025-09-27"
    assert aapl["pairs"][1]["display"]["delta_operating_income_usd_bn"] == "+7.493"
    assert aapl["pairs"][1]["display"]["revenue_effect_usd_bn"] == "+4.61286"
    assert aapl["pairs"][1]["display"]["margin_effect_usd_bn"] == "+2.88014"
    assert nvda["pairs"][0]["display"]["delta_operating_income_usd_bn"] == "+41.510"
    assert nvda["pairs"][0]["display"]["revenue_effect_usd_bn"] == "+37.16725"
    assert nvda["pairs"][0]["display"]["margin_effect_usd_bn"] == "+4.34275"
    assert nvda["pairs"][0]["current_period_end"] == "2026-10-25"
    assert nvda["pairs"][0]["prior_period_end"] == "2025-10-26"
    assert nvda["pairs"][2]["display"]["delta_operating_income_usd_bn"] == "+31.898"
    assert nvda["pairs"][2]["display"]["revenue_effect_usd_bn"] == "+18.44156"
    assert nvda["pairs"][2]["display"]["margin_effect_usd_bn"] == "+13.45644"
    assert nvda["pairs"][6]["display"]["delta_operating_income_usd_bn"] == "+4.729"
    assert nvda["pairs"][6]["display"]["revenue_effect_usd_bn"] == "+11.69814"
    assert nvda["pairs"][6]["display"]["margin_effect_usd_bn"] == "-6.96914"
    for payload in (aapl, nvda):
        for row in payload["pairs"]:
            revenue = Fraction(
                row["revenue_effect_usd"]["numerator"],
                row["revenue_effect_usd"]["denominator"],
            )
            margin = Fraction(
                row["margin_effect_usd"]["numerator"],
                row["margin_effect_usd"]["denominator"],
            )
            assert revenue + margin == row["delta_operating_income_usd"]
            assert row["current_days"] == 91 and row["prior_days"] == 91
            assert row["revenue_current_usd"] > 0 and row["revenue_prior_usd"] > 0
            receipts = row["receipts"]
            assert receipts["current_revenue"] and receipts["prior_revenue"]
            assert receipts["current_operating_income"] and receipts["prior_operating_income"]
            for group in receipts.values():
                assert group[0]["accepted_at"] and group[0]["filed"]


def test_cvx_unknown_without_net_income_substitution() -> None:
    cvx = assemble_company_profit_bridge("CVX", ASOF)
    assert cvx["status"] == "unknown"
    assert cvx["reason"] == "alias_same_period_conflict"
    assert cvx["pair_count"] == 0
    assert cvx["pairs"] == []
    assert cvx["net_income_substituted"] is False
    assert len(cvx["unknown_quarters"]) == 12
    assert all(row["revenue_reason"] == "alias_same_period_conflict" for row in cvx["unknown_quarters"])
    reasons = {row["operating_income_reason"] for row in cvx["unknown_quarters"]}
    assert reasons == {"original_quarterly_fact_unavailable", "q4_derivation_unavailable"}
    dumped = json.dumps(cvx)
    assert "NetIncomeLoss" not in dumped
    assert "9924000000" not in dumped


def test_alphabet_route_and_query_rejection_unchanged() -> None:
    goog = assemble_profit_bridge("GOOG", ASOF)
    googl = assemble_profit_bridge("GOOGL", ASOF)
    assert goog["status"] == "ok" and googl["status"] == "ok"
    assert goog["payload_digest"] == googl["payload_digest"] == (
        "32b3261c934fd353a8ed6e975397edf542a994af2dcd93027aafd481cf6c3713"
    )
    assert goog["identity"]["share_class"] == "Class C"
    assert googl["identity"]["share_class"] == "Class A"
    assert assemble_company_profit_bridge("GOOG", ASOF)["reason"] == "ticker_not_reviewed"
    assert assemble_company_profit_bridge("AAPL", "2026-12-28")["reason"] == "cutoff_mismatch"
    status, body = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-profit-bridge?ticker=AAPL&as_of={ASOF}",
    )
    assert status == 200 and body["data"]["status"] == "ok"
    status, bad = tp.asgi_json(
        "GET",
        "/api/research-desk/company-profit-bridge?ticker=AAPL&as_of=2026-12-29&tenant=desk",
    )
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    assert unexpected_query(_Request([("ticker", "AAPL"), ("ticker", "NVDA")])) is True
    status, alphabet = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-profit-bridge?ticker=GOOG&as_of={ASOF}",
    )
    assert status == 200 and alphabet["data"]["schema_id"] == "research_alphabet_profit_bridge_v1"
    dumped = json.dumps(bad)
    assert "D:/" not in dumped and "TradingBot" not in dumped
    for ticker in ("AAPL", "NVDA", "CVX"):
        status, body = tp.asgi_json(
            "GET",
            f"/api/research-desk/company-profit-bridge?ticker={ticker}&as_of={ASOF}",
        )
        assert status == 200
        served = json.dumps(body)
        assert "D:/" not in served and "D:\\" not in served
        assert "TradingBot" not in served
        assert "acceptance_asgi" not in served
        assert body["data"]["abspath_omitted"] is True


def test_existing_macro_and_history_unchanged() -> None:
    status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    status2, rate = tp.asgi_json("GET", f"/api/research-desk/rate-driver?as_of={ASOF}")
    status3, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    status4, finance = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-financing?ticker=AAPL&as_of={ASOF}",
    )
    status5, history = tp.asgi_json(
        "GET",
        f"/api/research-desk/company-operating-history?ticker=AAPL&as_of={ASOF}",
    )
    assert status == 200 and goog["data"]["receipt_count"] == 78
    assert status2 == 200 and rate["data"]["n"] == 77
    assert status3 == 200 and spread["data"]["signed_spread"] == "+19 bp"
    assert status4 == 200 and finance["ok"] is True
    assert status5 == 200 and history["ok"] is True
    assert assemble_rate_driver(ASOF)["n"] == 77
    assert assemble_spread_2s10s(ASOF)["spread_bp"] == 19


def _unavailable_without_path(ticker: str) -> None:
    payload = assemble_company_profit_bridge(ticker, ASOF)
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "unavailable"
    dumped = json.dumps(payload)
    assert "D:/" not in dumped and "D:\\" not in dumped
    assert "TradingBot" not in dumped
    assert "acceptance_asgi" not in dumped
    assert str(ROOT) not in dumped


def _copy_allowlisted(tmp_path: Path, ticker: str) -> Path:
    pin = SOURCE_PINS[ticker]
    name = Path(pin["relpath"]).name
    dest = tmp_path / name
    dest.write_bytes((ROOT / pin["relpath"]).read_bytes())
    return dest


def test_canonical_allowlist_rejects_path_escape() -> None:
    name = Path(SOURCE_PINS["AAPL"]["relpath"]).name
    assert canonical_allowlisted(name) is not None
    assert canonical_allowlisted("../" + name) is None
    assert canonical_allowlisted("..\\" + name) is None
    assert canonical_allowlisted("out/acceptance_asgi/" + name) is None
    assert canonical_allowlisted(name + "/../" + name) is None
    assert canonical_allowlisted("candidate-GOOG.json") is None
    assert ALLOWLIST_NAMES == {
        Path(pin["relpath"]).name for pin in SOURCE_PINS.values()
    }


def test_adversarial_loader_rejects_before_parse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import company_profit_bridge as cpb

    name = Path(SOURCE_PINS["AAPL"]["relpath"]).name
    expected = SOURCE_PINS["AAPL"]["bytes"]
    original_sha = SOURCE_PINS["AAPL"]["sha256"]
    allow = tmp_path / "allow"
    outside = tmp_path / "outside"
    allow.mkdir()
    outside.mkdir()
    monkeypatch.setattr(cpb, "ALLOWLIST_ROOT", allow)

    real = _copy_allowlisted(allow, "AAPL")
    assert load_pinned_source("AAPL") is not None

    real.write_bytes(real.read_bytes() + b"x")
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")

    real.write_bytes((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes()[:-1])
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")

    tampered = bytearray((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes())
    tampered[0] = tampered[0] ^ 0x01
    real.write_bytes(bytes(tampered))
    assert len(tampered) == expected
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")

    malformed = b"{not-json" + (b" " * (expected - 9))
    assert len(malformed) == expected
    real.write_bytes(malformed)
    monkeypatch.setitem(
        cpb.SOURCE_PINS["AAPL"],
        "sha256",
        hashlib.sha256(malformed).hexdigest(),
    )
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
    monkeypatch.setitem(cpb.SOURCE_PINS["AAPL"], "sha256", original_sha)

    real.unlink()
    real.mkdir()
    assert canonical_allowlisted(name) is None
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
    real.rmdir()

    escaped = outside / name
    escaped.write_bytes((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes())
    linked = False
    try:
        os.symlink(escaped, real)
        linked = True
    except OSError:
        linked = False
    if linked:
        assert canonical_allowlisted(name) is None
        assert load_pinned_source("AAPL") is None
        _unavailable_without_path("AAPL")
        real.unlink()
    else:
        real.write_bytes((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes())
        original_is_reparse = cpb.is_reparse

        def _reparse(path: Path) -> bool:
            if path == real or path.resolve() == real.resolve():
                return True
            return original_is_reparse(path)

        monkeypatch.setattr(cpb, "is_reparse", _reparse)
        assert canonical_allowlisted(name) is None
        assert load_pinned_source("AAPL") is None
        _unavailable_without_path("AAPL")
        monkeypatch.setattr(cpb, "is_reparse", original_is_reparse)

    if real.exists() or real.is_symlink():
        if real.is_dir() and not real.is_symlink():
            real.rmdir()
        else:
            real.unlink()
    junction_ok = False
    try:
        import _winapi

        target_dir = outside / "junction_target"
        target_dir.mkdir()
        _winapi.CreateJunction(str(target_dir), str(real))
        junction_ok = True
    except (AttributeError, OSError):
        junction_ok = False
    assert junction_ok is True
    assert canonical_allowlisted(name) is None
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
    real.rmdir()

    real.write_bytes((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes())
    original_plain = cpb.path_chain_plain

    def _chain(path: Path) -> bool:
        if path == allow or path == real:
            return False
        return original_plain(path)

    monkeypatch.setattr(cpb, "path_chain_plain", _chain)
    assert canonical_allowlisted(name) is None
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
    monkeypatch.setattr(cpb, "path_chain_plain", original_plain)

    oversized_pin = expected + 50_000
    real.write_bytes(b"{" + (b"a" * (oversized_pin - 1)))
    monkeypatch.setitem(cpb.SOURCE_PINS["AAPL"], "bytes", oversized_pin)
    monkeypatch.setitem(
        cpb.SOURCE_PINS["AAPL"],
        "sha256",
        hashlib.sha256(real.read_bytes()).hexdigest(),
    )
    assert bounded_read(real, oversized_pin) is None
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
    monkeypatch.setitem(cpb.SOURCE_PINS["AAPL"], "bytes", expected)
    monkeypatch.setitem(cpb.SOURCE_PINS["AAPL"], "sha256", original_sha)

    real.write_bytes((ROOT / SOURCE_PINS["AAPL"]["relpath"]).read_bytes())
    original_bounded = cpb.bounded_read

    def _race(path: Path, expected_bytes: int) -> bytes | None:
        path.write_bytes(path.read_bytes() + b"race")
        return original_bounded(path, expected_bytes)

    monkeypatch.setattr(cpb, "bounded_read", _race)
    assert load_pinned_source("AAPL") is None
    _unavailable_without_path("AAPL")
