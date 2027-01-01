"""Form 4 insider transactions and 30-day cluster-buy detection."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.filing_intel.edgar_client import EdgarError
from core.filing_intel.form4 import parse_form4

from .cache import load_stream, store_stream
from .client import ARCHIVE_URL, INDEX_URL, JsonFetcher, TextFetcher, get_json, get_text
from .clocks import available_as_of, latest_stamp, parse_as_of, stamp_block, stores_current_summary
from .identity import lookup_identity, ticker_index_ready
from .settings import cache_dir, safe_cache_path
from .submissions import filing_rows, load_submissions

FORM4_FORMS = {"4", "4/A"}
ROLE_LABELS = (
    ("is_director", "director"),
    ("is_officer", "officer"),
)


def extract_ownership_xml(text: str) -> str:
    raw = str(text or "")
    start = raw.find("<ownershipDocument")
    end = raw.rfind("</ownershipDocument>")
    if start >= 0 and end > start:
        return raw[start : end + len("</ownershipDocument>")]
    return raw


def insider_role(trade: dict[str, Any]) -> str:
    parts = [label for key, label in ROLE_LABELS if trade.get(key)]
    title = str(trade.get("officer_title") or "").strip()
    if title:
        parts.append(title)
    return ", ".join(parts) if parts else "insider"


def detect_cluster_buys(
    trades: list[dict[str, Any]],
    *,
    window_days: int = 30,
    as_of: str | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    buys: list[dict[str, Any]] = []
    for trade in trades:
        if str(trade.get("code") or "") != "P":
            continue
        stamp = str(trade.get("transaction_date") or trade.get("filing_date") or "")[:10]
        if not stamp:
            continue
        if cutoff is not None and not available_as_of(
            trade.get("accepted_at"), cutoff, filing_date=trade.get("filing_date")
        ):
            continue
        buys.append(trade)
    buys.sort(key=lambda row: str(row.get("transaction_date") or row.get("filing_date") or ""))
    clusters: list[dict[str, Any]] = []
    for idx, trade in enumerate(buys):
        start = _as_date(trade.get("transaction_date") or trade.get("filing_date"))
        if start is None:
            continue
        window_end = start + timedelta(days=window_days)
        owners: dict[str, dict[str, Any]] = {}
        members: list[dict[str, Any]] = []
        for other in buys[idx:]:
            other_day = _as_date(other.get("transaction_date") or other.get("filing_date"))
            if other_day is None or other_day > window_end:
                continue
            owner = str(other.get("owner_cik") or other.get("owner_name") or "")
            if not owner:
                continue
            owners[owner] = other
            members.append(other)
        if len(owners) >= 2:
            clusters.append(
                {
                    "window_start": start.isoformat(),
                    "window_end": window_end.isoformat(),
                    "insider_count": len(owners),
                    "buy_count": len(members),
                    "owners": sorted({str(item.get("owner_name") or item.get("owner_cik")) for item in members}),
                    "value_usd": _sum_value(members),
                }
            )
    unique: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for cluster in clusters:
        key = tuple(cluster["owners"]) + (cluster["window_start"],)
        if key in seen:
            continue
        seen.add(key)
        unique.append(cluster)
    latest = unique[-1] if unique else None
    return {
        "detected": bool(unique),
        "window_days": window_days,
        "cluster_count": len(unique),
        "latest": latest,
        "clusters": unique[-8:],
    }


def build_insiders(
    symbol: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | None = None,
    fetcher: JsonFetcher | None = None,
    text_fetcher: TextFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
    limit: int = 80,
) -> dict[str, Any]:
    ticker = str(symbol or "").strip().upper()
    root = cache_dir(skill_dir)
    identity = lookup_identity(ticker, skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if identity is None:
        cached = load_stream(root, "insiders", ticker)
        if cached:
            return cached
        if not ticker_index_ready(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force):
            return _empty(ticker, "No data yet")
        return _empty(ticker, "CIK not found for this symbol.")
    submissions = load_submissions(identity["cik"], skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if not submissions:
        cached = load_stream(root, "insiders", ticker)
        return cached or _empty(ticker, "No data yet")
    cutoff = parse_as_of(as_of)
    trades: list[dict[str, Any]] = []
    for row in filing_rows(submissions):
        if row.get("form") not in FORM4_FORMS:
            continue
        if not available_as_of(row.get("accepted_at"), cutoff, filing_date=row.get("filing_date")):
            continue
        parsed = _load_form4(
            identity["cik"],
            ticker,
            row,
            skill_dir=skill_dir,
            fetcher=fetcher,
            text_fetcher=text_fetcher,
            allow_fetch=allow_fetch,
            force=force,
        )
        trades.extend(parsed)
        if len(trades) >= max(1, min(limit, 200)):
            break
    trades.sort(key=lambda item: str(item.get("accepted_at") or item.get("filing_date") or ""), reverse=True)
    cluster = detect_cluster_buys(trades, as_of=as_of)
    accepted = latest_stamp([item.get("accepted_at") for item in trades])
    payload = {
        "status": "ok" if trades else "no_data_yet",
        "symbol": ticker,
        "cik": identity["cik"],
        "transactions": trades[:limit],
        "cluster_buy": cluster,
        "message": None if trades else "No data yet",
        **stamp_block(source="sec_edgar_form4", as_of=accepted, accepted_at=accepted),
        "query_as_of": as_of,
    }
    if stores_current_summary(as_of):
        store_stream(root, "insiders", ticker, payload)
        _index_cluster(root, ticker, payload)
    return payload


def build_cluster_buy_list(
    *,
    skill_dir: Path | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    root = cache_dir(skill_dir)
    index_path = safe_cache_path(root, "cluster_buys.json")
    from .cache import read_json

    cached = read_json(index_path) or {"items": []}
    items = []
    cutoff = parse_as_of(as_of)
    for item in cached.get("items") or []:
        if not isinstance(item, dict):
            continue
        if cutoff is not None and not available_as_of(item.get("accepted_at"), cutoff, filing_date=item.get("as_of")):
            continue
        items.append(item)
    items.sort(key=lambda row: str(row.get("accepted_at") or ""), reverse=True)
    return {
        "status": "ok" if items else "no_data_yet",
        "items": items,
        "message": None if items else "No data yet",
        **stamp_block(source="sec_edgar_form4", as_of=latest_stamp([item.get("accepted_at") for item in items])),
        "query_as_of": as_of,
    }


def _load_form4(
    cik: str,
    ticker: str,
    row: dict[str, Any],
    *,
    skill_dir: Path | None,
    fetcher: JsonFetcher | None,
    text_fetcher: TextFetcher | None,
    allow_fetch: bool,
    force: bool = False,
) -> list[dict[str, Any]]:
    accession = str(row.get("accession") or "")
    xml_path = safe_cache_path(cache_dir(skill_dir), "form4", f"{accession}.xml")
    xml_text = "" if force else (xml_path.read_text(encoding="utf-8") if xml_path.is_file() else "")
    if not xml_text and allow_fetch:
        xml_text = _fetch_form4_xml(cik, row, fetcher=fetcher, text_fetcher=text_fetcher)
        if xml_text:
            xml_path.parent.mkdir(parents=True, exist_ok=True)
            xml_path.write_text(xml_text, encoding="utf-8")
    if not xml_text:
        return []
    try:
        parsed = parse_form4(
            extract_ownership_xml(xml_text),
            ticker=ticker,
            cik=cik,
            accession=accession,
            filing_date=str(row.get("filing_date") or ""),
        )
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for trade in parsed.get("trades") or []:
        item = dict(trade)
        item["filing_date"] = row.get("filing_date")
        item["accepted_at"] = row.get("accepted_at")
        item["role"] = insider_role(item)
        item["form"] = row.get("form")
        out.append(item)
    return out


def _fetch_form4_xml(
    cik: str,
    row: dict[str, Any],
    *,
    fetcher: JsonFetcher | None,
    text_fetcher: TextFetcher | None,
) -> str:
    accession = str(row.get("accession") or "")
    accn = accession.replace("-", "")
    cik_n = str(int(cik))
    primary = str(row.get("primary_document") or "")
    try:
        index = get_json(INDEX_URL.format(cik=cik_n, accn=accn), fetcher=fetcher)
        primary = _xml_name(index, primary)
    except EdgarError:
        pass
    name = Path(primary.split("/")[-1]).name
    if not name or name in {".", ".."}:
        return ""
    try:
        return get_text(ARCHIVE_URL.format(cik=cik_n, accn=accn, name=name), fetcher=text_fetcher)
    except EdgarError:
        return ""


def _xml_name(index: dict[str, Any], primary: str) -> str:
    items = (index.get("directory") or {}).get("item") or []
    for item in items:
        name = str(item.get("name") or "")
        lowered = name.lower()
        if lowered.endswith(".xml") and "xsl" not in lowered:
            return name
    cleaned = primary.split("/")[-1]
    if cleaned.lower().endswith(".xml"):
        return cleaned
    return primary


def _index_cluster(root: Path, ticker: str, payload: dict[str, Any]) -> None:
    from .cache import read_json, write_json

    cluster = payload.get("cluster_buy") or {}
    path = safe_cache_path(root, "cluster_buys.json")
    cached = read_json(path) or {"items": []}
    items = [item for item in (cached.get("items") or []) if isinstance(item, dict) and item.get("symbol") != ticker]
    if cluster.get("detected"):
        latest = cluster.get("latest") or {}
        items.append(
            {
                "symbol": ticker,
                "insider_count": latest.get("insider_count"),
                "window_start": latest.get("window_start"),
                "window_end": latest.get("window_end"),
                "owners": latest.get("owners") or [],
                "value_usd": latest.get("value_usd"),
                "accepted_at": payload.get("accepted_at"),
                "as_of": payload.get("as_of"),
                "source": payload.get("source"),
            }
        )
    write_json(path, {"items": items, "source": "sec_edgar_form4"})


def _empty(symbol: str, message: str) -> dict[str, Any]:
    return {
        "status": "no_data_yet",
        "symbol": symbol,
        "cik": None,
        "transactions": [],
        "cluster_buy": {"detected": False, "window_days": 30, "cluster_count": 0, "latest": None, "clusters": []},
        "message": message or "No data yet",
        **stamp_block(source="sec_edgar_form4", as_of=None),
    }


def _as_date(raw: Any) -> date | None:
    text = str(raw or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _sum_value(rows: list[dict[str, Any]]) -> float | None:
    values = [float(row["value_usd"]) for row in rows if row.get("value_usd") is not None]
    if not values:
        return None
    return round(sum(values), 2)
