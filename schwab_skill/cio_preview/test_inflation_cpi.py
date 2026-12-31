"""Pinned BLS CPI mount checks on the consolidated sibling. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from inflation_cpi import (
    RECOVERED_PINS,
    TRANSPORT_RECOVERY_PIN,
    TRANSPORTED_PINS,
    assemble_inflation_cpi,
    load_all_pins,
    parse_recovered_raw,
    read_pinned,
)
from inflation_cpi_route import unexpected_query

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_research_expansion_consolidated_20261230")
ASOF = "2026-12-29"
DATA = ROOT / "data" / "bls"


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


def test_first_expansion_seals_unchanged() -> None:
    assert hashlib.sha256((PARENT / "RELEASE_REPORT.md").read_bytes()).hexdigest() == (
        "aa1053b584fe966bc461fb296d5e05021069a17aec2f2729374bcd48b442f11e"
    )
    assert (PARENT / "RELEASE_REPORT.md").stat().st_size == 10167
    assert hashlib.sha256((PARENT / "SOURCE_MANIFEST.json").read_bytes()).hexdigest() == (
        "170fd66d324db5b79c0e6ace56f3a16a6c86979413f0a523c9c2b2c87333c77e"
    )
    assert (PARENT / "SOURCE_MANIFEST.json").stat().st_size == 5720


def test_recovered_and_transported_bytes_preserved() -> None:
    loaded = load_all_pins()
    assert loaded is not None
    recovered = (DATA / "receipt/recovered/bls_timeseries_raw.bin").read_bytes()
    transported = (DATA / "receipt/transported/bls_timeseries_raw.bin").read_bytes()
    assert b"\r" not in recovered
    assert recovered.count(b"\n") == 4
    assert transported.count(b"\r\n") == 4
    assert transported.replace(b"\r\n", b"\n") == recovered
    assert hashlib.sha256(recovered).hexdigest() == RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][0]
    assert hashlib.sha256(transported).hexdigest() == TRANSPORTED_PINS["receipt/transported/bls_timeseries_raw.bin"][0]
    recovery = (DATA / "receipt/transport_recovery.json").read_bytes()
    assert hashlib.sha256(recovery).hexdigest() == TRANSPORT_RECOVERY_PIN[1]
    assert read_pinned(
        "receipt/transported/bls_timeseries_raw.bin",
        RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][0],
        RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][1],
    ) is None


def test_independent_parse_and_headline_changes() -> None:
    raw = (DATA / "receipt/recovered/bls_timeseries_raw.bin").read_bytes()
    parsed = parse_recovered_raw(raw)
    assert parsed is not None
    payload = assemble_inflation_cpi(ASOF)
    assert payload["status"] == "ok"
    latest = payload["latest"]
    assert latest["all_items_index"] == "337.196"
    assert latest["core_index"] == "340.732"
    assert latest["all_items_mom_pct"] == "-0.08296886297"
    assert latest["core_mom_pct"] == "+0.24477787585"
    assert latest["all_items_yoy_pct"] == "+3.73250723706"
    assert latest["core_yoy_pct"] == "+2.92681011228"
    missing = next(row for row in payload["months"] if row["period"] == "2025-10")
    assert missing["missing"] is True
    assert payload["valid_paired_months"] == 34
    assert payload["unit"] == "index"
    assert payload["base_period"] == "unknown"
    assert payload["pit_certified"] is False
    dumped = json.dumps(payload)
    assert "D:/" not in dumped and "TradingBot" not in dumped


def test_fail_closed_on_cutoff_query_and_forged_bytes(tmp_path: Path) -> None:
    assert assemble_inflation_cpi("2026-12-28")["reason"] == "cutoff_mismatch"
    assert unexpected_query(_Request([("as_of", ASOF), ("as_of", ASOF)])) is True
    forged = tmp_path / "forged.bin"
    original = (DATA / "receipt/recovered/bls_timeseries_raw.bin").read_bytes()
    forged.write_bytes(original[:-1] + b" ")
    assert hashlib.sha256(forged.read_bytes()).hexdigest() != RECOVERED_PINS["receipt/recovered/bls_timeseries_raw.bin"][0]


def test_asgi_route_and_query_reject() -> None:
    status, body = tp.asgi_json("GET", f"/api/research-desk/inflation-cpi?as_of={ASOF}")
    assert status == 200
    assert body["ok"] is True
    assert body["data"]["latest"]["all_items_index"] == "337.196"
    status, bad = tp.asgi_json("GET", "/api/research-desk/inflation-cpi?as_of=2026-12-29&tenant=desk")
    assert bad["data"]["reason"] == "unexpected_query_parameter"
    status, spread = tp.asgi_json("GET", f"/api/research-desk/spread-2s10s?as_of={ASOF}")
    assert status == 200 and spread["data"]["signed_spread"] == "+19 bp"
