#!/usr/bin/env python3
"""GET-only runtime benchmark for the local operator dashboard on https://127.0.0.1:8182.

Measures startup, cache-miss and warm latency, concurrent load, Intel background
completion, HTTP errors, transfer sizes, and server CPU and memory. It never
starts or restarts the dashboard and never stores response payloads or secrets.

Usage (from schwab_skill):
  python scripts/omega2_runtime_bench.py
  python scripts/omega2_runtime_bench.py --smoke --out validation_artifacts/omega2/runtime_bench_pre.json
  python scripts/omega2_runtime_bench.py --await-startup 120
"""

from __future__ import annotations

import argparse
import gzip
import http.client
import json
import math
import os
import socket
import ssl
import statistics
import sys
import threading
import time
import uuid
import zlib
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

import psutil

from webapp.local_auth import LOCAL_OPERATOR_KEY_PATH, configured_operator_secret

HOST = "127.0.0.1"
PORT = 8182
BASE_URL = f"https://{HOST}:{PORT}"
CERT_PATH = SKILL_DIR / "localhost.pem"
DEFAULT_OUT = Path("validation_artifacts/omega2/runtime_bench.json")
PROTECTED_OUTPUTS = {"apex_omega_runtime_bench.json"}
ACTOR = f"omega2-runtime-bench-{uuid.uuid4().hex[:8]}"
RUNTIME_HEADERS = ("x-runtime-tree", "x-runtime-build", "x-asset-version", "x-ui-contract")
INTEL_PATH = "/api/position-intel"
INTEL_ACTIVE = {"queued", "running"}
MISS_STATES = {"fresh", "pending"}
SETTLING_STATES = {"pending", "stale"}


@dataclass(frozen=True)
class Endpoint:
    name: str
    path: str
    cost: str = "cheap"  # cheap | heavy | broker
    settles: bool = False
    needs_identity: bool = False
    json_body: bool = True


ENDPOINTS: tuple[Endpoint, ...] = (
    Endpoint("health", "/api/health"),
    Endpoint("dashboard_html", "/", json_body=False),
    Endpoint("public_config", "/api/public-config"),
    Endpoint("runtime_contract", "/api/runtime-contract"),
    Endpoint("runtime_identity", "/api/runtime-identity", needs_identity=True),
    Endpoint("config_effective", "/api/config/effective", needs_identity=True),
    Endpoint("scan_status", "/api/scan/status", cost="heavy"),
    Endpoint("hub_summary", "/api/backtest-hub?view=summary", settles=True),
    Endpoint("hub_full", "/api/backtest-hub?view=full", settles=True),
    Endpoint("cockpit_market", "/api/cockpit/market"),
    Endpoint("government_news", "/api/government-news", settles=True),
    Endpoint("retest_status", "/api/retest-status", settles=True),
    Endpoint("deep_health", "/api/health/deep", settles=True),
    Endpoint("portfolio", "/api/portfolio", cost="broker"),
    Endpoint("position_intel", INTEL_PATH),
)
BY_NAME = {e.name: e for e in ENDPOINTS}
MIXED_LOAD = (
    "health",
    "hub_summary",
    "cockpit_market",
    "government_news",
    "retest_status",
    "deep_health",
    "scan_status",
)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _r(value: float | None, digits: int = 5) -> float | None:
    return None if value is None else round(float(value), digits)


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct / 100.0
    low = math.floor(rank)
    high = math.ceil(rank)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def latency_stats(values: list[float]) -> dict[str, Any]:
    n = len(values)
    out: dict[str, Any] = {
        "n": n,
        "min": _r(min(values)) if n else None,
        "mean": _r(statistics.fmean(values)) if n else None,
        "p50": _r(percentile(values, 50)),
        "p90": _r(percentile(values, 90)),
        "p95": _r(percentile(values, 95)),
        "p99": _r(percentile(values, 99)) if n >= 100 else None,
        "max": _r(max(values)) if n else None,
        "stdev": _r(statistics.stdev(values)) if n > 1 else None,
    }
    if n < 100:
        out["p99_note"] = "n<100; p99 not statistically meaningful"
    return out


def listener_pid(port: int = PORT) -> int | None:
    try:
        for conn in psutil.net_connections(kind="tcp"):
            if conn.status == psutil.CONN_LISTEN and conn.laddr and conn.laddr.port == port and conn.pid:
                return int(conn.pid)
    except (psutil.Error, OSError):
        pass
    return None


def resolve_secret(pid: int | None) -> tuple[str, str]:
    """Return (secret, source). The secret itself must never be logged."""
    if pid:
        try:
            env = psutil.Process(pid).environ()
        except (psutil.Error, OSError):
            env = {}
        for key, source in (
            ("WEB_API_KEY", "server_web_api_key"),
            ("WEB_LOCAL_OPERATOR_KEY", "server_local_operator_env"),
        ):
            value = (env.get(key) or "").strip()
            if value:
                return value, source
    secret = configured_operator_secret(create_local_file=False)
    if not secret:
        return "", "unset"
    if (os.getenv("WEB_API_KEY") or "").strip():
        return secret, "web_api_key"
    if (os.getenv("WEB_LOCAL_OPERATOR_KEY") or "").strip():
        return secret, "local_operator_env"
    return secret, "local_operator_file" if LOCAL_OPERATOR_KEY_PATH.exists() else "configured"


@dataclass
class Sample:
    endpoint: str
    status: int | None
    seconds: float
    ttfb: float | None = None
    transfer_bytes: int = 0
    decoded_bytes: int = 0
    encoding: str = "identity"
    ok: bool | None = None
    freshness: str | None = None
    cache_status: str | None = None
    error: str | None = None
    data: Any = field(default=None, repr=False)
    headers: dict[str, str] = field(default_factory=dict, repr=False)

    @property
    def failed(self) -> bool:
        return self.status is None or self.status >= 400 or self.ok is False or self.error is not None

    def public(self) -> dict[str, Any]:
        out = {
            "status": self.status,
            "ok": self.ok,
            "seconds": _r(self.seconds),
            "ttfb": _r(self.ttfb),
            "compressed_bytes": self.transfer_bytes,
            "decoded_bytes": self.decoded_bytes,
            "encoding": self.encoding,
            "freshness": self.freshness,
            "cache_status": self.cache_status,
        }
        if self.error:
            out["error"] = self.error
        return out


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _freshness(data: Any) -> tuple[str | None, str | None]:
    if not isinstance(data, dict):
        return None, None
    meta = _dict(data.get("meta"))
    fresh = data.get("freshness") or meta.get("freshness")
    cache = _dict(meta.get("cache"))
    cache_status = cache.get("status")
    if cache_status is None and isinstance(meta.get("cache_hit"), bool):
        cache_status = "hit" if meta["cache_hit"] else "miss"
    return (str(fresh) if fresh is not None else None), (str(cache_status) if cache_status is not None else None)


def classify(sample: Sample) -> str:
    if sample.failed:
        return "error"
    if sample.freshness == "stale" or sample.cache_status == "stale":
        return "stale_while_revalidate"
    if sample.cache_status == "miss" or sample.freshness in MISS_STATES:
        return "miss_background" if sample.freshness == "pending" else "miss"
    if sample.freshness == "cached" or sample.cache_status == "hit":
        return "hit"
    if sample.freshness == "error":
        return "cache_error"
    return "uncached"


class Client:
    """Keep-alive HTTPS client that can only issue GET requests."""

    def __init__(self, secret: str, timeout: float) -> None:
        self._secret = secret
        self.timeout = timeout
        self._local = threading.local()
        self._conns: list[http.client.HTTPSConnection] = []
        self._lock = threading.Lock()
        self.samples: list[tuple[str, Sample]] = []
        self.phase = "setup"
        self._ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE
        self._pinned = self._load_pin()
        self.tls_mode = "pinned_localhost_cert" if self._pinned else "loopback_unverified"

    @staticmethod
    def _load_pin() -> bytes | None:
        try:
            return ssl.PEM_cert_to_DER_cert(CERT_PATH.read_text(encoding="ascii"))
        except (OSError, ValueError):
            return None

    def redact(self, text: Any) -> str:
        value = str(text)
        if self._secret:
            value = value.replace(self._secret, "[redacted]")
        return value[:240]

    def _connect(self) -> http.client.HTTPSConnection:
        conn = http.client.HTTPSConnection(HOST, PORT, timeout=self.timeout, context=self._ctx)
        conn.connect()
        sock = conn.sock
        if self._pinned and sock.getpeercert(binary_form=True) != self._pinned:
            conn.close()
            raise ssl.SSLError("dashboard certificate does not match localhost.pem")
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        with self._lock:
            self._conns.append(conn)
        return conn

    def conn(self) -> http.client.HTTPSConnection:
        conn = getattr(self._local, "conn", None)
        if conn is None or conn.sock is None:
            conn = self._connect()
            self._local.conn = conn
        return conn

    def drop(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    def close(self) -> None:
        with self._lock:
            for conn in self._conns:
                conn.close()
            self._conns.clear()
        self._local.conn = None

    def get(
        self,
        endpoint: Endpoint | str,
        path: str | None = None,
        *,
        auth: bool = True,
        actor: str = ACTOR,
        keep: bool = False,
        record: bool = True,
    ) -> Sample:
        ep = endpoint if isinstance(endpoint, Endpoint) else Endpoint(endpoint, path or endpoint)
        target = path or ep.path
        headers = {"Accept": "application/json" if ep.json_body else "text/html", "Accept-Encoding": "gzip"}
        if auth and self._secret:
            headers["X-API-Key"] = self._secret
            headers["X-User"] = actor
        start = time.perf_counter()
        try:
            conn = self.conn()
            try:
                conn.request("GET", target, headers=headers)
                resp = conn.getresponse()
            except (http.client.RemoteDisconnected, ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                # An idle keep-alive socket may have been closed by the server.
                self.drop()
                start = time.perf_counter()
                conn = self.conn()
                conn.request("GET", target, headers=headers)
                resp = conn.getresponse()
            ttfb = time.perf_counter() - start
            raw = resp.read()
            elapsed = time.perf_counter() - start
        except (OSError, http.client.HTTPException) as exc:
            self.drop()
            sample = Sample(
                ep.name, None, time.perf_counter() - start, error=self.redact(f"{type(exc).__name__}: {exc}")
            )
            if record:
                self._record(sample)
            return sample

        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        encoding = (hdrs.get("content-encoding") or "identity").lower()
        sample = Sample(ep.name, resp.status, elapsed, ttfb, len(raw), len(raw), encoding)
        sample.headers = {k: hdrs[k] for k in RUNTIME_HEADERS if k in hdrs}
        try:
            if encoding == "gzip":
                body = gzip.decompress(raw)
            elif encoding == "deflate":
                body = zlib.decompress(raw)
            else:
                body = raw
            sample.decoded_bytes = len(body)
            if ep.json_body or resp.status >= 400:
                payload = json.loads(body) if body else {}
                if isinstance(payload, dict):
                    ok = payload.get("ok")
                    sample.ok = ok if isinstance(ok, bool) else None
                    data = payload.get("data")
                    sample.freshness, sample.cache_status = _freshness(data)
                    if sample.ok is False or resp.status >= 400:
                        sample.error = self.redact(
                            payload.get("error") or payload.get("detail") or f"HTTP {resp.status}"
                        )
                    if keep:
                        sample.data = data
        except (OSError, ValueError, zlib.error) as exc:
            sample.error = self.redact(f"decode failed: {type(exc).__name__}")
        if resp.status >= 400 and sample.error is None:
            sample.error = f"HTTP {resp.status}"
        if record:
            self._record(sample)
        return sample

    def _record(self, sample: Sample) -> None:
        with self._lock:
            self.samples.append((self.phase, sample))


class ResourceMonitor:
    """Samples CPU and memory of the dashboard server process."""

    def __init__(self, pid: int, interval: float = 0.25) -> None:
        self.proc = psutil.Process(pid)
        self.interval = interval
        self.cores = psutil.cpu_count() or 1
        self.series: list[tuple[float, float, int, str]] = []
        self.phases: dict[str, dict[str, Any]] = {}
        self.phase = "setup"
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="omega2-bench-monitor")

    def _cpu(self) -> float:
        t = self.proc.cpu_times()
        return t.user + t.system

    def cpu_seconds(self) -> float:
        return self._cpu()

    def _rss(self) -> int:
        return int(self.proc.memory_info().rss)

    def _run(self) -> None:
        last_t, last_c = time.perf_counter(), self._cpu()
        while not self._stop.wait(self.interval):
            try:
                now, cpu, rss = time.perf_counter(), self._cpu(), self._rss()
            except psutil.Error:
                return
            pct = 100.0 * (cpu - last_c) / max(now - last_t, 1e-6)
            self.series.append((now, pct, rss, self.phase))
            last_t, last_c = now, cpu

    def start(self) -> None:
        psutil.cpu_percent(None)
        self.t0, self.c0, self.r0 = time.perf_counter(), self._cpu(), self._rss()
        self._thread.start()

    @contextmanager
    def measure(self, name: str, client: Client) -> Iterator[None]:
        prev = self.phase
        self.phase = client.phase = name
        t0, c0, r0 = time.perf_counter(), self._cpu(), self._rss()
        try:
            yield
        finally:
            wall = time.perf_counter() - t0
            cpu = self._cpu() - c0
            r1 = self._rss()
            window = [s for s in self.series if s[3] == name]
            self.phases[name] = {
                "wall_seconds": _r(wall, 3),
                "cpu_seconds": _r(cpu, 3),
                "cpu_percent_one_core": _r(100.0 * cpu / max(wall, 1e-6), 1),
                "cpu_peak_percent_one_core": _r(max((s[1] for s in window), default=None), 1),
                "rss_start_mb": _r(r0 / 2**20, 1),
                "rss_end_mb": _r(r1 / 2**20, 1),
                "rss_peak_mb": _r(max([r0, r1, *(s[2] for s in window)]) / 2**20, 1),
            }
            self.phase = client.phase = prev

    def finish(self) -> dict[str, Any]:
        self._stop.set()
        self._thread.join(timeout=2)
        wall = time.perf_counter() - self.t0
        cpu = self._cpu() - self.c0
        rss = [self.r0, self._rss(), *(s[2] for s in self.series)]
        pcts = [s[1] for s in self.series]
        mem = self.proc.memory_info()
        return {
            "pid": self.proc.pid,
            "logical_cpus": self.cores,
            "sample_interval_seconds": self.interval,
            "samples": len(self.series),
            "wall_seconds": _r(wall, 3),
            "cpu_seconds": _r(cpu, 3),
            "cpu_percent_one_core_avg": _r(100.0 * cpu / max(wall, 1e-6), 1),
            "cpu_percent_machine_avg": _r(100.0 * cpu / max(wall, 1e-6) / self.cores, 2),
            "cpu_percent_one_core_p95": _r(percentile(pcts, 95), 1),
            "cpu_percent_one_core_peak": _r(max(pcts, default=None), 1),
            "rss_start_mb": _r(self.r0 / 2**20, 1),
            "rss_end_mb": _r(mem.rss / 2**20, 1),
            "rss_peak_mb": _r(max(rss) / 2**20, 1),
            "rss_process_lifetime_peak_mb": _r(getattr(mem, "peak_wset", mem.rss) / 2**20, 1),
            "private_mb": _r(getattr(mem, "private", mem.vms) / 2**20, 1),
            "threads": self.proc.num_threads(),
            "system_cpu_percent": psutil.cpu_percent(None),
            "phases": self.phases,
        }


def summarize(samples: list[Sample]) -> dict[str, Any]:
    good = [s for s in samples if not s.failed]
    out = latency_stats([s.seconds for s in good])
    out.update(
        {
            "requests": len(samples),
            "errors": len(samples) - len(good),
            "status_counts": dict(Counter(str(s.status) for s in samples)),
            "freshness_counts": dict(Counter(str(s.freshness) for s in samples)),
            "ttfb_p50": _r(percentile([s.ttfb for s in good if s.ttfb is not None], 50)),
            "compressed_bytes": int(statistics.median(s.transfer_bytes for s in good)) if good else None,
            "decoded_bytes": int(statistics.median(s.decoded_bytes for s in good)) if good else None,
            "encoding": Counter(s.encoding for s in good).most_common(1)[0][0] if good else None,
        }
    )
    if out["compressed_bytes"] and out["decoded_bytes"]:
        out["compression_ratio"] = _r(out["decoded_bytes"] / out["compressed_bytes"], 2)
    return out


def await_startup(timeout: float) -> tuple[int, float, bool]:
    """Wait for a new dashboard listener and return (pid, first_healthy_wall, observed_transition)."""
    original = listener_pid()
    deadline = time.monotonic() + timeout
    probe = Client("", 2.0)
    saw_down = original is None
    try:
        while time.monotonic() < deadline:
            pid = listener_pid()
            if pid is None:
                saw_down = True
            elif pid != original:
                sample = probe.get(BY_NAME["health"], auth=False, keep=True, record=False)
                if not sample.failed and isinstance(sample.data, dict) and sample.data.get("status") == "ok":
                    return pid, time.time(), saw_down
                saw_down = True
            time.sleep(0.05)
    finally:
        probe.close()
    raise SystemExit(f"No new dashboard listener became healthy on {BASE_URL} within {timeout:.0f}s")


def startup_report(pid: int, health: dict[str, Any], observed: tuple[float, bool] | None) -> dict[str, Any]:
    proc = psutil.Process(pid)
    created = proc.create_time()
    started_raw = health.get("started_at")
    started = datetime.fromisoformat(started_raw).timestamp() if isinstance(started_raw, str) else None
    out: dict[str, Any] = {
        "pid": pid,
        "process_created_at": _iso(created),
        "health_started_at": started_raw,
        "process_to_health_start_seconds": _r(started - created, 3) if started else None,
        "uptime_seconds_at_bench": health.get("uptime_seconds"),
        "observed_first_healthy_seconds": None,
        "note": (
            "process_to_health_start_seconds covers interpreter start and module import up to "
            "webapp.main._STARTUP_TIME. It is a lower bound on time to first healthy response. "
            "Use --await-startup before restarting the dashboard to observe the actual first response."
        ),
    }
    try:
        parent = proc.parent()
        if parent is not None and any("start_local_dashboard" in part for part in parent.cmdline()):
            launcher = parent.create_time()
            out["launcher_created_at"] = _iso(launcher)
            out["launcher_to_health_start_seconds"] = _r(started - launcher, 3) if started else None
    except (psutil.Error, OSError):
        pass
    if observed is not None:
        wall, transition = observed
        out["observed_first_healthy_at"] = _iso(wall)
        out["observed_first_healthy_seconds"] = _r(wall - created, 3)
        out["observed_transition"] = transition
    return out


def identity_report(health: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    identity = health.get("identity") if isinstance(health.get("identity"), dict) else None
    return {
        "runtime_content_hash": health.get("tree"),
        "revision": health.get("revision"),
        "tree": health.get("tree"),
        "uncommitted": health.get("uncommitted"),
        "app_version": health.get("version"),
        "identity": identity,
        "identity_schema": "omega2" if identity else "legacy",
        "response_headers": headers,
    }


def settle(client: Client, ep: Endpoint, first: Sample, timeout: float) -> dict[str, Any] | None:
    if not ep.settles or first.failed or first.freshness not in SETTLING_STATES:
        return None
    start = time.perf_counter()
    polls = 0
    last = first
    while time.perf_counter() - start < timeout:
        time.sleep(0.25)
        last = client.get(ep)
        polls += 1
        if last.failed or last.freshness not in SETTLING_STATES:
            break
    done = not last.failed and last.freshness not in SETTLING_STATES
    return {
        "from": first.freshness,
        "to": last.freshness,
        "settled": done,
        "seconds": _r(time.perf_counter() - start, 3),
        "polls": polls,
    }


def intel_url(**params: Any) -> str:
    return f"{INTEL_PATH}?{urlencode({k: v for k, v in params.items() if v is not None})}"


def intel_background(client: Client, timeout: float, poll: float, actor: str, legacy_refresh: bool) -> dict[str, Any]:
    ep = BY_NAME["position_intel"]
    subscriber = f"bench-{uuid.uuid4().hex[:12]}"

    def run(refresh: bool) -> dict[str, Any]:
        start = time.perf_counter()
        first = client.get(
            ep, intel_url(hydrate=1, refresh=1 if refresh else None, subscriber=subscriber), actor=actor, keep=True
        )
        result: dict[str, Any] = {"refresh": refresh, "initial": first.public(), "initial_cache": classify(first)}
        if first.failed or not isinstance(first.data, dict):
            result.update(mode="error", completed=False)
            return result
        research = first.data.get("research")
        if not isinstance(research, dict):
            result.update(
                mode="legacy_sync",
                completed=True,
                completion_seconds=_r(first.seconds, 3),
                polls=0,
                note="Server ignored hydrate=1 and answered synchronously.",
            )
            return result
        result["mode"] = "background"
        result["initial_status"] = research.get("status")
        job_id = research.get("job_id")
        sections: dict[str, float] = {}

        def track(info: dict[str, Any]) -> None:
            now = time.perf_counter() - start
            for name, sec in (info.get("sections") or {}).items():
                if isinstance(sec, dict) and sec.get("status") == "ready" and name not in sections:
                    sections[name] = round(now, 3)

        track(research)
        polls: list[Sample] = []
        last = first
        while research.get("status") in INTEL_ACTIVE and time.perf_counter() - start < timeout:
            time.sleep(poll)
            last = client.get(ep, intel_url(hydrate=1, job_id=job_id, subscriber=subscriber), actor=actor, keep=True)
            polls.append(last)
            if last.failed or not isinstance(last.data, dict):
                break
            research = last.data.get("research") or {}
            if research.get("job_id") != job_id:
                result["job_mismatch"] = True
                break
            track(research)
        elapsed = time.perf_counter() - start
        meta = _dict(_dict(last.data).get("meta"))
        status = research.get("status")
        completed = not last.failed and status == "complete" and not result.get("job_mismatch")
        result.update(
            {
                "completed": completed,
                "final_status": status if not last.failed else "error",
                "timed_out": not last.failed and status in INTEL_ACTIVE,
                "completion_seconds": _r(elapsed, 3),
                "server_elapsed_ms": research.get("elapsed_ms"),
                "polls": len(polls),
                "poll_interval_seconds": poll,
                "poll_latency": latency_stats([p.seconds for p in polls if not p.failed]),
                "section_ready_seconds": sections,
                "final": last.public(),
                "server_timings_ms": meta.get("timings_ms") if isinstance(meta.get("timings_ms"), dict) else None,
            }
        )
        return result

    primary = run(False)
    out: dict[str, Any] = {"primary": primary}
    already_done = primary.get("mode") == "background" and primary.get("initial_status") == "complete"
    legacy_cached = primary.get("mode") == "legacy_sync" and primary.get("initial_cache") != "miss"
    if already_done or (legacy_cached and legacy_refresh):
        out["forced_refresh"] = run(True)
    elif legacy_cached:
        primary["note"] += " The response came from cache, so no research completion was observed."
    out["measured"] = "forced_refresh" if "forced_refresh" in out else "primary"
    return out


def concurrent(client: Client, names: tuple[str, ...], workers: int, total: int) -> dict[str, Any]:
    started: list[float] = []
    barrier = threading.Barrier(workers, action=lambda: started.append(time.perf_counter()), timeout=30)
    counter = iter(range(total))
    lock = threading.Lock()

    def worker() -> list[Sample]:
        try:
            client.conn()
        except OSError:
            barrier.abort()
            raise
        barrier.wait()
        mine: list[Sample] = []
        while True:
            with lock:
                idx = next(counter, None)
            if idx is None:
                return mine
            mine.append(client.get(BY_NAME[names[idx % len(names)]]))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker) for _ in range(workers)]
        results = [s for f in futures for s in f.result()]
        wall = time.perf_counter() - started[0]
    per: dict[str, list[Sample]] = {}
    for s in results:
        per.setdefault(s.endpoint, []).append(s)
    return {
        "workers": workers,
        "requests": len(results),
        "wall_seconds": _r(wall, 3),
        "throughput_rps": _r(len(results) / max(wall, 1e-6), 2),
        "overall": summarize(results),
        "endpoints": {name: summarize(items) for name, items in per.items()},
    }


def error_report(client: Client) -> dict[str, Any]:
    failures = [(phase, s) for phase, s in client.samples if s.failed]
    grouped: Counter[tuple[str, str, str, str]] = Counter(
        (phase, s.endpoint, str(s.status), s.error or "") for phase, s in failures
    )
    return {
        "requests": len(client.samples),
        "status_counts": dict(Counter(str(s.status) for _, s in client.samples)),
        "http_errors": sum(1 for _, s in client.samples if s.status is not None and s.status >= 400),
        "transport_errors": sum(1 for _, s in client.samples if s.status is None),
        "envelope_errors": sum(1 for _, s in client.samples if s.ok is False and (s.status or 0) < 400),
        "failures": [
            {"phase": p, "endpoint": e, "status": st, "error": err, "count": n}
            for (p, e, st, err), n in grouped.items()
        ],
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke", action="store_true", help="Short run with small sample counts.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSON path, relative to schwab_skill.")
    ap.add_argument("--warm", type=int, help="Warm samples per cheap endpoint (default 60).")
    ap.add_argument("--heavy-warm", type=int, help="Warm samples for large-payload endpoints (default 20).")
    ap.add_argument("--broker-warm", type=int, help="Warm samples for broker-backed endpoints (default 10).")
    ap.add_argument("--workers", type=int, help="Concurrent workers for the mixed workload (default 8).")
    ap.add_argument("--concurrent-requests", type=int, help="Requests in the mixed workload (default 200).")
    ap.add_argument("--timeout", type=float, default=90.0, help="Per-request timeout in seconds.")
    ap.add_argument("--settle-timeout", type=float, help="Max wait for stale or pending caches.")
    ap.add_argument("--intel-timeout", type=float, default=120.0, help="Max wait for Intel background completion.")
    ap.add_argument("--intel-poll", type=float, default=0.1, help="Intel poll interval in seconds.")
    ap.add_argument("--skip-intel", action="store_true", help="Skip Intel background and warm measurements.")
    ap.add_argument(
        "--legacy-intel-refresh",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Force refresh=1 when a legacy server answers Intel from cache (default on for full runs).",
    )
    ap.add_argument(
        "--await-startup", type=float, default=0.0, help="Wait up to N seconds for a new dashboard process."
    )
    ap.add_argument("--idle-seconds", type=float, help="Idle CPU baseline window.")
    args = ap.parse_args(argv)
    defaults = (
        {
            "warm": 5,
            "heavy_warm": 3,
            "broker_warm": 3,
            "legacy_intel_refresh": False,
            "workers": 4,
            "concurrent_requests": 28,
            "settle_timeout": 5.0,
            "idle_seconds": 1.0,
        }
        if args.smoke
        else {
            "warm": 60,
            "heavy_warm": 20,
            "broker_warm": 10,
            "legacy_intel_refresh": True,
            "workers": 8,
            "concurrent_requests": 200,
            "settle_timeout": 20.0,
            "idle_seconds": 3.0,
        }
    )
    for key, value in defaults.items():
        if getattr(args, key) is None:
            setattr(args, key, value)
    if min(args.warm, args.heavy_warm, args.broker_warm, args.workers, args.concurrent_requests) < 1:
        ap.error("sample and worker counts must be positive")
    return args


def log(msg: str) -> None:
    print(f"[omega2-bench] {msg}", flush=True)


def run(args: argparse.Namespace) -> dict[str, Any]:
    observed: tuple[float, bool] | None = None
    if args.await_startup > 0:
        log(f"waiting up to {args.await_startup:.0f}s for a new dashboard process")
        pid, wall, transition = await_startup(args.await_startup)
        observed = (wall, transition)
    else:
        found = listener_pid()
        if found is None:
            raise SystemExit(f"No dashboard is listening on {BASE_URL}. This harness does not start it.")
        pid = found

    secret, source = resolve_secret(pid)
    if not secret:
        raise SystemExit("Local operator secret is not configured; cannot benchmark private endpoints.")
    client = Client(secret, args.timeout)
    monitor = ResourceMonitor(pid)
    monitor.start()
    began = time.time()
    report: dict[str, Any] = {
        "schema": "omega2_runtime_bench/1",
        "generated_at": _iso(began),
        "base_url": BASE_URL,
        "profile": "smoke" if args.smoke else "full",
        "method": "GET",
        "auth": {"header": "X-API-Key", "source": source, "actor": ACTOR, "tls": client.tls_mode},
        "config": {
            k: getattr(args, k)
            for k in (
                "warm",
                "heavy_warm",
                "broker_warm",
                "legacy_intel_refresh",
                "workers",
                "concurrent_requests",
                "timeout",
                "settle_timeout",
                "intel_timeout",
                "intel_poll",
            )
        },
    }
    try:
        t = time.perf_counter()
        client.conn()
        handshake = time.perf_counter() - t
        health = client.get(BY_NAME["health"], auth=False, keep=True)
        if health.failed or not isinstance(health.data, dict):
            raise SystemExit(f"/api/health failed: {health.error}")
        hdata = health.data
        report["runtime_identity"] = identity_report(hdata, health.headers)
        report["startup"] = startup_report(pid, hdata, observed)
        report["tls_handshake_seconds"] = _r(handshake)
        has_identity = report["runtime_identity"]["identity"] is not None
        log(f"pid={pid} tree={hdata.get('tree')} identity={report['runtime_identity']['identity_schema']}")

        unauth = client.get(BY_NAME["runtime_contract"], auth=False, record=False)
        report["auth"]["unauthenticated_private_status"] = unauth.status

        with monitor.measure("idle", client):
            time.sleep(args.idle_seconds)

        endpoints: dict[str, Any] = {}
        skipped: dict[str, str] = {}
        active: list[Endpoint] = []
        for ep in ENDPOINTS:
            if ep.needs_identity and not has_identity:
                skipped[ep.name] = "requires Omega II runtime identity"
                continue
            if ep.name == "position_intel":
                continue
            active.append(ep)

        with monitor.measure("cache_miss", client):
            for ep in active:
                first = client.get(ep)
                entry: dict[str, Any] = {
                    "path": ep.path,
                    "cost": ep.cost,
                    "first": {**first.public(), "cache": classify(first)},
                }
                settled = settle(client, ep, first, args.settle_timeout)
                if settled:
                    entry["settle"] = settled
                endpoints[ep.name] = entry
                log(f"first {ep.name}: {first.status} {first.seconds * 1000:.1f}ms {classify(first)}")

            # The hub keeps one cached view, so alternating views forces a miss.
            forced: dict[str, Any] = {}
            rounds = 1 if args.smoke else 3
            for name, other in (("hub_summary", "hub_full"), ("hub_full", "hub_summary")):
                misses: list[Sample] = []
                for _ in range(rounds):
                    client.get(BY_NAME[other])
                    misses.append(client.get(BY_NAME[name]))
                forced[name] = {**summarize(misses), "cache_counts": dict(Counter(classify(s) for s in misses))}
            report["forced_cache_miss"] = forced

        if args.skip_intel:
            skipped["position_intel"] = "--skip-intel"
        else:
            with monitor.measure("background", client):
                log("measuring Intel background completion")
                bg = intel_background(client, args.intel_timeout, args.intel_poll, ACTOR, args.legacy_intel_refresh)
                report["background_completion"] = {"position_intel": bg}
                primary = bg["primary"]
                final = bg[bg["measured"]]
                log(
                    f"intel {final.get('mode')} completed={final.get('completed')} in {final.get('completion_seconds')}s"
                )
                if final.get("completed"):
                    ep = BY_NAME["position_intel"]
                    endpoints[ep.name] = {
                        "path": ep.path,
                        "cost": ep.cost,
                        "first": {**primary["initial"], "cache": primary["initial_cache"]},
                    }
                    active.append(ep)
                else:
                    skipped["position_intel"] = "background research did not complete"

        with monitor.measure("warm", client):
            for ep in active:
                n = {"broker": args.broker_warm, "heavy": args.heavy_warm}.get(ep.cost, args.warm)
                prime = client.get(ep)
                if prime.freshness == "pending":
                    settle(client, ep, prime, args.settle_timeout)
                c0, t0 = monitor.cpu_seconds(), time.perf_counter()
                samples = [client.get(ep) for _ in range(n)]
                cpu, wall = monitor.cpu_seconds() - c0, time.perf_counter() - t0
                endpoints[ep.name]["warm"] = {
                    **summarize(samples),
                    "prime_cache": classify(prime),
                    "server_cpu_ms_per_request": _r(1000.0 * cpu / n, 2),
                    "server_cpu_percent_one_core": _r(100.0 * cpu / max(wall, 1e-6), 1),
                }
                w = endpoints[ep.name]["warm"]
                log(
                    f"warm {ep.name}: n={w['n']} p50={(w['p50'] or 0) * 1000:.1f}ms p95={(w['p95'] or 0) * 1000:.1f}ms errors={w['errors']}"
                )
        report["endpoints"] = endpoints
        report["skipped"] = skipped

        with monitor.measure("concurrent", client):
            client.get(BY_NAME["hub_summary"])
            loads = {"mixed": concurrent(client, MIXED_LOAD, args.workers, args.concurrent_requests)}
            broker_workers = 2 if args.smoke else 4
            loads["portfolio_burst"] = concurrent(client, ("portfolio",), broker_workers, broker_workers)
            if not args.smoke:
                loads["health_only"] = concurrent(client, ("health",), args.workers, args.concurrent_requests)
                loads["hub_summary_only"] = concurrent(
                    client, ("hub_summary",), args.workers, args.concurrent_requests // 2 or 1
                )
            report["concurrent"] = loads
            log(
                f"mixed load: {loads['mixed']['throughput_rps']} rps p95={(loads['mixed']['overall']['p95'] or 0) * 1000:.1f}ms"
            )

        # Leave the single hub cache slot and its disk snapshot on the default summary view.
        client.phase = "teardown"
        client.get(BY_NAME["hub_summary"])
        end_health = client.get(BY_NAME["health"], auth=False, keep=True)
        end_data = end_health.data if isinstance(end_health.data, dict) else {}
        report["runtime_identity"]["stable_during_run"] = end_data.get("tree") == hdata.get("tree") and end_data.get(
            "started_at"
        ) == hdata.get("started_at")
        report["errors"] = error_report(client)
        report["transfer"] = {
            "compressed_bytes_total": sum(s.transfer_bytes for _, s in client.samples),
            "decoded_bytes_total": sum(s.decoded_bytes for _, s in client.samples),
        }
        report["resources"] = monitor.finish()
        report["duration_seconds"] = _r(time.time() - began, 2)
        return report
    finally:
        client.close()


def write_report(report: dict[str, Any], out: Path) -> Path:
    path = out if out.is_absolute() else SKILL_DIR / out
    if path.name in PROTECTED_OUTPUTS:
        raise SystemExit(f"Refusing to overwrite historical artifact {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.out.name in PROTECTED_OUTPUTS:
        raise SystemExit(f"Refusing to overwrite historical artifact {args.out.name}")
    report = run(args)
    path = write_report(report, args.out)
    errs = report["errors"]
    log(f"wrote {path} ({errs['requests']} requests, {len(errs['failures'])} failure groups)")
    return 0 if not errs["failures"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
