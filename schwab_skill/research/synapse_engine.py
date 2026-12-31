"""Deterministic, point-in-time cross-stream synapse detector.

Research and display only. Every finding cites the exact input numbers and
dates that fired a named rule. Missing streams fail closed with a coverage
note. This module never places orders, never fetches paid data, and never
claims proven alpha.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

LOG = logging.getLogger(__name__)

SCHEMA_ID = "synapse_engine_v1"
HONESTY_NOTICE = (
    "Observational cross-stream pattern for thesis research only — NOT proven alpha; "
    "test in Signal Lab and track in Catalyst Journal."
)
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BENCH_FALLBACK = ("NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM")

# Transparent rule thresholds. Every finding copies the measured values beside these.
HEAVY_UP_DOWN_RATIO = 1.25
ACCUMULATION_VOLUME_RATIO = 1.20
POSITIVE_VOLUME_RATIO = 1.00
CLUSTER_BUY_WINDOW_DAYS = 30
CLUSTER_BUY_MIN_INSIDERS = 2
SHORT_INTEREST_DROP_PCT = 15.0
DILUTION_YOY_PCT = 10.0
EXTENDED_ABOVE_SMA50_PCT = 20.0
HEAVY_SALE_USD = 250_000.0
MATERIAL_EVENT_SEVERITY = 3
MATERIAL_EVENT_LOOKBACK_DAYS = 30
QUIET_MOVE_ABS_20D_PCT = 8.0
UPCOMING_CATALYST_DAYS = 45
BREAKOUT_LOOKBACK = 20
FLOW_WINDOW = 20
VOLUME_SHORT = 10
VOLUME_LONG = 50
SMA_WINDOW = 50
RISING_RATIO_SHORT = 10

TIER1_TOKENS = (
    "pdufa",
    "phase 3",
    "phase iii",
    "fda approval",
    "buyout",
    "merger agreement",
    "tender offer",
)
TIER2_TOKENS = (
    "earnings",
    "guidance",
    "phase 2",
    "phase ii",
    "contract award",
    "customer win",
)

RULE_IDS = (
    "multi_stream_inflection_convergence",
    "insider_and_flow_alignment",
    "short_covering_momentum",
    "dilution_vs_price_conflict",
    "insider_selling_into_strength",
    "filing_catalyst_quiet_accumulation",
)


@dataclass
class StreamEvidence:
    """One cached stream for a ticker, with an as-of stamp or a fail-closed note."""

    stream: str
    status: str
    as_of: str | None
    source: str | None
    values: dict[str, Any] = field(default_factory=dict)
    coverage_note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SynapseFinding:
    """One transparent convergence, divergence, or watch."""

    symbol: str
    kind: str
    title: str
    summary: str
    streams_involved: list[str]
    as_of_by_stream: dict[str, str | None]
    score_components: dict[str, Any]
    caveat: str
    ticker_hub_url: str
    rule_id: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def skill_root(skill_dir: Path | None = None) -> Path:
    env = (os.getenv("SYNAPSE_SKILL_DIR") or "").strip()
    if skill_dir is not None:
        return Path(skill_dir)
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[1]


def parse_as_of(value: str | None) -> str | None:
    if value is None or str(value).strip() == "":
        from core.point_in_time import market_today

        return market_today()
    text = str(value).strip()[:10]
    if not DATE_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def normalize_symbol(symbol: str) -> str | None:
    text = str(symbol or "").upper().strip()
    if not TICKER_RE.fullmatch(text):
        return None
    return text


def ticker_hub_url(symbol: str) -> str:
    return f"/?screen=ticker&symbol={symbol}"


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "date"):
        try:
            return value.date().isoformat()
        except Exception:
            pass
    text = str(value).strip()
    if len(text) >= 10 and DATE_RE.fullmatch(text[:10]):
        return text[:10]
    return None


def _missing(stream: str, note: str) -> StreamEvidence:
    return StreamEvidence(
        stream=stream,
        status="missing",
        as_of=None,
        source=None,
        values={},
        coverage_note=note,
    )


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Synapse cache read failed for %s: %s", path.name, exc)
        return None
    return payload if isinstance(payload, dict) else None


def _cache_candidates(root: Path, folders: tuple[str, ...], symbol: str) -> list[Path]:
    names = (f"{symbol}.json", f"{symbol.upper()}.json")
    out: list[Path] = []
    env_map = {
        "short_interest": "SYNAPSE_SHORT_INTEREST_DIR",
        "insiders": "SYNAPSE_INSIDERS_DIR",
        "fundamentals": "SYNAPSE_FUNDAMENTALS_DIR",
        "catalysts": "SYNAPSE_CATALYSTS_DIR",
    }
    for folder in folders:
        env_key = env_map.get(folder)
        if env_key:
            override = (os.getenv(env_key) or "").strip()
            if override:
                for name in names:
                    out.append(Path(override) / name)
        for name in names:
            out.append(root / "data" / "platform_cache" / folder / name)
            out.append(root / ".platform_cache" / folder / name)
        shared = _shared_cache_root()
        if shared is not None:
            for sub in _SHARED_LAYOUT.get(folder, (folder,)):
                for name in names:
                    out.append(shared / sub / name)
    return out


_SHARED_LAYOUT = {
    "short_interest": ("short_interest",),
    "insiders": ("secdata/insiders", "insiders"),
    "fundamentals": ("secdata/fundamentals", "fundamentals"),
    "catalysts": ("catalysts",),
}


def _shared_cache_root() -> Path | None:
    """The one platform cache root (TRADINGBOT_PLATFORM_DATA_DIR or ~/.tradingbot/platform_data)."""
    try:
        from core.platform_data import platform_data_dir

        return platform_data_dir()
    except Exception:
        return None


def _first_json(paths: list[Path]) -> tuple[dict[str, Any] | None, str | None]:
    for path in paths:
        payload = _read_json(path)
        if payload is not None:
            return payload, path.name
    return None, None


def _optional_import(module_name: str) -> Any | None:
    try:
        return __import__(module_name, fromlist=["*"])
    except Exception:
        return None


def load_price_stream(
    symbol: str,
    *,
    as_of: str,
    skill_dir: Path,
    fixture_dir: Path | None = None,
) -> StreamEvidence:
    from core.filing_intel.prices import load_daily_bars_with_source

    fixture = fixture_dir
    if fixture is None:
        env_fixture = (os.getenv("SYNAPSE_FIXTURE_DIR") or "").strip()
        fixture = Path(env_fixture) if env_fixture else None
    try:
        bars, source = load_daily_bars_with_source(
            symbol,
            skill_dir=skill_dir,
            as_of=as_of,
            fixture_dir=fixture,
            allow_fetch=False,
        )
    except Exception as exc:
        LOG.warning("Price stream failed for %s: %s", symbol, exc)
        return _missing("price", "no data yet: daily bar cache unreadable")
    if bars is None or bars.empty:
        return _missing("price", "no data yet: no cached daily bars on or before as_of")
    metrics = price_metrics(bars)
    if metrics.get("close") is None:
        return _missing("price", "no data yet: cached bars lack a usable close")
    last = _iso(bars.index[-1])
    metrics["bar_count"] = int(len(bars))
    metrics["last_bar_date"] = last
    return StreamEvidence(
        stream="price",
        status="ok",
        as_of=last,
        source=source or "local_bar_cache",
        values=metrics,
        coverage_note=None,
    )


def price_metrics(bars: pd.DataFrame) -> dict[str, Any]:
    """Compute SMA, volume, breakout, and return stats from completed bars."""
    frame = bars.copy()
    close = pd.to_numeric(frame["close"], errors="coerce")
    high = pd.to_numeric(frame["high"], errors="coerce") if "high" in frame.columns else close
    volume = pd.to_numeric(frame["volume"], errors="coerce") if "volume" in frame.columns else pd.Series(dtype=float)
    last_close = _finite(close.iloc[-1]) if len(close) else None
    sma50 = _finite(close.iloc[-SMA_WINDOW:].mean()) if len(close) >= SMA_WINDOW else None
    pct_above_sma50 = None
    if last_close is not None and sma50 not in (None, 0):
        pct_above_sma50 = (last_close / sma50 - 1.0) * 100.0
    vol_short = _finite(volume.iloc[-VOLUME_SHORT:].mean()) if len(volume) >= VOLUME_SHORT else None
    vol_long = _finite(volume.iloc[-VOLUME_LONG:].mean()) if len(volume) >= VOLUME_LONG else None
    volume_ratio = None
    if vol_short is not None and vol_long not in (None, 0):
        volume_ratio = vol_short / vol_long
    up_down_20 = _up_down_ratio(close, volume, FLOW_WINDOW)
    up_down_10 = _up_down_ratio(close, volume, RISING_RATIO_SHORT)
    prior_up_down_10 = None
    if len(close) >= RISING_RATIO_SHORT * 2:
        prior_up_down_10 = _up_down_ratio(
            close.iloc[:-RISING_RATIO_SHORT], volume.iloc[:-RISING_RATIO_SHORT], RISING_RATIO_SHORT
        )
    ret_20d = None
    if last_close is not None and len(close) > 20:
        prior = _finite(close.iloc[-21])
        if prior not in (None, 0):
            ret_20d = (last_close / prior - 1.0) * 100.0
    prior_high_20 = None
    breakout = False
    if len(high) > BREAKOUT_LOOKBACK:
        prior_high_20 = _finite(high.iloc[-(BREAKOUT_LOOKBACK + 1) : -1].max())
        if last_close is not None and prior_high_20 is not None:
            breakout = last_close > prior_high_20
    accumulation = (
        up_down_20 is not None
        and volume_ratio is not None
        and up_down_20 >= HEAVY_UP_DOWN_RATIO
        and volume_ratio >= ACCUMULATION_VOLUME_RATIO
    )
    rising_up_down = (
        up_down_10 is not None and prior_up_down_10 is not None and up_down_10 > prior_up_down_10 and up_down_10 >= 1.10
    )
    return {
        "close": last_close,
        "sma50": sma50,
        "pct_above_sma50": pct_above_sma50,
        "volume_ratio_10_50": volume_ratio,
        "up_down_volume_ratio_20": up_down_20,
        "up_down_volume_ratio_10": up_down_10,
        "prior_up_down_volume_ratio_10": prior_up_down_10,
        "return_20d_pct": ret_20d,
        "prior_high_20": prior_high_20,
        "breakout_20d": breakout,
        "heavy_up_accumulation": accumulation,
        "rising_up_down_ratio": rising_up_down,
        "holds_above_sma50": bool(last_close is not None and sma50 is not None and last_close > sma50),
    }


def _up_down_ratio(close: pd.Series, volume: pd.Series, window: int) -> float | None:
    if len(close) < window + 1 or len(volume) < window:
        return None
    up = 0.0
    down = 0.0
    closes = close.iloc[-(window + 1) :]
    vols = volume.iloc[-window:]
    for idx in range(window):
        prev = _finite(closes.iloc[idx])
        cur = _finite(closes.iloc[idx + 1])
        vol = _finite(vols.iloc[idx])
        if prev is None or cur is None or vol is None:
            continue
        if cur > prev:
            up += vol
        elif cur < prev:
            down += vol
    if down <= 0:
        return None if up <= 0 else 99.0
    return up / down


def _open_session(skill_dir: Path, db_url: str | None) -> Any | None:
    from core.filing_intel.store import make_session

    url = (db_url or os.getenv("SYNAPSE_DB_URL") or "").strip()
    if url:
        try:
            return make_session(url)
        except Exception as exc:
            LOG.warning("Synapse DB open failed: %s", exc)
            return None
    path = skill_dir / "webapp" / "webapp.db"
    if path.is_file():
        try:
            return make_session(f"sqlite:///{path.as_posix()}")
        except Exception as exc:
            LOG.warning("Synapse default DB open failed: %s", exc)
            return None
    return None


def _cik_for(session: Any, symbol: str) -> str | None:
    if session is None:
        return None
    try:
        from sqlalchemy import select

        from webapp.models import FiCompany

        row = session.scalar(select(FiCompany).where(FiCompany.ticker == symbol))
        if row is None:
            return None
        return str(row.cik).zfill(10)
    except Exception as exc:
        LOG.warning("CIK lookup failed for %s: %s", symbol, exc)
        return None


def load_xbrl_stream(
    symbol: str,
    *,
    as_of: str,
    skill_dir: Path,
    session: Any | None,
) -> StreamEvidence:
    cached, cache_name = _first_json(_cache_candidates(skill_dir, ("fundamentals",), symbol))
    if cached:
        evidence = _xbrl_from_payload(cached, as_of=as_of, source=f"platform_cache:{cache_name}")
        if evidence.status == "ok":
            return evidence
    facts = _load_cached_facts(symbol, skill_dir=skill_dir, session=session)
    if facts:
        computed = _xbrl_from_facts(facts, as_of=as_of)
        if computed.status == "ok":
            return computed
    snapshot = _xbrl_from_fi_snapshots(symbol, as_of=as_of, session=session)
    if snapshot is not None:
        return snapshot
    return _missing("xbrl", "no data yet: no PIT XBRL snapshot or cached companyfacts")


def _xbrl_from_payload(payload: dict[str, Any], *, as_of: str, source: str) -> StreamEvidence:
    stamp = _iso(payload.get("as_of") or payload.get("facts_filed_through") or payload.get("period_end"))
    if stamp and stamp > as_of:
        return _missing("xbrl", "no data yet: fundamentals cache is newer than as_of")
    values: dict[str, Any] = {
        "revenue_yoy_pct": _finite(payload.get("revenue_yoy_pct")),
        "prior_revenue_yoy_pct": _finite(payload.get("prior_revenue_yoy_pct")),
        "operating_margin_pct": _finite(payload.get("operating_margin_pct")),
        "prior_operating_margin_pct": _finite(payload.get("prior_operating_margin_pct")),
        "shares_yoy_pct": _finite(payload.get("shares_yoy_pct") or payload.get("diluted_shares_yoy_pct")),
        "ttm_revenue": _finite(payload.get("ttm_revenue") or payload.get("revenue")),
        "period_end": _iso(payload.get("period_end")),
        "facts_filed_through": stamp,
    }
    values["revenue_growth_accelerating"] = _accel(values["revenue_yoy_pct"], values["prior_revenue_yoy_pct"])
    values["margin_turning_up"] = _margin_up(values["operating_margin_pct"], values["prior_operating_margin_pct"])
    values["inflection"] = bool(
        (
            values["revenue_growth_accelerating"]
            or (values["revenue_yoy_pct"] is not None and values["revenue_yoy_pct"] > 0)
        )
        and values["margin_turning_up"]
    )
    if values["ttm_revenue"] is None and values["revenue_yoy_pct"] is None and values["shares_yoy_pct"] is None:
        return _missing("xbrl", "no data yet: fundamentals cache has no usable XBRL fields")
    return StreamEvidence(stream="xbrl", status="ok", as_of=stamp or as_of, source=source, values=values)


def _accel(current: float | None, prior: float | None) -> bool:
    if current is None:
        return False
    if prior is None:
        return current > 0
    return current > prior


def _margin_up(current: float | None, prior: float | None) -> bool:
    if current is None or prior is None:
        return False
    return current > prior


def _load_cached_facts(symbol: str, *, skill_dir: Path, session: Any | None) -> dict[str, Any] | None:
    cik = _cik_for(session, symbol)
    paths: list[Path] = []
    if cik:
        paths.append(skill_dir / ".filing_intel" / "facts" / f"CIK{cik}.json")
        paths.append(skill_dir / ".companyfacts" / f"CIK{cik}.json")
        try:
            from core.companyfacts.client import load_cached_facts

            cached = load_cached_facts(cik, skill_dir)
            if cached:
                return cached
        except Exception as exc:
            LOG.warning("Cached companyfacts read failed for %s: %s", symbol, exc)
    paths.append(skill_dir / "data" / "platform_cache" / "companyfacts" / f"{symbol}.json")
    shared = _shared_cache_root()
    if shared is not None:
        paths.append(shared / "secdata" / "facts" / f"{symbol}.json")
    for path in paths:
        payload = _read_json(path)
        if payload:
            return payload
    return None


def _xbrl_from_facts(facts: dict[str, Any], *, as_of: str) -> StreamEvidence:
    try:
        from core.filing_intel.fundamentals import REVENUE_TAGS, _facts_ns, shares_yoy, ttm_flow
    except Exception as exc:
        LOG.warning("XBRL helpers unavailable: %s", exc)
        return _missing("xbrl", "no data yet: XBRL helpers unavailable")
    ns = _facts_ns(facts, "us-gaap")
    revenue = ttm_flow(ns, REVENUE_TAGS, as_of)
    opinc = ttm_flow(ns, ("OperatingIncomeLoss",), as_of)
    prior_cutoff = (date.fromisoformat(as_of) - timedelta(days=365)).isoformat()
    prior_revenue = ttm_flow(ns, REVENUE_TAGS, prior_cutoff)
    prior_opinc = ttm_flow(ns, ("OperatingIncomeLoss",), prior_cutoff)
    revenue_yoy = None
    prior_revenue_yoy = None
    if revenue and prior_revenue and _finite(prior_revenue.get("val")) not in (None, 0):
        revenue_yoy = (float(revenue["val"]) / float(prior_revenue["val"]) - 1.0) * 100.0
    older_cutoff = (date.fromisoformat(as_of) - timedelta(days=730)).isoformat()
    older_revenue = ttm_flow(ns, REVENUE_TAGS, older_cutoff)
    if prior_revenue and older_revenue and _finite(older_revenue.get("val")) not in (None, 0):
        prior_revenue_yoy = (float(prior_revenue["val"]) / float(older_revenue["val"]) - 1.0) * 100.0
    margin = None
    prior_margin = None
    if revenue and opinc and _finite(revenue.get("val")) not in (None, 0):
        margin = 100.0 * float(opinc["val"]) / float(revenue["val"])
    if prior_revenue and prior_opinc and _finite(prior_revenue.get("val")) not in (None, 0):
        prior_margin = 100.0 * float(prior_opinc["val"]) / float(prior_revenue["val"])
    filed = None
    if revenue:
        filed = _iso(revenue.get("filed"))
    values: dict[str, Any] = {
        "revenue_yoy_pct": revenue_yoy,
        "prior_revenue_yoy_pct": prior_revenue_yoy,
        "operating_margin_pct": margin,
        "prior_operating_margin_pct": prior_margin,
        "shares_yoy_pct": shares_yoy(facts, as_of),
        "ttm_revenue": _finite(revenue.get("val") if revenue else None),
        "period_end": _iso(revenue.get("end") if revenue else None),
        "facts_filed_through": filed,
        "revenue_filed": filed,
        "prior_revenue_filed": _iso(prior_revenue.get("filed") if prior_revenue else None),
    }
    values["revenue_growth_accelerating"] = _accel(values["revenue_yoy_pct"], values["prior_revenue_yoy_pct"])
    values["margin_turning_up"] = _margin_up(values["operating_margin_pct"], values["prior_operating_margin_pct"])
    values["inflection"] = bool(
        (values["revenue_growth_accelerating"] or (revenue_yoy is not None and revenue_yoy > 0))
        and values["margin_turning_up"]
    )
    if values["ttm_revenue"] is None and values["shares_yoy_pct"] is None:
        return _missing("xbrl", "no data yet: cached companyfacts have no PIT revenue or share count")
    return StreamEvidence(
        stream="xbrl",
        status="ok",
        as_of=filed or as_of,
        source="cached_companyfacts",
        values=values,
    )


def _xbrl_from_fi_snapshots(symbol: str, *, as_of: str, session: Any | None) -> StreamEvidence | None:
    if session is None:
        return None
    try:
        from sqlalchemy import select

        from webapp.models import FiFundamentals
    except Exception as exc:
        LOG.warning("FiFundamentals import failed: %s", exc)
        return None
    try:
        rows = list(
            session.scalars(
                select(FiFundamentals)
                .where(FiFundamentals.ticker == symbol, FiFundamentals.as_of <= as_of)
                .order_by(FiFundamentals.as_of.desc())
            )
        )
    except Exception as exc:
        LOG.warning("FiFundamentals query failed for %s: %s", symbol, exc)
        return None
    usable = []
    for row in rows:
        filed = _iso(row.facts_filed_through) or _iso(row.as_of)
        if filed and filed > as_of:
            continue
        usable.append(row)
    if not usable:
        return None
    latest = usable[0]
    prior = None
    latest_day = date.fromisoformat(str(latest.as_of)[:10])
    for row in usable[1:]:
        try:
            gap = abs((latest_day - date.fromisoformat(str(row.as_of)[:10])).days - 365)
        except ValueError:
            continue
        if gap <= 45:
            prior = row
            break
    if prior is None and len(usable) > 1:
        prior = usable[1]
    revenue_yoy = _finite(latest.revenue_yoy_pct)
    if revenue_yoy is None and prior is not None:
        cur = _finite(latest.ttm_revenue)
        prev = _finite(prior.ttm_revenue)
        if cur is not None and prev not in (None, 0):
            revenue_yoy = (cur / prev - 1.0) * 100.0
    prior_revenue_yoy = _finite(prior.revenue_yoy_pct) if prior is not None else None
    margin = _finite(latest.operating_margin_pct)
    prior_margin = _finite(prior.operating_margin_pct) if prior is not None else None
    values: dict[str, Any] = {
        "revenue_yoy_pct": revenue_yoy,
        "prior_revenue_yoy_pct": prior_revenue_yoy,
        "operating_margin_pct": margin,
        "prior_operating_margin_pct": prior_margin,
        "shares_yoy_pct": _finite(latest.shares_yoy_pct),
        "ttm_revenue": _finite(latest.ttm_revenue),
        "period_end": _iso(latest.period_end),
        "facts_filed_through": _iso(latest.facts_filed_through) or _iso(latest.as_of),
        "snapshot_as_of": _iso(latest.as_of),
        "prior_snapshot_as_of": _iso(prior.as_of) if prior is not None else None,
    }
    values["revenue_growth_accelerating"] = _accel(values["revenue_yoy_pct"], values["prior_revenue_yoy_pct"])
    values["margin_turning_up"] = _margin_up(values["operating_margin_pct"], values["prior_operating_margin_pct"])
    values["inflection"] = bool(
        (values["revenue_growth_accelerating"] or (revenue_yoy is not None and revenue_yoy > 0))
        and values["margin_turning_up"]
    )
    stamp = _iso(values["facts_filed_through"] or values["snapshot_as_of"])
    return StreamEvidence(
        stream="xbrl",
        status="ok",
        as_of=stamp,
        source="filing_intel_fundamentals",
        values=values,
    )


def load_flow_stream(price: StreamEvidence) -> StreamEvidence:
    if price.status != "ok":
        return _missing("capital_flow", "no data yet: capital-flow stats need cached daily bars")
    values = {
        "up_down_volume_ratio_20": price.values.get("up_down_volume_ratio_20"),
        "volume_ratio_10_50": price.values.get("volume_ratio_10_50"),
        "heavy_up_accumulation": price.values.get("heavy_up_accumulation"),
        "rising_up_down_ratio": price.values.get("rising_up_down_ratio"),
        "up_down_volume_ratio_10": price.values.get("up_down_volume_ratio_10"),
        "prior_up_down_volume_ratio_10": price.values.get("prior_up_down_volume_ratio_10"),
    }
    if values["up_down_volume_ratio_20"] is None and values["volume_ratio_10_50"] is None:
        return _missing("capital_flow", "no data yet: not enough bars to measure volume accumulation")
    return StreamEvidence(
        stream="capital_flow",
        status="ok",
        as_of=price.as_of,
        source=price.source,
        values=values,
    )


def load_catalyst_stream(
    symbol: str,
    *,
    as_of: str,
    skill_dir: Path,
    session: Any | None,
) -> StreamEvidence:
    upcoming: list[dict[str, Any]] = []
    source_bits: list[str] = []
    cached, cache_name = _first_json(_cache_candidates(skill_dir, ("catalysts",), symbol))
    if cached:
        for row in cached.get("upcoming") or cached.get("events") or []:
            if not isinstance(row, dict):
                continue
            event_day = _iso(row.get("date") or row.get("event_date"))
            known = _iso(row.get("known_at") or row.get("as_of") or event_day)
            if known and known > as_of:
                continue
            if event_day and event_day < as_of:
                continue
            upcoming.append(
                {
                    "date": event_day,
                    "tier": int(row.get("tier") or _tier_from_text(str(row.get("label") or row.get("summary") or ""))),
                    "label": str(row.get("label") or row.get("summary") or "catalyst"),
                    "estimated": bool(row.get("estimated")),
                }
            )
        source_bits.append(f"platform_cache:{cache_name}")
    if session is not None:
        floor = _latest_floor(session, symbol, as_of)
        if floor is not None and floor.next_earnings_date:
            earn = _iso(floor.next_earnings_date)
            screen = _iso(floor.screen_date)
            if earn and screen and screen <= as_of and earn >= as_of:
                upcoming.append(
                    {
                        "date": earn,
                        "tier": 2,
                        "label": "earnings",
                        "estimated": bool(floor.next_earnings_estimated),
                    }
                )
                source_bits.append("filing_intel_floor_screen")
        for event in _visible_event_dicts(session, symbol, as_of):
            tier = _tier_from_event(event)
            event_day = _iso(event.get("event_date"))
            if tier in (1, 2) and event_day and event_day >= as_of:
                upcoming.append(
                    {
                        "date": event_day,
                        "tier": tier,
                        "label": str(event.get("summary") or event.get("change_type") or "event"),
                        "estimated": False,
                    }
                )
                source_bits.append("filing_intel_events")
    horizon = (date.fromisoformat(as_of) + timedelta(days=UPCOMING_CATALYST_DAYS)).isoformat()
    tier12 = [
        row
        for row in upcoming
        if row.get("tier") in (1, 2) and row.get("date") and as_of <= str(row["date"]) <= horizon
    ]
    if not upcoming and not source_bits:
        return _missing("catalysts", "no data yet: no cached catalyst calendar or floor-screen earnings date")
    stamp = as_of
    return StreamEvidence(
        stream="catalysts",
        status="ok" if tier12 or upcoming else "partial",
        as_of=stamp,
        source="+".join(dict.fromkeys(source_bits)) or "local_catalysts",
        values={
            "upcoming": upcoming,
            "upcoming_tier12": tier12,
            "has_upcoming_tier12": bool(tier12),
            "horizon_days": UPCOMING_CATALYST_DAYS,
        },
        coverage_note=None if tier12 else "no upcoming Tier 1/2 catalyst inside the 45-day window",
    )


def _tier_from_text(text: str) -> int:
    lower = text.lower()
    if any(token in lower for token in TIER1_TOKENS):
        return 1
    if any(token in lower for token in TIER2_TOKENS):
        return 2
    return 4


def _tier_from_event(event: dict[str, Any]) -> int:
    blob = " ".join(str(event.get(key) or "") for key in ("summary", "change_type", "evidence", "source"))
    tagged = event.get("tags_json") or []
    if isinstance(tagged, list):
        blob += " " + " ".join(str(item) for item in tagged)
    return _tier_from_text(blob)


def _latest_floor(session: Any, symbol: str, as_of: str) -> Any | None:
    try:
        from sqlalchemy import select

        from webapp.models import FiFloorScreen

        return session.scalar(
            select(FiFloorScreen)
            .where(FiFloorScreen.ticker == symbol, FiFloorScreen.screen_date <= as_of)
            .order_by(FiFloorScreen.screen_date.desc())
        )
    except Exception as exc:
        LOG.warning("Floor screen read failed for %s: %s", symbol, exc)
        return None


def _visible_event_dicts(session: Any, symbol: str, as_of: str) -> list[dict[str, Any]]:
    try:
        from core.filing_intel.changes import visible_events
        from core.filing_intel.store import model_to_dict

        return [model_to_dict(row) for row in visible_events(session, as_of, ticker=symbol, limit=80)]
    except Exception as exc:
        LOG.warning("Visible events read failed for %s: %s", symbol, exc)
        return []


def load_filing_stream(symbol: str, *, as_of: str, session: Any | None) -> StreamEvidence:
    if session is None:
        return _missing("filing_intel", "no data yet: Filing Intel store is not available")
    events = _visible_event_dicts(session, symbol, as_of)
    if not events:
        return _missing("filing_intel", "no data yet: no Filing Intel events visible at as_of")
    cutoff = (date.fromisoformat(as_of) - timedelta(days=MATERIAL_EVENT_LOOKBACK_DAYS)).isoformat()
    material = [
        row
        for row in events
        if int(row.get("severity") or 0) >= MATERIAL_EVENT_SEVERITY and (_iso(row.get("event_date")) or "") >= cutoff
    ]
    latest = events[0]
    return StreamEvidence(
        stream="filing_intel",
        status="ok",
        as_of=_iso(latest.get("event_date")),
        source="filing_intel_events",
        values={
            "event_count": len(events),
            "material_count": len(material),
            "material_events": [
                {
                    "event_date": _iso(row.get("event_date")),
                    "severity": row.get("severity"),
                    "change_type": row.get("change_type"),
                    "summary": row.get("summary"),
                    "direction": row.get("direction"),
                }
                for row in material[:8]
            ],
            "has_material_change": bool(material),
        },
    )


def load_insider_stream(
    symbol: str,
    *,
    as_of: str,
    skill_dir: Path,
    session: Any | None,
) -> StreamEvidence:
    cached, cache_name = _first_json(_cache_candidates(skill_dir, ("insiders",), symbol))
    trades: list[dict[str, Any]] = []
    source = None
    if cached:
        for row in cached.get("trades") or cached.get("transactions") or []:
            if isinstance(row, dict):
                trades.append(row)
        source = f"platform_cache:{cache_name}"
    module = _optional_import("platform_streams.sec_form4") or _optional_import("core.sec_form4")
    if module is not None and hasattr(module, "load_insider_trades"):
        try:
            extra = module.load_insider_trades(symbol, as_of=as_of)
            if isinstance(extra, list):
                trades.extend(item for item in extra if isinstance(item, dict))
                source = source or "sec_form4_module"
        except Exception as exc:
            LOG.warning("Optional Form 4 module failed for %s: %s", symbol, exc)
    if session is not None:
        trades.extend(_fi_insider_trades(session, symbol, as_of))
        source = source or "filing_intel_insider_trades"
    pit: list[dict[str, Any]] = []
    for raw in trades:
        normalized = _normalize_trade(raw, as_of)
        if normalized is not None:
            pit.append(normalized)
    if not pit:
        return _missing("insiders", "no data yet: no Form 4 trades visible at as_of")
    window_start = (date.fromisoformat(as_of) - timedelta(days=CLUSTER_BUY_WINDOW_DAYS)).isoformat()
    buys = [row for row in pit if row["code"] == "P" and (row["known_at"] or "") >= window_start]
    sells = [row for row in pit if row["code"] == "S" and (row["known_at"] or "") >= window_start]
    buy_owners = sorted(
        {row["owner_cik"] or row["owner_name"] or "" for row in buys if row["owner_cik"] or row["owner_name"]}
    )
    sell_value = sum(float(row["value_usd"] or 0.0) for row in sells)
    latest = max((str(row["known_at"] or "") for row in pit), default="")
    return StreamEvidence(
        stream="insiders",
        status="ok",
        as_of=latest or as_of,
        source=source,
        values={
            "trade_count": len(pit),
            "cluster_buy": len(buy_owners) >= CLUSTER_BUY_MIN_INSIDERS,
            "cluster_buy_insiders": buy_owners,
            "cluster_buy_count": len(buy_owners),
            "open_market_buys": len(buys),
            "open_market_sells": len(sells),
            "sell_value_usd": sell_value,
            "heavy_selling": sell_value >= HEAVY_SALE_USD or len(sells) >= 3,
            "window_days": CLUSTER_BUY_WINDOW_DAYS,
            "window_start": window_start,
        },
    )


def _normalize_trade(row: dict[str, Any], as_of: str) -> dict[str, Any] | None:
    known = _iso(row.get("known_at") or row.get("filing_date") or row.get("accepted_at") or row.get("transaction_date"))
    tx = _iso(row.get("transaction_date"))
    if known and known > as_of:
        return None
    if tx and tx > as_of:
        return None
    if as_of and not known and not tx:
        # An undated Form 4 row cannot be proven known by as_of; fail closed.
        return None
    code = str(row.get("code") or row.get("transaction_code") or "").upper()[:1]
    return {
        "code": code,
        "owner_cik": str(row.get("owner_cik") or "") or None,
        "owner_name": str(row.get("owner_name") or "") or None,
        "transaction_date": tx,
        "known_at": known or tx,
        "shares": _finite(row.get("shares")),
        "price": _finite(row.get("price")),
        "value_usd": _finite(row.get("value_usd")),
        "is_10b5_1": bool(row.get("is_10b5_1")),
    }


def _fi_insider_trades(session: Any, symbol: str, as_of: str) -> list[dict[str, Any]]:
    try:
        from sqlalchemy import select

        from core.filing_intel.changes import available_as_of, canonicalize_clock
        from webapp.models import FiFiling, FiInsiderTrade
    except Exception as exc:
        LOG.warning("Insider trade import failed: %s", exc)
        return []
    try:
        rows = list(session.scalars(select(FiInsiderTrade).where(FiInsiderTrade.ticker == symbol)))
    except Exception as exc:
        LOG.warning("Insider trade query failed for %s: %s", symbol, exc)
        return []
    as_of_clock = canonicalize_clock(as_of)
    out: list[dict[str, Any]] = []
    for row in rows:
        filing = session.get(FiFiling, row.accession)
        if filing is not None:
            if not available_as_of(filing, as_of_clock):
                continue
            known = _iso(filing.filing_date) or _iso(filing.accepted_at)
        else:
            known = _iso(row.transaction_date)
            if known and known > as_of:
                continue
        out.append(
            {
                "code": row.code,
                "owner_cik": row.owner_cik,
                "owner_name": row.owner_name,
                "transaction_date": row.transaction_date,
                "filing_date": known,
                "known_at": known,
                "shares": row.shares,
                "price": row.price,
                "value_usd": row.value_usd,
                "is_10b5_1": row.is_10b5_1,
            }
        )
    return out


def load_short_interest_stream(symbol: str, *, as_of: str, skill_dir: Path) -> StreamEvidence:
    cached, cache_name = _first_json(_cache_candidates(skill_dir, ("short_interest",), symbol))
    module = _optional_import("platform_streams.short_interest") or _optional_import("core.short_interest")
    payload = cached
    source = f"platform_cache:{cache_name}" if cached else None
    if payload is None and module is not None and hasattr(module, "load_short_interest"):
        try:
            loaded = module.load_short_interest(symbol, as_of=as_of)
            if isinstance(loaded, dict):
                payload = loaded
                source = "short_interest_module"
        except Exception as exc:
            LOG.warning("Optional short-interest module failed for %s: %s", symbol, exc)
    if not payload:
        return _missing("short_interest", "no data yet: no cached FINRA short-interest snapshot")
    history = payload.get("history") if isinstance(payload.get("history"), list) else None
    current = payload
    prior = None
    if history:
        visible = []
        for row in history:
            if not isinstance(row, dict):
                continue
            stamp = _iso(row.get("settlement_date") or row.get("as_of"))
            if stamp and stamp <= as_of:
                visible.append(row)
        visible.sort(key=lambda row: str(row.get("settlement_date") or row.get("as_of") or ""))
        if visible:
            current = visible[-1]
            prior = visible[-2] if len(visible) > 1 else None
    stamp = _iso(current.get("settlement_date") or current.get("as_of") or payload.get("as_of"))
    if stamp and stamp > as_of:
        return _missing("short_interest", "no data yet: short-interest snapshot is newer than as_of")
    current_shares = _finite(
        current.get("short_interest_shares")
        or current.get("currentShortPositionQuantity")
        or payload.get("short_interest_shares")
    )
    prior_shares = _finite(
        (prior or {}).get("short_interest_shares")
        or payload.get("prior_short_interest_shares")
        or current.get("prior_short_interest_shares")
    )
    change_pct = _finite(payload.get("change_pct") or current.get("change_pct"))
    if change_pct is None and current_shares is not None and prior_shares not in (None, 0):
        change_pct = (current_shares / prior_shares - 1.0) * 100.0
    if current_shares is None and change_pct is None:
        return _missing("short_interest", "no data yet: short-interest cache has no share count")
    prior_stamp = _iso((prior or {}).get("settlement_date") or payload.get("prior_settlement_date"))
    return StreamEvidence(
        stream="short_interest",
        status="ok",
        as_of=stamp or as_of,
        source=source,
        values={
            "short_interest_shares": current_shares,
            "prior_short_interest_shares": prior_shares,
            "change_pct": change_pct,
            "settlement_date": stamp,
            "prior_settlement_date": prior_stamp,
            "days_to_cover": _finite(current.get("days_to_cover") or payload.get("days_to_cover")),
            "drop_pct": (-change_pct) if change_pct is not None else None,
        },
    )


def load_dilution_stream(xbrl: StreamEvidence) -> StreamEvidence:
    if xbrl.status != "ok":
        return _missing("dilution", "no data yet: diluted share count needs an XBRL snapshot")
    shares_yoy = _finite(xbrl.values.get("shares_yoy_pct"))
    if shares_yoy is None:
        return _missing("dilution", "no data yet: YoY diluted share change is unmeasured")
    return StreamEvidence(
        stream="dilution",
        status="ok",
        as_of=xbrl.as_of,
        source=xbrl.source,
        values={"shares_yoy_pct": shares_yoy, "period_end": xbrl.values.get("period_end")},
    )


def collect_streams(
    symbol: str,
    *,
    as_of: str,
    skill_dir: Path,
    session: Any | None,
    fixture_dir: Path | None = None,
    overrides: dict[str, StreamEvidence] | None = None,
) -> dict[str, StreamEvidence]:
    overrides = overrides or {}
    price = overrides.get("price") or load_price_stream(
        symbol, as_of=as_of, skill_dir=skill_dir, fixture_dir=fixture_dir
    )
    xbrl = overrides.get("xbrl") or load_xbrl_stream(symbol, as_of=as_of, skill_dir=skill_dir, session=session)
    flow = overrides.get("capital_flow") or load_flow_stream(price)
    catalysts = overrides.get("catalysts") or load_catalyst_stream(
        symbol, as_of=as_of, skill_dir=skill_dir, session=session
    )
    filing = overrides.get("filing_intel") or load_filing_stream(symbol, as_of=as_of, session=session)
    insiders = overrides.get("insiders") or load_insider_stream(
        symbol, as_of=as_of, skill_dir=skill_dir, session=session
    )
    short_interest = overrides.get("short_interest") or load_short_interest_stream(
        symbol, as_of=as_of, skill_dir=skill_dir
    )
    dilution = overrides.get("dilution") or load_dilution_stream(xbrl)
    return {
        "price": price,
        "xbrl": xbrl,
        "capital_flow": flow,
        "catalysts": catalysts,
        "filing_intel": filing,
        "insiders": insiders,
        "short_interest": short_interest,
        "dilution": dilution,
    }


def _ok_stream(streams: dict[str, StreamEvidence], name: str) -> StreamEvidence | None:
    row = streams.get(name)
    if row is None or row.status != "ok":
        return None
    return row


def _as_of_map(streams: dict[str, StreamEvidence], names: list[str]) -> dict[str, str | None]:
    return {name: streams[name].as_of if name in streams else None for name in names}


def _fmt(value: Any, digits: int = 2) -> str:
    number = _finite(value)
    if number is None:
        return "unmeasured"
    return f"{number:.{digits}f}"


def evaluate_rules(symbol: str, streams: dict[str, StreamEvidence], *, as_of: str) -> list[SynapseFinding]:
    findings: list[SynapseFinding] = []
    hub = ticker_hub_url(symbol)
    caveat = HONESTY_NOTICE
    price = _ok_stream(streams, "price")
    flow = _ok_stream(streams, "capital_flow")
    xbrl = _ok_stream(streams, "xbrl")
    catalysts = streams.get("catalysts")
    filing = _ok_stream(streams, "filing_intel")
    insiders = _ok_stream(streams, "insiders")
    short_interest = _ok_stream(streams, "short_interest")
    dilution = _ok_stream(streams, "dilution")

    if xbrl and flow and catalysts and catalysts.status in {"ok", "partial"}:
        inflection = bool(xbrl.values.get("inflection"))
        accumulation = bool(flow.values.get("heavy_up_accumulation"))
        upcoming = bool(catalysts.values.get("has_upcoming_tier12"))
        if inflection and accumulation and upcoming:
            cat = (catalysts.values.get("upcoming_tier12") or [{}])[0]
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="convergence",
                    title="XBRL inflection, accumulation, and a Tier 1/2 catalyst line up",
                    summary=(
                        f"Revenue YoY {_fmt(xbrl.values.get('revenue_yoy_pct'))}% "
                        f"(prior {_fmt(xbrl.values.get('prior_revenue_yoy_pct'))}%) and operating margin "
                        f"{_fmt(xbrl.values.get('operating_margin_pct'))}% vs prior "
                        f"{_fmt(xbrl.values.get('prior_operating_margin_pct'))}% "
                        f"(facts through {xbrl.as_of}); 20-session up/down volume ratio "
                        f"{_fmt(flow.values.get('up_down_volume_ratio_20'))} and 10/50 volume ratio "
                        f"{_fmt(flow.values.get('volume_ratio_10_50'))} on {flow.as_of}; "
                        f"Tier {cat.get('tier')} {cat.get('label')} dated {cat.get('date')}."
                    ),
                    streams_involved=["xbrl", "capital_flow", "catalysts"],
                    as_of_by_stream=_as_of_map(streams, ["xbrl", "capital_flow", "catalysts"]),
                    score_components={
                        "rule_id": "multi_stream_inflection_convergence",
                        "revenue_yoy_pct": xbrl.values.get("revenue_yoy_pct"),
                        "prior_revenue_yoy_pct": xbrl.values.get("prior_revenue_yoy_pct"),
                        "operating_margin_pct": xbrl.values.get("operating_margin_pct"),
                        "prior_operating_margin_pct": xbrl.values.get("prior_operating_margin_pct"),
                        "up_down_volume_ratio_20": flow.values.get("up_down_volume_ratio_20"),
                        "volume_ratio_10_50": flow.values.get("volume_ratio_10_50"),
                        "heavy_up_down_ratio_min": HEAVY_UP_DOWN_RATIO,
                        "accumulation_volume_ratio_min": ACCUMULATION_VOLUME_RATIO,
                        "catalyst": cat,
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="multi_stream_inflection_convergence",
                )
            )

    if insiders and price and flow:
        cluster = bool(insiders.values.get("cluster_buy"))
        holds = bool(price.values.get("holds_above_sma50"))
        vol_ratio = _finite(flow.values.get("volume_ratio_10_50") or price.values.get("volume_ratio_10_50"))
        positive_vol = vol_ratio is not None and vol_ratio > POSITIVE_VOLUME_RATIO
        if cluster and holds and positive_vol:
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="convergence",
                    title="Form 4 cluster buy with price holding the 50-day SMA",
                    summary=(
                        f"{insiders.values.get('cluster_buy_count')} distinct open-market buyers "
                        f"({', '.join(insiders.values.get('cluster_buy_insiders') or [])}) "
                        f"from {insiders.values.get('window_start')} to {as_of}; close "
                        f"{_fmt(price.values.get('close'))} vs SMA50 {_fmt(price.values.get('sma50'))} "
                        f"on {price.as_of}; 10/50 volume ratio {_fmt(vol_ratio)}."
                    ),
                    streams_involved=["insiders", "price", "capital_flow"],
                    as_of_by_stream=_as_of_map(streams, ["insiders", "price", "capital_flow"]),
                    score_components={
                        "rule_id": "insider_and_flow_alignment",
                        "cluster_buy_count": insiders.values.get("cluster_buy_count"),
                        "cluster_buy_insiders": insiders.values.get("cluster_buy_insiders"),
                        "close": price.values.get("close"),
                        "sma50": price.values.get("sma50"),
                        "volume_ratio_10_50": vol_ratio,
                        "positive_volume_ratio_min": POSITIVE_VOLUME_RATIO,
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="insider_and_flow_alignment",
                )
            )

    if short_interest and price and flow:
        drop = _finite(short_interest.values.get("drop_pct"))
        breakout = bool(price.values.get("breakout_20d"))
        accumulation = bool(flow.values.get("heavy_up_accumulation"))
        if drop is not None and drop >= SHORT_INTEREST_DROP_PCT and (breakout or accumulation):
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="convergence",
                    title="Short interest dropped at least 15% into a breakout or accumulation tape",
                    summary=(
                        f"Short interest {_fmt(short_interest.values.get('prior_short_interest_shares'), 0)} "
                        f"({short_interest.values.get('prior_settlement_date')}) to "
                        f"{_fmt(short_interest.values.get('short_interest_shares'), 0)} "
                        f"({short_interest.values.get('settlement_date')}), change "
                        f"{_fmt(short_interest.values.get('change_pct'))}%; close "
                        f"{_fmt(price.values.get('close'))} vs prior 20-day high "
                        f"{_fmt(price.values.get('prior_high_20'))} on {price.as_of}; "
                        f"accumulation={accumulation}."
                    ),
                    streams_involved=["short_interest", "price", "capital_flow"],
                    as_of_by_stream=_as_of_map(streams, ["short_interest", "price", "capital_flow"]),
                    score_components={
                        "rule_id": "short_covering_momentum",
                        "change_pct": short_interest.values.get("change_pct"),
                        "drop_pct": drop,
                        "drop_min_pct": SHORT_INTEREST_DROP_PCT,
                        "breakout_20d": breakout,
                        "heavy_up_accumulation": accumulation,
                        "close": price.values.get("close"),
                        "prior_high_20": price.values.get("prior_high_20"),
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="short_covering_momentum",
                )
            )

    if dilution and price:
        shares_yoy = _finite(dilution.values.get("shares_yoy_pct"))
        breakout = bool(price.values.get("breakout_20d"))
        if shares_yoy is not None and shares_yoy > DILUTION_YOY_PCT and breakout:
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="divergence",
                    title="Price breakout while diluted shares grew more than 10% YoY",
                    summary=(
                        f"Close {_fmt(price.values.get('close'))} broke the prior 20-day high "
                        f"{_fmt(price.values.get('prior_high_20'))} on {price.as_of}, while diluted shares "
                        f"changed {_fmt(shares_yoy)}% YoY (period end {dilution.values.get('period_end')}, "
                        f"facts {dilution.as_of}). Threshold is > {DILUTION_YOY_PCT:.0f}%."
                    ),
                    streams_involved=["price", "dilution"],
                    as_of_by_stream=_as_of_map(streams, ["price", "dilution"]),
                    score_components={
                        "rule_id": "dilution_vs_price_conflict",
                        "shares_yoy_pct": shares_yoy,
                        "dilution_min_pct": DILUTION_YOY_PCT,
                        "breakout_20d": breakout,
                        "close": price.values.get("close"),
                        "prior_high_20": price.values.get("prior_high_20"),
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="dilution_vs_price_conflict",
                )
            )

    if insiders and price:
        extended = _finite(price.values.get("pct_above_sma50"))
        heavy = bool(insiders.values.get("heavy_selling"))
        if heavy and extended is not None and extended > EXTENDED_ABOVE_SMA50_PCT:
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="divergence",
                    title="Heavy Form 4 open-market sales while the stock is extended",
                    summary=(
                        f"Open-market sales worth ${_fmt(insiders.values.get('sell_value_usd'), 0)} "
                        f"across {insiders.values.get('open_market_sells')} Form 4 sale rows "
                        f"in the {CLUSTER_BUY_WINDOW_DAYS}-day window ending {as_of}; close "
                        f"{_fmt(price.values.get('close'))} is {_fmt(extended)}% above SMA50 "
                        f"{_fmt(price.values.get('sma50'))} on {price.as_of} "
                        f"(threshold > {EXTENDED_ABOVE_SMA50_PCT:.0f}%)."
                    ),
                    streams_involved=["insiders", "price"],
                    as_of_by_stream=_as_of_map(streams, ["insiders", "price"]),
                    score_components={
                        "rule_id": "insider_selling_into_strength",
                        "sell_value_usd": insiders.values.get("sell_value_usd"),
                        "open_market_sells": insiders.values.get("open_market_sells"),
                        "heavy_sale_usd_min": HEAVY_SALE_USD,
                        "pct_above_sma50": extended,
                        "extended_min_pct": EXTENDED_ABOVE_SMA50_PCT,
                        "close": price.values.get("close"),
                        "sma50": price.values.get("sma50"),
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="insider_selling_into_strength",
                )
            )

    if filing and flow and price:
        material = bool(filing.values.get("has_material_change"))
        rising = bool(flow.values.get("rising_up_down_ratio"))
        ret_20 = _finite(price.values.get("return_20d_pct"))
        quiet = ret_20 is not None and abs(ret_20) < QUIET_MOVE_ABS_20D_PCT
        if material and rising and quiet:
            event = (filing.values.get("material_events") or [{}])[0]
            findings.append(
                SynapseFinding(
                    symbol=symbol,
                    kind="convergence",
                    title="Material filing change with quiet accumulation",
                    summary=(
                        f"Filing Intel {event.get('change_type')} severity {event.get('severity')} "
                        f"on {event.get('event_date')}: {event.get('summary')}; 10-session up/down "
                        f"volume ratio rose from {_fmt(flow.values.get('prior_up_down_volume_ratio_10'))} "
                        f"to {_fmt(flow.values.get('up_down_volume_ratio_10'))} on {flow.as_of}; "
                        f"20-day return {_fmt(ret_20)}% is still inside ±{QUIET_MOVE_ABS_20D_PCT:.0f}%."
                    ),
                    streams_involved=["filing_intel", "capital_flow", "price"],
                    as_of_by_stream=_as_of_map(streams, ["filing_intel", "capital_flow", "price"]),
                    score_components={
                        "rule_id": "filing_catalyst_quiet_accumulation",
                        "material_event": event,
                        "up_down_volume_ratio_10": flow.values.get("up_down_volume_ratio_10"),
                        "prior_up_down_volume_ratio_10": flow.values.get("prior_up_down_volume_ratio_10"),
                        "return_20d_pct": ret_20,
                        "quiet_move_abs_max_pct": QUIET_MOVE_ABS_20D_PCT,
                        "as_of": as_of,
                    },
                    caveat=caveat,
                    ticker_hub_url=hub,
                    rule_id="filing_catalyst_quiet_accumulation",
                )
            )

    return findings


def coverage_notes(streams: dict[str, StreamEvidence]) -> list[str]:
    notes = []
    for row in streams.values():
        if row.coverage_note:
            notes.append(f"{row.stream}: {row.coverage_note}")
        elif row.status != "ok":
            notes.append(f"{row.stream}: no data yet")
    return notes


def scan_symbol(
    symbol: str,
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    db_url: str | None = None,
    fixture_dir: Path | None = None,
    session: Any | None = None,
    overrides: dict[str, StreamEvidence] | None = None,
) -> dict[str, Any]:
    ticker = normalize_symbol(symbol)
    cutoff = parse_as_of(as_of)
    if ticker is None:
        return {
            "schema": SCHEMA_ID,
            "ok": False,
            "error": "invalid_symbol",
            "honesty_notice": HONESTY_NOTICE,
        }
    if cutoff is None:
        return {
            "schema": SCHEMA_ID,
            "ok": False,
            "error": "invalid_as_of",
            "honesty_notice": HONESTY_NOTICE,
        }
    root = skill_root(skill_dir)
    own_session = False
    db = session
    if db is None and overrides is None:
        db = _open_session(root, db_url)
        own_session = db is not None
    try:
        streams = collect_streams(
            ticker,
            as_of=cutoff,
            skill_dir=root,
            session=db,
            fixture_dir=fixture_dir,
            overrides=overrides,
        )
        findings = evaluate_rules(ticker, streams, as_of=cutoff)
        notes = coverage_notes(streams)
        return {
            "schema": SCHEMA_ID,
            "ok": True,
            "symbol": ticker,
            "as_of": cutoff,
            "honesty_notice": HONESTY_NOTICE,
            "coverage_note": "; ".join(notes) if notes else "all requested streams measured",
            "coverage_notes": notes,
            "streams": {name: row.to_dict() for name, row in streams.items()},
            "findings": [row.to_dict() for row in findings],
            "finding_count": len(findings),
            "read_only": True,
            "display_only": True,
            "places_order": False,
            "execution_enabled": False,
            "llm_spend_usd": 0.0,
            "research_only": True,
        }
    finally:
        if own_session and db is not None:
            db.close()


def universe_tickers(session: Any | None) -> list[str]:
    if session is None:
        return list(BENCH_FALLBACK)
    try:
        from core.filing_intel.store import watchlist_roles

        roles = watchlist_roles(session)
        tickers = sorted({str(ticker).upper() for ticker in roles if normalize_symbol(str(ticker))})
        return tickers or list(BENCH_FALLBACK)
    except Exception as exc:
        LOG.warning("Watchlist read failed: %s", exc)
        return list(BENCH_FALLBACK)


def scan_universe(
    *,
    as_of: str | None = None,
    kind: str | None = None,
    limit: int = 50,
    skill_dir: Path | None = None,
    db_url: str | None = None,
    fixture_dir: Path | None = None,
    symbols: list[str] | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return {"schema": SCHEMA_ID, "ok": False, "error": "invalid_as_of", "honesty_notice": HONESTY_NOTICE}
    kind_filter = (kind or "").strip().lower() or None
    if kind_filter and kind_filter not in {"convergence", "divergence", "watch"}:
        return {"schema": SCHEMA_ID, "ok": False, "error": "invalid_kind", "honesty_notice": HONESTY_NOTICE}
    cap = max(1, min(int(limit or 50), 200))
    root = skill_root(skill_dir)
    session = _open_session(root, db_url)
    try:
        tickers: list[str] = []
        for item in symbols or universe_tickers(session):
            ticker = normalize_symbol(item)
            if ticker:
                tickers.append(ticker)
        findings: list[dict[str, Any]] = []
        scanned: list[dict[str, Any]] = []
        notes: list[str] = []
        for ticker in tickers:
            payload = scan_symbol(
                ticker,
                as_of=cutoff,
                skill_dir=root,
                db_url=db_url,
                fixture_dir=fixture_dir,
                session=session,
            )
            scanned.append(
                {
                    "symbol": ticker,
                    "finding_count": payload.get("finding_count") or 0,
                    "coverage_note": payload.get("coverage_note"),
                }
            )
            for finding in payload.get("findings") or []:
                if kind_filter and finding.get("kind") != kind_filter:
                    continue
                findings.append(finding)
            if payload.get("coverage_note"):
                notes.append(f"{ticker}: {payload.get('coverage_note')}")
        findings.sort(key=lambda row: (0 if row.get("kind") == "divergence" else 1, str(row.get("symbol") or "")))
        trimmed = findings[:cap]
        return {
            "schema": SCHEMA_ID,
            "ok": True,
            "as_of": cutoff,
            "honesty_notice": HONESTY_NOTICE,
            "coverage_note": "universe scan uses cached/bench tickers only; missing streams fail closed",
            "kind": kind_filter,
            "limit": cap,
            "universe": tickers,
            "tickers_scanned": len(tickers),
            "finding_count": len(trimmed),
            "findings": trimmed,
            "scanned": scanned,
            "read_only": True,
            "display_only": True,
            "places_order": False,
            "execution_enabled": False,
            "llm_spend_usd": 0.0,
            "research_only": True,
        }
    finally:
        if session is not None:
            session.close()
