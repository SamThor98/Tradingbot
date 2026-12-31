"""Driver-summary memo tests for the isolated preview sibling.

Direct ASGI only. No live 8182/8183 sockets. Fixture compact files stay
inside this sibling. Serving and repo trees are not written.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import threading
import time
from pathlib import Path

import test_preview
from core.driver_study_delivery import deliver_driver_study_payload
from core.driver_study_service import (
    build_driver_study_payload,
    driver_source_tickers,
    reset_study_memos,
)
from webapp.routes.research_desk import research_driver_studies

PREVIEW_ROOT = Path(__file__).resolve().parent
SERVING_ROOT = Path(r"D:\TradingBot_cio_preview_consolidated_verified_20261230")
COMPACT_ROOT = Path(r"D:\TradingBot\data\eodhd\compact")
FIXTURE_ROOT = PREVIEW_ROOT / "out" / "driver_cache_fixture_compact"
AS_OF = "2026-12-29"
SERVING_APP_SHA = "19de4dfab0c58d003abb3769991aeb7612304cb822c3d775fd8a5bc0b1f11a9e"
SERVING_REPORT_SHA = "6ebe4a6a8e9713de779f8712eb259821f349643c20872ff2b7e44848b9590dfe"

ROUTES = (
    "/api/research-desk/driver-studies?frequency=daily&view=summary",
    "/api/research-desk/industry-study?dataset=local_sector_etf_proxy&view=summary",
    "/api/research-desk/foundations",
    "/api/research-desk/source-coverage",
    "/api/research-desk/market-terrain?horizon=1",
    "/api/research-desk/valuation-prefill?ticker=AAPL&as_of=2026-12-29",
    "/api/research-desk/industry-total-return-evidence",
    "/api/research-desk/data-repair-readiness",
    "/api/research-desk/prospective-readiness-audit",
    "/api/research-desk/watchlist-market-data?tickers=AAPL,NVDA&as_of=2026-12-29",
    "/api/research-desk/macro-sources?as_of=2026-12-29",
    "/api/research-desk/cached-screener?as_of=2026-12-29",
    "/api/research-desk/relationship-study?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29",
    "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29",
    "/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29",
    "/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29",
    "/api/research-desk/candidate-company-operating-history?ticker=MSFT&as_of=2026-12-29",
    "/api/research-desk/alpha-disposition-evidence",
    "/api/research-desk/reconciled-net-income-operating-history?ticker=CAT&as_of=2026-12-29",
    "/api/research-desk/reconciled-wmt-operating-history?ticker=WMT&as_of=2026-12-29",
)

UNCHANGED_PINS = (
    "preview.js",
    "index.html",
    "preview.css",
    "guards.py",
    "launch_preview.py",
    "researchAlphaDisposition.js",
    "researchCatAvgoNetIncomeHistory.js",
    "researchWmtReconciledHistory.js",
    "cat_avgo_net_income_dispatch.py",
    "wmt_reconciled_dispatch.py",
    "alpha_disposition.json",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _drop_elapsed(payload: object) -> object:
    if isinstance(payload, dict):
        return {key: _drop_elapsed(value) for key, value in payload.items() if key != "elapsed_ms"}
    if isinstance(payload, list):
        return [_drop_elapsed(item) for item in payload]
    return payload


def _copy_fixture_compact() -> Path:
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


def test_serving_and_release_pins_untouched() -> None:
    assert _sha256(SERVING_ROOT / "preview_app.py") == SERVING_APP_SHA
    assert _sha256(SERVING_ROOT / "RELEASE_REPORT.md") == SERVING_REPORT_SHA
    for name in UNCHANGED_PINS:
        assert _sha256(PREVIEW_ROOT / name) == _sha256(SERVING_ROOT / name)
    app_src = (PREVIEW_ROOT / "preview_app.py").read_text(encoding="utf-8")
    research_gets = [
        line.strip()
        for line in app_src.splitlines()
        if '@app.get("/api/research-desk/' in line
    ]
    assert len(research_gets) == 20
    assert "BoundedStudyMemo" in app_src
    assert "preview-driver-summary" in app_src
    assert "VerifiedPayloadCache" not in app_src
    assert "tenant_router" not in app_src
    assert "threading.local" not in app_src
    assert "_PREVIEW_DRIVER_SUMMARY_FULL" not in app_src
    assert "import threading" not in app_src


def test_invalid_and_full_requests_unchanged() -> None:
    cases = (
        "/api/research-desk/driver-studies?frequency=hourly&view=summary",
        "/api/research-desk/driver-studies?frequency=daily&as_of=not-a-date&view=summary",
        "/api/research-desk/driver-studies?frequency=daily&view=nope",
        "/api/research-desk/driver-studies?frequency=daily&view=full",
        "/api/research-desk/driver-studies?frequency=weekly&view=full",
    )
    for url in cases:
        status, body = test_preview.asgi_json("GET", url)
        original = research_driver_studies(
            frequency=url.split("frequency=")[1].split("&")[0],
            as_of=(
                url.split("as_of=")[1].split("&")[0] if "as_of=" in url else None
            ),
            view=url.split("view=")[1],
        )
        assert status == 200
        assert body["ok"] is original.ok
        assert body.get("error") == original.error
        if original.ok:
            assert _drop_elapsed(body["data"]) == _drop_elapsed(original.data)


def test_daily_weekly_summary_equality_and_headers() -> None:
    reset_study_memos()
    test_preview.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO.clear()
    for frequency in ("daily", "weekly"):
        url = f"/api/research-desk/driver-studies?frequency={frequency}&view=summary"
        response = test_preview.asgi_request("GET", url)
        body = json.loads(str(response["text"]))
        original = research_driver_studies(frequency=frequency, as_of=None, view="summary")
        assert response["status"] == 200
        assert response["headers"]["cache-control"] == "no-store"
        assert response["headers"]["x-content-type-options"] == "nosniff"
        assert body["ok"] is True
        assert original.ok is True
        assert _drop_elapsed(body["data"]) == _drop_elapsed(original.data)
        assert body["data"]["delivery"]["view"] == "summary"
        assert body["data"]["status"] == "ok"


def test_twenty_route_allowlist_status_and_headers() -> None:
    rows = []
    for url in ROUTES:
        response = test_preview.asgi_request("GET", url)
        body = json.loads(str(response["text"]))
        assert response["status"] == 200
        assert body.get("ok") is True
        assert response["headers"]["cache-control"] == "no-store"
        rows.append(
            {
                "url": url,
                "status": response["status"],
                "ok": body.get("ok"),
                "payload_status": (body.get("data") or {}).get("status")
                if isinstance(body.get("data"), dict)
                else None,
            }
        )
    denied = test_preview.asgi_request("GET", "/api/research-desk/portfolio")
    assert denied["status"] == 404
    out = PREVIEW_ROOT / "out" / "asgi_twenty_routes.json"
    out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    assert len(rows) == 20


def test_summary_warm_timing_beats_uncached_delivery() -> None:
    reset_study_memos()
    test_preview.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO.clear()
    url = "/api/research-desk/driver-studies?frequency=daily&view=summary"
    t0 = time.perf_counter()
    first = test_preview.asgi_json("GET", url)
    first_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    second = test_preview.asgi_json("GET", url)
    second_ms = (time.perf_counter() - t1) * 1000.0
    t2 = time.perf_counter()
    uncached = deliver_driver_study_payload(
        build_driver_study_payload(frequency="daily", as_of=None, skill_dir=test_preview.preview_app.SKILL_DIR),
        view="summary",
    )
    uncached_ms = (time.perf_counter() - t2) * 1000.0
    assert first[0] == 200 and second[0] == 200
    assert _drop_elapsed(first[1]["data"]) == _drop_elapsed(second[1]["data"])
    assert _drop_elapsed(second[1]["data"]) == _drop_elapsed(uncached)
    receipt = {
        "first_ms": round(first_ms, 3),
        "warm_ms": round(second_ms, 3),
        "uncached_memo_plus_compact_ms": round(uncached_ms, 3),
        "live_8182_called": False,
        "live_8183_called": False,
    }
    (PREVIEW_ROOT / "out" / "driver_summary_timing.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    assert second_ms < uncached_ms
    assert second_ms < 250.0


def test_fixture_identity_missing_tamper_midbuild_and_eviction() -> None:
    fixture = _copy_fixture_compact()
    scope = {"compact_dir": str(fixture)}
    memo = test_preview.preview_app._PREVIEW_DRIVER_SUMMARY_MEMO
    memo.clear()
    original_build = test_preview.preview_app.build_driver_study_payload

    def cacheable_full(**kwargs):
        cutoff = kwargs.get("as_of")
        spy = _fixture_bar("SPY") if (FIXTURE_ROOT / "eod_extra" / "SPY.parquet").is_file() or (FIXTURE_ROOT / "eod" / "SPY.parquet").is_file() else None
        marker = _sha256(spy) if spy is not None else "missing"
        return {
            "ok": True,
            "status": "ok",
            "reason": None,
            "as_of": str(cutoff),
            "frequency": kwargs.get("frequency"),
            "source_marker": marker,
            "exposures": [],
            "compute": {"bound_hit": False},
            "load_gaps": [],
            "promotion": False,
        }

    test_preview.preview_app.build_driver_study_payload = cacheable_full
    try:
        first = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        second = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        assert first["status"] == "ok"
        assert _drop_elapsed(first) == _drop_elapsed(second)

        bar = _fixture_bar("SPY")
        original_bytes = bar.read_bytes()
        bar.write_bytes(original_bytes + b"\x00")
        tampered = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        assert tampered["status"] == "ok"
        assert tampered.get("source_marker") != first.get("source_marker")
        bar.write_bytes(original_bytes)

        present_identity = test_preview.preview_app.compact_source_identity(
            str(fixture), driver_source_tickers()
        )
        missing_path = _fixture_bar("XLE")
        missing_bytes = missing_path.read_bytes()
        missing_path.unlink()
        missing_identity = test_preview.preview_app.compact_source_identity(
            str(fixture), driver_source_tickers()
        )
        missing = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        assert missing["status"] == "ok"
        assert present_identity != missing_identity
        missing_path.write_bytes(missing_bytes)

        calls = {"n": 0}

        def midbuild(**kwargs):
            calls["n"] += 1
            path = _fixture_bar("CVX")
            path.write_bytes(path.read_bytes() + b"\x01")
            return cacheable_full(**kwargs)

        memo.clear()
        test_preview.preview_app.build_driver_study_payload = midbuild
        changed = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        assert changed.get("reason") == "source_identity_changed_during_compute"
        assert changed.get("status") == "unknown"
        assert len(memo._entries) == 0
        _fixture_bar("CVX").write_bytes(
            (COMPACT_ROOT / "eod" / "CVX.parquet").read_bytes()
        )

        test_preview.preview_app.build_driver_study_payload = cacheable_full
        memo.clear()
        keys_before = []
        for day in range(1, 10):
            cutoff = f"2026-12-{day:02d}"
            test_preview.preview_app.build_preview_driver_summary(
                frequency="daily", as_of=cutoff, data_scope=scope
            )
            keys_before.append(cutoff)
        assert len(memo._entries) == 8
        stored_cutoffs = {key[2] for key in memo._entries}
        assert "2026-12-01" not in stored_cutoffs
        assert "2026-12-09" in stored_cutoffs

        memo.clear()
        started = threading.Event()
        release = threading.Event()
        compute_count = {"n": 0}

        def slow_build(**kwargs):
            compute_count["n"] += 1
            started.set()
            release.wait(2.0)
            return cacheable_full(**kwargs)

        test_preview.preview_app.build_driver_study_payload = slow_build
        results: list[dict] = []

        def worker() -> None:
            results.append(
                test_preview.preview_app.build_preview_driver_summary(
                    frequency="weekly", as_of=AS_OF, data_scope=scope
                )
            )

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        assert started.wait(2.0)
        release.set()
        for thread in threads:
            thread.join(3.0)
        assert compute_count["n"] == 1
        assert len(results) == 2
        assert _drop_elapsed(results[0]) == _drop_elapsed(results[1])

        original_identity = test_preview.preview_app.compact_source_identity
        test_preview.preview_app.compact_source_identity = lambda *_args, **_kwargs: None
        unavailable = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        test_preview.preview_app.compact_source_identity = original_identity
        assert unavailable.get("reason") == "source_identity_unavailable"
        assert unavailable.get("status") == "unknown"

        memo.clear()
        test_preview.preview_app.build_driver_study_payload = lambda **kwargs: {
            "ok": False,
            "status": "unknown",
            "reason": "cold_compute_budget",
            "exposures": [],
            "compute": {"bound_hit": True},
        }
        invalid = test_preview.preview_app.build_preview_driver_summary(
            frequency="daily", as_of=AS_OF, data_scope=scope
        )
        assert invalid.get("status") != "ok" or invalid.get("reason") == "cold_compute_budget"
        assert len(memo._entries) == 0
    finally:
        test_preview.preview_app.build_driver_study_payload = original_build
        memo.clear()
        reset_study_memos()


def test_no_retained_full_payload_or_threadlocal_state() -> None:
    app = test_preview.preview_app
    app_src = (PREVIEW_ROOT / "preview_app.py").read_text(encoding="utf-8")
    assert "threading" not in app_src
    assert "threading.local" not in app_src
    assert "_PREVIEW_DRIVER_SUMMARY_FULL" not in app_src
    assert "full_cacheable = False" in app_src
    assert "nonlocal full_cacheable" in app_src
    assert "full_cacheable = _driver_payload_cacheable(full)" in app_src
    assert "lambda compact: full_cacheable" in app_src
    assert not hasattr(app, "_PREVIEW_DRIVER_SUMMARY_FULL")
    module_values = [
        value
        for name, value in vars(app).items()
        if not name.startswith("__")
    ]
    for value in module_values:
        if isinstance(value, dict) and value.get("exposures") and "delivery" not in value:
            raise AssertionError("preview module retained a full driver payload")

    reset_study_memos()
    app._PREVIEW_DRIVER_SUMMARY_MEMO.clear()
    status, body = test_preview.asgi_json(
        "GET", "/api/research-desk/driver-studies?frequency=daily&view=summary"
    )
    assert status == 200
    assert body["ok"] is True
    full = build_driver_study_payload(
        frequency="daily", as_of=None, skill_dir=app.SKILL_DIR
    )
    full_bytes = len(json.dumps(full, default=str).encode("utf-8"))
    compact_bytes = len(json.dumps(body["data"], default=str).encode("utf-8"))
    assert full_bytes > 1_000_000
    assert compact_bytes < full_bytes
    assert app._PREVIEW_DRIVER_SUMMARY_MEMO._entries
    for stored in app._PREVIEW_DRIVER_SUMMARY_MEMO._entries.values():
        stored_bytes = len(json.dumps(stored, default=str).encode("utf-8"))
        assert stored.get("delivery", {}).get("view") == "summary"
        assert stored_bytes < full_bytes
        assert stored_bytes < 1_000_000
        assert "source_marker" not in stored or stored.get("delivery")
    assert not hasattr(app, "_PREVIEW_DRIVER_SUMMARY_FULL")
    app._PREVIEW_DRIVER_SUMMARY_MEMO.clear()
    reset_study_memos()
