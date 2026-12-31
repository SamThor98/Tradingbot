"""Download and parse the macro releases behind ``core.research_macro_canonical``.

Only ``scripts/refresh_macro_canonical.py`` imports this module. Nothing here
runs at import time or app startup. Every endpoint is public, free, and used
without a key. A release that cannot be parsed never replaces a stored one.
HTTP bodies are cached on disk so a later failed fetch can reuse the last
good download, and a re-run inside the cache TTL does not rewrite stamps.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

from core.research_macro_canonical import (
    MANIFEST_NAME,
    MANIFEST_SCHEMA_ID,
    PINNED_BRIEF_NAME,
    PINNED_BRIEF_SHA256,
    SOURCE_SCHEMA_ID,
    SOURCES,
    canonical_sha256,
    load_manifest,
    load_source_document,
    validate_source_document,
)

USER_AGENT = "TradingBot-research/1.0 (personal research; public statistics snapshot)"
TIMEOUT_SECONDS = 30
MAX_RESPONSE_BYTES = 5_000_000
NEW_YORK = ZoneInfo("America/New_York")
CACHE_DIRNAME = "http_cache"
CACHE_TTL_ENV = "TRADINGBOT_CIO_MACRO_CANONICAL_CACHE_TTL_HOURS"
DEFAULT_CACHE_TTL_HOURS = 12.0
WRITE_RETRIES = 8

BEA_GDP_LANDING_URL = "https://www.bea.gov/data/gdp/gross-domestic-product"
BEA_PCE_LANDING_URL = "https://www.bea.gov/data/income-saving/personal-income"
FED_G17_URL = "https://www.federalreserve.gov/releases/g17/current/table11.htm"
BLS_ECI_URL = "https://www.bls.gov/news.release/eci.nr0.htm"
BLS_JOLTS_RELEASE_URL = "https://www.bls.gov/news.release/jolts.nr0.htm"
# Version 1 of the BLS API needs no registration key.
BLS_API_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

JOLTS_SERIES: tuple[tuple[str, str], ...] = (
    ("JTS000000000000000JOL", "Job openings level (thousands)"),
    ("JTS000000000000000JOR", "Job openings rate (percent)"),
    ("JTS000000000000000HIL", "Hires level (thousands)"),
    ("JTS000000000000000HIR", "Hires rate (percent)"),
    ("JTS000000000000000QUL", "Quits level (thousands)"),
    ("JTS000000000000000QUR", "Quits rate (percent)"),
)

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
NOT_PUBLISHED = frozenset({"", "-", "–", "—", "…", "...", "n.a."})


class MacroParseError(ValueError):
    """The page no longer matches the layout this parser was written for."""


@dataclass(frozen=True)
class Fetched:
    url: str
    body: bytes
    retrieved_at: str

    def receipt(self) -> dict[str, Any]:
        digest = hashlib.sha256(self.body).hexdigest()
        return {
            "url": self.url,
            "bytes": len(self.body),
            "sha256": digest,
            "retrieved_at": self.retrieved_at,
            "fetched_at_utc": self.retrieved_at,
        }


Fetcher = Callable[[str, "dict[str, Any] | None"], Fetched]


# --------------------------------------------------------------------------
# HTML helpers
# --------------------------------------------------------------------------


@dataclass
class _Cell:
    text: str
    colspan: int


class _PageParser(HTMLParser):
    """Collect visible text and every table as rows of cells."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text_parts: list[str] = []
        self.tables: list[list[list[_Cell]]] = []
        self._hidden = 0
        self._cell: list[str] | None = None
        self._colspan = 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._space()
        if tag in {"script", "style"}:
            self._hidden += 1
        elif tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in {"td", "th"} and self.tables and self.tables[-1]:
            self._cell = []
            raw = dict(attrs).get("colspan") or "1"
            self._colspan = int(raw) if raw.isdigit() else 1

    def handle_endtag(self, tag: str) -> None:
        self._space()
        if tag in {"script", "style"}:
            self._hidden = max(0, self._hidden - 1)
        elif tag in {"td", "th"} and self._cell is not None:
            self.tables[-1][-1].append(_Cell(_squash("".join(self._cell)), self._colspan))
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._hidden:
            return
        self.text_parts.append(data)
        if self._cell is not None:
            self._cell.append(data)

    def _space(self) -> None:
        self.text_parts.append(" ")
        if self._cell is not None:
            self._cell.append(" ")


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _parse_page(html: str) -> tuple[str, list[list[list[_Cell]]]]:
    parser = _PageParser()
    parser.feed(html)
    parser.close()
    return _squash("".join(parser.text_parts)), parser.tables


def _number(text: str) -> str | None:
    """Keep the printed precision. '.2' becomes '0.2'. Unpublished marks become None."""
    raw = text.strip().replace("−", "-").replace(",", "")
    if raw in NOT_PUBLISHED:
        return None
    match = re.fullmatch(r"(-?)(\d*)(\.\d+)?", raw)
    if not match or not (match[2] or match[3]):
        raise MacroParseError(f"Unrecognized table value: {text!r}")
    return f"{match[1]}{match[2] or '0'}{match[3] or ''}"


def _long_date(text: str) -> date:
    try:
        return datetime.strptime(text, "%B %d, %Y").date()
    except ValueError as exc:
        raise MacroParseError(f"Unrecognized date: {text!r}") from exc


def _find(pattern: str, text: str, what: str) -> re.Match[str]:
    match = re.search(pattern, text)
    if not match:
        raise MacroParseError(f"{what} not found")
    return match


_WEEKDAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,"


def _publication(text: str) -> tuple[str, str]:
    """Publication date and UTC time from '8:30 a.m. EST, Wednesday, December 23, 2026'."""
    match = _find(
        rf"(\d{{1,2}}):(\d{{2}}) ([ap])\.m\. \(?E[SD]?T\)?,? {_WEEKDAY} ([A-Z][a-z]+ \d{{1,2}}, \d{{4}})",
        text,
        "Publication time",
    )
    day = _long_date(match[4])
    hour = int(match[1]) % 12 + (12 if match[3] == "p" else 0)
    local = datetime(day.year, day.month, day.day, hour, int(match[2]), tzinfo=NEW_YORK)
    return day.isoformat(), local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _next_release(text: str) -> str | None:
    match = re.search(
        rf"(?:Next release: |scheduled to be (?:published|released) on {_WEEKDAY} )([A-Z][a-z]+ \d{{1,2}}, \d{{4}})",
        text,
    )
    return _long_date(match[1]).isoformat() if match else None


def _release(
    *, release_id: str | None, title: str, reference_period: str, published: str, published_utc: str | None, text: str
) -> dict[str, Any]:
    return {
        "release_id": release_id,
        "title": title,
        "reference_period": reference_period,
        "publication_date": published,
        "publication_at_utc": published_utc,
        "next_release_date": _next_release(text),
    }


def _content_sha256(receipts: list[dict[str, Any]]) -> str:
    if len(receipts) == 1:
        return str(receipts[0]["sha256"])
    joined = "".join(str(item["sha256"]) for item in receipts)
    return hashlib.sha256(joined.encode("ascii")).hexdigest()


def _document(
    source_id: str,
    release: dict[str, Any],
    table: dict[str, Any],
    facts: dict[str, Any],
    receipts: list[dict[str, Any]],
) -> dict[str, Any]:
    fetched = receipts[-1].get("fetched_at_utc") or receipts[-1]["retrieved_at"]
    return {
        "schema_id": SOURCE_SCHEMA_ID,
        "source_id": source_id,
        "source_url": receipts[0]["url"],
        "fetched_at_utc": fetched,
        "as_of": release["publication_date"],
        "content_sha256": _content_sha256(receipts),
        "release": release,
        "table": table,
        "facts": facts,
        "receipts": receipts,
    }


def _column(label: str, period: str | None, group: str | None = None) -> dict[str, Any]:
    return {"label": label, "period": period, "group": group}


def _row(label: str, values: list[str | None], group: str | None = None) -> dict[str, Any]:
    return {"label": label, "group": group, "values": values}


# --------------------------------------------------------------------------
# BEA
# --------------------------------------------------------------------------


def find_bea_release_url(landing_html: str, slug_pattern: str) -> str:
    matches = re.findall(rf'href="((?:https://www\.bea\.gov)?/news/20\d\d/{slug_pattern})"', landing_html)
    if slug_pattern.startswith("gdp-"):
        # County and state GDP notes also use a gdp- slug. Only an estimate release is the national print.
        matches = [item for item in matches if "estimate" in item]
    if not matches:
        raise MacroParseError("BEA release link not found")
    return urljoin("https://www.bea.gov/", matches[0])


def _bea_table(tables: list[list[list[_Cell]]], anchor: str) -> tuple[str, list[str], list[dict[str, Any]]]:
    for table in tables:
        rows = [[cell.text for cell in row] for row in table]
        if not any(row and row[0] == anchor for row in rows):
            continue
        header_index = next((i for i, row in enumerate(rows) if len(row) >= 2 and not row[0] and all(row[1:])), None)
        if header_index is None:
            raise MacroParseError("BEA table header not found")
        header = rows[header_index][1:]
        above_header = " ".join(cell for row in rows[:header_index] for cell in row)
        unit = _find(r"\[([^\]]+)\]", above_header, "BEA table unit")[1]
        # Advance estimates print "PCE price index, excluding ..." with a comma.
        data = [
            _row(row[0].replace(", excluding", " excluding"), [_number(cell) for cell in row[1:]])
            for row in rows[header_index + 1 :]
            if len(row) == len(header) + 1
        ]
        return unit, header, data
    raise MacroParseError(f"BEA table with a {anchor!r} row not found")


def _signed_percent(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    if not match:
        return None
    value = _number(match["pct"])
    return f"-{value}" if match["dir"] == "decreased" else value


def _bea_release_id(text: str) -> str:
    match = _find(r"\bBEA (\d{2}) ?[—–-] ?(\d{1,3})\b", text, "BEA release number")
    return f"BEA {match[1]}-{match[2]}"


def parse_bea_gdp(page: Fetched) -> dict[str, Any]:
    text, tables = _parse_page(page.body.decode("utf-8"))
    unit, header, rows = _bea_table(tables, "Real GDP")
    if not all(label.endswith("Estimate") for label in header):
        raise MacroParseError(f"Unexpected GDP columns: {header}")
    quarter = _find(r"to (\d{4}):Q([1-4])", unit, "GDP reference quarter")
    period = f"{quarter[1]}-Q{quarter[2]}"
    published, published_utc = _publication(text)
    pct = r"(?P<pct>\d+\.\d+) percent"
    direction = r"(?P<dir>increased|decreased)"
    return _document(
        "bea_gdp",
        _release(
            release_id=_bea_release_id(text),
            title=f"GDP ({header[-1]}), {period}",
            reference_period=period,
            published=published,
            published_utc=published_utc,
            text=text,
        ),
        {"unit": unit, "columns": [_column(label, period) for label in header], "rows": rows},
        {
            "prior_quarter_real_gdp_saar_pct": _signed_percent(
                rf"In the (?:first|second|third|fourth) quarter, real GDP {direction} {pct}", text
            ),
            "real_gdp_quarterly_rate_pct": _signed_percent(rf"At a quarterly rate, real GDP {direction} {pct}", text),
        },
        [page.receipt()],
    )


def parse_bea_pce(page: Fetched) -> dict[str, Any]:
    text, tables = _parse_page(page.body.decode("utf-8"))
    unit, header, rows = _bea_table(tables, "Real PCE")
    title = _find(rf"Personal Income and Outlays, ({'|'.join(MONTHS)}) (\d{{4}})", text, "PCE reference month")
    if not all(label in MONTHS for label in header) or header[-1] != title[1]:
        raise MacroParseError(f"Unexpected PCE columns: {header}")
    year = int(title[2])
    columns: list[dict[str, Any]] = []
    following = MONTHS.index(header[-1])
    for label in reversed(header):
        month = MONTHS.index(label)
        if month > following:
            year -= 1
        following = month
        columns.insert(0, _column(label, f"{year:04d}-{month + 1:02d}"))
    published, published_utc = _publication(text)
    pct = r"(?P<pct>\d+\.\d+) percent"
    direction = r"(?P<dir>increased|decreased)"
    saving = re.search(r"personal saving rate ?—[^—]+— ?was (\d+\.\d+) percent", text)
    return _document(
        "bea_pce",
        _release(
            release_id=_bea_release_id(text),
            title=title[0],
            reference_period=str(columns[-1]["period"]),
            published=published,
            published_utc=published_utc,
            text=text,
        ),
        {"unit": unit, "columns": columns, "rows": rows},
        {
            "pce_price_yoy_pct": _signed_percent(
                rf"From the same month one year ago, the PCE price index for \w+ {direction} {pct}", text
            ),
            "core_pce_price_yoy_pct": _signed_percent(
                rf"Excluding food and energy, the PCE price index {direction} {pct} from one year ago", text
            ),
            "personal_saving_rate_pct": saving[1] if saving else None,
        },
        [page.receipt()],
    )


# --------------------------------------------------------------------------
# Federal Reserve G.17
# --------------------------------------------------------------------------


def parse_fed_g17(page: Fetched) -> dict[str, Any]:
    text, tables = _parse_page(page.body.decode("utf-8"))
    table = next((t for t in tables if t and t[0] and t[0][0].text == "Year"), None)
    if table is None:
        raise MacroParseError("G.17 Table 11 not found")
    if [cell.text[:3] for cell in table[0][1:13]] != [month[:3] for month in MONTHS]:
        raise MacroParseError("G.17 month columns changed")
    prefixes = {
        "IP (percent change)": "pct",
        "IP (20": "index",
        "Capacity (percent of 20": "capacity",
        "Utilization (percent)": "utilization",
    }
    series: dict[str, dict[str, str | None]] = {name: {} for name in prefixes.values()}
    labels: dict[str, str] = {}
    current: str | None = None
    for row in table[1:]:
        if not row or not row[0].text:
            continue
        label = row[0].text
        if not re.fullmatch(r"\d{4}", label):
            current = next((name for prefix, name in prefixes.items() if label.startswith(prefix)), None)
            if current:
                labels[current] = label
        elif current:
            for month, cell in enumerate(row[1:13], start=1):
                series[current][f"{label}-{month:02d}"] = _number(cell.text)
    if set(labels) != set(series):
        raise MacroParseError(f"G.17 sections missing: {sorted(set(series) - set(labels))}")
    periods = sorted(period for period, value in series["index"].items() if value is not None)
    if not periods:
        raise MacroParseError("G.17 index has no observations")
    released = _long_date(_find(r"Release Date: ([A-Z][a-z]+ \d{1,2}, \d{4})", text, "G.17 release date")[1])
    base = _find(r"\((\d{4}=100)\)", labels["index"], "G.17 index base")[1]
    capacity_unit = _find(r"\((percent of \d{4} output)\)", labels["capacity"], "G.17 capacity unit")[1]
    return _document(
        "fed_g17",
        _release(
            release_id="G.17",
            title="Industrial Production and Capacity Utilization, Table 11, Total Industry",
            reference_period=periods[-1],
            published=released.isoformat(),
            # Table 11 prints a release date without a time.
            published_utc=None,
            text=text,
        ),
        {
            "unit": "seasonally adjusted, monthly",
            "columns": [
                _column("IP percent change, month over month", None),
                _column(f"IP index ({base})", None),
                _column(f"Capacity ({capacity_unit})", None),
                _column("Capacity utilization (percent)", None),
            ],
            "rows": [
                _row(period, [series[name].get(period) for name in ("pct", "index", "capacity", "utilization")])
                for period in periods
            ],
        },
        {},
        [page.receipt()],
    )


# --------------------------------------------------------------------------
# BLS
# --------------------------------------------------------------------------


def _usdl(text: str) -> str:
    return _find(r"USDL-\d{2}-\d{4}", text, "BLS release number")[0]


def _quarter(month_index: int, year: str) -> str:
    return f"{year}-Q{month_index // 3 + 1}"


def _short_month_quarter(label: str) -> str:
    match = _find(r"^([A-Z][a-z]{2})[a-z]*\.? (\d{4})$", label, "ECI period column")
    index = next((i for i, month in enumerate(MONTHS) if month.startswith(match[1])), None)
    if index is None:
        raise MacroParseError(f"Unrecognized ECI period: {label!r}")
    return _quarter(index, match[2])


def parse_bls_eci(page: Fetched) -> dict[str, Any]:
    text, tables = _parse_page(page.body.decode("cp1252"))
    table = next((t for t in tables if t and t[0] and t[0][0].text == "Category"), None)
    if table is None or len(table) < 3:
        raise MacroParseError("ECI Table A not found")
    groups = [cell.text for cell in table[0][1:] for _ in range(cell.colspan)]
    periods = [cell.text for cell in table[1]]
    if len(groups) != len(periods):
        raise MacroParseError("ECI Table A header changed")
    rows: list[dict[str, Any]] = []
    group: str | None = None
    for raw in table[2:]:
        cells = [cell.text for cell in raw]
        if not cells or not cells[0] or cells[0].startswith(("Footnotes", "Note")):
            continue
        label = re.sub(r" ?\( ?\d+ ?\)$", "", cells[0])
        if len(cells) == len(periods) + 1:
            rows.append(_row(label, [_number(cell) for cell in cells[1:]], group))
        else:
            group = label
    title = _find(rf"EMPLOYMENT COST INDEX [–-] ({'|'.join(MONTHS).upper()}) (\d{{4}})", text, "ECI reference month")
    period = _quarter(MONTHS.index(title[1].capitalize()), title[2])
    published, published_utc = _publication(text)
    return _document(
        "bls_eci",
        _release(
            release_id=_usdl(text),
            title=f"Employment Cost Index, {title[1].capitalize()} {title[2]}",
            reference_period=period,
            published=published,
            published_utc=published_utc,
            text=text,
        ),
        {
            "unit": "percent change",
            "columns": [_column(p, _short_month_quarter(p), g) for p, g in zip(periods, groups, strict=True)],
            "rows": rows,
        },
        {},
        [page.receipt()],
    )


def jolts_request(today: date) -> dict[str, Any]:
    return {
        "seriesid": [series_id for series_id, _ in JOLTS_SERIES],
        "startyear": str(today.year - 2),
        "endyear": str(today.year),
    }


def parse_bls_jolts(api: Fetched, release_page: Fetched) -> dict[str, Any]:
    """Values come from the BLS API. Publication clocks come from the release page."""
    response = json.loads(api.body.decode("utf-8"))
    if response.get("status") != "REQUEST_SUCCEEDED":
        raise MacroParseError(f"BLS API status {response.get('status')}: {response.get('message')}")
    by_series: dict[str, dict[str, str | None]] = {}
    preliminary: set[str] = set()
    for series in response["Results"]["series"]:
        values: dict[str, str | None] = {}
        for item in series["data"]:
            if not re.fullmatch(r"M(0[1-9]|1[0-2])", item["period"]):
                continue
            period = f"{item['year']}-{item['period'][1:]}"
            values[period] = _number(item["value"])
            if any(note.get("code") == "P" for note in item.get("footnotes") or []):
                preliminary.add(period)
        by_series[series["seriesID"]] = values
    missing = [series_id for series_id, _ in JOLTS_SERIES if not by_series.get(series_id)]
    if missing:
        raise MacroParseError(f"BLS API returned no data for {missing}")
    periods = sorted({period for values in by_series.values() for period in values})

    text, _ = _parse_page(release_page.body.decode("cp1252"))
    title = _find(
        rf"JOB OPENINGS AND LABOR TURNOVER [–-] ({'|'.join(MONTHS).upper()}) (\d{{4}})", text, "JOLTS reference month"
    )
    reference = f"{title[2]}-{MONTHS.index(title[1].capitalize()) + 1:02d}"
    if reference != periods[-1]:
        # Without this check the release page would date numbers it did not publish.
        raise MacroParseError(f"JOLTS release page covers {reference} but the API ends at {periods[-1]}")
    published, published_utc = _publication(text)
    return _document(
        "bls_jolts",
        _release(
            release_id=_usdl(text),
            title=f"Job Openings and Labor Turnover, {title[1].capitalize()} {title[2]}",
            reference_period=reference,
            published=published,
            published_utc=published_utc,
            text=text,
        ),
        {
            "unit": "total nonfarm, seasonally adjusted, monthly",
            "columns": [_column(label, None) for _, label in JOLTS_SERIES],
            "rows": [
                _row(period, [by_series[series_id].get(period) for series_id, _ in JOLTS_SERIES]) for period in periods
            ],
        },
        {"preliminary_periods": sorted(preliminary)},
        [release_page.receipt(), api.receipt()],
    )


# --------------------------------------------------------------------------
# Fetch and store
# --------------------------------------------------------------------------


def fetch_public(url: str, body: dict[str, Any] | None = None) -> Fetched:
    """GET, or POST JSON when a body is given. Allowlisted government hosts only."""
    allowed = {host for spec in SOURCES.values() for host in spec.hosts}

    def check(target: str) -> None:
        parsed = urlparse(target)
        if parsed.scheme != "https" or parsed.hostname not in allowed:
            raise ValueError(f"Host not allowlisted: {parsed.hostname}")

    check(url)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"User-Agent": USER_AGENT, **({"Content-Type": "application/json"} if data else {})}
    with urllib.request.urlopen(  # noqa: S310 - scheme and host are checked above
        urllib.request.Request(url, data=data, headers=headers), timeout=TIMEOUT_SECONDS
    ) as response:
        final_url = response.geturl()
        check(final_url)
        declared = response.headers.get("Content-Length") if getattr(response, "headers", None) else None
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError(f"Response too large: {url}")
    if declared not in (None, ""):
        try:
            expected = int(declared)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid Content-Length: {url}") from exc
        if expected != len(raw):
            raise ValueError(f"Incomplete response: {url}")
    return Fetched(final_url, raw, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))


def _fetch_bea_gdp(fetch: Fetcher, today: date) -> dict[str, Any]:
    landing = fetch(BEA_GDP_LANDING_URL, None).body.decode("utf-8")
    return parse_bea_gdp(fetch(find_bea_release_url(landing, r"gdp-[a-z0-9-]+"), None))


def _fetch_bea_pce(fetch: Fetcher, today: date) -> dict[str, Any]:
    landing = fetch(BEA_PCE_LANDING_URL, None).body.decode("utf-8")
    return parse_bea_pce(fetch(find_bea_release_url(landing, r"personal-income-and-outlays-[a-z0-9-]+"), None))


def _fetch_fed_g17(fetch: Fetcher, today: date) -> dict[str, Any]:
    return parse_fed_g17(fetch(FED_G17_URL, None))


def _fetch_bls_eci(fetch: Fetcher, today: date) -> dict[str, Any]:
    return parse_bls_eci(fetch(BLS_ECI_URL, None))


def _fetch_bls_jolts(fetch: Fetcher, today: date) -> dict[str, Any]:
    return parse_bls_jolts(fetch(BLS_API_URL, jolts_request(today)), fetch(BLS_JOLTS_RELEASE_URL, None))


REFRESHERS: dict[str, Callable[[Fetcher, date], dict[str, Any]]] = {
    "bea_gdp": _fetch_bea_gdp,
    "bea_pce": _fetch_bea_pce,
    "fed_g17": _fetch_fed_g17,
    "bls_eci": _fetch_bls_eci,
    "bls_jolts": _fetch_bls_jolts,
}


def cache_ttl_hours(override: float | None = None) -> float:
    if override is not None:
        return max(0.0, float(override))
    raw = (os.environ.get(CACHE_TTL_ENV) or "").strip()
    if not raw:
        return DEFAULT_CACHE_TTL_HOURS
    try:
        return max(0.0, float(raw))
    except ValueError:
        return DEFAULT_CACHE_TTL_HOURS


def _parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _utc_stamp(moment: datetime | None = None) -> str:
    current = moment or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _cache_key(url: str, body: dict[str, Any] | None) -> str:
    material = url if body is None else f"{url}\n{json.dumps(body, sort_keys=True, separators=(',', ':'))}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _cache_path(evidence_dir: Path, url: str, body: dict[str, Any] | None) -> Path:
    return evidence_dir / CACHE_DIRNAME / f"{_cache_key(url, body)}.json"


def _read_http_cache(path: Path) -> Fetched | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        body = base64.b64decode(payload["body_b64"], validate=True)
        fetched_at = str(payload["fetched_at_utc"])
        url = str(payload["url"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if hashlib.sha256(body).hexdigest() != payload.get("sha256"):
        return None
    declared_bytes = payload.get("bytes")
    if declared_bytes is not None and declared_bytes != len(body):
        return None
    if _parse_utc(fetched_at) is None:
        return None
    return Fetched(url, body, fetched_at)


def _write_http_cache(path: Path, fetched: Fetched, request_body: dict[str, Any] | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "url": fetched.url,
        "request_body": request_body,
        "bytes": len(fetched.body),
        "sha256": hashlib.sha256(fetched.body).hexdigest(),
        "fetched_at_utc": fetched.retrieved_at,
        "body_b64": base64.b64encode(fetched.body).decode("ascii"),
    }
    _write_json(path, payload)


def _fresh(fetched_at: str, *, now: datetime, ttl_hours: float) -> bool:
    stamped = _parse_utc(fetched_at)
    if stamped is None or ttl_hours <= 0:
        return False
    return now - stamped <= timedelta(hours=ttl_hours)


class CachingFetcher:
    """Disk-cache wrapper. Cache writes wait until the source parse succeeds.

    A failed download never replaces a valid cached body. An unparseable
    download is discarded so the last good cache stays available offline.
    """

    def __init__(
        self,
        evidence_dir: Path,
        fetch: Fetcher,
        *,
        ttl_hours: float,
        force: bool,
        now: datetime,
    ) -> None:
        self.evidence_dir = evidence_dir
        self.fetch = fetch
        self.ttl_hours = ttl_hours
        self.force = force
        self.now = now
        self.network_calls = 0
        self._deferred: list[tuple[Path, Fetched, dict[str, Any] | None]] = []

    def begin_source(self) -> None:
        self._deferred = []

    def commit_source(self) -> None:
        for path, fetched, request_body in self._deferred:
            _write_http_cache(path, fetched, request_body)
        self._deferred = []

    def discard_source(self) -> None:
        self._deferred = []

    def __call__(self, url: str, body: dict[str, Any] | None = None) -> Fetched:
        path = _cache_path(self.evidence_dir, url, body)
        cached = _read_http_cache(path)
        if (
            cached is not None
            and not self.force
            and _fresh(cached.retrieved_at, now=self.now, ttl_hours=self.ttl_hours)
        ):
            return cached
        try:
            fetched = self.fetch(url, body)
            self.network_calls += 1
        except Exception:
            if cached is not None:
                return cached
            raise
        self._deferred.append((path, fetched, body))
        return fetched


def _windows_replace_blocked(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    return getattr(exc, "winerror", None) in {5, 32}


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    last_error: Exception | None = None
    for attempt in range(WRITE_RETRIES):
        try:
            os.replace(temporary, path)
            return
        except OSError as exc:
            if not _windows_replace_blocked(exc):
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            last_error = exc
            time.sleep(0.05 * (attempt + 1))
    try:
        temporary.unlink(missing_ok=True)
    except OSError:
        pass
    if last_error is not None:
        raise last_error
    raise OSError(f"Could not replace {path}")


def _write_json_if_changed(path: Path, payload: Mapping[str, Any]) -> bool:
    text = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
    if path.is_file():
        try:
            if path.read_text(encoding="utf-8") == text:
                return False
        except OSError:
            pass
    _write_json(path, payload)
    return True


def _release_identity(doc: Mapping[str, Any]) -> dict[str, Any]:
    """Compare the published numbers. Wrapper HTML and API clocks can change without a new release."""
    return {
        "schema_id": doc.get("schema_id"),
        "source_id": doc.get("source_id"),
        "as_of": doc.get("as_of") or (doc.get("release") or {}).get("publication_date"),
        "release": doc.get("release"),
        "table": doc.get("table"),
        "facts": doc.get("facts"),
    }


def _stored_fetched_at(doc: Mapping[str, Any]) -> str | None:
    value = doc.get("fetched_at_utc")
    if isinstance(value, str) and value:
        return value
    receipts = doc.get("receipts") or []
    if receipts and isinstance(receipts[-1], dict):
        retrieved = receipts[-1].get("fetched_at_utc") or receipts[-1].get("retrieved_at")
        return retrieved if isinstance(retrieved, str) else None
    return None


def refresh_macro_canonical(
    evidence_dir: Path,
    *,
    source_ids: list[str] | None = None,
    fetch: Fetcher | None = None,
    today: date | None = None,
    force: bool = False,
    ttl_hours: float | None = None,
    now: datetime | None = None,
) -> dict[str, str]:
    """Refresh each source on its own. Returns a result line per source.

    A source that fails keeps its stored release, and its line starts with "failed".
    Inside the cache TTL a re-run reuses the stored snapshot unless ``force`` is set.
    """
    evidence_dir.mkdir(parents=True, exist_ok=True)
    manifest, _ = load_manifest(evidence_dir)
    manifest = manifest or {"schema_id": MANIFEST_SCHEMA_ID, "sources": {}}
    clock = now or datetime.now(timezone.utc)
    ttl = cache_ttl_hours(ttl_hours)
    inner = fetch or fetch_public
    cached_fetch = (
        inner
        if isinstance(inner, CachingFetcher)
        else CachingFetcher(evidence_dir, inner, ttl_hours=ttl, force=force, now=clock)
    )
    results: dict[str, str] = {}
    for source_id in source_ids or list(REFRESHERS):
        stored, _ = load_source_document(evidence_dir, manifest, source_id)
        stored_at = _stored_fetched_at(stored) if stored else None
        stamped = bool(
            stored
            and stored.get("source_url")
            and stored.get("fetched_at_utc")
            and stored.get("as_of")
            and stored.get("content_sha256")
        )
        if stored and stamped and not force and stored_at and _fresh(stored_at, now=clock, ttl_hours=ttl):
            published = stored["release"]["publication_date"]
            results[source_id] = f"ok: cached {stored['release']['title']} (published {published})"
            continue
        if isinstance(cached_fetch, CachingFetcher):
            cached_fetch.begin_source()
        try:
            doc = REFRESHERS[source_id](cached_fetch, today or date.today())
            reason = validate_source_document(doc, source_id)
            if reason:
                raise MacroParseError(reason)
            published = doc["release"]["publication_date"]
            if stored and stored["release"]["publication_date"] > published:
                raise MacroParseError(f"fetched release {published} is older than the stored one")
            if isinstance(cached_fetch, CachingFetcher):
                cached_fetch.commit_source()
            if stored and _release_identity(stored) == _release_identity(doc):
                results[source_id] = f"ok: unchanged {doc['release']['title']} (published {published})"
                continue
            _write_json(evidence_dir / f"{source_id}.json", doc)
            manifest["sources"][source_id] = {"payload_sha256": canonical_sha256(doc)}
            _write_json_if_changed(evidence_dir / MANIFEST_NAME, manifest)
            results[source_id] = f"ok: {doc['release']['title']} (published {published})"
        except Exception as exc:  # one failed source must not block the others
            if isinstance(cached_fetch, CachingFetcher):
                cached_fetch.discard_source()
            results[source_id] = f"failed: {type(exc).__name__}: {exc}"
            continue
    return results


def import_pinned_brief(source: Path, evidence_dir: Path) -> str:
    """Copy the reviewed 2026-12-30 brief into the snapshot after checking its pin."""
    payload = json.loads(source.read_text(encoding="utf-8"))
    if canonical_sha256(payload) != PINNED_BRIEF_SHA256:
        return "failed: file does not match the pinned brief hash"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    _write_json(evidence_dir / PINNED_BRIEF_NAME, payload)
    return "ok: pinned brief imported"
