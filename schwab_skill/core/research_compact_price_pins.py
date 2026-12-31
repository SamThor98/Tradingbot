"""Versioned reviewed pins for local compact price files used by CIO studies.

Research-only. Reads one small JSON manifest that lives with the code (or an
operator-selected manifest named by TRADINGBOT_COMPACT_PIN_MANIFEST).
It never writes pins, never reads .env, and never adopts refreshed files
on its own.

Manifest v2 pins the canonical SHA-256 and row count of price rows on or before
each source's pinned_end_date. Routine daily appends after pinned_end_date pass
verification; any edit, deletion, or insertion of a historical close on or
before pinned_end_date fails closed with data_refreshed_reverify_required until
an operator re-verifies the refreshed files and publishes a new manifest version.
Manifest v1 (whole-file SHA-256 + byte length) remains supported when loaded
explicitly. A missing price file is reported as missing, not as a refresh.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

MANIFEST_SCHEMA_ID_V1 = "compact_price_pin_manifest_v1"
MANIFEST_SCHEMA_ID_V2 = "compact_price_pin_manifest_v2"
MANIFEST_SCHEMA_ID = MANIFEST_SCHEMA_ID_V2
MANIFEST_ENV = "TRADINGBOT_COMPACT_PIN_MANIFEST"
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parent / "pins" / "compact_price_pins.v2.json"
MAX_MANIFEST_BYTES = 64_000
MAX_PRICE_FILE_BYTES = 50_000_000
MAX_PRICE_ROWS = 50_000

PIN_OK = "ok"
PIN_REFRESHED = "data_refreshed_reverify_required"
PIN_MISSING = "price_file_missing"
PIN_MANIFEST_INVALID = "pin_manifest_invalid"
PIN_UNREVIEWED = "unreviewed_trusted_source"

REVERIFY_REASON = "data_refreshed_reverify_required"
REVERIFY_NOTICE = (
    "Data refreshed: a pinned compact price file no longer matches the reviewed "
    "pin manifest. Results stay closed until an operator re-verifies the refreshed "
    "files and publishes a new pin manifest version."
)

_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RELPATH_RE = re.compile(r"^(eod|eod_extra)/[A-Z][A-Z0-9.\-]{0,9}\.(parquet|csv)$")


@dataclass(frozen=True)
class PricePin:
    ticker: str
    relpath: str
    sha256: str
    bytes: int | None = None
    pinned_end_date: str | None = None
    row_count: int | None = None


@dataclass(frozen=True)
class PinManifest:
    version: int
    reviewed_as_of: str
    source: str
    pins: Mapping[str, PricePin]
    schema_id: str = MANIFEST_SCHEMA_ID_V2


@dataclass(frozen=True)
class PinCheck:
    state: str
    ticker: str
    manifest_version: int | None
    expected_sha256: str | None = None
    actual_sha256: str | None = None
    detail: str | None = None

    @property
    def ok(self) -> bool:
        return self.state == PIN_OK


class PinManifestError(ValueError):
    """The pin manifest is missing or malformed."""


def manifest_path() -> tuple[Path, str]:
    override = os.environ.get(MANIFEST_ENV, "").strip()
    if override:
        return Path(override), "operator_manifest"
    return DEFAULT_MANIFEST_PATH, "repo_manifest_v2"


def _normalize_iso_date(raw: Any) -> str | None:
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if isinstance(raw, date):
        return raw.isoformat()
    text = str(raw or "").strip()
    if not text:
        return None
    head = text[:10]
    if _DATE_RE.fullmatch(head):
        return head
    return None


def _normalize_close(raw: Any) -> float | None:
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val):
        return None
    return val


def hash_price_rows_up_to(
    rows: Sequence[tuple[Any, Any]] | Mapping[str, Any],
    end_date: str,
) -> tuple[str, int]:
    """Hash canonical (iso_date, close) rows with iso_date <= end_date."""
    items: list[tuple[str, float]] = []
    pairs = rows.items() if isinstance(rows, Mapping) else rows
    for raw_date, raw_close in pairs:
        iso = _normalize_iso_date(raw_date)
        if iso is None or iso > end_date:
            continue
        val = _normalize_close(raw_close)
        if val is None:
            continue
        items.append((iso, val))
    items.sort(key=lambda item: item[0])
    hasher = hashlib.sha256()
    for iso, val in items:
        hasher.update(f"{iso},{repr(val)}\n".encode("utf-8"))
    return hasher.hexdigest(), len(items)


def hash_price_file_up_to(path: Path, end_date: str) -> tuple[str, int] | None:
    """Read a compact CSV or Parquet price file and hash rows on or before end_date."""
    if not path.is_file():
        return None
    try:
        if path.stat().st_size > MAX_PRICE_FILE_BYTES:
            return None
        suffix = path.suffix.lower()
        rows: list[tuple[Any, Any]] = []
        if suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fieldnames = [str(name) for name in (reader.fieldnames or [])]
                close_name = "close" if "close" in fieldnames else "Close" if "Close" in fieldnames else None
                date_name = "date" if "date" in fieldnames else "Date" if "Date" in fieldnames else None
                if close_name is None or date_name is None:
                    return None
                for idx, row in enumerate(reader):
                    if idx >= MAX_PRICE_ROWS:
                        return None
                    rows.append((row.get(date_name), row.get(close_name)))
        elif suffix == ".parquet":
            import pandas as pd

            frame = pd.read_parquet(path)
            if len(frame) > MAX_PRICE_ROWS:
                return None
            if "date" not in frame.columns and "Date" not in frame.columns:
                frame = frame.reset_index()
            date_col = "date" if "date" in frame.columns else "Date" if "Date" in frame.columns else None
            if date_col is None and len(frame.columns) > 0:
                date_col = str(frame.columns[0])
            close_col = "close" if "close" in frame.columns else "Close" if "Close" in frame.columns else None
            if date_col is None or close_col is None:
                return None
            rows = list(zip(frame[date_col].tolist(), frame[close_col].tolist(), strict=False))
        else:
            return None
    except Exception:
        return None
    return hash_price_rows_up_to(rows, end_date)


def load_pin_manifest(path: Path | None = None) -> PinManifest:
    if path is None:
        path, source = manifest_path()
    else:
        source = "explicit_manifest"
    try:
        if not path.is_file():
            raise PinManifestError("pin_manifest_missing")
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            raise PinManifestError("pin_manifest_too_large")
        raw = json.loads(path.read_text(encoding="utf-8"))
    except PinManifestError:
        raise
    except (OSError, UnicodeError, ValueError) as exc:
        raise PinManifestError("pin_manifest_unreadable") from exc
    if not isinstance(raw, dict):
        raise PinManifestError("pin_manifest_schema_invalid")
    schema_id = raw.get("schema_id")
    if schema_id not in {MANIFEST_SCHEMA_ID_V1, MANIFEST_SCHEMA_ID_V2}:
        raise PinManifestError("pin_manifest_schema_invalid")
    version = raw.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise PinManifestError("pin_manifest_version_invalid")
    reviewed_as_of = raw.get("reviewed_as_of")
    if not isinstance(reviewed_as_of, str) or not _DATE_RE.fullmatch(reviewed_as_of):
        raise PinManifestError("pin_manifest_reviewed_as_of_invalid")
    sources = raw.get("sources")
    if not isinstance(sources, dict) or not sources:
        raise PinManifestError("pin_manifest_sources_invalid")
    pins: dict[str, PricePin] = {}
    for key, item in sources.items():
        ticker = str(key).strip().upper()
        if not ticker or not isinstance(item, dict):
            raise PinManifestError("pin_manifest_entry_invalid")
        relpath = item.get("relpath")
        sha = item.get("sha256")
        if not isinstance(relpath, str) or not _RELPATH_RE.fullmatch(relpath):
            raise PinManifestError("pin_manifest_relpath_invalid")
        if not isinstance(sha, str) or not _SHA_RE.fullmatch(sha):
            raise PinManifestError("pin_manifest_sha256_invalid")
        if schema_id == MANIFEST_SCHEMA_ID_V1:
            size = item.get("bytes")
            if isinstance(size, bool) or not isinstance(size, int) or size < 0:
                raise PinManifestError("pin_manifest_bytes_invalid")
            pins[ticker] = PricePin(ticker=ticker, relpath=relpath, sha256=sha, bytes=size)
        else:
            end_date = item.get("pinned_end_date")
            row_count = item.get("row_count")
            if not isinstance(end_date, str) or not _DATE_RE.fullmatch(end_date):
                raise PinManifestError("pin_manifest_end_date_invalid")
            if isinstance(row_count, bool) or not isinstance(row_count, int) or row_count < 1:
                raise PinManifestError("pin_manifest_row_count_invalid")
            pins[ticker] = PricePin(
                ticker=ticker,
                relpath=relpath,
                sha256=sha,
                pinned_end_date=end_date,
                row_count=row_count,
            )
    return PinManifest(
        version=version,
        reviewed_as_of=reviewed_as_of,
        source=source,
        pins=pins,
        schema_id=schema_id,
    )


def check_price_pin(
    ticker: str,
    provenance: Mapping[str, Any] | None,
    *,
    series_reason: str | None = None,
    manifest: PinManifest | None = None,
    price_rows: Sequence[tuple[Any, Any]] | Mapping[str, Any] | None = None,
    compact_dir: Path | None = None,
) -> PinCheck:
    """Compare one loaded price file with the active reviewed manifest."""
    symbol = str(ticker or "").strip().upper()
    if manifest is None:
        try:
            manifest = load_pin_manifest()
        except PinManifestError as exc:
            return PinCheck(PIN_MANIFEST_INVALID, symbol, None, detail=str(exc))
    if not isinstance(provenance, Mapping) or provenance.get("sha256") is None:
        reason = str(series_reason or PIN_MISSING)
        state = PIN_MISSING if reason == PIN_MISSING else "price_file_unavailable"
        return PinCheck(state, symbol, manifest.version, detail=reason)
    pin = manifest.pins.get(symbol)
    if pin is None:
        return PinCheck(PIN_UNREVIEWED, symbol, manifest.version)
    relpath = provenance.get("relpath")
    if relpath != pin.relpath:
        return PinCheck(
            PIN_REFRESHED,
            symbol,
            manifest.version,
            expected_sha256=pin.sha256,
            actual_sha256=str(provenance.get("sha256")),
            detail="relpath_mismatch",
        )
    if manifest.schema_id == MANIFEST_SCHEMA_ID_V1:
        actual_sha = str(provenance.get("sha256"))
        actual_bytes = provenance.get("bytes")
        bytes_differ = actual_bytes is not None and pin.bytes is not None and actual_bytes != pin.bytes
        if actual_sha != pin.sha256 or bytes_differ:
            return PinCheck(
                PIN_REFRESHED,
                symbol,
                manifest.version,
                expected_sha256=pin.sha256,
                actual_sha256=actual_sha,
            )
        return PinCheck(PIN_OK, symbol, manifest.version, expected_sha256=pin.sha256, actual_sha256=actual_sha)

    assert pin.pinned_end_date is not None
    computed: tuple[str, int] | None = None
    if price_rows is not None:
        computed = hash_price_rows_up_to(price_rows, pin.pinned_end_date)
    elif compact_dir is not None:
        computed = hash_price_file_up_to(compact_dir / pin.relpath, pin.pinned_end_date)
    elif isinstance(provenance.get("prefix_sha256"), str):
        computed = (
            str(provenance["prefix_sha256"]),
            int(provenance.get("prefix_row_count") or 0),
        )
    if computed is None:
        return PinCheck("price_file_unavailable", symbol, manifest.version, detail="price_rows_unavailable")
    actual_sha, actual_rows = computed
    if actual_sha != pin.sha256 or actual_rows != pin.row_count:
        return PinCheck(
            PIN_REFRESHED,
            symbol,
            manifest.version,
            expected_sha256=pin.sha256,
            actual_sha256=actual_sha,
            detail=f"rows={actual_rows} expected_rows={pin.row_count}",
        )
    return PinCheck(PIN_OK, symbol, manifest.version, expected_sha256=pin.sha256, actual_sha256=actual_sha)


def closed_reason_for(check: PinCheck) -> str:
    if check.state == PIN_REFRESHED:
        return REVERIFY_REASON
    if check.state == PIN_MISSING:
        return f"{check.ticker.lower()}_price_file_missing"
    if check.state == "price_file_unavailable":
        return str(check.detail or "price_file_unavailable")
    if check.state == PIN_MANIFEST_INVALID:
        return PIN_MANIFEST_INVALID
    return PIN_UNREVIEWED


def pin_fields(check: PinCheck | None, *, manifest_version: int | None = None) -> dict[str, Any]:
    """Payload fields describing the pin outcome."""
    if check is None or check.ok:
        return {
            "pin_state": PIN_OK,
            "reverify_required": False,
            "pin_manifest_version": check.manifest_version if check is not None else manifest_version,
        }
    fields: dict[str, Any] = {
        "pin_state": PIN_REFRESHED if check.state == PIN_REFRESHED else check.state,
        "reverify_required": check.state == PIN_REFRESHED,
        "pin_manifest_version": check.manifest_version,
        "pin_mismatches": [check.ticker],
    }
    if check.state == PIN_REFRESHED:
        fields["pin_notice"] = REVERIFY_NOTICE
        fields["pin_expected_sha256"] = check.expected_sha256
        fields["pin_actual_sha256"] = check.actual_sha256
    return fields


def manifest_summary() -> dict[str, Any]:
    try:
        manifest = load_pin_manifest()
    except PinManifestError as exc:
        return {"pin_manifest_version": None, "pin_manifest_error": str(exc)}
    return {
        "pin_manifest_version": manifest.version,
        "pin_manifest_reviewed_as_of": manifest.reviewed_as_of,
        "pin_manifest_source": manifest.source,
    }


def active_manifest_sources() -> dict[str, dict[str, Any]]:
    """Reviewed price pins from the active manifest, for renderer checks."""
    try:
        manifest = load_pin_manifest()
    except PinManifestError:
        return {}
    out: dict[str, dict[str, Any]] = {}
    for ticker, pin in manifest.pins.items():
        entry: dict[str, Any] = {"relpath": pin.relpath, "sha256": pin.sha256}
        if pin.bytes is not None:
            entry["bytes"] = pin.bytes
        if pin.pinned_end_date is not None:
            entry["pinned_end_date"] = pin.pinned_end_date
        if pin.row_count is not None:
            entry["row_count"] = pin.row_count
        out[ticker] = entry
    return out
