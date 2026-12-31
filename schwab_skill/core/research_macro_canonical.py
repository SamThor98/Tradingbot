"""Macro releases read from a pinned local snapshot, plus the macro brief digest.

Five official releases: BEA GDP, BEA personal income and PCE, Federal Reserve
G.17 industrial production, the BLS Employment Cost Index, and BLS JOLTS.

Research-only and read-only. This module never opens a network connection.
``scripts/refresh_macro_canonical.py`` is the only code that downloads releases.
Reads fail closed with a reason when a file is missing, damaged, or published
after the requested date. Hashes in the manifest detect changed or damaged
files. They are not an independent review of the numbers.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from core.point_in_time import knowable_day

CANONICAL_SCHEMA_ID = "research_macro_canonical_v1"
BRIEF_SCHEMA_ID = "research_macro_brief_v1"
SOURCE_SCHEMA_ID = "macro_canonical_source_v1"
MANIFEST_SCHEMA_ID = "macro_canonical_manifest_v1"

EVIDENCE_DIR_ENV = "TRADINGBOT_CIO_MACRO_CANONICAL_DIR"
DEFAULT_EVIDENCE_DIR = Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "macro_canonical"
MANIFEST_NAME = "manifest.json"

# The reviewed brief exported on 2026-12-30. The pin is over canonical JSON, so
# line-ending changes do not break it and any changed value does.
PINNED_BRIEF_NAME = "MACRO_BRIEF_PUBLIC.json"
PINNED_BRIEF_SHA256 = "3a9213a20091505fe851e3098aa5310aa7c50a3fed72027bd68909f9d2ea2488"
PINNED_BRIEF_CUTOFF = "2026-12-29"

AUDIENCE_OPERATOR = "operator"
AUDIENCE_TENANT = "tenant"
VINTAGE = "latest_vintage_non_pit"
NEW_YORK = ZoneInfo("America/New_York")
MAX_FILE_BYTES = 1_000_000
FILE_ATTRIBUTE_REPARSE_POINT = 0x400

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

SECTIONS: tuple[tuple[str, str], ...] = (
    ("inflation_wages", "Inflation and wages"),
    ("labor", "Labor"),
    ("activity_demand", "Activity and demand"),
    ("rates_credit", "Rates and credit"),
)

CAVEATS: tuple[str, ...] = (
    "Latest vintage at retrieval. Not a point-in-time reconstruction.",
    "A release published after the as-of date is withheld.",
    "Unpublished or missing values stay Unknown. Nothing is imputed.",
    "Research context only. No forecast, trade signal, alpha claim, or promotion input.",
)


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    label: str
    agency: str
    section: str
    hosts: frozenset[str]
    indicators: Callable[[Mapping[str, Any]], list[dict[str, Any]]]


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def macro_canonical_dir() -> Path:
    """Snapshot directory: the env var when set, otherwise the repo-relative default."""
    raw = (os.environ.get(EVIDENCE_DIR_ENV) or "").strip()
    return Path(raw) if raw else DEFAULT_EVIDENCE_DIR


def canonical_sha256(value: Any) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def parse_as_of(value: Any) -> date | None:
    """Accept an exact YYYY-MM-DD string only."""
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _is_aware_timestamp(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _decimal(value: Any) -> Decimal | None:
    if not isinstance(value, str):
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _is_plain(path: Path, *, directory: bool) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode) or int(getattr(info, "st_file_attributes", 0) or 0) & FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    return stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)


def _read_json(path: Path, label: str) -> tuple[dict[str, Any] | None, str | None]:
    if not path.exists():
        return None, f"{label}_missing"
    if not _is_plain(path, directory=False):
        return None, f"{label}_invalid"
    try:
        with path.open("rb") as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
        if len(raw) > MAX_FILE_BYTES:
            return None, f"{label}_too_large"
        payload = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return None, f"{label}_unreadable"
    return (payload, None) if isinstance(payload, dict) else (None, f"{label}_invalid")


# --------------------------------------------------------------------------
# Indicators, computed from the stored release tables
# --------------------------------------------------------------------------


def _row_values(doc: Mapping[str, Any], label: str, group: str | None = None) -> list[str | None] | None:
    for row in doc["table"]["rows"]:
        if row["label"] == label and row["group"] == group:
            return list(row["values"])
    return None


def _change(horizon: str, value: Decimal | str | None, unit: str, basis: str) -> dict[str, Any]:
    return {
        "horizon": horizon,
        "value_printed": None if value is None else str(value),
        "unit": unit,
        "printed_or_derived": basis,
    }


def _indicator(
    indicator_id: str,
    name: str,
    value: str | None,
    unit: str,
    period: str,
    *,
    seasonal_adjustment: str,
    nominal_or_real: str,
    changes: list[dict[str, Any]] | None = None,
    preliminary: bool | None = None,
) -> dict[str, Any]:
    return {
        "id": indicator_id,
        "name": name,
        "value_printed": value,
        "unit": unit,
        "period": period,
        "seasonal_adjustment": seasonal_adjustment,
        "nominal_or_real": nominal_or_real,
        "printed_or_derived": "printed",
        "preliminary": preliminary,
        "changes": changes or [],
    }


def _gdp_indicators(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    if _row_values(doc, "Real GDP") is None:
        raise ValueError("Real GDP row missing")
    period = str(doc["table"]["columns"][-1]["period"])
    out = []
    for indicator_id, name, label, kind in (
        ("real_gdp_saar", "Real GDP", "Real GDP", "real"),
        ("current_dollar_gdp_saar", "Current-dollar GDP", "Current-dollar GDP", "nominal"),
        # Advance estimates do not include GDI, so this row can be Unknown.
        ("real_gdi_saar", "Real GDI", "Real GDI", "real"),
    ):
        values = _row_values(doc, label)
        prior = doc["facts"].get("prior_quarter_real_gdp_saar_pct") if label == "Real GDP" else None
        out.append(
            _indicator(
                indicator_id,
                name,
                values[-1] if values else None,
                "percent change, annual rate",
                period,
                seasonal_adjustment="SAAR",
                nominal_or_real=kind,
                changes=[_change("prior_quarter", prior, "percent change, annual rate", "printed")] if prior else None,
            )
        )
    return out


def _pce_indicators(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    period = str(doc["table"]["columns"][-1]["period"])
    facts = doc["facts"]
    out = []
    for indicator_id, label, kind, yoy_key in (
        ("pce_price_index_mom", "PCE price index", "price_index", "pce_price_yoy_pct"),
        (
            "core_pce_price_index_mom",
            "PCE price index excluding food and energy",
            "price_index",
            "core_pce_price_yoy_pct",
        ),
        ("real_pce_mom", "Real PCE", "real", None),
    ):
        values = _row_values(doc, label)
        if values is None:
            raise ValueError(f"{label} row missing")
        out.append(
            _indicator(
                indicator_id,
                label,
                values[-1],
                "percent, month over month",
                period,
                seasonal_adjustment="not restated in release table",
                nominal_or_real=kind,
                changes=[_change("yoy", facts.get(yoy_key), "percent", "printed")] if yoy_key else None,
            )
        )
    return out


def _eci_column(doc: Mapping[str, Any], prefix: str, contains: str) -> int:
    matches = [
        index
        for index, column in enumerate(doc["table"]["columns"])
        if str(column["group"]).startswith(prefix) and contains in str(column["group"])
    ]
    if not matches:
        raise ValueError(f"ECI column group missing: {prefix}")
    return matches[-1]


def _eci_indicators(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    quarter = _eci_column(doc, "3-month", ", seasonally adjusted")
    annual = _eci_column(doc, "12-month", "current dollar")
    group = "Civilian workers"
    compensation = _row_values(doc, "Compensation", group)
    wages = _row_values(doc, "Wages and salaries", group)
    if compensation is None or wages is None:
        raise ValueError("ECI civilian rows missing")
    columns = doc["table"]["columns"]
    return [
        _indicator(
            indicator_id,
            name,
            values[index],
            "percent change",
            str(columns[index]["period"]),
            seasonal_adjustment=adjustment,
            nominal_or_real="nominal",
        )
        for indicator_id, name, values, index, adjustment in (
            ("eci_civilian_compensation_3m_sa", "Civilian compensation, 3-month", compensation, quarter, "SA"),
            ("eci_civilian_compensation_12m_nsa", "Civilian compensation, 12-month", compensation, annual, "NSA"),
            ("eci_civilian_wages_12m_nsa", "Civilian wages and salaries, 12-month", wages, annual, "NSA"),
        )
    ]


def _month_shift(period: str, months: int) -> str:
    year, month = (int(part) for part in period.split("-"))
    index = year * 12 + month - 1 + months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _monthly_series(doc: Mapping[str, Any], label_prefix: str) -> dict[str, str | None]:
    for index, column in enumerate(doc["table"]["columns"]):
        if str(column["label"]).startswith(label_prefix):
            return {row["label"]: row["values"][index] for row in doc["table"]["rows"]}
    raise ValueError(f"{label_prefix} column missing")


def _difference(series: Mapping[str, str | None], period: str, months: int) -> Decimal | None:
    current, base = _decimal(series.get(period)), _decimal(series.get(_month_shift(period, -months)))
    return None if current is None or base is None else current - base


def _percent_change(series: Mapping[str, str | None], period: str, months: int) -> Decimal | None:
    current, base = _decimal(series.get(period)), _decimal(series.get(_month_shift(period, -months)))
    if current is None or base is None or base <= 0:
        return None
    return ((current / base - 1) * 100).quantize(Decimal("0.01"))


def _g17_indicators(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    period = str(doc["table"]["rows"][-1]["label"])
    index = _monthly_series(doc, "IP index")
    published_change = _monthly_series(doc, "IP percent change")
    utilization = _monthly_series(doc, "Capacity utilization")
    index_unit = next(str(c["label"]) for c in doc["table"]["columns"] if str(c["label"]).startswith("IP index"))
    return [
        _indicator(
            "g17_total_industry_ip",
            "Industrial production, total industry",
            index[period],
            index_unit.removeprefix("IP ").strip(),
            period,
            seasonal_adjustment="SA",
            nominal_or_real="real",
            changes=[
                _change("mom", published_change[period], "percent", "printed"),
                _change("yoy", _percent_change(index, period, 12), "percent", "derived from rounded index levels"),
            ],
        ),
        _indicator(
            "g17_total_industry_utilization",
            "Capacity utilization, total industry",
            utilization[period],
            "percent of capacity",
            period,
            seasonal_adjustment="SA",
            nominal_or_real="ratio",
            changes=[
                _change("mom", _difference(utilization, period, 1), "percentage points", "derived"),
                _change("yoy", _difference(utilization, period, 12), "percentage points", "derived"),
            ],
        ),
    ]


def _jolts_indicators(doc: Mapping[str, Any]) -> list[dict[str, Any]]:
    period = str(doc["table"]["rows"][-1]["label"])
    preliminary = period in (doc["facts"].get("preliminary_periods") or [])
    openings = _monthly_series(doc, "Job openings level")
    out = [
        _indicator(
            "jolts_job_openings_level",
            "Job openings",
            openings[period],
            "thousands",
            period,
            seasonal_adjustment="SA",
            nominal_or_real="count",
            preliminary=preliminary,
            changes=[
                _change("mom", _difference(openings, period, 1), "thousands", "derived"),
                _change("yoy", _percent_change(openings, period, 12), "percent", "derived"),
            ],
        )
    ]
    for indicator_id, name, prefix in (
        ("jolts_job_openings_rate", "Job openings rate", "Job openings rate"),
        ("jolts_quits_rate", "Quits rate", "Quits rate"),
    ):
        series = _monthly_series(doc, prefix)
        out.append(
            _indicator(
                indicator_id,
                name,
                series[period],
                "percent",
                period,
                seasonal_adjustment="SA",
                nominal_or_real="ratio",
                preliminary=preliminary,
                changes=[
                    _change("mom", _difference(series, period, 1), "percentage points", "derived"),
                    _change("yoy", _difference(series, period, 12), "percentage points", "derived"),
                ],
            )
        )
    return out


BEA_HOSTS = frozenset({"www.bea.gov", "bea.gov"})
FED_HOSTS = frozenset({"www.federalreserve.gov"})
BLS_HOSTS = frozenset({"www.bls.gov", "api.bls.gov"})

SOURCES: dict[str, SourceSpec] = {
    spec.source_id: spec
    for spec in (
        SourceSpec("bea_pce", "Personal income and PCE", "BEA", "inflation_wages", BEA_HOSTS, _pce_indicators),
        SourceSpec("bls_eci", "Employment Cost Index", "BLS", "inflation_wages", BLS_HOSTS, _eci_indicators),
        SourceSpec("bls_jolts", "Job openings and turnover", "BLS", "labor", BLS_HOSTS, _jolts_indicators),
        SourceSpec("fed_g17", "Industrial production (G.17)", "Fed", "activity_demand", FED_HOSTS, _g17_indicators),
        SourceSpec("bea_gdp", "Gross domestic product", "BEA", "activity_demand", BEA_HOSTS, _gdp_indicators),
    )
}

# Brief groups that only exist in the pinned 2026-12-30 brief: id -> (label, section).
PINNED_GROUPS: dict[str, tuple[str, str]] = {
    "inflation": ("Consumer prices (CPI)", "inflation_wages"),
    "ppi": ("Producer prices (PPI)", "inflation_wages"),
    "labor": ("Unemployment and participation", "labor"),
    "housing_final": ("Housing permits and starts", "activity_demand"),
    "retail": ("Retail and food services sales", "activity_demand"),
    "treasury_curve": ("Treasury yield curve", "rates_credit"),
    "fed_g19": ("Consumer credit (G.19)", "rates_credit"),
}


# --------------------------------------------------------------------------
# Snapshot validation and loading
# --------------------------------------------------------------------------


def _table_is_valid(table: Any) -> bool:
    if not isinstance(table, dict) or not isinstance(table.get("unit"), str):
        return False
    columns, rows = table.get("columns"), table.get("rows")
    if not isinstance(columns, list) or not isinstance(rows, list) or not columns or not rows:
        return False
    if not all(isinstance(column, dict) and {"label", "group", "period"} <= set(column) for column in columns):
        return False
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("label"), str) or "group" not in row:
            return False
        values = row.get("values")
        if not isinstance(values, list) or len(values) != len(columns):
            return False
        if any(value is not None and _decimal(value) is None for value in values):
            return False
    return True


def _receipt_is_valid(receipt: Any, hosts: frozenset[str]) -> bool:
    if not isinstance(receipt, dict):
        return False
    url = urlparse(str(receipt.get("url") or ""))
    fetched_at = receipt.get("fetched_at_utc")
    return (
        url.scheme == "https"
        and url.hostname in hosts
        and isinstance(receipt.get("bytes"), int)
        and bool(SHA256_RE.fullmatch(str(receipt.get("sha256") or "")))
        and _is_aware_timestamp(receipt.get("retrieved_at"))
        and (fetched_at is None or _is_aware_timestamp(fetched_at))
    )


def validate_source_document(doc: Any, source_id: str) -> str | None:
    """Return a reason code when a stored release cannot be trusted, else None."""
    spec = SOURCES[source_id]
    if not isinstance(doc, dict) or doc.get("schema_id") != SOURCE_SCHEMA_ID or doc.get("source_id") != source_id:
        return "source_schema_invalid"
    release, receipts = doc.get("release"), doc.get("receipts")
    if not isinstance(release, dict) or parse_as_of(release.get("publication_date")) is None:
        return "publication_date_invalid"
    next_release = release.get("next_release_date")
    if next_release is not None and parse_as_of(next_release) is None:
        return "next_release_date_invalid"
    if not isinstance(receipts, list) or not receipts or not all(_receipt_is_valid(r, spec.hosts) for r in receipts):
        return "source_receipt_invalid"
    source_url = doc.get("source_url")
    if source_url is not None and source_url != receipts[0].get("url"):
        return "source_receipt_invalid"
    fetched_at = doc.get("fetched_at_utc")
    if fetched_at is not None and not _is_aware_timestamp(fetched_at):
        return "source_receipt_invalid"
    as_of = doc.get("as_of")
    if as_of is not None and as_of != release.get("publication_date"):
        return "publication_date_invalid"
    content_sha256 = doc.get("content_sha256")
    if content_sha256 is not None and not SHA256_RE.fullmatch(str(content_sha256)):
        return "source_receipt_invalid"
    if not isinstance(doc.get("facts"), dict) or not _table_is_valid(doc.get("table")):
        return "source_table_invalid"
    try:
        spec.indicators(doc)
    except (ValueError, KeyError, IndexError, TypeError):
        return "source_rows_missing"
    return None


def load_manifest(evidence_dir: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not evidence_dir.exists():
        return None, "evidence_dir_missing"
    if not _is_plain(evidence_dir, directory=True):
        return None, "evidence_dir_invalid"
    manifest, reason = _read_json(evidence_dir / MANIFEST_NAME, "manifest")
    if manifest is None:
        return None, reason
    if manifest.get("schema_id") != MANIFEST_SCHEMA_ID or not isinstance(manifest.get("sources"), dict):
        return None, "manifest_invalid"
    return manifest, None


def load_source_document(
    evidence_dir: Path, manifest: Mapping[str, Any], source_id: str
) -> tuple[dict[str, Any] | None, str | None]:
    entry = manifest["sources"].get(source_id)
    if not isinstance(entry, dict):
        return None, "source_not_in_snapshot"
    doc, reason = _read_json(evidence_dir / f"{source_id}.json", "source_file")
    if doc is None:
        return None, reason
    if canonical_sha256(doc) != entry.get("payload_sha256"):
        return None, "source_hash_mismatch"
    reason = validate_source_document(doc, source_id)
    return (None, reason) if reason else (doc, None)


def _source_view(
    spec: SourceSpec, evidence_dir: Path, manifest: Mapping[str, Any] | None, reason: str | None, cutoff: date
) -> dict[str, Any]:
    view: dict[str, Any] = {
        "id": spec.source_id,
        "label": spec.label,
        "agency": spec.agency,
        "section": spec.section,
        "status": "unavailable",
        "reason": reason,
        "release": None,
        "newer_release_due": None,
        "receipts": [],
        "facts": {},
        "table": None,
        "indicators": [],
        "source_url": None,
        "fetched_at_utc": None,
        "as_of": None,
        "content_sha256": None,
        "payload_sha256": None,
    }
    if manifest is None:
        return view
    doc, view["reason"] = load_source_document(evidence_dir, manifest, spec.source_id)
    if doc is None:
        return view
    release = doc["release"]
    if release["publication_date"] > cutoff.isoformat():
        # Withhold every value, but say which release was held back.
        view["reason"] = "published_after_as_of"
        view["release"] = {"publication_date": release["publication_date"]}
        return view
    next_release = release.get("next_release_date")
    receipts = doc["receipts"]
    entry = manifest["sources"].get(spec.source_id) if isinstance(manifest.get("sources"), dict) else None
    view.update(
        {
            "status": "ok",
            "reason": None,
            "release": release,
            "newer_release_due": None if next_release is None else next_release <= cutoff.isoformat(),
            "receipts": receipts,
            "facts": doc["facts"],
            "table": doc["table"],
            "indicators": spec.indicators(doc),
            "source_url": doc.get("source_url") or receipts[0]["url"],
            "fetched_at_utc": doc.get("fetched_at_utc")
            or receipts[-1].get("fetched_at_utc")
            or receipts[-1]["retrieved_at"],
            "as_of": doc.get("as_of") or release["publication_date"],
            "content_sha256": doc.get("content_sha256") or receipts[-1]["sha256"],
            "payload_sha256": entry.get("payload_sha256") if isinstance(entry, dict) else None,
        }
    )
    return view


def _source_views(evidence_dir: Path, cutoff: date) -> list[dict[str, Any]]:
    manifest, reason = load_manifest(evidence_dir)
    return [_source_view(spec, evidence_dir, manifest, reason, cutoff) for spec in SOURCES.values()]


# --------------------------------------------------------------------------
# Payloads
# --------------------------------------------------------------------------


def _envelope(schema_id: str, *, as_of: str | None, audience: str) -> dict[str, Any]:
    authorized = audience == AUDIENCE_OPERATOR
    return {
        "schema_id": schema_id,
        "as_of": as_of,
        "audience": audience,
        "authorized": authorized,
        "authorization": "operator" if authorized else "not_authorized",
        "research_only": True,
        "read_only": True,
        "promotion": False,
        "alpha_claim": False,
        "profitability_claim": False,
        "causal_claim": False,
        "places_order": False,
        "fetches": False,
        "vintage": VINTAGE,
        "caveats": list(CAVEATS),
    }


def _gate(as_of: Any, audience: str, today: date | None) -> tuple[date | None, str | None, str]:
    """Return (cutoff, reason, status). No disk access happens before this passes."""
    if audience != AUDIENCE_OPERATOR:
        return None, "tenant_local_reads_forbidden", "unavailable"
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return None, "invalid_as_of", "invalid"
    if cutoff > (today or datetime.now(NEW_YORK).date()):
        return None, "as_of_in_future", "invalid"
    return cutoff, None, "ok"


def _coverage(items: list[dict[str, Any]]) -> tuple[str, str | None]:
    available = sum(1 for item in items if item["status"] == "ok")
    if available == len(items):
        return "ok", None
    if available:
        return "partial", "some_sources_unavailable"
    reasons = {str(item["reason"]) for item in items}
    return "unavailable", reasons.pop() if len(reasons) == 1 else "no_source_available"


def build_macro_canonical(
    as_of: Any, *, audience: str = AUDIENCE_TENANT, evidence_dir: Path | None = None, today: date | None = None
) -> dict[str, Any]:
    """Release tables and headline indicators for the five official sources."""
    cutoff, reason, status = _gate(as_of, audience, today)
    payload = _envelope(CANONICAL_SCHEMA_ID, as_of=cutoff.isoformat() if cutoff else None, audience=audience)
    sources = _source_views(evidence_dir or macro_canonical_dir(), cutoff) if cutoff else []
    if cutoff:
        status, reason = _coverage(sources)
    return {
        **payload,
        "status": status,
        "reason": reason,
        "sources": sources,
        "source_count": len(SOURCES),
        "available_count": sum(1 for source in sources if source["status"] == "ok"),
    }


def _canonical_group(view: Mapping[str, Any]) -> dict[str, Any]:
    release = view["release"] or {}
    receipts = view["receipts"]
    return {
        "id": view["id"],
        "label": view["label"],
        "section": view["section"],
        "basis": "canonical_release",
        "status": view["status"],
        "reason": view["reason"],
        "publication_date": release.get("publication_date"),
        "retrieved_at": receipts[-1]["retrieved_at"] if receipts else None,
        "source_url": receipts[0]["url"] if receipts else None,
        "newer_release_due": view["newer_release_due"],
        "rows": view["indicators"],
    }


def _pinned_printed(item: Mapping[str, Any], *, places: int | None = None) -> str | None:
    """The brief stores numbers or strings such as "748,738" and "+6.248279"."""
    value = item.get("value_printed", item.get("value"))
    number = None if value is None else _decimal(str(value).replace(",", ""))
    if number is None:
        return None
    if places is not None and -int(number.as_tuple().exponent) > places:
        number = round(number, places)
    return format(number, "f")


def _pinned_text(value: Any) -> str:
    return str(value or "not stated").replace("_", " ")


def _pinned_basis(value: Any) -> str:
    return "printed" if str(value).startswith(("printed", "published")) else "derived"


def _pinned_row(row: Mapping[str, Any]) -> dict[str, Any]:
    changes = []
    for horizon, change in (row.get("reported_change") or {}).items():
        basis = str(change.get("printed_or_derived"))
        entry = _change(
            horizon, _pinned_printed(change, places=2), _pinned_text(change.get("unit")), _pinned_basis(basis)
        )
        if change.get("significant") is False:
            entry["note"] = "not statistically significant"
        elif "not_official" in basis:
            entry["note"] = "not the official unadjusted year-over-year rate"
        changes.append(entry)
    preliminary = row.get("preliminary")
    return {
        "id": row["id"],
        "name": row["name"],
        "value_printed": _pinned_printed(row),
        "unit": row["unit"],
        "period": row["period"],
        "seasonal_adjustment": _pinned_text(row["seasonal_adjustment"]),
        "nominal_or_real": _pinned_text(row["nominal_or_real"]),
        "printed_or_derived": _pinned_basis(row["printed_or_derived"]),
        "preliminary": preliminary if isinstance(preliminary, bool) else None,
        "changes": changes,
    }


def _pinned_groups(evidence_dir: Path, cutoff: date) -> list[dict[str, Any]]:
    """The seven brief groups without a refreshable source, from the hash-pinned brief."""
    brief: dict[str, Any] | None = None
    if cutoff.isoformat() < PINNED_BRIEF_CUTOFF:
        reason: str | None = "before_pinned_brief_cutoff"
    else:
        brief, reason = _read_json(evidence_dir / PINNED_BRIEF_NAME, "pinned_brief")
        if brief is not None and canonical_sha256(brief) != PINNED_BRIEF_SHA256:
            brief, reason = None, "pinned_brief_hash_mismatch"
    by_id = {group["dataset_id"]: group for group in brief["source_groups"]} if brief else {}
    out = []
    for group_id, (label, section) in PINNED_GROUPS.items():
        group = by_id.get(group_id)
        clocks = group["clocks"] if group else {}
        published = (
            clocks.get("publication_release_utc")
            or clocks.get("publication_release_date")
            or clocks.get("publication_release_date_stated")
        )
        retrieved_at = clocks.get("retrieval_utc_end") or clocks.get("rendered_verified_at_utc")
        # With no stated release date, the feed-entry update or the download is the first proof it was public.
        known_on = knowable_day(published or clocks.get("entry_updated_utc_cutoff_date") or retrieved_at)
        group_reason = reason
        if group and (known_on is None or known_on > cutoff.isoformat()):
            group, group_reason = None, "published_after_as_of" if published else "publication_date_unverified"
        out.append(
            {
                "id": group_id,
                "label": label,
                "section": section,
                "basis": "pinned_brief_20261230",
                "status": "ok" if group else "unavailable",
                "reason": group_reason,
                "publication_date": str(published)[:10] if published else None,
                "retrieved_at": retrieved_at,
                "source_url": group["official_url"] if group else None,
                "newer_release_due": None,
                "rows": [_pinned_row(row) for row in group["rows"]] if group else [],
            }
        )
    return out


def build_macro_brief(
    as_of: Any, *, audience: str = AUDIENCE_TENANT, evidence_dir: Path | None = None, today: date | None = None
) -> dict[str, Any]:
    """One-page digest: five refreshable releases plus seven pinned brief groups."""
    cutoff, reason, status = _gate(as_of, audience, today)
    payload = _envelope(BRIEF_SCHEMA_ID, as_of=cutoff.isoformat() if cutoff else None, audience=audience)
    groups: list[dict[str, Any]] = []
    if cutoff:
        root = evidence_dir or macro_canonical_dir()
        groups = [_canonical_group(view) for view in _source_views(root, cutoff)] + _pinned_groups(root, cutoff)
        status, reason = _coverage(groups)
    return {
        **payload,
        "status": status,
        "reason": reason,
        "sections": [
            {"id": section_id, "title": title, "groups": [g for g in groups if g["section"] == section_id]}
            for section_id, title in SECTIONS
            if groups
        ],
        "group_count": len(SOURCES) + len(PINNED_GROUPS),
        "available_group_count": sum(1 for group in groups if group["status"] == "ok"),
        "row_count": sum(len(group["rows"]) for group in groups),
    }
