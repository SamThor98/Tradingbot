"""Earnings calendar combined verification. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
FINAL = Path(r"D:/TradingBot_cio_evidence_clock_combined_final_20261230")
LABEL = Path(r"D:/TradingBot_cio_source_clock_label_final_20261230")
DATA = Path(r"D:/TradingBot_cio_earnings_calendar_data_20261230")
UI = Path(r"D:/TradingBot_cio_earnings_calendar_ui_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
OUT = ROOT / "out" / "calendar_merge"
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
    pins = {
        "final_report": sha(FINAL / "RELEASE_REPORT.md"),
        "final_manifest": sha(FINAL / "SOURCE_MANIFEST.json"),
        "data_report": sha(DATA / "RELEASE_REPORT.md"),
        "ui_report": sha(UI / "RELEASE_REPORT.md"),
        "label_report": sha(LABEL / "RELEASE_REPORT.md"),
        "adapter": sha(ROOT / "prospective_count_integrity.py"),
        "clock_js": sha(ROOT / "researchSourceCoverage.js"),
        "css": sha(ROOT / "preview.css"),
        "ui_js": sha(ROOT / "researchEarningsCalendar.js"),
        "ui_css": sha(ROOT / "researchEarningsCalendar.css"),
        "ledger": sha(LEDGER),
        "edge": sha(EDGE),
        "gate": sha(GATE),
    }
    assert pins["final_report"] == "6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281"
    assert pins["final_manifest"] == "ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38"
    assert pins["data_report"] == "7d23ce4347889d8ae4b8be9b80cff5f372770cbb2d99043c19b871c96c2b975b"
    assert pins["ui_report"] == "0202c34bb8e4bc8e2014e318f99b4e3d3b2e1a2268cde88c7b97b565de770ec7"
    assert pins["label_report"] == "eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9"
    assert pins["adapter"] == "dfffea0eeddca98aa2d0b156c42226238988bd9e9b35fb85cc0f455b4f45ff9f"
    assert pins["clock_js"] == "b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad"
    assert pins["css"] == "27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f"
    assert pins["ui_js"] == "38041bf5c86929bf1358e11930af9b0087ef5f9efc62c3ef138bd78cdaf3c345"
    assert pins["ui_css"] == "2075a806965e44273b6cd3baf15895c1ad5e8147a0558a53bd1ec8bb55ef9dac"
    assert sha(DATA / "earnings_calendar.py") == "9fde5ff635805d357756e6e4841fac09068f7ff9bcb8f1ce242510831b5b3701"
    assert sha(ROOT / "earnings_calendar.py") != pins["data_report"]
    assert sha(ROOT / "earnings_calendar.py") != "9fde5ff635805d357756e6e4841fac09068f7ff9bcb8f1ce242510831b5b3701"
    assert pins["ledger"] == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert pins["edge"] == "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    assert pins["gate"] == "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    assert "OPERATOR_NAV_TABS" in (ROOT / "researchOperatorNavigation.js").read_text(encoding="utf-8")
    nav = (ROOT / "researchOperatorNavigation.js").read_text(encoding="utf-8")
    assert nav.count('"brief"') >= 1
    assert '"risk"' in nav
    tabs_block = nav.split("OPERATOR_NAV_TABS = Object.freeze([", 1)[1].split("]);", 1)[0]
    assert tabs_block.count('"') == 22
    adapter_text = (ROOT / "prospective_count_integrity.py").read_text(encoding="utf-8")
    hold_at = adapter_text.find("if _receipt_fields_present(row) and not snapshot_receipt_verified(row):")
    legacy_at = adapter_text.find("if _explicit_legacy(row):")
    assert 0 <= hold_at < legacy_at
    calendar_text = (ROOT / "earnings_calendar.py").read_text(encoding="utf-8")
    assert "lock <= snapshot <= recorded <= updated <= current" in calendar_text
    assert "row_revenue == revenue" in calendar_text
    assert "if key in announced:" in calendar_text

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
        parent = json.loads((FINAL / "out" / "combined_merge" / f"{stem}.json").read_text(encoding="utf-8"))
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
    assert prospective["n_legacy_snapshots"] == 0
    assert prospective["n_events"] == 0
    assert prospective["status"] == "UNMEASURED"
    assert prospective["promotion"] is False

    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    calendar = cal_body["data"]
    save("earnings-calendar.json", cal_body)
    compared += 1
    assert calendar["counts"]["total_snapshots"] == 136
    assert calendar["counts"]["receipt_verified"] == 80
    assert calendar["counts"]["provisional"] == 56
    assert calendar["counts"]["upcoming_unique"] == 80
    assert calendar["counts"]["events"] == 0
    assert calendar["counts"]["malformed"] == 0
    assert len(calendar["rows"]) == 80
    assert calendar["ledger_sha256"] == pins["ledger"]
    assert calendar["promotion"] is False
    assert all(row["receipt_verified"] is True for row in calendar["rows"])
    assert "SYNA" not in json.dumps(calendar)

    js = tp.asgi_request("GET", "/researchEarningsCalendar.js")
    css = tp.asgi_request("GET", "/researchEarningsCalendar.css")
    sources = tp.asgi_request("GET", "/static/modules/researchSourceCoverage.js")
    cards = tp.asgi_request("GET", "/static/modules/researchEvidenceAuditCards.js")
    assert js["status"] == 200 and "cio_earnings_calendar_ui_v1" in str(js["text"])
    assert css["status"] == 200
    assert sources["status"] == 200 and "expected completed session" in str(sources["text"])
    assert cards["status"] == 200 and "Provisional unverified snapshots" in str(cards["text"])

    histories = []
    for name in SEMICAP:
        url = f"/api/research-desk/candidate-company-operating-history?ticker={name}&as_of={ASOF}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads((ROOT / "out" / "combined_asgi" / f"{name}.json").read_text(encoding="utf-8"))
        assert body["data"] == ref["data"]
        save(name + ".json", body)
        histories.append({"ticker": name, "exact": True})
        compared += 1

    MEMO.clear()
    memo_rows = []
    parent149 = {
        row["ticker"]: row
        for row in json.loads((ROOT / "out" / "company_cache_timings.json").read_text(encoding="utf-8"))["rows"]
    }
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
        memo_rows.append(
            {
                "ticker": name,
                "warm_hit": True,
                "canonical_sha256": digest,
                "exact_report149": digest == parent149[name]["canonical_sha256"],
            }
        )
        save(name + "_warm.json", warm)

    result = {
        "pins": pins,
        "endpoints_compared": compared,
        "route_mismatches": mismatches,
        "histories": histories,
        "memos": memo_rows,
        "coverage_counts": coverage["counts"],
        "calendar_counts": calendar["counts"],
        "live_ports_called": False,
    }
    save("verify.json", result)
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    if not all(row["exact_report149"] for row in memo_rows):
        raise SystemExit(f"memo pin mismatch {memo_rows}")
    print("PASS calendar combined", compared, "endpoints")


if __name__ == "__main__":
    main()
