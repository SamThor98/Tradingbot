"""Assemble the sealed source-registry snapshot from mounted candidate artifacts.

No network. No new historical claims. Missing product clocks stay Unknown.
Catalog checked-at is not a registry or product retrieval clock.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out" / "source_registry.json"
CANONICAL_JS = ROOT / "sourceRegistryCanonical.js"
CUTOFF = "2026-12-29"
CATALOG_CHECKED_AT = "2026-12-30T18:52:58Z"
SCHEMA_ID = "research_source_registry_v1"
AUDIENCE = "operator"
CATALOG_PIT = "partial historical membership, not PIT certified"
PRESENT_NOTE = (
    "Present on the current deployed parent and in this candidate. "
    "This sibling is staged until root activates."
)
SOURCE_IDS = (
    "source_coverage_catalog",
    "cached_screener_leadership",
    "company_profit_bridge_AAPL",
    "company_profit_bridge_NVDA",
    "company_profit_bridge_CVX",
    "alphabet_profit_bridge",
    "fundamentals_comparison_ttm",
    "labor_macro",
    "inflation_cpi",
    "retail_sales",
    "valuation_scope",
    "cvx_reconciled_history",
    "ppi_macro",
    "annual_cash_conversion",
)


def sha256_file(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def pin(relpath: str) -> dict[str, Any]:
    digest, size = sha256_file(ROOT / relpath)
    return {"relpath": relpath.replace("\\", "/"), "sha256": digest, "bytes": size}


def unknown_clock(value: Any) -> str:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return "Unknown"


def alphabet_input_receipts() -> int:
    candidate = load_json(ROOT / "out" / "alphabet" / "candidate-GOOG.json")
    count = candidate.get("receipt_count")
    if not isinstance(count, int):
        raise SystemExit("alphabet candidate receipt_count missing")
    return count


def annual_receipts(payload: dict[str, Any]) -> int:
    receipts = 0

    def walk(value: object) -> None:
        nonlocal receipts
        if isinstance(value, dict):
            if "accn" in value and "filed" in value:
                receipts += 1
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    return receipts


def canonical_bytes(payload: dict[str, Any]) -> bytes:
    body = {key: value for key, value in payload.items() if key != "payload_digest"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def row(
    *,
    source_id: str,
    label: str,
    kind: str,
    status: str,
    coverage_label: str,
    coverage_present: int,
    coverage_denominator: int,
    unknown_label: str,
    observation_cutoff: str,
    retrieval_date: str,
    catalog_checked_at: str,
    vintage: str,
    pit_status: str,
    relpath: str,
    note: str,
) -> dict[str, Any]:
    return {
        "id": source_id,
        "label": label,
        "kind": kind,
        "status": status,
        "coverage_label": coverage_label,
        "coverage_present": coverage_present,
        "coverage_denominator": coverage_denominator,
        "unknown_label": unknown_label,
        "observation_cutoff": observation_cutoff,
        "retrieval_date": retrieval_date,
        "catalog_checked_at": catalog_checked_at,
        "vintage": vintage,
        "pit_status": pit_status,
        "pin": pin(relpath),
        "note": note,
    }


def main() -> None:
    coverage = load_json(ROOT / "out" / "company_profit_bridge" / "parent_routes" / "source-coverage.json")[
        "data"
    ]
    leadership = load_json(ROOT / "out" / "screener_leadership" / "cached-screener-leadership.json")[
        "data"
    ]
    ttm = load_json(ROOT / "out" / "fundamentals_comparison.json")
    bridges = {
        ticker: load_json(ROOT / "out" / "company_profit_bridge" / f"company-profit-bridge-{ticker}.json")[
            "data"
        ]
        for ticker in ("AAPL", "NVDA", "CVX")
    }
    alphabet = load_json(ROOT / "out" / "profit_bridge" / "alphabet-profit-bridge-GOOG.json")["data"]
    labor = load_json(ROOT / "out" / "macro_valuation" / "labor-macro.json")["data"]
    cpi = load_json(ROOT / "out" / "inflation_cpi" / "inflation-cpi.json")["data"]
    retail = load_json(ROOT / "out" / "retail_sales" / "retail-sales.json")["data"]
    valuation = load_json(ROOT / "out" / "valuation_scope.json")
    cvx_hist = load_json(ROOT / "out" / "cvx_mount" / "reconciled-cvx-operating-history.json")["data"]
    ppi = load_json(ROOT / "out" / "ppi_macro" / "ppi-macro.json")["data"]
    annual = load_json(ROOT / "out" / "annual_cash_conversion.json")

    if coverage.get("checked_at") != CATALOG_CHECKED_AT:
        raise SystemExit("catalog checked-at drifted")
    if leadership["counts"]["accepted_rows"] != 1469 or leadership["counts"]["rejected_rows"] != 28:
        raise SystemExit("leadership counts drifted")
    if leadership["counts"].get("partial_pit") is not True:
        raise SystemExit("leadership partial membership drifted")
    if bridges["AAPL"]["source_pins"]["asgi"]["receipt_count"] != 60 or bridges["AAPL"]["pair_count"] != 8:
        raise SystemExit("AAPL bridge counts drifted")
    if bridges["NVDA"]["source_pins"]["asgi"]["receipt_count"] != 71 or bridges["NVDA"]["pair_count"] != 8:
        raise SystemExit("NVDA bridge counts drifted")
    if bridges["CVX"]["source_pins"]["asgi"]["receipt_count"] != 45 or bridges["CVX"]["pair_count"] != 0:
        raise SystemExit("CVX bridge counts drifted")
    if len(bridges["CVX"].get("unknown_quarters") or []) != 12:
        raise SystemExit("CVX unknown quarters drifted")
    alphabet_receipts = alphabet_input_receipts()
    if alphabet_receipts != 78 or alphabet["pair_count"] != 8 or alphabet["measured_quarters"] != 12:
        raise SystemExit(f"alphabet counts drifted {alphabet_receipts}")
    if ttm["issuer_count"] != 3 or ttm["receipt_count"] != 135 or ttm.get("ticker_class_count") != 4:
        raise SystemExit("ttm counts drifted")
    if labor["paired_numeric_months"] != 22 or labor["observed_eligible_months"] != 23:
        raise SystemExit("labor counts drifted")
    if cpi["valid_paired_months"] != 34 or cpi["matched_periods"] != 35:
        raise SystemExit("cpi counts drifted")
    if retail["matched_months"] != 35:
        raise SystemExit("retail counts drifted")
    if len(valuation.get("cards") or []) != 2 or valuation.get("pit_certified") is not False:
        raise SystemExit("valuation counts drifted")
    if any(card["enterprise_value_estimate"]["status"] != "unknown" for card in valuation["cards"]):
        raise SystemExit("valuation EV drifted")
    if cvx_hist["quarter_count"] != 12 or cvx_hist["receipt_count"] != 75:
        raise SystemExit("cvx history counts drifted")
    if cvx_hist.get("operating_income_policy") != "unknown_no_issuer_operating_income_concept":
        raise SystemExit("cvx operating income drifted")
    ppi_months = ppi.get("months") or []
    if ppi.get("matched_months") != 35 or len(ppi_months) != 35:
        raise SystemExit("ppi matched months drifted")
    if any(not row.get("final_demand_index") or not row.get("core_index") for row in ppi_months):
        raise SystemExit("ppi series coverage drifted")
    if ppi.get("observation_period_latest") != "2026-11":
        raise SystemExit("ppi latest period drifted")
    if ppi.get("preliminary_periods") != ["2026-08", "2026-09", "2026-10", "2026-11"]:
        raise SystemExit("ppi preliminary periods drifted")
    if ppi.get("retrieval_utc") != "2026-12-30T19:52:55.719Z":
        raise SystemExit("ppi retrieval clock drifted")
    if ppi.get("bases_differ") is not True or ppi.get("computed_sa_yoy_not_published_nsa_yoy") is not True:
        raise SystemExit("ppi basis or SA/NSA drifted")
    if ppi.get("pit_certified") is not False:
        raise SystemExit("ppi PIT drifted")
    if [item.get("id") for item in ppi.get("series") or []] != ["WPSFD4", "WPSFD49116"]:
        raise SystemExit("ppi series ids drifted")
    if [item.get("base") for item in ppi.get("series") or []] != ["Nov 2009=100", "Aug 2013=100"]:
        raise SystemExit("ppi bases drifted")
    annual_count = annual_receipts(annual)
    fy_rows = sum(1 for issuer in annual.get("issuers") or [] for key in ("current", "prior") if issuer.get(key))
    if len(annual.get("issuers") or []) != 3 or fy_rows != 6 or annual_count != 24:
        raise SystemExit("annual counts drifted")
    alphabet_cmp = annual["issuers"][2]["comparison"]
    if alphabet_cmp.get("status") != "unknown" or alphabet_cmp.get("reason") != "fy_duration_mismatch":
        raise SystemExit("alphabet annual comparison drifted")

    sources = [
        row(
            source_id="source_coverage_catalog",
            label="Existing Data Sources catalog",
            kind="existing_widget_pointer",
            status=str(coverage["status"]),
            coverage_label=f"{coverage['counts']['checked']} / {coverage['counts']['sources']} checked",
            coverage_present=int(coverage["counts"]["checked"]),
            coverage_denominator=int(coverage["counts"]["sources"]),
            unknown_label=(
                f"stale {coverage['counts']['stale']} · partial {coverage['counts']['partial']} · "
                f"ok {coverage['counts']['ok']}"
            ),
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at=CATALOG_CHECKED_AT,
            vintage="latest_cache_snapshot",
            pit_status=CATALOG_PIT,
            relpath="out/company_profit_bridge/parent_routes/source-coverage.json",
            note="Pointer only. The existing 16-source coverage widget remains the catalog.",
        ),
        row(
            source_id="cached_screener_leadership",
            label="Current-cache leadership snapshot",
            kind="verified_research_product",
            status="partial",
            coverage_label="1469 accepted / 28 rejected",
            coverage_present=1469,
            coverage_denominator=1497,
            unknown_label="ret_63 unknown 2 / 1469; 252-session close-high unknown 8 / 1469",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="current_membership_snapshot",
            pit_status="partial_membership_not_pit_certified",
            relpath="out/screener_leadership/snapshot.json",
            note="Partial current membership. Not point-in-time certified.",
        ),
        row(
            source_id="company_profit_bridge_AAPL",
            label="Company profit bridge AAPL",
            kind="verified_research_product",
            status="ok",
            coverage_label="60 input receipts · 8 measured pairs",
            coverage_present=8,
            coverage_denominator=8,
            unknown_label="0 unknown quarters",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_approved_operating_history",
            pit_status="pit_certified_false",
            relpath="out/company_profit_bridge/company-profit-bridge-AAPL.json",
            note="Input receipts are not measured pairs. 60 input receipts produced 8 measured pairs.",
        ),
        row(
            source_id="company_profit_bridge_NVDA",
            label="Company profit bridge NVDA",
            kind="verified_research_product",
            status="ok",
            coverage_label="71 input receipts · 8 measured pairs",
            coverage_present=8,
            coverage_denominator=8,
            unknown_label="0 unknown quarters",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_approved_operating_history",
            pit_status="pit_certified_false",
            relpath="out/company_profit_bridge/company-profit-bridge-NVDA.json",
            note="Input receipts are not measured pairs. 71 input receipts produced 8 measured pairs.",
        ),
        row(
            source_id="company_profit_bridge_CVX",
            label="Company profit bridge CVX",
            kind="verified_research_product",
            status="unknown",
            coverage_label="45 input receipts · 0 measured pairs",
            coverage_present=0,
            coverage_denominator=12,
            unknown_label="12 unknown quarters; alias_same_period_conflict; not measured coverage",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_approved_operating_history",
            pit_status="pit_certified_false",
            relpath="out/company_profit_bridge/company-profit-bridge-CVX.json",
            note="CVX bridge stays Unknown. 45 input receipts are not measured coverage.",
        ),
        row(
            source_id="alphabet_profit_bridge",
            label="Alphabet profit bridge GOOG/GOOGL",
            kind="verified_research_product",
            status="ok",
            coverage_label="78 input receipts · 12 measured quarters · 8 pairs",
            coverage_present=8,
            coverage_denominator=8,
            unknown_label="2025Q4 revenue unaudited",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_approved_operating_history",
            pit_status="pit_certified_false",
            relpath="out/profit_bridge/alphabet-profit-bridge-GOOG.json",
            note="GOOG and GOOGL are dual share classes of the same Alphabet issuer.",
        ),
        row(
            source_id="fundamentals_comparison_ttm",
            label="TTM comparison 3 issuers / 4 share classes",
            kind="verified_research_product",
            status="ok",
            coverage_label="135 unique receipt records · 3 issuers · 4 classes",
            coverage_present=135,
            coverage_denominator=135,
            unknown_label="Alphabet YoY revenue and previous trailing-four revenue stay Unknown",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_vintage_not_certified_pit",
            pit_status="pit_certified_false",
            relpath="out/fundamentals_comparison.json",
            note="135 unique receipt records are not additive across products.",
        ),
        row(
            source_id="labor_macro",
            label="Labor descriptive source",
            kind="mounted_research_product",
            status="partial",
            coverage_label="22 / 23 paired months",
            coverage_present=22,
            coverage_denominator=23,
            unknown_label="October 2025 missing both series",
            observation_cutoff=CUTOFF,
            retrieval_date=unknown_clock(labor.get("retrieval_utc")),
            catalog_checked_at="Unknown",
            vintage="latest_vintage_not_pit",
            pit_status="latest_vintage_not_pit",
            relpath="out/macro_valuation/labor-macro.json",
            note=PRESENT_NOTE,
        ),
        row(
            source_id="inflation_cpi",
            label="CPI descriptive source",
            kind="mounted_research_product",
            status="partial",
            coverage_label="34 / 35 valid paired months",
            coverage_present=34,
            coverage_denominator=35,
            unknown_label="October 2025 source-missing",
            observation_cutoff=CUTOFF,
            retrieval_date=unknown_clock(cpi.get("retrieval_utc")),
            catalog_checked_at="Unknown",
            vintage="latest_retrieved_after_cutoff_not_pit",
            pit_status="latest_vintage_not_pit",
            relpath="out/inflation_cpi/inflation-cpi.json",
            note=PRESENT_NOTE,
        ),
        row(
            source_id="retail_sales",
            label="Retail descriptive source",
            kind="mounted_research_product",
            status="ok",
            coverage_label="35 / 35 matched months",
            coverage_present=35,
            coverage_denominator=35,
            unknown_label="December 2026 absent",
            observation_cutoff=CUTOFF,
            retrieval_date=unknown_clock(retail.get("retrieval_utc")),
            catalog_checked_at="Unknown",
            vintage="latest_retrieved_after_cutoff_not_pit",
            pit_status="latest_vintage_not_pit",
            relpath="out/retail_sales/retail-sales.json",
            note=PRESENT_NOTE,
        ),
        row(
            source_id="valuation_scope",
            label="Valuation scope AAPL/NVDA",
            kind="mounted_research_product",
            status="partial",
            coverage_label="2 illustrative cards",
            coverage_present=2,
            coverage_denominator=2,
            unknown_label="enterprise value Unknown; non-PIT",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="illustrative_non_pit",
            pit_status="pit_certified_false",
            relpath="out/valuation_scope.json",
            note=PRESENT_NOTE,
        ),
        row(
            source_id="cvx_reconciled_history",
            label="CVX reconciled operating history",
            kind="mounted_research_product",
            status="partial",
            coverage_label="12 quarters · 2 concepts · 75 receipts",
            coverage_present=75,
            coverage_denominator=75,
            unknown_label="operating income Unknown",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_vintage_not_pit",
            pit_status="pit_certified_false",
            relpath="out/cvx_mount/reconciled-cvx-operating-history.json",
            note=PRESENT_NOTE,
        ),
        row(
            source_id="ppi_macro",
            label="PPI descriptive source",
            kind="mounted_research_product",
            status="ok",
            coverage_label="35 / 35 matched months · both series",
            coverage_present=35,
            coverage_denominator=35,
            unknown_label="4 preliminary periods Aug-Nov 2026",
            observation_cutoff=CUTOFF,
            retrieval_date="2026-12-30T19:52:55.719Z",
            catalog_checked_at="Unknown",
            vintage="latest_retrieved_after_cutoff_not_pit",
            pit_status="latest_vintage_not_pit",
            relpath="out/ppi_macro/ppi-macro.json",
            note=(
                "Both series 35 / 35 through Nov 2026. Separate bases Nov 2009=100 and Aug 2013=100. "
                "SA YoY is computed, not published NSA. No PIT. Raw sanitized receipt only. "
                + PRESENT_NOTE
            ),
        ),
        row(
            source_id="annual_cash_conversion",
            label="Annual cash conversion 3 issuers",
            kind="mounted_research_product",
            status="partial",
            coverage_label="3 issuers · 6 full FY rows · 24 original receipts",
            coverage_present=6,
            coverage_denominator=6,
            unknown_label="prior Alphabet comparison Unknown; no TTM",
            observation_cutoff=CUTOFF,
            retrieval_date="Unknown",
            catalog_checked_at="Unknown",
            vintage="latest_vintage_not_pit",
            pit_status="pit_certified_false",
            relpath="out/annual_cash_conversion.json",
            note=(
                "Original full fiscal-year 10-K only. Not TTM. 24 original receipts are not additive "
                "with TTM or bridge receipts. Filing clocks: AAPL 2026-11-03T13:05:15.000Z / "
                "2025-10-31T10:01:26.000Z; NVDA 2026-02-25T21:42:19.000Z / 2025-02-26T21:48:33.000Z; "
                "Alphabet 2026-02-05T02:56:03.000Z / 2025-02-05T01:41:40.000Z. "
                + PRESENT_NOTE
            ),
        ),
    ]
    if tuple(item["id"] for item in sources) != SOURCE_IDS:
        raise SystemExit("source id order drifted")

    payload: dict[str, Any] = {
        "schema_id": SCHEMA_ID,
        "status": "partial",
        "reason": "verified_and_mounted_products_registered",
        "as_of": CUTOFF,
        "audience": AUDIENCE,
        "authorized": True,
        "promotion": False,
        "qualification": False,
        "alpha_claim": False,
        "research_only": True,
        "read_only": True,
        "network": False,
        "abspath_omitted": True,
        "observation_cutoff": CUTOFF,
        "catalog_checked_at": CATALOG_CHECKED_AT,
        "registered_rows": 14,
        "absent_rows": 0,
        "existing_catalog_sources": 16,
        "issuer_contexts": 4,
        "securities_tracked": 5,
        "measured_issuer_bridges": 3,
        "measured_bridge_securities": 4,
        "cvx_bridge_status": "unknown",
        "ttm_unique_receipts": 135,
        "ttm_receipts_additive": False,
        "annual_receipts_additive": False,
        "ppi_included": True,
        "annual_included": True,
        "present_on_deployed_parent": True,
        "staged_until_root_activates": True,
        "sources": sources,
        "caveats": [
            "Existing Data Sources catalog remains the 16-source cache widget.",
            "Catalog checked-at 2026-12-30T18:52:58Z is not a registry or product retrieval clock.",
            "Missing product retrieval clocks stay Unknown.",
            "Partial historical membership is not PIT certified.",
            "Input receipts are not measured coverage.",
            "TTM 135 unique receipt records are not additive across products.",
            "Annual 24 original receipts are not additive across products.",
            "PPI and annual products are present on the current deployed parent and in this candidate.",
            "No housing or industry source is inferred.",
            "No alpha, qualification, or promotion claim.",
        ],
    }
    payload["payload_digest"] = hashlib.sha256(canonical_bytes(payload)).hexdigest()
    encoded = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    OUT.write_text(encoded, encoding="utf-8")
    digest, size = sha256_file(OUT)
    CANONICAL_JS.write_text(
        "/** Hard-pinned source-registry canonical object. Caller trusted is ignored. */\n"
        f'export const SOURCE_REGISTRY_SHA256 = "{digest}";\n'
        f"export const SOURCE_REGISTRY_BYTES = {size};\n"
        f'export const SOURCE_REGISTRY_DIGEST = "{payload["payload_digest"]}";\n'
        "export const SOURCE_REGISTRY_CANONICAL = Object.freeze("
        + json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True)
        + ");\n",
        encoding="utf-8",
    )
    print(digest, size, payload["payload_digest"])


if __name__ == "__main__":
    main()
