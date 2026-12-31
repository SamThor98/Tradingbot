"""Fixture and live orchestration helpers for Filing Intelligence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from sec_filing_reader import _normalize_text
from webapp.models import FiCompany, FiFiling, FiFloorScreen, FiFundamentals, FiWatchlist

from .changes import available_as_of, canonicalize_clock
from .chart_floor import evaluate_chart_floor
from .dilution import detect_dilution, shelf_hits
from .earnings import estimate_next_earnings, gap_stats, trim_flags
from .eightk import classify_8k
from .floor_screen import regime_from_iwm, screen_ticker
from .fundamentals import compute_fundamentals, load_overrides
from .ingest import ingest_tickers
from .prices import adv50_usd, last_completed_close, load_daily_bars
from .settings import cache_root, ensure_cache_dirs, sha256_text
from .store import BENCH, WATCH, model_to_dict, seed_watchlist, upsert_event, upsert_filing

if TYPE_CHECKING:
    import requests

EVAL_TICKERS = ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM", "COLM", "UFPI", "BOOT", "ITRI"]


def _load_json(path: Path) -> dict[str, Any]:
    import gzip

    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    gz = Path(str(path) + ".gz")
    return json.loads(gzip.open(gz, "rt", encoding="utf-8").read())


def _load_text(path: Path) -> str:
    import gzip

    if path.suffix == ".gz" and path.is_file():
        return gzip.open(path, "rt", encoding="utf-8", errors="replace").read()
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="replace")
    gz = Path(str(path) + ".gz")
    if gz.is_file():
        return gzip.open(gz, "rt", encoding="utf-8", errors="replace").read()
    return ""


def seed_from_fixtures(
    session: Session,
    fixture_dir: Path,
    *,
    skill_dir: Path,
    as_of: str = "2026-12-28",
    tickers: list[str] | None = None,
) -> dict[str, Any]:
    ensure_cache_dirs(skill_dir)
    seed_watchlist(session)
    tickers = tickers or EVAL_TICKERS
    submissions = {}
    cik_by = {}
    for ticker in tickers:
        sub = _load_json(fixture_dir / ticker / "submissions.json")
        submissions[ticker] = sub
        cik_by[ticker] = str(sub.get("cik")).zfill(10)
    from .edgar_client import EdgarClient

    class _NoNet:
        def get(self, *args, **kwargs):
            raise RuntimeError("network disabled in fixture seed")

    client = EdgarClient("Desk research bot desk@examplecorp.com", session=cast("requests.Session", _NoNet()), rps=8.0)
    ingest_tickers(
        session,
        client,
        tickers,
        skill_dir=skill_dir,
        submissions_by_ticker=submissions,
        cik_by_ticker=cik_by,
        fetch_docs=False,
    )
    events = []
    for ticker in tickers:
        tdir = fixture_dir / ticker
        cik = cik_by[ticker]
        # Attach recorded documents onto filing rows.
        for path in list(tdir.glob("*.html")) + list(tdir.glob("*.html.gz")) + list(tdir.glob("*.xml")):
            name = path.name[:-3] if path.name.endswith(".gz") else path.name
            accession = None
            for part in name.replace(".html", "").replace(".xml", "").split("_"):
                if part.count("-") == 2:
                    accession = part
            if not accession:
                continue
            raw = _load_text(path)
            text = raw if name.endswith(".xml") else _normalize_text(raw)
            dest = cache_root(skill_dir) / "filings" / cik / f"{accession}.txt"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
            row = session.get(FiFiling, accession)
            filing_date = row.filing_date if row else as_of
            form = row.form if row else name.split("_")[0]
            items = row.items if row else None
            upsert_filing(
                session,
                {
                    "accession": accession,
                    "cik": cik,
                    "ticker": ticker,
                    "form": form,
                    "items": items,
                    "filing_date": filing_date,
                    "text_path": str(dest),
                    "text_sha256": sha256_text(text),
                    "parse_status": "ok",
                    "filing_url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/",
                },
            )
            if str(form).startswith("8-K"):
                for event in classify_8k(
                    ticker=ticker,
                    cik=cik,
                    accession=accession,
                    filing_date=filing_date,
                    items=items,
                    text=text,
                ):
                    upsert_event(session, event)
                    events.append(event)
        session.commit()
    screens = run_screen(session, fixture_dir=fixture_dir, skill_dir=skill_dir, as_of=as_of, tickers=tickers)
    return {"tickers": tickers, "events": len(events), "screens": len(screens)}


def watchlist_tickers(session: Session) -> list[str]:
    seed_watchlist(session)
    roles = [row.ticker for row in session.scalars(select(FiWatchlist)).all()]
    universe = [
        row.ticker
        for row in session.scalars(select(FiCompany).where(FiCompany.in_universe.is_(True))).all()
        if row.ticker
    ]
    ordered: list[str] = []
    for ticker in list(BENCH) + list(WATCH) + EVAL_TICKERS + roles + universe:
        symbol = str(ticker or "").upper()
        if symbol and symbol not in ordered:
            ordered.append(symbol)
    return ordered


def resolve_cik_map(session: Session, tickers: list[str], skill_dir: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for row in session.scalars(select(FiCompany)).all():
        if row.ticker and row.cik:
            mapping[row.ticker.upper()] = str(row.cik).zfill(10)
    missing = [t for t in tickers if t.upper() not in mapping]
    if missing:
        try:
            from core.companyfacts.client import load_ticker_index

            index = load_ticker_index(skill_dir)
            for ticker in missing:
                cik = index.get(ticker.upper())
                if cik:
                    mapping[ticker.upper()] = str(cik).zfill(10)
        except Exception:
            pass
    return mapping


def load_live_facts(ticker: str, cik: str | None, skill_dir: Path) -> dict[str, Any]:
    cache = cache_root(skill_dir) / "facts"
    cache.mkdir(parents=True, exist_ok=True)
    if cik:
        local = cache / f"CIK{str(cik).zfill(10)}.json"
        if local.is_file():
            return json.loads(local.read_text(encoding="utf-8"))
    try:
        from core.companyfacts.client import fetch_companyfacts, load_cached_facts, lookup_cik

        resolved = cik or lookup_cik(ticker, skill_dir)
        cached = load_cached_facts(resolved, skill_dir)
        if cached:
            return cached
        facts = fetch_companyfacts(ticker, skill_dir=skill_dir)
        if facts and resolved:
            (cache / f"CIK{str(resolved).zfill(10)}.json").write_text(json.dumps(facts), encoding="utf-8")
        return facts or {}
    except Exception:
        return {}


def screen_as_of_date(as_of: str) -> str:
    """Canonical calendar cutoff for a screen. Malformed clocks fail closed."""
    clock = canonicalize_clock(as_of)
    if not clock["ok"] or not clock.get("date"):
        raise ValueError("malformed_as_of")
    return str(clock["date"])


def filing_row_available_as_of(row: dict[str, Any], as_of: str) -> bool:
    filed = str(row.get("filing_date") or "")
    if not filed or filed > as_of:
        return False
    accepted = str(row.get("accepted_at") or "").strip()
    if not accepted:
        return True
    accepted_clock = canonicalize_clock(accepted)
    if not accepted_clock["ok"] or not accepted_clock.get("date"):
        return False
    return str(accepted_clock["date"]) <= as_of


def _prior_screen(session: Session, ticker: str, as_of: str) -> FiFloorScreen | None:
    rows = session.scalars(
        select(FiFloorScreen)
        .where(FiFloorScreen.ticker == ticker, FiFloorScreen.screen_date < as_of)
        .order_by(FiFloorScreen.screen_date.desc())
    ).all()
    return rows[0] if rows else None


def run_screen(
    session: Session,
    *,
    fixture_dir: Path | None,
    skill_dir: Path,
    as_of: str,
    tickers: list[str] | None = None,
) -> list[dict[str, Any]]:
    as_of = screen_as_of_date(as_of)
    tickers = tickers or (EVAL_TICKERS if fixture_dir else watchlist_tickers(session))
    overrides = load_overrides(skill_dir)
    cik_by = {} if fixture_dir else resolve_cik_map(session, tickers, skill_dir)
    iwm = load_daily_bars("IWM", skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
    regime = regime_from_iwm(iwm)
    as_of_clock = canonicalize_clock(as_of)
    out = []
    for ticker in tickers:
        facts_path = (fixture_dir / ticker / "companyfacts.json") if fixture_dir else None
        if facts_path:
            facts = _load_json(facts_path)
        else:
            facts = load_live_facts(ticker, cik_by.get(ticker.upper()), skill_dir)
        bars = load_daily_bars(ticker, skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir)
        price, price_date = last_completed_close(bars)
        filings = [
            model_to_dict(row)
            for row in session.scalars(select(FiFiling).where(FiFiling.ticker == ticker)).all()
            if available_as_of(row, as_of_clock) and filing_row_available_as_of(model_to_dict(row), as_of)
        ]
        text = ""
        for filing in sorted(filings, key=lambda r: r.get("filing_date") or "", reverse=True):
            if filing.get("text_path") and str(filing.get("form") or "").startswith("10-"):
                try:
                    text = Path(filing["text_path"]).read_text(encoding="utf-8")
                    break
                except OSError:
                    continue
        fund = compute_fundamentals(
            facts,
            ticker=ticker,
            price=price,
            price_date=price_date,
            adv50=adv50_usd(bars),
            filing_text=text,
            cutoff=as_of,
            overrides=overrides,
        )
        if bars is not None and len(bars) >= 2 and price:
            high = float(bars["high"].iloc[-252:].max())
            fund["drawdown_52w_pct"] = 100.0 * (price / high - 1.0) if high else None
        chart = evaluate_chart_floor(bars, skill_dir=skill_dir)
        if bars is None or bars.empty:
            chart = dict(chart)
            chart["reason"] = "no_bars"
            fund["price_reason"] = "no_bars"
        stats = gap_stats(filings, bars, last_n=8, as_of=as_of)
        nxt = estimate_next_earnings(filings, as_of)
        earnings = {
            **stats,
            **nxt,
            "pre_earnings_trim": trim_flags(stats),
            "pre_earnings_trim_date": None,
        }
        cik = str(facts.get("cik") or cik_by.get(ticker.upper()) or "").zfill(10)
        dilution = detect_dilution(filings, ticker=ticker, cik=cik, as_of=as_of)
        shelf = shelf_hits(filings, as_of, 1095)
        fund["shelf_hits_json"] = shelf
        screen = screen_ticker(
            ticker=ticker,
            fund=fund,
            chart=chart,
            earnings=earnings,
            dilution_events=dilution,
            shelf=shelf,
            regime=regime,
            skill_dir=skill_dir,
        )
        previous = _prior_screen(session, ticker, as_of)
        screen["is_new_entrant"] = bool(
            screen.get("tier") == "ready" and (previous is None or previous.tier != "ready")
        )
        fund_cols = {col.name for col in FiFundamentals.__table__.columns}
        screen_cols = {col.name for col in FiFloorScreen.__table__.columns}
        session.merge(FiFundamentals(**{k: fund.get(k) for k in fund_cols if k != "as_of"}, as_of=as_of))
        session.merge(FiFloorScreen(**{k: screen.get(k) for k in screen_cols if k != "screen_date"}, screen_date=as_of))
        out.append({"fundamentals": fund, "screen": screen, "chart": chart, "regime": regime})
    session.commit()
    return out


def run_live_ingest(
    session: Session,
    *,
    skill_dir: Path,
    tickers: list[str],
    fetch_docs: bool = True,
    backfill_days: int | None = None,
) -> dict[str, Any]:
    cik_by = resolve_cik_map(session, tickers, skill_dir)
    result = ingest_tickers(
        session,
        None,
        tickers,
        skill_dir=skill_dir,
        cik_by_ticker=cik_by,
        fetch_docs=fetch_docs,
        backfill_days=backfill_days,
    )
    if backfill_days is not None:
        result["backfill_days"] = backfill_days
    return result
