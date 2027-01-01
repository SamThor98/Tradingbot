"""Quarterly XBRL fundamentals, growth, margins, dilution, and inflection."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from core.filing_intel.edgar_client import EdgarError
from core.filing_intel.fundamentals import REVENUE_TAGS, _facts_ns, _units

from .cache import load_stream, store_stream
from .client import COMPANYFACTS_URL, JsonFetcher, download_bytes, facts_cache_path, get_json
from .clocks import available_as_of, latest_stamp, parse_as_of, stamp_block, stores_current_summary
from .identity import lookup_identity, ticker_index_ready
from .settings import cache_dir, offline
from .submissions import acceptance_by_accession, load_submissions

GROSS_PROFIT_TAGS = ("GrossProfit",)
OPERATING_INCOME_TAGS = ("OperatingIncomeLoss",)
NET_INCOME_TAGS = ("NetIncomeLoss", "ProfitLoss")
SHARE_TAGS_DEI = ("EntityCommonStockSharesOutstanding",)
SHARE_TAGS_GAAP = ("CommonStockSharesOutstanding",)
FORMS = {"10-Q", "10-K", "10-K/A", "10-Q/A", "20-F", "20-F/A", "40-F", "6-K"}


def build_fundamentals(
    symbol: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | None = None,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    ticker = str(symbol or "").strip().upper()
    identity = lookup_identity(ticker, skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if identity is None:
        cached = load_stream(cache_dir(skill_dir), "fundamentals", ticker)
        if cached:
            return cached
        if not ticker_index_ready(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force):
            return _empty(ticker, "No data yet")
        return _empty(ticker, "CIK not found for this symbol.")
    facts = load_companyfacts(identity["cik"], skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if not facts:
        cached = load_stream(cache_dir(skill_dir), "fundamentals", ticker)
        return cached or _empty(ticker, "No data yet")
    submissions = load_submissions(identity["cik"], skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    accepted_map = acceptance_by_accession(submissions)
    cutoff = parse_as_of(as_of)
    gaap = _facts_ns(facts, "us-gaap")
    dei = _facts_ns(facts, "dei")
    revenue = quarterly_duration_series(gaap, REVENUE_TAGS, accepted_map, cutoff)
    gross = quarterly_duration_series(gaap, GROSS_PROFIT_TAGS, accepted_map, cutoff)
    operating = quarterly_duration_series(gaap, OPERATING_INCOME_TAGS, accepted_map, cutoff)
    net = quarterly_duration_series(gaap, NET_INCOME_TAGS, accepted_map, cutoff)
    shares = quarterly_share_series(dei, gaap, accepted_map, cutoff)
    quarters = _join_quarters(revenue, gross, operating, net, shares)
    if not quarters:
        payload = _empty(ticker, "No data yet")
        payload["cik"] = identity["cik"]
        if stores_current_summary(as_of):
            store_stream(cache_dir(skill_dir), "fundamentals", ticker, payload)
        return payload
    _attach_trends(quarters)
    inflection = inflection_score(quarters)
    accepted = latest_stamp([row.get("accepted_at") for row in quarters])
    payload = {
        "status": "ok",
        "symbol": ticker,
        "cik": identity["cik"],
        "entity_name": facts.get("entityName"),
        "quarters": quarters,
        "latest": quarters[-1],
        "inflection": inflection,
        "message": None,
        **stamp_block(source="sec_edgar_companyfacts", as_of=accepted, accepted_at=accepted),
        "query_as_of": as_of,
        "notes": [
            "Quarterly values prefer 70-110 day facts and otherwise derive from year-to-date differences.",
            "Point-in-time uses the filing acceptance datetime when submissions can be joined, else the filed date.",
        ],
    }
    if stores_current_summary(as_of):
        store_stream(cache_dir(skill_dir), "fundamentals", ticker, payload)
    return payload


def load_companyfacts(
    cik: str,
    skill_dir: Path | None = None,
    *,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, Any] | None:
    path = facts_cache_path(cik, skill_dir)
    if path.is_file() and not force:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("facts"):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    if not allow_fetch or offline(skill_dir):
        return None
    url = COMPANYFACTS_URL.format(cik=str(cik).zfill(10))
    try:
        if fetcher is not None:
            payload = get_json(url, fetcher=fetcher)
        else:
            download_bytes(url, path, skill_dir=skill_dir, max_bytes=80_000_000)
            payload = json.loads(path.read_text(encoding="utf-8"))
    except (EdgarError, OSError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def quarterly_duration_series(
    ns: dict[str, Any],
    tags: tuple[str, ...],
    accepted_map: dict[str, str],
    cutoff: Any,
) -> list[dict[str, Any]]:
    rows = _available_duration_rows(ns, tags, accepted_map, cutoff)
    quarterly: dict[str, dict[str, Any]] = {}
    ytd: dict[str, dict[str, Any]] = {}
    annual: dict[str, dict[str, Any]] = {}
    for row in rows:
        span = row["span_days"]
        end = row["end"]
        if 70 <= span <= 110:
            _keep_latest(quarterly, end, row)
        elif 160 <= span <= 200 or 250 <= span <= 290:
            _keep_latest(ytd, end, row)
        elif 350 <= span <= 380:
            _keep_latest(annual, end, row)
    derived = dict(quarterly)
    ytd_ends = sorted(ytd)
    for end in ytd_ends:
        if end in derived:
            continue
        current = ytd[end]
        prior = _prior_ytd(ytd, current)
        if prior is None:
            if 80 <= current["span_days"] <= 110 or current.get("fp") == "Q1":
                derived[end] = {**current, "method": "ytd_q1"}
            continue
        value = float(current["val"]) - float(prior["val"])
        derived[end] = {**current, "val": value, "method": "ytd_diff"}
    for end, current in annual.items():
        if end in derived:
            continue
        nine = _matching_ytd(ytd, current, target_span=270)
        if nine is None:
            continue
        derived[end] = {**current, "val": float(current["val"]) - float(nine["val"]), "method": "fy_minus_9m"}
    series = [derived[end] for end in sorted(derived)]
    return series[-12:]


def quarterly_share_series(
    dei: dict[str, Any],
    gaap: dict[str, Any],
    accepted_map: dict[str, str],
    cutoff: Any,
) -> list[dict[str, Any]]:
    rows = _available_instant_rows(dei, SHARE_TAGS_DEI, accepted_map, cutoff)
    if not rows:
        rows = _available_instant_rows(gaap, SHARE_TAGS_GAAP, accepted_map, cutoff)
    best: dict[str, dict[str, Any]] = {}
    for row in rows:
        _keep_latest(best, row["end"], row)
    return [best[end] for end in sorted(best)][-12:]


def inflection_score(quarters: list[dict[str, Any]]) -> dict[str, Any]:
    if len(quarters) < 3:
        return {
            "score": None,
            "max_score": 4,
            "revenue_growth_accelerating": None,
            "margins_turning_up": None,
            "losses_narrowing": None,
            "dilution_ok": None,
            "message": "No data yet",
        }
    latest = quarters[-1]
    prior = quarters[-2]
    rev_acc = _gt(latest.get("revenue_yoy"), prior.get("revenue_yoy"))
    margin_up = _gt(latest.get("gross_margin"), prior.get("gross_margin"))
    if margin_up is None:
        margin_up = _gt(latest.get("operating_margin"), prior.get("operating_margin"))
    losses = _losses_narrowing(latest.get("net_income"), prior.get("net_income"))
    dilution_ok = None
    dilution = latest.get("shares_yoy")
    if dilution is not None:
        dilution_ok = float(dilution) <= 0.10
    flags = [rev_acc, margin_up, losses, dilution_ok]
    known = [flag for flag in flags if flag is not None]
    score = sum(1 for flag in known if flag) if known else None
    return {
        "score": score,
        "max_score": 4,
        "revenue_growth_accelerating": rev_acc,
        "margins_turning_up": margin_up,
        "losses_narrowing": losses,
        "dilution_ok": dilution_ok,
        "message": None if score is not None else "No data yet",
    }


def _join_quarters(
    revenue: list[dict[str, Any]],
    gross: list[dict[str, Any]],
    operating: list[dict[str, Any]],
    net: list[dict[str, Any]],
    shares: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    ends = sorted({row["end"] for row in revenue} | {row["end"] for row in net})
    rev_map = {row["end"]: row for row in revenue}
    gp_map = {row["end"]: row for row in gross}
    op_map = {row["end"]: row for row in operating}
    ni_map = {row["end"]: row for row in net}
    sh_map = {row["end"]: row for row in shares}
    out: list[dict[str, Any]] = []
    for end in ends:
        rev = rev_map.get(end)
        gp = gp_map.get(end)
        op = op_map.get(end)
        ni = ni_map.get(end)
        sh = sh_map.get(end) or _nearest_share(shares, end)
        revenue_val = _num(rev)
        out.append(
            {
                "period_end": end,
                "revenue": revenue_val,
                "gross_profit": _num(gp),
                "operating_income": _num(op),
                "net_income": _num(ni),
                "shares_outstanding": _num(sh),
                "gross_margin": _ratio(_num(gp), revenue_val),
                "operating_margin": _ratio(_num(op), revenue_val),
                "net_margin": _ratio(_num(ni), revenue_val),
                "accepted_at": (rev or ni or gp or op or {}).get("accepted_at"),
                "filed": (rev or ni or gp or op or {}).get("filed"),
                "form": (rev or ni or gp or op or {}).get("form"),
                "accn": (rev or ni or gp or op or {}).get("accn"),
                "revenue_tag": (rev or {}).get("tag"),
            }
        )
    return out[-12:]


def _attach_trends(quarters: list[dict[str, Any]]) -> None:
    by_end = {row["period_end"]: row for row in quarters}
    ends = [row["period_end"] for row in quarters]
    for idx, row in enumerate(quarters):
        prev = quarters[idx - 1] if idx else None
        year_ago = _year_ago(by_end, ends, row["period_end"])
        row["revenue_qoq"] = _growth(row.get("revenue"), None if prev is None else prev.get("revenue"))
        row["revenue_yoy"] = _growth(row.get("revenue"), None if year_ago is None else year_ago.get("revenue"))
        row["gross_margin_qoq"] = _delta(row.get("gross_margin"), None if prev is None else prev.get("gross_margin"))
        row["operating_margin_qoq"] = _delta(
            row.get("operating_margin"), None if prev is None else prev.get("operating_margin")
        )
        row["shares_yoy"] = _growth(
            row.get("shares_outstanding"), None if year_ago is None else year_ago.get("shares_outstanding")
        )
        row["net_income_qoq"] = _delta(row.get("net_income"), None if prev is None else prev.get("net_income"))


def _available_duration_rows(
    ns: dict[str, Any],
    tags: tuple[str, ...],
    accepted_map: dict[str, str],
    cutoff: Any,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for tag in tags:
        for item in _units(ns.get(tag) or {}):
            if item.get("val") is None or not item.get("start") or not item.get("end"):
                continue
            form = str(item.get("form") or "")
            if form not in FORMS and not form.startswith("10-"):
                continue
            accepted = _accepted(item, accepted_map)
            filed = str(item.get("filed") or "")[:10]
            if cutoff is not None and not available_as_of(accepted, cutoff, filing_date=filed):
                continue
            try:
                start = date.fromisoformat(str(item["start"])[:10])
                end = date.fromisoformat(str(item["end"])[:10])
            except ValueError:
                continue
            rows.append(
                {
                    "end": end.isoformat(),
                    "val": float(item["val"]),
                    "span_days": (end - start).days,
                    "filed": filed or None,
                    "accepted_at": accepted,
                    "form": form,
                    "fp": item.get("fp"),
                    "fy": item.get("fy"),
                    "accn": item.get("accn"),
                    "tag": tag,
                    "method": "quarterly",
                }
            )
        if rows:
            break
    return rows


def _available_instant_rows(
    ns: dict[str, Any],
    tags: tuple[str, ...],
    accepted_map: dict[str, str],
    cutoff: Any,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for tag in tags:
        for item in _units(ns.get(tag) or {}):
            if item.get("val") is None or not item.get("end"):
                continue
            form = str(item.get("form") or "")
            if form and form not in FORMS and not form.startswith("10-"):
                continue
            accepted = _accepted(item, accepted_map)
            filed = str(item.get("filed") or "")[:10]
            if cutoff is not None and not available_as_of(accepted, cutoff, filing_date=filed):
                continue
            rows.append(
                {
                    "end": str(item["end"])[:10],
                    "val": float(item["val"]),
                    "filed": filed or None,
                    "accepted_at": accepted,
                    "form": form,
                    "accn": item.get("accn"),
                    "tag": tag,
                }
            )
        if rows:
            break
    return rows


def _accepted(item: dict[str, Any], accepted_map: dict[str, str]) -> str | None:
    accn = str(item.get("accn") or "")
    if accn and accn in accepted_map:
        return accepted_map[accn]
    compact = accn.replace("-", "")
    if compact and compact in accepted_map:
        return accepted_map[compact]
    filed = str(item.get("filed") or "")[:10]
    return filed or None


def _keep_latest(store: dict[str, dict[str, Any]], end: str, row: dict[str, Any]) -> None:
    prev = store.get(end)
    if prev is None or str(row.get("accepted_at") or row.get("filed") or "") >= str(
        prev.get("accepted_at") or prev.get("filed") or ""
    ):
        store[end] = row


def _prior_ytd(ytd: dict[str, dict[str, Any]], current: dict[str, Any]) -> dict[str, Any] | None:
    span = int(current["span_days"])
    target = span - 91
    best = None
    for row in ytd.values():
        if row["end"] >= current["end"]:
            continue
        if abs(int(row["span_days"]) - target) <= 25:
            if best is None or row["end"] > best["end"]:
                best = row
    return best


def _matching_ytd(ytd: dict[str, dict[str, Any]], annual: dict[str, Any], *, target_span: int) -> dict[str, Any] | None:
    best = None
    annual_end = date.fromisoformat(annual["end"])
    for row in ytd.values():
        try:
            end = date.fromisoformat(row["end"])
        except ValueError:
            continue
        if abs((annual_end - end).days - 91) > 25:
            continue
        if abs(int(row["span_days"]) - target_span) > 25:
            continue
        if best is None or row["end"] > best["end"]:
            best = row
    return best


def _nearest_share(shares: list[dict[str, Any]], end: str) -> dict[str, Any] | None:
    prior = [row for row in shares if row["end"] <= end]
    return prior[-1] if prior else None


def _year_ago(by_end: dict[str, dict[str, Any]], ends: list[str], current: str) -> dict[str, Any] | None:
    try:
        cur = date.fromisoformat(current)
    except ValueError:
        return None
    best = None
    best_gap = 999
    for end in ends:
        try:
            other = date.fromisoformat(end)
        except ValueError:
            continue
        gap = abs((cur - other).days - 365)
        if 0 <= (cur - other).days and gap <= 25 and gap < best_gap:
            best = by_end[end]
            best_gap = gap
    return best


def _growth(current: Any, prior: Any) -> float | None:
    if current is None or prior is None:
        return None
    try:
        base = float(prior)
        now = float(current)
    except (TypeError, ValueError):
        return None
    if base == 0:
        return None
    return (now / base) - 1.0


def _delta(current: Any, prior: Any) -> float | None:
    if current is None or prior is None:
        return None
    try:
        return float(current) - float(prior)
    except (TypeError, ValueError):
        return None


def _ratio(numer: float | None, denom: float | None) -> float | None:
    if numer is None or denom is None or denom == 0:
        return None
    return numer / denom


def _num(row: dict[str, Any] | None) -> float | None:
    if not row or row.get("val") is None:
        return None
    return float(row["val"])


def _gt(left: Any, right: Any) -> bool | None:
    if left is None or right is None:
        return None
    return float(left) > float(right)


def _losses_narrowing(current: Any, prior: Any) -> bool | None:
    if current is None or prior is None:
        return None
    now = float(current)
    prev = float(prior)
    if prev >= 0 and now >= 0:
        return now > prev
    return now > prev


def _empty(symbol: str, message: str) -> dict[str, Any]:
    return {
        "status": "no_data_yet",
        "symbol": symbol,
        "cik": None,
        "quarters": [],
        "latest": None,
        "inflection": {
            "score": None,
            "max_score": 4,
            "revenue_growth_accelerating": None,
            "margins_turning_up": None,
            "losses_narrowing": None,
            "dilution_ok": None,
            "message": "No data yet",
        },
        "message": message or "No data yet",
        **stamp_block(source="sec_edgar_companyfacts", as_of=None),
    }
