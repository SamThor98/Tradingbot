"""Point-in-time assets, share count, and gross profit from SEC companyfacts.

A value is usable only on and after its filing date. Missing stays missing.
Research only.
"""

from __future__ import annotations

import bisect
import json
import logging
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd

LOG = logging.getLogger(__name__)

FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT", "10-QT")
ASSET_CONCEPTS = ("Assets",)
SHARE_CONCEPTS = ("CommonStockSharesOutstanding",)
DEI_SHARE_CONCEPTS = ("EntityCommonStockSharesOutstanding",)
GP_CONCEPTS = ("GrossProfit",)
REVENUE_CONCEPTS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "SalesRevenueGoodsNet",
)
COST_CONCEPTS = (
    "CostOfRevenue",
    "CostOfGoodsAndServicesSold",
    "CostOfGoodsSold",
)
YEAR_DAYS = (340, 390)
MAX_AGE_DAYS = 400


def _d(text: Any) -> date:
    return date.fromisoformat(str(text)[:10])


def extract_balance_facts(zip_path: Path, ciks: Iterable[str]) -> pd.DataFrame:
    """Rows ``cik, kind, start, end, value, filed, form``."""
    wanted = {str(c).strip().replace(".0", "").zfill(10) for c in ciks if str(c).strip()}
    rows: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path) as archive:
        names = {name[3:13]: name for name in archive.namelist() if name.startswith("CIK") and name.endswith(".json")}
        for cik in sorted(wanted):
            name = names.get(cik)
            if name is None:
                continue
            try:
                payload = json.loads(archive.read(name))
            except Exception as exc:
                LOG.warning("companyfacts unreadable for %s: %s", cik, exc)
                continue
            facts = payload.get("facts") or {}
            gaap = facts.get("us-gaap") or {}
            dei = facts.get("dei") or {}
            rows.extend(_pull(cik, gaap, ASSET_CONCEPTS, "assets", "USD", instant=True))
            rows.extend(_pull(cik, gaap, SHARE_CONCEPTS, "shares", "shares", instant=True))
            rows.extend(_pull(cik, dei, DEI_SHARE_CONCEPTS, "shares", "shares", instant=True))
            rows.extend(_pull(cik, gaap, GP_CONCEPTS, "gp", "USD", instant=False))
            rows.extend(_pull(cik, gaap, REVENUE_CONCEPTS, "revenue", "USD", instant=False))
            rows.extend(_pull(cik, gaap, COST_CONCEPTS, "cost", "USD", instant=False))
    frame = pd.DataFrame(rows, columns=["cik", "kind", "start", "end", "value", "filed", "form"])
    if not frame.empty:
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["value"])
    return frame


def _pull(
    cik: str,
    bag: Mapping[str, Any],
    concepts: Sequence[str],
    kind: str,
    unit: str,
    *,
    instant: bool,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for concept in concepts:
        units = (bag.get(concept) or {}).get("units") or {}
        for fact in units.get(unit) or []:
            form = str(fact.get("form") or "")
            if form not in FORMS or not fact.get("end") or not fact.get("filed"):
                continue
            if not instant and not fact.get("start"):
                continue
            out.append(
                {
                    "cik": cik,
                    "kind": kind,
                    "start": fact.get("start") or "",
                    "end": fact["end"],
                    "value": fact.get("val"),
                    "filed": fact["filed"],
                    "form": form,
                }
            )
    return out


@dataclass(frozen=True)
class BalanceState:
    filed: date
    assets: float | None
    asset_growth: float | None
    shares: float | None
    shares_yoy: float | None
    gp_to_assets: float | None


def _latest_instant(rows: Sequence[Mapping[str, Any]], as_of: date) -> tuple[date, float] | None:
    best: tuple[date, date, float] | None = None
    for row in rows:
        filed = _d(row["filed"])
        end = _d(row["end"])
        if filed > as_of or end > as_of:
            continue
        value = float(row["value"])
        if best is None or end > best[0] or (end == best[0] and filed >= best[1]):
            best = (end, filed, value)
    if best is None:
        return None
    return best[0], best[2]


def _year_ago_instant(rows: Sequence[Mapping[str, Any]], as_of: date, latest_end: date) -> float | None:
    target = latest_end - timedelta(days=365)
    best: tuple[int, float] | None = None
    for row in rows:
        filed = _d(row["filed"])
        end = _d(row["end"])
        if filed > as_of:
            continue
        gap = abs((end - target).days)
        if gap <= 45 and (best is None or gap < best[0]):
            best = (gap, float(row["value"]))
    return None if best is None else best[1]


def _annual_gp(rows: Sequence[Mapping[str, Any]], as_of: date) -> float | None:
    by_period: dict[tuple[str, str], tuple[date, float]] = {}
    for row in rows:
        filed = _d(row["filed"])
        if filed > as_of or not row.get("start"):
            continue
        start, end = str(row["start"])[:10], str(row["end"])[:10]
        span = (_d(end) - _d(start)).days
        if not (YEAR_DAYS[0] <= span <= YEAR_DAYS[1]):
            continue
        key = (start, end)
        prev = by_period.get(key)
        if prev is None or filed >= prev[0]:
            by_period[key] = (filed, float(row["value"]))
    if not by_period:
        return None
    latest_end = max(_d(end) for _start, end in by_period)
    vals = [v for (_s, e), (_f, v) in by_period.items() if _d(e) == latest_end]
    return vals[-1] if vals else None


def _derived_annual_gp(
    revenue: Sequence[Mapping[str, Any]],
    cost: Sequence[Mapping[str, Any]],
    as_of: date,
) -> float | None:
    rev = _annual_gp(revenue, as_of)
    cst = _annual_gp(cost, as_of)
    if rev is None or cst is None:
        return None
    return rev - cst


def state_from_facts(facts: Sequence[Mapping[str, Any]], filed: date) -> BalanceState | None:
    assets_rows = [r for r in facts if r["kind"] == "assets"]
    share_rows = [r for r in facts if r["kind"] == "shares"]
    gp_rows = [r for r in facts if r["kind"] == "gp"]
    rev_rows = [r for r in facts if r["kind"] == "revenue"]
    cost_rows = [r for r in facts if r["kind"] == "cost"]
    assets_pt = _latest_instant(assets_rows, filed)
    shares_pt = _latest_instant(share_rows, filed)
    assets = assets_pt[1] if assets_pt else None
    shares = shares_pt[1] if shares_pt else None
    asset_growth = None
    shares_yoy = None
    if assets_pt is not None:
        prior_a = _year_ago_instant(assets_rows, filed, assets_pt[0])
        if prior_a is not None and prior_a > 0:
            asset_growth = assets_pt[1] / prior_a - 1.0
    if shares_pt is not None:
        prior_s = _year_ago_instant(share_rows, filed, shares_pt[0])
        if prior_s is not None and prior_s > 0:
            shares_yoy = shares_pt[1] / prior_s - 1.0
    gp = _annual_gp(gp_rows, filed)
    if gp is None:
        gp = _derived_annual_gp(rev_rows, cost_rows, filed)
    gp_to_assets = None
    if gp is not None and assets is not None and assets > 0:
        gp_to_assets = gp / assets
    if assets is None and shares is None and gp_to_assets is None:
        return None
    return BalanceState(
        filed=filed,
        assets=assets,
        asset_growth=asset_growth,
        shares=shares,
        shares_yoy=shares_yoy,
        gp_to_assets=gp_to_assets,
    )


class BalanceBook:
    def __init__(self, states: Mapping[str, list[BalanceState]]) -> None:
        self._states = {k: sorted(v, key=lambda s: s.filed) for k, v in states.items() if v}
        self._filed = {k: [s.filed for s in v] for k, v in self._states.items()}

    @property
    def symbols(self) -> frozenset[str]:
        return frozenset(self._states)

    def as_of(self, symbol: str, day: date) -> BalanceState | None:
        filed = self._filed.get(symbol)
        if not filed:
            return None
        i = bisect.bisect_right(filed, day) - 1
        if i < 0:
            return None
        state = self._states[symbol][i]
        if (day - state.filed).days > MAX_AGE_DAYS:
            return None
        return state


def build_balance_book(facts: pd.DataFrame, code_by_cik: Mapping[str, Sequence[str]]) -> BalanceBook:
    states: dict[str, list[BalanceState]] = {}
    if facts.empty:
        return BalanceBook(states)
    for cik, group in facts.groupby("cik"):
        codes = code_by_cik.get(str(cik).zfill(10)) or code_by_cik.get(str(cik)) or []
        if not codes:
            continue
        records = group.to_dict("records")
        records.sort(key=lambda r: str(r["filed"]))
        timeline: list[BalanceState] = []
        seen: list[dict[str, Any]] = []
        i = 0
        while i < len(records):
            filed = str(records[i]["filed"])[:10]
            while i < len(records) and str(records[i]["filed"])[:10] == filed:
                seen.append(records[i])
                i += 1
            state = state_from_facts(seen, _d(filed))
            if state is not None:
                timeline.append(state)
        for code in codes:
            states[str(code).upper()] = timeline
    return BalanceBook(states)
