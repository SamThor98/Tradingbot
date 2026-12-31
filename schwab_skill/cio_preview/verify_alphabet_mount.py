"""Thirty-four parent route parity plus Alphabet mount checks. Direct ASGI."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from driver_coverage_gaps import WANTED_MISSING
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_operator_final_20261230")
PARENT_OUT = PARENT / "out" / "financing_eight"
NAV = Path(r"D:/TradingBot_cio_calendar_driver_nav_final_20261230")
COMBINED = Path(r"D:/TradingBot_cio_financing_combined_20261230")
BACKEND = Path(r"D:/TradingBot_cio_financing_semicap_20261230")
LEDGER = Path(
    r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json"
)
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
OUT = ROOT / "out" / "alphabet_mount"
OUT.mkdir(parents=True, exist_ok=True)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
FINANCING = ("AAPL", "NVDA", "CVX") + SEMICAP
ASOF = "2026-12-29"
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


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drop(payload: object, keys: frozenset[str]) -> object:
    if isinstance(payload, dict):
        return {
            key: drop(value, keys) for key, value in payload.items() if key not in keys
        }
    if isinstance(payload, list):
        return [drop(item, keys) for item in payload]
    return payload


def save(name: str, value: object) -> None:
    (OUT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    if sha(PARENT / "RELEASE_REPORT.md") != (
        "5078e89bdba3f052e72a5a756b59c63dcf8063b951df60b2f466f2f509523544"
    ):
        raise SystemExit("parent report changed")
    if sha(PARENT / "SOURCE_MANIFEST.json") != (
        "1109c25422a4fbd96f638ccdd6ba8cf32797d30e57f232ccd2162d4bcdbfde3e"
    ):
        raise SystemExit("parent manifest changed")
    assert sha(NAV / "RELEASE_REPORT.md") == (
        "edd5e1a59c40f2dd44162820260c6cf98d8abc7dfde72de1e52f35c1527220b1"
    )
    assert sha(COMBINED / "RELEASE_REPORT.md") == (
        "c08b642caa31bb373a8c991c98e2aba551255089aad3aa18e3197b54bfd02e2c"
    )
    assert sha(BACKEND / "RELEASE_REPORT.md") == (
        "5769f82775b496b20883d9ed92a22c36cb17e7a4614415682ba3af029d9c32a1"
    )
    assert sha(LEDGER) == (
        "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    )
    assert sha(EDGE) == (
        "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    )
    assert sha(GATE) == (
        "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    )
    assert sha(ROOT / "company_financing.py") == sha(PARENT / "company_financing.py")
    assert sha(ROOT / "researchCompanyFinancing.js") == sha(
        PARENT / "researchCompanyFinancing.js"
    )
    text = (ROOT / "preview_app.py").read_text(encoding="utf-8")
    assert "/api/research-desk/alphabet-issuer-operating-history" in text
    assert "/api/research-desk/company-financing" in text
    assert "alphabet_supplement.py" not in text
    assert "fetch_issuer_sources" not in text

    live = {}
    mismatches = []
    compared = 0
    nav_out = NAV / "out" / "calendar_driver_nav_final"
    for url in ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        save(stem + ".json", body)
        live[url] = body
        compared += 1
        parent = json.loads((nav_out / f"{stem}.json").read_text(encoding="utf-8"))
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)
        parent_final = PARENT_OUT / f"{stem}.json"
        if parent_final.is_file():
            sealed = json.loads(parent_final.read_text(encoding="utf-8"))
            if drop(body, VOLATILE) != drop(sealed, VOLATILE):
                mismatches.append(f"operator_final:{url}")

    coverage = live["/api/research-desk/source-coverage"]["data"]
    assert coverage["counts"]["stale"] == 5
    assert coverage["counts"]["partial"] == 9
    assert coverage["counts"]["ok"] == 2
    prospective = live["/api/research-desk/prospective-readiness-audit"]["data"]
    assert prospective["n_consensus_snapshots"] == 136
    assert prospective["n_receipt_verified_snapshots"] == 80
    assert prospective["n_provisional_snapshots"] == 56
    drivers = live["/api/research-desk/driver-studies?frequency=daily&view=summary"][
        "data"
    ]
    assert drivers["driver_gaps"]["allowlist_present"] == 22
    assert drivers["driver_gaps"]["allowlist_requested"] == 28
    assert drivers["driver_gaps"]["missing_ids"] == list(WANTED_MISSING)

    cal_status, cal_body = tp.asgi_json("GET", "/api/research-desk/earnings-calendar")
    assert cal_status == 200 and cal_body["ok"] is True
    calendar = cal_body["data"]
    save("earnings-calendar.json", cal_body)
    compared += 1
    parent_cal = json.loads(
        (nav_out / "earnings-calendar.json").read_text(encoding="utf-8")
    )
    if drop(cal_body, VOLATILE) != drop(parent_cal, VOLATILE):
        mismatches.append("/api/research-desk/earnings-calendar")
    sealed_cal = json.loads(
        (PARENT_OUT / "earnings-calendar.json").read_text(encoding="utf-8")
    )
    if drop(cal_body, VOLATILE) != drop(sealed_cal, VOLATILE):
        mismatches.append("operator_final:/api/research-desk/earnings-calendar")
    assert calendar["counts"]["upcoming_unique"] == 80

    for name in SEMICAP:
        url = (
            "/api/research-desk/candidate-company-operating-history"
            f"?ticker={name}&as_of={ASOF}"
        )
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads(
            (ROOT / "out" / "combined_asgi" / f"{name}.json").read_text(
                encoding="utf-8"
            )
        )
        assert body["data"] == ref["data"]
        compared += 1

    financing = {}
    for ticker in FINANCING:
        url = f"/api/research-desk/company-financing?ticker={ticker}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        save(f"company-financing-{ticker}.json", body)
        parent = json.loads(
            (PARENT / "out" / f"company-financing-{ticker}.json").read_text(
                encoding="utf-8"
            )
        )
        compared += 1
        if drop(body, VOLATILE) != drop(parent, VOLATILE):
            mismatches.append(url)
        financing[ticker] = body["data"]["rows"][0]

    assert financing["AAPL"]["net_debt_usd"] == 43806000000.0

    MEMO.clear()
    parent149 = {
        row["ticker"]: row
        for row in json.loads(
            (ROOT / "out" / "company_cache_timings.json").read_text(encoding="utf-8")
        )["rows"]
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
            json.dumps(
                drop(warm, frozenset({"elapsed_ms"})),
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        memo_ok = memo_ok and digest == parent149[name]["canonical_sha256"]

    goog_status, goog = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-operating-history?ticker=GOOG&as_of={ASOF}",
    )
    googl_status, googl = tp.asgi_json(
        "GET",
        f"/api/research-desk/alphabet-issuer-financing?ticker=GOOGL&as_of={ASOF}",
    )
    assert goog_status == 200 and googl_status == 200
    assert goog["data"]["identity"]["share_class"] == "Class C"
    assert googl["data"]["identity"]["share_class"] == "Class A"
    assert goog["data"]["receipt_count"] == 78
    save("alphabet-issuer-GOOG.json", goog)
    save("alphabet-issuer-GOOGL.json", googl)

    googl_hist_status, googl_hist = tp.asgi_json(
        "GET",
        "/api/research-desk/candidate-company-operating-history"
        f"?ticker=GOOGL&as_of={ASOF}",
    )
    assert googl_hist_status == 200 and googl_hist["ok"] is True
    parent_googl = json.loads(
        (OUT / "parent-googl-candidate.json").read_text(encoding="utf-8")
    )
    if drop(googl_hist, VOLATILE) != drop(parent_googl, VOLATILE):
        mismatches.append("googl-partial-route")
    save("googl-partial-candidate.json", googl_hist)

    result = {
        "endpoints_compared": compared,
        "route_mismatches": mismatches,
        "calendar_counts": calendar["counts"],
        "memo_ok": memo_ok,
        "live_ports_called": False,
        "alphabet_receipts": goog["data"]["receipt_count"],
        "ledger": sha(LEDGER),
    }
    save("verify.json", result)
    if compared != 34:
        raise SystemExit(f"expected 34 routes, got {compared}")
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    if not memo_ok:
        raise SystemExit("memo pin mismatch")
    print("PASS alphabet mount", compared, "endpoints")


if __name__ == "__main__":
    main()
