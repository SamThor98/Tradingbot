"""Append-only SHA-256 hash-chained JSONL for discretionary calls.

Research logging only. Never places orders. Verify the chain before every
append and fail closed on tampering. Cross-process locking serializes writers.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS = "0" * 64
SCHEMA = "discretionary_calls_v1"
LOCK_TIMEOUT_SEC = 15.0
LOCK_POLL_SEC = 0.05


class CallLedgerError(RuntimeError):
    """Chain, lock, or path error. Callers must fail closed."""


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


def read_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise CallLedgerError(f"line {lineno}: invalid JSON ({exc})") from exc
            if not isinstance(row, dict):
                raise CallLedgerError(f"line {lineno}: row is not an object")
            rows.append(row)
    return rows


def verify_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    prev = GENESIS
    for index, row in enumerate(rows, 1):
        if row.get("seq") != index:
            return {"ok": False, "error": f"seq mismatch at row {index}: {row.get('seq')}", "rows": len(rows)}
        if row.get("prev_hash") != prev:
            return {"ok": False, "error": f"prev_hash mismatch at seq {index}", "rows": len(rows)}
        expected = compute_row_hash(prev, row)
        if row.get("row_hash") != expected:
            return {"ok": False, "error": f"row_hash mismatch at seq {index}", "rows": len(rows)}
        prev = str(row["row_hash"])
    return {"ok": True, "rows": len(rows), "head_hash": prev}


def verify_file(path: Path) -> dict[str, Any]:
    try:
        rows = read_rows(path)
    except CallLedgerError as exc:
        return {"ok": False, "error": str(exc), "rows": 0, "head_hash": GENESIS}
    result = verify_rows(rows)
    result["path"] = str(path)
    return result


def head_hash(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return GENESIS
    return str(rows[-1]["row_hash"])


def _ensure_lock_byte(handle: Any) -> None:
    """Make sure the lock file has a byte without reading a locked region."""
    handle.seek(0, os.SEEK_END)
    if handle.tell() < 1:
        handle.write(b"0")
        handle.flush()
    handle.seek(0)


def _lock_exclusive(handle: Any) -> None:
    if os.name == "nt":
        import msvcrt

        deadline = time.monotonic() + LOCK_TIMEOUT_SEC
        while True:
            try:
                _ensure_lock_byte(handle)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise CallLedgerError("ledger_lock_timeout") from None
                time.sleep(LOCK_POLL_SEC)
    else:
        import fcntl

        deadline = time.monotonic() + LOCK_TIMEOUT_SEC
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise CallLedgerError("ledger_lock_timeout") from None
                time.sleep(LOCK_POLL_SEC)


def _unlock(handle: Any) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def ledger_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")
    deadline = time.monotonic() + LOCK_TIMEOUT_SEC
    handle = None
    while handle is None:
        try:
            handle = lock_path.open("a+b")
        except OSError:
            if time.monotonic() >= deadline:
                raise CallLedgerError("ledger_lock_timeout") from None
            time.sleep(LOCK_POLL_SEC)
    try:
        _lock_exclusive(handle)
        yield
    finally:
        _unlock(handle)
        handle.close()


class CallLedger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load_verified(self) -> list[dict[str, Any]]:
        rows = read_rows(self.path)
        check = verify_rows(rows)
        if not check["ok"]:
            raise CallLedgerError(f"refusing to append: {check['error']}")
        return rows

    def append(self, payload: dict[str, Any], rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        if rows is None:
            rows = self.load_verified()
        if "row_hash" in payload or "prev_hash" in payload or "seq" in payload:
            raise CallLedgerError("payload must not set seq, prev_hash, or row_hash")
        prev = head_hash(rows)
        row = dict(payload)
        row["schema"] = SCHEMA
        row["seq"] = len(rows) + 1
        row["prev_hash"] = prev
        row["row_hash"] = compute_row_hash(prev, row)
        line = canonical(row) + "\n"
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
        rows.append(row)
        return row

    def append_many(self, payloads: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = self.load_verified()
        written = []
        for payload in payloads:
            written.append(self.append(payload, rows))
        return written
