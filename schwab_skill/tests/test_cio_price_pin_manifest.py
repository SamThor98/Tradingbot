"""Versioned compact price-pin manifest: fixture files only, never the live cache."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from core import research_compact_price_pins as pins
from core.research_relationship_study import (
    FIXED_AS_OF,
    assemble_relationship_study,
)
from core.research_tail_risk_evidence import assemble_tail_risk_evidence

AS_OF = FIXED_AS_OF
NAMES = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
REVIEWED_COMPACT = Path(__file__).resolve().parents[2] / "data" / "eodhd" / "compact"


def _sessions(end: str, count: int) -> list[date]:
    cursor = date.fromisoformat(end)
    stamps: list[date] = []
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_bars(path: Path, stamps: list[date], closes: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,open,high,low,close,volume"]
    for stamp, close in zip(stamps, closes, strict=True):
        lines.append(f"{stamp.isoformat()},{close},{close},{close},{close},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_masters(dest: Path) -> None:
    (dest / "price_jump_flagged.txt").write_text("# fixture flagged list\n", encoding="utf-8")
    (dest / "cik_map.csv").write_text('code,cik,how,sp_names,sec_name,indices,delisted,active_now\nAAPL,0000320193,symbol+name,Apple Inc.,Apple Inc.,sp500,False,True\nCAT,0000018230,symbol+name,Caterpillar Inc,CATERPILLAR INC,sp500,False,True\nCVX,0000093410,symbol+name,Chevron Corp,Chevron Corp,sp500,False,True\nNVDA,0001045810,symbol+name,NVIDIA Corporation,NVIDIA CORP,sp500,False,True\nWMT,0000104169,symbol+name,Walmart Inc.,Walmart Inc.,sp500,False,True\n', encoding="utf-8")
    (dest / "README.md").write_text("# fixture compact cache\n", encoding="utf-8")
    (dest / "build_summary.json").write_text("{}\n", encoding="utf-8")

def _fixture(tmp_path: Path) -> Path:
    compact = tmp_path / "compact"
    compact.mkdir()
    _copy_masters(compact)
    stamps = _sessions(AS_OF, 280)
    for idx, symbol in enumerate(NAMES):
        closes = [40.0 + idx + (day % 9) * 0.35 + day * 0.01 for day in range(len(stamps))]
        _write_bars(compact / "eod" / f"{symbol}.csv", stamps, closes)
    spy = [100.0 + (day % 7) * 0.4 + day * 0.02 for day in range(len(stamps))]
    _write_bars(compact / "eod_extra" / "SPY.csv", stamps, spy)
    return compact


def _manifest_v2_for(compact: Path, dest: Path, *, version: int = 2, end_date: str = AS_OF) -> Path:
    sources = {}
    for symbol in NAMES:
        path = compact / "eod" / f"{symbol}.csv"
        hashed = pins.hash_price_file_up_to(path, end_date)
        assert hashed is not None
        sha, count = hashed
        sources[symbol] = {
            "relpath": f"eod/{symbol}.csv",
            "pinned_end_date": end_date,
            "row_count": count,
            "sha256": sha,
        }
    spy = compact / "eod_extra" / "SPY.csv"
    hashed = pins.hash_price_file_up_to(spy, end_date)
    assert hashed is not None
    sha, count = hashed
    sources["SPY"] = {
        "relpath": "eod_extra/SPY.csv",
        "pinned_end_date": end_date,
        "row_count": count,
        "sha256": sha,
    }
    dest.write_text(
        json.dumps(
            {
                "schema_id": pins.MANIFEST_SCHEMA_ID_V2,
                "version": version,
                "reviewed_as_of": end_date,
                "sources": sources,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return dest


def _manifest_v1_for(compact: Path, dest: Path, *, version: int = 1) -> Path:
    sources = {}
    for symbol in NAMES:
        path = compact / "eod" / f"{symbol}.csv"
        sources[symbol] = {
            "relpath": f"eod/{symbol}.csv",
            "sha256": _sha(path),
            "bytes": path.stat().st_size,
        }
    spy = compact / "eod_extra" / "SPY.csv"
    sources["SPY"] = {
        "relpath": "eod_extra/SPY.csv",
        "sha256": _sha(spy),
        "bytes": spy.stat().st_size,
    }
    dest.write_text(
        json.dumps(
            {
                "schema_id": pins.MANIFEST_SCHEMA_ID_V1,
                "version": version,
                "reviewed_as_of": AS_OF,
                "sources": sources,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return dest


def _trust(monkeypatch: pytest.MonkeyPatch, compact: Path, manifest: Path) -> None:
    resolved = compact.resolve()
    flagged = compact / "price_jump_flagged.txt"
    cik = compact / "cik_map.csv"
    readme = compact / "README.md"
    summary = compact / "build_summary.json"
    f_sha, f_bytes = _sha(flagged), flagged.stat().st_size
    c_sha, c_bytes = _sha(cik), cik.stat().st_size
    r_sha, r_bytes = _sha(readme), readme.stat().st_size
    s_sha, s_bytes = _sha(summary), summary.stat().st_size
    for mod in ("core.research_relationship_study", "core.research_tail_risk_evidence"):
        monkeypatch.setattr(f"{mod}.TRUSTED_COMPACT_ROOT", resolved)
        monkeypatch.setattr(f"{mod}.REVIEWED_FLAGGED_SHA256", f_sha)
        monkeypatch.setattr(f"{mod}.REVIEWED_FLAGGED_BYTES", f_bytes)
    for mod in ("core.research_relationship_study", "core.research_tail_risk_evidence"):
        monkeypatch.setattr(f"{mod}.REVIEWED_CIK_SHA256", c_sha)
        monkeypatch.setattr(f"{mod}.REVIEWED_CIK_BYTES", c_bytes)
    for attr, val in (
        ("REVIEWED_README_SHA256", r_sha),
        ("REVIEWED_README_BYTES", r_bytes),
        ("REVIEWED_BUILD_SUMMARY_SHA256", s_sha),
        ("REVIEWED_BUILD_SUMMARY_BYTES", s_bytes),
    ):
        if hasattr(__import__("core.research_tail_risk_evidence", fromlist=[attr]), attr):
            monkeypatch.setattr(f"core.research_tail_risk_evidence.{attr}", val)
    monkeypatch.setenv(pins.MANIFEST_ENV, str(manifest))

def _relationship(compact: Path) -> dict:
    return assemble_relationship_study(
        list(NAMES),
        AS_OF,
        {"compact_dir": str(compact.resolve())},
        audience="operator",
    )


def _tail(compact: Path) -> dict:
    return assemble_tail_risk_evidence(
        ["AAPL", "NVDA"],
        AS_OF,
        {"compact_dir": str(compact.resolve())},
        audience="operator",
    )


def _append_day(path: Path) -> None:
    text = path.read_text(encoding="utf-8").rstrip("\n")
    path.write_text(text + "\n" + "2026-12-30,101,101,101,101,1000" + "\n", encoding="utf-8")


def _change_history(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    parts = lines[10].split(",")
    parts[4] = str(float(parts[4]) + 1.25)
    lines[10] = ",".join(parts)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_repo_manifest_v2_is_versioned_and_names_reviewed_sources() -> None:
    manifest = pins.load_pin_manifest(pins.DEFAULT_MANIFEST_PATH)
    assert manifest.schema_id == pins.MANIFEST_SCHEMA_ID_V2
    assert manifest.version == 2
    assert manifest.reviewed_as_of == "2026-12-30"
    assert set(manifest.pins) == {"AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"}
    for pin in manifest.pins.values():
        assert pin.pinned_end_date == "2026-12-30"
        assert pin.row_count is not None and pin.row_count >= 4000


def test_fixture_matching_v2_manifest_is_measured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json")
    _trust(monkeypatch, compact, manifest)
    rel = _relationship(compact)
    assert rel["status"] in {"ok", "partial"}, rel.get("reason")
    assert rel["pin_state"] == "ok"
    assert rel["reverify_required"] is False
    assert rel["pin_manifest_version"] == 2
    tail = _tail(compact)
    assert tail["status"] in {"ok", "partial"}, tail.get("reason")
    assert tail["pin_state"] == "ok"
    assert tail["reverify_required"] is False


@pytest.mark.parametrize("study", ["relationship", "tail"])
def test_v2_appended_new_day_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, study: str) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json")
    _trust(monkeypatch, compact, manifest)
    _append_day(compact / "eod" / "AAPL.csv")
    payload = _relationship(compact) if study == "relationship" else _tail(compact)
    assert payload["status"] in {"ok", "partial"}, payload.get("reason")
    assert payload["pin_state"] == "ok"
    assert payload["reverify_required"] is False


@pytest.mark.parametrize("study", ["relationship", "tail"])
def test_v2_changed_historical_close_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, study: str
) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json")
    _trust(monkeypatch, compact, manifest)
    _change_history(compact / "eod_extra" / "SPY.csv")
    payload = _relationship(compact) if study == "relationship" else _tail(compact)
    assert payload["status"] == "rejected", payload.get("reason")
    assert payload["reason"] == "data_refreshed_reverify_required"
    assert payload["pin_state"] == "data_refreshed_reverify_required"
    assert payload["reverify_required"] is True
    assert "re-verif" in payload["pin_notice"].lower()
    assert payload["pin_mismatches"] == ["SPY"]
    assert payload.get("pairs") in (None, [])
    assert payload.get("rows") in (None, [])


@pytest.mark.parametrize("study", ["relationship", "tail"])
def test_v1_whole_file_manifest_still_supported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, study: str
) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v1_for(compact, tmp_path / "pins.v1.json")
    _trust(monkeypatch, compact, manifest)
    _append_day(compact / "eod" / "AAPL.csv")
    payload = _relationship(compact) if study == "relationship" else _tail(compact)
    assert payload["status"] == "rejected", payload.get("reason")
    assert payload["pin_state"] == "data_refreshed_reverify_required"
    assert payload["pin_mismatches"] == ["AAPL"]


@pytest.mark.parametrize("study", ["relationship", "tail"])
def test_missing_price_file_fails_closed_without_reverify_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, study: str
) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json")
    _trust(monkeypatch, compact, manifest)
    (compact / "eod" / "NVDA.csv").unlink()
    payload = _relationship(compact) if study == "relationship" else _tail(compact)
    assert payload["status"] in {"unavailable", "rejected"}, payload.get("reason")
    assert payload["reason"] == "nvda_price_file_missing"
    assert payload["reverify_required"] is False
    assert payload["pin_state"] == "price_file_missing"


def test_operator_manifest_version_can_reverify_changed_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json", version=2)
    _trust(monkeypatch, compact, manifest)
    _change_history(compact / "eod" / "AAPL.csv")
    closed = _relationship(compact)
    assert closed["pin_state"] == "data_refreshed_reverify_required"
    newer = _manifest_v2_for(compact, tmp_path / "pins.v3.json", version=3)
    monkeypatch.setenv(pins.MANIFEST_ENV, str(newer))
    reopened = _relationship(compact)
    assert reopened["status"] in {"ok", "partial"}, reopened.get("reason")
    assert reopened["pin_state"] == "ok"
    assert reopened["pin_manifest_version"] == 3


def test_invalid_operator_manifest_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _fixture(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    _trust(monkeypatch, compact, bad)
    payload = _relationship(compact)
    assert payload["status"] == "rejected"
    assert payload["reason"] == "pin_manifest_invalid"
    assert payload["reverify_required"] is False


def test_compact_dir_sidecar_is_not_a_pin_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    compact = _fixture(tmp_path)
    manifest = _manifest_v2_for(compact, tmp_path / "pins.v2.json", version=2)
    _trust(monkeypatch, compact, manifest)
    _change_history(compact / "eod" / "AAPL.csv")
    sidecar = _manifest_v2_for(compact, compact / "reviewed_pins.json", version=9)
    assert sidecar.is_file()
    payload = _relationship(compact)
    assert payload["pin_state"] == "data_refreshed_reverify_required"
    assert payload["pin_manifest_version"] == 2
