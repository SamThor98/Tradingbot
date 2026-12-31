"""Calendar-driver final verification. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from driver_coverage_gaps import WANTED_MISSING, build_driver_coverage_gaps
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
BACKEND = Path(r"D:/TradingBot_cio_earnings_calendar_backend_final_20261230")
UI = Path(r"D:/TradingBot_cio_earnings_calendar_ui_final_20261230")
DRIVER = Path(r"D:/TradingBot_cio_driver_coverage_expansion_20261230")
COUNT = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
OUT = ROOT / "out" / "calendar_driver_final"
OUT.mkdir(parents=True, exist_ok=True)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
ASOF = "2026-12-29"
VOLATILE = frozenset(
    {"elapsed_ms", "elapsed_sec", "audited_at", "checked_at", "last_check", "session_clock_now_et"}
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop(payload: object, keys: frozenset[str]) -> object:
    if isinstance(payload, dict):
        return {key: drop(value, keys) for key, value in payload.items() if key not in keys}
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def save(name: str, value: object) -> None:
    (OUT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    assert sha(BACKEND / "RELEASE_REPORT.md") == "7ad004dcab10a9f991fdfa4a676579cfa24aa91fe2c5cd23017e02875bda5973"
    assert sha(BACKEND / "SOURCE_MANIFEST.json") == "4039d8c9b9c3fdfe53aa6c233bd9d8b173d754b26bc9197be53d07406cc7b550"
    assert sha(UI / "RELEASE_REPORT.md") == "c1abb60660b083925d360e412ec39cd9b2c35a4e0152b4a9a9238f470206e711"
    assert sha(UI / "SOURCE_MANIFEST.json") == "404f38d73336a6d3adb9a3046642419a2b78c9605b6ec45fbb7a4ff13f37d7af"
    assert sha(DRIVER / "RELEASE_REPORT.md") == "044e6018d7d8f4765bc401e8ae144d51a40df8aa38cb3b6667a575c7076c1fa0"
    assert sha(DRIVER / "SOURCE_MANIFEST.json") == "9146c276cd536c88097e18514f29b6bb846690ab54366f6bdd2753bf84314b7c"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert sha(COUNT / "SOURCE_MANIFEST.json") == "ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert sha(EDGE) == "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    assert sha(GATE) == "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    assert sha(ROOT / "preview.js") == sha(UI / "preview.js")
    assert sha(ROOT / "researchOperatorNavigation.js") == sha(UI / "researchOperatorNavigation.js")
    assert sha(ROOT / "index.html") == sha(BACKEND / "index.html")
    assert sha(ROOT / "researchSourceCoverage.js") == sha(BACKEND / "researchSourceCoverage.js")
    assert sha(ROOT / "prospective_count_integrity.py") == sha(BACKEND / "prospective_count_integrity.py")
    brief = (ROOT / "operatorBrief.js").read_text(encoding="utf-8")
    assert "Receipt-verified snapshots" in brief
    assert "provisional unverified" in brief
    assert 'data-ob-focus="earnings-calendar"' in brief
    calendar_js = (ROOT / "researchEarningsCalendar.js").read_text(encoding="utf-8")
    assert "Show stored dates before as-of" not in calendar_js
    driver_js = (ROOT / "driverStudies.js").read_text(encoding="utf-8")
    assert "?? 22" not in driver_js and "?? 28" not in driver_js
    assert "Latest inventory cutoff" in driver_js
    gaps = build_driver_coverage_gaps()
    assert gaps["allowlist_present"] == 22
    assert gaps["allowlist_requested"] == 28
    assert gaps["missing_ids"] == list(WANTED_MISSING)
    assert gaps["filled_from_new_source"] == 0
    for row in gaps["rows"]:
        assert all(item["status"] in {"absent", "present", "inaccessible"} for item in row["searched"])
        if row["reason"] == "wanted_etf_absent_from_authorized_local_stores":
            assert all(item["accessible"] is True and item["present"] is False for item in row["searched"])

    live = {}
    mismatches = []
    compared = 0
    for url in ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        save(stem + ".json", body)
        live[url] = body
        compared += 1
        if stem == "driver-studies":
            continue
        parent = json.loads((BACKEND / "out" / "backend_final" / f"{stem}.json").read_text(encoding="utf-8"))
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    coverage = live["/api/research-desk/source-coverage"]["data"]
    assert coverage["counts"]["stale"] == 5
    assert coverage["counts"]["partial"] == 9
    assert coverage["counts"]["ok"] == 2
    assert coverage["expected_latest_completed_session"] == "2026-12-29"

    prospective = live["/api/research-desk/prospective-readiness-audit"]["data"]
    assert prospective["n_consensus_snapshots"] == 136
    assert prospective["n_receipt_verified_snapshots"] == 80
    assert prospective["n_provisional_snapshots"] == 56
    assert prospective["n_events"] == 0

    drivers = live["/api/research-desk/driver-studies?frequency=daily&view=summary"]["data"]
    driver_gaps = drivers["driver_gaps"]
    assert driver_gaps["allowlist_present"] == 22
    assert driver_gaps["allowlist_requested"] == 28
    assert driver_gaps["missing_ids"] == list(WANTED_MISSING)
    assert driver_gaps["cutoff"] == "2026-12-29"
    assert driver_gaps["historical_pit"] is False
    assert driver_gaps["inventory_is_study_as_of"] is False
    assert driver_gaps["filled_from_new_source"] == 0
    assert drivers["driver"]["uso_present"] is False

    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    calendar = cal_body["data"]
    save("earnings-calendar.json", cal_body)
    compared += 1
    parent_cal = json.loads((BACKEND / "out" / "backend_final" / "earnings-calendar.json").read_text(encoding="utf-8"))
    if drop(cal_body, VOLATILE) != drop(parent_cal, VOLATILE):
        mismatches.append("/api/research-desk/earnings-calendar")
    assert calendar["counts"] == {
        "total_snapshots": 136,
        "receipt_verified": 80,
        "provisional": 56,
        "malformed": 0,
        "upcoming_unique": 80,
        "events": 0,
    }
    assert calendar["ledger_sha256"] == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert len(calendar["rows"]) == 80

    for path in (
        "/researchEarningsCalendar.js",
        "/researchEarningsCalendar.css",
        "/static/modules/researchSourceCoverage.js",
        "/static/modules/driverStudies.js",
    ):
        response = tp.asgi_request("GET", path)
        assert response["status"] == 200, path
    js = tp.asgi_request("GET", "/static/modules/driverStudies.js")
    assert b"driverGapMatrix" in js["body"]
    assert b"Latest inventory cutoff" in js["body"]

    for name in SEMICAP:
        url = f"/api/research-desk/candidate-company-operating-history?ticker={name}&as_of={ASOF}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads((ROOT / "out" / "combined_asgi" / f"{name}.json").read_text(encoding="utf-8"))
        assert body["data"] == ref["data"]
        compared += 1

    MEMO.clear()
    parent149 = {
        row["ticker"]: row
        for row in json.loads((ROOT / "out" / "company_cache_timings.json").read_text(encoding="utf-8"))["rows"]
    }
    memo_ok = True
    for name, stem in (
        ("CAT", "reconciled-net-income-operating-history"),
        ("WMT", "reconciled-wmt-operating-history"),
        ("AVGO", "reconciled-net-income-operating-history"),
    ):
        url = f"/api/research-desk/{stem}?ticker={name}&as_of={ASOF}"
        first_status, first = tp.asgi_json("GET", url)
        assert first_status == 200 and first["ok"] is True
        before = MEMO.hits
        warm_status, warm = tp.asgi_json("GET", url)
        assert warm_status == 200
        assert MEMO.hits == before + 1
        digest = hashlib.sha256(
            json.dumps(drop(warm, frozenset({"elapsed_ms"})), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        memo_ok = memo_ok and digest == parent149[name]["canonical_sha256"]

    result = {
        "endpoints_compared": compared,
        "route_mismatches": mismatches,
        "calendar_counts": calendar["counts"],
        "driver_coverage": {
            "present": driver_gaps["allowlist_present"],
            "requested": driver_gaps["allowlist_requested"],
            "missing_ids": driver_gaps["missing_ids"],
        },
        "memo_ok": memo_ok,
        "live_ports_called": False,
        "ledger": sha(LEDGER),
    }
    save("verify.json", result)
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    if not memo_ok:
        raise SystemExit("memo pin mismatch")
    print("PASS calendar driver final", compared, "endpoints")


if __name__ == "__main__":
    main()
