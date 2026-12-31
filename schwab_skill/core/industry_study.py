"""Research-only monthly industry/group long-short study.

This module is isolated from scanner, scoring, exits, quality gates, backtest
production paths, orders, and plugin modes. It does not fetch paid data, call
Schwab, or claim promotion or profitability.

CSV input is a transparent monthly panel: date, group, return, and optional
publication-known clocks. Local cached sector ETF prices may be converted to
monthly returns and are labeled an ETF proxy. They are not a Fama-French
industry dataset.
"""

from __future__ import annotations

import csv
import json
import logging
import math
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd

LOG = logging.getLogger(__name__)

ENGINE_ID = "industry_study_v1"
QUINTILE_COUNT = 5
LONG_GROSS = 0.50
SHORT_GROSS = 0.50
SIGNAL_MOMENTUM = "momentum"
SIGNAL_ACCELERATION = "acceleration"
SIGNALS = (SIGNAL_MOMENTUM, SIGNAL_ACCELERATION)
SOURCE_CSV = "csv_monthly_panel"
SOURCE_ETF_PROXY = "local_sector_etf_proxy"
ETF_PRICE_FIELD = "close"
ETF_PRICE_BASIS = "split_adjusted_close"
_YEAR_MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
_DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_ISO_DATETIME_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?$")
ETF_PROXY_TICKERS = (
    "XLB",
    "XLC",
    "XLE",
    "XLF",
    "XLI",
    "XLK",
    "XLP",
    "XLRE",
    "XLU",
    "XLV",
    "XLY",
)
ETF_PROXY_NAMES = {
    "XLB": "Materials",
    "XLC": "Communication",
    "XLE": "Energy",
    "XLF": "Financials",
    "XLI": "Industrials",
    "XLK": "Technology",
    "XLP": "Consumer Staples",
    "XLRE": "Real Estate",
    "XLU": "Utilities",
    "XLV": "Healthcare",
    "XLY": "Consumer Disc",
}
REQUIRED_CSV_FIELDS = ("date", "group", "return")
PUBLICATION_FIELDS = ("publication_known", "known_as_of", "publication_date")
FRENCH_REDISTRIBUTION_NOTE = (
    "Kenneth French Data Library files are not bundled. The library permits "
    "academic-style use and forbids redistribution, including in distributed "
    "software. This engine will not download those files."
)
ETF_PROXY_CAVEAT = (
    "Local sector SPDR monthly returns are an ETF proxy for industry groups. "
    "They are not Fama-French 49 industry portfolios and not a certified "
    "point-in-time industry membership panel."
)
NO_IMPACT_CAVEAT = (
    "Trading costs apply to traded notional, including drift versus the prior "
    "book. No market-impact, locate, or borrow-availability model is assumed. "
    "Annual borrow is a flat charge on beginning short gross exposure."
)
TERMINAL_OPEN_CAVEAT = (
    "Terminal positions remain open at the end of the study window. Estimated "
    "liquidation cost is reported separately and is not charged in the baseline "
    "equity curve."
)
RESEARCH_ONLY_CAVEAT = (
    "Research only. Results are not a promotion, not a profitability claim, "
    "and not an input to live orders or plugin LIVE."
)


class IndustryStudyError(ValueError):
    """Fail-closed study error with a stable reason code."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


@dataclass(frozen=True)
class StudySpec:
    signal: str = SIGNAL_MOMENTUM
    lookback: int = 12
    skip: int = 1
    trading_cost_bps: float = 10.0
    annual_borrow_bps: float = 50.0
    start: str | None = None
    end: str | None = None
    as_of: str | None = None

    def validate(self) -> None:
        if self.signal not in SIGNALS:
            raise IndustryStudyError("unknown_signal", f"signal must be one of {SIGNALS}")
        if not isinstance(self.lookback, int) or isinstance(self.lookback, bool) or self.lookback < 1:
            raise IndustryStudyError("invalid_lookback", "lookback must be an integer >= 1")
        if not isinstance(self.skip, int) or isinstance(self.skip, bool) or self.skip < 0:
            raise IndustryStudyError("invalid_skip", "skip must be an integer >= 0")
        if self.trading_cost_bps < 0 or not math.isfinite(self.trading_cost_bps):
            raise IndustryStudyError("invalid_trading_cost", "trading_cost_bps must be a finite number >= 0")
        if self.annual_borrow_bps < 0 or not math.isfinite(self.annual_borrow_bps):
            raise IndustryStudyError("invalid_borrow", "annual_borrow_bps must be a finite number >= 0")


@dataclass(frozen=True)
class PanelRow:
    month_end: date
    group: str
    ret: float
    publication_known: date | None


def default_etf_cache_dir(repo_root: Path | None = None) -> Path:
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    return root / "data" / "eodhd" / "compact" / "eod_extra"


def parse_iso_date(value: Any, field: str) -> date:
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value
    text = "" if value is None else str(value).strip()
    if not text:
        raise IndustryStudyError("malformed_date", f"{field} is empty")
    year_month = _YEAR_MONTH_RE.fullmatch(text)
    if year_month:
        try:
            return month_end(date(int(year_month.group(1)), int(year_month.group(2)), 1))
        except ValueError as exc:
            raise IndustryStudyError("malformed_date", f"{field} is not a valid YYYY-MM value") from exc
    matched = _DATE_ONLY_RE.fullmatch(text) or _ISO_DATETIME_RE.fullmatch(text)
    if matched is None:
        raise IndustryStudyError("malformed_date", f"{field} is not an ISO date: {text}")
    try:
        parsed = date(int(matched.group(1)), int(matched.group(2)), int(matched.group(3)))
    except ValueError as exc:
        raise IndustryStudyError("malformed_date", f"{field} is not an ISO date: {text}") from exc
    if _ISO_DATETIME_RE.fullmatch(text):
        hour = int(matched.group(4))
        minute = int(matched.group(5))
        second = int(matched.group(6))
        if hour > 23 or minute > 59 or second > 59:
            raise IndustryStudyError("malformed_date", f"{field} is not an ISO date: {text}")
    return parsed


def month_end(value: date) -> date:
    if value.month == 12:
        nxt = date(value.year + 1, 1, 1)
    else:
        nxt = date(value.year, value.month + 1, 1)
    return nxt - timedelta(days=1)


def add_months(value: date, months: int) -> date:
    month_index = value.year * 12 + (value.month - 1) + months
    year, month0 = divmod(month_index, 12)
    return month_end(date(year, month0 + 1, 1))


def last_weekday(value: date) -> date:
    cursor = month_end(value)
    while cursor.weekday() >= 5:
        cursor -= timedelta(days=1)
    return cursor


def _finite_return(value: Any) -> float:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise IndustryStudyError("malformed_return", "return is missing")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise IndustryStudyError("malformed_return", f"return is not numeric: {value}") from exc
    if not math.isfinite(number):
        raise IndustryStudyError("malformed_return", f"return is not finite: {value}")
    return number


def _group_name(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        raise IndustryStudyError("malformed_group", "group is empty")
    return text


def _publication_value(row: Mapping[str, Any]) -> date | None:
    present = [field for field in PUBLICATION_FIELDS if field in row and str(row.get(field) or "").strip()]
    if not present:
        return None
    if len(present) > 1:
        values = {parse_iso_date(row[field], field) for field in present}
        if len(values) != 1:
            raise IndustryStudyError("conflicting_publication_known", "publication-known fields disagree")
    return parse_iso_date(row[present[0]], present[0])


def parse_monthly_rows(rows: Iterable[Mapping[str, Any]]) -> list[PanelRow]:
    parsed: list[PanelRow] = []
    seen: set[tuple[date, str]] = set()
    unknown_fields: set[str] = set()
    allowed = set(REQUIRED_CSV_FIELDS) | set(PUBLICATION_FIELDS) | {"source"}
    for index, raw in enumerate(rows, start=1):
        if not isinstance(raw, Mapping):
            raise IndustryStudyError("malformed_row", f"row {index} is not an object")
        missing = [field for field in REQUIRED_CSV_FIELDS if field not in raw]
        if missing:
            raise IndustryStudyError("missing_fields", f"row {index} missing {missing}")
        extra = [str(key) for key in raw.keys() if str(key) not in allowed]
        unknown_fields.update(extra)
        month = month_end(parse_iso_date(raw.get("date"), "date"))
        group = _group_name(raw.get("group"))
        ret = _finite_return(raw.get("return"))
        published = _publication_value(raw)
        key = (month, group)
        if key in seen:
            raise IndustryStudyError("duplicate_row", f"duplicate date/group {month.isoformat()} {group}")
        seen.add(key)
        parsed.append(PanelRow(month_end=month, group=group, ret=ret, publication_known=published))
    if unknown_fields:
        LOG.info("Ignoring unknown CSV fields: %s", sorted(unknown_fields))
    parsed.sort(key=lambda row: (row.month_end, row.group))
    return parsed


def load_monthly_csv(path: Path | str) -> tuple[list[PanelRow], dict[str, Any]]:
    csv_path = Path(path)
    if not csv_path.is_file():
        raise IndustryStudyError("missing_source", f"CSV not found: {csv_path}")
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise IndustryStudyError("malformed_csv", "CSV has no header")
        headers = [str(name).strip() for name in reader.fieldnames]
        missing = [field for field in REQUIRED_CSV_FIELDS if field not in headers]
        if missing:
            raise IndustryStudyError("missing_fields", f"CSV missing {missing}")
        rows = []
        for raw in reader:
            cleaned = {str(key).strip(): value for key, value in raw.items() if key is not None}
            rows.append(cleaned)
    panel = parse_monthly_rows(rows)
    source = {
        "kind": SOURCE_CSV,
        "path": str(csv_path),
        "label": "operator CSV monthly panel",
        "row_count": len(panel),
        "groups": sorted({row.group for row in panel}),
        "first_month": panel[0].month_end.isoformat() if panel else None,
        "last_month": panel[-1].month_end.isoformat() if panel else None,
        "etf_proxy": False,
        "french_industry_dataset": False,
    }
    return panel, source


def _read_price_frame(path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(path)
    if not isinstance(frame.index, pd.DatetimeIndex):
        if "Date" in frame.columns:
            frame = frame.set_index("Date")
        elif "date" in frame.columns:
            frame = frame.set_index("date")
        else:
            raise IndustryStudyError("malformed_price_cache", f"{path.name} has no date index")
    frame = frame.copy()
    frame.index = pd.to_datetime(frame.index)
    frame = frame.sort_index()
    if ETF_PRICE_FIELD not in frame.columns:
        raise IndustryStudyError("malformed_price_cache", f"{path.name} has no close column")
    closes = pd.to_numeric(frame[ETF_PRICE_FIELD], errors="coerce")
    closes = closes[closes.notna() & (closes > 0)]
    if closes.empty:
        raise IndustryStudyError("empty_price_cache", f"{path.name} has no usable closes")
    return closes.to_frame("close")


def _monthly_returns_from_closes(closes: pd.Series, ticker: str) -> list[PanelRow]:
    if closes.empty:
        return []
    last_bar = closes.index.max().date()
    monthly = closes.groupby(closes.index.to_period("M")).last()
    rows: list[PanelRow] = []
    periods = list(monthly.index)
    for idx in range(1, len(periods)):
        period = periods[idx]
        month = month_end(date(period.year, period.month, 1))
        # Drop a trailing incomplete month: last bar must reach the month's last weekday
        # unless a later month already exists in the series.
        if idx == len(periods) - 1 and last_bar < last_weekday(month):
            LOG.info("Dropping incomplete trailing month %s for %s", month.isoformat(), ticker)
            break
        prev_close = float(monthly.iloc[idx - 1])
        close = float(monthly.iloc[idx])
        if prev_close <= 0 or close <= 0:
            raise IndustryStudyError("malformed_price_cache", f"{ticker} has a non-positive month-end close")
        rows.append(
            PanelRow(
                month_end=month,
                group=ticker,
                ret=(close / prev_close) - 1.0,
                publication_known=month,
            )
        )
    return rows


def load_local_sector_etf_monthly(
    cache_dir: Path | str | None = None,
    tickers: Sequence[str] = ETF_PROXY_TICKERS,
) -> tuple[list[PanelRow], dict[str, Any]]:
    root = Path(cache_dir) if cache_dir is not None else default_etf_cache_dir()
    if not root.is_dir():
        raise IndustryStudyError("missing_source", f"ETF cache directory not found: {root}")
    panel: list[PanelRow] = []
    files: list[dict[str, Any]] = []
    missing: list[str] = []
    for ticker in tickers:
        path = root / f"{ticker}.parquet"
        if not path.is_file():
            missing.append(ticker)
            continue
        closes = _read_price_frame(path)["close"]
        rows = _monthly_returns_from_closes(closes, ticker)
        if not rows:
            missing.append(ticker)
            continue
        panel.extend(rows)
        files.append(
            {
                "ticker": ticker,
                "name": ETF_PROXY_NAMES.get(ticker, ticker),
                "path": str(path),
                "first_bar": closes.index.min().date().isoformat(),
                "last_bar": closes.index.max().date().isoformat(),
                "monthly_rows": len(rows),
                "first_month": rows[0].month_end.isoformat(),
                "last_month": rows[-1].month_end.isoformat(),
            }
        )
    if not panel:
        raise IndustryStudyError("missing_source", f"no usable sector ETF monthly series in {root}")
    panel.sort(key=lambda row: (row.month_end, row.group))
    source = {
        "kind": SOURCE_ETF_PROXY,
        "path": str(root),
        "label": "ETF proxy",
        "etf_proxy": True,
        "french_industry_dataset": False,
        "price_field": ETF_PRICE_FIELD,
        "price_basis": ETF_PRICE_BASIS,
        "tickers_loaded": [item["ticker"] for item in files],
        "tickers_missing": missing,
        "files": files,
        "row_count": len(panel),
        "groups": sorted({row.group for row in panel}),
        "first_month": min(row.month_end for row in panel).isoformat(),
        "last_month": max(row.month_end for row in panel).isoformat(),
        "caveat": ETF_PROXY_CAVEAT,
    }
    return panel, source


def _validate_panel_rows(panel: Sequence[PanelRow]) -> None:
    seen: set[tuple[date, str]] = set()
    for index, row in enumerate(panel, start=1):
        if not isinstance(row, PanelRow):
            raise IndustryStudyError("malformed_row", f"row {index} is not a PanelRow")
        if not isinstance(row.month_end, date):
            raise IndustryStudyError("malformed_date", f"row {index} month_end is not a date")
        if row.month_end != month_end(row.month_end):
            raise IndustryStudyError(
                "malformed_date",
                f"row {index} month_end {row.month_end.isoformat()} is not a calendar month-end",
            )
        group = _group_name(row.group)
        _finite_return(row.ret)
        if row.publication_known is not None and not isinstance(row.publication_known, date):
            raise IndustryStudyError("malformed_date", f"row {index} publication_known is not a date")
        key = (row.month_end, group)
        if key in seen:
            raise IndustryStudyError("duplicate_row", f"duplicate date/group {row.month_end.isoformat()} {group}")
        seen.add(key)


def _require_consecutive_calendar_months(months: Sequence[date]) -> None:
    for left, right in zip(months, months[1:]):
        expected = add_months(left, 1)
        if right != expected:
            raise IndustryStudyError(
                "missing_month",
                f"global calendar gap after {left.isoformat()}; expected {expected.isoformat()} "
                f"but next month is {right.isoformat()}",
            )


def _index_panel(panel: Sequence[PanelRow]) -> dict[date, dict[str, PanelRow]]:
    indexed: dict[date, dict[str, PanelRow]] = {}
    for row in panel:
        bucket = indexed.setdefault(row.month_end, {})
        if row.group in bucket:
            raise IndustryStudyError(
                "duplicate_row",
                f"duplicate date/group {row.month_end.isoformat()} {row.group}",
            )
        bucket[row.group] = row
    return indexed


def _known_by(row: PanelRow, as_of: date) -> bool:
    known = row.publication_known or row.month_end
    return known <= as_of and row.month_end <= as_of


def _window_months(formation: date, lookback: int, skip: int) -> list[date]:
    last = add_months(formation, -skip)
    first = add_months(last, -(lookback - 1))
    months = []
    cursor = first
    while cursor <= last:
        months.append(cursor)
        cursor = add_months(cursor, 1)
    return months


def _compound(returns: Sequence[float]) -> float:
    wealth = 1.0
    for ret in returns:
        wealth *= 1.0 + ret
    return wealth - 1.0


def _signal_for_group(
    indexed: Mapping[date, Mapping[str, PanelRow]],
    group: str,
    formation: date,
    spec: StudySpec,
) -> float | None:
    recent_months = _window_months(formation, spec.lookback, spec.skip)
    recent: list[float] = []
    for month in recent_months:
        row = indexed.get(month, {}).get(group)
        if row is None or not _known_by(row, formation):
            return None
        recent.append(row.ret)
    recent_mom = _compound(recent)
    if spec.signal == SIGNAL_MOMENTUM:
        return recent_mom
    prior_skip = spec.skip + spec.lookback
    prior_months = _window_months(formation, spec.lookback, prior_skip)
    prior: list[float] = []
    for month in prior_months:
        row = indexed.get(month, {}).get(group)
        if row is None or not _known_by(row, formation):
            return None
        prior.append(row.ret)
    return recent_mom - _compound(prior)


def _eligible_groups(
    indexed: Mapping[date, Mapping[str, PanelRow]],
    formation: date,
    spec: StudySpec,
    universe: Sequence[str],
) -> dict[str, float]:
    scores: dict[str, float] = {}
    for group in universe:
        score = _signal_for_group(indexed, group, formation, spec)
        if score is not None and math.isfinite(score):
            scores[group] = score
    return scores


def _quintile_books(scores: Mapping[str, float]) -> tuple[list[str], list[str]] | None:
    n = len(scores)
    bucket = n // QUINTILE_COUNT
    if bucket < 1:
        return None
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    longs = [group for group, _ in ranked[:bucket]]
    shorts = [group for group, _ in sorted(scores.items(), key=lambda item: (item[1], item[0]))[:bucket]]
    if set(longs) & set(shorts):
        return None
    return longs, shorts


def _target_weights(longs: Sequence[str], shorts: Sequence[str]) -> dict[str, float]:
    weights: dict[str, float] = {}
    long_w = LONG_GROSS / len(longs)
    short_w = -SHORT_GROSS / len(shorts)
    for group in longs:
        weights[group] = long_w
    for group in shorts:
        weights[group] = short_w
    return weights


def _gross_exposure(weights: Mapping[str, float]) -> float:
    return float(sum(abs(weight) for weight in weights.values()))


def _net_exposure(weights: Mapping[str, float]) -> float:
    return float(sum(weights.values()))


def _short_gross(weights: Mapping[str, float]) -> float:
    return float(sum(-weight for weight in weights.values() if weight < 0))


def _turnover(target: Mapping[str, float], drifted: Mapping[str, float]) -> float:
    names = set(target) | set(drifted)
    return float(sum(abs(target.get(name, 0.0) - drifted.get(name, 0.0)) for name in names))


def _apply_returns(
    weights: Mapping[str, float],
    month_rows: Mapping[str, PanelRow],
    holding_month: date,
    as_of: date,
) -> tuple[float, dict[str, float]]:
    if not weights:
        return 0.0, {}
    pnl = 0.0
    grown: dict[str, float] = {}
    for group, weight in weights.items():
        row = month_rows.get(group)
        if row is None or not _known_by(row, as_of):
            raise IndustryStudyError(
                "missing_selected_return",
                f"selected group {group} missing return for {holding_month.isoformat()}",
            )
        pnl += weight * row.ret
        grown[group] = weight * (1.0 + row.ret)
    nav = 1.0 + pnl
    if nav <= 0 or not math.isfinite(nav):
        raise IndustryStudyError("nav_non_positive", f"book NAV is non-positive after {holding_month.isoformat()}")
    drifted = {group: value / nav for group, value in grown.items()}
    return pnl, drifted


def _cagr(equity: float, n_months: int) -> float | None:
    if n_months <= 0 or equity <= 0:
        return None
    return equity ** (12.0 / n_months) - 1.0


def _max_drawdown(equity_curve: Sequence[float]) -> float | None:
    if not equity_curve:
        return None
    peak = equity_curve[0]
    max_dd = 0.0
    for value in equity_curve:
        if value > peak:
            peak = value
        if peak > 0:
            drawdown = (peak - value) / peak
            if drawdown > max_dd:
                max_dd = drawdown
    return max_dd


def _empty_result(
    spec: StudySpec,
    source: Mapping[str, Any],
    status: str,
    reason: str,
    detail: str,
) -> dict[str, Any]:
    return {
        "ok": False,
        "status": status,
        "reason": reason,
        "detail": detail,
        "engine": ENGINE_ID,
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "spec": asdict(spec),
        "source": dict(source),
        "months": [],
        "summary": {
            "n_months": 0,
            "cagr_gross": None,
            "cagr_net": None,
            "max_drawdown_net": None,
            "ending_equity_gross": None,
            "ending_equity_net": None,
            "mean_turnover": None,
            "terminal_positions_open": None,
            "terminal_open_gross": None,
            "terminal_estimated_liquidation_turnover": None,
            "terminal_estimated_liquidation_cost": None,
            "terminal_liquidation_charged": None,
            "ending_equity_net_after_estimated_close": None,
        },
        "caveats": _caveats(source),
    }


def _caveats(source: Mapping[str, Any]) -> list[str]:
    caveats = [RESEARCH_ONLY_CAVEAT, NO_IMPACT_CAVEAT, TERMINAL_OPEN_CAVEAT, FRENCH_REDISTRIBUTION_NOTE]
    if source.get("etf_proxy"):
        caveats.insert(0, ETF_PROXY_CAVEAT)
    caveats.append(
        "Benchmark comparisons are omitted unless a separately labeled series is supplied. "
        "Equal-weight eligible-group returns are descriptive only."
    )
    return caveats


def run_industry_study(
    panel: Sequence[PanelRow],
    spec: StudySpec | None = None,
    source: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    spec = spec or StudySpec()
    source_payload = dict(source or {"kind": "in_memory_panel", "etf_proxy": False, "french_industry_dataset": False})
    try:
        spec.validate()
        if not panel:
            raise IndustryStudyError("empty_panel", "monthly panel is empty")
        _validate_panel_rows(panel)
        start = month_end(parse_iso_date(spec.start, "start")) if spec.start else None
        end = month_end(parse_iso_date(spec.end, "end")) if spec.end else None
        as_of = parse_iso_date(spec.as_of, "as_of") if spec.as_of else max(row.month_end for row in panel)
        if start and end and start > end:
            raise IndustryStudyError("invalid_range", "start is after end")
        indexed = _index_panel(panel)
        universe = sorted({row.group for row in panel})
        months = sorted(month for month in indexed if month <= as_of)
        if end:
            months = [month for month in months if month <= end]
        if len(months) < 2:
            raise IndustryStudyError("insufficient_history", "need at least two monthly dates")
        _require_consecutive_calendar_months(months)
        month_set = set(months)

        warmup = spec.lookback + spec.skip
        if spec.signal == SIGNAL_ACCELERATION:
            warmup = (2 * spec.lookback) + spec.skip

        drifted: dict[str, float] = {}
        equity_gross = 1.0
        equity_net = 1.0
        equity_curve = [1.0]
        records: list[dict[str, Any]] = []
        trading_started = False

        for formation in months:
            holding = add_months(formation, 1)
            if holding not in month_set:
                continue
            if start and holding < start:
                continue
            history_months = [month for month in months if month <= formation]
            if len(history_months) < warmup:
                continue
            scores = _eligible_groups(indexed, formation, spec, universe)
            books = _quintile_books(scores)
            insufficient = books is None
            if insufficient:
                target: dict[str, float] = {}
                longs: list[str] = []
                shorts: list[str] = []
                action = "cash_insufficient_groups"
            else:
                longs, shorts = books
                target = _target_weights(longs, shorts)
                action = "rebalance"
            if not trading_started and insufficient:
                # Stay in warmup cash until the first month that can form quintiles
                # and still lies inside the requested holding range.
                continue
            trading_started = True
            turnover = _turnover(target, drifted)
            trading_cost = turnover * (spec.trading_cost_bps / 10000.0)
            borrow_cost = _short_gross(target) * (spec.annual_borrow_bps / 10000.0) / 12.0
            gross_ret, drifted = _apply_returns(target, indexed.get(holding, {}), holding, as_of)
            net_ret = gross_ret - trading_cost - borrow_cost
            equity_gross *= 1.0 + gross_ret
            equity_net *= 1.0 + net_ret
            equity_curve.append(equity_net)
            eligible_rets = []
            for group in scores:
                row = indexed.get(holding, {}).get(group)
                if row is not None and _known_by(row, as_of):
                    eligible_rets.append(row.ret)
            benchmark = (sum(eligible_rets) / len(eligible_rets)) if eligible_rets else None
            records.append(
                {
                    "formation_date": formation.isoformat(),
                    "holding_date": holding.isoformat(),
                    "action": action,
                    "eligible_count": len(scores),
                    "eligible_groups": sorted(scores),
                    "signals": {group: scores[group] for group in sorted(scores)},
                    "longs": longs,
                    "shorts": shorts,
                    "weights": {group: target[group] for group in sorted(target)},
                    "gross_exposure": _gross_exposure(target),
                    "net_exposure": _net_exposure(target),
                    "turnover": turnover,
                    "trading_cost": trading_cost,
                    "borrow_cost": borrow_cost,
                    "gross_return": gross_ret,
                    "net_return": net_ret,
                    "equity_gross": equity_gross,
                    "equity_net": equity_net,
                    "benchmark_equal_weight_eligible": benchmark,
                    "benchmark_caveat": "Equal-weight eligible groups at formation; not a promotion benchmark.",
                }
            )

        if not records:
            return _empty_result(
                spec,
                source_payload,
                "empty",
                "no_trading_months",
                "No holding month had enough history and eligible groups inside the requested range.",
            )

        n_months = len(records)
        turnovers = [row["turnover"] for row in records]
        terminal_open_gross = _gross_exposure(drifted)
        terminal_liquidation_turnover = _turnover({}, drifted)
        terminal_liquidation_cost = terminal_liquidation_turnover * (spec.trading_cost_bps / 10000.0)
        equity_net_after_estimated_close = equity_net * (1.0 - terminal_liquidation_cost)
        return {
            "ok": True,
            "status": "complete",
            "reason": None,
            "detail": None,
            "engine": ENGINE_ID,
            "research_only": True,
            "promotion": False,
            "profitability_claim": False,
            "spec": asdict(spec),
            "source": source_payload,
            "months": records,
            "summary": {
                "n_months": n_months,
                "first_holding_date": records[0]["holding_date"],
                "last_holding_date": records[-1]["holding_date"],
                "cagr_gross": _cagr(equity_gross, n_months),
                "cagr_net": _cagr(equity_net, n_months),
                "max_drawdown_net": _max_drawdown(equity_curve),
                "ending_equity_gross": equity_gross,
                "ending_equity_net": equity_net,
                "mean_turnover": sum(turnovers) / n_months,
                "cash_months": sum(1 for row in records if row["action"] == "cash_insufficient_groups"),
                "terminal_positions_open": True,
                "terminal_open_gross": terminal_open_gross,
                "terminal_estimated_liquidation_turnover": terminal_liquidation_turnover,
                "terminal_estimated_liquidation_cost": terminal_liquidation_cost,
                "terminal_liquidation_charged": False,
                "ending_equity_net_after_estimated_close": equity_net_after_estimated_close,
            },
            "caveats": _caveats(source_payload),
        }
    except IndustryStudyError as exc:
        LOG.warning("Industry study failed closed: %s", exc.detail)
        return _empty_result(spec, source_payload, "failed", exc.reason, exc.detail)


def export_result_json(result: Mapping[str, Any], path: Path | str) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(result)
    payload["exported_research_only"] = True
    payload["promotion"] = False
    payload["profitability_claim"] = False
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return out


def ui_contract() -> dict[str, Any]:
    """Stable field contract for a later Research UI integration."""
    return {
        "engine": ENGINE_ID,
        "research_only": True,
        "promotion": False,
        "controls": [
            {"id": "dataset", "label": "Monthly dataset", "values": ["csv", "local_sector_etf_proxy"]},
            {"id": "signal", "label": "Signal", "values": list(SIGNALS)},
            {"id": "lookback", "label": "Lookback months", "type": "integer", "min": 1},
            {"id": "skip", "label": "Skip months", "type": "integer", "min": 0},
            {"id": "trading_cost_bps", "label": "Trading cost bps", "type": "number", "min": 0},
            {"id": "annual_borrow_bps", "label": "Annual borrow bps", "type": "number", "min": 0},
            {"id": "start", "label": "Start", "type": "month"},
            {"id": "end", "label": "End", "type": "month"},
        ],
        "result_fields": [
            "ok",
            "status",
            "reason",
            "source.label",
            "source.etf_proxy",
            "months[].holding_date",
            "months[].weights",
            "months[].turnover",
            "months[].gross_return",
            "months[].net_return",
            "summary.cagr_net",
            "summary.max_drawdown_net",
            "summary.terminal_open_gross",
            "summary.terminal_estimated_liquidation_cost",
            "summary.terminal_liquidation_charged",
            "caveats",
        ],
        "display_rules": [
            "Show ETF proxy when source.etf_proxy is true.",
            "Show Unknown for null metrics; do not coerce missing to zero.",
            "Show fail-closed reason verbatim.",
            "Never label the study promoted, profitable, or live-ready.",
            "Keep terminal positions open in the baseline curve; show estimated liquidation separately.",
        ],
    }
