"""Nav-final verification. Direct ASGI only. preview.js is the runtime delta."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from driver_coverage_gaps import WANTED_MISSING
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_calendar_driver_final_20261230")
COUNT = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
OUT = ROOT / "out" / "calendar_driver_nav_final"
OUT.mkdir(parents=True, exist_ok=True)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
ASOF = "2026-12-29"
VOLATILE = frozenset(
    {"elapsed_ms", "elapsed_sec", "audited_at", "checked_at", "last_check", "session_clock_now_et"}
)
UNCHANGED = [
    "index.html",
    "preview.css",
    "preview_app.py",
    "operatorBrief.js",
    "researchOperatorNavigation.js",
    "researchSourceCoverage.js",
    "researchEarningsCalendar.js",
    "researchEarningsCalendar.css",
    "driverStudies.js",
    "driver_coverage_gaps.py",
    "earnings_calendar.py",
    "earnings_calendar_route.py",
    "prospective_count_integrity.py",
    "test_earnings_calendar.py",
]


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
    assert sha(PARENT / "RELEASE_REPORT.md") == "b8ca2aec98094e6f3e236403760a18a056b01055da9c90b0f374adab1f1b647d"
    assert sha(PARENT / "SOURCE_MANIFEST.json") == "599664f995572b2c87350d9038f0acd97977931499045399c3390bd3eee5d622"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert sha(COUNT / "SOURCE_MANIFEST.json") == "ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert sha(EDGE) == "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    assert sha(GATE) == "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    unchanged = {}
    for name in UNCHANGED:
        same = sha(ROOT / name) == sha(PARENT / name)
        unchanged[name] = same
        assert same, name
    assert sha(ROOT / "preview.js") != sha(PARENT / "preview.js")
    text = (ROOT / "preview.js").read_text(encoding="utf-8")
    assert "if (!_operatorNavApplyingUrl) _operatorNavUrlRejection = \"\";" in text
    assert "syncOperatorNavUrl();" in text
    listener = text.split('window.addEventListener("research_tab_change"', 1)[1][:500]
    assert "syncOperatorNavUrl();" in listener
    assert "_operatorNavApplyingUrl" in listener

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
        parent = json.loads((PARENT / "out" / "calendar_driver_final" / f"{stem}.json").read_text(encoding="utf-8"))
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)

    coverage = live["/api/research-desk/source-coverage"]["data"]
    assert coverage["counts"]["stale"] == 5
    assert coverage["counts"]["partial"] == 9
    assert coverage["counts"]["ok"] == 2
    prospective = live["/api/research-desk/prospective-readiness-audit"]["data"]
    assert prospective["n_consensus_snapshots"] == 136
    assert prospective["n_receipt_verified_snapshots"] == 80
    assert prospective["n_provisional_snapshots"] == 56
    drivers = live["/api/research-desk/driver-studies?frequency=daily&view=summary"]["data"]
    assert drivers["driver_gaps"]["allowlist_present"] == 22
    assert drivers["driver_gaps"]["allowlist_requested"] == 28
    assert drivers["driver_gaps"]["missing_ids"] == list(WANTED_MISSING)

    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    calendar = cal_body["data"]
    save("earnings-calendar.json", cal_body)
    compared += 1
    parent_cal = json.loads((PARENT / "out" / "calendar_driver_final" / "earnings-calendar.json").read_text(encoding="utf-8"))
    if drop(cal_body, VOLATILE) != drop(parent_cal, VOLATILE):
        mismatches.append("/api/research-desk/earnings-calendar")
    assert calendar["counts"]["upcoming_unique"] == 80
    assert calendar["counts"]["receipt_verified"] == 80
    assert calendar["counts"]["total_snapshots"] == 136
    assert calendar["counts"]["provisional"] == 56
    assert calendar["counts"]["events"] == 0
    assert len(calendar["rows"]) == 80
    preview = tp.asgi_request("GET", "/preview.js")
    assert preview["status"] == 200
    assert b"syncOperatorNavUrl();" in preview["body"]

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
        "unchanged_runtime": unchanged,
        "endpoints_compared": compared,
        "route_mismatches": mismatches,
        "calendar_counts": calendar["counts"],
        "memo_ok": memo_ok,
        "live_ports_called": False,
        "ledger": sha(LEDGER),
    }
    save("verify.json", result)
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    if not memo_ok:
        raise SystemExit("memo pin mismatch")
    print("PASS calendar driver nav final", compared, "endpoints")


if __name__ == "__main__":
    main()
