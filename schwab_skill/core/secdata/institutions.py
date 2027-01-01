"""13F-HR holder changes from the free SEC quarterly data sets."""

from __future__ import annotations

import contextlib
import csv
import logging
import os
import re
import sqlite3
import tempfile
import threading
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from core.filing_intel.edgar_client import EdgarError

from .cache import load_stream, read_json, store_stream, write_json
from .client import FORM13F_LIST_URL, BytesFetcher, JsonFetcher, TextFetcher, download_bytes, get_text
from .clocks import available_as_of, latest_stamp, parse_as_of, stamp_block, stores_current_summary
from .identity import lookup_identity, ticker_index_ready
from .settings import cache_dir, offline, safe_cache_path

LOG = logging.getLogger(__name__)

CUSIP_RE = re.compile(r"\bCUSIP(?:\s+(?:NO|NUMBER|#)\.?)?[:\s]+([0-9A-Z]{8,9})\b", re.I)
NAME_STRIP = re.compile(r"[^A-Z0-9 ]+")
NAME_DROP = {"INC", "CORP", "CORPORATION", "LTD", "PLC", "CO", "COMPANY", "THE", "HOLDINGS", "GROUP"}

LIMITS = [
    "SEC company_tickers.json maps ticker to CIK and issuer title; it does not publish CUSIP.",
    "CUSIP is taken from issuer filings when a cover-page CUSIP is cached, otherwise issuer-name matching is used.",
    "Name matching can collide across share classes, ADRs, and similarly named issuers.",
    "13F data sets are quarterly and omit managers below the $100 million reporting threshold.",
    "Holdings are as-filed; amendments replace the prior information table for that manager and period.",
    "Option rows (PUT/CALL) are excluded; share counts use SSHPRNAMT when SSHPRNAMTTYPE is SH or blank.",
    "The quarterly 13F data sets publish filing date, not acceptance datetime; PIT uses filing date.",
]


def build_institutions(
    symbol: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | None = None,
    fetcher: JsonFetcher | None = None,
    text_fetcher: TextFetcher | None = None,
    bytes_fetcher: BytesFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    ticker = str(symbol or "").strip().upper()
    identity = lookup_identity(ticker, skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    root = cache_dir(skill_dir)
    if identity is None:
        cached = load_stream(root, "institutions", ticker)
        if cached:
            return cached
        if not ticker_index_ready(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force):
            return _empty(ticker, "No data yet")
        return _empty(ticker, "CIK not found for this symbol.")
    ensure_13f_index(
        skill_dir,
        text_fetcher=text_fetcher,
        bytes_fetcher=bytes_fetcher,
        allow_fetch=allow_fetch,
        force=force,
    )
    periods = available_periods(skill_dir)
    if len(periods) < 1:
        cached = load_stream(root, "institutions", ticker)
        return cached or _empty(ticker, "No data yet")
    mapping = resolve_cusip(
        ticker,
        identity,
        skill_dir=skill_dir,
        allow_fetch=allow_fetch,
        text_fetcher=text_fetcher,
    )
    cutoff = parse_as_of(as_of)
    latest_period = periods[-1]
    prior_period = periods[-2] if len(periods) >= 2 else None
    latest_holders = holders_for_symbol(ticker, mapping, latest_period, skill_dir, cutoff)
    prior_holders = holders_for_symbol(ticker, mapping, prior_period, skill_dir, cutoff) if prior_period else {}
    if not latest_holders and not prior_holders:
        payload = _empty(ticker, "No data yet")
        payload["cik"] = identity["cik"]
        payload["cusip"] = mapping.get("cusip")
        payload["mapping"] = mapping
        payload["limits"] = LIMITS
        if stores_current_summary(as_of):
            store_stream(root, "institutions", ticker, payload)
        return payload
    changes = holder_changes(latest_holders, prior_holders)
    accepted = latest_stamp(
        [
            row.get("accepted_at") or row.get("filing_date")
            for row in list(latest_holders.values()) + list(prior_holders.values())
        ]
    )
    payload = {
        "status": "ok",
        "symbol": ticker,
        "cik": identity["cik"],
        "cusip": mapping.get("cusip"),
        "mapping": mapping,
        "period": latest_period,
        "prior_period": prior_period,
        "holder_count": len(latest_holders),
        "prior_holder_count": len(prior_holders),
        "holder_count_change": len(latest_holders) - len(prior_holders),
        "shares": _sum_shares(latest_holders),
        "prior_shares": _sum_shares(prior_holders),
        "shares_change": _sum_shares(latest_holders) - _sum_shares(prior_holders),
        "holders": sorted(latest_holders.values(), key=lambda row: float(row.get("shares") or 0), reverse=True)[:40],
        "changes": changes,
        "limits": LIMITS,
        "message": None,
        **stamp_block(source="sec_edgar_13f_data_sets", as_of=accepted, accepted_at=accepted),
        "query_as_of": as_of,
    }
    if stores_current_summary(as_of):
        store_stream(root, "institutions", ticker, payload)
    return payload


def ensure_13f_index(
    skill_dir: Path | None = None,
    *,
    text_fetcher: TextFetcher | None = None,
    bytes_fetcher: BytesFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
    max_sets: int = 2,
) -> list[dict[str, Any]]:
    root = cache_dir(skill_dir)
    index_path = safe_cache_path(root, "13f", "index.json")
    cached = read_json(index_path)
    datasets = list((cached or {}).get("datasets") or [])
    if datasets and (not allow_fetch or offline(skill_dir)):
        return datasets
    if not allow_fetch or offline(skill_dir):
        return datasets
    if datasets and not force:
        return datasets
    try:
        html = get_text(FORM13F_LIST_URL, fetcher=text_fetcher)
    except EdgarError as exc:
        LOG.warning("13F listing fetch failed: %s", exc.code)
        return datasets
    found = _parse_dataset_links(html)
    ready: list[dict[str, Any]] = []
    for item in found[:max_sets]:
        dest_dir = safe_cache_path(root, "13f", item["id"])
        marker = dest_dir / "INFOTABLE.tsv"
        if force or not marker.is_file():
            zip_path = dest_dir / "source.zip"
            try:
                download_bytes(item["url"], zip_path, fetcher=bytes_fetcher, skill_dir=skill_dir)
                _extract_zip(zip_path, dest_dir)
            except (EdgarError, zipfile.BadZipFile, OSError) as exc:
                LOG.warning("13F dataset %s failed: %s", item["id"], exc)
                continue
        if (dest_dir / "INFOTABLE.tsv").is_file() and (dest_dir / "SUBMISSION.tsv").is_file():
            _materialize_period_index(dest_dir)
            ready.append({**item, "path": str(dest_dir)})
    if ready:
        write_json(index_path, {"datasets": ready, "source": FORM13F_LIST_URL})
        return ready
    return datasets


def available_periods(skill_dir: Path | None = None) -> list[str]:
    root = cache_dir(skill_dir)
    index = read_json(safe_cache_path(root, "13f", "index.json")) or {}
    periods: set[str] = set()
    for item in index.get("datasets") or []:
        period_index = read_json(Path(item.get("path") or "") / "periods.json") or {}
        periods.update(str(key) for key in (period_index.get("periods") or {}))
        local = read_json(safe_cache_path(root, "13f", str(item.get("id") or ""), "periods.json")) or {}
        periods.update(str(key) for key in (local.get("periods") or {}))
    return sorted(periods)


def resolve_cusip(
    ticker: str,
    identity: dict[str, str],
    *,
    skill_dir: Path | None = None,
    allow_fetch: bool = True,
    text_fetcher: TextFetcher | None = None,
) -> dict[str, Any]:
    root = cache_dir(skill_dir)
    cached_map = read_json(safe_cache_path(root, "cusip_map.json")) or {"tickers": {}}
    mapped = (cached_map.get("tickers") or {}).get(ticker)
    if isinstance(mapped, dict) and mapped.get("cusip"):
        return mapped
    filing_cusip = _cusip_from_cached_filings(identity.get("cik") or "", skill_dir)
    title = identity.get("title") or ""
    name_hits = _name_match_cusips(title, skill_dir)
    method = "unmapped"
    cusip = None
    if filing_cusip:
        cusip = filing_cusip
        method = "issuer_filing"
    elif len(name_hits) == 1:
        cusip = name_hits[0]
        method = "issuer_name"
    elif len(name_hits) > 1:
        method = "ambiguous_name"
    result = {
        "ticker": ticker,
        "cik": identity.get("cik"),
        "title": title,
        "cusip": cusip,
        "method": method,
        "name_candidates": name_hits[:8],
    }
    tickers = dict(cached_map.get("tickers") or {})
    tickers[ticker] = result
    write_json(safe_cache_path(root, "cusip_map.json"), {"tickers": tickers})
    return result


def holders_for_symbol(
    ticker: str,
    mapping: dict[str, Any],
    period: str | None,
    skill_dir: Path | None,
    cutoff: Any,
) -> dict[str, dict[str, Any]]:
    if not period:
        return {}
    cusip = str(mapping.get("cusip") or "")
    title = normalize_issuer_name(str(mapping.get("title") or ""))
    holders: dict[str, dict[str, Any]] = {}
    for row in _iter_period_rows(period, skill_dir, cusip=cusip, issuer=title):
        filing_date = str(row.get("filing_date") or "")[:10]
        if cutoff is not None and not available_as_of(row.get("accepted_at"), cutoff, filing_date=filing_date):
            continue
        manager = str(row.get("manager_cik") or row.get("manager") or "")
        if not manager:
            continue
        holders[manager] = row
    return holders


def holder_changes(
    latest: dict[str, dict[str, Any]],
    prior: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    latest_ids = set(latest)
    prior_ids = set(prior)
    new_holders = [_brief(latest[key]) for key in sorted(latest_ids - prior_ids)]
    exited = [_brief(prior[key]) for key in sorted(prior_ids - latest_ids)]
    increased = []
    decreased = []
    for key in sorted(latest_ids & prior_ids):
        delta = float(latest[key].get("shares") or 0) - float(prior[key].get("shares") or 0)
        if delta > 0:
            increased.append({**_brief(latest[key]), "shares_change": delta})
        elif delta < 0:
            decreased.append({**_brief(latest[key]), "shares_change": delta})
    return {
        "new_holders": new_holders[:25],
        "exited_holders": exited[:25],
        "increased": increased[:25],
        "decreased": decreased[:25],
        "new_count": len(new_holders),
        "exited_count": len(exited),
        "increased_count": len(increased),
        "decreased_count": len(decreased),
    }


def normalize_issuer_name(name: str) -> str:
    text = NAME_STRIP.sub(" ", str(name or "").upper())
    parts = [part for part in text.split() if part and part not in NAME_DROP]
    return " ".join(parts)


def ingest_13f_tables(
    dataset_id: str,
    tables: dict[str, str],
    skill_dir: Path | None = None,
) -> Path:
    """Write recorded TSV fixtures into the 13F cache. Used by tests and the refresh script."""
    dest = safe_cache_path(cache_dir(skill_dir), "13f", dataset_id)
    dest.mkdir(parents=True, exist_ok=True)
    for name, body in tables.items():
        (dest / name).write_text(body, encoding="utf-8")
    _materialize_period_index(dest)
    index_path = safe_cache_path(cache_dir(skill_dir), "13f", "index.json")
    cached = read_json(index_path) or {"datasets": []}
    datasets = [item for item in cached.get("datasets") or [] if item.get("id") != dataset_id]
    datasets.append({"id": dataset_id, "url": "fixture", "path": str(dest)})
    write_json(index_path, {"datasets": datasets, "source": "fixture"})
    return dest


def _parse_dataset_links(html: str) -> list[dict[str, str]]:
    hrefs = re.findall(r'href=["\']([^"\']+_form13f\.zip)["\']', html, flags=re.I)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for href in hrefs:
        url = href if href.startswith("https://") else f"https://www.sec.gov{href}"
        dataset_id = url.rstrip("/").split("/")[-1].replace(".zip", "")
        if dataset_id in seen:
            continue
        seen.add(dataset_id)
        out.append({"id": dataset_id, "url": url})
    return out


def _extract_zip(zip_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = Path(info.filename).name
            if name.upper() not in {"SUBMISSION.TSV", "COVERPAGE.TSV", "INFOTABLE.TSV"}:
                continue
            target = dest_dir / name.upper().replace(".TSV", ".tsv")
            # Keep canonical uppercase stem with .tsv suffix used by readers.
            target = dest_dir / (Path(name).stem.upper() + ".tsv")
            target.write_bytes(archive.read(info))


def _materialize_period_index(dest_dir: Path) -> None:
    submissions = _read_tsv(dest_dir / "SUBMISSION.tsv")
    cover = {row.get("ACCESSION_NUMBER"): row for row in _read_tsv(dest_dir / "COVERPAGE.tsv")}
    periods: dict[str, list[dict[str, Any]]] = defaultdict(list)
    latest_by_manager: dict[tuple[str, str], dict[str, Any]] = {}
    for row in submissions:
        form = str(row.get("SUBMISSIONTYPE") or "")
        if form not in {"13F-HR", "13F-HR/A"}:
            continue
        period = _iso_period(row.get("PERIODOFREPORT"))
        cik = str(row.get("CIK") or "").zfill(10)
        filing_date = _iso_period(row.get("FILING_DATE"))
        accession = str(row.get("ACCESSION_NUMBER") or "")
        if not period or not accession:
            continue
        key = (cik, period)
        current = latest_by_manager.get(key)
        candidate = {
            "accession": accession,
            "manager_cik": cik,
            "period": period,
            "filing_date": filing_date,
            "form": form,
            "manager": (cover.get(accession) or {}).get("FILINGMANAGER_NAME") or cik,
        }
        if current is None or str(candidate["filing_date"]) >= str(current.get("filing_date") or ""):
            latest_by_manager[key] = candidate
    for item in latest_by_manager.values():
        periods[item["period"]].append(item)
    write_json(dest_dir / "periods.json", {"periods": periods})


def _iter_period_rows(
    period: str,
    skill_dir: Path | None,
    *,
    cusip: str = "",
    issuer: str = "",
) -> list[dict[str, Any]]:
    root = cache_dir(skill_dir)
    index = read_json(safe_cache_path(root, "13f", "index.json")) or {}
    rows: list[dict[str, Any]] = []
    for item in index.get("datasets") or []:
        dest = Path(item.get("path") or safe_cache_path(root, "13f", str(item.get("id") or "")))
        period_index = read_json(dest / "periods.json") or {}
        managers = (period_index.get("periods") or {}).get(period) or []
        if not managers:
            continue
        wanted = {str(entry.get("accession")): entry for entry in managers}
        info_path = dest / "INFOTABLE.tsv"
        if not info_path.is_file():
            continue
        if cusip or issuer:
            source = _lookup_info_rows(info_path, cusip=cusip, issuer=issuer)
        else:
            source = _iter_tsv(info_path)
        for raw in source:
            accession = str(raw.get("ACCESSION_NUMBER") or "")
            meta = wanted.get(accession)
            if meta is None:
                continue
            put_call = str(raw.get("PUTCALL") or "").strip()
            if put_call:
                continue
            share_type = str(raw.get("SSHPRNAMTTYPE") or "SH").strip().upper()
            if share_type and share_type not in {"SH", "SHARES"}:
                continue
            rows.append(
                {
                    "manager": meta.get("manager"),
                    "manager_cik": meta.get("manager_cik"),
                    "period": period,
                    "filing_date": meta.get("filing_date"),
                    "accepted_at": meta.get("filing_date"),
                    "form": meta.get("form"),
                    "accession": accession,
                    "issuer": raw.get("NAMEOFISSUER"),
                    "class_title": raw.get("TITLEOFCLASS"),
                    "cusip": str(raw.get("CUSIP") or "").strip().upper(),
                    "shares": _to_float(raw.get("SSHPRNAMT")),
                    "value_usd": _to_float(raw.get("VALUE")),
                }
            )
    return rows


def _name_match_cusips(title: str, skill_dir: Path | None) -> list[str]:
    target = normalize_issuer_name(title)
    if not target:
        return []
    found: set[str] = set()
    root = cache_dir(skill_dir)
    index = read_json(safe_cache_path(root, "13f", "index.json")) or {}
    for item in index.get("datasets") or []:
        dest = Path(item.get("path") or "")
        info_path = dest / "INFOTABLE.tsv"
        if not info_path.is_file():
            continue
        for raw in _lookup_info_rows(info_path, issuer=target):
            cusip = str(raw.get("CUSIP") or "").strip().upper()
            if cusip:
                found.add(cusip)
    return sorted(found)


def _cusip_from_cached_filings(cik: str, skill_dir: Path | None) -> str | None:
    if not cik:
        return None
    root = cache_dir(skill_dir)
    folder = safe_cache_path(root, "issuer_filings", str(cik).zfill(10))
    if not folder.is_dir():
        return None
    for path in sorted(folder.glob("*.txt")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = CUSIP_RE.search(text)
        if match:
            return match.group(1).upper()
    return None


def _iter_tsv(path: Path) -> Iterator[dict[str, str]]:
    """Stream a TSV so quarterly 13F files (hundreds of MB) are not loaded at once."""
    if not path.is_file():
        return
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader, None)
        if header is None:
            return
        for values in reader:
            if not values:
                continue
            row: dict[str, str] = {}
            for i, key in enumerate(header):
                if key:
                    row[str(key)] = str(values[i] or "") if i < len(values) else ""
            yield row


def _index_signature(path: Path) -> str:
    st = path.stat()
    return f"1:{st.st_mtime_ns}:{st.st_size}"


_INDEX_LOCK = threading.Lock()
_INDEX_COLUMNS = (
    "ACCESSION_NUMBER",
    "NAMEOFISSUER",
    "TITLEOFCLASS",
    "CUSIP",
    "PUTCALL",
    "SSHPRNAMTTYPE",
    "SSHPRNAMT",
    "VALUE",
)


def _ensure_info_index(info_path: Path) -> Path:
    """Build a reusable on-disk lookup index for one quarterly INFOTABLE file."""
    index_path = info_path.with_name("INFOTABLE_lookup_v1.sqlite")
    signature = _index_signature(info_path)
    with _INDEX_LOCK:
        if index_path.is_file():
            try:
                with contextlib.closing(sqlite3.connect(index_path, timeout=30)) as conn:
                    saved = conn.execute("SELECT signature FROM meta").fetchone()
                if saved and saved[0] == signature:
                    return index_path
            except sqlite3.Error:
                pass

        fd, tmp_name = tempfile.mkstemp(prefix=".infotable_lookup_", suffix=".sqlite", dir=str(info_path.parent))
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            with contextlib.closing(sqlite3.connect(tmp)) as conn:
                conn.execute("PRAGMA journal_mode=OFF")
                conn.execute("PRAGMA synchronous=OFF")
                conn.execute(
                    "CREATE TABLE holdings (accession TEXT, issuer TEXT, class_title TEXT, cusip TEXT, "
                    "put_call TEXT, share_type TEXT, shares TEXT, value TEXT, cusip_key TEXT, issuer_key TEXT)"
                )
                conn.execute("CREATE TABLE meta (signature TEXT)")
                names: dict[str, str] = {}
                batch: list[tuple[str, ...]] = []
                insert = "INSERT INTO holdings VALUES (?,?,?,?,?,?,?,?,?,?)"
                for raw in _iter_tsv(info_path):
                    issuer = raw.get("NAMEOFISSUER", "")
                    name = names.get(issuer)
                    if name is None:
                        name = normalize_issuer_name(issuer)
                        if len(names) < 50000:
                            names[issuer] = name
                    batch.append(
                        tuple(raw.get(column, "") for column in _INDEX_COLUMNS)
                        + (str(raw.get("CUSIP", "") or "").strip().upper(), name)
                    )
                    if len(batch) >= 20000:
                        conn.executemany(insert, batch)
                        batch.clear()
                if batch:
                    conn.executemany(insert, batch)
                conn.execute("CREATE INDEX holdings_cusip ON holdings (cusip_key)")
                conn.execute("CREATE INDEX holdings_issuer ON holdings (issuer_key)")
                if _index_signature(info_path) != signature:
                    raise OSError("13F information table changed while indexing")
                conn.execute("INSERT INTO meta VALUES (?)", (signature,))
                conn.commit()
            os.replace(tmp, index_path)
            return index_path
        finally:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)


def _lookup_info_rows(info_path: Path, *, cusip: str = "", issuer: str = "") -> Iterator[dict[str, str]]:
    """Return matching INFOTABLE rows in source order, using the on-disk index when possible."""
    result: list[tuple[Any, ...]] | None = None
    try:
        index_path = _ensure_info_index(info_path)
        with _INDEX_LOCK:
            with contextlib.closing(sqlite3.connect(index_path, timeout=30)) as conn:
                saved = conn.execute("SELECT signature FROM meta").fetchone()
                if saved and saved[0] == _index_signature(info_path):
                    column, value = ("cusip_key", cusip) if cusip else ("issuer_key", issuer)
                    result = conn.execute(
                        "SELECT accession, issuer, class_title, cusip, put_call, share_type, shares, value "
                        f"FROM holdings WHERE {column} = ? ORDER BY rowid",
                        (value,),
                    ).fetchall()
    except (sqlite3.Error, OSError) as exc:
        LOG.warning("13F lookup index unavailable for %s; streaming the table: %s", info_path, exc)
        result = None

    if result is not None:
        for values in result:
            yield dict(zip(_INDEX_COLUMNS, values))
        return

    for raw in _iter_tsv(info_path):
        if cusip:
            if str(raw.get("CUSIP") or "").strip().upper() == cusip:
                yield raw
        elif issuer and normalize_issuer_name(str(raw.get("NAMEOFISSUER") or "")) == issuer:
            yield raw


def _read_tsv(path: Path) -> list[dict[str, str]]:
    return list(_iter_tsv(path))


_MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def _iso_period(raw: Any) -> str | None:
    text = str(raw or "").strip()
    if not text:
        return None
    if len(text) == 10 and text[4] == "-":
        return text
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    # SEC 13F data sets publish DD-MON-YYYY (e.g. 30-SEP-2026). text[:10]
    # cut off the last year digit, so point-in-time filters could not parse it.
    parts = text.upper().split("-")
    if len(parts) == 3 and parts[1] in _MONTHS and parts[0].isdigit() and len(parts[2]) == 4 and parts[2].isdigit():
        return f"{parts[2]}-{_MONTHS[parts[1]]:02d}-{int(parts[0]):02d}"
    return text[:10]


def _to_float(raw: Any) -> float | None:
    try:
        return float(str(raw).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _sum_shares(holders: dict[str, dict[str, Any]]) -> float:
    return float(sum(float(row.get("shares") or 0) for row in holders.values()))


def _brief(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "manager": row.get("manager"),
        "manager_cik": row.get("manager_cik"),
        "shares": row.get("shares"),
        "value_usd": row.get("value_usd"),
        "filing_date": row.get("filing_date"),
        "cusip": row.get("cusip"),
    }


def _empty(symbol: str, message: str) -> dict[str, Any]:
    return {
        "status": "no_data_yet",
        "symbol": symbol,
        "cik": None,
        "cusip": None,
        "period": None,
        "prior_period": None,
        "holder_count": None,
        "holders": [],
        "changes": {},
        "limits": LIMITS,
        "message": message or "No data yet",
        **stamp_block(source="sec_edgar_13f_data_sets", as_of=None),
    }
