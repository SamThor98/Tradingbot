"""Append-only SHA-256 hash-chained JSONL ledger. Research only. Never trades."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

GENESIS = "0" * 64
SCHEMA = "forward_ledger_v1"


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_row_hash(prev_hash: str, row_without_hash: dict[str, Any]) -> str:
    body = dict(row_without_hash)
    body.pop("row_hash", None)
    return sha256_text(prev_hash + "\n" + canonical(body))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class LedgerError(RuntimeError):
    pass


def read_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise LedgerError(f"line {lineno}: invalid JSON ({exc})") from exc
            if not isinstance(row, dict):
                raise LedgerError(f"line {lineno}: row is not an object")
            rows.append(row)
    return rows


def verify_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    prev = GENESIS
    for i, row in enumerate(rows, 1):
        if row.get("seq") != i:
            return {"ok": False, "error": f"seq mismatch at row {i}: {row.get('seq')}", "rows": len(rows)}
        if row.get("prev_hash") != prev:
            return {"ok": False, "error": f"prev_hash mismatch at seq {i}", "rows": len(rows)}
        expected = compute_row_hash(prev, row)
        if row.get("row_hash") != expected:
            return {"ok": False, "error": f"row_hash mismatch at seq {i}", "rows": len(rows)}
        prev = row["row_hash"]
    return {"ok": True, "rows": len(rows), "head_hash": prev}


def verify_file(path: Path) -> dict[str, Any]:
    try:
        rows = read_rows(path)
    except LedgerError as exc:
        return {"ok": False, "error": str(exc), "rows": 0}
    result = verify_rows(rows)
    result["path"] = str(path)
    return result


def head_hash(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return GENESIS
    return str(rows[-1]["row_hash"])


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load_verified(self) -> list[dict[str, Any]]:
        rows = read_rows(self.path)
        check = verify_rows(rows)
        if not check["ok"]:
            raise LedgerError(f"refusing to append: {check['error']}")
        return rows

    def append(self, payload: dict[str, Any], rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        if rows is None:
            rows = self.load_verified()
        if "row_hash" in payload or "prev_hash" in payload or "seq" in payload:
            raise LedgerError("payload must not set seq, prev_hash, or row_hash")
        prev = head_hash(rows)
        row = dict(payload)
        row["schema"] = SCHEMA
        row["seq"] = len(rows) + 1
        row["prev_hash"] = prev
        row["row_hash"] = compute_row_hash(prev, row)
        line = canonical(row) + "\n"
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
        rows.append(row)
        return row

    def append_many(self, payloads: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = self.load_verified()
        written = []
        for payload in payloads:
            written.append(self.append(payload, rows))
        return written
