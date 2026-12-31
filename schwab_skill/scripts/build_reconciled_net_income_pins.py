"""Build the reviewed pins used by core.reconciled_net_income. Offline.

Reads original 10-Q/10-K HTML that was already fetched, SEC companyfacts, and
SEC submissions, and writes one small JSON pin per ticker. It never fetches
anything. Statement amounts and companyfacts amounts are read independently and
recorded side by side; the core module decides whether they agree.

Run from schwab_skill/:

    python -m scripts.build_reconciled_net_income_pins \
        --filings DIR [--filings DIR ...] --companyfacts-zip ZIP \
        --submissions FILE [--submissions FILE ...] [--out DIR]

Each filings DIR holds a manifest.json with a "files" list. After a rebuild,
review the pins and copy the printed hashes into REVIEWED_PINS.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import zipfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from core.reconciled_net_income import DEFAULT_PIN_DIR, PIN_SCHEMA_ID, REVIEWED_AS_OF, pin_content_sha256

CONTRACT_REVENUE = "RevenueFromContractWithCustomerExcludingAssessedTax"
CONTINUING = "IncomeLossFromContinuingOperationsIncludingPortionAttributableToNoncontrollingInterest"

INCLUDES_NCI = "Consolidated, before subtracting noncontrolling interests"
PARENT_ONLY = "Attributable to the parent company's shareholders"

COMMON_CAVEATS = [
    "SEC companyfacts is the latest vintage, not a certified point-in-time dataset.",
    "Amounts come from the original filing for each period. Later restated comparatives are not used.",
    "Q4 is the annual amount minus the first three quarters, only when they match the nine-month total in the Q3 filing.",
    "Missing stays unavailable. Missing is not zero.",
]


def _line(line_id: str, label: str, tag: str, basis: str) -> dict[str, str]:
    return {"line_id": line_id, "label": label, "tag": tag, "basis": basis}


# Quarter ends, oldest first. The first entry is the day before the first fiscal year starts.
ISSUERS: dict[str, dict[str, Any]] = {
    "CAT": {
        "cik": "0000018230",
        "entity_name": "Caterpillar Inc.",
        "first_fiscal_year": 2023,
        "ends": "2022-12-31 2023-03-31 2023-06-30 2023-09-30 2023-12-31 2024-03-31 2024-06-30 2024-09-30 "
        "2024-12-31 2025-03-31 2025-06-30 2025-09-30 2025-12-31 2026-03-31 2026-06-30 2026-09-30",
        "lines": [
            _line("net_income", "Net income", "ProfitLoss", INCLUDES_NCI),
            _line("parent_profit", "Profit (parent)", "NetIncomeLossAvailableToCommonStockholdersBasic", PARENT_ONLY),
            _line(
                "noncontrolling_interest",
                "Noncontrolling interests",
                "NetIncomeLossAttributableToNoncontrollingInterest",
                "Share of profit owned by outside holders",
            ),
        ],
        "caveats": [
            "Caterpillar prints parent-only Profit as a separate line. It is shown for comparison and is not used as net income.",
            "2023 Q4 is unavailable because the original 2023 Q1-Q3 filings have not been fetched.",
        ],
    },
    "AVGO": {
        "cik": "0001730168",
        "entity_name": "Broadcom Inc.",
        "first_fiscal_year": 2024,
        "ends": "2023-10-29 2024-02-04 2024-05-05 2024-08-04 2024-11-03 2025-02-02 2025-05-04 2025-08-03 "
        "2025-11-02 2026-02-01 2026-05-03 2026-08-02 2026-11-01",
        "lines": [
            _line("net_income", "Net income", "ProfitLoss", INCLUDES_NCI),
            _line("continuing_operations", "Continuing operations", CONTINUING, "Excludes discontinued operations"),
            _line(
                "discontinued_operations",
                "Discontinued operations",
                "IncomeLossFromDiscontinuedOperationsNetOfTax",
                "Net of income taxes",
            ),
        ],
        "caveats": [
            "Income from continuing operations differs from net income in fiscal 2024 and is not used as net income.",
        ],
    },
    "WMT": {
        "cik": "0000104169",
        "entity_name": "Walmart Inc.",
        "first_fiscal_year": 2024,
        "ends": "2023-01-31 2023-04-30 2023-07-31 2023-10-31 2024-01-31 2024-04-30 2024-07-31 2024-10-31 "
        "2025-01-31 2025-04-30 2025-07-31 2025-10-31 2026-01-31 2026-04-30 2026-07-31 2026-10-31",
        "lines": [
            _line("net_income", "Net income", "NetIncomeLoss", PARENT_ONLY),
            _line("consolidated_net_income", "Net income incl. noncontrolling", "ProfitLoss", INCLUDES_NCI),
            _line("total_revenues", "Total revenues", "Revenues", "Net sales plus membership and other income"),
            _line("net_sales", "Net sales", CONTRACT_REVENUE, "Excludes membership and other income"),
        ],
        "caveats": [
            "Walmart's Net sales and Total revenues are different statement lines and are not interchangeable."
        ],
    },
    "CVX": {
        "cik": "0000093410",
        "entity_name": "Chevron Corp",
        "first_fiscal_year": 2023,
        "ends": "2022-12-31 2023-03-31 2023-06-30 2023-09-30 2023-12-31 2024-03-31 2024-06-30 2024-09-30 "
        "2024-12-31 2025-03-31 2025-06-30 2025-09-30 2025-12-31 2026-03-31 2026-06-30 2026-09-30",
        "lines": [
            _line("net_income", "Net income", "NetIncomeLoss", PARENT_ONLY),
            _line("consolidated_net_income", "Net income incl. noncontrolling", "ProfitLoss", INCLUDES_NCI),
            _line("revenues", "Revenues (tag)", "Revenues", "XBRL tag us-gaap:Revenues"),
            _line(
                "contract_revenue", "Contract revenue (tag)", CONTRACT_REVENUE, "XBRL tag for customer-contract revenue"
            ),
        ],
        "caveats": [
            "Chevron's original filing text is not available locally, so statement captions and sections are not verified.",
            "The two Chevron revenue tags are distinct measures. In 2023 Q4 the derived Revenues amount is the lower one.",
        ],
    },
}
QUARTERS_SHOWN = 12

FACT_RE = re.compile(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", re.IGNORECASE | re.DOTALL)
CONTEXT_RE = re.compile(r"<xbrli:context\b([^>]*)>(.*?)</xbrli:context>", re.IGNORECASE | re.DOTALL)
ATTR_RE = re.compile(r'([:\w]+)\s*=\s*"([^"]*)"')
TAG_RE = re.compile(r"<[^>]+>")
GAP = r"(?:\s|&#160;|&nbsp;)+"
# Caterpillar's 10-K drops "Statement of". The lookahead keeps its MD&A headings out.
SECTION_RE = re.compile(
    rf"(?:CONDENSED{GAP})?CONSOLIDATED{GAP}STATEMENTS?{GAP}OF{GAP}(?:RESULTS{GAP}OF{GAP}OPERATIONS|OPERATIONS|INCOME)"
    rf"|CONSOLIDATED{GAP}RESULTS{GAP}OF{GAP}OPERATIONS(?={GAP}FOR{GAP}THE{GAP}YEARS)",
    re.IGNORECASE,
)


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", fragment))).strip()


class Filing:
    """Undimensioned USD facts of one inline-XBRL filing, with their printed location."""

    def __init__(self, raw: bytes) -> None:
        self.source = raw.decode("utf-8", errors="replace")
        # Blank out markup but keep offsets, so headings split across spans still match.
        flat = TAG_RE.sub(lambda match: " " * len(match.group()), self.source)
        self.sections = [
            (match.start(), re.sub(r"\s+", " ", html.unescape(match.group())))
            for match in SECTION_RE.finditer(flat)
            if match.group()[0].isupper()
        ]
        self.periods: dict[str, tuple[str, str]] = {}
        for attrs, body in CONTEXT_RE.findall(self.source):
            start = re.search(r"<xbrli:startDate>([^<]+)<", body)
            end = re.search(r"<xbrli:endDate>([^<]+)<", body)
            if start and end and "xbrldi:" not in body:
                self.periods[dict(ATTR_RE.findall(attrs))["id"]] = (start.group(1), end.group(1))
        self.facts: dict[tuple[str, str, str], list[tuple[int, int]]] = {}
        for match in FACT_RE.finditer(self.source):
            attrs = dict(ATTR_RE.findall(match.group(1)))
            period = self.periods.get(attrs.get("contextRef", ""))
            value = _amount(attrs, match.group(2))
            if period and value is not None and attrs.get("unitRef", "").lower() == "usd":
                key = (attrs["name"].removeprefix("us-gaap:"), *period)
                self.facts.setdefault(key, []).append((match.start(), value))

    def read(self, tag: str, start: str, end: str) -> tuple[int, str, str] | None:
        """Value, row caption, and statement heading. None when absent or ambiguous."""
        hits = self.facts.get((tag, start, end), [])
        if len({value for _, value in hits}) != 1:
            return None
        for offset, value in hits:
            headings = [title for position, title in self.sections if position < offset]
            row = self.source[self.source.rfind("<tr", 0, offset) : offset]
            caption = _caption(row)
            if headings and caption:
                return value, caption, headings[-1]
        return None


def _caption(row: str) -> str:
    for cell in re.split(r"<td\b", row, flags=re.IGNORECASE)[1:]:
        text = _text("<td" + re.sub(r"<sup\b.*?</sup>", "", cell, flags=re.IGNORECASE | re.DOTALL))
        if re.search(r"[A-Za-z]{3}", text):
            return re.sub(r"\s+\d$", "", text)
    return ""


def _amount(attrs: dict[str, str], inner: str) -> int | None:
    if "zero" in attrs.get("format", ""):
        return 0
    digits = re.sub(r"[^\d.]", "", _text(inner))
    if not digits:
        return None
    value = int(Decimal(digits) * Decimal(10) ** int(attrs.get("scale") or 0))
    return -value if attrs.get("sign") == "-" else value


def _companyfacts_value(us_gaap: dict[str, Any], tag: str, accession: str, start: str, end: str) -> int | None:
    rows = us_gaap.get(tag, {}).get("units", {}).get("USD", [])
    values = {
        row["val"]
        for row in rows
        if row.get("accn") == accession
        and row.get("start") == start
        and row.get("end") == end
        and row["filed"] <= REVIEWED_AS_OF
    }
    return int(values.pop()) if len(values) == 1 else None


def _manifest_filings(directories: list[Path], cik: str) -> tuple[dict[str, dict[str, Any]], dict[str, Filing]]:
    rows: dict[str, dict[str, Any]] = {}
    parsed: dict[str, Filing] = {}
    for directory in directories:
        for item in json.loads((directory / "manifest.json").read_text(encoding="utf-8"))["files"]:
            if str(item["cik"]).zfill(10) != cik:
                continue
            raw = (directory / item["relpath"]).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != item["sha256"]:
                raise SystemExit(f"{item['accn']}: file does not match its manifest hash")
            rows[item["report_date"]] = {
                "accession": item["accn"],
                "form": item["form"],
                "report_date": item["report_date"],
                "filed": item["filed"],
                "accepted_at": item["accepted_at"],
                "url": item["url"],
                "sha256": digest,
            }
            parsed[item["accn"]] = Filing(raw)
    return rows, parsed


def _submission_filings(paths: list[Path], cik: str) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if str(payload.get("cik", "")).zfill(10) != cik:
            continue
        recent = payload["filings"]["recent"]
        for index, form in enumerate(recent["form"]):
            if form not in {"10-Q", "10-K"} or recent["filingDate"][index] > REVIEWED_AS_OF:
                continue
            accession = recent["accessionNumber"][index]
            folder = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}"
            rows[recent["reportDate"][index]] = {
                "accession": accession,
                "form": form,
                "report_date": recent["reportDate"][index],
                "filed": recent["filingDate"][index],
                "accepted_at": recent["acceptanceDateTime"][index],
                "url": f"{folder}/{recent['primaryDocument'][index]}",
                "sha256": None,
            }
    return rows


def _day_after(value: str) -> str:
    return (date.fromisoformat(value) + timedelta(days=1)).isoformat()


def build_pin(ticker: str, args: argparse.Namespace) -> dict[str, Any]:
    issuer = ISSUERS[ticker]
    cik = issuer["cik"]
    fetched, parsed = _manifest_filings(args.filings, cik)
    by_end = {**_submission_filings(args.submissions, cik), **fetched}
    with zipfile.ZipFile(args.companyfacts_zip) as archive:
        raw_facts = archive.read(f"CIK{cik}.json")
    us_gaap = json.loads(raw_facts)["facts"]["us-gaap"]

    ends = issuer["ends"].split()
    quarters: list[dict[str, Any]] = []
    wanted: list[tuple[str, str, str]] = []
    for index, end in enumerate(ends[1:]):
        position = index % 4
        year_start = _day_after(ends[index - position])
        accession = by_end[end]["accession"]
        spec = {
            "fiscal_year": issuer["first_fiscal_year"] + index // 4,
            "fiscal_period": f"Q{position + 1}",
            "start": _day_after(ends[index]),
            "end": end,
            "accession": accession,
        }
        if position == 3:
            spec["fiscal_year_start"] = year_start
            spec["legs"] = [{key: leg[key] for key in ("accession", "start", "end")} for leg in quarters[-3:]]
            wanted.append((accession, year_start, end))
        else:
            wanted.append((accession, spec["start"], end))
        if position == 2:
            wanted.append((accession, year_start, end))
        quarters.append(spec)

    shown = quarters[-QUARTERS_SHOWN:]
    used = {spec["accession"] for spec in shown} | {leg["accession"] for spec in shown for leg in spec.get("legs", [])}
    facts = []
    for line in issuer["lines"]:
        for accession, start, end in wanted:
            if accession not in used or (parsed and accession not in parsed):
                continue
            printed = parsed[accession].read(line["tag"], start, end) if parsed else None
            reported = _companyfacts_value(us_gaap, line["tag"], accession, start, end)
            if printed is None and reported is None:
                continue
            value, caption, section = printed or (None, None, None)
            facts.append(
                {
                    "line_id": line["line_id"],
                    "accession": accession,
                    "start": start,
                    "end": end,
                    "statement_value": value,
                    "companyfacts_value": reported,
                    "caption": caption,
                    "section": section,
                }
            )
    return {
        "schema_id": PIN_SCHEMA_ID,
        "version": 1,
        "ticker": ticker,
        "cik": cik,
        "entity_name": issuer["entity_name"],
        "as_of": REVIEWED_AS_OF,
        "statement_text_available": bool(parsed),
        "lines": issuer["lines"],
        "quarters": shown[::-1],
        "filings": sorted(
            (row for row in by_end.values() if row["accession"] in used),
            key=lambda row: row["report_date"],
            reverse=True,
        ),
        "facts": facts,
        "caveats": issuer["caveats"] + COMMON_CAVEATS,
        "companyfacts": {"member": f"CIK{cik}.json", "sha256": hashlib.sha256(raw_facts).hexdigest()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--filings", type=Path, action="append", default=[])
    parser.add_argument("--submissions", type=Path, action="append", default=[])
    parser.add_argument("--companyfacts-zip", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_PIN_DIR)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for ticker in ISSUERS:
        pin = build_pin(ticker, args)
        (args.out / f"{ticker.lower()}.v1.json").write_text(json.dumps(pin, indent=1) + "\n", encoding="utf-8")
        print(f'    "{ticker}": "{pin_content_sha256(pin)}",')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
