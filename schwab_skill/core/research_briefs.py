"""On-demand one-page research briefs from cached local evidence.

Research and display only. Default synthesis is deterministic and spends $0.
Missing inputs stay unmeasured. This module never places orders, never fetches
paid data, and never sets LLM routing environment variables.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from core.four_pillars_config import pillar_label_payload
from core.research_brief_pillars import (
    PILLAR_ORDER,
    all_four_pillars_pass,
    best_catalyst_tier,
    build_four_pillars,
    get_capital_flow_provider,
)

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_briefs_v2"
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
BENCH_TICKERS: tuple[str, ...] = ("NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM")
CRITERIA_ORDER: tuple[str, ...] = (
    "sector_tailwind",
    "tech_level_and_moat",
    "fundamentals_vs_peers",
    "technical_alignment",
    "price_action",
)
CRITERIA_TITLES: dict[str, str] = {
    "sector_tailwind": "Sector Tailwind",
    "tech_level_and_moat": "Tech Level & Moat",
    "fundamentals_vs_peers": "Fundamentals vs Peers",
    "technical_alignment": "Technical Alignment",
    "price_action": "Price Action",
}
INSTANT_PASS_ORDER: tuple[str, ...] = (
    "shrinking_revenue",
    "heavy_dilution",
    "weak_sector",
    "extended_above_50d",
)
LIST_CAP = 12
SECTOR_LOOKBACK = 21
SMA_50 = 50
SMA_200 = 200
WEEK_52 = 252
EXTENDED_ABOVE_50D_PCT = 15.0
DILUTION_YOY_PCT = 5.0
SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent

COMPACT_DIR_ENV = "RESEARCH_BRIEFS_COMPACT_DIR"
SKILL_DIR_ENV = "RESEARCH_BRIEFS_SKILL_DIR"
DATABASE_URL_ENV = "RESEARCH_BRIEFS_DATABASE_URL"
FUNDAMENTALS_DIR_ENV = "RESEARCH_BRIEFS_FUNDAMENTALS_DIR"
SCANNER_TICKERS_ENV = "RESEARCH_BRIEFS_SCANNER_TICKERS"

STATUS_MEASURED = "measured"
STATUS_UNMEASURED = "unmeasured"
RULE_PASS = "pass"
RULE_FAIL = "instant_pass"
RULE_UNMEASURED = "unmeasured"
VERDICT_INSTANT_PASS = "INSTANT_PASS"
VERDICT_ALL_FOUR = "ALL_FOUR_PASS_HIGH_CONFIDENCE"
VERDICT_NOT_ALL_FOUR = "NOT_ALL_FOUR_HIGH"
VERDICT_LABELS: dict[str, str] = {
    VERDICT_INSTANT_PASS: "INSTANT PASS",
    VERDICT_ALL_FOUR: "All four pass with high confidence",
    VERDICT_NOT_ALL_FOUR: "Not all four pass with high confidence",
}
CONFIDENCE_WORDS: dict[str, int] = {"low": 2, "medium": 3, "high": 5}

CAVEATS: tuple[str, ...] = (
    "Research only. Display surface. Not a trade recommendation.",
    "Default synthesis is deterministic and spends $0.",
    "Missing numbers stay unmeasured. Empty books are not a measurement.",
    "execution_enabled is false.",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_ticker(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    ticker = value.strip().upper()
    return ticker if TICKER_RE.fullmatch(ticker) else None


def skill_root() -> Path:
    raw = (os.getenv(SKILL_DIR_ENV) or "").strip()
    return Path(raw) if raw else SKILL_DIR


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, digits: int = 4) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _pct_change(new: float | None, old: float | None) -> float | None:
    if new is None or old is None or old == 0:
        return None
    return (new / old - 1.0) * 100.0


def _sma(closes: list[float], window: int) -> float | None:
    if window <= 0 or len(closes) < window:
        return None
    sample = closes[-window:]
    if any(not math.isfinite(item) for item in sample):
        return None
    return sum(sample) / float(window)


def _horizon_return(closes: list[float], sessions: int) -> float | None:
    if sessions <= 0 or len(closes) <= sessions:
        return None
    return _pct_change(closes[-1], closes[-1 - sessions])


def _unmeasured(reason: str, **extra: Any) -> dict[str, Any]:
    payload = {"status": STATUS_UNMEASURED, "reason": reason}
    payload.update(extra)
    return payload


def _measured(**fields: Any) -> dict[str, Any]:
    payload = {"status": STATUS_MEASURED, "reason": None}
    payload.update(fields)
    return payload


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _compact_roots() -> list[Path]:
    override = (os.getenv(COMPACT_DIR_ENV) or "").strip()
    if override:
        return [Path(override)]
    env_eodhd = (os.getenv("EODHD_COMPACT_DIR") or "").strip()
    roots: list[Path] = []
    if env_eodhd:
        roots.append(Path(env_eodhd))
    roots.append(skill_root() / "data" / "eodhd" / "compact")
    roots.append(REPO_ROOT / "data" / "eodhd" / "compact")
    unique: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        key = str(root)
        if key not in seen:
            unique.append(root)
            seen.add(key)
    return unique


def _read_bar_file(path: Path) -> list[dict[str, Any]]:
    try:
        import pandas as pd
    except Exception:
        return []
    try:
        frame = pd.read_parquet(path) if path.suffix.lower() == ".parquet" else pd.read_csv(path)
    except Exception as exc:
        LOG.warning("Could not read bars %s: %s", path.name, exc)
        return []
    if frame is None or getattr(frame, "empty", True):
        return []
    frame = frame.copy()
    frame.columns = [str(col).strip().lower() for col in frame.columns]
    if "adj close" in frame.columns and "close" not in frame.columns:
        frame = frame.rename(columns={"adj close": "close"})
    if "adj_close" in frame.columns and "close" not in frame.columns:
        frame = frame.rename(columns={"adj_close": "close"})
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
        frame = frame.dropna(subset=["date"]).set_index("date")
    if not isinstance(frame.index, pd.DatetimeIndex):
        try:
            frame.index = pd.to_datetime(frame.index, errors="coerce")
        except Exception:
            return []
    frame = frame.sort_index()
    rows: list[dict[str, Any]] = []
    for stamp, row in frame.iterrows():
        close = _finite(row.get("close"))
        if close is None:
            continue
        day = stamp.date().isoformat() if hasattr(stamp, "date") else str(stamp)[:10]
        rows.append(
            {
                "date": day,
                "open": _finite(row.get("open")),
                "high": _finite(row.get("high")),
                "low": _finite(row.get("low")),
                "close": close,
                "volume": _finite(row.get("volume")),
            }
        )
    return rows


def load_cached_bars(ticker: str) -> tuple[list[dict[str, Any]], str | None]:
    """Read local cached bars only. Never fetches."""
    symbol = ticker.upper()
    names = (f"{symbol}.parquet", f"{symbol}.csv", f"{symbol}.US.parquet", f"{symbol}.US.csv")
    folders = ("eod_extra", "eod", "")
    override = (os.getenv(COMPACT_DIR_ENV) or "").strip()
    for root in _compact_roots():
        for folder in folders:
            base = root / folder if folder else root
            for name in names:
                path = base / name
                if path.is_file():
                    rows = _read_bar_file(path)
                    if rows:
                        return rows, f"compact:{path.name}"
        if override:
            return [], None
    if override:
        return [], None
    try:
        from core.filing_intel.prices import load_daily_bars_with_source

        frame, source = load_daily_bars_with_source(
            symbol,
            skill_dir=skill_root(),
            allow_fetch=False,
        )
        if frame is None or getattr(frame, "empty", True):
            return [], None
        rows = []
        for stamp, row in frame.iterrows():
            close = _finite(row.get("close"))
            if close is None:
                continue
            day = stamp.date().isoformat() if hasattr(stamp, "date") else str(stamp)[:10]
            rows.append(
                {
                    "date": day,
                    "open": _finite(row.get("open")),
                    "high": _finite(row.get("high")),
                    "low": _finite(row.get("low")),
                    "close": close,
                    "volume": _finite(row.get("volume")),
                }
            )
        return rows, source
    except Exception as exc:
        LOG.warning("Cached bar fallback failed for %s: %s", symbol, exc)
        return [], None


def _closes(bars: list[dict[str, Any]]) -> list[float]:
    return [float(row["close"]) for row in bars if _finite(row.get("close")) is not None]


def _session_return(bars: list[dict[str, Any]], sessions: int) -> float | None:
    return _horizon_return(_closes(bars), sessions)


def _aligned_returns(
    left: list[dict[str, Any]], right: list[dict[str, Any]], sessions: int
) -> tuple[float | None, float | None]:
    left_map = {row["date"]: float(row["close"]) for row in left}
    right_map = {row["date"]: float(row["close"]) for row in right}
    dates = sorted(set(left_map) & set(right_map))
    if len(dates) <= sessions:
        return None, None
    start = dates[-1 - sessions]
    end = dates[-1]
    return _pct_change(left_map[end], left_map[start]), _pct_change(right_map[end], right_map[start])


def _sector_etf_for(ticker: str) -> str | None:
    try:
        from sector_strength import cached_ticker_sector_etf

        return cached_ticker_sector_etf(ticker, skill_dir=skill_root())
    except Exception as exc:
        LOG.warning("Sector cache read failed for %s: %s", ticker, exc)
        return None


def _open_session():
    url = (os.getenv(DATABASE_URL_ENV) or "").strip()
    if url:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        engine = create_engine(url, future=True)
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
        session = factory()
        session.info["owned_engine"] = engine
        return session
    try:
        from webapp.db import SessionLocal

        return SessionLocal()
    except Exception as exc:
        LOG.warning("Research brief DB session unavailable: %s", exc)
        return None


def _close_session(session: Any) -> None:
    if session is None:
        return
    engine = None
    info = getattr(session, "info", None)
    if isinstance(info, dict):
        engine = info.get("owned_engine")
    try:
        session.close()
    except Exception:
        pass
    if engine is not None:
        try:
            engine.dispose()
        except Exception:
            pass


def load_filing_intel(ticker: str) -> dict[str, Any]:
    session = _open_session()
    if session is None:
        return {
            "available": False,
            "reason": "no filing intel yet",
            "filings": [],
            "events": [],
            "fundamentals": None,
            "insider_trades": [],
        }
    try:
        from sqlalchemy import select

        from webapp.models import FiCompany, FiEvent, FiFiling, FiFundamentals, FiInsiderTrade

        company = session.scalars(select(FiCompany).where(FiCompany.ticker == ticker)).first()
        filings = list(
            session.scalars(
                select(FiFiling)
                .where(FiFiling.ticker == ticker, FiFiling.form.in_(("10-K", "10-Q", "8-K", "10-K/A", "10-Q/A")))
                .order_by(FiFiling.filing_date.desc())
                .limit(8)
            ).all()
        )
        events = list(
            session.scalars(
                select(FiEvent).where(FiEvent.ticker == ticker).order_by(FiEvent.event_date.desc()).limit(12)
            ).all()
        )
        fund_rows = list(
            session.scalars(
                select(FiFundamentals).where(FiFundamentals.ticker == ticker).order_by(FiFundamentals.as_of.desc()).limit(2)
            ).all()
        )
        fundamentals = fund_rows[0] if fund_rows else None
        prior_fundamentals = fund_rows[1] if len(fund_rows) > 1 else None
        insider_rows = list(
            session.scalars(
                select(FiInsiderTrade)
                .where(FiInsiderTrade.ticker == ticker)
                .order_by(FiInsiderTrade.transaction_date.desc())
                .limit(40)
            ).all()
        )
        peers = list(session.scalars(select(FiFundamentals).order_by(FiFundamentals.as_of.desc()).limit(80)).all())
        filing_rows = [
            {
                "form": row.form,
                "filing_date": row.filing_date,
                "accession": row.accession,
                "items": row.items,
            }
            for row in filings
        ]
        event_rows = [
            {
                "event_date": row.event_date,
                "change_type": row.change_type,
                "summary": row.summary,
                "direction": row.direction,
                "severity": row.severity,
                "tags": list(row.tags_json or []),
                "section_key": row.section_key,
            }
            for row in events
        ]
        fund = None
        if fundamentals is not None:
            fund = {
                "as_of": fundamentals.as_of,
                "period_end": fundamentals.period_end,
                "price": _finite(fundamentals.price),
                "shares_diluted": _finite(fundamentals.shares_diluted),
                "shares_yoy_pct": _finite(fundamentals.shares_yoy_pct),
                "market_cap": _finite(fundamentals.market_cap),
                "ttm_revenue": _finite(fundamentals.ttm_revenue),
                "revenue_yoy_pct": _finite(fundamentals.revenue_yoy_pct),
                "gross_margin_pct": _finite(fundamentals.gross_margin_pct),
                "operating_margin_pct": _finite(fundamentals.operating_margin_pct),
                "ttm_eps_diluted": _finite(fundamentals.ttm_eps_diluted),
                "ttm_net_income": _finite(fundamentals.ttm_net_income),
                "ttm_operating_income": _finite(fundamentals.ttm_operating_income),
                "net_cash": _finite(fundamentals.net_cash),
                "debt_total": _finite(fundamentals.debt_total),
                "fcf_yield_pct": _finite(fundamentals.fcf_yield_pct),
                "cash_sti": _finite(fundamentals.cash_sti),
            }
            if prior_fundamentals is not None:
                fund["revenue_yoy_pct_prior"] = _finite(prior_fundamentals.revenue_yoy_pct)
                fund["gross_margin_pct_prior"] = _finite(prior_fundamentals.gross_margin_pct)
                fund["operating_margin_pct_prior"] = _finite(prior_fundamentals.operating_margin_pct)
                fund["ttm_eps_diluted_prior"] = _finite(prior_fundamentals.ttm_eps_diluted)
                fund["ttm_net_income_prior"] = _finite(prior_fundamentals.ttm_net_income)
                fund["ttm_operating_income_prior"] = _finite(prior_fundamentals.ttm_operating_income)
                fund["prior_as_of"] = prior_fundamentals.as_of
        insider_trades = [
            {
                "accession": row.accession,
                "owner_name": row.owner_name,
                "owner_cik": row.owner_cik,
                "transaction_date": row.transaction_date,
                "code": row.code,
                "shares": _finite(row.shares),
                "price": _finite(row.price),
                "value_usd": _finite(row.value_usd),
                "is_director": bool(row.is_director),
                "is_officer": bool(row.is_officer),
                "officer_title": row.officer_title,
            }
            for row in insider_rows
        ]
        peer_rows = []
        seen: set[str] = set()
        for row in peers:
            symbol = str(row.ticker or "").upper()
            if not symbol or symbol in seen:
                continue
            seen.add(symbol)
            peer_rows.append(
                {
                    "ticker": symbol,
                    "market_cap": _finite(row.market_cap),
                    "revenue_yoy_pct": _finite(row.revenue_yoy_pct),
                    "gross_margin_pct": _finite(row.gross_margin_pct),
                    "operating_margin_pct": _finite(row.operating_margin_pct),
                    "shares_yoy_pct": _finite(row.shares_yoy_pct),
                    "ttm_eps_diluted": _finite(row.ttm_eps_diluted),
                    "price": _finite(row.price),
                }
            )
        return {
            "available": bool(company or filing_rows or event_rows or fund),
            "reason": None if (company or filing_rows or event_rows or fund) else "no filing intel yet",
            "cik": getattr(company, "cik", None),
            "name": getattr(company, "name", None),
            "filings": filing_rows,
            "events": event_rows,
            "fundamentals": fund,
            "peers": peer_rows,
            "insider_trades": insider_trades,
        }
    except Exception as exc:
        LOG.warning("Filing intel read failed for %s: %s", ticker, exc)
        return {
            "available": False,
            "reason": "no filing intel yet",
            "filings": [],
            "events": [],
            "fundamentals": None,
            "insider_trades": [],
        }
    finally:
        _close_session(session)


def _snapshot_dir() -> Path:
    override = (os.getenv(FUNDAMENTALS_DIR_ENV) or "").strip()
    if override:
        return Path(override)
    return skill_root() / ".fundamentals_snapshots"


def load_snapshot_fundamentals(ticker: str) -> dict[str, Any] | None:
    root = _snapshot_dir() / ticker.upper()
    if not root.is_dir():
        try:
            from fundamentals_snapshot import snapshot_root

            root = snapshot_root(skill_root()) / ticker.upper()
        except Exception:
            return None
    if not root.is_dir():
        return None
    files = sorted(path for path in root.glob("*.json") if path.is_file())
    if not files:
        return None
    payload = _read_json(files[-1])
    if not payload:
        return None
    raw_info = payload.get("info")
    info: dict[str, Any] = raw_info if isinstance(raw_info, dict) else {}
    revenue_growth = _finite(info.get("revenueGrowth"))
    shares = _finite(info.get("sharesOutstanding"))
    float_shares = _finite(info.get("floatShares"))
    gross = _finite(info.get("grossMargins"))
    operating = _finite(info.get("operatingMargins"))
    prior_growth = _finite(info.get("revenueGrowthPrior"))
    if prior_growth is None:
        prior_growth = _finite(payload.get("revenue_yoy_pct_prior"))
        prior_growth_pct = prior_growth
    else:
        prior_growth_pct = prior_growth * 100.0
    prior_gross = _finite(info.get("grossMarginsPrior"))
    prior_operating = _finite(info.get("operatingMarginsPrior"))
    net_income = info.get("netIncomeToCommon")
    if net_income is None:
        net_income = info.get("netIncome")
    return {
        "as_of": payload.get("calendar_date_utc") or files[-1].stem,
        "source": "fundamentals_snapshot",
        "revenue_yoy_pct": None if revenue_growth is None else revenue_growth * 100.0,
        "gross_margin_pct": None if gross is None else gross * 100.0,
        "operating_margin_pct": None if operating is None else operating * 100.0,
        "market_cap": _finite(info.get("marketCap")),
        "shares_diluted": shares or float_shares,
        "trailing_pe": _finite(info.get("trailingPE")),
        "price": _finite(info.get("currentPrice") or info.get("regularMarketPrice")),
        "ttm_revenue": _finite(info.get("totalRevenue")),
        "debt_total": _finite(info.get("totalDebt")),
        "net_cash": None,
        "ttm_net_income": _finite(net_income),
        "revenue_yoy_pct_prior": prior_growth_pct,
        "gross_margin_pct_prior": None if prior_gross is None else prior_gross * 100.0,
        "operating_margin_pct_prior": None if prior_operating is None else prior_operating * 100.0,
    }


def _revenue_yoy_from_facts(facts: dict[str, Any] | None) -> float | None:
    if not facts:
        return None
    try:
        from core.filing_intel.fundamentals import REVENUE_TAGS, ttm_flow
    except Exception:
        return None
    ns = ((facts.get("facts") or {}).get("us-gaap") or {}) if isinstance(facts, dict) else {}
    current = ttm_flow(ns, REVENUE_TAGS, None)
    if not current or _finite(current.get("val")) in (None, 0):
        return None
    current_end = str(current.get("end") or "")[:10]
    if len(current_end) != 10:
        return None
    try:
        end = date.fromisoformat(current_end)
        prior_cutoff = date(end.year - 1, end.month, min(end.day, 28)).isoformat()
    except ValueError:
        return None
    prior = ttm_flow(ns, REVENUE_TAGS, prior_cutoff)
    prior_val = _finite((prior or {}).get("val"))
    current_val = _finite(current.get("val"))
    if current_val is None or prior_val in (None, 0):
        return None
    return (current_val / prior_val - 1.0) * 100.0


def _year_ago_cutoff(end_text: str) -> str | None:
    current_end = str(end_text or "")[:10]
    if len(current_end) != 10:
        return None
    try:
        end = date.fromisoformat(current_end)
        return date(end.year - 1, end.month, min(end.day, 28)).isoformat()
    except ValueError:
        return None


def _ttm_pair(ns: dict[str, Any], tags: tuple[str, ...], cutoff: str | None) -> tuple[float | None, str | None]:
    try:
        from core.filing_intel.fundamentals import ttm_flow
    except Exception:
        return None, None
    row = ttm_flow(ns, tags, cutoff)
    if not row:
        return None, None
    return _finite(row.get("val")), str(row.get("end") or "")[:10] or None


def prior_period_metrics_from_facts(facts: dict[str, Any] | None) -> dict[str, Any]:
    """Compute prior YoY growth and prior margins from cached companyfacts only."""
    empty: dict[str, Any] = {
        "revenue_yoy_pct_prior": None,
        "gross_margin_pct_prior": None,
        "operating_margin_pct_prior": None,
        "ttm_net_income": None,
        "ttm_operating_income": None,
        "ttm_net_income_prior": None,
        "ttm_operating_income_prior": None,
    }
    if not facts:
        return empty
    try:
        from core.filing_intel.fundamentals import REVENUE_TAGS
    except Exception:
        return empty
    ns = ((facts.get("facts") or {}).get("us-gaap") or {}) if isinstance(facts, dict) else {}
    current_rev, current_end = _ttm_pair(ns, REVENUE_TAGS, None)
    ni, _ni_end = _ttm_pair(ns, ("NetIncomeLoss",), None)
    opinc, _op_end = _ttm_pair(ns, ("OperatingIncomeLoss",), None)
    empty["ttm_net_income"] = ni
    empty["ttm_operating_income"] = opinc
    if not current_end:
        return empty
    prior_cutoff = _year_ago_cutoff(current_end)
    if not prior_cutoff:
        return empty
    prior_rev, prior_end = _ttm_pair(ns, REVENUE_TAGS, prior_cutoff)
    prior_gp, _ = _ttm_pair(ns, ("GrossProfit",), prior_cutoff)
    prior_op, _ = _ttm_pair(ns, ("OperatingIncomeLoss",), prior_cutoff)
    prior_ni, _ = _ttm_pair(ns, ("NetIncomeLoss",), prior_cutoff)
    empty["ttm_net_income_prior"] = prior_ni
    empty["ttm_operating_income_prior"] = prior_op
    if prior_rev not in (None, 0) and prior_gp is not None:
        empty["gross_margin_pct_prior"] = (prior_gp / prior_rev) * 100.0
    if prior_rev not in (None, 0) and prior_op is not None:
        empty["operating_margin_pct_prior"] = (prior_op / prior_rev) * 100.0
    if prior_end:
        earlier_cutoff = _year_ago_cutoff(prior_end)
        earlier_rev, _ = _ttm_pair(ns, REVENUE_TAGS, earlier_cutoff) if earlier_cutoff else (None, None)
        if prior_rev is not None and earlier_rev not in (None, 0):
            empty["revenue_yoy_pct_prior"] = (prior_rev / earlier_rev - 1.0) * 100.0
    return empty


def load_cached_companyfacts(ticker: str, cik: str | None) -> dict[str, Any] | None:
    if not cik:
        return None
    try:
        from core.companyfacts.client import load_cached_facts

        facts = load_cached_facts(str(cik).zfill(10), skill_root())
        return facts if isinstance(facts, dict) else None
    except Exception:
        pass
    cache = skill_root() / ".filing_intel" / "facts" / f"CIK{str(cik).zfill(10)}.json"
    return _read_json(cache)


def resolve_fundamentals(ticker: str, filing: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {
        "source": None,
        "as_of": None,
        "revenue_yoy_pct": None,
        "shares_yoy_pct": None,
        "gross_margin_pct": None,
        "operating_margin_pct": None,
        "market_cap": None,
        "ttm_revenue": None,
        "ttm_eps_diluted": None,
        "ttm_net_income": None,
        "ttm_operating_income": None,
        "ttm_eps_diluted_prior": None,
        "ttm_net_income_prior": None,
        "ttm_operating_income_prior": None,
        "revenue_yoy_pct_prior": None,
        "gross_margin_pct_prior": None,
        "operating_margin_pct_prior": None,
        "net_cash": None,
        "debt_total": None,
        "fcf_yield_pct": None,
        "price": None,
        "trailing_pe": None,
        "shares_diluted": None,
        "prior_as_of": None,
    }
    fi_fund = filing.get("fundamentals") if isinstance(filing.get("fundamentals"), dict) else None
    if fi_fund:
        merged.update({key: fi_fund.get(key, merged.get(key)) for key in merged})
        merged["source"] = "filing_intel"
        merged["as_of"] = fi_fund.get("as_of")
    snapshot = load_snapshot_fundamentals(ticker)
    if snapshot:
        for key, value in snapshot.items():
            if key in merged and merged.get(key) is None and value is not None:
                merged[key] = value
        if merged["source"] is None:
            merged["source"] = "fundamentals_snapshot"
            merged["as_of"] = snapshot.get("as_of")
    needs_facts = (
        merged.get("revenue_yoy_pct") is None
        or merged.get("shares_yoy_pct") is None
        or merged.get("revenue_yoy_pct_prior") is None
        or merged.get("gross_margin_pct_prior") is None
        or merged.get("operating_margin_pct_prior") is None
        or merged.get("ttm_net_income") is None
    )
    if needs_facts:
        facts = load_cached_companyfacts(ticker, filing.get("cik") if isinstance(filing.get("cik"), str) else None)
        if facts:
            if merged.get("revenue_yoy_pct") is None:
                merged["revenue_yoy_pct"] = _revenue_yoy_from_facts(facts)
            if merged.get("shares_yoy_pct") is None:
                try:
                    from core.filing_intel.fundamentals import shares_yoy

                    merged["shares_yoy_pct"] = shares_yoy(facts, None)
                except Exception:
                    pass
            prior_metrics = prior_period_metrics_from_facts(facts)
            for key, value in prior_metrics.items():
                if key in merged and merged.get(key) is None and value is not None:
                    merged[key] = value
            if merged["source"] is None:
                merged["source"] = "cached_companyfacts"
    return merged


def _dilution_flag(events: list[dict[str, Any]]) -> bool:
    for event in events:
        change = str(event.get("change_type") or "")
        tags = [str(tag).lower() for tag in (event.get("tags") or [])]
        summary = str(event.get("summary") or "").lower()
        if change == "dilution_or_offering" or "dilution" in tags or "offering" in summary:
            return True
    return False


def _criterion(key: str, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": key,
        "order": CRITERIA_ORDER.index(key) + 1,
        "title": CRITERIA_TITLES[key],
        **body,
    }


def build_sector_tailwind(ticker: str, bars: list[dict[str, Any]]) -> dict[str, Any]:
    etf = _sector_etf_for(ticker)
    spy_bars, spy_source = load_cached_bars("SPY")
    if not etf:
        return _criterion(
            "sector_tailwind",
            _unmeasured("sector_etf_unresolved", sector_etf=None, lookback_sessions=SECTOR_LOOKBACK),
        )
    etf_bars, etf_source = load_cached_bars(etf)
    sector_ret, spy_ret = _aligned_returns(etf_bars, spy_bars, SECTOR_LOOKBACK)
    name_ret, _spy_name = _aligned_returns(bars, spy_bars, SECTOR_LOOKBACK)
    if sector_ret is None or spy_ret is None:
        return _criterion(
            "sector_tailwind",
            _unmeasured(
                "sector_or_spy_bars_missing",
                sector_etf=etf,
                lookback_sessions=SECTOR_LOOKBACK,
                etf_source=etf_source,
                spy_source=spy_source,
            ),
        )
    relative = sector_ret - spy_ret
    lagging = sector_ret < spy_ret
    return _criterion(
        "sector_tailwind",
        _measured(
            sector_etf=etf,
            lookback_sessions=SECTOR_LOOKBACK,
            sector_return_pct=_round(sector_ret),
            spy_return_pct=_round(spy_ret),
            sector_minus_spy_pct=_round(relative),
            ticker_return_pct=_round(name_ret),
            lagging_spy=lagging,
            etf_source=etf_source,
            spy_source=spy_source,
            note="Sector ETF vs SPY over matched cached sessions.",
        ),
    )


def build_tech_moat(filing: dict[str, Any]) -> dict[str, Any]:
    filings = list(filing.get("filings") or [])
    events = list(filing.get("events") or [])
    if not filing.get("available") or (not filings and not events):
        return _criterion(
            "tech_level_and_moat",
            _unmeasured("no filing intel yet", filings=[], events=[], highlights=[]),
        )
    highlights = []
    for event in events[:8]:
        highlights.append(
            {
                "date": event.get("event_date"),
                "change_type": event.get("change_type"),
                "summary": event.get("summary"),
                "direction": event.get("direction"),
            }
        )
    return _criterion(
        "tech_level_and_moat",
        _measured(
            company_name=filing.get("name"),
            filings=filings,
            events=events,
            highlights=highlights,
            note="Local Filing Intel records only. Summaries are stored extracts, not a new model call.",
        ),
    )


def _peer_median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def build_fundamentals(ticker: str, fundamentals: dict[str, Any], filing: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "revenue_yoy_pct",
        "gross_margin_pct",
        "operating_margin_pct",
        "shares_yoy_pct",
        "market_cap",
        "net_cash",
        "debt_total",
        "fcf_yield_pct",
        "ttm_eps_diluted",
        "trailing_pe",
    )
    measured_any = any(fundamentals.get(key) is not None for key in keys)
    peers_raw = [row for row in (filing.get("peers") or []) if isinstance(row, dict) and row.get("ticker") != ticker]
    mcap = _finite(fundamentals.get("market_cap"))
    peers = []
    for row in peers_raw:
        peer_cap = _finite(row.get("market_cap"))
        if mcap and peer_cap and not (0.5 * mcap <= peer_cap <= 2.0 * mcap):
            continue
        peers.append(row)
        if len(peers) >= 8:
            break
    peer_growth = [_finite(row.get("revenue_yoy_pct")) for row in peers]
    peer_growth_vals = [item for item in peer_growth if item is not None]
    peer_block: dict[str, Any]
    if peer_growth_vals:
        peer_block = _measured(
            peer_count=len(peers),
            peer_tickers=[row.get("ticker") for row in peers],
            peer_median_revenue_yoy_pct=_round(_peer_median(peer_growth_vals)),
        )
    else:
        peer_block = _unmeasured("peer_fundamentals_missing", peer_count=0, peer_tickers=[])
    if not measured_any:
        return _criterion(
            "fundamentals_vs_peers",
            _unmeasured(
                "fundamentals_missing",
                source=fundamentals.get("source"),
                peers=peer_block,
            ),
        )
    pe = fundamentals.get("trailing_pe")
    price = _finite(fundamentals.get("price"))
    eps = _finite(fundamentals.get("ttm_eps_diluted"))
    if pe is None and price is not None and eps not in (None, 0):
        pe = price / eps
    return _criterion(
        "fundamentals_vs_peers",
        _measured(
            source=fundamentals.get("source"),
            as_of=fundamentals.get("as_of"),
            revenue_yoy_pct=_round(_finite(fundamentals.get("revenue_yoy_pct"))),
            gross_margin_pct=_round(_finite(fundamentals.get("gross_margin_pct"))),
            operating_margin_pct=_round(_finite(fundamentals.get("operating_margin_pct"))),
            shares_yoy_pct=_round(_finite(fundamentals.get("shares_yoy_pct"))),
            market_cap=_round(_finite(fundamentals.get("market_cap")), 2),
            ttm_revenue=_round(_finite(fundamentals.get("ttm_revenue")), 2),
            net_cash=_round(_finite(fundamentals.get("net_cash")), 2),
            debt_total=_round(_finite(fundamentals.get("debt_total")), 2),
            fcf_yield_pct=_round(_finite(fundamentals.get("fcf_yield_pct"))),
            trailing_pe=_round(_finite(pe)),
            peers=peer_block,
            note="Cached Filing Intel, snapshot, or companyfacts figures only.",
        ),
    )


def build_technical_alignment(bars: list[dict[str, Any]]) -> dict[str, Any]:
    closes = _closes(bars)
    close = closes[-1] if closes else None
    sma50 = _sma(closes, SMA_50)
    sma200 = _sma(closes, SMA_200)
    dist50 = _pct_change(close, sma50) if close is not None and sma50 is not None else None
    stage2 = None
    stage_reason = None
    if len(bars) >= SMA_200 and close is not None:
        try:
            import pandas as pd

            from stage_analysis import is_stage_2

            frame = pd.DataFrame(bars)
            frame["date"] = pd.to_datetime(frame["date"])
            frame = frame.set_index("date")
            stage2 = bool(is_stage_2(frame, skill_dir=skill_root()))
        except Exception as exc:
            stage_reason = f"stage2_unmeasured:{type(exc).__name__}"
            stage2 = None
    else:
        stage_reason = "insufficient_bars_for_stage2"
    if close is None or sma50 is None or sma200 is None:
        return _criterion(
            "technical_alignment",
            _unmeasured(
                "sma_history_incomplete",
                close=_round(close, 4),
                sma50=_round(sma50, 4),
                sma200=_round(sma200, 4),
                pct_above_sma50=_round(dist50),
                stage2=stage2,
                stage2_reason=stage_reason,
                bars=len(bars),
            ),
        )
    above50 = close > sma50
    above200 = close > sma200
    stacked = sma50 > sma200
    return _criterion(
        "technical_alignment",
        _measured(
            close=_round(close, 4),
            sma50=_round(sma50, 4),
            sma200=_round(sma200, 4),
            pct_above_sma50=_round(dist50),
            close_above_sma50=above50,
            close_above_sma200=above200,
            sma50_above_sma200=stacked,
            stage2=stage2,
            stage2_reason=stage_reason,
            as_of=bars[-1]["date"] if bars else None,
            bars=len(bars),
            note="SMAs use completed cached sessions only.",
        ),
    )


def build_price_action(bars: list[dict[str, Any]]) -> dict[str, Any]:
    spy_bars, spy_source = load_cached_bars("SPY")
    closes = _closes(bars)
    if len(closes) < 2:
        return _criterion("price_action", _unmeasured("price_bars_missing", spy_source=spy_source))
    ret_1, spy_1 = _aligned_returns(bars, spy_bars, 1)
    ret_5, spy_5 = _aligned_returns(bars, spy_bars, 5)
    ret_20, spy_20 = _aligned_returns(bars, spy_bars, 20)
    window = bars[-WEEK_52:] if len(bars) >= 2 else bars
    highs = [_finite(row.get("high")) or _finite(row.get("close")) for row in window]
    lows = [_finite(row.get("low")) or _finite(row.get("close")) for row in window]
    high_vals = [item for item in highs if item is not None]
    low_vals = [item for item in lows if item is not None]
    last = bars[-1]
    close = _finite(last.get("close"))
    high_52 = max(high_vals) if high_vals else None
    low_52 = min(low_vals) if low_vals else None
    volumes = [_finite(row.get("volume")) for row in bars[-50:]]
    vol_vals = [item for item in volumes if item is not None]
    last_vol = _finite(last.get("volume"))
    avg_vol = (sum(vol_vals) / len(vol_vals)) if vol_vals else None
    high = _finite(last.get("high"))
    low = _finite(last.get("low"))
    range_pct = ((high - low) / close * 100.0) if high is not None and low is not None and close else None
    measured_returns = any(item is not None for item in (ret_1, ret_5, ret_20))
    if not measured_returns and close is None:
        return _criterion("price_action", _unmeasured("price_bars_missing", spy_source=spy_source))
    status_body = _measured if measured_returns or close is not None else _unmeasured
    if status_body is _unmeasured:
        return _criterion("price_action", _unmeasured("price_bars_missing"))
    return _criterion(
        "price_action",
        _measured(
            as_of=last.get("date"),
            close=_round(close, 4),
            return_1d_pct=_round(ret_1 if ret_1 is not None else _session_return(bars, 1)),
            return_5d_pct=_round(ret_5 if ret_5 is not None else _session_return(bars, 5)),
            return_20d_pct=_round(ret_20 if ret_20 is not None else _session_return(bars, 20)),
            spy_return_1d_pct=_round(spy_1),
            spy_return_5d_pct=_round(spy_5),
            spy_return_20d_pct=_round(spy_20),
            excess_1d_pct=_round(None if ret_1 is None or spy_1 is None else ret_1 - spy_1),
            excess_5d_pct=_round(None if ret_5 is None or spy_5 is None else ret_5 - spy_5),
            excess_20d_pct=_round(None if ret_20 is None or spy_20 is None else ret_20 - spy_20),
            volume=_round(last_vol, 2),
            volume_vs_50d=_round(None if last_vol is None or not avg_vol else last_vol / avg_vol),
            range_pct=_round(range_pct),
            high_52w=_round(high_52, 4),
            low_52w=_round(low_52, 4),
            pct_from_52w_high=_round(_pct_change(close, high_52)),
            pct_from_52w_low=_round(_pct_change(close, low_52)),
            spy_source=spy_source,
            note="Returns vs SPY use matched cached sessions when both series exist.",
        ),
    )


def _rule(
    rule_id: str,
    *,
    status: str,
    measured_value: Any,
    threshold: Any,
    detail: str,
) -> dict[str, Any]:
    return {
        "id": rule_id,
        "status": status,
        "triggered": status == RULE_FAIL,
        "measured_value": measured_value,
        "threshold": threshold,
        "detail": detail,
    }


def evaluate_instant_pass(
    *,
    fundamentals: dict[str, Any],
    sector: dict[str, Any],
    technical: dict[str, Any],
    filing: dict[str, Any],
) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    revenue = _finite(fundamentals.get("revenue_yoy_pct"))
    catalyst_tier = best_catalyst_tier(filing)
    if revenue is None:
        rules.append(
            _rule(
                "shrinking_revenue",
                status=RULE_UNMEASURED,
                measured_value=None,
                threshold={"yoy_pct_lt": 0.0, "tier1_exception": True},
                detail="YoY revenue growth is unmeasured.",
            )
        )
    else:
        shrinking = revenue < 0.0
        triggered = bool(shrinking and catalyst_tier != 1)
        if shrinking and catalyst_tier == 1:
            detail = f"YoY revenue growth {revenue:.4f}% allowed with a pending Tier 1 catalyst"
        elif shrinking:
            detail = f"YoY revenue growth {revenue:.4f}% without a Tier 1 catalyst"
        else:
            detail = f"YoY revenue growth {revenue:.4f}%"
        rules.append(
            _rule(
                "shrinking_revenue",
                status=RULE_FAIL if triggered else RULE_PASS,
                measured_value=_round(revenue),
                threshold={"yoy_pct_lt": 0.0, "tier1_exception": True, "catalyst_tier": catalyst_tier},
                detail=detail,
            )
        )

    shares = _finite(fundamentals.get("shares_yoy_pct"))
    dilution_flag = _dilution_flag(list(filing.get("events") or []))
    if shares is None and not dilution_flag:
        rules.append(
            _rule(
                "heavy_dilution",
                status=RULE_UNMEASURED,
                measured_value=None,
                threshold={"shares_yoy_pct_gt": DILUTION_YOY_PCT},
                detail="Share-count change and filing dilution flag are unmeasured.",
            )
        )
    else:
        triggered = bool(dilution_flag or (shares is not None and shares > DILUTION_YOY_PCT))
        rules.append(
            _rule(
                "heavy_dilution",
                status=RULE_FAIL if triggered else RULE_PASS,
                measured_value={"shares_yoy_pct": _round(shares), "dilution_flag": dilution_flag},
                threshold={"shares_yoy_pct_gt": DILUTION_YOY_PCT},
                detail="Heavy equity dilution flag from filings/fundamentals."
                if dilution_flag
                else f"YoY diluted share count growth {shares:.4f}%",
            )
        )

    if sector.get("status") != STATUS_MEASURED:
        rules.append(
            _rule(
                "weak_sector",
                status=RULE_UNMEASURED,
                measured_value=None,
                threshold={"sector_return_lt_spy": True},
                detail="Sector vs SPY is unmeasured.",
            )
        )
    else:
        lagging = bool(sector.get("lagging_spy"))
        rules.append(
            _rule(
                "weak_sector",
                status=RULE_FAIL if lagging else RULE_PASS,
                measured_value={
                    "sector_return_pct": sector.get("sector_return_pct"),
                    "spy_return_pct": sector.get("spy_return_pct"),
                    "sector_minus_spy_pct": sector.get("sector_minus_spy_pct"),
                    "sector_etf": sector.get("sector_etf"),
                },
                threshold={"sector_return_lt_spy": True, "lookback_sessions": SECTOR_LOOKBACK},
                detail="Sector lagging SPY / weak sector regime." if lagging else "Sector is not lagging SPY.",
            )
        )

    dist = _finite(technical.get("pct_above_sma50"))
    close = _finite(technical.get("close"))
    sma50 = _finite(technical.get("sma50"))
    if dist is None or close is None or sma50 is None:
        rules.append(
            _rule(
                "extended_above_50d",
                status=RULE_UNMEASURED,
                measured_value=None,
                threshold={"pct_above_sma50_gt": EXTENDED_ABOVE_50D_PCT},
                detail="Distance above the 50-day SMA is unmeasured.",
            )
        )
    else:
        triggered = dist > EXTENDED_ABOVE_50D_PCT
        rules.append(
            _rule(
                "extended_above_50d",
                status=RULE_FAIL if triggered else RULE_PASS,
                measured_value=_round(dist),
                threshold={"pct_above_sma50_gt": EXTENDED_ABOVE_50D_PCT, "formula": "(close / sma50 - 1) * 100"},
                detail=f"Last close is {dist:.4f}% vs 50-day SMA.",
            )
        )
    return rules


def parse_sam_confidence(value: Any) -> tuple[Any, int | None]:
    """Return (payload value, numeric 1-5). Unset stays None. Invalid raises."""
    if value is None:
        return None, None
    if isinstance(value, bool):
        raise ValueError("invalid_sam_confidence")
    if isinstance(value, int):
        if 1 <= value <= 5:
            return value, value
        raise ValueError("invalid_sam_confidence")
    if isinstance(value, float) and value.is_integer():
        return parse_sam_confidence(int(value))
    text = str(value).strip().lower()
    if not text or text in {"null", "none", "unset"}:
        return None, None
    if text in CONFIDENCE_WORDS:
        return text, CONFIDENCE_WORDS[text]
    if text.isdigit():
        return parse_sam_confidence(int(text))
    raise ValueError("invalid_sam_confidence")


def high_confidence_for(raw: Any, numeric: int | None) -> bool:
    if isinstance(raw, str) and raw.strip().lower() == "high":
        return True
    return bool(numeric is not None and numeric >= 4)


def verdict_for(
    rules: list[dict[str, Any]],
    pillars: list[dict[str, Any]],
    *,
    sam_confidence_raw: Any = None,
    sam_confidence_num: int | None = None,
) -> tuple[str, list[str], str]:
    triggered = [str(rule["id"]) for rule in rules if rule.get("triggered")]
    if triggered:
        return VERDICT_INSTANT_PASS, triggered, "Instant-pass rule triggered: " + ", ".join(triggered)
    four_pass = all_four_pillars_pass(pillars)
    high_conf = high_confidence_for(sam_confidence_raw, sam_confidence_num)
    if four_pass and high_conf:
        return VERDICT_ALL_FOUR, [], "All four pillars scored >= 4 and Sam confidence is high."
    reasons: list[str] = []
    by_id = {str(row.get("id")): row for row in pillars}
    for pillar_id in PILLAR_ORDER:
        row = by_id.get(pillar_id) or {}
        score = row.get("score")
        label = str(row.get("label") or pillar_id)
        if score is None:
            reasons.append(f"{label} is unmeasured")
        elif not isinstance(score, int) or score < 4:
            reasons.append(f"{label} scored {score}")
    if not high_conf:
        if sam_confidence_raw is None:
            reasons.append("Sam confidence is unset")
        else:
            reasons.append(f"Sam confidence is {sam_confidence_raw}")
    if not reasons:
        reasons.append("Not all four pass with high confidence")
    return VERDICT_NOT_ALL_FOUR, [], "; ".join(reasons)


def maybe_llm_narrative(brief: dict[str, Any], *, allow_llm: bool = False) -> dict[str, Any]:
    """Optional narrative hook. Default path never calls a model and spends $0.

    If a caller ever sets ``allow_llm``, this still refuses to invent a model
    call here: Filing Intel owns the nightly $1 / 400-call cap, and this
    function never writes LLM_MODEL_NAME or LLM_BASE_URL.
    """
    brief["llm_spend_usd"] = 0.0
    brief["narrative_mode"] = "deterministic"
    brief["llm_hook_invoked"] = bool(allow_llm)
    if allow_llm:
        brief["narrative_mode"] = "llm_refused_use_filing_intel_nightly_cap"
        brief["llm_note"] = (
            "Optional LLM narrative is off by default. Any future call must reuse "
            "the Filing Intel nightly cap and must not set LLM_MODEL_NAME or LLM_BASE_URL."
        )
    return brief


def build_research_brief(
    ticker: str,
    *,
    allow_llm: bool = False,
    sam_confidence: Any = None,
    capital_flow_provider_id: str | None = None,
) -> dict[str, Any]:
    symbol = normalize_ticker(ticker)
    generated_at = utc_now_iso()
    if symbol is None:
        raise ValueError("invalid_ticker")
    confidence_raw, confidence_num = parse_sam_confidence(sam_confidence)
    bars, bar_source = load_cached_bars(symbol)
    spy_bars, _spy_source = load_cached_bars("SPY")
    filing = load_filing_intel(symbol)
    fundamentals = resolve_fundamentals(symbol, filing)
    sector = build_sector_tailwind(symbol, bars)
    moat = build_tech_moat(filing)
    funds = build_fundamentals(symbol, fundamentals, filing)
    technical = build_technical_alignment(bars)
    price = build_price_action(bars)
    criteria = [sector, moat, funds, technical, price]
    rules = evaluate_instant_pass(
        fundamentals=fundamentals,
        sector=sector,
        technical=technical,
        filing=filing,
    )
    compact_override = (os.getenv(COMPACT_DIR_ENV) or "").strip()
    skill_override = (os.getenv(SKILL_DIR_ENV) or "").strip()
    provider = get_capital_flow_provider(capital_flow_provider_id)
    pillars = build_four_pillars(
        symbol,
        bars=bars,
        spy_bars=spy_bars,
        filing=filing,
        fundamentals=fundamentals,
        technical=technical,
        provider=provider,
        compact_dir=Path(compact_override) if compact_override else None,
        skill_dir=Path(skill_override) if skill_override else skill_root(),
    )
    four_pass = all_four_pillars_pass(pillars)
    high_conf = high_confidence_for(confidence_raw, confidence_num)
    verdict, reasons, verdict_reason = verdict_for(
        rules,
        pillars,
        sam_confidence_raw=confidence_raw,
        sam_confidence_num=confidence_num,
    )
    brief = {
        "schema_id": SCHEMA_ID,
        "ticker": symbol,
        "generated_at_utc": generated_at,
        "as_of": bars[-1]["date"] if bars else fundamentals.get("as_of"),
        "verdict": verdict,
        "verdict_label": VERDICT_LABELS.get(verdict, verdict),
        "verdict_reason": verdict_reason,
        "instant_pass_reasons": reasons,
        "instant_pass_rules": rules,
        "criteria": criteria,
        "criteria_order": list(CRITERIA_ORDER),
        "pillars": pillars,
        "pillar_order": list(PILLAR_ORDER),
        **pillar_label_payload(),
        "all_four_pillars_pass": four_pass,
        "high_confidence": high_conf,
        "sam_confidence": confidence_raw,
        "sam_confidence_numeric": confidence_num,
        "capital_flow_provider_id": provider.provider_id,
        "bar_source": bar_source,
        "bar_count": len(bars),
        "llm_spend_usd": 0.0,
        "display_only": True,
        "execution_enabled": False,
        "promotion": False,
        "places_order": False,
        "caveats": list(CAVEATS),
    }
    return maybe_llm_narrative(brief, allow_llm=allow_llm)


def _scanner_tickers() -> list[str]:
    raw = (os.getenv(SCANNER_TICKERS_ENV) or "").strip()
    found: list[str] = []
    if raw:
        for part in raw.split(","):
            symbol = normalize_ticker(part)
            if symbol and symbol not in found:
                found.append(symbol)
        return found
    session = _open_session()
    if session is None:
        return []
    try:
        from sqlalchemy import select

        from webapp.models import AppState

        rows = list(session.scalars(select(AppState).where(AppState.key == "last_scan")).all())
        for row in rows:
            payload = row.value_json if isinstance(row.value_json, dict) else {}
            raw_signals = payload.get("signals")
            signals: list[Any] = raw_signals if isinstance(raw_signals, list) else []
            for item in signals:
                ticker = None
                if isinstance(item, dict):
                    ticker = item.get("ticker") or item.get("symbol")
                elif isinstance(item, str):
                    ticker = item
                symbol = normalize_ticker(str(ticker or ""))
                if symbol and symbol not in found:
                    found.append(symbol)
    except Exception as exc:
        LOG.warning("Scanner ticker list unavailable: %s", exc)
    finally:
        _close_session(session)
    return found


def list_research_brief_universe() -> list[dict[str, str]]:
    ordered: list[dict[str, str]] = []
    seen: set[str] = set()
    for ticker in BENCH_TICKERS:
        ordered.append({"ticker": ticker, "source": "bench"})
        seen.add(ticker)
    for ticker in _scanner_tickers():
        if ticker in seen:
            continue
        ordered.append({"ticker": ticker, "source": "scanner"})
        seen.add(ticker)
        if len(ordered) >= LIST_CAP:
            break
    return ordered[:LIST_CAP]


def build_research_brief_list() -> dict[str, Any]:
    rows = []
    for item in list_research_brief_universe():
        ticker = item["ticker"]
        try:
            brief = build_research_brief(ticker)
            rows.append(
                {
                    "ticker": ticker,
                    "source": item["source"],
                    "verdict": brief.get("verdict"),
                    "instant_pass_reasons": brief.get("instant_pass_reasons") or [],
                    "as_of": brief.get("as_of"),
                    "llm_spend_usd": 0.0,
                }
            )
        except Exception as exc:
            LOG.warning("Brief list row failed for %s: %s", ticker, exc)
            rows.append(
                {
                    "ticker": ticker,
                    "source": item["source"],
                    "verdict": VERDICT_NOT_ALL_FOUR,
                    "instant_pass_reasons": [],
                    "as_of": None,
                    "error": "brief_unavailable",
                    "llm_spend_usd": 0.0,
                }
            )
    return {
        "schema_id": SCHEMA_ID,
        "count": len(rows),
        "cap": LIST_CAP,
        "bench": list(BENCH_TICKERS),
        "rows": rows,
        "llm_spend_usd": 0.0,
        "display_only": True,
        "execution_enabled": False,
        "generated_at_utc": utc_now_iso(),
    }
