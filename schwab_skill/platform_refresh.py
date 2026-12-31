"""Unified $0 data-stream refresh CLI and library.

Research-only cache refresh for free platform streams. Adapters call into
``secdata`` / ``mktdata`` when those modules exist and otherwise record
``unavailable``. No orders, no paid APIs, no live-dashboard writes.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import logging
import os
import tempfile
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from datetime import time as dt_time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)

CHICAGO = ZoneInfo("America/Chicago")
UTC = timezone.utc

EDGAR_USER_AGENT = "Sam Thoresen samthoresen1@gmail.com"
EDGAR_MAX_RPS = 10.0
CACHE_DIR_ENV = "TRADINGBOT_PLATFORM_CACHE_DIR"
MANIFEST_NAME = "refresh_manifest.json"
COST_USD = 0.0

QUIET_WINDOW_START = dt_time(15, 0)
QUIET_WINDOW_END = dt_time(16, 45)
NIGHTLY_HOUR_CT = 18
NIGHTLY_MINUTE_CT = 15

STREAM_FORM4 = "form4"
STREAM_13F = "13f"
STREAM_XBRL = "xbrl"
STREAM_SIC = "sic"
STREAM_FINRA = "finra"
STREAM_EARNINGS = "earnings"
STREAM_FRED = "fred"

ALL_STREAMS: tuple[str, ...] = (
    STREAM_FORM4,
    STREAM_13F,
    STREAM_XBRL,
    STREAM_SIC,
    STREAM_FINRA,
    STREAM_EARNINGS,
    STREAM_FRED,
)
SEC_STREAMS: tuple[str, ...] = (STREAM_FORM4, STREAM_13F, STREAM_XBRL, STREAM_SIC)
MARKET_STREAMS: tuple[str, ...] = (STREAM_FINRA, STREAM_EARNINGS, STREAM_FRED)
STREAM_GROUPS: dict[str, tuple[str, ...]] = {
    "all": ALL_STREAMS,
    "sec": SEC_STREAMS,
    "market": MARKET_STREAMS,
    "fred": (STREAM_FRED,),
    "finra": (STREAM_FINRA,),
    "earnings": (STREAM_EARNINGS,),
    "form4": (STREAM_FORM4,),
    "13f": (STREAM_13F,),
    "xbrl": (STREAM_XBRL,),
    "sic": (STREAM_SIC,),
}

# Expected cadence used for skipped_fresh and status staleness.
STREAM_CADENCE: dict[str, timedelta] = {
    STREAM_FORM4: timedelta(hours=24),
    STREAM_13F: timedelta(days=90),
    STREAM_XBRL: timedelta(days=7),
    STREAM_SIC: timedelta(days=7),
    STREAM_FINRA: timedelta(days=16),
    STREAM_EARNINGS: timedelta(hours=24),
    STREAM_FRED: timedelta(hours=24),
}

TICKER_STREAMS = frozenset({STREAM_FORM4, STREAM_13F, STREAM_XBRL, STREAM_SIC, STREAM_EARNINGS})

# Import paths tried in order. First callable wins.
ADAPTER_CANDIDATES: dict[str, tuple[tuple[str, str], ...]] = {
    STREAM_FORM4: (
        ("core.platform_refresh_adapters", "refresh_form4"),
        ("secdata", "refresh_form4"),
        ("secdata", "refresh_insiders"),
        ("core.secdata", "refresh_form4"),
        ("core.secdata.form4", "refresh"),
    ),
    STREAM_13F: (
        ("core.platform_refresh_adapters", "refresh_13f"),
        ("secdata", "refresh_13f"),
        ("secdata", "refresh_institutions"),
        ("core.secdata", "refresh_13f"),
        ("core.secdata.form13f", "refresh"),
    ),
    STREAM_XBRL: (
        ("core.platform_refresh_adapters", "refresh_xbrl_fundamentals"),
        ("secdata", "refresh_xbrl"),
        ("secdata", "refresh_fundamentals"),
        ("core.secdata", "refresh_xbrl"),
        ("core.secdata.xbrl", "refresh"),
    ),
    STREAM_SIC: (
        ("core.platform_refresh_adapters", "refresh_sic"),
        ("secdata", "refresh_sic"),
        ("secdata", "refresh_profile"),
        ("core.secdata", "refresh_sic"),
        ("core.secdata.profile", "refresh"),
    ),
    STREAM_FINRA: (
        ("core.platform_refresh_adapters", "refresh_short_interest"),
        ("mktdata", "refresh_finra"),
        ("mktdata", "refresh_short_interest"),
        ("core.mktdata", "refresh_finra"),
        ("core.mktdata.short_interest", "refresh"),
    ),
    STREAM_EARNINGS: (
        ("core.platform_refresh_adapters", "refresh_earnings_dates"),
        ("mktdata", "refresh_earnings"),
        ("core.mktdata", "refresh_earnings"),
        ("core.mktdata.earnings", "refresh"),
    ),
    STREAM_FRED: (
        ("core.platform_refresh_adapters", "refresh_fred_macro"),
        ("mktdata", "refresh_fred"),
        ("mktdata", "refresh_macro"),
        ("core.mktdata", "refresh_fred"),
        ("core.mktdata.fred", "refresh"),
    ),
}

STATUS_OK = "ok"
STATUS_SKIPPED = "skipped_fresh"
STATUS_UNAVAILABLE = "unavailable"
STATUS_ERROR = "error"
STATUS_PLANNED = "planned"
STATUS_BLOCKED = "blocked_window"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_BLOCKED = 2
EXIT_USAGE = 3

NowFn = Callable[[], datetime]
AdapterFn = Callable[..., Any]


class RateLimiter:
    """Minimum-spacing limiter. EDGAR traffic must stay at or below 10 req/s."""

    def __init__(
        self,
        rps: float = EDGAR_MAX_RPS,
        sleeper: Callable[[float], None] | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        capped = min(float(rps), EDGAR_MAX_RPS)
        self.rps = max(0.1, capped)
        self.min_interval = 1.0 / self.rps
        self._sleep = sleeper or time.sleep
        self._clock = clock or time.monotonic
        self._next = 0.0

    def wait(self) -> None:
        now = self._clock()
        delay = self._next - now
        if delay > 0:
            self._sleep(delay)
            now = self._clock()
        self._next = max(now, self._next) + self.min_interval


@dataclass
class RefreshRequest:
    streams: str = "all"
    universe: str = "bench"
    tickers: tuple[str, ...] = ()
    cache_dir: Path | None = None
    dry_run: bool = False
    respect_market_window: bool = True
    force_window: bool = False
    skill_dir: Path | None = None
    now: datetime | None = None


@dataclass
class StreamResult:
    stream: str
    status: str
    as_of: str | None = None
    duration_ms: int = 0
    items_updated: int = 0
    cost_usd: float = COST_USD
    reason: str | None = None
    error: str | None = None
    adapter: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "stream": self.stream,
            "status": self.status,
            "as_of": self.as_of,
            "duration_ms": int(self.duration_ms),
            "items_updated": int(self.items_updated),
            "cost_usd": COST_USD,
        }
        if self.reason:
            payload["reason"] = self.reason
        if self.error:
            payload["error"] = self.error
        if self.adapter:
            payload["adapter"] = self.adapter
        return payload


@dataclass
class RefreshOutcome:
    ok: bool
    exit_code: int
    dry_run: bool
    cache_dir: str
    streams: dict[str, dict[str, Any]] = field(default_factory=dict)
    universe: str = "bench"
    tickers: list[str] = field(default_factory=list)
    blocked: bool = False
    reason: str | None = None
    generated_at: str | None = None
    cost_usd: float = COST_USD

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "exit_code": self.exit_code,
            "dry_run": self.dry_run,
            "cache_dir": self.cache_dir,
            "universe": self.universe,
            "tickers": list(self.tickers),
            "blocked": self.blocked,
            "reason": self.reason,
            "generated_at": self.generated_at,
            "cost_usd": COST_USD,
            "streams": self.streams,
        }


def utcnow() -> datetime:
    return datetime.now(UTC)


def skill_root(skill_dir: Path | None = None) -> Path:
    if skill_dir is not None:
        return Path(skill_dir)
    return Path(__file__).resolve().parent


def default_cache_dir() -> Path:
    """Cache lives outside the repo unless the operator overrides the env var."""
    override = (os.environ.get(CACHE_DIR_ENV) or "").strip()
    if override:
        return Path(override)
    # One platform cache root shared by the refresh runner, dataops, SEC streams,
    # market streams, and the synapse reader.
    from core.platform_data import platform_data_dir

    return platform_data_dir()


def resolve_cache_dir(cache_dir: Path | str | None = None) -> Path:
    if cache_dir is not None and str(cache_dir).strip():
        return Path(cache_dir)
    return default_cache_dir()


def chicago_now(now: datetime | None = None) -> datetime:
    stamp = now or utcnow()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(CHICAGO)


def nyse_holidays(year: int) -> frozenset[date]:
    try:
        from core.providers.market_provider import nyse_holidays as _shared

        return _shared(year)
    except Exception:
        LOG.warning("NYSE holiday calendar unavailable for %s", year)
        return frozenset()


def is_quiet_window_day(day: date) -> bool:
    """Quiet window applies on weekday NYSE sessions only."""
    if day.weekday() >= 5:
        return False
    return day not in nyse_holidays(day.year)


def in_quiet_window(now: datetime | None = None) -> bool:
    local = chicago_now(now)
    if not is_quiet_window_day(local.date()):
        return False
    clock = local.timetz().replace(tzinfo=None)
    return QUIET_WINDOW_START <= clock <= QUIET_WINDOW_END


def next_nightly_window(now: datetime | None = None) -> dict[str, str]:
    local = chicago_now(now)
    candidate = local.replace(hour=NIGHTLY_HOUR_CT, minute=NIGHTLY_MINUTE_CT, second=0, microsecond=0)
    if local >= candidate:
        candidate = candidate + timedelta(days=1)
    while candidate.weekday() >= 5 or candidate.date() in nyse_holidays(candidate.year):
        candidate = candidate + timedelta(days=1)
    end = candidate.replace(hour=23, minute=0)
    return {
        "start": candidate.isoformat(),
        "end": end.isoformat(),
        "timezone": "America/Chicago",
        "label": "nightly_after_18_15_ct",
    }


def market_window_status(now: datetime | None = None) -> dict[str, Any]:
    local = chicago_now(now)
    active = in_quiet_window(local)
    start = datetime.combine(local.date(), QUIET_WINDOW_START, tzinfo=CHICAGO)
    end = datetime.combine(local.date(), QUIET_WINDOW_END, tzinfo=CHICAGO)
    return {
        "active": active,
        "blocked": active,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "timezone": "America/Chicago",
        "applies_today": is_quiet_window_day(local.date()),
        "local_now": local.isoformat(),
    }


def resolve_streams(selector: str) -> tuple[str, ...]:
    key = (selector or "all").strip().lower()
    if key not in STREAM_GROUPS:
        raise ValueError(f"unknown streams selector: {selector}")
    return STREAM_GROUPS[key]


def _normalize_tickers(raw: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in raw:
        symbol = str(item or "").strip().upper()
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        out.append(symbol)
    return out


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_bench_tickers(skill_dir: Path | None = None) -> list[str]:
    override = (os.environ.get("READY_BENCH_CONFIG_PATH") or "").strip()
    candidates = []
    if override:
        candidates.append(Path(override))
    candidates.append(skill_root(skill_dir) / "config" / "ready_bench.json")
    for path in candidates:
        if not path.is_file():
            continue
        try:
            payload = _read_json(path)
        except Exception as exc:
            LOG.warning("Ready bench config unreadable: %s", exc)
            continue
        names: list[str] = []
        if isinstance(payload, list):
            names = [str(item) for item in payload]
        elif isinstance(payload, dict):
            rows = payload.get("tickers") or payload.get("names") or payload.get("bench") or []
            if isinstance(rows, list):
                for row in rows:
                    if isinstance(row, str):
                        names.append(row)
                    elif isinstance(row, dict):
                        names.append(str(row.get("ticker") or row.get("symbol") or ""))
        tickers = _normalize_tickers(names)
        if tickers:
            return tickers
    return []


def load_scanner_tickers(skill_dir: Path | None = None) -> list[str]:
    """Read the local watchlist cache only. Never fetch Wikipedia from this CLI."""
    cache_path = skill_root(skill_dir) / ".watchlist_cache.json"
    if not cache_path.is_file():
        return []
    try:
        payload = _read_json(cache_path)
    except Exception as exc:
        LOG.warning("Watchlist cache unreadable: %s", exc)
        return []
    names: list[str] = []
    if isinstance(payload, list):
        names = [str(item) for item in payload]
    elif isinstance(payload, dict):
        rows = payload.get("tickers") or payload.get("symbols") or payload.get("watchlist") or []
        if isinstance(rows, list):
            names = [str(item) for item in rows]
    return _normalize_tickers(names)


def resolve_universe(
    universe: str,
    tickers: Sequence[str] | None = None,
    skill_dir: Path | None = None,
) -> list[str]:
    key = (universe or "bench").strip().lower()
    if key == "tickers":
        return _normalize_tickers(tickers or ())
    if key == "bench":
        return load_bench_tickers(skill_dir)
    if key == "scanner":
        return load_scanner_tickers(skill_dir)
    raise ValueError(f"unknown universe: {universe}")


def manifest_path(cache_dir: Path) -> Path:
    return Path(cache_dir) / MANIFEST_NAME


def load_manifest(cache_dir: Path) -> dict[str, Any] | None:
    path = manifest_path(cache_dir)
    if not path.is_file():
        return None
    try:
        payload = _read_json(path)
    except Exception as exc:
        LOG.warning("Refresh manifest unreadable: %s", exc)
        return None
    return payload if isinstance(payload, dict) else None


def write_manifest(cache_dir: Path, payload: Mapping[str, Any]) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = manifest_path(cache_dir)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dict(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def _parse_as_of(raw: Any) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            day = date.fromisoformat(text[:10])
        except ValueError:
            return None
        return datetime.combine(day, dt_time(0, 0), tzinfo=UTC)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return stamp.astimezone(UTC)


def stream_is_fresh(stream: str, prior: Mapping[str, Any] | None, now: datetime) -> bool:
    if not prior:
        return False
    status = str(prior.get("status") or "")
    if status not in {STATUS_OK, STATUS_SKIPPED}:
        return False
    stamp = _parse_as_of(prior.get("as_of") or prior.get("refreshed_at"))
    if stamp is None:
        return False
    cadence = STREAM_CADENCE.get(stream, timedelta(hours=24))
    current = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    return current.astimezone(UTC) - stamp <= cadence


def load_adapter(stream: str) -> tuple[AdapterFn, str] | None:
    for module_name, attr in ADAPTER_CANDIDATES.get(stream, ()):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        fn = getattr(module, attr, None)
        if callable(fn):
            return fn, f"{module_name}.{attr}"
    return None


def _call_adapter(fn: AdapterFn, kwargs: dict[str, Any]) -> Any:
    try:
        signature = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn(**kwargs)
    if any(param.kind == inspect.Parameter.VAR_KEYWORD for param in signature.parameters.values()):
        return fn(**kwargs)
    accepted = {
        name: value
        for name, value in kwargs.items()
        if name in signature.parameters
        and signature.parameters[name].kind in {inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY}
    }
    return fn(**accepted)


def _normalize_adapter_result(stream: str, raw: Any, adapter: str, duration_ms: int, as_of: str) -> StreamResult:
    if isinstance(raw, StreamResult):
        raw.adapter = adapter
        raw.duration_ms = duration_ms
        raw.cost_usd = COST_USD
        if not raw.as_of:
            raw.as_of = as_of
        return raw
    payload = raw if isinstance(raw, dict) else {}
    status = str(payload.get("status") or STATUS_OK).strip().lower()
    if status not in {STATUS_OK, STATUS_SKIPPED, STATUS_UNAVAILABLE, STATUS_ERROR}:
        status = STATUS_OK if payload else STATUS_ERROR
    cost = payload.get("cost_usd", COST_USD)
    try:
        cost_val = float(cost)
    except (TypeError, ValueError):
        cost_val = COST_USD
    if cost_val > 0:
        return StreamResult(
            stream=stream,
            status=STATUS_ERROR,
            as_of=str(payload.get("as_of") or as_of),
            duration_ms=duration_ms,
            items_updated=0,
            reason="paid_source_rejected",
            error="adapter reported non-zero cost; this runner is $0 only",
            adapter=adapter,
        )
    items = payload.get("items_updated", payload.get("updated", 0))
    try:
        items_n = int(items) if items is not None else 0
    except (TypeError, ValueError):
        items_n = 0
    error = payload.get("error")
    reason = payload.get("reason")
    return StreamResult(
        stream=stream,
        status=status,
        as_of=str(payload.get("as_of") or as_of),
        duration_ms=duration_ms,
        items_updated=items_n,
        reason=str(reason) if reason else None,
        error=str(error) if error else None,
        adapter=adapter,
    )


def _adapter_kwargs(
    *,
    stream: str,
    tickers: Sequence[str],
    cache_dir: Path,
    dry_run: bool,
    limiter: RateLimiter,
    now: datetime,
) -> dict[str, Any]:
    return {
        "stream": stream,
        "tickers": list(tickers),
        "cache_dir": cache_dir,
        "dry_run": dry_run,
        "user_agent": EDGAR_USER_AGENT,
        "max_rps": EDGAR_MAX_RPS,
        "rate_limiter": limiter,
        "as_of": chicago_now(now).date().isoformat(),
        "cost_usd": COST_USD,
    }


def plan_refresh(request: RefreshRequest) -> RefreshOutcome:
    now = request.now or utcnow()
    cache_dir = resolve_cache_dir(request.cache_dir)
    streams = resolve_streams(request.streams)
    tickers = resolve_universe(request.universe, request.tickers, request.skill_dir)
    planned: dict[str, dict[str, Any]] = {}
    prior = load_manifest(cache_dir) or {}
    prior_streams = prior.get("streams") if isinstance(prior.get("streams"), dict) else {}
    for stream in streams:
        adapter = load_adapter(stream)
        prior_row = prior_streams.get(stream) if isinstance(prior_streams, dict) else None
        if stream_is_fresh(stream, prior_row if isinstance(prior_row, dict) else None, now):
            status = STATUS_SKIPPED
            reason = "fresh_cache"
        elif adapter is None:
            status = STATUS_UNAVAILABLE
            reason = "adapter_missing"
        elif stream in TICKER_STREAMS and not tickers:
            status = STATUS_UNAVAILABLE
            reason = "empty_universe"
        else:
            status = STATUS_PLANNED
            reason = "dry_run"
        planned[stream] = StreamResult(
            stream=stream,
            status=status,
            as_of=chicago_now(now).isoformat(),
            reason=reason,
            adapter=adapter[1] if adapter else None,
        ).to_dict()
    return RefreshOutcome(
        ok=True,
        exit_code=EXIT_OK,
        dry_run=True,
        cache_dir=str(cache_dir),
        streams=planned,
        universe=request.universe,
        tickers=tickers,
        generated_at=chicago_now(now).isoformat(),
    )


def run_refresh(request: RefreshRequest) -> RefreshOutcome:
    now = request.now or utcnow()
    cache_dir = resolve_cache_dir(request.cache_dir)
    respect = bool(request.respect_market_window) and not bool(request.force_window)
    if respect and in_quiet_window(now) and not request.dry_run:
        return RefreshOutcome(
            ok=False,
            exit_code=EXIT_BLOCKED,
            dry_run=False,
            cache_dir=str(cache_dir),
            universe=request.universe,
            blocked=True,
            reason="quiet_window",
            generated_at=chicago_now(now).isoformat(),
        )
    if request.dry_run:
        return plan_refresh(request)

    streams = resolve_streams(request.streams)
    tickers = resolve_universe(request.universe, request.tickers, request.skill_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    prior = load_manifest(cache_dir) or {}
    prior_streams = prior.get("streams") if isinstance(prior.get("streams"), dict) else {}
    limiter = RateLimiter(rps=EDGAR_MAX_RPS)
    results: dict[str, dict[str, Any]] = dict(prior_streams) if isinstance(prior_streams, dict) else {}
    any_error = False
    generated_at = chicago_now(now).isoformat()

    for stream in streams:
        started = time.perf_counter()
        prior_row = results.get(stream) if isinstance(results.get(stream), dict) else None
        if stream_is_fresh(stream, prior_row, now):
            row = StreamResult(
                stream=stream,
                status=STATUS_SKIPPED,
                as_of=str((prior_row or {}).get("as_of") or generated_at),
                duration_ms=int((time.perf_counter() - started) * 1000),
                items_updated=int((prior_row or {}).get("items_updated") or 0),
                reason="fresh_cache",
                adapter=(prior_row or {}).get("adapter"),
            )
            results[stream] = row.to_dict()
            _persist_progress(cache_dir, request, tickers, results, generated_at, dry_run=False)
            continue
        if stream in TICKER_STREAMS and not tickers:
            row = StreamResult(
                stream=stream,
                status=STATUS_UNAVAILABLE,
                as_of=generated_at,
                duration_ms=int((time.perf_counter() - started) * 1000),
                reason="empty_universe",
            )
            results[stream] = row.to_dict()
            _persist_progress(cache_dir, request, tickers, results, generated_at, dry_run=False)
            continue
        adapter = load_adapter(stream)
        if adapter is None:
            row = StreamResult(
                stream=stream,
                status=STATUS_UNAVAILABLE,
                as_of=generated_at,
                duration_ms=int((time.perf_counter() - started) * 1000),
                reason="adapter_missing",
            )
            results[stream] = row.to_dict()
            _persist_progress(cache_dir, request, tickers, results, generated_at, dry_run=False)
            continue
        fn, adapter_name = adapter
        try:
            raw = _call_adapter(
                fn,
                _adapter_kwargs(
                    stream=stream,
                    tickers=tickers,
                    cache_dir=cache_dir,
                    dry_run=False,
                    limiter=limiter,
                    now=now,
                ),
            )
            duration_ms = int((time.perf_counter() - started) * 1000)
            row = _normalize_adapter_result(stream, raw, adapter_name, duration_ms, generated_at)
        except Exception as exc:
            LOG.warning("Stream %s refresh failed: %s", stream, exc)
            row = StreamResult(
                stream=stream,
                status=STATUS_ERROR,
                as_of=generated_at,
                duration_ms=int((time.perf_counter() - started) * 1000),
                error=str(exc),
                adapter=adapter_name,
            )
        if row.status == STATUS_ERROR:
            any_error = True
        results[stream] = row.to_dict()
        _persist_progress(cache_dir, request, tickers, results, generated_at, dry_run=False)

    selected = {name: results[name] for name in streams if name in results}
    return RefreshOutcome(
        ok=not any_error,
        exit_code=EXIT_ERROR if any_error else EXIT_OK,
        dry_run=False,
        cache_dir=str(cache_dir),
        streams=selected,
        universe=request.universe,
        tickers=tickers,
        generated_at=generated_at,
    )


def _persist_progress(
    cache_dir: Path,
    request: RefreshRequest,
    tickers: Sequence[str],
    results: Mapping[str, Any],
    generated_at: str,
    *,
    dry_run: bool,
) -> None:
    payload = {
        "generated_at": generated_at,
        "dry_run": dry_run,
        "universe": request.universe,
        "tickers": list(tickers),
        "cost_usd": COST_USD,
        "user_agent": EDGAR_USER_AGENT,
        "edgar_max_rps": EDGAR_MAX_RPS,
        "streams": dict(results),
    }
    write_manifest(cache_dir, payload)


def _staleness_for(stream: str, row: Mapping[str, Any] | None, now: datetime) -> dict[str, Any]:
    cadence = STREAM_CADENCE.get(stream, timedelta(hours=24))
    stamp = _parse_as_of((row or {}).get("as_of") or (row or {}).get("refreshed_at"))
    age_hours: float | None = None
    stale = True
    if stamp is not None:
        current = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
        age = current.astimezone(UTC) - stamp
        age_hours = round(age.total_seconds() / 3600.0, 3)
        stale = age > cadence
    status = str((row or {}).get("status") or STATUS_UNAVAILABLE)
    if status in {STATUS_UNAVAILABLE, STATUS_ERROR} or row is None:
        stale = True
    return {
        "stale": stale,
        "age_hours": age_hours,
        "cadence_hours": round(cadence.total_seconds() / 3600.0, 3),
    }


def build_status(cache_dir: Path | str | None = None, now: datetime | None = None) -> dict[str, Any]:
    resolved = resolve_cache_dir(cache_dir)
    stamp = now or utcnow()
    window = market_window_status(stamp)
    nxt = next_nightly_window(stamp)
    manifest = load_manifest(resolved)
    if manifest is None:
        return {
            "available": False,
            "reason": "no_data_yet",
            "cache_dir": str(resolved),
            "cost_usd": COST_USD,
            "streams": {},
            "market_window": window,
            "next_scheduled_window": nxt,
        }
    raw_streams = manifest.get("streams") if isinstance(manifest.get("streams"), dict) else {}
    streams: dict[str, Any] = {}
    for name in ALL_STREAMS:
        row = raw_streams.get(name) if isinstance(raw_streams, dict) else None
        row_map = row if isinstance(row, dict) else None
        entry = dict(row_map) if row_map else {"stream": name, "status": STATUS_UNAVAILABLE, "reason": "no_data_yet"}
        entry["cost_usd"] = COST_USD
        entry.update(_staleness_for(name, row_map, stamp))
        streams[name] = entry
    return {
        "available": True,
        "reason": None,
        "cache_dir": str(resolved),
        "generated_at": manifest.get("generated_at"),
        "universe": manifest.get("universe"),
        "tickers": manifest.get("tickers") or [],
        "cost_usd": COST_USD,
        "streams": streams,
        "market_window": window,
        "next_scheduled_window": nxt,
    }


def scheduled_refresh(
    *,
    cache_dir: Path | str | None = None,
    skill_dir: Path | None = None,
    now: datetime | None = None,
    universe: str = "bench",
) -> RefreshOutcome:
    """Nightly entry point for the process scheduler. Disabled until wired."""
    return run_refresh(
        RefreshRequest(
            streams="all",
            universe=universe,
            cache_dir=Path(cache_dir) if cache_dir else None,
            dry_run=False,
            respect_market_window=True,
            skill_dir=skill_dir,
            now=now,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Refresh free TradingBot data-stream caches ($0).")
    parser.add_argument(
        "--streams",
        default="all",
        choices=sorted(STREAM_GROUPS),
        help="Stream group or single stream to refresh.",
    )
    parser.add_argument("--universe", default="bench", choices=("bench", "scanner", "tickers"))
    parser.add_argument("--tickers", default="", help="Comma-separated tickers when --universe tickers.")
    parser.add_argument("--cache-dir", default="", help=f"Override {CACHE_DIR_ENV}.")
    parser.add_argument("--dry-run", action="store_true", help="Plan the refresh without network calls.")
    parser.add_argument(
        "--respect-market-window",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Refuse heavy refresh during weekday 15:00-16:45 America/Chicago.",
    )
    parser.add_argument(
        "--force-window",
        action="store_true",
        help="Allow a heavy refresh during the quiet window.",
    )
    parser.add_argument("--skill-dir", default="", help="Optional skill root for universe files.")
    return parser


def request_from_args(args: argparse.Namespace) -> RefreshRequest:
    tickers = tuple(part.strip() for part in str(args.tickers or "").split(",") if part.strip())
    cache_dir = Path(args.cache_dir) if str(args.cache_dir or "").strip() else None
    skill_dir = Path(args.skill_dir) if str(args.skill_dir or "").strip() else None
    return RefreshRequest(
        streams=str(args.streams),
        universe=str(args.universe),
        tickers=tickers,
        cache_dir=cache_dir,
        dry_run=bool(args.dry_run),
        respect_market_window=bool(args.respect_market_window),
        force_window=bool(args.force_window),
        skill_dir=skill_dir,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
        request = request_from_args(args)
        if request.universe == "tickers" and not request.tickers:
            parser.error("--universe tickers requires --tickers")
        outcome = run_refresh(request)
    except SystemExit as exc:
        code = exc.code
        return EXIT_USAGE if code not in (0, None) else EXIT_OK
    except ValueError as exc:
        LOG.warning("Refresh usage error: %s", exc)
        return EXIT_USAGE
    print(json.dumps(outcome.to_dict(), indent=2, sort_keys=True))
    return int(outcome.exit_code)


if __name__ == "__main__":
    raise SystemExit(main())
