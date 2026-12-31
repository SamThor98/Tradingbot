"""Pinned 2s10s Treasury spread from reviewed FRED DGS2 and DGS10 CSVs.

Read-only. Latest vintage, not PIT. No forward fill. Not TLT.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import stat
from pathlib import Path
from typing import Any

PREVIEW_ROOT = Path(__file__).resolve().parent
DATA_ROOT = PREVIEW_ROOT / "data" / "rate_driver"
CUTOFF = "2026-12-29"
WINDOW_START = "2026-09-01"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
SCHEMA_ID = "research_spread_2s10s_v1"
DGS2_SHA256 = "821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7"
DGS2_BYTES = 1362
DGS2_CLOCK = "2026-12-30T03:36:55.587210Z"
DGS10_SHA256 = "015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531"
DGS10_BYTES = 1363
DGS10_CLOCK = "2026-12-30T03:36:54.940318Z"
META_SHA256 = "3138a78f0c034c40c6d36ace6526d676acf890c75047a3ed7cbb4fc5a73f9285"
META_BYTES = 5647
DATE_DIGEST = "03b1a321c006b6e423353dae0c95470438544ff34b5b67ec094326b567bb94a0"
H15_EXPECTED = 81
PAIRED_VALID = 80
CONSECUTIVE_CHANGES = 79
MAX_READ = 8_192


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    if path.is_symlink() or stat.S_ISLNK(info.st_mode):
        return True
    attrs = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def closed_payload(*, status: str, reason: str, as_of: str | None) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": status,
        "reason": reason,
        "as_of": as_of,
        "authorized": False,
        "promotion": False,
        "tlt_proxy": False,
        "forward_fill": False,
        "latest_vintage_not_pit": True,
        "spread_bp": None,
        "prior_spread_bp": None,
        "signed_spread": "Unknown",
        "rows": [],
        "abspath_omitted": True,
    }


def canonical_file(name: str) -> Path | None:
    if name not in {"DGS2.csv", "DGS10.csv", "macro_metadata.json"}:
        return None
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    root = DATA_ROOT
    candidate = root / name
    try:
        if is_reparse(root) or is_reparse(candidate):
            return None
        resolved_root = root.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if (
        resolved.parent != resolved_root
        or not resolved.is_file()
        or is_reparse(resolved)
    ):
        return None
    return resolved


def bounded_read(path: Path, expected_bytes: int) -> bytes | None:
    if expected_bytes <= 0 or expected_bytes > MAX_READ:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(expected_bytes + 1)
    except OSError:
        return None
    if len(data) != expected_bytes:
        return None
    return data


def load_pinned(name: str, sha256: str, expected_bytes: int) -> bytes | None:
    path = canonical_file(name)
    if path is None:
        return None
    data = bounded_read(path, expected_bytes)
    if data is None or sha256_bytes(data) != sha256:
        return None
    return data


def parse_yields(raw: bytes, column: str) -> dict[str, float | None] | None:
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        return None
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0] != ["observation_date", column]:
        return None
    out: dict[str, float | None] = {}
    for row in rows[1:]:
        if len(row) != 2:
            return None
        stamp = row[0]
        if stamp in out:
            return None
        if row[1] == "":
            out[stamp] = None
            continue
        try:
            value = float(row[1])
        except ValueError:
            return None
        out[stamp] = value
    return out


def metadata_clocks_ok(raw: bytes) -> bool:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return False
    downloads = payload.get("downloads")
    if not isinstance(downloads, list):
        return False
    found = {"DGS2": False, "DGS10": False}
    pins = {
        "DGS2": (DGS2_SHA256, DGS2_BYTES, DGS2_CLOCK),
        "DGS10": (DGS10_SHA256, DGS10_BYTES, DGS10_CLOCK),
    }
    for row in downloads:
        if not isinstance(row, dict) or row.get("kind") != "csv":
            continue
        series = str(row.get("series_id") or "")
        if series not in pins:
            continue
        sha, nbytes, clock = pins[series]
        if (
            row.get("sha256") == sha
            and row.get("bytes") == nbytes
            and row.get("retrieved_at") == clock
            and row.get("ok") is True
        ):
            found[series] = True
    return found["DGS2"] and found["DGS10"]


def bp(value: float) -> int:
    return round(value * 100.0)


def signed_bp(value: int) -> str:
    return f"+{value} bp" if value > 0 else f"{value} bp"


def assemble_spread_2s10s(as_of: str | None = CUTOFF) -> dict[str, Any]:
    cutoff = CUTOFF if as_of in {None, ""} else str(as_of)
    if cutoff != CUTOFF:
        return closed_payload(status="invalid", reason="cutoff_mismatch", as_of=cutoff)
    dgs2_raw = load_pinned("DGS2.csv", DGS2_SHA256, DGS2_BYTES)
    dgs10_raw = load_pinned("DGS10.csv", DGS10_SHA256, DGS10_BYTES)
    meta_raw = load_pinned("macro_metadata.json", META_SHA256, META_BYTES)
    if dgs2_raw is None or dgs10_raw is None or meta_raw is None:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    if not metadata_clocks_ok(meta_raw):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    dgs2 = parse_yields(dgs2_raw, "DGS2")
    dgs10 = parse_yields(dgs10_raw, "DGS10")
    if dgs2 is None or dgs10 is None or list(dgs2) != list(dgs10):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    paired: list[dict[str, Any]] = []
    for stamp, left in dgs2.items():
        right = dgs10.get(stamp)
        if left is None or right is None:
            continue
        spread = bp(right - left)
        paired.append(
            {
                "date": stamp,
                "dgs2": left,
                "dgs10": right,
                "spread_bp": spread,
            }
        )
    dates = [row["date"] for row in paired]
    digest = sha256_bytes(("\n".join(dates) + "\n").encode("utf-8"))
    if (
        len(paired) != PAIRED_VALID
        or len(paired) - 1 != CONSECUTIVE_CHANGES
        or digest != DATE_DIGEST
    ):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    if dates[-1] != "2026-12-28" or "2026-12-29" in dgs2:
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    latest = paired[-1]
    prior = paired[-2]
    spreads = [int(row["spread_bp"]) for row in paired]
    min_bp = min(spreads)
    max_bp = max(spreads)
    min_dates = [row["date"] for row in paired if row["spread_bp"] == min_bp]
    max_dates = [row["date"] for row in paired if row["spread_bp"] == max_bp]
    if (
        latest["spread_bp"] != 19
        or prior["date"] != "2026-12-24"
        or prior["spread_bp"] != 19
        or paired[0]["spread_bp"] != 40
        or min_bp != 14
        or max_bp != 51
        or min_dates != ["2026-12-09", "2026-12-11", "2026-12-14"]
        or max_dates != ["2026-10-07"]
        or latest["dgs10"] != 5.04
        or latest["dgs2"] != 4.85
    ):
        return closed_payload(status="unavailable", reason="unavailable", as_of=CUTOFF)
    return {
        "schema_id": SCHEMA_ID,
        "status": "ok",
        "reason": None,
        "as_of": CUTOFF,
        "authorized": True,
        "promotion": False,
        "tlt_proxy": False,
        "forward_fill": False,
        "latest_vintage_not_pit": True,
        "h15_expected_through_cutoff": H15_EXPECTED,
        "paired_valid": PAIRED_VALID,
        "consecutive_changes": CONSECUTIVE_CHANGES,
        "date_digest": digest,
        "latest_date": latest["date"],
        "prior_date": prior["date"],
        "dgs10": latest["dgs10"],
        "dgs2": latest["dgs2"],
        "spread_bp": latest["spread_bp"],
        "prior_spread_bp": prior["spread_bp"],
        "change_bp": latest["spread_bp"] - prior["spread_bp"],
        "signed_spread": signed_bp(int(latest["spread_bp"])),
        "first_spread_bp": paired[0]["spread_bp"],
        "min_spread_bp": min_bp,
        "min_dates": min_dates,
        "max_spread_bp": max_bp,
        "max_dates": max_dates,
        "missing_cutoff_print": True,
        "sources": {
            "dgs2": {
                "sha256": DGS2_SHA256,
                "bytes": DGS2_BYTES,
                "retrieved_at": DGS2_CLOCK,
            },
            "dgs10": {
                "sha256": DGS10_SHA256,
                "bytes": DGS10_BYTES,
                "retrieved_at": DGS10_CLOCK,
            },
        },
        "caveats": [
            "Signed 2s10s is DGS10 minus DGS2 on the same valid FRED date.",
            "Latest vintage public FRED, not point-in-time.",
            "Missing H.15 dates stay missing. No forward fill.",
            "Not TLT. No promotion.",
        ],
        "abspath_omitted": True,
        "rows": paired,
    }
