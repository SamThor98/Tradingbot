"""Same-fiscal-quarter YoY operating-income bridge from pinned company-history ASGI dumps.

AAPL and NVDA are independently measured. CVX stays Unknown. GOOG/GOOGL remain
on the Alphabet route. Read-only. No annual or YTD substitution. No net-income
substitution. Not a causal, predictive, valuation, or alpha claim.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Any

from alphabet_issuer_static import (
    CUTOFF,
    MAX_READ_BYTES,
    bounded_read,
    is_reparse,
    path_chain_plain,
)
from profit_bridge import (
    ROUNDING,
    _bn,
    _int_usd,
    _margin_bp,
    _pct,
    _rational,
    _signed_bn,
    digest_pairs,
)

SCHEMA_ID = "research_company_profit_bridge_v1"
PREVIEW_ROOT = Path(__file__).resolve().parent
ASGI_ROOT = PREVIEW_ROOT / "out" / "acceptance_asgi"
ALLOWLIST_ROOT = ASGI_ROOT
MEASURED_TICKERS = ("AAPL", "NVDA")
UNKNOWN_TICKERS = ("CVX",)
REVIEWED_TICKERS = MEASURED_TICKERS + UNKNOWN_TICKERS
SOURCE_PINS = {
    "AAPL": {
        "relpath": "out/acceptance_asgi/company-operating-history__ticker=AAPL&as_of=2026-12-29.json",
        "sha256": "e2d13ec144d92662f1337894b4e211d3d813a4a59b18ad139164a9f75452ec7f",
        "bytes": 171400,
        "receipt_count": 60,
        "cik": "0000320193",
        "entity_name": "Apple Inc.",
        "revenue_concept": "RevenueFromContractWithCustomerExcludingAssessedTax",
        "operating_income_concept": "OperatingIncomeLoss",
    },
    "NVDA": {
        "relpath": "out/acceptance_asgi/company-operating-history__ticker=NVDA&as_of=2026-12-29.json",
        "sha256": "4674f96a767daf0da092a6a2be3f09df4962cbeec3f7f1ff9c2de3ff1ddfe21e",
        "bytes": 172887,
        "receipt_count": 71,
        "cik": "0001045810",
        "entity_name": "NVIDIA CORP",
        "revenue_concept": "Revenues",
        "operating_income_concept": "OperatingIncomeLoss",
    },
    "CVX": {
        "relpath": "out/acceptance_asgi/company-operating-history__ticker=CVX&as_of=2026-12-29.json",
        "sha256": "38dfc550e9c6d221d0a58e88cb6271ab46a2cf64d07c13c439c07f9eb179e275",
        "bytes": 113583,
        "receipt_count": 45,
        "cik": "0000093410",
        "entity_name": "Chevron Corp",
        "revenue_concept": None,
        "operating_income_concept": None,
    },
}
REPORT93 = {
    "source_id": "sec_companyfacts_zip",
    "report_end_source": "sec_submissions_reportDate",
    "filed_cutoff": CUTOFF,
    "forms": ["10-K", "10-Q"],
    "taxonomy": "us-gaap",
    "cik_map_sha256": "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953",
    "cik_map_bytes": 246697,
}
QUARTER_DAYS = 91
IDENTITY_FORMULA = "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)"
LABEL = "Company same-quarter YoY operating-income bridge"
ALLOWLIST_NAMES = frozenset(Path(pin["relpath"]).name for pin in SOURCE_PINS.values())


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def closed_payload(
    *,
    ticker: str | None,
    as_of: str | None,
    status: str,
    reason: str,
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "ticker": ticker or "",
        "as_of": as_of,
        "authorized": False,
        "promotion": False,
        "qualification": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "pairs": [],
        "payload_digest": None,
        "abspath_omitted": True,
        "label": LABEL,
        "net_income_substituted": False,
    }


def _inclusive_days(start: str, end: str) -> int | None:
    try:
        return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    except ValueError:
        return None


def canonical_allowlisted(name: str) -> Path | None:
    if name not in ALLOWLIST_NAMES:
        return None
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    root = ALLOWLIST_ROOT
    candidate = root / name
    if not path_chain_plain(root) or not path_chain_plain(candidate):
        return None
    try:
        resolved_root = root.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if resolved.parent != resolved_root:
        return None
    if not resolved.is_file() or is_reparse(resolved):
        return None
    return resolved


def load_pinned_source(ticker: str) -> dict[str, Any] | None:
    pin = SOURCE_PINS.get(ticker)
    if pin is None:
        return None
    name = Path(str(pin["relpath"])).name
    expected_relpath = f"out/acceptance_asgi/{name}"
    if str(pin["relpath"]).replace("\\", "/") != expected_relpath:
        return None
    expected_bytes = int(pin["bytes"])
    if expected_bytes <= 0 or expected_bytes > MAX_READ_BYTES:
        return None
    path = canonical_allowlisted(name)
    if path is None:
        return None
    raw = bounded_read(path, expected_bytes)
    if raw is None or sha256_bytes(raw) != pin["sha256"]:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("ok") is not True:
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    return data


def _source_ok(data: dict[str, Any], ticker: str) -> bool:
    pin = SOURCE_PINS[ticker]
    identity = data.get("identity")
    provenance = data.get("provenance")
    receipts = data.get("receipts")
    quarters = data.get("quarters")
    if data.get("schema_id") != "research_company_operating_history_v1":
        return False
    if data.get("ticker") != ticker or data.get("as_of") != CUTOFF:
        return False
    if not isinstance(identity, dict) or identity.get("cik") != pin["cik"]:
        return False
    if identity.get("ticker") != ticker or identity.get("entity_name") != pin["entity_name"]:
        return False
    if not isinstance(provenance, dict):
        return False
    if provenance.get("source_id") != REPORT93["source_id"]:
        return False
    if provenance.get("filed_cutoff") != CUTOFF:
        return False
    if provenance.get("report_end_source") != REPORT93["report_end_source"]:
        return False
    cik_map = provenance.get("cik_map")
    if not isinstance(cik_map, dict):
        return False
    if cik_map.get("sha256") != REPORT93["cik_map_sha256"] or cik_map.get("bytes") != REPORT93["cik_map_bytes"]:
        return False
    if not isinstance(receipts, list) or len(receipts) != pin["receipt_count"]:
        return False
    return isinstance(quarters, list) and len(quarters) == 12


def _metric_concept(metric: dict[str, Any]) -> str:
    concept = str(metric.get("concept") or "").strip()
    if concept:
        return concept
    provenance = metric.get("provenance")
    if isinstance(provenance, dict):
        return str(provenance.get("tag") or "").strip()
    return ""


def _original_index(quarters: list[dict[str, Any]]) -> dict[tuple[str, str], int]:
    indexed: dict[tuple[str, str], int] = {}
    for row in quarters:
        for key in ("revenue", "operating_income"):
            metric = row.get(key)
            if not isinstance(metric, dict) or metric.get("derived") is True:
                continue
            provenance = metric.get("provenance")
            raw = _int_usd(metric.get("raw"))
            if not isinstance(provenance, dict) or raw is None:
                continue
            accn = str(provenance.get("accn") or "").strip()
            tag = str(provenance.get("tag") or "").strip()
            if accn and tag:
                indexed[(accn, tag)] = raw
    return indexed


def _component_rows(provenance: dict[str, Any], originals: dict[tuple[str, str], int]) -> list[dict[str, Any]] | None:
    accessions = provenance.get("component_accessions")
    tags = provenance.get("component_tags")
    filed = provenance.get("component_filed")
    accepted = provenance.get("component_accepted_at")
    if not all(isinstance(item, list) for item in (accessions, tags, filed, accepted)):
        return None
    if not (len(accessions) == len(tags) == len(filed) == len(accepted) and accessions):
        return None
    rows: list[dict[str, Any]] = []
    for accn, tag, filed_at, accepted_at in zip(accessions, tags, filed, accepted, strict=True):
        accession = str(accn or "").strip()
        concept = str(tag or "").strip()
        filed_text = str(filed_at or "").strip()
        accepted_text = str(accepted_at or "").strip()
        if not accession or not concept or not filed_text or not accepted_text:
            return None
        rows.append(
            {
                "accession": accession,
                "accepted_at": accepted_text,
                "filed": filed_text,
                "concept": concept,
                "unit": "USD",
                "value": originals.get((accession, concept)),
            }
        )
    return rows


def _receipt_group(metric: dict[str, Any], originals: dict[tuple[str, str], int]) -> list[dict[str, Any]] | None:
    provenance = metric.get("provenance")
    raw = _int_usd(metric.get("raw"))
    if not isinstance(provenance, dict) or raw is None:
        return None
    accession = str(provenance.get("accn") or "").strip()
    accepted_at = str(provenance.get("accepted_at") or "").strip()
    filed = str(provenance.get("filed") or "").strip()
    concept = str(provenance.get("tag") or metric.get("concept") or "").strip()
    form = provenance.get("form")
    if not accession or not accepted_at or not filed or not concept:
        return None
    if provenance.get("unit") != "USD" and metric.get("unit") != "USD":
        return None
    derived = bool(metric.get("derived"))
    components: list[dict[str, Any]] = []
    if derived:
        built = _component_rows(provenance, originals)
        if built is None:
            return None
        components = built
        if not _direct_or_derived_value_ok(metric, raw):
            return None
    elif provenance.get("original") is not True:
        return None
    return [
        {
            "accession": accession,
            "accepted_at": accepted_at,
            "filed": filed,
            "concept": concept,
            "unit": "USD",
            "value": raw,
            "form": form,
            "derived": derived,
            "derivation": metric.get("derivation"),
            "source": provenance.get("source"),
            "start": provenance.get("start") or metric.get("start"),
            "end": provenance.get("end") or metric.get("end"),
            "rounding_residual_raw": provenance.get("rounding_residual_raw"),
            "alternate_raw": provenance.get("alternate_raw"),
            "components": components,
        }
    ]


def _direct_or_derived_value_ok(metric: dict[str, Any], raw: int) -> bool:
    provenance = metric.get("provenance")
    if not isinstance(provenance, dict):
        return False
    return metric.get("status") == "measured" and _int_usd(metric.get("raw")) == raw


def _quarter_ok(
    row: dict[str, Any],
    *,
    revenue_concept: str,
    oi_concept: str,
) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    start = str(row.get("start") or "")
    end = str(row.get("end") or "")
    days = _inclusive_days(start, end)
    if days != QUARTER_DAYS:
        return None
    revenue = row.get("revenue")
    operating = row.get("operating_income")
    if not isinstance(revenue, dict) or not isinstance(operating, dict):
        return None
    if revenue.get("status") != "measured" or operating.get("status") != "measured":
        return None
    r_raw = _int_usd(revenue.get("raw"))
    oi_raw = _int_usd(operating.get("raw"))
    if r_raw is None or oi_raw is None or r_raw <= 0:
        return None
    if _metric_concept(revenue) != revenue_concept:
        return None
    if _metric_concept(operating) != oi_concept:
        return None
    fiscal_year = row.get("fiscal_year")
    fiscal_period = str(row.get("fiscal_period") or "")
    if not isinstance(fiscal_year, int) or fiscal_period not in {"Q1", "Q2", "Q3", "Q4"}:
        return None
    return {
        "fiscal_year": fiscal_year,
        "fiscal_period": fiscal_period,
        "label": f"FY{fiscal_year}{fiscal_period}",
        "start": start,
        "end": end,
        "days": days,
        "revenue_usd": r_raw,
        "operating_income_usd": oi_raw,
        "revenue_metric": revenue,
        "operating_income_metric": operating,
        "revenue_derived": bool(revenue.get("derived")),
        "operating_income_derived": bool(operating.get("derived")),
    }


def _pair_row(
    current: dict[str, Any],
    prior: dict[str, Any],
    originals: dict[tuple[str, str], int],
) -> dict[str, Any] | None:
    r1 = current["revenue_usd"]
    r0 = prior["revenue_usd"]
    oi1 = current["operating_income_usd"]
    oi0 = prior["operating_income_usd"]
    if r1 <= 0 or r0 <= 0:
        return None
    m0 = Fraction(oi0, r0)
    m1 = Fraction(oi1, r1)
    delta_oi = oi1 - oi0
    revenue_effect = Fraction(r1 - r0) * m0
    margin_effect = Fraction(r1) * (m1 - m0)
    if revenue_effect + margin_effect != Fraction(delta_oi):
        return None
    current_revenue = _receipt_group(current["revenue_metric"], originals)
    current_oi = _receipt_group(current["operating_income_metric"], originals)
    prior_revenue = _receipt_group(prior["revenue_metric"], originals)
    prior_oi = _receipt_group(prior["operating_income_metric"], originals)
    if current_revenue is None or current_oi is None or prior_revenue is None or prior_oi is None:
        return None
    yoy_revenue = _pct(r1 - r0, r0)
    yoy_oi = _pct(oi1 - oi0, oi0) if oi0 != 0 else None
    return {
        "fiscal_period": current["label"],
        "prior_fiscal_period": prior["label"],
        "current_period_end": current["end"],
        "prior_period_end": prior["end"],
        "current_start": current["start"],
        "prior_start": prior["start"],
        "current_days": current["days"],
        "prior_days": prior["days"],
        "cutoff": CUTOFF,
        "revenue_current_usd": r1,
        "revenue_prior_usd": r0,
        "operating_income_current_usd": oi1,
        "operating_income_prior_usd": oi0,
        "margin_prior": _rational(m0),
        "margin_current": _rational(m1),
        "delta_operating_income_usd": delta_oi,
        "revenue_effect_usd": _rational(revenue_effect),
        "margin_effect_usd": _rational(margin_effect),
        "identity": "delta_oi = (R1-R0)*m0 + R1*(m1-m0); m=OI/R",
        "yoy_revenue_pct": yoy_revenue,
        "yoy_operating_income_pct": yoy_oi,
        "margin_change_bp": _margin_bp(m1, m0),
        "display": {
            "delta_operating_income_usd_bn": _signed_bn(_bn(delta_oi, 3)),
            "revenue_effect_usd_bn": _signed_bn(_bn(revenue_effect, 5)),
            "margin_effect_usd_bn": _signed_bn(_bn(margin_effect, 5)),
            "yoy_revenue_pct": None if yoy_revenue is None else _signed_bn(yoy_revenue),
            "yoy_operating_income_pct": None if yoy_oi is None else _signed_bn(yoy_oi),
            "margin_change_bp": _signed_bn(_margin_bp(m1, m0)),
        },
        "current_revenue_derived": current["revenue_derived"],
        "current_operating_income_derived": current["operating_income_derived"],
        "prior_revenue_derived": prior["revenue_derived"],
        "prior_operating_income_derived": prior["operating_income_derived"],
        "receipts": {
            "current_revenue": current_revenue,
            "current_operating_income": current_oi,
            "prior_revenue": prior_revenue,
            "prior_operating_income": prior_oi,
        },
    }


def _unknown_quarters(data: dict[str, Any]) -> list[dict[str, Any]] | None:
    rows: list[dict[str, Any]] = []
    revenue_conflicts = 0
    oi_unavailable = 0
    for row in data["quarters"]:
        if not isinstance(row, dict):
            return None
        revenue = row.get("revenue") if isinstance(row.get("revenue"), dict) else {}
        operating = row.get("operating_income") if isinstance(row.get("operating_income"), dict) else {}
        revenue_reason = str(revenue.get("reason") or "")
        oi_reason = str(operating.get("reason") or "")
        if revenue.get("status") != "conflict" or revenue_reason != "alias_same_period_conflict":
            return None
        if operating.get("status") != "unmeasured":
            return None
        if oi_reason not in {"original_quarterly_fact_unavailable", "q4_derivation_unavailable"}:
            return None
        if revenue.get("raw") is not None or operating.get("raw") is not None:
            return None
        revenue_conflicts += 1
        oi_unavailable += 1
        rows.append(
            {
                "fiscal_period": f"FY{row.get('fiscal_year')}{row.get('fiscal_period')}",
                "start": row.get("start"),
                "end": row.get("end"),
                "revenue_status": "conflict",
                "revenue_reason": revenue_reason,
                "operating_income_status": "unmeasured",
                "operating_income_reason": oi_reason,
            }
        )
    if revenue_conflicts != 12 or oi_unavailable != 12:
        return None
    return rows


def _base_ok(ticker: str, data: dict[str, Any]) -> dict[str, Any]:
    pin = SOURCE_PINS[ticker]
    identity = data["identity"]
    provenance = data["provenance"]
    return {
        "schema_id": SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "ticker": ticker,
        "as_of": CUTOFF,
        "authorized": True,
        "promotion": False,
        "qualification": False,
        "causal_claim": False,
        "predictive_claim": False,
        "alpha_claim": False,
        "read_only": True,
        "research_only": True,
        "pit_certified": False,
        "cik": pin["cik"],
        "identity": {
            "ticker": ticker,
            "cik": pin["cik"],
            "entity_name": identity["entity_name"],
        },
        "source_pins": {
            "asgi": {"sha256": pin["sha256"], "bytes": pin["bytes"], "receipt_count": pin["receipt_count"]},
            "report93": {
                "source_id": provenance["source_id"],
                "filed_cutoff": provenance["filed_cutoff"],
                "companyfacts_sha256": provenance["companyfacts"]["sha256"],
                "companyfacts_bytes": provenance["companyfacts"]["bytes"],
                "submissions_sha256": provenance["submissions"]["sha256"],
                "submissions_bytes": provenance["submissions"]["bytes"],
                "cik_map_sha256": provenance["cik_map"]["sha256"],
                "cik_map_bytes": provenance["cik_map"]["bytes"],
            },
        },
        "rounding": ROUNDING,
        "identity_formula": IDENTITY_FORMULA,
        "net_income_substituted": False,
        "abspath_omitted": True,
        "label": LABEL,
    }


def assemble_company_profit_bridge(ticker: str, as_of: str | None = None) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    symbol = str(ticker or "").strip().upper()
    if symbol not in REVIEWED_TICKERS:
        return closed_payload(ticker=None, as_of=cutoff, status="invalid", reason="ticker_not_reviewed")
    if cutoff != CUTOFF:
        return closed_payload(ticker=symbol, as_of=cutoff, status="invalid", reason="cutoff_mismatch")
    data = load_pinned_source(symbol)
    if data is None or not _source_ok(data, symbol):
        return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
    pin = SOURCE_PINS[symbol]
    if symbol in UNKNOWN_TICKERS:
        unknown_rows = _unknown_quarters(data)
        if unknown_rows is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        payload = _base_ok(symbol, data)
        payload.update(
            {
                "status": "unknown",
                "reason": "alias_same_period_conflict",
                "measured_quarters": 0,
                "pair_count": 0,
                "pairs": [],
                "payload_digest": None,
                "unknown_quarters": unknown_rows,
                "caveats": [
                    "CVX revenue aliases conflict in the same period.",
                    "CVX operating income original quarterly facts are unavailable.",
                    "Q4 operating income derivation is unavailable.",
                    "Unknown stays Unknown. Net income is not substituted.",
                    "Arithmetic identity only. Not causal, predictive, valuation, or alpha.",
                ],
            }
        )
        return payload
    originals = _original_index(data["quarters"])
    indexed: dict[tuple[int, str], dict[str, Any]] = {}
    for row in data["quarters"]:
        quarter = _quarter_ok(
            row,
            revenue_concept=str(pin["revenue_concept"]),
            oi_concept=str(pin["operating_income_concept"]),
        )
        if quarter is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        key = (quarter["fiscal_year"], quarter["fiscal_period"])
        if key in indexed:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        indexed[key] = quarter
    pairs: list[dict[str, Any]] = []
    for row in data["quarters"][:8]:
        current = indexed.get((row["fiscal_year"], row["fiscal_period"]))
        prior = indexed.get((row["fiscal_year"] - 1, row["fiscal_period"]))
        if current is None or prior is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        pair = _pair_row(current, prior, originals)
        if pair is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        pairs.append(pair)
    payload = _base_ok(symbol, data)
    payload.update(
        {
            "measured_quarters": 12,
            "pair_count": 8,
            "pairs": pairs,
            "payload_digest": digest_pairs(pairs),
            "unknown_quarters": [],
            "caveats": [
                "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
                "Each quarter is 91 days with positive revenue and a consistent concept.",
                "Derived Q4 values keep original component filing clocks.",
                "Arithmetic identity only. Not causal, predictive, valuation, or alpha.",
            ],
        }
    )
    return payload
