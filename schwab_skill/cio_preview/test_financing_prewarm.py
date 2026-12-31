"""Financing-eight prewarm merge tests. Direct ASGI only. No bind."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
SKILL_DIR = Path(r"D:\TradingBot") / "schwab_skill"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.driver_study_service import driver_source_tickers, reset_study_memos

import test_preview as tp
from driver_coverage_gaps import WANTED_MISSING
from test_preview_driver_cache import ROUTES

PARENT = Path(r"D:/TradingBot_cio_financing_eight_20261230")
NAV = Path(r"D:/TradingBot_cio_calendar_driver_nav_final_20261230")
NAV_OUT = NAV / "out" / "calendar_driver_nav_final"
COMPACT_ROOT = Path(r"D:/TradingBot/data/eodhd/compact")
FIXTURE_ROOT = ROOT / "out" / "prewarm_fixture_compact"
ASOF = "2026-12-29"
URL = "/api/research-desk/driver-studies?frequency=daily&view=summary"
VOLATILE = frozenset(
    {
        "elapsed_ms",
        "elapsed_sec",
        "audited_at",
        "checked_at",
        "last_check",
        "session_clock_now_et",
    }
)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
FINANCING = ("AAPL", "NVDA", "CVX") + SEMICAP
UI_PINS = (
    "preview.js",
    "index.html",
    "operatorBrief.js",
    "researchOperatorNavigation.js",
    "researchCompanyFinancing.js",
    "researchCompanyFinancing.css",
    "company_financing.py",
    "company_financing_route.py",
    "test_company_financing.py",
)


def drop(payload: object, keys: frozenset[str] = VOLATILE) -> object:
    if isinstance(payload, dict):
        return {
            key: drop(value, keys) for key, value in payload.items() if key not in keys
        }
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_fixture() -> Path:
    if FIXTURE_ROOT.exists():
        shutil.rmtree(FIXTURE_ROOT)
    for ticker in driver_source_tickers():
        for folder in ("eod_extra", "eod"):
            src = COMPACT_ROOT / folder / f"{ticker}.parquet"
            if src.is_file():
                dest_dir = FIXTURE_ROOT / folder
                dest_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest_dir / src.name)
    return FIXTURE_ROOT


def _fixture_bar(ticker: str) -> Path:
    for folder in ("eod_extra", "eod"):
        path = FIXTURE_ROOT / folder / f"{ticker}.parquet"
        if path.is_file():
            return path
    raise AssertionError(f"fixture bar missing for {ticker}")


def test_parent_eight_untouched_and_prewarm_hook() -> None:
    report = PARENT / "RELEASE_REPORT.md"
    manifest = PARENT / "SOURCE_MANIFEST.json"
    assert (
        _sha256(report)
        == "1433af77fa05a2ff48bba07534054b5d7e16ec4b7f15802f8b80edddd2fa33d8"
    )
    assert report.stat().st_size == 8119
    assert (
        _sha256(manifest)
        == "352efca9ea2eab16296c5f17995b2c9ffbd4106c6f58e133dc1e376196d0c55d"
    )
    assert manifest.stat().st_size == 3960
    assert (
        _sha256(PARENT / "preview_app.py")
        == "33c26aac239c31d67e9d8dacfabffa8141ad4805a9af0ee25a4f3d5249923705"
    )
    for name in UI_PINS:
        assert _sha256(ROOT / name) == _sha256(PARENT / name), name
    source = (ROOT / "preview_app.py").read_text(encoding="utf-8")
    parent_source = (PARENT / "preview_app.py").read_text(encoding="utf-8")
    assert "/api/research-desk/company-financing" in source
    assert "research_company_financing" in source
    assert "import logging" in source
    serve = source.split("def serve_with_loop", 1)[1]
    assert "prewarm_preview_driver_summary()" in serve
    assert serve.index("prewarm_preview_driver_summary()") < serve.index(
        "enable_serve_bind()"
    )
    assert 'frequency="daily"' in source
    assert "as_of=None" in source
    assert "operator_data_scope(SKILL_DIR)" in source
    assert "def preview_company_financing" in parent_source
    assert "prewarm_preview_driver_summary" not in parent_source


def test_prewarm_matches_first_get_and_skips_duplicate_compute(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_study_memos()
    tp.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO.clear()
    calls = {"study": 0, "gaps": 0}
    original_study = tp.preview_app.build_driver_study_payload
    original_gaps = tp.preview_app.attach_driver_coverage_gaps

    def counted_study(**kwargs):
        calls["study"] += 1
        return original_study(**kwargs)

    def counted_gaps(payload):
        calls["gaps"] += 1
        return original_gaps(payload)

    monkeypatch.setattr(tp.preview_app, "build_driver_study_payload", counted_study)
    monkeypatch.setattr(tp.preview_app, "attach_driver_coverage_gaps", counted_gaps)
    warmed = tp.preview_app.prewarm_preview_driver_summary()
    assert warmed["status"] == "ok"
    assert "driver_gaps" not in warmed
    assert calls["study"] == 1
    assert calls["gaps"] == 0
    status, body = tp.asgi_json("GET", URL)
    assert status == 200 and body["ok"] is True
    assert calls["study"] == 1
    assert calls["gaps"] == 1
    assert "driver_gaps" in body["data"]
    assert body["data"]["driver_gaps"]["allowlist_present"] == 22
    assert body["data"]["driver_gaps"]["allowlist_requested"] == 28
    assert body["data"]["driver_gaps"]["missing_ids"] == list(WANTED_MISSING)
    second_status, second = tp.asgi_json("GET", URL)
    assert second_status == 200
    assert calls["study"] == 1
    assert calls["gaps"] == 2
    assert drop(body) == drop(second)
    assert drop(body["data"])["as_of"] == warmed["as_of"]


def test_fixture_mutation_invalidates_prewarm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixture = _copy_fixture()
    scope = {"compact_dir": str(fixture)}
    memo = tp.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO
    memo.clear()
    reset_study_memos()
    calls = {"n": 0}
    original_study = tp.preview_app.build_driver_study_payload

    def counted_study(**kwargs):
        calls["n"] += 1
        return original_study(**kwargs)

    monkeypatch.setattr(tp.preview_app, "build_driver_study_payload", counted_study)
    first = tp.preview_app.build_preview_driver_summary(
        frequency="daily", as_of=None, data_scope=scope
    )
    assert first["status"] == "ok"
    assert calls["n"] == 1
    identity_before = tp.preview_app.compact_source_identity(
        str(fixture), driver_source_tickers()
    )
    bar = _fixture_bar("SPY")
    original = bar.read_bytes()
    try:
        bar.write_bytes(original + b"\x00")
        identity_after = tp.preview_app.compact_source_identity(
            str(fixture), driver_source_tickers()
        )
        assert identity_before != identity_after
        mutated = tp.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=None, data_scope=scope
        )
        assert calls["n"] == 2
        assert mutated["status"] in {"ok", "partial", "unknown", "unavailable"}
        if mutated.get("status") == "ok":
            assert drop(mutated) != drop(first)
    finally:
        bar.write_bytes(original)


def test_missing_identity_does_not_store_unverified_payload() -> None:
    empty = ROOT / "out" / "prewarm_empty_compact"
    if empty.exists():
        shutil.rmtree(empty)
    empty.mkdir(parents=True)
    memo = tp.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO
    memo.clear()
    payload = tp.preview_app.build_preview_driver_summary(
        frequency="daily",
        as_of=None,
        data_scope={"compact_dir": str(empty)},
    )
    assert payload.get("status") in {"unknown", "unavailable", "invalid"}
    assert len(memo._entries) == 0


def test_thirty_four_case_parity_calendar_drivers_and_finance() -> None:
    compared = 0
    for url in ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        parent = json.loads((NAV_OUT / f"{stem}.json").read_text(encoding="utf-8"))
        compared += 1
        assert drop(body, VOLATILE) == drop(parent, VOLATILE), url
    status, body = tp.asgi_json("GET", URL)
    assert status == 200 and body["ok"] is True
    gaps = body["data"]["driver_gaps"]
    assert gaps["allowlist_present"] == 22
    assert gaps["allowlist_requested"] == 28
    assert gaps["missing_ids"] == list(WANTED_MISSING)
    status, body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert status == 200 and body["ok"] is True
    parent_cal = json.loads(
        (NAV_OUT / "earnings-calendar.json").read_text(encoding="utf-8")
    )
    compared += 1
    assert drop(body, VOLATILE) == drop(parent_cal, VOLATILE)
    counts = body["data"]["counts"]
    assert counts["upcoming_unique"] == 80
    assert counts["receipt_verified"] == 80
    assert counts["total_snapshots"] == 136
    assert counts["provisional"] == 56
    assert counts["events"] == 0
    assert len(body["data"]["rows"]) == 80
    for name in SEMICAP:
        url = (
            "/api/research-desk/candidate-company-operating-history"
            + f"?ticker={name}&as_of={ASOF}"
        )
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads(
            (ROOT / "out" / "combined_asgi" / f"{name}.json").read_text(
                encoding="utf-8"
            )
        )
        compared += 1
        assert body["data"] == ref["data"]
    for ticker in FINANCING:
        url = f"/api/research-desk/company-financing?ticker={ticker}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        parent = json.loads(
            (PARENT / "out" / f"company-financing-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )
        compared += 1
        assert drop(body, VOLATILE) == drop(parent, VOLATILE), ticker
        sealed = json.loads(
            (ROOT / "out" / f"company-financing-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )
        assert drop(body, VOLATILE) == drop(sealed, VOLATILE), ticker
    assert compared == 34
