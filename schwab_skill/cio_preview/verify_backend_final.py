"""Backend-final calendar HOLD verification. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
COMBINED = Path(r"D:/TradingBot_cio_earnings_calendar_combined_20261230")
COUNT = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
OUT = ROOT / "out" / "backend_final"
OUT.mkdir(parents=True, exist_ok=True)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
ASOF = "2026-12-29"
VOLATILE = frozenset(
    {"elapsed_ms", "elapsed_sec", "audited_at", "checked_at", "last_check", "session_clock_now_et"}
)
UNCHANGED = [
    "index.html",
    "preview.css",
    "preview.js",
    "preview_app.py",
    "operatorBrief.js",
    "researchOperatorNavigation.js",
    "researchSourceCoverage.js",
    "researchEarningsCalendar.js",
    "researchEarningsCalendar.css",
    "prospective_count_integrity.py",
    "earnings_calendar_route.py",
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
    assert sha(COMBINED / "RELEASE_REPORT.md") == "8431d8a0667abda048dfb16d333c700b97c382e225005b08daf70e3471d1e20c"
    assert sha(COMBINED / "SOURCE_MANIFEST.json") == "634e42f5f78892983da90e9280969257d981b65406ab662925996113063a9bdd"
    assert sha(COUNT / "RELEASE_REPORT.md") == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert sha(COUNT / "SOURCE_MANIFEST.json") == "ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38"
    assert sha(LEDGER) == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert sha(EDGE) == "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    assert sha(GATE) == "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    unchanged = {}
    for name in UNCHANGED:
        same = sha(ROOT / name) == sha(COMBINED / name)
        unchanged[name] = same
        assert same, name
    assert sha(ROOT / "earnings_calendar.py") != sha(COMBINED / "earnings_calendar.py")
    text = (ROOT / "earnings_calendar.py").read_text(encoding="utf-8")
    assert "KNOWN_CUTOFF" not in text
    assert '"epsActual" in payload' in text
    assert "VERIFIED_SOURCE" in text
    assert "naive_now_rejected" in text
    assert 'record_type="eligible_event"' in text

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
        parent = json.loads((COMBINED / "out" / "calendar_merge" / f"{stem}.json").read_text(encoding="utf-8"))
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

    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    calendar = cal_body["data"]
    save("earnings-calendar.json", cal_body)
    compared += 1
    parent_cal = json.loads((COMBINED / "out" / "calendar_merge" / "earnings-calendar.json").read_text(encoding="utf-8"))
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
    ):
        assert tp.asgi_request("GET", path)["status"] == 200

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
    print("PASS backend final", compared, "endpoints")


if __name__ == "__main__":
    main()
