"""Atomic JSON cache helpers for SEC data streams."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from _io_utils import atomic_write_json

from .settings import cache_hours, safe_cache_path


def read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(path, payload, indent=2)


def envelope_path(root: Path, stream: str, key: str) -> Path:
    safe_key = "".join(ch for ch in key.upper() if ch.isalnum() or ch in {".", "-", "_"})
    return safe_cache_path(root, stream, f"{safe_key}.json")


def is_fresh(meta: dict[str, Any] | None, *, hours: float, now: float | None = None) -> bool:
    if not meta:
        return False
    fetched = float(meta.get("fetched_at") or 0)
    if fetched <= 0:
        return False
    ttl = float(hours) * 3600.0
    if not meta.get("ok", True):
        ttl = min(ttl, 15 * 60.0)
    stamp = now if now is not None else time.time()
    return (stamp - fetched) <= ttl


def load_stream(root: Path, stream: str, key: str, *, hours: float | None = None) -> dict[str, Any] | None:
    payload = read_json(envelope_path(root, stream, key))
    if payload is None:
        return None
    ttl = cache_hours() if hours is None else hours
    if not is_fresh(payload, hours=ttl):
        return payload if payload.get("status") == "ok" else None
    return payload


def store_stream(root: Path, stream: str, key: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = dict(payload)
    body.setdefault("fetched_at", time.time())
    write_json(envelope_path(root, stream, key), body)
    return body
