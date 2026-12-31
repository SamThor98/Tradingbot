"""Bounded in-memory single-flight memo for driver and industry studies.

Cache keys include the request cutoff, study parameters, resolved compact-root
identity, and the canonical selected source path plus SHA-256 of each local
file the adapter would read. Basename-only identity is not used: the same
bytes under higher-priority ``eod_extra`` replace ``eod`` provenance.

Only deterministic complete payloads are stored. Bound-hit, unreadable, and
unknown results are returned uncached. A source mutation during compute is
retried a bounded number of times; mixed payloads are never returned.
If identity cannot be established, compute does not run and the caller
receives ``source_identity_unavailable``. Observed identity change is
detected; this helper does not certify an immutable snapshot or ABA safety.
This helper never writes a disk cache, never fetches, and never fills gaps.
"""

from __future__ import annotations

import copy
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from core.driver_study_sources import _relpath, _resolve_bar_path, _sha256_file

LOG = logging.getLogger(__name__)

MAX_CACHE_ENTRIES = 8
MAX_INFLIGHT_KEYS = 8
MAX_IDENTITY_RETRIES = 2
FLIGHT_WAIT_SEC = 120.0
INFLIGHT_SLOT_WAIT_SEC = 120.0
SourceIdentity = tuple[str, tuple[tuple[str, str | None, str | None], ...]]


class _Flight:
    def __init__(self) -> None:
        self.event = threading.Event()
        self.payload: dict[str, Any] | None = None
        self.error: BaseException | None = None


class BoundedStudyMemo:
    """Process-local LRU memo with bounded distinct in-flight keys."""

    def __init__(
        self,
        *,
        max_entries: int = MAX_CACHE_ENTRIES,
        max_inflight: int = MAX_INFLIGHT_KEYS,
        flight_wait_sec: float = FLIGHT_WAIT_SEC,
        slot_wait_sec: float = INFLIGHT_SLOT_WAIT_SEC,
    ) -> None:
        self._max_entries = max(1, int(max_entries))
        self._max_inflight = max(1, int(max_inflight))
        self._flight_wait_sec = float(flight_wait_sec)
        self._slot_wait_sec = float(slot_wait_sec)
        self._cond = threading.Condition()
        self._entries: OrderedDict[tuple[Any, ...], dict[str, Any]] = OrderedDict()
        self._inflight: dict[tuple[Any, ...], _Flight] = {}

    def clear(self) -> None:
        with self._cond:
            self._entries.clear()
            self._cond.notify_all()

    def inflight_count(self) -> int:
        with self._cond:
            return len(self._inflight)

    def get_or_compute(
        self,
        key: tuple[Any, ...],
        compute: Callable[[], dict[str, Any]],
        *,
        identity_fn: Callable[[], SourceIdentity | None] | None = None,
        expected_identity: SourceIdentity | None = None,
        cacheable_fn: Callable[[dict[str, Any]], bool] | None = None,
        fail_closed_fn: Callable[[str], dict[str, Any]] | None = None,
        store_key_fn: Callable[[SourceIdentity], tuple[Any, ...]] | None = None,
    ) -> dict[str, Any]:
        cached = self._lookup(key)
        if cached is not None:
            return cached
        flight, leader, closed = self._join_or_lead(key, fail_closed_fn)
        if closed is not None:
            return closed
        if not leader:
            return self._wait_for_flight(flight, fail_closed_fn)
        assert flight is not None
        try:
            payload, store_identity = self._compute_stable(
                compute,
                identity_fn=identity_fn,
                expected_identity=expected_identity,
                fail_closed_fn=fail_closed_fn,
            )
            stored = copy.deepcopy(payload)
            keep = cacheable_fn(payload) if cacheable_fn is not None else True
            store_key = key
            if store_identity is not None and store_key_fn is not None:
                store_key = store_key_fn(store_identity)
            with self._cond:
                if keep and store_identity is not None:
                    self._entries[store_key] = stored
                    self._entries.move_to_end(store_key)
                    while len(self._entries) > self._max_entries:
                        self._entries.popitem(last=False)
                elif keep and identity_fn is None:
                    self._entries[key] = stored
                    self._entries.move_to_end(key)
                    while len(self._entries) > self._max_entries:
                        self._entries.popitem(last=False)
                flight.payload = stored
            return payload
        except BaseException as exc:
            flight.error = exc
            raise
        finally:
            flight.event.set()
            with self._cond:
                self._inflight.pop(key, None)
                self._cond.notify_all()

    def _lookup(self, key: tuple[Any, ...]) -> dict[str, Any] | None:
        with self._cond:
            hit = self._entries.get(key)
            if hit is None:
                return None
            self._entries.move_to_end(key)
            return copy.deepcopy(hit)

    def _join_or_lead(
        self,
        key: tuple[Any, ...],
        fail_closed_fn: Callable[[str], dict[str, Any]] | None,
    ) -> tuple[_Flight | None, bool, dict[str, Any] | None]:
        deadline = time.monotonic() + self._slot_wait_sec
        with self._cond:
            while True:
                hit = self._entries.get(key)
                if hit is not None:
                    self._entries.move_to_end(key)
                    return None, False, copy.deepcopy(hit)
                existing = self._inflight.get(key)
                if existing is not None:
                    return existing, False, None
                if len(self._inflight) < self._max_inflight:
                    flight = _Flight()
                    self._inflight[key] = flight
                    return flight, True, None
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    LOG.warning("Driver-study cache in-flight key bound reached")
                    if fail_closed_fn is not None:
                        return None, False, fail_closed_fn("inflight_key_bound")
                    return (
                        None,
                        False,
                        {
                            "ok": False,
                            "status": "unknown",
                            "reason": "inflight_key_bound",
                        },
                    )
                self._cond.wait(remaining)

    def _wait_for_flight(
        self,
        flight: _Flight | None,
        fail_closed_fn: Callable[[str], dict[str, Any]] | None,
    ) -> dict[str, Any]:
        if flight is None:
            if fail_closed_fn is not None:
                return fail_closed_fn("inflight_missing")
            return {"ok": False, "status": "unknown", "reason": "inflight_missing"}
        finished = flight.event.wait(self._flight_wait_sec)
        if not finished:
            LOG.warning("Driver-study cache waiter timed out")
            if fail_closed_fn is not None:
                return fail_closed_fn("inflight_wait_timeout")
            return {"ok": False, "status": "unknown", "reason": "inflight_wait_timeout"}
        if flight.error is not None:
            raise flight.error
        if flight.payload is None:
            if fail_closed_fn is not None:
                return fail_closed_fn("inflight_empty")
            return {"ok": False, "status": "unknown", "reason": "inflight_empty"}
        return copy.deepcopy(flight.payload)

    def _compute_stable(
        self,
        compute: Callable[[], dict[str, Any]],
        *,
        identity_fn: Callable[[], SourceIdentity | None] | None,
        expected_identity: SourceIdentity | None,
        fail_closed_fn: Callable[[str], dict[str, Any]] | None,
    ) -> tuple[dict[str, Any], SourceIdentity | None]:
        identity = expected_identity
        attempts = MAX_IDENTITY_RETRIES + 1
        for attempt in range(attempts):
            before = identity_fn() if identity_fn is not None else identity
            if identity_fn is not None and before is None:
                LOG.warning("Driver-study source identity unavailable before compute")
                return _fail_closed(fail_closed_fn, "source_identity_unavailable"), None
            payload = compute()
            if identity_fn is None:
                return payload, identity
            after = identity_fn()
            if after is None:
                LOG.warning("Driver-study source identity unavailable after compute")
                return _fail_closed(fail_closed_fn, "source_identity_unavailable"), None
            if after == before:
                return payload, after
            LOG.info(
                "Driver-study source identity changed during compute attempt %s",
                attempt + 1,
            )
            identity = after
        if fail_closed_fn is not None:
            return fail_closed_fn("source_identity_changed_during_compute"), None
        return {
            "ok": False,
            "status": "unknown",
            "reason": "source_identity_changed_during_compute",
        }, None


def _fail_closed(
    fail_closed_fn: Callable[[str], dict[str, Any]] | None,
    reason: str,
) -> dict[str, Any]:
    if fail_closed_fn is not None:
        return fail_closed_fn(reason)
    return {"ok": False, "status": "unknown", "reason": reason, "exposures": []}


def compact_dir_present(compact_dir: Path | str | None) -> bool:
    return compact_dir is not None and str(compact_dir).strip() != ""


def compact_source_identity(
    compact_dir: Path | str | None,
    tickers: Sequence[str],
) -> SourceIdentity | None:
    """Return resolved-root identity with canonical selected paths and SHA-256."""
    if compact_dir is None or str(compact_dir).strip() == "":
        return None
    try:
        root = Path(compact_dir).resolve()
    except OSError as exc:
        LOG.warning("Driver-study cache root resolve failed: %s", exc)
        return None
    rows: list[tuple[str, str | None, str | None]] = []
    seen: set[str] = set()
    for raw in tickers:
        symbol = str(raw or "").strip().upper()
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        try:
            path = _resolve_bar_path(root, symbol)
        except Exception as exc:
            LOG.warning("Driver-study cache path resolve failed for %s: %s", symbol, exc)
            return None
        if path is None:
            rows.append((symbol, None, None))
            continue
        try:
            digest = _sha256_file(path)
            relpath = _relpath(root, path)
        except OSError as exc:
            LOG.warning("Driver-study cache hash failed for %s: %s", symbol, exc)
            return None
        rows.append((symbol, relpath, digest))
    return (str(root), tuple(rows))
