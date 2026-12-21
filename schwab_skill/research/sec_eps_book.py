"""Point-in-time earnings-per-share growth from SEC companyfacts (research only).

O'Neil's C (current quarterly EPS growth) and A (annual EPS growth) need EPS as it
was known on the signal date. Every XBRL fact carries the date it was filed, so a
value is usable only on and after that date, and a later restatement replaces an
earlier value only from its own filing date.

Quarters come from 3-month facts in 10-Q/10-K filings. A fiscal Q4 is rarely
reported on its own, so it is derived as the full-year value minus the 9-month
year-to-date value (or minus the three reported quarters) for the same fiscal year.
EPS is not strictly additive when the share count moves; the derived Q4 is an
approximation and is flagged as derived.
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

EPS_CONCEPTS = ("EarningsPerShareDiluted", "EarningsPerShareBasic")
FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT", "10-QT")
QUARTER_DAYS = (70, 110)
NINE_MONTH_DAYS = (250, 300)
YEAR_DAYS = (340, 390)
MAX_QUARTER_AGE_DAYS = 200


def extract_eps_facts(zip_path: Path, ciks: Iterable[str]) -> pd.DataFrame:
    """Rows ``cik, concept, start, end, value, filed, form`` for the requested CIKs."""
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
            gaap = (payload.get("facts") or {}).get("us-gaap") or {}
            for concept in EPS_CONCEPTS:
                units = (gaap.get(concept) or {}).get("units") or {}
                for fact in units.get("USD/shares") or []:
                    form = str(fact.get("form") or "")
                    if form not in FORMS or not fact.get("start") or not fact.get("end") or not fact.get("filed"):
                        continue
                    rows.append(
                        {
                            "cik": cik,
                            "concept": concept,
                            "start": fact["start"],
                            "end": fact["end"],
                            "value": fact.get("val"),
                            "filed": fact["filed"],
                            "form": form,
                        }
                    )
    frame = pd.DataFrame(rows, columns=["cik", "concept", "start", "end", "value", "filed", "form"])
    if not frame.empty:
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        frame = frame.dropna(subset=["value"])
    return frame


@dataclass(frozen=True)
class EpsState:
    """What was knowable after one filing date."""

    filed: date
    latest_end: date
    quarter_eps: float
    quarter_yoy: float | None
    prior_quarter_eps: float | None
    ttm_eps: float | None
    prior_ttm_eps: float | None
    derived_q4: bool


def _d(text: Any) -> date:
    return date.fromisoformat(str(text)[:10])


def _span(start: date, end: date) -> int:
    return (end - start).days


def _year_ago(points: Mapping[date, float], end: date) -> tuple[date, float] | None:
    target = end - timedelta(days=365)
    best: tuple[date, float] | None = None
    best_gap = 21
    for other, value in points.items():
        gap = abs((other - target).days)
        if gap < best_gap:
            best, best_gap = (other, value), gap
    return best


def quarters_from_facts(facts: Sequence[Mapping[str, Any]]) -> tuple[dict[date, float], set[date]]:
    """Quarter end -> EPS from the latest filing of each period, plus derived-Q4 ends.

    Diluted EPS wins over basic for the same period.
    """
    latest: dict[tuple[str, date, date], tuple[date, float]] = {}
    for row in facts:
        key = (str(row["concept"]), _d(row["start"]), _d(row["end"]))
        filed = _d(row["filed"])
        prev = latest.get(key)
        if prev is None or filed >= prev[0]:
            latest[key] = (filed, float(row["value"]))
    by_period: dict[tuple[date, date], float] = {}
    for concept in reversed(EPS_CONCEPTS):
        for (name, start, end), (_filed, value) in latest.items():
            if name == concept:
                by_period[(start, end)] = value
    quarters: dict[date, float] = {}
    for (start, end), value in by_period.items():
        if QUARTER_DAYS[0] <= _span(start, end) <= QUARTER_DAYS[1]:
            quarters[end] = value
    derived: set[date] = set()
    for (start, end), year_value in by_period.items():
        if not (YEAR_DAYS[0] <= _span(start, end) <= YEAR_DAYS[1]) or end in quarters:
            continue
        nine = [
            v
            for (s, e), v in by_period.items()
            if abs((s - start).days) <= 7
            and NINE_MONTH_DAYS[0] <= _span(s, e) <= NINE_MONTH_DAYS[1]
            and 70 <= (end - e).days <= 110
        ]
        if nine:
            quarters[end] = year_value - nine[0]
            derived.add(end)
            continue
        inside = sorted(e for e in quarters if start < e < end and e not in derived)
        if len(inside) == 3:
            quarters[end] = year_value - sum(quarters[e] for e in inside)
            derived.add(end)
    return quarters, derived


def _ttm(quarters: Mapping[date, float], end: date) -> float | None:
    ends = sorted(e for e in quarters if e <= end)
    if len(ends) < 4:
        return None
    last4 = ends[-4:]
    if (last4[-1] - last4[0]).days > 300:
        return None
    return float(sum(quarters[e] for e in last4))


def state_from_facts(facts: Sequence[Mapping[str, Any]], filed: date) -> EpsState | None:
    quarters, derived = quarters_from_facts(facts)
    if not quarters:
        return None
    latest_end = max(quarters)
    current = quarters[latest_end]
    prior = _year_ago(quarters, latest_end)
    prior_value = prior[1] if prior else None
    yoy = None
    if prior_value is not None and prior_value > 0:
        yoy = current / prior_value - 1.0
    ttm = _ttm(quarters, latest_end)
    prior_ttm = _ttm(quarters, prior[0]) if prior else None
    return EpsState(
        filed=filed,
        latest_end=latest_end,
        quarter_eps=float(current),
        quarter_yoy=yoy,
        prior_quarter_eps=prior_value,
        ttm_eps=ttm,
        prior_ttm_eps=prior_ttm,
        derived_q4=latest_end in derived,
    )


class EpsBook:
    """Symbol -> EPS state as of a date, using only facts filed on or before it."""

    def __init__(self, states: Mapping[str, list[EpsState]]) -> None:
        self._states = {k: sorted(v, key=lambda s: s.filed) for k, v in states.items() if v}
        self._filed = {k: [s.filed for s in v] for k, v in self._states.items()}

    @property
    def symbols(self) -> frozenset[str]:
        return frozenset(self._states)

    def as_of(self, symbol: str, day: date) -> EpsState | None:
        filed = self._filed.get(symbol)
        if not filed:
            return None
        i = bisect.bisect_right(filed, day) - 1
        if i < 0:
            return None
        state = self._states[symbol][i]
        if (day - state.latest_end).days > MAX_QUARTER_AGE_DAYS:
            return None
        return state


def build_eps_book(facts: pd.DataFrame, code_by_cik: Mapping[str, Sequence[str]]) -> EpsBook:
    states: dict[str, list[EpsState]] = {}
    for cik, group in facts.groupby("cik"):
        codes = code_by_cik.get(str(cik)) or []
        if not codes:
            continue
        records = group.to_dict("records")
        records.sort(key=lambda r: str(r["filed"]))
        timeline: list[EpsState] = []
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
    return EpsBook(states)


def oneil_c_a_status(state: EpsState | None, *, c_min: float = 0.25) -> str:
    """``pass``, ``fail`` or ``missing`` for O'Neil's C and A on one state.

    C: latest-quarter EPS is positive and up at least ``c_min`` on the same quarter a
    year earlier (a loss turning into a profit counts as growth). A: trailing-four-quarter
    EPS is positive and above the trailing four quarters a year earlier.
    """
    if state is None or state.prior_quarter_eps is None or state.ttm_eps is None or state.prior_ttm_eps is None:
        return "missing"
    if state.quarter_eps <= 0.0:
        return "fail"
    if state.prior_quarter_eps > 0.0 and (state.quarter_yoy is None or state.quarter_yoy < c_min - 1e-12):
        return "fail"
    if state.ttm_eps <= 0.0 or state.ttm_eps <= state.prior_ttm_eps:
        return "fail"
    return "pass"
