"""Combined clock + count integrity merge verification. Direct ASGI only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import test_preview as tp
from company_recompute_memo import MEMO
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
CLOCK = Path(r"D:/TradingBot_cio_source_session_clock_final_20261230")
LABEL = Path(r"D:/TradingBot_cio_source_clock_label_final_20261230")
COUNT = Path(r"D:/TradingBot_cio_prospective_count_integrity_final_20261230")
COMBINED = Path(r"D:/TradingBot_cio_evidence_clock_combined_20261230")
MOBILE = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230")
LEDGER = Path(r"D:/TradingBot/schwab_skill/research/out/prospective/evidence_ledger.json")
EDGE = Path(r"D:/TradingBot/schwab_skill/signal_edge_ledger.json")
GATE = Path(r"D:/TradingBot/schwab_skill/phase1_progress_signal_gate.json")
REPO_ROUTE = Path(r"D:/TradingBot/schwab_skill/webapp/routes/research_desk.py")
OUT = ROOT / "out" / "combined_merge"
OUT.mkdir(parents=True, exist_ok=True)
SEMICAP = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
ASOF = "2026-12-29"
VOLATILE = frozenset(
    {"elapsed_ms", "elapsed_sec", "audited_at", "checked_at", "last_check", "session_clock_now_et"}
)
COUNT_FIELDS = frozenset(
    {
        "n_legacy_snapshots",
        "n_provisional_snapshots",
        "n_verified_snapshots",
        "n_receipt_verified_snapshots",
        "n_consensus_snapshots",
        "n_malformed_snapshots",
        "legacy_unverified",
        "evidence_snapshots",
        "snapshot_count",
        "evidence_ledger_sha256",
    }
)
COVERAGE_FIELDS = frozenset(
    {
        "expected_latest_completed_session",
        "calendar_verified",
        "calendar_version",
        "calendar_signature",
        "coverage_reason",
        "qualification_reason",
        "original_reason",
        "session_clock",
    }
)

INHERITED_UNCHANGED_FROM_CLOCK = [
    "index.html",
    "preview.css",
    "preview.js",
    "researchOperatorNavigation.js",
    "researchOperatorNavigation.css",
    "operatorBrief.css",
    "operatorBriefContract.js",
    "company_recompute_memo.py",
    "semicap_history_route.py",
    "nyse_session_clock.py",
    "research_source_coverage_session.py",
    "official_nyse_calendar_2026_2027.json",
    "guards.py",
    "launch_preview.py",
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
    pins = {
        "clock_report": sha(CLOCK / "RELEASE_REPORT.md"),
        "clock_manifest": sha(CLOCK / "SOURCE_MANIFEST.json"),
        "count_report": sha(COUNT / "RELEASE_REPORT.md"),
        "count_manifest": sha(COUNT / "SOURCE_MANIFEST.json"),
        "label_report": sha(LABEL / "RELEASE_REPORT.md"),
        "label_manifest": sha(LABEL / "SOURCE_MANIFEST.json"),
        "combined_report": sha(COMBINED / "RELEASE_REPORT.md"),
        "combined_manifest": sha(COMBINED / "SOURCE_MANIFEST.json"),
        "mobile_report": sha(MOBILE / "RELEASE_REPORT.md"),
        "css": sha(ROOT / "preview.css"),
        "calendar": sha(ROOT / "official_nyse_calendar_2026_2027.json"),
        "adapter": sha(ROOT / "prospective_count_integrity.py"),
        "cards": sha(ROOT / "researchEvidenceAuditCards.js"),
        "ledger": sha(LEDGER),
        "edge": sha(EDGE),
        "gate": sha(GATE),
    }
    assert pins["clock_report"] == "5f627e36e95368df241123b5c87efab65de2d2b5bcff58a0853203f4906dd3c0"
    assert pins["clock_manifest"] == "f03e7cfe473ba88b00bb368c3a74e151ace74ad574f6bfef7dbc5e8cdf46492a"
    assert pins["count_report"] == "49fdbd1f1a6afa3e77539d57e558662974f2cc022ff3f8693536f0b84a51cd94"
    assert pins["count_manifest"] == "42745af636ab30272f6ade3d6c11b124fa9e9d931bbe2bba5c40bb67dd0a08ff"
    assert pins["label_report"] == "eb8b1d84eb34487588d11b48fd2a80ca45778954d6d7beb17aea918a9efa42a9"
    assert pins["label_manifest"] == "db70697d778873fb39271d39c475d291c990f32fe7f06f2d7b759ec5a95bac86"
    assert pins["combined_report"] == "f500c6ba922b8ebaa5d5cc6f6c91653d32fc3bbaeb007513f0fbe0e3ad4d8d3e"
    assert pins["combined_manifest"] == "b48f8f8a0f51c0e3127cc06d2ce6c35b780a897796aaf67b34d4e543979ea493"
    assert pins["mobile_report"] == "f4790e3fa9101771edff55f98d59ca1cfaf85a5668514c4dcac7c8c7b4bfb636"
    assert pins["css"] == "27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f"
    assert (ROOT / "preview.css").stat().st_size == 26137
    assert pins["calendar"] == "7c274411714d4e448908d3200e4d0ccf429eb27946003166accf4f96bbebe9de"
    assert sha(COUNT / "prospective_count_integrity.py") == "d486cf032496f5f74db8c5e3a6d0e0965056f93ef3019ab56da32c8b6505ceee"
    assert pins["adapter"] != "d486cf032496f5f74db8c5e3a6d0e0965056f93ef3019ab56da32c8b6505ceee"
    assert pins["cards"] == "7ca382a39f7e91bdfc15fbfb56dbdbca218252043073d0e62b8701ede4088e48"
    assert sha(ROOT / "researchSourceCoverage.js") == "b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad"
    assert sha(ROOT / "preview_app.py") == sha(COMBINED / "preview_app.py")
    assert sha(ROOT / "operatorBrief.js") == sha(COMBINED / "operatorBrief.js")
    assert sha(ROOT / "preview_app.py") == "75f33357c4a4d2120bad87615cbfb65bf7c79388ee5fc2e503ebd8dd67014de9"
    assert sha(ROOT / "operatorBrief.js") == "6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5"
    assert pins["ledger"] == "79169a8356043047cf41ec8bf787ab783754bb5cacdee68d3fdcaba9c0ef0780"
    assert pins["edge"] == "3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be"
    assert pins["gate"] == "9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f"
    assert sha(CLOCK / "preview_app.py") == "1d02176a38ae47cb026b75c5d9159b3a65d1be5305d45449671c91635e6385d4"
    assert sha(COUNT / "preview_app.py") == "83c22b9f0463027a65698035ce220213eab03de20fcfd5ad3c8e9b1d7a873488"
    assert sha(CLOCK / "operatorBrief.js") == "490068c9993830e8d3fe7396eccc705c3a80a91575e81ae81047673bfd46fe33"
    assert sha(COUNT / "operatorBrief.js") == "78fe60b45459b3cdffbd2cc656956d4605c647721854db84311eee0b2c6c0b5d"
    assert sha(MOBILE / "preview_app.py") == "f071ed962910b74962a5c23d3993ed56da047f08a903f6e1ddfdcf37092bc596"
    assert 'cleaned["n_legacy_snapshots"] = cleaned.get("n_consensus_snapshots")' in REPO_ROUTE.read_text(encoding="utf-8")

    inherited = {}
    for name in INHERITED_UNCHANGED_FROM_CLOCK:
        inherited[name] = {
            "clock": sha(CLOCK / name),
            "combined": sha(ROOT / name),
            "bytes": (ROOT / name).stat().st_size,
            "identical": sha(CLOCK / name) == sha(ROOT / name),
        }
        assert inherited[name]["identical"], name

    skip_top = {"out", ".pytest_cache", ".ruff_cache", "__pycache__"}
    clock_files = []
    for path in CLOCK.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(CLOCK)
        if rel.parts[0] in skip_top:
            continue
        clock_files.append(rel)
    pin_rows = []
    overlay_changed = {
        Path("preview_app.py"),
        Path("operatorBrief.js"),
        Path("RELEASE_REPORT.md"),
        Path("RELEASE_REPORT.md.sha256"),
        Path("SOURCE_MANIFEST.json"),
        Path("SOURCE_MANIFEST.json.sha256"),
        Path("PARENT_CONFLICT_MAP.md"),
        Path("PARENT_CONFLICT_MAP.md.sha256"),
        Path("researchSourceCoverage.js"),
    }
    identical_inherited = 0
    for rel in clock_files:
        combined = ROOT / rel
        if not combined.exists():
            continue
        same = sha(CLOCK / rel) == sha(combined)
        pin_rows.append({"file": str(rel).replace("\\", "/"), "identical": same})
        if same:
            identical_inherited += 1
        elif rel not in overlay_changed and rel.name not in {
            "preview_app.py",
            "operatorBrief.js",
            "RELEASE_REPORT.md",
            "RELEASE_REPORT.md.sha256",
            "SOURCE_MANIFEST.json",
            "SOURCE_MANIFEST.json.sha256",
            "PARENT_CONFLICT_MAP.md",
            "researchSourceCoverage.js",
        }:
            raise SystemExit(f"unexpected inherited change {rel}")
    overlays = {
        "researchSourceCoverage.js": sha(ROOT / "researchSourceCoverage.js") == sha(LABEL / "researchSourceCoverage.js"),
        "researchEvidenceAuditCards.js": sha(ROOT / "researchEvidenceAuditCards.js") == sha(COUNT / "researchEvidenceAuditCards.js"),
        "preview_app.py": sha(ROOT / "preview_app.py") == sha(COMBINED / "preview_app.py"),
        "operatorBrief.js": sha(ROOT / "operatorBrief.js") == sha(COMBINED / "operatorBrief.js"),
    }
    assert all(overlays.values())
    adapter_text = (ROOT / "prospective_count_integrity.py").read_text(encoding="utf-8")
    pending_text = (COUNT / "prospective_count_integrity.py").read_text(encoding="utf-8")
    assert 'if _receipt_fields_present(row) and not snapshot_receipt_verified(row):' in adapter_text
    hold_at = adapter_text.find("if _receipt_fields_present(row) and not snapshot_receipt_verified(row):")
    legacy_at = adapter_text.find("if _explicit_legacy(row):")
    assert 0 <= hold_at < legacy_at
    assert pending_text.find("if _explicit_legacy(row):") < pending_text.find("if _receipt_fields_present(row):")

    brief = (ROOT / "operatorBrief.js").read_text(encoding="utf-8")
    assert "Expected completed session" in brief
    assert "provisional unverified" in brief
    assert "legacy_aliased_to_total" in brief
    app_text = (ROOT / "preview_app.py").read_text(encoding="utf-8")
    assert "cached_session_source_coverage" in app_text
    assert "correct_preview_prospective_response" in app_text
    assert "researchEvidenceAuditCards.js\": PREVIEW_ROOT" in app_text.replace(" ", "") or 'PREVIEW_ROOT\n    / "researchEvidenceAuditCards.js"' in app_text

    live = {}
    for url in ROUTES:
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True, url
        stem = url.split("?")[0].split("/")[-1]
        save(stem + ".json", body)
        live[url] = body

    coverage = live["/api/research-desk/source-coverage"]["data"]
    assert coverage["counts"]["stale"] == 5
    assert coverage["counts"]["partial"] == 9
    assert coverage["counts"]["ok"] == 2
    assert coverage["expected_latest_completed_session"] == "2026-12-29"
    assert coverage["promotion"] is False

    prospective = live["/api/research-desk/prospective-readiness-audit"]["data"]
    assert prospective["n_consensus_snapshots"] == 136
    assert prospective["n_receipt_verified_snapshots"] == 80
    assert prospective["n_verified_snapshots"] == 80
    assert prospective["n_provisional_snapshots"] == 56
    assert prospective["n_legacy_snapshots"] == 0
    assert prospective["n_malformed_snapshots"] == 0
    assert prospective["n_events"] == 0
    assert prospective["status"] == "UNMEASURED"
    assert prospective["promotion"] is False
    assert prospective["qualification"] is False
    assert prospective["evidence_ledger_sha256"] == pins["ledger"]

    clock_coverage = json.loads((CLOCK / "out" / "session_clock_ui" / "source-coverage.json").read_text(encoding="utf-8"))
    count_prospective = json.loads((COUNT / "out" / "prospective_count_integrity" / "prospective-readiness-audit.json").read_text(encoding="utf-8"))
    coverage_equal = drop(live["/api/research-desk/source-coverage"], VOLATILE) == drop(clock_coverage, VOLATILE)
    live_counts = {
        key: prospective[key]
        for key in (
            "n_consensus_snapshots",
            "n_receipt_verified_snapshots",
            "n_provisional_snapshots",
            "n_legacy_snapshots",
            "n_malformed_snapshots",
            "n_events",
            "status",
            "promotion",
            "qualification",
            "evidence_ledger_sha256",
        )
    }
    parent_counts = {key: count_prospective["data"][key] for key in live_counts}
    prospective_equal = live_counts == parent_counts

    parent_routes = json.loads((CLOCK / "out" / "parent_candidate_routes.json").read_text(encoding="utf-8"))
    drop_keys = VOLATILE | COUNT_FIELDS | COVERAGE_FIELDS
    mismatches = []
    compared = 0
    for url in ROUTES:
        compared += 1
        if url == "/api/research-desk/source-coverage":
            continue
        left = drop(live[url], drop_keys)
        right = drop(parent_routes[url]["body"], drop_keys)
        if left != right:
            mismatches.append(url)
    histories = []
    for name in SEMICAP:
        url = f"/api/research-desk/candidate-company-operating-history?ticker={name}&as_of={ASOF}"
        status, body = tp.asgi_json("GET", url)
        assert status == 200 and body["ok"] is True
        ref = json.loads((ROOT / "out" / "combined_asgi" / f"{name}.json").read_text(encoding="utf-8"))
        assert body["data"] == ref["data"]
        save(name + ".json", body)
        histories.append({"ticker": name, "exact": True, "status": body["data"]["status"]})
        compared += 1

    MEMO.clear()
    memo_rows = []
    parent149 = {row["ticker"]: row for row in json.loads((ROOT / "out" / "company_cache_timings.json").read_text(encoding="utf-8"))["rows"]}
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
        assert drop(first, VOLATILE) == drop(warm, VOLATILE)
        digest = hashlib.sha256(json.dumps(drop(warm, frozenset({"elapsed_ms"})), sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        memo_rows.append(
            {
                "ticker": name,
                "warm_hit": True,
                "canonical_sha256": digest,
                "report149": parent149[name]["canonical_sha256"],
                "exact_report149": digest == parent149[name]["canonical_sha256"],
            }
        )
        save(name + "_warm.json", warm)

    js_cards = tp.asgi_request("GET", "/static/modules/researchEvidenceAuditCards.js")
    js_sources = tp.asgi_request("GET", "/static/modules/researchSourceCoverage.js")
    assert js_cards["status"] == 200 and "Provisional unverified snapshots" in str(js_cards["text"])
    assert js_sources["status"] == 200 and "expected completed session" in str(js_sources["text"])

    result = {
        "pins": pins,
        "inherited_identical": identical_inherited,
        "inherited_compared": len(pin_rows),
        "overlays": overlays,
        "coverage_equal_clock_live_dump": coverage_equal,
        "prospective_equal_count_dump": prospective_equal,
        "endpoints_compared": compared,
        "route_mismatches_after_exclusions": mismatches,
        "histories": histories,
        "memos": memo_rows,
        "coverage_counts": coverage["counts"],
        "prospective": {
            "n_consensus_snapshots": prospective["n_consensus_snapshots"],
            "n_receipt_verified_snapshots": prospective["n_receipt_verified_snapshots"],
            "n_provisional_snapshots": prospective["n_provisional_snapshots"],
            "n_legacy_snapshots": prospective["n_legacy_snapshots"],
            "n_events": prospective["n_events"],
            "status": prospective["status"],
            "promotion": prospective["promotion"],
        },
        "live_ports_called": False,
    }
    save("verify.json", result)
    if mismatches:
        raise SystemExit(f"route mismatches {mismatches}")
    if not coverage_equal:
        raise SystemExit("source coverage drifted from clock live dump")
    if not prospective_equal:
        raise SystemExit("prospective payload drifted from count dump")
    if not all(row["exact_report149"] for row in memo_rows):
        raise SystemExit(f"memo pin mismatch {memo_rows}")
    print("PASS combined merge", compared, "endpoints", identical_inherited, "inherited identical")


if __name__ == "__main__":
    main()
