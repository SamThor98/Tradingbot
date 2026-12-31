"""Same-fiscal-quarter YoY operating-income bridge from pinned Alphabet issuer static files.

GOOG Class C and GOOGL Class A share issuer financials. They are not two
independent entities. Read-only. No annual or YTD substitution. Unknown stays
Unknown. Not a causal, predictive, valuation, or alpha claim.
"""

from __future__ import annotations

import hashlib
import json
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
from typing import Any

from alphabet_issuer_static import (
    CANDIDATE_PINS,
    CIK,
    CUTOFF,
    EXPECTED_ENDS,
    IDENTITY,
    ISSUER_PIN,
    candidate_schema_ok,
    issuer_closure_ok,
    load_pinned,
)

SCHEMA_ID = "research_alphabet_profit_bridge_v1"
PAIR_ORDER = (
    ("2026Q3", "2026-09-30", "2025-09-30"),
    ("2026Q2", "2026-06-30", "2025-06-30"),
    ("2026Q1", "2026-03-31", "2025-03-31"),
    ("2025Q4", "2025-12-31", "2024-12-31"),
    ("2025Q3", "2025-09-30", "2024-09-30"),
    ("2025Q2", "2025-06-30", "2024-06-30"),
    ("2025Q1", "2025-03-31", "2024-03-31"),
    ("2024Q4", "2024-12-31", "2023-12-31"),
)
ROUNDING = {
    "delta_oi_usd_bn": "half_even_3dp",
    "effect_usd_bn": "half_even_5dp",
    "yoy_pct": "half_even_3dp",
    "margin_bp": "half_even_2dp",
}
Q4_UNAUDITED_END = "2025-12-31"
Q4_REVENUE = 113828000000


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
        "issuer_financials_shared": True,
        "pairs": [],
        "payload_digest": None,
        "abspath_omitted": True,
        "label": "Alphabet same-quarter YoY operating-income bridge",
    }


def _int_usd(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _receipt_ok(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    if not str(item.get("accession") or "").strip():
        return False
    if not str(item.get("accepted_at") or "").strip():
        return False
    if not str(item.get("filed") or "").strip():
        return False
    if not str(item.get("concept") or "").strip():
        return False
    if item.get("unit") != "USD":
        return False
    return _int_usd(item.get("value")) is not None


def _receipt_set(row: dict[str, Any], key: str) -> list[dict[str, Any]] | None:
    receipts = row.get("receipts")
    if not isinstance(receipts, dict):
        return None
    items = receipts.get(key)
    if not isinstance(items, list) or not items:
        return None
    cleaned: list[dict[str, Any]] = []
    for item in items:
        if not _receipt_ok(item):
            return None
        cleaned.append(
            {
                "accession": item["accession"],
                "accepted_at": item["accepted_at"],
                "filed": item["filed"],
                "concept": item["concept"],
                "unit": "USD",
                "value": _int_usd(item["value"]),
                "form": item.get("form"),
                "receipt_type": item.get("receipt_type"),
                "audited": item.get("audited"),
            }
        )
    return cleaned


def _direct_receipt_matches(receipts: list[dict[str, Any]], raw: int) -> bool:
    return any(item["value"] == raw for item in receipts)


def _round_half_even(value: Decimal, places: int) -> str:
    quant = Decimal(1).scaleb(-places)
    return format(value.quantize(quant, rounding=ROUND_HALF_EVEN), "f")


def _bn(value: Fraction | int, places: int) -> str:
    decimal = Decimal(value.numerator) / Decimal(value.denominator) if isinstance(value, Fraction) else Decimal(value)
    return _round_half_even(decimal / Decimal(1_000_000_000), places)


def _signed_bn(text: str) -> str:
    if text.startswith("-"):
        return text
    if Decimal(text) == 0:
        return text
    return f"+{text}"


def _pct(numer: int, denom: int) -> str | None:
    if denom == 0:
        return None
    value = (Decimal(numer) / Decimal(denom)) * Decimal(100)
    return _round_half_even(value, 3)


def _margin_bp(m1: Fraction, m0: Fraction) -> str:
    value = (Decimal(m1.numerator) / Decimal(m1.denominator) - Decimal(m0.numerator) / Decimal(m0.denominator)) * Decimal(
        10000
    )
    return _round_half_even(value, 2)


def _rational(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def _quarter_index(payload: dict[str, Any]) -> dict[str, dict[str, Any]] | None:
    rows = payload.get("rows")
    quarters = payload.get("quarters")
    if not isinstance(rows, list) or not isinstance(quarters, list):
        return None
    if len(rows) != 12 or len(quarters) != 12:
        return None
    if [row.get("period_end") for row in rows] != list(EXPECTED_ENDS):
        return None
    by_end: dict[str, dict[str, Any]] = {}
    for row, quarter in zip(rows, quarters, strict=True):
        if not isinstance(row, dict) or not isinstance(quarter, dict):
            return None
        end = str(row.get("period_end") or "")
        if end in by_end:
            return None
        if quarter.get("end") != end:
            return None
        if row.get("revenue_status") != "measured":
            return None
        revenue = _int_usd(row.get("revenue_usd"))
        operating = _int_usd(row.get("operating_income_usd"))
        if revenue is None or operating is None:
            return None
        if revenue <= 0:
            return None
        revenue_receipts = _receipt_set(row, "revenue_usd")
        oi_receipts = _receipt_set(row, "operating_income_usd")
        if revenue_receipts is None or oi_receipts is None:
            return None
        revenue_meta = quarter.get("revenue") if isinstance(quarter.get("revenue"), dict) else {}
        oi_meta = quarter.get("operating_income") if isinstance(quarter.get("operating_income"), dict) else {}
        revenue_derived = bool(revenue_meta.get("derived"))
        oi_derived = bool(oi_meta.get("derived"))
        if not revenue_derived and not _direct_receipt_matches(revenue_receipts, revenue):
            return None
        if not oi_derived and not _direct_receipt_matches(oi_receipts, operating):
            return None
        by_end[end] = {
            "period_end": end,
            "fiscal_period": row.get("fiscal_period"),
            "fiscal_year": row.get("fiscal_year"),
            "start": quarter.get("start"),
            "end": end,
            "revenue_usd": revenue,
            "operating_income_usd": operating,
            "revenue_derived": revenue_derived,
            "operating_income_derived": oi_derived,
            "revenue_receipts": revenue_receipts,
            "operating_income_receipts": oi_receipts,
        }
    return by_end


def _pair_row(label: str, current: dict[str, Any], prior: dict[str, Any]) -> dict[str, Any] | None:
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
    yoy_revenue = _pct(r1 - r0, r0)
    yoy_oi = _pct(oi1 - oi0, oi0) if oi0 != 0 else None
    unaudited = current["period_end"] == Q4_UNAUDITED_END
    if unaudited:
        first = current["revenue_receipts"][0]
        if (
            current["revenue_usd"] != Q4_REVENUE
            or first.get("receipt_type") != "issuer_8k_ex99_1_unaudited"
            or first.get("audited") is not False
        ):
            return None
    return {
        "fiscal_period": label,
        "current_period_end": current["period_end"],
        "prior_period_end": prior["period_end"],
        "current_start": current["start"],
        "prior_start": prior["start"],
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
        "unaudited_2025q4_revenue": unaudited,
        "receipts": {
            "current_revenue": current["revenue_receipts"],
            "current_operating_income": current["operating_income_receipts"],
            "prior_revenue": prior["revenue_receipts"],
            "prior_operating_income": prior["operating_income_receipts"],
        },
    }


def digest_pairs(pairs: list[dict[str, Any]]) -> str:
    canonical = []
    for row in pairs:
        canonical.append(
            {
                "fiscal_period": row["fiscal_period"],
                "current_period_end": row["current_period_end"],
                "prior_period_end": row["prior_period_end"],
                "revenue_current_usd": row["revenue_current_usd"],
                "revenue_prior_usd": row["revenue_prior_usd"],
                "operating_income_current_usd": row["operating_income_current_usd"],
                "operating_income_prior_usd": row["operating_income_prior_usd"],
                "delta_operating_income_usd": row["delta_operating_income_usd"],
                "revenue_effect_usd": row["revenue_effect_usd"],
                "margin_effect_usd": row["margin_effect_usd"],
            }
        )
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256_bytes(blob)


def assemble_profit_bridge(ticker: str, as_of: str | None = None) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    symbol = str(ticker or "").strip().upper()
    if symbol not in CANDIDATE_PINS:
        return closed_payload(ticker=None, as_of=cutoff, status="invalid", reason="ticker_not_reviewed")
    if cutoff != CUTOFF:
        return closed_payload(ticker=symbol, as_of=cutoff, status="invalid", reason="cutoff_mismatch")
    issuer = load_pinned(ISSUER_PIN)
    candidate = load_pinned(CANDIDATE_PINS[symbol])
    if issuer is None or candidate is None:
        return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
    if not issuer_closure_ok(issuer) or not candidate_schema_ok(candidate, symbol):
        return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
    if candidate.get("issuer_financials_shared") is not True:
        return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
    indexed = _quarter_index(candidate)
    if indexed is None:
        return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
    pairs: list[dict[str, Any]] = []
    for label, current_end, prior_end in PAIR_ORDER:
        current = indexed.get(current_end)
        prior = indexed.get(prior_end)
        if current is None or prior is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        row = _pair_row(label, current, prior)
        if row is None:
            return closed_payload(ticker=symbol, as_of=CUTOFF, status="unavailable", reason="unavailable")
        pairs.append(row)
    identity = IDENTITY[symbol]
    return {
        "schema_id": SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "ticker": symbol,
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
        "issuer_financials_shared": True,
        "cik": CIK,
        "identity": {
            "ticker": symbol,
            "share_class": identity["share_class"],
            "class_label": identity["class_label"],
            "cik": CIK,
            "paired_ticker": identity["paired_ticker"],
        },
        "source_pins": {
            "issuer": {"sha256": ISSUER_PIN["sha256"], "bytes": ISSUER_PIN["bytes"]},
            "candidate": {
                "sha256": CANDIDATE_PINS[symbol]["sha256"],
                "bytes": CANDIDATE_PINS[symbol]["bytes"],
            },
        },
        "measured_quarters": 12,
        "pair_count": 8,
        "rounding": ROUNDING,
        "identity_formula": "m=OI/R; delta_OI=(R1-R0)*m0+R1*(m1-m0)",
        "pairs": pairs,
        "payload_digest": digest_pairs(pairs),
        "q4_2025_revenue_unaudited": True,
        "abspath_omitted": True,
        "label": "Alphabet same-quarter YoY operating-income bridge",
        "caveats": [
            "GOOG Class C and GOOGL Class A share Alphabet issuer financials.",
            "Same fiscal quarter year-over-year only. No annual or YTD substitution.",
            "2025Q4 revenue is the direct unaudited issuer 8-K EX-99.1 print.",
            "Arithmetic identity only. Not causal, predictive, valuation, or alpha.",
        ],
    }
