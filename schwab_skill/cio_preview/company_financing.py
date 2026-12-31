"""Measured company financing from pinned local SEC companyfacts and submissions.

Read-only. No network, no .env, no operating-history derivation, no valuation.
Cutoff is original filed/accepted clocks through 2026-12-29. Missing, overlapping,
or restated facts stay unknown. Latest-vintage archives are not PIT certified.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import stat
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

SCHEMA_ID = "research_company_financing_v1"
REVIEWED_AS_OF = "2026-12-29"
ORIGINAL_TICKERS = ("AAPL", "NVDA", "CVX")
SEMICAP_TICKERS = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
REVIEWED_TICKERS = ORIGINAL_TICKERS + SEMICAP_TICKERS
from core.cio_evidence_paths import compact_dir as _compact_dir, companyfacts_zip as _companyfacts_zip, evidence_dir as _evidence_dir, validation_artifacts_dir as _val_dir
COMPANYFACTS_ZIP = _companyfacts_zip()
SUBMISSIONS_DIR = _val_dir() / "omega2" / "report93_company_operating_history" / "sec_submissions"
SEMICAP_FACTS_DIR = _evidence_dir("semicap_history") / "out" / "companyfacts"
SEMICAP_SUBMISSIONS_DIR = _evidence_dir("semicap_history") / "out" / "sec_submissions"
CIK_MAP = _compact_dir() / "cik_map.csv"
CIK_MAP_SHA256 = "737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953"
CIK_MAP_BYTES = 246697
MAX_ROWS = 8
MIN_ROWS = 4
MAX_MEMBER_BYTES = 16_000_000
MAX_SUBMISSIONS_BYTES = 8_000_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ACCEPTANCE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
ACCN_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
QUARTER_MIN_DAYS = 70
QUARTER_MAX_DAYS = 110

REVIEWED_PINS: dict[str, dict[str, Any]] = {
    "AAPL": {
        "cik": "0000320193",
        "submissions_sha256": "221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6",
        "submissions_bytes": 163474,
        "member_sha256": "f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad",
        "member_bytes": 3859564,
    },
    "NVDA": {
        "cik": "0001045810",
        "submissions_sha256": "eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71",
        "submissions_bytes": 159647,
        "member_sha256": "7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66",
        "member_bytes": 4146627,
    },
    "CVX": {
        "cik": "0000093410",
        "submissions_sha256": "de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76",
        "submissions_bytes": 158359,
        "member_sha256": "43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336",
        "member_bytes": 4868252,
    },
    "AMAT": {
        "cik": "0000006951",
        "submissions_sha256": "8828b860e4acf403ff26f24ed3b36b811c0cc141c00b96aecbf990842bac4cb2",
        "submissions_bytes": 159789,
        "member_sha256": "7113a5f5e94e1c64fc1e6ce049e0f938af9a6d324bd38b696d460c8ab678eacf",
        "member_bytes": 4637385,
        "identity": "symbol+name",
    },
    "LRCX": {
        "cik": "0000707549",
        "submissions_sha256": "98940affa0f846e923ced8dda46cd2a3cebfb0115c636ceecf4cc603d5819acf",
        "submissions_bytes": 165015,
        "member_sha256": "46289dd93caeb9cf61ad8a0884f51999549c8179f17ad7b0ef9bdadfe9aff626",
        "member_bytes": 4110780,
        "identity": "symbol+name",
    },
    "KLAC": {
        "cik": "0000319201",
        "submissions_sha256": "3eb76cfb6d67ca130730955560ed1710edb7a8a18e30a046c2b0a8d0d361a45f",
        "submissions_bytes": 159118,
        "member_sha256": "8ea6c6f7736584ef70736dfcaea371bcad8d442708a590ad93332f13cff9125f",
        "member_bytes": 4956605,
        "identity": "symbol+name",
    },
    "ACMR": {
        "cik": "0001680062",
        "submissions_sha256": "b1002c2bf4c398d64a01ff64071ad6bd28968a31c49cff4eaf10608f8083e3f9",
        "submissions_bytes": 100720,
        "member_sha256": "a8c14bb57c99cb5ee290961b9659da3e52e65d2b3c6107105a08636244ddddf1",
        "member_bytes": 2098361,
        "identity": "symbol+name",
    },
    "AEHR": {
        "cik": "0001040470",
        "submissions_sha256": "a99cad9ac1d51feb1e78c5090af51e8cfadac8cfc858bc2328e91bc32085498a",
        "submissions_bytes": 160340,
        "member_sha256": "2db889c59130bf07549930fcf6f0f38e3dc16ef4387c6f4668490c0c3de4fdf7",
        "member_bytes": 2724607,
        "identity": "sec_submissions_exact_ticker",
    },
}

CASH_CONCEPT = "CashAndCashEquivalentsAtCarryingValue"
EQUITY_CONCEPTS = (
    "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
)
OCF_CONCEPT = "NetCashProvidedByUsedInOperatingActivities"
CAPEX_CONCEPTS = (
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
)
DEBT_CONCEPTS = (
    "LongTermDebt",
    "LongTermDebtCurrent",
    "LongTermDebtNoncurrent",
    "CommercialPaper",
    "ShortTermBorrowings",
    "DebtCurrent",
)
LEASE_MIXED_DEBT_CONCEPTS = (
    "LongTermDebtAndCapitalLeaseObligations",
    "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def path_chain_plain(path: Path) -> bool:
    current = path
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        if current.exists() and is_reparse(current):
            return False
        if current.parent == current:
            break
        current = current.parent
    return True


def gregorian(value: Any) -> str | None:
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return parsed.isoformat() if parsed.isoformat() == value else None


def acceptance_ok(value: Any) -> str | None:
    if not isinstance(value, str) or not ACCEPTANCE_RE.fullmatch(value):
        return None
    return value


def finite_signed(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def closed_payload(
    *,
    ticker: str | None,
    as_of: str | None,
    status: str,
    reason: str | None,
    rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "read_only": True,
        "research_only": True,
        "promotion": False,
        "qualification": False,
        "status": status,
        "ticker": ticker or "",
        "as_of": as_of,
        "rows": rows or [],
        "reason": reason,
        "pit_eligible": False,
        "abspath_omitted": True,
    }


def _receipt(fact: dict[str, Any], source_sha256: str) -> dict[str, Any]:
    return {
        "accession": fact["accn"],
        "accepted_at": fact["accepted_at"],
        "filed": fact["filed"],
        "concept": fact["concept"],
        "unit": "USD",
        "value": fact["value"],
        "source_sha256": source_sha256,
    }


def load_cik_map(path: Path = CIK_MAP) -> dict[str, str] | None:
    if not path.is_file() or not path_chain_plain(path):
        return None
    data = path.read_bytes()
    if len(data) != CIK_MAP_BYTES or sha256_bytes(data) != CIK_MAP_SHA256:
        return None
    mapping: dict[str, str] = {}
    reader = csv.DictReader(data.decode("utf-8").splitlines())
    for row in reader:
        ticker = (
            str(row.get("code") or row.get("ticker") or row.get("symbol") or "")
            .strip()
            .upper()
        )
        cik = str(row.get("cik") or "").strip()
        if ticker and cik:
            mapping[ticker] = cik.zfill(10)
    return mapping


def load_submissions(path: Path, pin: dict[str, Any]) -> dict[str, Any] | None:
    if not path.is_file() or not path_chain_plain(path):
        return None
    data = path.read_bytes()
    if (
        len(data) != int(pin["submissions_bytes"])
        or sha256_bytes(data) != pin["submissions_sha256"]
    ):
        return None
    if len(data) > MAX_SUBMISSIONS_BYTES:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if str(payload.get("cik") or "").zfill(10) != pin["cik"]:
        return None
    return payload


def load_companyfacts_member(
    zip_path: Path, member: str, pin: dict[str, Any]
) -> tuple[dict[str, Any], str] | None:
    if not zip_path.is_file() or not path_chain_plain(zip_path):
        return None
    try:
        with zipfile.ZipFile(zip_path) as archive:
            info = archive.getinfo(member)
            if info.file_size > MAX_MEMBER_BYTES:
                return None
            data = archive.read(member)
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    digest = sha256_bytes(data)
    if len(data) != int(pin["member_bytes"]) or digest != pin["member_sha256"]:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    cik = str(payload.get("cik") or "").zfill(10)
    if cik != pin["cik"]:
        return None
    return payload, digest


def load_pinned_file(path: Path, sha256: str, nbytes: int) -> bytes | None:
    if not path.is_file() or not path_chain_plain(path):
        return None
    data = path.read_bytes()
    if len(data) != nbytes or sha256_bytes(data) != sha256:
        return None
    return data


def submissions_tickers(payload: dict[str, Any]) -> list[str]:
    raw = payload.get("tickers") or []
    if not isinstance(raw, list):
        return []
    tickers: list[str] = []
    for item in raw:
        ticker = str(item or "").strip().upper()
        if ticker and ticker not in tickers:
            tickers.append(ticker)
    return tickers


def submissions_dir_for(symbol: str, override: Path) -> Path:
    if override != SUBMISSIONS_DIR:
        return override
    if symbol in SEMICAP_TICKERS:
        return SEMICAP_SUBMISSIONS_DIR
    return SUBMISSIONS_DIR


def submission_index(payload: dict[str, Any], as_of: str) -> dict[str, dict[str, str]]:
    recent = (payload.get("filings") or {}).get("recent") or {}
    accessions = recent.get("accessionNumber") or []
    forms = recent.get("form") or []
    filed = recent.get("filingDate") or []
    report = recent.get("reportDate") or []
    accepted = recent.get("acceptanceDateTime") or []
    index: dict[str, dict[str, str]] = {}
    count = min(len(accessions), len(forms), len(filed), len(report), len(accepted))
    for i in range(count):
        form = str(forms[i] or "")
        if form not in {"10-Q", "10-K"}:
            continue
        accn = str(accessions[i] or "")
        filed_date = gregorian(filed[i])
        report_end = gregorian(report[i])
        accepted_at = acceptance_ok(accepted[i])
        if (
            not ACCN_RE.fullmatch(accn)
            or filed_date is None
            or report_end is None
            or accepted_at is None
        ):
            continue
        if filed_date > as_of or accepted_at[:10] > as_of or report_end > as_of:
            continue
        index[accn] = {
            "form": form,
            "filed": filed_date,
            "report_end": report_end,
            "accepted_at": accepted_at,
        }
    return index


def _usd_rows(facts: dict[str, Any], concept: str) -> list[dict[str, Any]]:
    units = ((facts.get(concept) or {}).get("units") or {}).get("USD") or []
    return units if isinstance(units, list) else []


def original_instant(
    facts: dict[str, Any],
    concept: str,
    filing: dict[str, str],
    accn: str,
) -> dict[str, Any] | None:
    hits: list[dict[str, Any]] = []
    for raw in _usd_rows(facts, concept):
        if not isinstance(raw, dict) or "start" in raw:
            continue
        if str(raw.get("accn") or "") != accn:
            continue
        if str(raw.get("form") or "") != filing["form"]:
            continue
        if gregorian(raw.get("end")) != filing["report_end"]:
            continue
        filed = gregorian(raw.get("filed"))
        if filed != filing["filed"]:
            continue
        value = finite_signed(raw.get("val"))
        if value is None:
            continue
        hits.append(
            {
                "concept": concept,
                "value": value,
                "accn": accn,
                "filed": filing["filed"],
                "accepted_at": filing["accepted_at"],
                "fp": str(raw.get("fp") or ""),
                "fy": raw.get("fy"),
            }
        )
    values = {item["value"] for item in hits}
    if len(values) != 1:
        return None
    return hits[0]


def original_quarter_duration(
    facts: dict[str, Any],
    concept: str,
    filing: dict[str, str],
    accn: str,
) -> dict[str, Any] | None:
    hits: list[dict[str, Any]] = []
    for raw in _usd_rows(facts, concept):
        if not isinstance(raw, dict) or "start" not in raw:
            continue
        if str(raw.get("accn") or "") != accn:
            continue
        if str(raw.get("form") or "") != filing["form"]:
            continue
        end = gregorian(raw.get("end"))
        start = gregorian(raw.get("start"))
        filed = gregorian(raw.get("filed"))
        if end != filing["report_end"] or start is None or filed != filing["filed"]:
            continue
        days = (date.fromisoformat(end) - date.fromisoformat(start)).days
        if days < QUARTER_MIN_DAYS or days > QUARTER_MAX_DAYS:
            continue
        value = finite_signed(raw.get("val"))
        if value is None:
            continue
        hits.append(
            {
                "concept": concept,
                "value": value,
                "accn": accn,
                "filed": filing["filed"],
                "accepted_at": filing["accepted_at"],
                "start": start,
                "end": end,
                "fp": str(raw.get("fp") or ""),
            }
        )
    values = {item["value"] for item in hits}
    if len(values) != 1:
        return None
    return hits[0]


def resolve_debt(
    facts: dict[str, Any], filing: dict[str, str], accn: str
) -> tuple[float | None, list[dict[str, Any]], str | None]:
    picked = {
        name: original_instant(facts, name, filing, accn) for name in DEBT_CONCEPTS
    }
    ltd = picked["LongTermDebt"]
    current = picked["LongTermDebtCurrent"]
    noncurrent = picked["LongTermDebtNoncurrent"]
    commercial = picked["CommercialPaper"]
    short_term = picked["ShortTermBorrowings"]
    debt_current = picked["DebtCurrent"]
    if ltd is not None and current is not None and noncurrent is not None:
        if ltd["value"] != current["value"] + noncurrent["value"]:
            return None, [], "debt_current_noncurrent_mismatch"
        used = [ltd, current, noncurrent]
        extra = 0.0
        extras: list[dict[str, Any]] = []
        if commercial is not None:
            extras.append(commercial)
            extra += commercial["value"]
        if short_term is not None:
            extras.append(short_term)
            extra += short_term["value"]
        if debt_current is not None:
            expected = current["value"] + extra
            if debt_current["value"] != expected:
                return None, [], "debt_overlap_or_ambiguous"
            used.append(debt_current)
        used.extend(extras)
        return ltd["value"] + extra, used, None
    lease_mixed = [
        item
        for concept in LEASE_MIXED_DEBT_CONCEPTS
        if (item := original_instant(facts, concept, filing, accn)) is not None
    ]
    if ltd is None and current is not None and noncurrent is not None:
        extra = 0.0
        extras = []
        if commercial is not None:
            extras.append(commercial)
            extra += commercial["value"]
        if short_term is not None:
            if short_term["value"] == current["value"]:
                return None, [], "debt_overlap_or_ambiguous"
            extras.append(short_term)
            extra += short_term["value"]
        used = [current, noncurrent]
        if debt_current is not None:
            expected = current["value"] + extra
            if debt_current["value"] != expected:
                return None, [], "debt_overlap_or_ambiguous"
            used.append(debt_current)
        used.extend(extras)
        return current["value"] + noncurrent["value"] + extra, used, None
    if (
        ltd is not None
        and current is None
        and noncurrent is None
        and commercial is None
        and short_term is None
        and debt_current is None
        and not lease_mixed
    ):
        return ltd["value"], [ltd], None
    return None, [], "debt_identity_incomplete"


def resolve_equity(
    facts: dict[str, Any], filing: dict[str, str], accn: str
) -> dict[str, Any] | None:
    parent = original_instant(facts, EQUITY_CONCEPTS[0], filing, accn)
    if parent is not None:
        return parent
    return original_instant(facts, EQUITY_CONCEPTS[1], filing, accn)


def resolve_capex(
    facts: dict[str, Any], filing: dict[str, str], accn: str
) -> dict[str, Any] | None:
    found = [
        item
        for concept in CAPEX_CONCEPTS
        if (item := original_quarter_duration(facts, concept, filing, accn)) is not None
    ]
    if not found:
        return None
    values = {item["value"] for item in found}
    if len(values) != 1:
        return None
    return found[0]


def fiscal_period_label(filing: dict[str, str], sample: dict[str, Any] | None) -> str:
    fp = str((sample or {}).get("fp") or "")
    fy = (sample or {}).get("fy")
    if fp and fy not in (None, ""):
        return f"{fy}{fp}"
    return filing["form"]


def build_row(
    facts: dict[str, Any],
    filing: dict[str, str],
    accn: str,
    source_sha256: str,
) -> dict[str, Any]:
    cash = original_instant(facts, CASH_CONCEPT, filing, accn)
    equity = resolve_equity(facts, filing, accn)
    debt_value, debt_facts, debt_reason = resolve_debt(facts, filing, accn)
    ocf = original_quarter_duration(facts, OCF_CONCEPT, filing, accn)
    capex = resolve_capex(facts, filing, accn)
    cash_usd = None if cash is None else cash["value"]
    equity_usd = None if equity is None else equity["value"]
    debt_usd = debt_value
    net_debt = None if debt_usd is None or cash_usd is None else debt_usd - cash_usd
    debt_equity = None
    if debt_usd is not None and equity_usd is not None and equity_usd > 0:
        debt_equity = debt_usd / equity_usd
    ocf_usd = None if ocf is None else ocf["value"]
    capex_usd = None if capex is None else capex["value"]
    fcf = None
    if (
        ocf is not None
        and capex is not None
        and ocf["accn"] == capex["accn"]
        and ocf["start"] == capex["start"]
        and ocf["end"] == capex["end"]
        and capex["value"] >= 0
    ):
        fcf = ocf["value"] - capex["value"]
    receipts: dict[str, list[dict[str, Any]]] = {
        "cash_usd": [],
        "debt_usd": [],
        "equity_usd": [],
        "operating_cash_flow_usd": [],
        "capex_usd": [],
    }
    if cash is not None:
        receipts["cash_usd"].append(_receipt(cash, source_sha256))
    for item in debt_facts:
        receipts["debt_usd"].append(_receipt(item, source_sha256))
    if equity is not None:
        receipts["equity_usd"].append(_receipt(equity, source_sha256))
    if ocf is not None:
        receipts["operating_cash_flow_usd"].append(_receipt(ocf, source_sha256))
    if capex is not None:
        receipts["capex_usd"].append(_receipt(capex, source_sha256))
    reasons = []
    if cash is None:
        reasons.append("cash_unmeasured")
    if debt_usd is None:
        reasons.append(debt_reason or "debt_unmeasured")
    if equity is None:
        reasons.append("equity_unmeasured")
    if ocf is None or capex is None:
        reasons.append("cash_flow_not_comparable_quarter")
    sample = cash or equity or (debt_facts[0] if debt_facts else None)
    return {
        "period_end": filing["report_end"],
        "fiscal_period": fiscal_period_label(filing, sample),
        "cash_usd": cash_usd,
        "debt_usd": debt_usd,
        "net_debt_usd": net_debt,
        "equity_usd": equity_usd,
        "debt_equity": debt_equity,
        "operating_cash_flow_usd": ocf_usd,
        "capex_usd": capex_usd,
        "free_cash_flow_usd": fcf,
        "receipts": receipts,
        "reason": None if not reasons else ",".join(reasons),
        "filed": filing["filed"],
        "accepted_at": filing["accepted_at"],
        "accession": accn,
        "form": filing["form"],
    }


def recent_original_filings(
    index: dict[str, dict[str, str]],
) -> list[tuple[str, dict[str, str]]]:
    rows = sorted(
        index.items(),
        key=lambda item: (item[1]["report_end"], item[1]["filed"]),
        reverse=True,
    )
    seen: set[str] = set()
    ordered: list[tuple[str, dict[str, str]]] = []
    for accn, filing in rows:
        if filing["report_end"] in seen:
            continue
        seen.add(filing["report_end"])
        ordered.append((accn, filing))
        if len(ordered) >= MAX_ROWS:
            break
    return ordered


def build_company_financing(
    ticker: str,
    as_of: str = REVIEWED_AS_OF,
    *,
    zip_path: Path = COMPANYFACTS_ZIP,
    submissions_dir: Path = SUBMISSIONS_DIR,
    cik_map_path: Path = CIK_MAP,
    pins: dict[str, dict[str, Any]] | None = None,
    require_pins: bool = True,
) -> dict[str, Any]:
    symbol = str(ticker or "").strip().upper()
    cutoff = gregorian(as_of)
    if not TICKER_RE.fullmatch(symbol):
        return closed_payload(
            ticker=None, as_of=None, status="invalid", reason="invalid_ticker"
        )
    if cutoff is None:
        return closed_payload(
            ticker=symbol, as_of=None, status="invalid", reason="invalid_as_of"
        )
    if cutoff != REVIEWED_AS_OF:
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="invalid",
            reason="as_of_must_be_fixed_cutoff",
        )
    reviewed = pins or REVIEWED_PINS
    if symbol not in reviewed:
        return closed_payload(
            ticker=symbol, as_of=cutoff, status="invalid", reason="ticker_not_reviewed"
        )
    pin = reviewed[symbol]
    mapping = load_cik_map(cik_map_path) if require_pins else None
    if require_pins:
        if mapping is None:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="cik_map_pin_mismatch",
            )
        mapped = mapping.get(symbol)
        if mapped is not None and mapped != pin["cik"]:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="cik_identity_mismatch",
            )
        if mapped is None and pin.get("identity") != "sec_submissions_exact_ticker":
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="cik_identity_mismatch",
            )
    member = f"CIK{pin['cik']}.json"
    sub_dir = submissions_dir_for(symbol, submissions_dir)
    submissions = load_submissions(sub_dir / member, pin) if require_pins else None
    facts_loaded = (
        load_companyfacts_member(zip_path, member, pin) if require_pins else None
    )
    if require_pins and symbol in SEMICAP_TICKERS:
        snapshot = load_pinned_file(
            SEMICAP_FACTS_DIR / member,
            str(pin["member_sha256"]),
            int(pin["member_bytes"]),
        )
        if snapshot is None or facts_loaded is None:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="companyfacts_pin_mismatch",
            )
        if sha256_bytes(snapshot) != facts_loaded[1]:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="companyfacts_snapshot_mismatch",
            )
    if not require_pins:
        sub_path = submissions_dir / member
        if not sub_path.is_file():
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="submissions_unavailable",
            )
        submissions = json.loads(sub_path.read_text(encoding="utf-8"))
        try:
            with zipfile.ZipFile(zip_path) as archive:
                raw = archive.read(member)
            facts_loaded = (json.loads(raw.decode("utf-8")), sha256_bytes(raw))
        except (
            OSError,
            KeyError,
            zipfile.BadZipFile,
            UnicodeError,
            json.JSONDecodeError,
        ):
            facts_loaded = None
    if submissions is None:
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="unavailable",
            reason="submissions_pin_mismatch",
        )
    if facts_loaded is None:
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="unavailable",
            reason="companyfacts_pin_mismatch",
        )
    if require_pins:
        tickers = submissions_tickers(submissions)
        if symbol not in tickers:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="submissions_ticker_mismatch",
            )
        if mapping is not None and mapping.get(symbol) is None and tickers != [symbol]:
            return closed_payload(
                ticker=symbol,
                as_of=cutoff,
                status="unavailable",
                reason="cik_identity_mismatch",
            )
    facts_payload, source_sha256 = facts_loaded
    us_gaap = (facts_payload.get("facts") or {}).get("us-gaap") or {}
    if not isinstance(us_gaap, dict):
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="unavailable",
            reason="companyfacts_unreadable",
        )
    index = submission_index(submissions, cutoff)
    filings = recent_original_filings(index)
    if len(filings) < MIN_ROWS:
        return closed_payload(
            ticker=symbol,
            as_of=cutoff,
            status="unavailable",
            reason="insufficient_original_quarters",
        )
    rows = [build_row(us_gaap, filing, accn, source_sha256) for accn, filing in filings]
    core_ok = all(
        row["cash_usd"] is not None
        and row["debt_usd"] is not None
        and row["equity_usd"] is not None
        for row in rows
    )
    status = "ok" if core_ok else "partial"
    reason = None if core_ok else "partial_measured_coverage"
    payload = closed_payload(
        ticker=symbol, as_of=cutoff, status=status, reason=reason, rows=rows
    )
    payload["source_pins"] = {
        "cik": pin["cik"],
        "companyfacts_member": member,
        "companyfacts_sha256": source_sha256,
        "submissions_sha256": pin["submissions_sha256"],
        "cik_map_sha256": CIK_MAP_SHA256,
        "abspath_omitted": True,
    }
    return payload
