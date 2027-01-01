
"""Fill research-brief pillar gaps from the local SEC data store.

Research briefs read filing events and quarterly history from the Filing Intel
database. Names that Filing Intel has not ingested (most of the scan universe)
therefore showed Pillar 3 (catalyst significance) and Pillar 4 (business about
to inflect) as unmeasured even when the free SEC store already held their
XBRL quarterly history and EDGAR submission history.

This module reads that local store only (no network, $0) and fills the gaps:
- quarterly operating history from secdata fundamentals/<TICKER>.json
- annual history from cached companyfacts when a foreign issuer reports only
  annually (20-F), so Pillar 4 can be scored year over year
- filing events from cached EDGAR submissions (8-K items, 10-Q/10-K, 20-F/6-K)

Filing Intel rows always win when they exist. Display only; never places orders.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

EVENT_LOOKBACK_DAYS = 550
MAX_EVENTS = 12
MIN_PERIODS = 3

_ITEM_LABELS: dict[str, tuple[str, str]] = {
    "2.02": ("earnings_release", "8-K Item 2.02 results of operations"),
    "1.01": ("material_agreement", "8-K Item 1.01 material definitive agreement"),
    "2.01": ("completed_transaction", "8-K Item 2.01 completion of a transaction"),
    "1.02": ("agreement_terminated", "8-K Item 1.02 termination of material agreement"),
    "2.05": ("restructuring", "8-K Item 2.05 restructuring costs"),
    "2.06": ("impairment", "8-K Item 2.06 material impairment"),
    "1.03": ("bankruptcy", "8-K Item 1.03 bankruptcy"),
    "3.01": ("delisting_notice", "8-K Item 3.01 delisting notice"),
    "4.01": ("auditor_change", "8-K Item 4.01 auditor change"),
    "4.02": ("non_reliance", "8-K Item 4.02 non-reliance on prior financials"),
    "5.02": ("management_change", "8-K Item 5.02 director or officer change"),
    "5.07": ("shareholder_vote", "8-K Item 5.07 shareholder vote"),
    "7.01": ("reg_fd", "8-K Item 7.01 Regulation FD disclosure"),
    "8.01": ("other_event", "8-K Item 8.01 other events"),
}
_ITEM_PRIORITY = ("2.02", "1.01", "2.01", "1.02", "2.05", "2.06", "1.03", "3.01", "4.02", "4.01", "5.02", "5.07", "7.01", "8.01")


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def secdata_root(skill_dir: Path | None = None) -> Path | None:
    try:
        from core.secdata.settings import cache_dir

        return cache_dir(skill_dir)
    except Exception as exc:  # pragma: no cover - defensive
        LOG.debug("secdata cache dir unavailable: %s", exc)
        return None


def _symbol_variants(ticker: str) -> list[str]:
    t = str(ticker or "").strip().upper()
    out = [t]
    for alt in (t.replace(".", "-"), t.replace("-", ".")):
        if alt and alt not in out:
            out.append(alt)
    return out


def load_secdata_fundamentals(ticker: str, skill_dir: Path | None = None) -> dict[str, Any] | None:
    root = secdata_root(skill_dir)
    if root is None:
        return None
    for sym in _symbol_variants(ticker):
        payload = _read_json(root / "fundamentals" / f"{sym}.json")
        if payload:
            return payload
    return None


def _cik_for(ticker: str, fundamentals: dict[str, Any] | None, skill_dir: Path | None = None) -> str | None:
    if isinstance(fundamentals, dict) and fundamentals.get("cik"):
        return str(fundamentals["cik"]).zfill(10)
    root = secdata_root(skill_dir)
    if root is None:
        return None
    for sym in _symbol_variants(ticker):
        profile = _read_json(root / "profile" / f"{sym}.json")
        if profile and profile.get("cik"):
            return str(profile["cik"]).zfill(10)
    index = _read_json(root / "tickers.json") or {}
    raw_rows = index.get("tickers")
    rows: dict[str, Any] = raw_rows if isinstance(raw_rows, dict) else {}
    for sym in _symbol_variants(ticker):
        row = rows.get(sym)
        if isinstance(row, dict) and row.get("cik"):
            return str(row["cik"]).zfill(10)
    return None


def load_secdata_submissions(cik: str | None, skill_dir: Path | None = None) -> dict[str, Any] | None:
    root = secdata_root(skill_dir)
    if root is None or not cik:
        return None
    return _read_json(root / "submissions" / f"CIK{str(cik).zfill(10)}.json")


def load_secdata_facts(cik: str | None, skill_dir: Path | None = None) -> dict[str, Any] | None:
    root = secdata_root(skill_dir)
    if root is None or not cik:
        return None
    return _read_json(root / "facts" / f"CIK{str(cik).zfill(10)}.json")


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out else None


def _pct(ratio: Any) -> float | None:
    value = _num(ratio)
    return None if value is None else round(value * 100.0, 4)


def quarterly_history_from_secdata(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert secdata fundamentals quarters into the brief quarterly_history shape."""
    if not isinstance(payload, dict):
        return None
    rows = [row for row in (payload.get("quarters") or []) if isinstance(row, dict)]
    quarters: list[dict[str, Any]] = []
    for row in sorted(rows, key=lambda r: str(r.get("period_end") or "")):
        rev = _num(row.get("revenue"))
        if rev is None:
            continue
        gp = _num(row.get("gross_profit"))
        op = _num(row.get("operating_income"))
        ni = _num(row.get("net_income"))
        gm = _pct(row.get("gross_margin"))
        om = _pct(row.get("operating_margin"))
        if gm is None and gp is not None and rev:
            gm = round(gp / rev * 100.0, 4)
        if om is None and op is not None and rev:
            om = round(op / rev * 100.0, 4)
        quarters.append(
            {
                "period_end": row.get("period_end"),
                "revenue": round(rev, 2),
                "gross_profit": None if gp is None else round(gp, 2),
                "operating_income": None if op is None else round(op, 2),
                "net_income": None if ni is None else round(ni, 2),
                "gross_margin_pct": gm,
                "operating_margin_pct": om,
                "form": row.get("form"),
                "filed": row.get("filed"),
                "accepted_at": row.get("accepted_at"),
            }
        )
    if len(quarters) < MIN_PERIODS:
        return None
    return {
        "available": True,
        "reason": None,
        "quarters": quarters,
        "source": "secdata_xbrl_quarterly",
        "period_type": "quarterly",
        "revenue_quarters": len(quarters),
    }


_ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}
_REVENUE_TAGS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
    "Revenue",
)


def _span_days(row: dict[str, Any]) -> int | None:
    try:
        start = date.fromisoformat(str(row.get("start"))[:10])
        end = date.fromisoformat(str(row.get("end"))[:10])
    except ValueError:
        return None
    return (end - start).days


def _annual_series(namespaces: list[dict[str, Any]], tags: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    for ns in namespaces:
        for tag in tags:
            concept = ns.get(tag)
            if not isinstance(concept, dict):
                continue
            best: dict[str, dict[str, Any]] = {}
            for units in (concept.get("units") or {}).values():
                for row in units or []:
                    if not isinstance(row, dict) or _num(row.get("val")) is None:
                        continue
                    span = _span_days(row)
                    if span is None or not 350 <= span <= 380:
                        continue
                    end = str(row.get("end") or "")[:10]
                    prev = best.get(end)
                    if prev is None or str(row.get("filed") or "") >= str(prev.get("filed") or ""):
                        best[end] = row
            if len(best) >= MIN_PERIODS:
                return best
    return {}


_BANK_REVENUE_TAGS = (
    "RevenuesNetOfInterestExpense",
    "RegulatedAndUnregulatedOperatingRevenue",
    "RegulatedOperatingRevenue",
)


def quarterly_history_from_facts(facts: dict[str, Any] | None) -> dict[str, Any] | None:
    """Quarterly history straight from cached companyfacts.

    The secdata quarterly builder stops at the first revenue tag that has any
    rows, so issuers that switched tags (e.g. NVDA, BA) end up with quarters but
    no revenue. The brief extractor merges every revenue tag, and banks and
    utilities that report revenue under net-revenue or regulated-revenue tags
    are covered by a second pass.
    """
    if not isinstance(facts, dict):
        return None
    try:
        from core.research_brief_pillars import extract_quarterly_operating_history

        history = extract_quarterly_operating_history(facts)
    except Exception:
        history = None
    if isinstance(history, dict) and history.get("available"):
        rows = [r for r in (history.get("quarters") or []) if isinstance(r, dict) and _num(r.get("revenue")) is not None]
        if len(rows) >= MIN_PERIODS:
            return {**history, "source": "secdata_companyfacts_quarterly", "period_type": "quarterly"}
    ns = ((facts.get("facts") or {}).get("us-gaap") or {}) if isinstance(facts.get("facts"), dict) else {}
    if not ns:
        return None
    try:
        from core.research_brief_pillars import (
            NET_INCOME_TAGS,
            OPERATING_INCOME_TAGS,
            _series_from_facts,
        )
    except Exception:
        return None
    revenue: dict[str, float] = {}
    for tag in _BANK_REVENUE_TAGS:
        series = _series_from_facts(ns, (tag,))
        if len(series) > len(revenue):
            revenue = series
    if len(revenue) < MIN_PERIODS:
        return None
    operating = _series_from_facts(ns, OPERATING_INCOME_TAGS)
    net = _series_from_facts(ns, NET_INCOME_TAGS)
    quarters = []
    for end in sorted(revenue):
        rev = revenue[end]
        op = operating.get(end)
        ni = net.get(end)
        quarters.append(
            {
                "period_end": end,
                "revenue": round(rev, 2),
                "gross_profit": None,
                "operating_income": None if op is None else round(op, 2),
                "net_income": None if ni is None else round(ni, 2),
                "gross_margin_pct": None,
                "operating_margin_pct": None if op is None or not rev else round(op / rev * 100.0, 4),
            }
        )
    return {
        "available": True,
        "reason": None,
        "quarters": quarters,
        "source": "secdata_companyfacts_quarterly",
        "period_type": "quarterly",
        "revenue_quarters": len(quarters),
        "note": "Revenue taken from net-revenue or regulated-revenue XBRL tags.",
    }


def annual_history_from_facts(facts: dict[str, Any] | None) -> dict[str, Any] | None:
    """Annual operating history for issuers that do not report quarters (e.g. 20-F filers)."""
    if not isinstance(facts, dict) or not isinstance(facts.get("facts"), dict):
        return None
    all_ns = facts["facts"]
    namespaces = [all_ns.get(name) for name in ("us-gaap", "ifrs-full") if isinstance(all_ns.get(name), dict)]
    if not namespaces:
        return None
    revenue = _annual_series(namespaces, _REVENUE_TAGS)
    if len(revenue) < MIN_PERIODS:
        return None
    gross = _annual_series(namespaces, ("GrossProfit",))
    operating = _annual_series(namespaces, ("OperatingIncomeLoss", "ProfitLossFromOperatingActivities"))
    net = _annual_series(namespaces, ("NetIncomeLoss", "ProfitLoss"))
    quarters: list[dict[str, Any]] = []
    for end in sorted(revenue):
        rev = _num(revenue[end].get("val"))
        gp = _num((gross.get(end) or {}).get("val"))
        op = _num((operating.get(end) or {}).get("val"))
        ni = _num((net.get(end) or {}).get("val"))
        quarters.append(
            {
                "period_end": end,
                "revenue": None if rev is None else round(rev, 2),
                "gross_profit": None if gp is None else round(gp, 2),
                "operating_income": None if op is None else round(op, 2),
                "net_income": None if ni is None else round(ni, 2),
                "gross_margin_pct": None if gp is None or not rev else round(gp / rev * 100.0, 4),
                "operating_margin_pct": None if op is None or not rev else round(op / rev * 100.0, 4),
                "form": revenue[end].get("form"),
                "filed": revenue[end].get("filed"),
            }
        )
    return {
        "available": True,
        "reason": None,
        "quarters": quarters,
        "source": "secdata_xbrl_annual",
        "period_type": "annual",
        "revenue_quarters": len(quarters),
        "note": "Issuer reports annually (no quarterly XBRL); periods are fiscal years and changes are year over year.",
    }


def _items(raw: Any) -> list[str]:
    return [part.strip() for part in str(raw or "").split(",") if part.strip()]


def events_from_submissions(
    submissions: dict[str, Any] | None,
    *,
    today: date | None = None,
    lookback_days: int = EVENT_LOOKBACK_DAYS,
    limit: int = MAX_EVENTS,
) -> list[dict[str, Any]]:
    """Turn cached EDGAR submission history into Filing Intel shaped events."""
    if not isinstance(submissions, dict):
        return []
    recent = ((submissions.get("filings") or {}).get("recent") or {})
    forms = list(recent.get("form") or [])
    dates = list(recent.get("filingDate") or [])
    items = list(recent.get("items") or [])
    accns = list(recent.get("accessionNumber") or [])
    cutoff = ((today or date.today()) - timedelta(days=lookback_days)).isoformat()
    events: list[dict[str, Any]] = []
    for i, form in enumerate(forms):
        form = str(form or "").upper()
        filed = str(dates[i] if i < len(dates) else "")[:10]
        if not filed or filed < cutoff:
            continue
        item_list = _items(items[i] if i < len(items) else "")
        accn = str(accns[i] if i < len(accns) else "")
        base = {"event_date": filed, "form": form, "items": ",".join(item_list), "accession": accn,
                "direction": "neutral", "tags": [], "source": "sec_edgar_submissions"}
        if form in {"8-K", "8-K/A"}:
            chosen = next((code for code in _ITEM_PRIORITY if code in item_list), None)
            if chosen is None:
                change, label, severity = "other", "8-K " + (",".join(item_list) or "filing"), 1
            else:
                change, label = _ITEM_LABELS[chosen]
                severity = 2
            events.append({**base, "change_type": change, "summary": label, "severity": severity})
        elif form in {"10-Q", "10-Q/A", "10-K", "10-K/A"}:
            events.append({**base, "change_type": "periodic_report", "summary": f"{form} periodic report", "severity": 2})
        elif form in {"20-F", "20-F/A", "40-F", "40-F/A"}:
            events.append({**base, "change_type": "annual_report", "summary": f"{form} annual report (foreign issuer)",
                           "severity": 2, "catalyst_tier": 2})
        elif form in {"6-K", "6-K/A"}:
            events.append({**base, "change_type": "foreign_report", "summary": "6-K foreign issuer report", "severity": 1})
    events.sort(key=lambda row: str(row.get("event_date") or ""), reverse=True)
    return events[:limit]


def _history_ok(fundamentals: dict[str, Any]) -> bool:
    history = fundamentals.get("quarterly_history")
    if not isinstance(history, dict) or not history.get("available"):
        return False
    rows = [r for r in (history.get("quarters") or []) if isinstance(r, dict) and _num(r.get("revenue")) is not None]
    return len(rows) >= MIN_PERIODS


def enrich_from_secdata(
    ticker: str,
    filing: dict[str, Any],
    fundamentals: dict[str, Any],
    *,
    skill_dir: Path | None = None,
    today: date | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (filing, fundamentals) with SEC-store fallbacks applied where Filing Intel is empty."""
    filing = dict(filing or {})
    fundamentals = dict(fundamentals or {})
    try:
        sec_fund = load_secdata_fundamentals(ticker, skill_dir)
        cik = _cik_for(ticker, sec_fund, skill_dir)
        if not filing.get("events"):
            events = events_from_submissions(load_secdata_submissions(cik, skill_dir), today=today)
            if events:
                filing["events"] = events
                filing["events_source"] = "sec_edgar_submissions"
                filing["available"] = True
                if not filing.get("cik"):
                    filing["cik"] = cik
        if not _history_ok(fundamentals):
            history = quarterly_history_from_secdata(sec_fund)
            facts = None
            if history is None:
                facts = load_secdata_facts(cik, skill_dir)
                history = quarterly_history_from_facts(facts)
            if history is None:
                history = annual_history_from_facts(facts)
            if history is not None:
                fundamentals["quarterly_history"] = history
                if fundamentals.get("source") is None:
                    fundamentals["source"] = history["source"]
                latest = (sec_fund or {}).get("latest") if isinstance(sec_fund, dict) else None
                if isinstance(latest, dict):
                    if fundamentals.get("revenue_yoy_pct") is None and _num(latest.get("revenue_yoy")) is not None:
                        fundamentals["revenue_yoy_pct"] = _pct(latest.get("revenue_yoy"))
                    if fundamentals.get("shares_yoy_pct") is None and _num(latest.get("shares_yoy")) is not None:
                        fundamentals["shares_yoy_pct"] = _pct(latest.get("shares_yoy"))
    except Exception as exc:  # never break the brief because of the fallback
        LOG.warning("SEC data fallback failed for %s: %s", ticker, exc)
    return filing, fundamentals

