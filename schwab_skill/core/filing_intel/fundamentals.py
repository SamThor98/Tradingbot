"""Latest-quarter XBRL fundamentals for the floor screen."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

CASH_TAGS = (
    "CashAndCashEquivalentsAtCarryingValue",
    "CashCashEquivalentsAndShortTermInvestments",
    "Cash",
)
STI_TAGS = (
    "ShortTermInvestments",
    "MarketableSecuritiesCurrent",
    "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
    "AvailableForSaleSecuritiesCurrent",
)
DEBT_TOTAL_TAGS = (
    "LongTermDebt",
    "LongTermDebtAndCapitalLeaseObligations",
    "DebtLongtermAndShorttermCombinedAmount",
    "DebtInstrumentCarryingAmount",
    "LongTermNotesPayable",
    "NotesPayable",
    "ConvertibleNotesPayable",
    "ConvertibleLongTermNotesPayable",
    "SecuredDebt",
    "SeniorNotes",
)
DEBT_COMPONENT_GROUPS = (
    ("LongTermDebtNoncurrent", "LongTermDebtCurrent"),
    ("ConvertibleDebtNoncurrent", "ConvertibleDebtCurrent"),
    ("ShortTermBorrowings",),
    ("DebtCurrent",),
    ("CommercialPaper",),
    ("LinesOfCreditCurrent",),
)
REVENUE_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
OCF_TAGS = (
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
)
CAPEX_TAGS = (
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
    "PaymentsToAcquireOtherPropertyPlantAndEquipment",
)
FORMS = {"10-Q", "10-K", "10-K/A", "10-Q/A"}


def load_overrides(skill_dir: Path | None = None) -> dict[str, Any]:
    root = Path(skill_dir) if skill_dir else Path(__file__).resolve().parents[2]
    path = root / "filing_intel_overrides.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _facts_ns(facts: dict[str, Any], ns: str) -> dict[str, Any]:
    return ((facts.get("facts") or {}).get(ns) or {}) if facts else {}


def _units(concept: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for unit, items in (concept.get("units") or {}).items():
        for item in items or []:
            row = dict(item)
            row["unit"] = unit
            rows.append(row)
    return rows


def _cutoff_date(cutoff: str | None) -> str | None:
    if not cutoff:
        return None
    try:
        return date.fromisoformat(str(cutoff)).isoformat()
    except ValueError:
        return ""


def _available(item: dict[str, Any], cutoff: str | None) -> bool:
    filed = str(item.get("filed") or "")
    cutoff_date = _cutoff_date(cutoff)
    if cutoff_date == "":
        return False
    # An undated fact cannot be shown to predate the cutoff.
    if cutoff_date and not ("" < filed <= cutoff_date):
        return False
    return str(item.get("form") or "") in FORMS or str(item.get("form") or "").startswith("10-")


def latest_instant(
    ns: dict[str, Any],
    tags: tuple[str, ...],
    *,
    cutoff: str | None = None,
    end: str | None = None,
    prefer_tag_order: bool = False,
) -> dict[str, Any] | None:
    best = None
    for tag in tags:
        tag_best = None
        for item in _units(ns.get(tag) or {}):
            if item.get("val") is None or not item.get("end"):
                continue
            if not _available(item, cutoff):
                continue
            if end and str(item.get("end")) != end:
                continue
            key = (str(item.get("end")), str(item.get("filed") or ""))
            if tag_best is None or key > (str(tag_best.get("end")), str(tag_best.get("filed") or "")):
                tag_best = {**item, "tag": tag}
        if tag_best is None:
            continue
        if prefer_tag_order:
            return tag_best
        key = (str(tag_best.get("end")), str(tag_best.get("filed") or ""))
        if best is None or key > (str(best.get("end")), str(best.get("filed") or "")):
            best = tag_best
    return best


def latest_shares(facts: dict[str, Any], cutoff: str | None = None) -> dict[str, Any] | None:
    dei = latest_instant(_facts_ns(facts, "dei"), ("EntityCommonStockSharesOutstanding",), cutoff=cutoff)
    if dei:
        return dei
    return latest_instant(_facts_ns(facts, "us-gaap"), ("CommonStockSharesOutstanding",), cutoff=cutoff)


def _duration_rows(ns: dict[str, Any], tags: tuple[str, ...], cutoff: str | None) -> list[dict[str, Any]]:
    rows = []
    for tag in tags:
        for item in _units(ns.get(tag) or {}):
            if item.get("val") is None or not item.get("start") or not item.get("end"):
                continue
            if not _available(item, cutoff):
                continue
            rows.append({**item, "tag": tag})
    return rows


def _span_days(item: dict[str, Any]) -> int:
    start = date.fromisoformat(str(item["start"])[:10])
    end = date.fromisoformat(str(item["end"])[:10])
    return (end - start).days


def _annual_by_end(ns: dict[str, Any], tags: tuple[str, ...], cutoff: str | None) -> dict[str, dict[str, Any]]:
    """Latest filed annual fact per period end, preferring earlier tags in ``tags``."""
    best: dict[str, dict[str, Any]] = {}
    priority = {tag: idx for idx, tag in enumerate(tags)}
    for tag in tags:
        for item in _units(ns.get(tag) or {}):
            if item.get("val") is None or not item.get("start") or not item.get("end"):
                continue
            if not _available(item, cutoff):
                continue
            if not (350 <= _span_days(item) <= 380):
                continue
            end = str(item["end"])[:10]
            row = {**item, "tag": tag, "end": end}
            prev = best.get(end)
            if prev is None:
                best[end] = row
                continue
            prev_key = (priority.get(str(prev.get("tag")), 99), str(prev.get("filed") or ""))
            new_key = (priority.get(tag, 99), str(row.get("filed") or ""))
            if new_key[0] < prev_key[0] or (new_key[0] == prev_key[0] and new_key[1] > prev_key[1]):
                best[end] = row
    return best


def annual_fcf_series(ns: dict[str, Any], cutoff: str | None = None) -> list[dict[str, Any]]:
    """Annual FCF = OCF - |capex| for matched fiscal year ends."""
    ocf = _annual_by_end(ns, OCF_TAGS, cutoff)
    capex = _annual_by_end(ns, CAPEX_TAGS, cutoff)
    series = []
    for end in sorted(set(ocf) & set(capex)):
        ocf_val = float(ocf[end]["val"])
        capex_val = float(capex[end]["val"])
        series.append(
            {
                "end": end,
                "ocf": ocf_val,
                "capex": capex_val,
                "fcf": ocf_val - abs(capex_val),
                "ocf_tag": ocf[end]["tag"],
                "capex_tag": capex[end]["tag"],
            }
        )
    return series


def through_cycle_fcf(ns: dict[str, Any], cutoff: str | None = None) -> dict[str, Any]:
    """Average of the last 5 fiscal years of annual FCF, or 3 if 5 are unavailable."""
    series = annual_fcf_series(ns, cutoff)
    if len(series) >= 5:
        window = series[-5:]
        years = 5
    elif len(series) >= 3:
        window = series[-3:]
        years = 3
    else:
        return {"value": None, "years": len(series), "ends": [row["end"] for row in series], "series": series}
    avg = sum(float(row["fcf"]) for row in window) / float(years)
    return {"value": avg, "years": years, "ends": [row["end"] for row in window], "series": window}


def ttm_flow(ns: dict[str, Any], tags: tuple[str, ...], cutoff: str | None = None) -> dict[str, Any] | None:
    rows = _duration_rows(ns, tags, cutoff)
    if not rows:
        return None
    annual = [r for r in rows if 350 <= _span_days(r) <= 380]
    ytd = [r for r in rows if 60 <= _span_days(r) <= 300]
    annual.sort(key=lambda r: (r["end"], r.get("filed") or ""))
    ytd.sort(key=lambda r: (r["end"], r.get("filed") or ""))
    if ytd:
        current = ytd[-1]
        prior = None
        cur_end = date.fromisoformat(str(current["end"])[:10])
        for row in reversed(ytd[:-1]):
            end = date.fromisoformat(str(row["end"])[:10])
            if abs((cur_end - end).days - 365) <= 20 and abs(_span_days(row) - _span_days(current)) <= 15:
                prior = row
                break
        latest_annual = annual[-1] if annual else None
        if latest_annual and prior and str(latest_annual["end"]) >= str(prior["end"]):
            value = float(latest_annual["val"]) + float(current["val"]) - float(prior["val"])
            return {
                "val": value,
                "tag": current["tag"],
                "end": current["end"],
                "filed": current.get("filed"),
                "method": "ttm",
            }
        if latest_annual and not prior:
            return {**latest_annual, "method": "annual"}
        return {**current, "method": "ytd"}
    if annual:
        return {**annual[-1], "method": "annual"}
    return None


def cash_and_sti(ns: dict[str, Any], cutoff: str | None) -> dict[str, Any]:
    cash = latest_instant(ns, CASH_TAGS, cutoff=cutoff, prefer_tag_order=True)
    if not cash:
        return {"cash_sti": None, "sti_included": None, "period_end": None, "concepts": {}}
    cash_end = str(cash["end"])
    sti_included = cash["tag"] == "CashCashEquivalentsAndShortTermInvestments"
    total = float(cash["val"])
    concepts = {"cash": cash["tag"]}
    if not sti_included:
        sti = latest_instant(ns, STI_TAGS, cutoff=cutoff, end=cash_end)
        if sti:
            total += float(sti["val"])
            sti_included = True
            concepts["sti"] = sti["tag"]
    lt = latest_instant(ns, ("MarketableSecuritiesNoncurrent", "LongTermInvestments"), cutoff=cutoff, end=cash_end)
    return {
        "cash_sti": total,
        "sti_included": sti_included,
        "period_end": cash_end,
        "long_term_investments": float(lt["val"]) if lt else None,
        "concepts": concepts,
        "cash_fact": cash,
    }


def debt_total(ns: dict[str, Any], period_end: str | None, cutoff: str | None) -> dict[str, Any]:
    if not period_end:
        return {"debt_total": None, "basis": "debt_unknown", "components": {}}
    totals = []
    components: dict[str, float] = {}
    for tag in DEBT_TOTAL_TAGS:
        fact = latest_instant(ns, (tag,), cutoff=cutoff, end=period_end)
        if fact is not None:
            totals.append((tag, float(fact["val"])))
            components[tag] = float(fact["val"])
    group_sums = []
    for group in DEBT_COMPONENT_GROUPS:
        vals = []
        complete = True
        for tag in group:
            fact = latest_instant(ns, (tag,), cutoff=cutoff, end=period_end)
            if fact is None:
                complete = False
                break
            vals.append(float(fact["val"]))
            components[tag] = float(fact["val"])
        if complete and vals:
            group_sums.append(("+".join(group), sum(vals)))
    candidates = totals + group_sums
    if candidates:
        tag, value = max(candidates, key=lambda item: item[1])
        return {"debt_total": value, "basis": tag, "components": components}
    # Infer zero only when the prior-year window has no debt facts.
    prior_end = None
    try:
        end_d = date.fromisoformat(period_end)
        prior_end = date(end_d.year - 1, end_d.month, min(end_d.day, 28)).isoformat()
    except ValueError:
        prior_end = None
    window_hits = []
    if prior_end:
        for tag in DEBT_TOTAL_TAGS + tuple(t for g in DEBT_COMPONENT_GROUPS for t in g):
            for item in _units(ns.get(tag) or {}):
                end = str(item.get("end") or "")
                if prior_end <= end <= period_end and _available(item, cutoff) and float(item.get("val") or 0) != 0:
                    window_hits.append(tag)
    if prior_end and not window_hits:
        return {"debt_total": 0.0, "basis": "inferred_zero_no_debt_facts", "components": {}}
    return {"debt_total": None, "basis": "debt_unknown", "components": components}


def shares_yoy(facts: dict[str, Any], cutoff: str | None) -> float | None:
    latest = latest_shares(facts, cutoff)
    if not latest:
        return None
    latest_end = date.fromisoformat(str(latest["end"])[:10])
    dei = _facts_ns(facts, "dei")
    rows = _units(dei.get("EntityCommonStockSharesOutstanding") or {})
    prior = None
    for item in rows:
        if not item.get("end") or item.get("val") is None or not _available(item, cutoff):
            continue
        end = date.fromisoformat(str(item["end"])[:10])
        if abs((latest_end - end).days - 365) <= 45:
            prior = item
    if not prior or not float(prior["val"]):
        return None
    return 100.0 * (float(latest["val"]) / float(prior["val"]) - 1.0)


def buyback_remaining(ns: dict[str, Any], text: str, cutoff: str | None) -> dict[str, Any]:
    tags = [k for k in ns if str(k).startswith("StockRepurchaseProgramRemainingAuthorizedRepurchaseAmount")]
    fact = latest_instant(ns, tuple(tags), cutoff=cutoff) if tags else None
    if fact:
        return {"usd": float(fact["val"]), "source": "xbrl_remaining"}
    match = re.search(
        r"(?i)(?:remaining|available).{0,40}(?:repurchase|buyback).{0,40}\$?\s*([0-9\.,]+)\s*(million|billion)?",
        text or "",
    )
    if match:
        raw_num = match.group(1).replace(",", "").strip(".")
        if raw_num:
            value = float(raw_num)
            unit = (match.group(2) or "").lower()
            if unit == "billion":
                value *= 1_000_000_000
            elif unit == "million" or value < 10_000:
                value *= 1_000_000
            return {"usd": value, "source": "10q_text"}
    auth = latest_instant(ns, ("StockRepurchaseProgramAuthorizedAmount",), cutoff=cutoff)
    if auth:
        return {"usd": float(auth["val"]), "source": "xbrl_authorized"}
    text_auth = re.search(
        r"(?i)(?:authorized|authori[sz]ed).{0,40}(?:repurchase|buyback).{0,40}\$?\s*([0-9\.,]+)\s*(million|billion)?",
        text or "",
    )
    if text_auth:
        value = float(text_auth.group(1).replace(",", ""))
        unit = (text_auth.group(2) or "").lower()
        if unit == "billion":
            value *= 1_000_000_000
        elif unit == "million" or value < 10_000:
            value *= 1_000_000
        return {"usd": value, "source": "8k_text"}
    return {"usd": None, "source": "none"}


def compute_fundamentals(
    facts: dict[str, Any],
    *,
    ticker: str,
    price: float | None,
    price_date: str | None,
    adv50: float | None,
    filing_text: str = "",
    cutoff: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ns = _facts_ns(facts, "us-gaap")
    cash = cash_and_sti(ns, cutoff)
    debt = debt_total(ns, cash.get("period_end"), cutoff)
    shares = latest_shares(facts, cutoff)
    diluted = latest_instant(ns, ("WeightedAverageNumberOfDilutedSharesOutstanding",), cutoff=cutoff)
    equity = latest_instant(ns, ("StockholdersEquity",), cutoff=cutoff, end=cash.get("period_end"))
    equity_all = latest_instant(
        ns,
        ("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",),
        cutoff=cutoff,
        end=cash.get("period_end"),
    )
    nci = latest_instant(ns, ("MinorityInterest",), cutoff=cutoff, end=cash.get("period_end"))
    goodwill = latest_instant(ns, ("Goodwill",), cutoff=cutoff, end=cash.get("period_end"))
    intang = latest_instant(
        ns,
        ("IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"),
        cutoff=cutoff,
        end=cash.get("period_end"),
    )
    revenue = ttm_flow(ns, REVENUE_TAGS, cutoff)
    gp = ttm_flow(ns, ("GrossProfit",), cutoff)
    opinc = ttm_flow(ns, ("OperatingIncomeLoss",), cutoff)
    ni = ttm_flow(ns, ("NetIncomeLoss",), cutoff)
    eps = ttm_flow(ns, ("EarningsPerShareDiluted",), cutoff)
    ocf = ttm_flow(ns, OCF_TAGS, cutoff)
    capex = ttm_flow(ns, CAPEX_TAGS, cutoff)
    shares_basic = float(shares["val"]) if shares else None
    shares_diluted = float(diluted["val"]) if diluted else shares_basic
    mcap = shares_basic * price if shares_basic and price else None
    cash_sti = cash.get("cash_sti")
    debt_val = debt.get("debt_total")
    net_cash = (cash_sti - debt_val) if cash_sti is not None and debt_val is not None else None
    ttm_fcf = None
    if ocf and capex:
        ttm_fcf = float(ocf["val"]) - abs(float(capex["val"]))
    elif ocf:
        ttm_fcf = float(ocf["val"])
    cycle = through_cycle_fcf(ns, cutoff)
    equity_attr = float(equity["val"]) if equity else (float(equity_all["val"]) if equity_all else None)
    book_ps = (equity_attr / shares_basic) if equity_attr is not None and shares_basic else None
    tbv = None
    if equity_attr is not None and shares_basic:
        tbv = (
            equity_attr - float(goodwill["val"] if goodwill else 0) - float(intang["val"] if intang else 0)
        ) / shares_basic
    override = (overrides or {}).get(ticker.upper()) or {}
    if cutoff and str(override.get("effective_date") or "") > cutoff:
        override = {}
    attr_nc = override.get("attributable_net_cash_usd")
    attr_nc_ps = override.get("attributable_net_cash_ps")
    if attr_nc_ps is None and attr_nc is not None and shares_basic:
        attr_nc_ps = float(attr_nc) / shares_basic
    buyback = buyback_remaining(ns, filing_text, cutoff)
    concepts = {
        **(cash.get("concepts") or {}),
        "debt": debt.get("basis"),
        "shares": shares.get("tag") if shares else None,
        "revenue": revenue.get("tag") if revenue else None,
        "ocf": ocf.get("tag") if ocf else None,
        "capex": capex.get("tag") if capex else None,
        "cyclical": bool(override.get("cyclical")),
        "ttm_fcf": ttm_fcf,
        "through_cycle_fcf": cycle.get("value"),
        "through_cycle_fcf_years": cycle.get("years"),
        "through_cycle_fcf_ends": cycle.get("ends"),
    }
    return {
        "ticker": ticker.upper(),
        "period_end": cash.get("period_end"),
        "price": price,
        "price_date": price_date,
        "shares_basic": shares_basic,
        "shares_diluted": shares_diluted,
        "shares_yoy_pct": shares_yoy(facts, cutoff),
        "market_cap": mcap,
        "adv50_usd": adv50,
        "cash_sti": cash_sti,
        "sti_included": cash.get("sti_included"),
        "attributable_net_cash": float(attr_nc) if attr_nc is not None else net_cash,
        "debt_total": debt_val,
        "debt_components_json": {"basis": debt.get("basis"), "components": debt.get("components")},
        "net_cash": net_cash,
        "net_cash_pct_mcap": (100.0 * net_cash / mcap) if net_cash is not None and mcap else None,
        "cash_per_share": (cash_sti / shares_basic) if cash_sti is not None and shares_basic else None,
        "equity": float(equity_all["val"]) if equity_all else equity_attr,
        "equity_attributable": equity_attr,
        "minority_interest": float(nci["val"]) if nci else None,
        "goodwill": float(goodwill["val"]) if goodwill else None,
        "intangibles": float(intang["val"]) if intang else None,
        "tbv_per_share": tbv,
        "book_per_share": book_ps,
        "ttm_revenue": float(revenue["val"]) if revenue else None,
        "revenue_yoy_pct": None,
        "ttm_gross_profit": float(gp["val"]) if gp else None,
        "gross_margin_pct": (100.0 * float(gp["val"]) / float(revenue["val"]))
        if gp and revenue and revenue["val"]
        else None,
        "ttm_operating_income": float(opinc["val"]) if opinc else None,
        "operating_margin_pct": (100.0 * float(opinc["val"]) / float(revenue["val"]))
        if opinc and revenue and revenue["val"]
        else None,
        "ttm_net_income": float(ni["val"]) if ni else None,
        "ttm_eps_diluted": float(eps["val"]) if eps else None,
        "ttm_ocf": float(ocf["val"]) if ocf else None,
        "ttm_capex": float(capex["val"]) if capex else None,
        "ttm_fcf": ttm_fcf,
        "through_cycle_fcf": cycle.get("value"),
        "through_cycle_fcf_years": cycle.get("years"),
        "fcf_yield_pct": (100.0 * ttm_fcf / mcap) if ttm_fcf is not None and mcap else None,
        "buyback_remaining_usd": buyback.get("usd"),
        "buyback_source": buyback.get("source"),
        "buyback_pct_mcap": (100.0 * buyback["usd"] / mcap) if buyback.get("usd") is not None and mcap else None,
        "concepts_used_json": concepts,
        "facts_filed_through": cutoff,
        "override": override,
        "attributable_net_cash_ps": attr_nc_ps,
        "nci_material": bool(nci and equity_attr and float(nci["val"]) > 0.10 * abs(equity_attr)),
        "debt_basis": debt.get("basis"),
    }
