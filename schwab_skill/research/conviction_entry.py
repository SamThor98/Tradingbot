"""Conviction v3 entry checks for the clean replay only.

The locked chart rules stay in the simulator. This module adds the research
filters: sector tailwind, filed-date fundamentals, and the 15% extension cap.
It does not place orders and it does not read the locked rule file.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

REVENUE_CONCEPTS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
)
SHARE_CONCEPTS = (
    "EntityCommonStockSharesOutstanding",
    "CommonStockSharesOutstanding",
)
_QUARTER_DAYS = (70, 110)


@dataclass(frozen=True)
class ConvictionEntrySpec:
    """Thresholds for the research entry. The chart trigger is unchanged."""

    name: str
    rs_days: int = 126
    rs_both: bool = False
    revenue_min: float = 0.0
    dilution_max: float = 0.05
    max_extension: float = 0.15
    ttm_required: bool = False

    def describe(self) -> str:
        rs = "3- and 6-month" if self.rs_both else ("3-month" if self.rs_days <= 63 else "6-month")
        revenue = "TTM revenue growth" if self.ttm_required else "Revenue growth"
        return (
            f"Sector {rs} relative strength vs SPY is positive and the sector is above its 50-day average. "
            f"{revenue} must be above {self.revenue_min:.0%}, the latest quarter must not be shrinking, "
            f"and share count growth must be at most {self.dilution_max:.0%}. "
            f"The locked chart must trigger, and the close must not be more than {self.max_extension:.0%} above the 50-day average."
        )


@dataclass(frozen=True)
class FundamentalState:
    filed: date
    revenue_yoy: float | None
    quarter_yoy: float | None
    ttm_yoy: float | None
    shares_yoy: float | None
    margin_bonus: bool


def extension_ok(close: float, sma50: float, max_extension: float) -> bool:
    """Skip a name whose close is more than ``max_extension`` above the 50-day average."""
    if not math.isfinite(close) or not math.isfinite(sma50) or sma50 <= 0.0:
        return False
    return (close / sma50 - 1.0) <= float(max_extension) + 1e-12


def sector_tailwind(
    *,
    etf_return: float,
    spy_return: float,
    etf_above_sma50: bool,
    other_etf_return: float | None = None,
    other_spy_return: float | None = None,
    require_both: bool = False,
) -> bool:
    """Positive relative strength versus SPY, and the sector itself above its 50-day average."""
    if not etf_above_sma50:
        return False
    if not _positive_spread(etf_return, spy_return):
        return False
    if require_both:
        if other_etf_return is None or other_spy_return is None:
            return False
        if not _positive_spread(other_etf_return, other_spy_return):
            return False
    return True


def _positive_spread(asset: float, benchmark: float) -> bool:
    if not math.isfinite(asset) or not math.isfinite(benchmark):
        return False
    return asset - benchmark > 0.0


def _day(value: Any) -> date | None:
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _as_rows(rows: Sequence[Mapping[str, Any]], as_of: date) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for row in rows:
        filed = _day(row.get("filed"))
        end = _day(row.get("end") or row.get("period_end"))
        if filed is None or end is None or filed > as_of or end > as_of:
            continue
        try:
            value = float(row["value"])
        except (TypeError, ValueError, KeyError):
            continue
        if not math.isfinite(value):
            continue
        span = row.get("span")
        if span is None and row.get("duration_days") is not None:
            try:
                span_value = float(row["duration_days"])
            except (TypeError, ValueError):
                span_value = float("nan")
            if math.isfinite(span_value):
                span = int(span_value)
        kept.append(
            {"end": end, "filed": filed, "value": value, "span": span, "concept": str(row.get("concept") or "")}
        )
    return kept


def _latest_per_end(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    picked: dict[date, dict[str, Any]] = {}
    for row in rows:
        prev = picked.get(row["end"])
        if prev is None or row["filed"] >= prev["filed"]:
            picked[row["end"]] = dict(row)
    return [picked[key] for key in sorted(picked)]


def _quarters(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return _latest_per_end(
        row for row in rows if row.get("span") is not None and _QUARTER_DAYS[0] <= int(row["span"]) <= _QUARTER_DAYS[1]
    )


def _match_year_ago(rows: Sequence[Mapping[str, Any]], end: date) -> dict[str, Any] | None:
    target = end - timedelta(days=365)
    best: dict[str, Any] | None = None
    best_gap = 21
    for row in rows:
        if row["end"] == end:
            continue
        gap = abs((row["end"] - target).days)
        if gap <= 20 and gap < best_gap:
            best = dict(row)
            best_gap = gap
    return best


def _yoy(rows: Sequence[Mapping[str, Any]]) -> float | None:
    if not rows:
        return None
    latest = rows[-1]
    prior = _match_year_ago(rows, latest["end"])
    if prior is None or prior["value"] == 0:
        return None
    return float(latest["value"]) / float(prior["value"]) - 1.0


def _ttm_yoy(quarters: Sequence[Mapping[str, Any]]) -> float | None:
    if len(quarters) < 8:
        return None
    recent = list(quarters[-4:])
    priors: list[float] = []
    for row in recent:
        prior = _match_year_ago(quarters, row["end"])
        if prior is None:
            return None
        priors.append(float(prior["value"]))
    base = sum(priors)
    if base == 0.0:
        return None
    return sum(float(row["value"]) for row in recent) / base - 1.0


def _shares_yoy(rows: Sequence[Mapping[str, Any]]) -> float | None:
    points = _latest_per_end(rows)
    if len(points) < 2:
        return None
    latest = points[-1]
    prior = _match_year_ago(points, latest["end"])
    if prior is None or prior["value"] <= 0 or latest["value"] <= 0:
        return None
    return float(latest["value"]) / float(prior["value"]) - 1.0


def _margin_bonus(income: Sequence[Mapping[str, Any]], revenue: Sequence[Mapping[str, Any]]) -> bool:
    if not income or not revenue:
        return False
    latest = income[-1]
    sales = next((row for row in revenue if row["end"] == latest["end"]), None)
    prior_income = _match_year_ago(income, latest["end"])
    prior_sales = (
        None if prior_income is None else next((row for row in revenue if row["end"] == prior_income["end"]), None)
    )
    if sales is None or sales["value"] == 0:
        return False
    latest_margin = float(latest["value"]) / float(sales["value"])
    if prior_income is None or prior_sales is None or prior_sales["value"] == 0:
        return float(latest["value"]) > 0.0 and (prior_income is None or float(prior_income["value"]) <= 0.0)
    prior_margin = float(prior_income["value"]) / float(prior_sales["value"])
    turned = float(latest["value"]) > 0.0 and float(prior_income["value"]) <= 0.0
    return latest_margin > prior_margin or turned


def _pick_concept(rows: Sequence[Mapping[str, Any]], concepts: Sequence[str]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("concept") or ""), []).append(dict(row))
    for concept in concepts:
        chosen = grouped.get(concept) or []
        if (
            len(_quarters(chosen) if concept in REVENUE_CONCEPTS or "Income" in concept else _latest_per_end(chosen))
            >= 2
        ):
            return chosen
    if not grouped:
        return []
    return max(grouped.values(), key=len)


def state_as_of(
    revenue: Sequence[Mapping[str, Any]],
    shares: Sequence[Mapping[str, Any]],
    income: Sequence[Mapping[str, Any]],
    as_of: date,
) -> FundamentalState | None:
    """Metrics knowable on ``as_of`` from rows already filed by that date."""
    rev = _as_rows(revenue, as_of)
    shr = _as_rows(shares, as_of)
    inc = _as_rows(income, as_of)
    rev_rows = _pick_concept(rev, REVENUE_CONCEPTS)
    quarters = _quarters(rev_rows)
    share_rows = _pick_concept(shr, SHARE_CONCEPTS)
    income_rows = _quarters(_pick_concept(inc, ("OperatingIncomeLoss",)))
    quarter_yoy = _yoy(quarters)
    ttm = _ttm_yoy(quarters)
    share_change = _shares_yoy(share_rows)
    if quarter_yoy is None and ttm is None and share_change is None:
        return None
    filed_candidates = [row["filed"] for row in quarters[-1:] + _latest_per_end(share_rows)[-1:]]
    filed = max(filed_candidates) if filed_candidates else as_of
    primary = ttm if ttm is not None else quarter_yoy
    return FundamentalState(
        filed=filed,
        revenue_yoy=primary,
        quarter_yoy=quarter_yoy,
        ttm_yoy=ttm,
        shares_yoy=share_change,
        margin_bonus=_margin_bonus(income_rows, quarters),
    )


def entry_fundamental_status(state: FundamentalState | None, spec: ConvictionEntrySpec) -> str:
    """``pass``, ``fail``, or ``missing``."""
    if state is None or state.shares_yoy is None:
        return "missing"
    growth = state.ttm_yoy if spec.ttm_required else state.revenue_yoy
    if spec.ttm_required and state.ttm_yoy is None:
        return "missing"
    if growth is None:
        return "missing"
    if state.quarter_yoy is not None and state.quarter_yoy <= 0.0:
        return "fail"
    if growth <= float(spec.revenue_min):
        return "fail"
    if float(state.shares_yoy) > float(spec.dilution_max) + 1e-12:
        return "fail"
    return "pass"


@dataclass
class EntryContext:
    """Sector arrays and the fundamental book for one clean replay."""

    spec: ConvictionEntrySpec
    fundamentals: FundamentalBook
    sector_r63: np.ndarray
    sector_r126: np.ndarray
    sector_above: np.ndarray
    spy_r63: np.ndarray
    spy_r126: np.ndarray
    stats: dict[str, int] = field(
        default_factory=lambda: {
            "chart_candidates": 0,
            "failed_extension": 0,
            "failed_sector": 0,
            "missing_fundamentals": 0,
            "failed_fundamentals": 0,
            "passed": 0,
        }
    )


def v3_allows(
    *,
    symbol: str,
    sector_id: int,
    close: float,
    sma50: float,
    day_index: int,
    as_of: date,
    ctx: EntryContext,
) -> bool:
    """True when sector, fundamentals, and the extension cap all pass on the signal date."""
    spec = ctx.spec
    ctx.stats["chart_candidates"] += 1
    if not extension_ok(close, sma50, spec.max_extension):
        ctx.stats["failed_extension"] += 1
        return False
    n_sectors = int(ctx.sector_r126.shape[0]) if ctx.sector_r126.ndim == 2 else 0
    if sector_id < 0 or sector_id >= n_sectors or day_index >= int(ctx.sector_r126.shape[1]):
        if sector_id < 0:
            ctx.stats["missing_sector"] = ctx.stats.get("missing_sector", 0) + 1
        ctx.stats["failed_sector"] += 1
        return False
    above = bool(ctx.sector_above[sector_id, day_index])
    if spec.rs_both or spec.rs_days > 63:
        primary_etf = float(ctx.sector_r126[sector_id, day_index])
        primary_spy = float(ctx.spy_r126[day_index])
    else:
        primary_etf = float(ctx.sector_r63[sector_id, day_index])
        primary_spy = float(ctx.spy_r63[day_index])
    other_etf = float(ctx.sector_r63[sector_id, day_index]) if spec.rs_both else None
    other_spy = float(ctx.spy_r63[day_index]) if spec.rs_both else None
    if not sector_tailwind(
        etf_return=primary_etf,
        spy_return=primary_spy,
        etf_above_sma50=above,
        other_etf_return=other_etf,
        other_spy_return=other_spy,
        require_both=spec.rs_both,
    ):
        ctx.stats["failed_sector"] += 1
        return False
    status = entry_fundamental_status(ctx.fundamentals.as_of(symbol, as_of), spec)
    if status == "missing":
        ctx.stats["missing_fundamentals"] += 1
        return False
    if status != "pass":
        ctx.stats["failed_fundamentals"] += 1
        return False
    ctx.stats["passed"] += 1
    return True


class FundamentalBook:
    """Point-in-time states keyed by ticker. One CIK per ticker."""

    def __init__(
        self,
        states: Mapping[str, Sequence[FundamentalState]],
        *,
        symbols_with_facts: int,
        symbols_requested: int,
        symbols_with_cik: int | None = None,
    ) -> None:
        self._states = {symbol: tuple(sorted(rows, key=lambda row: row.filed)) for symbol, rows in states.items()}
        self.symbols_with_facts = int(symbols_with_facts)
        self.symbols_requested = int(symbols_requested)
        self.symbols_with_cik = int(self.symbols_with_facts if symbols_with_cik is None else symbols_with_cik)

    @property
    def symbols_missing_facts(self) -> int:
        return max(0, self.symbols_requested - self.symbols_with_facts)

    def as_of(self, symbol: str, day: date) -> FundamentalState | None:
        rows = self._states.get(symbol) or ()
        found: FundamentalState | None = None
        for row in rows:
            if row.filed > day:
                break
            found = row
        return found

    def to_records(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for symbol, states in self._states.items():
            for state in states:
                rows.append(
                    {
                        "ticker": symbol,
                        "filed": state.filed.isoformat(),
                        "revenue_yoy": state.revenue_yoy,
                        "quarter_yoy": state.quarter_yoy,
                        "ttm_yoy": state.ttm_yoy,
                        "shares_yoy": state.shares_yoy,
                        "margin_bonus": state.margin_bonus,
                    }
                )
        return rows

    @classmethod
    def from_records(
        cls,
        records: Sequence[Mapping[str, Any]],
        *,
        symbols_requested: int,
    ) -> FundamentalBook:
        grouped: dict[str, list[FundamentalState]] = {}
        for row in records:
            ticker = str(row.get("ticker") or "").strip().upper()
            filed = _day(row.get("filed"))
            if not ticker or filed is None:
                continue
            grouped.setdefault(ticker, []).append(
                FundamentalState(
                    filed=filed,
                    revenue_yoy=_optional_float(row.get("revenue_yoy")),
                    quarter_yoy=_optional_float(row.get("quarter_yoy")),
                    ttm_yoy=_optional_float(row.get("ttm_yoy")),
                    shares_yoy=_optional_float(row.get("shares_yoy")),
                    margin_bonus=bool(row.get("margin_bonus")),
                )
            )
        return cls(grouped, symbols_with_facts=len(grouped), symbols_requested=int(symbols_requested))


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def fact_identity_matches(
    *,
    symbol: str,
    fact_cik: str,
    fact_entity: str,
    expected_cik: str,
    expected_title: str,
) -> bool:
    """Same CIK and entity check the live alert uses before it shows a filing."""
    from core.conviction_paper_facts import sec_document_matches

    return sec_document_matches(
        {"cik": fact_cik, "entityName": fact_entity, "tickers": [symbol]},
        symbol=symbol,
        expected_cik=expected_cik,
        expected_title=expected_title,
    )


def distinct_cik_map(rows: Sequence[Mapping[str, str]]) -> dict[str, str]:
    """Ticker to CIK. Raises if one CIK would be reused for every ticker."""
    mapping: dict[str, str] = {}
    conflicts: set[str] = set()
    for row in rows:
        ticker = str(row.get("ticker") or row.get("symbol") or "").strip().upper().replace(".", "-")
        raw_cik = str(row.get("cik") or "").strip()
        digits = "".join(ch for ch in raw_cik if ch.isdigit())
        if not ticker or not digits:
            continue
        cik = digits.zfill(10)
        current = mapping.get(ticker)
        if current is not None and current != cik:
            conflicts.add(ticker)
            continue
        mapping[ticker] = cik
    for ticker in conflicts:
        mapping.pop(ticker, None)
    ciks = set(mapping.values())
    if len(mapping) >= 2 and len(ciks) < 2:
        raise ValueError("CIK map assigns one CIK to every ticker")
    return mapping


def build_book_from_frames(
    facts: Any,
    companies: Any,
    tickers: Sequence[str],
) -> FundamentalBook:
    """Build PIT states from the curated SEC facts table and the company CIK map."""
    canonical = {str(ticker).upper().replace(".", "-"): str(ticker).upper() for ticker in tickers}
    wanted = set(canonical)
    company = companies.copy()
    company["ticker"] = company["symbol"].fillna("").astype(str).str.upper().str.replace(".", "-", regex=False)
    company = company[company["ticker"].isin(wanted)]
    pairs = [{"ticker": row.ticker, "cik": str(row.cik)} for row in company.itertuples(index=False)]
    titles = {str(row.ticker): str(getattr(row, "entity_name", "") or "") for row in company.itertuples(index=False)}
    cik_of = distinct_cik_map(pairs)
    frame = facts.copy()
    frame["ticker"] = frame["symbol"].fillna("").astype(str).str.upper().str.replace(".", "-", regex=False)
    frame = frame[frame["ticker"].isin(cik_of)]
    frame["cik_norm"] = frame["cik"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(10)
    frame = frame[frame["cik_norm"] == frame["ticker"].map(cik_of)]
    metrics = {"revenue", "shares_outstanding", "operating_income"}
    frame = frame[frame["metric"].isin(metrics)]
    states: dict[str, list[FundamentalState]] = {}
    for ticker, group in frame.groupby("ticker"):
        sample = group.iloc[0]
        entity = str(sample["entity_name"]) if "entity_name" in group.columns else ""
        if not fact_identity_matches(
            symbol=str(ticker),
            fact_cik=str(sample["cik_norm"]),
            fact_entity=entity,
            expected_cik=cik_of[str(ticker)],
            expected_title=titles.get(str(ticker), ""),
        ):
            continue
        revenue = _frame_rows(group, "revenue", REVENUE_CONCEPTS)
        shares = _frame_rows(group, "shares_outstanding", SHARE_CONCEPTS)
        income = _frame_rows(group, "operating_income", ("OperatingIncomeLoss",))
        filed_days = sorted({row["filed"] for row in revenue + shares + income})
        series: list[FundamentalState] = []
        for filed in filed_days:
            state = state_as_of(revenue, shares, income, filed)
            if state is None:
                continue
            if series and _same_state(series[-1], state):
                continue
            # Stamp with the filing that produced this state. ``state.filed`` only
            # tracks the newest revenue/share rows and can predate a restatement.
            series.append(replace(state, filed=filed))
        if series:
            states[canonical.get(str(ticker), str(ticker))] = series
    return FundamentalBook(
        states,
        symbols_with_facts=len(states),
        symbols_requested=len(canonical),
        symbols_with_cik=len(cik_of),
    )


def _same_state(left: FundamentalState, right: FundamentalState) -> bool:
    return (
        left.revenue_yoy == right.revenue_yoy
        and left.quarter_yoy == right.quarter_yoy
        and left.ttm_yoy == right.ttm_yoy
        and left.shares_yoy == right.shares_yoy
    )


def _frame_rows(group: Any, metric: str, concepts: Sequence[str]) -> list[dict[str, Any]]:
    subset = group[group["metric"] == metric]
    if "concept" in subset.columns:
        subset = subset[subset["concept"].isin(concepts)]
    rows: list[dict[str, Any]] = []
    for row in subset.itertuples(index=False):
        filed = _day(getattr(row, "filed", None))
        end = _day(getattr(row, "period_end", None))
        if filed is None or end is None:
            continue
        rows.append(
            {
                "end": end,
                "filed": filed,
                "value": getattr(row, "value"),
                "duration_days": getattr(row, "duration_days", None),
                "concept": getattr(row, "concept", ""),
            }
        )
    return rows
