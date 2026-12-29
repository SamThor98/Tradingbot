"""Position Intel research service: scoped caches and background jobs.

Every cached value is keyed by an :class:`IntelContext` (operator/tenant,
account, research configuration, model version, permission scope) plus the
security and the data timestamp. Caches are bounded LRUs. Research runs as
deduplicated background jobs on a bounded worker pool.
"""

from __future__ import annotations

import contextvars
import copy
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

LOG = logging.getLogger(__name__)

SECTIONS = ("overview", "conviction", "volatility", "options_setup", "covered_calls")
TABLES = ("conviction", "volatility", "options_setup", "covered_calls")

# Process-local salt: digests of credentials never leave memory in raw form.
_SALT = secrets.token_bytes(32)


def _env_int(key: str, default: int, lo: int, hi: int) -> int:
    try:
        value = int(os.environ.get(key, "") or default)
    except ValueError:
        value = default
    return max(lo, min(hi, value))


def digest(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return hmac.new(_SALT, raw, hashlib.sha256).hexdigest()


def _id_token_sub(raw: Any) -> str:
    token = str(raw or "").strip()
    parts = token.split(".")
    if len(parts) < 2:
        return ""
    try:
        import base64

        pad = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(pad.encode("ascii")))
    except (ValueError, json.JSONDecodeError, OSError):
        return ""
    if not isinstance(claims, dict):
        return ""
    return str(claims.get("sub") or "").strip()


def token_account_identity(payload: dict[str, Any] | None) -> str:
    """Stable brokerage identity: account subject, else refresh token. Never file bytes."""
    if not isinstance(payload, dict):
        return "absent"
    sub = _id_token_sub(payload.get("id_token"))
    if sub:
        return digest("sub", sub)
    refresh = str(payload.get("refresh_token") or "").strip()
    if refresh:
        return digest("refresh", refresh)
    return "unidentified"


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


@dataclass(frozen=True)
class IntelContext:
    """Isolation boundary for one caller. All fields are required."""

    operator: str
    account: str
    permission_scope: str
    research_config: str
    model_version: str

    def __post_init__(self) -> None:
        for name in ("operator", "account", "permission_scope", "research_config", "model_version"):
            if not str(getattr(self, name) or "").strip():
                raise ValueError(f"intel context requires {name}")

    def parts(self) -> tuple[str, ...]:
        return (self.operator, self.account, self.permission_scope, self.research_config, self.model_version)

    @property
    def scope_id(self) -> str:
        return digest("scope", *self.parts())[:24]


@dataclass(frozen=True)
class IntelCacheKey:
    context: IntelContext
    security: str
    data_timestamp: str

    @property
    def request_id(self) -> str:
        return request_identity(self.context, self.security)

    @property
    def key_id(self) -> str:
        return digest("key", *self.context.parts(), self.security, self.data_timestamp)[:24]


def request_identity(context: IntelContext, security: str) -> str:
    """Stable id for one research request within one isolation context."""
    return digest("request", *context.parts(), security)[:24]


class BoundedCache:
    """Thread-safe LRU with entry and approximate byte limits."""

    def __init__(self, max_entries: int, max_bytes: int | None = None) -> None:
        self.max_entries = max(1, max_entries)
        self.max_bytes = max_bytes
        self._lock = threading.RLock()
        self._data: OrderedDict[Any, tuple[Any, int]] = OrderedDict()
        self._bytes = 0
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, key: Any) -> Any | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                self.misses += 1
                return None
            self._data.move_to_end(key)
            self.hits += 1
            return item[0]

    def put(self, key: Any, value: Any, size: int = 0) -> bool:
        with self._lock:
            self.pop(key)
            if self.max_bytes is not None and size > self.max_bytes:
                return False
            self._data[key] = (value, size)
            self._bytes += size
            while len(self._data) > self.max_entries or (self.max_bytes is not None and self._bytes > self.max_bytes):
                _, (_, old) = self._data.popitem(last=False)
                self._bytes -= old
                self.evictions += 1
            return True

    def pop(self, key: Any) -> Any | None:
        with self._lock:
            item = self._data.pop(key, None)
            if item is None:
                return None
            self._bytes -= item[1]
            return item[0]

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._bytes = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._data),
                "max_entries": self.max_entries,
                "bytes": self._bytes,
                "hits": self.hits,
                "misses": self.misses,
                "evictions": self.evictions,
            }


@dataclass
class PayloadEntry:
    key: IntelCacheKey
    payload: dict[str, Any]
    stored_at: float
    generation: int
    job_id: str | None = None


class PayloadStore:
    """Completed research payloads, indexed by full key and by request id."""

    def __init__(self, max_entries: int = 128, max_bytes: int = 32 * 1024 * 1024) -> None:
        self._lock = threading.RLock()
        self._entries = BoundedCache(max_entries, max_bytes)
        self._latest = BoundedCache(max_entries)
        self._generation = 0

    def next_generation(self) -> int:
        with self._lock:
            self._generation += 1
            return self._generation

    def get(self, key: IntelCacheKey) -> PayloadEntry | None:
        with self._lock:
            return self._entries.get(key)

    def latest(self, context: IntelContext, security: str) -> PayloadEntry | None:
        rid = request_identity(context, security)
        with self._lock:
            key = self._latest.get(rid)
            if key is None or key.context != context or key.security != security:
                return None
            entry = self._entries.get(key)
            if entry is None:
                self._latest.pop(rid)
            return entry

    def put(self, entry: PayloadEntry) -> bool:
        rid = entry.key.request_id
        try:
            size = len(json.dumps(entry.payload, default=str))
        except (TypeError, ValueError):
            size = 0
        with self._lock:
            current_key = self._latest.get(rid)
            current = self._entries.get(current_key) if current_key is not None else None
            if current is not None and current.generation > entry.generation:
                return False
            if current_key is not None:
                self._entries.pop(current_key)
            if not self._entries.put(entry.key, entry, size):
                self._latest.pop(rid)
                return False
            self._latest.put(rid, entry.key)
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self._latest.clear()

    def stats(self) -> dict[str, int]:
        return self._entries.stats()


# --------------------------------------------------------------------------- #
# Shared analytical inputs and features
# --------------------------------------------------------------------------- #
def history_as_of(df: Any) -> str | None:
    try:
        stamp = df.index[-1]
        if hasattr(stamp, "isoformat"):
            return str(stamp.isoformat())
    except Exception:
        return None
    return None


def frame_digest(df: Any) -> str:
    import pandas as pd

    cols = [c for c in ("open", "high", "low", "close", "volume") if c in df.columns]
    hashed = pd.util.hash_pandas_object(df[cols], index=True).to_numpy()
    return hashlib.sha256(hashed.tobytes() + ",".join(cols).encode()).hexdigest()


def chain_as_of(chain: Any) -> str | None:
    if not isinstance(chain, dict):
        return None
    latest = 0.0
    call_map = chain.get("callExpDateMap")
    if not isinstance(call_map, dict):
        return None
    for strikes in call_map.values():
        if not isinstance(strikes, dict):
            continue
        for contracts in strikes.values():
            if not isinstance(contracts, list):
                continue
            for c in contracts:
                if isinstance(c, dict):
                    q = c.get("quoteTimeInLong")
                    if isinstance(q, (int, float)) and q > latest:
                        latest = float(q)
    return iso(latest / 1000.0) if latest > 0 else None


@dataclass
class InputRecord:
    value: Any
    fetched_at: float
    as_of: str | None
    provider: str | None = None
    fallback: bool = False
    reason: str | None = None


class FeatureCache:
    """Per-context memo of provider inputs and derived analytical rows."""

    def __init__(self, input_ttl_sec: int = 120, max_inputs: int = 96, max_features: int = 512) -> None:
        self.input_ttl_sec = input_ttl_sec
        self.inputs = BoundedCache(max_inputs, 96 * 1024 * 1024)
        self.features = BoundedCache(max_features)
        self._flight_lock = threading.Lock()
        self._flights: dict[Any, Future[Any]] = {}

    def _single_flight(self, key: Any, compute: Callable[[], Any]) -> tuple[Any, bool]:
        with self._flight_lock:
            fut = self._flights.get(key)
            owner = fut is None
            if fut is None:
                fut = Future()
                self._flights[key] = fut
        if not owner:
            return fut.result(), True
        try:
            value = compute()
            fut.set_result(value)
            return value, False
        except BaseException as exc:
            fut.set_exception(exc)
            raise
        finally:
            with self._flight_lock:
                self._flights.pop(key, None)

    def input(
        self,
        context: IntelContext,
        kind: str,
        ticker: str,
        fetch: Callable[[], InputRecord],
        *,
        refresh: bool,
    ) -> tuple[InputRecord, bool]:
        key = (context, kind, ticker)
        if not refresh:
            hit = self.inputs.get(key)
            if hit is not None and time.time() - hit.fetched_at < self.input_ttl_sec:
                return hit, True

        def _load() -> InputRecord:
            record = fetch()
            if record.as_of is not None or (kind == "chain" and record.value):
                size = _approx_size(record.value)
                self.inputs.put(key, record, size)
            return record

        return self._single_flight(("input", key), _load)

    def feature(self, context: IntelContext, kind: str, ticker: str, df: Any, compute: Callable[[], Any]) -> Any:
        stamp = f"{history_as_of(df)}|{frame_digest(df)}"
        key = (kind, IntelCacheKey(context, ticker, stamp))
        hit = self.features.get(key)
        if hit is not None:
            return copy.deepcopy(hit)

        def _compute() -> Any:
            value = compute()
            self.features.put(key, copy.deepcopy(value))
            return value

        value, _shared = self._single_flight(("feature", key), _compute)
        return copy.deepcopy(value)

    def clear(self) -> None:
        self.inputs.clear()
        self.features.clear()


def _approx_size(value: Any) -> int:
    try:
        if hasattr(value, "memory_usage"):
            return int(value.memory_usage(deep=True).sum())
        if isinstance(value, dict):
            contracts = int(value.get("numberOfContracts") or 0)
            return 4096 + contracts * 2048
    except Exception:
        return 65536
    return 65536


# --------------------------------------------------------------------------- #
# Research jobs
# --------------------------------------------------------------------------- #
def empty_sections(status: str = "pending") -> dict[str, dict[str, Any]]:
    return {name: {"status": status, "done": 0, "total": None} for name in SECTIONS}


def complete_sections(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    total = (payload.get("summary") or {}).get("positions")
    total = int(total) if isinstance(total, (int, float)) else len(payload.get("conviction") or [])
    return {name: {"status": "ready", "done": total, "total": total} for name in SECTIONS}


@dataclass
class IntelJob:
    request_id: str
    job_id: str
    context: IntelContext
    security: str
    refresh: bool
    generation: int
    created_at: float = field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    status: str = "queued"
    error: Exception | None = None
    result: PayloadEntry | None = None
    partial: dict[str, Any] = field(default_factory=dict)
    sections: dict[str, dict[str, Any]] = field(default_factory=empty_sections)
    sources: dict[str, Any] = field(default_factory=dict)
    timings: dict[str, float] = field(default_factory=dict)
    subscribers: set[str] = field(default_factory=set)
    waiters: int = 0
    revision: int = 0
    cancel_event: threading.Event = field(default_factory=threading.Event)
    done_event: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    future: Future[Any] | None = None
    contexts: list[IntelContext] = field(default_factory=list)
    compute: Callable[[], dict[str, Any]] | None = field(default=None, repr=False)
    wait_for: IntelJob | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.contexts = [self.context]

    @property
    def active(self) -> bool:
        return self.status in ("queued", "running")

    def cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def publish(
        self,
        payload: dict[str, Any] | None = None,
        sections: dict[str, dict[str, Any]] | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        with self.lock:
            if payload is not None:
                self.partial.update(copy.deepcopy(payload))
            if meta:
                self.partial["meta"] = {**self.partial.get("meta", {}), **meta}
            if sections:
                self.sections.update(copy.deepcopy(sections))
            self.revision += 1

    def snapshot(self) -> tuple[dict[str, Any], dict[str, Any]]:
        with self.lock:
            partial = copy.deepcopy(self.partial)
            end = self.finished_at or time.time()
            info = {
                "request_id": self.request_id,
                "job_id": self.job_id,
                "status": self.status,
                "revision": self.revision,
                "refresh": self.refresh,
                "queued_at": iso(self.created_at),
                "started_at": iso(self.started_at),
                "completed_at": iso(self.finished_at),
                "elapsed_ms": round((end - self.created_at) * 1000.0, 1),
                "sections": copy.deepcopy(self.sections),
            }
            if self.sources:
                partial.setdefault("meta", {})["sources"] = summarize_sources(self.sources)
        return partial, info


def summarize_sources(sources: dict[str, Any]) -> dict[str, Any]:
    from data_provenance import oldest_iso

    per = {k: dict(v) for k, v in (sources.get("securities") or {}).items()}
    rows = list(per.values())
    return {
        "account_fetched_at": sources.get("account_fetched_at"),
        "history_as_of": oldest_iso([r.get("history_as_of") for r in rows]),
        "history_fetched_at": oldest_iso([r.get("history_fetched_at") for r in rows]),
        "chain_as_of": oldest_iso([r.get("chain_as_of") for r in rows]),
        "chain_fetched_at": oldest_iso([r.get("chain_fetched_at") for r in rows]),
        "providers": sorted({str(r["history_provider"]) for r in rows if r.get("history_provider")}),
        "reused_inputs": sum(int(bool(r.get("history_reused"))) + int(bool(r.get("chain_reused"))) for r in rows),
        "securities": per,
    }


class IntelBusy(RuntimeError):
    """Raised when the bounded research queue is full."""


class IntelService:
    def __init__(
        self,
        *,
        ttl_sec: int = 300,
        stale_sec: int = 3600,
        job_workers: int | None = None,
        max_jobs: int | None = None,
        provider_workers: int | None = None,
        max_payloads: int | None = None,
    ) -> None:
        self.ttl_sec = ttl_sec
        self.stale_sec = max(ttl_sec, stale_sec)
        self.job_workers = job_workers or _env_int("POSITION_INTEL_JOB_WORKERS", 3, 1, 16)
        self.max_jobs = max_jobs or _env_int("POSITION_INTEL_MAX_JOBS", 16, 1, 256)
        self.provider_workers = provider_workers or _env_int("POSITION_INTEL_PROVIDER_WORKERS", 6, 1, 16)
        self.store = PayloadStore(max_payloads or _env_int("POSITION_INTEL_CACHE_ENTRIES", 128, 1, 4096))
        self.features = FeatureCache(input_ttl_sec=_env_int("POSITION_INTEL_INPUT_TTL_SEC", 120, 0, 3600))
        self._lock = threading.RLock()
        self._jobs: dict[str, IntelJob] = {}
        self._jobs_by_id: dict[str, IntelJob] = {}
        self._inflight = 0
        self._finished = BoundedCache(64)
        self._pending: list[IntelJob] = []
        self._running_by_operator: dict[str, int] = {}
        self._running = 0
        self._job_pool = ThreadPoolExecutor(max_workers=self.job_workers, thread_name_prefix="intel-job")
        self.provider_pool = ThreadPoolExecutor(max_workers=self.provider_workers, thread_name_prefix="intel-provider")

    def _operator_cap(self) -> int:
        return self.job_workers if self.job_workers <= 1 else self.job_workers - 1

    # ---- cache ---------------------------------------------------------- #
    def cached(self, context: IntelContext, security: str) -> tuple[PayloadEntry | None, str]:
        entry = self.store.latest(context, security)
        if entry is None:
            return None, "miss"
        age = time.time() - entry.stored_at
        if age < self.ttl_sec:
            return entry, "hit"
        if age < self.stale_sec:
            return entry, "stale"
        return None, "miss"

    # ---- jobs ----------------------------------------------------------- #
    def active_job(self, context: IntelContext, security: str) -> IntelJob | None:
        with self._lock:
            job = self._jobs.get(request_identity(context, security))
            return job if job is not None and job.active and not job.cancelled() else None

    def find_job(self, context: IntelContext, security: str, job_id: str) -> IntelJob | None:
        rid = request_identity(context, security)
        with self._lock:
            job = self._jobs.get(rid)
            if job is None or job.job_id != job_id:
                job = self._jobs_by_id.get(job_id) or self._finished.get(job_id)
            if job is None or context not in job.contexts or job.security != security:
                return None
            return job

    def attach(self, job: IntelJob, subscriber: str | None) -> None:
        with self._lock:
            self._attach(job, subscriber, False)

    def follow_account_refresh(self, job: IntelJob, prior: str, after: str) -> None:
        """Carry a job across a token refresh that the job itself performed."""
        from dataclasses import replace

        with self._lock:
            current = job.contexts[-1]
            if current.account != prior or prior == after:
                return
            moved = replace(current, account=after)
            job.contexts.append(moved)
            if self._jobs.get(job.request_id) is job:
                self._jobs.setdefault(request_identity(moved, job.security), job)

    def submit(
        self,
        context: IntelContext,
        security: str,
        compute: Callable[[], dict[str, Any]],
        *,
        refresh: bool = False,
        subscriber: str | None = None,
        waiter: bool = False,
    ) -> tuple[IntelJob, bool]:
        rid = request_identity(context, security)
        with self._lock:
            job = self._jobs.get(rid)
            if job is not None and job.active and not job.cancelled():
                if refresh and not job.refresh:
                    return self._submit_refresh_after(job, context, security, compute, subscriber, waiter)
                self._attach(job, subscriber, waiter)
                return job, True
            if self._inflight >= self.max_jobs:
                raise IntelBusy("position intel research queue is full; retry shortly")
            job = IntelJob(
                request_id=rid,
                job_id=uuid.uuid4().hex[:16],
                context=context,
                security=security,
                refresh=refresh,
                generation=self.store.next_generation(),
                compute=compute,
            )
            self._attach(job, subscriber, waiter)
            self._jobs[rid] = job
            self._jobs_by_id[job.job_id] = job
            self._inflight += 1
            self._enqueue(job)
            return job, False

    def _submit_refresh_after(
        self,
        prior: IntelJob,
        context: IntelContext,
        security: str,
        compute: Callable[[], dict[str, Any]],
        subscriber: str | None,
        waiter: bool,
    ) -> tuple[IntelJob, bool]:
        if self._inflight >= self.max_jobs:
            raise IntelBusy("position intel research queue is full; retry shortly")
        job = IntelJob(
            request_id=prior.request_id,
            job_id=uuid.uuid4().hex[:16],
            context=context,
            security=security,
            refresh=True,
            generation=self.store.next_generation(),
            compute=compute,
            wait_for=prior,
        )
        self._attach(job, subscriber, waiter)
        self._jobs_by_id[job.job_id] = job
        self._inflight += 1
        self._enqueue(job)
        return job, False

    def _enqueue(self, job: IntelJob) -> None:
        self._pending.append(job)
        self._dispatch()

    def _dispatch(self) -> None:
        cap = self._operator_cap()
        started: list[IntelJob] = []
        remaining: list[IntelJob] = []
        for job in self._pending:
            if job.cancelled():
                continue
            if job.wait_for is not None and job.wait_for.active and not job.wait_for.cancelled():
                remaining.append(job)
                continue
            operator = job.context.operator
            running = self._running_by_operator.get(operator, 0)
            if self._running >= self.job_workers or running >= cap:
                remaining.append(job)
                continue
            started.append(job)
            self._running += 1
            self._running_by_operator[operator] = running + 1
        self._pending = remaining
        for job in started:
            compute = job.compute or (lambda: {})
            job.future = self._job_pool.submit(self._run, job, compute)

    @staticmethod
    def _attach(job: IntelJob, subscriber: str | None, waiter: bool) -> None:
        if subscriber and len(job.subscribers) < 32:
            job.subscribers.add(subscriber)
        if waiter:
            job.waiters += 1

    def _run(self, job: IntelJob, compute: Callable[[], dict[str, Any]]) -> None:
        from core.position_intel import IntelCancelled

        token = _CURRENT.set(IntelRun(self, job))
        try:
            if job.cancelled():
                raise IntelCancelled("position intel research cancelled")
            if job.wait_for is not None:
                job.wait_for.done_event.wait()
            if job.cancelled():
                raise IntelCancelled("position intel research cancelled")
            with job.lock:
                job.status = "running"
                job.started_at = time.time()
            payload = compute()
            if job.cancelled():
                raise IntelCancelled("position intel research cancelled")
            entry = self._finalize(job, payload)
            self.store.put(entry)
            with self._lock:
                moved = job.contexts[-1]
            if moved != job.context:
                from dataclasses import replace

                key = replace(entry.key, context=moved)
                payload_moved = copy.deepcopy(entry.payload)
                payload_moved["meta"]["request_id"] = key.request_id
                self.store.put(replace(entry, key=key, payload=payload_moved))
            with job.lock:
                job.result = entry
                job.sections = complete_sections(entry.payload)
                job.status = "complete"
        except IntelCancelled as exc:
            with job.lock:
                job.error = exc
                job.status = "cancelled"
        except Exception as exc:
            LOG.warning("position intel job %s failed: %s", job.job_id, exc)
            with job.lock:
                job.error = exc
                job.status = "error"
        finally:
            _CURRENT.reset(token)
            with job.lock:
                job.finished_at = time.time()
                job.revision += 1
            with self._lock:
                self._inflight -= 1
                operator = job.context.operator
                self._running = max(0, self._running - 1)
                left = self._running_by_operator.get(operator, 1) - 1
                if left > 0:
                    self._running_by_operator[operator] = left
                else:
                    self._running_by_operator.pop(operator, None)
                self._release(job)
                self._finished.put(job.job_id, job)
                if job.refresh:
                    self._jobs[job.request_id] = job
                self._dispatch()
            job.done_event.set()

    def _release(self, job: IntelJob) -> None:
        for ctx in job.contexts:
            rid = request_identity(ctx, job.security)
            if self._jobs.get(rid) is job:
                del self._jobs[rid]
        for pending in self._pending:
            if pending.wait_for is job and pending.request_id not in self._jobs:
                self._jobs[pending.request_id] = pending

    def _finalize(self, job: IntelJob, payload: dict[str, Any]) -> PayloadEntry:
        out = copy.deepcopy(payload)
        meta = dict(out.get("meta") or {})
        now = time.time()
        meta.setdefault("computed_at", iso(now))
        with job.lock:
            sources = summarize_sources(job.sources) if job.sources else meta.get("sources")
        if not isinstance(sources, dict):
            sources = summarize_sources({})
        meta["sources"] = sources
        meta["model_version"] = job.context.model_version
        meta["request_id"] = job.request_id
        timings = {k: round(v, 2) for k, v in job.timings.items()}
        timings["research_ms"] = round((now - (job.started_at or job.created_at)) * 1000.0, 2)
        timings["queue_ms"] = round(((job.started_at or now) - job.created_at) * 1000.0, 2)
        meta["timings_ms"] = timings
        out["meta"] = meta
        stamp = sources.get("history_as_of") or sources.get("account_fetched_at") or meta.get("computed_at")
        key = IntelCacheKey(job.context, job.security, str(stamp or iso(now)))
        # Reused provider inputs age the entry from their original fetch time.
        stored_at = now
        if sources.get("reused_inputs"):
            for name in ("history_fetched_at", "chain_fetched_at"):
                raw = sources.get(name)
                if raw:
                    stored_at = min(stored_at, datetime.fromisoformat(raw).timestamp())
        return PayloadEntry(key=key, payload=out, stored_at=stored_at, generation=job.generation, job_id=job.job_id)

    def wait(self, job: IntelJob, timeout: float | None = None) -> PayloadEntry:
        try:
            if not job.done_event.wait(timeout):
                raise TimeoutError("position intel research timed out")
        finally:
            with self._lock:
                job.waiters = max(0, job.waiters - 1)
        if job.result is None:
            raise job.error or RuntimeError("position intel research produced no result")
        return job.result

    def cancel(self, context: IntelContext, request_id: str, job_id: str, subscriber: str | None) -> str:
        with self._lock:
            job = self._jobs.get(request_id)
            if job is None or job.job_id != job_id or context not in job.contexts:
                return "not_found"
            if subscriber:
                job.subscribers.discard(subscriber)
            elif job.subscribers:
                return "shared"
            if job.subscribers or job.waiters:
                return "detached"
            job.cancel_event.set()
            # Free the request id so a new request starts a fresh job.
            self._release(job)
            self._finished.put(job.job_id, job)
            self._pending = [pending for pending in self._pending if pending is not job]
            started = job.future is not None
            if (not started) or (job.future is not None and job.future.cancel()):
                self._inflight -= 1
                if started:
                    operator = job.context.operator
                    self._running = max(0, self._running - 1)
                    left = self._running_by_operator.get(operator, 1) - 1
                    if left > 0:
                        self._running_by_operator[operator] = left
                    else:
                        self._running_by_operator.pop(operator, None)
                with job.lock:
                    job.status = "cancelled"
                    job.finished_at = time.time()
                job.done_event.set()
                self._dispatch()
            return "cancelled"

    def reset(self) -> None:
        with self._lock:
            for job in self._jobs.values():
                job.cancel_event.set()
            self._jobs.clear()
            self._jobs_by_id.clear()
            self._pending.clear()
            self._running_by_operator.clear()
            self._running = 0
            self._finished.clear()
        self.store.clear()
        self.features.clear()

    def stats(self) -> dict[str, Any]:
        with self._lock:
            active = self._inflight
        return {
            "active_jobs": active,
            "max_jobs": self.max_jobs,
            "job_workers": self.job_workers,
            "provider_workers": self.provider_workers,
            "payloads": self.store.stats(),
            "inputs": self.features.inputs.stats(),
            "features": self.features.features.stats(),
        }


# --------------------------------------------------------------------------- #
# Per-run binding
# --------------------------------------------------------------------------- #
@dataclass
class IntelRun:
    service: IntelService
    job: IntelJob

    @property
    def context(self) -> IntelContext:
        return self.job.context

    def record_input(self, kind: str, ticker: str, record: InputRecord, reused: bool) -> None:
        with self.job.lock:
            row = self.job.sources.setdefault("securities", {}).setdefault(ticker, {})
            row[f"{kind}_as_of"] = record.as_of
            row[f"{kind}_fetched_at"] = iso(record.fetched_at)
            row[f"{kind}_reused"] = reused
            row[f"{kind}_provider"] = record.provider
            if record.fallback:
                row[f"{kind}_fallback"] = True
            if record.reason:
                row[f"{kind}_reason"] = record.reason

    def record_account(self, fetched_at: float) -> None:
        with self.job.lock:
            self.job.sources["account_fetched_at"] = iso(fetched_at)

    def add_timing(self, key: str, ms: float) -> None:
        with self.job.lock:
            self.job.timings[key] = self.job.timings.get(key, 0.0) + ms


_CURRENT: contextvars.ContextVar[IntelRun | None] = contextvars.ContextVar("position_intel_run", default=None)


def current_run() -> IntelRun | None:
    return _CURRENT.get()


@contextmanager
def bind_run(run: IntelRun) -> Iterator[IntelRun]:
    token = _CURRENT.set(run)
    try:
        yield run
    finally:
        _CURRENT.reset(token)


_SERVICE_LOCK = threading.Lock()
_SERVICE: IntelService | None = None


def get_service() -> IntelService:
    global _SERVICE
    with _SERVICE_LOCK:
        if _SERVICE is None:
            _SERVICE = IntelService()
        return _SERVICE
