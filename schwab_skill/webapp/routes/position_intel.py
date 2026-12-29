"""Position Intelligence route: conviction / volatility / options tables.

``GET /api/position-intel`` computes the four Intel tables for current open
positions on demand, with a ~5 minute scoped cache. ``?refresh=1`` forces a
recompute. ``?hydrate=1`` returns immediately and runs research in the
background; poll with ``?hydrate=1&job_id=`` for incremental sections.

``GET /api/position-intel/lookup?ticker=`` runs the same analytics for a
single manually entered symbol (held or not) and caches per ticker.

Analytics live in ``core/position_intel.py``; caching and jobs live in
``webapp/position_intel_service.py``.
"""

from __future__ import annotations

import copy
import logging
import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from ..position_intel_service import (
    TABLES,
    InputRecord,
    IntelContext,
    IntelRun,
    PayloadEntry,
    chain_as_of,
    complete_sections,
    current_run,
    digest,
    get_service,
    history_as_of,
    iso,
    request_identity,
    summarize_sources,
)
from ..recovery_map import map_failure as _map_failure
from ..route_helpers import require_api_key_if_set as _require_api_key_if_set
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["position-intel"], dependencies=[Depends(_require_api_key_if_set)])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent

CACHE_TTL_SEC = 300
HISTORY_DAYS = 600  # calendar days -> ~410 trading days (SMA200 + 1y HV percentile)
CHAIN_STRIKE_COUNT = 40
PORTFOLIO = "portfolio:*"
# Common equity symbols: AAPL, BRK.B, BF.A — reject option OCC roots and garbage.
_TICKER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,9}$")
_ID_PATTERN = r"^[A-Za-z0-9_\-]{1,64}$"

_fingerprint_lock = threading.Lock()
_fingerprints: dict[str, tuple[tuple[int, int], str]] = {}


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err_response(endpoint: str, exc: Exception) -> ApiResponse:
    mapped = _map_failure(str(exc), source=endpoint)
    headline = f"{mapped.get('title', 'Error')}: {mapped.get('summary', 'Something went wrong.')}"
    raw = str(mapped.get("raw_error") or "").strip()
    summary = str(mapped.get("summary") or "")
    err_out = headline
    if raw and raw.lower() not in summary.lower():
        err_out = f"{headline} — {raw[:220]}"
    return ApiResponse(ok=False, error=err_out, data={"recovery": mapped})


def normalize_ticker(raw: str) -> str | None:
    ticker = str(raw or "").strip().upper()
    if not ticker or not _TICKER_RE.match(ticker):
        return None
    return ticker


def _normalize_ticker(raw: str) -> str | None:
    return normalize_ticker(raw)


# --------------------------------------------------------------------------- #
# Isolation context
# --------------------------------------------------------------------------- #
def _file_fingerprint(path: Path) -> str:
    try:
        st = path.stat()
    except OSError:
        return "absent"
    sig = (st.st_mtime_ns, st.st_size)
    name = str(path)
    with _fingerprint_lock:
        hit = _fingerprints.get(name)
        if hit is not None and hit[0] == sig:
            return hit[1]
    try:
        value = digest(path.read_bytes().hex())
    except OSError:
        return "unreadable"
    with _fingerprint_lock:
        if len(_fingerprints) > 64:
            _fingerprints.clear()
        _fingerprints[name] = (sig, value)
    return value


def account_context(skill_dir: Path) -> str:
    """Stable brokerage session identity; token refresh does not change it."""
    from config import _env_value, _load_env
    from schwab_auth import read_encrypted_token_file

    from ..position_intel_service import token_account_identity

    env = _load_env(skill_dir)
    token_base = Path(_env_value("SCHWAB_TOKEN_DIR", env) or skill_dir)
    account_secret = (_env_value("SCHWAB_ACCOUNT_APP_SECRET", env) or "").strip()
    market_secret = (_env_value("SCHWAB_MARKET_APP_SECRET", env) or "").strip()

    def _identity(path: Path, secret: str) -> str:
        if secret:
            payload = read_encrypted_token_file(path, secret)
            if payload is not None:
                return token_account_identity(payload)
        if not path.is_file():
            return "absent"
        # Undecryptable fixtures still isolate by file identity.
        return _file_fingerprint(path)

    return digest(
        "account",
        str(Path(skill_dir).resolve()),
        _env_value("SCHWAB_ACCOUNT_APP_KEY", env),
        _env_value("SCHWAB_MARKET_APP_KEY", env),
        _identity(token_base / "tokens_account.enc", account_secret),
        _identity(token_base / "tokens_market.enc", market_secret),
    )


def research_config(skill_dir: Path) -> str:
    import config
    from core import position_intel as core

    thresholds = {
        name: getattr(core, name)
        for name in (
            "RSI_BULL",
            "RSI_BEAR",
            "BB_BULL",
            "BB_BEAR",
            "RANGE_BULL",
            "RANGE_BEAR",
            "VOL_BULL_RATIO",
            "VOL_BEAR_RATIO",
            "SIGNAL_BUY",
            "SIGNAL_NEUTRAL_LO",
            "SIGNAL_SELL",
            "EXPANSION_SIGNAL_PCT",
            "EXPANSION_BASE_PCT",
            "LONG_CALL_TARGET_DELTA",
            "LONG_CALL_DTE_MIN",
            "LONG_CALL_DTE_MAX",
            "LONG_CALL_DTE_MAX_FALLBACK",
            "COVERED_DTE_MIN",
            "COVERED_DTE_MAX",
            "COVERED_DELTA_MIN",
            "COVERED_DELTA_MAX",
            "MIN_OPEN_INTEREST",
            "MAX_SPREAD_PCT",
            "EWMA_LAMBDA",
        )
    }
    return digest(
        "config",
        HISTORY_DAYS,
        CHAIN_STRIKE_COUNT,
        config.get_options_intel_mode(skill_dir),
        config.get_schwab_only_data(),
        config.get_prefer_schwab_data(skill_dir),
        config.get_history_yfinance_adjusted(skill_dir),
        config.get_data_crosscheck_enabled(skill_dir),
        thresholds,
    )


def model_version() -> str:
    import importlib.util

    from core.position_intel import MODEL_VERSION

    engine = "arch" if importlib.util.find_spec("arch") is not None else "ewma"
    return f"{MODEL_VERSION}+{engine}"


def resolve_intel_context(request: Request, auth: dict[str, str] | None = None) -> IntelContext:
    """Derive the isolation context from the authenticated request.

    Hosts may attach ``request.state.intel_context`` or an
    ``app.state.intel_context_resolver`` to supply tenant identity.
    """
    state = request.state
    preset = getattr(state, "intel_context", None)
    if isinstance(preset, IntelContext):
        return preset
    resolver = getattr(request.app.state, "intel_context_resolver", None)
    if callable(resolver):
        resolved = resolver(request)
        if not isinstance(resolved, IntelContext):
            raise PermissionError("intel context resolver returned no context")
        return resolved

    from ..local_auth import configured_operator_secret, request_is_authenticated

    secret = configured_operator_secret(create_local_file=False)
    verified = bool(secret) and request_is_authenticated(request)
    actor = str((auth or {}).get("actor") or "local-operator")
    bearer = str(request.headers.get("authorization") or "").strip()
    tenant = getattr(state, "user_id", None) or getattr(state, "tenant_id", None)
    operator = digest("operator", secret, actor, bearer, str(tenant or ""))
    permission = str(getattr(state, "intel_permission_scope", "") or "")
    if not permission:
        permission = "operator:verified" if verified else "operator:unverified"
    return IntelContext(
        operator=operator,
        account=account_context(SKILL_DIR),
        permission_scope=permission,
        research_config=research_config(SKILL_DIR),
        model_version=model_version(),
    )


# --------------------------------------------------------------------------- #
# Computation
# --------------------------------------------------------------------------- #
def _guard_auth(auth: Any, skill_dir: Path) -> None:
    """Load tokens once and serialize refreshes before concurrent fetches."""
    run = current_run()
    lock = threading.Lock()
    for name in ("market_session", "account_session"):
        session = getattr(auth, name, None)
        if session is None or getattr(session, "_intel_guarded", False):
            continue
        try:
            session.get_access_token()
        except Exception as exc:
            LOG.debug("intel token preload failed for %s: %s", name, exc)
        original = getattr(session, "force_refresh", None)
        if not callable(original):
            continue

        def _refresh(session: Any = session, original: Any = original) -> bool:
            before = session.get_access_token()
            with lock:
                if session.get_access_token() != before:
                    return True
                prior = account_context(skill_dir) if run is not None else None
                ok = bool(original())
                if ok and run is not None and prior is not None:
                    run.service.follow_account_refresh(run.job, prior, account_context(skill_dir))
                return ok

        try:
            session.force_refresh = _refresh
            session._intel_guarded = True
        except Exception as exc:
            LOG.debug("intel refresh guard unavailable for %s: %s", name, exc)


def _history_and_chain_fetchers(auth: Any, skill_dir: Path):
    from market_data import get_daily_history_with_meta, get_options_chain_with_status

    run = current_run()
    memo: dict[tuple[str, str], Future[Any]] = {}
    memo_lock = threading.Lock()

    def _load_history(ticker: str) -> InputRecord:
        start = time.perf_counter()
        df, meta = get_daily_history_with_meta(ticker, days=HISTORY_DAYS, auth=auth, skill_dir=skill_dir)
        if run is not None:
            run.add_timing("history_provider_ms", (time.perf_counter() - start) * 1000.0)
        meta = meta or {}
        empty = df is None or getattr(df, "empty", True)
        return InputRecord(
            value=df,
            fetched_at=time.time(),
            as_of=None if empty else history_as_of(df),
            provider=meta.get("provider"),
            fallback=bool(meta.get("used_fallback")),
            reason=meta.get("fallback_reason"),
        )

    def _load_chain(ticker: str) -> InputRecord:
        start = time.perf_counter()
        chain, meta = get_options_chain_with_status(
            ticker,
            contract_type="CALL",
            strike_count=CHAIN_STRIKE_COUNT,
            auth=auth,
            skill_dir=skill_dir,
        )
        if run is not None:
            run.add_timing("chain_provider_ms", (time.perf_counter() - start) * 1000.0)
        meta = meta or {}
        return InputRecord(
            value=chain,
            fetched_at=time.time(),
            as_of=chain_as_of(chain),
            provider=meta.get("provider"),
            reason=meta.get("reason"),
        )

    def _fetch(kind: str, ticker: str, loader: Callable[[str], InputRecord]) -> Any:
        key = (kind, ticker)
        with memo_lock:
            fut = memo.get(key)
            owner = fut is None
            if fut is None:
                fut = Future()
                memo[key] = fut
        if not owner:
            return fut.result()
        try:
            if run is None:
                record, reused = loader(ticker), False
            else:
                if run.job.cancelled():
                    from core.position_intel import IntelCancelled

                    raise IntelCancelled("position intel research cancelled")
                record, reused = run.service.features.input(
                    run.context, kind, ticker, lambda: loader(ticker), refresh=run.job.refresh
                )
                run.record_input(kind, ticker, record, reused)
            fut.set_result(record.value)
            return record.value
        except BaseException as exc:
            fut.set_exception(exc)
            raise

    def _history(ticker: str):
        return _fetch("history", ticker, _load_history)

    def _chain(ticker: str) -> dict[str, Any] | None:
        return _fetch("chain", ticker, _load_chain)

    return _history, _chain


def _spot_from_history(df: Any) -> float | None:
    if df is None or getattr(df, "empty", True) or "close" not in getattr(df, "columns", []):
        return None
    try:
        return float(df["close"].iloc[-1])
    except Exception:
        return None


def _account_status(skill_dir: Path, auth: Any) -> Any:
    from execution import get_account_status

    run = current_run()
    start = time.perf_counter()
    status_data = get_account_status(auth=auth, skill_dir=skill_dir)
    if run is not None:
        run.add_timing("account_ms", (time.perf_counter() - start) * 1000.0)
        if not isinstance(status_data, str):
            run.record_account(time.time())
    return status_data


def _held_equity_row(ticker: str, skill_dir: Path, auth: Any) -> dict[str, Any] | None:
    """Return portfolio equity row for ``ticker`` if currently held, else None."""
    from .._shared import build_portfolio_summary

    status_data = _account_status(skill_dir, auth)
    if isinstance(status_data, str):
        # Auth/account failure should not block a research lookup — caller
        # falls back to a synthetic position using history spot.
        return None
    summary = build_portfolio_summary(status_data)
    for pos in summary.get("positions") or []:
        if str(pos.get("symbol") or "").upper() == ticker:
            return pos
    return None


def _build(positions: list[dict[str, Any]], history_fetcher: Any, chain_fetcher: Any, meta: dict[str, Any]):
    from core.position_intel import build_position_intel, equity_positions

    run: IntelRun | None = current_run()
    service = get_service() if run is None else run.service
    if run is None:
        # No isolation context (e.g. a direct caller): compute concurrently
        # but never touch the shared caches.
        return build_position_intel(
            positions, history_fetcher=history_fetcher, chain_fetcher=chain_fetcher, executor=service.provider_pool
        )

    job = run.job
    equity = equity_positions(positions)
    overview = [{"ticker": str(p["symbol"]).upper(), "shares": int(p.get("qty") or 0)} for p in equity]
    job.publish(
        {"overview": overview},
        {"overview": {"status": "ready", "done": len(overview), "total": len(overview)}},
        meta,
    )
    timings: dict[str, float] = {}
    payload = build_position_intel(
        positions,
        history_fetcher=history_fetcher,
        chain_fetcher=chain_fetcher,
        executor=service.provider_pool,
        on_progress=lambda partial, sections: job.publish(partial, sections),
        cancelled=job.cancelled,
        feature_cache=lambda kind, ticker, df, compute: service.features.feature(
            run.context, kind, ticker, df, compute
        ),
        timings=timings,
    )
    for key, value in timings.items():
        run.add_timing(key, value)
    payload["overview"] = overview
    return payload


def _warm_model() -> None:
    try:
        import arch  # noqa: F401
    except Exception as exc:
        LOG.debug("arch warmup skipped: %s", exc)


def compute_position_intel_payload(skill_dir: Path, auth: Any) -> dict[str, Any]:
    from .._shared import build_portfolio_summary

    _guard_auth(auth, skill_dir)
    threading.Thread(target=_warm_model, daemon=True, name="intel-warmup").start()
    status_data = _account_status(skill_dir, auth)
    if isinstance(status_data, str):
        raise RuntimeError(status_data)
    summary = build_portfolio_summary(status_data)
    positions = summary.get("positions") or []
    history_fetcher, chain_fetcher = _history_and_chain_fetchers(auth, skill_dir)

    base_meta = {
        "cache_ttl_sec": CACHE_TTL_SEC,
        "positions_total": summary.get("positions_count"),
        "mode": "portfolio",
    }
    payload = _build(positions, history_fetcher, chain_fetcher, base_meta)
    payload["meta"] = {"computed_at": datetime.now(timezone.utc).isoformat(), **base_meta}
    return payload


def compute_position_intel_lookup_payload(ticker: str, skill_dir: Path, auth: Any) -> dict[str, Any]:
    """Single-ticker intel — held or research-only (spot from last close)."""
    _guard_auth(auth, skill_dir)
    history_fetcher, chain_fetcher = _history_and_chain_fetchers(auth, skill_dir)

    run = current_run()
    pool = (run.service if run is not None else get_service()).provider_pool
    prefetched = [pool.submit(history_fetcher, ticker), pool.submit(chain_fetcher, ticker)]
    try:
        held = _held_equity_row(ticker, skill_dir, auth)
    except BaseException:
        for fut in prefetched:
            fut.cancel()
        raise
    if held is not None:
        position = dict(held)
        held_flag = True
        shares = int(held.get("qty") or 0)
    else:
        try:
            df = history_fetcher(ticker)
        except Exception as exc:
            prefetched[1].cancel()
            raise RuntimeError(f"price history unavailable for {ticker}: {exc}") from exc
        spot = _spot_from_history(df)
        if spot is None:
            prefetched[1].cancel()
            raise RuntimeError(f"price history unavailable for {ticker}")
        position = {"symbol": ticker, "qty": 0, "last": spot}
        held_flag = False
        shares = 0

    base_meta = {
        "cache_ttl_sec": CACHE_TTL_SEC,
        "mode": "lookup",
        "ticker": ticker,
        "held": held_flag,
        "shares": shares,
    }
    payload = _build([position], history_fetcher, chain_fetcher, base_meta)
    if not held_flag and payload.get("covered_calls"):
        # Covered-call row is still useful as a hypothetical income setup.
        notes = list(payload.get("data_quality") or [])
        notes.append(f"{ticker}: covered call is hypothetical — shares not held")
        payload["data_quality"] = notes
    payload["meta"] = {"computed_at": datetime.now(timezone.utc).isoformat(), **base_meta}
    return payload


def _stamp_intel_provenance(payload: dict[str, Any], *, cache_hit: bool) -> dict[str, Any]:
    from data_provenance import operator_provenance

    raw_meta = payload.get("meta")
    meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
    computed = meta.get("computed_at") if isinstance(meta.get("computed_at"), str) else None
    held = meta.get("held")
    if held is False:
        note = "Not a held position. Spot is the last daily close. A covered-call row is hypothetical."
    else:
        note = "Intel uses the last daily close and the option chain from this compute. Not a live tick."
    if cache_hit:
        note = f"{note} Served from the short cache."
    raw_sources = meta.get("sources")
    sources: dict[str, Any] = raw_sources if isinstance(raw_sources, dict) else {}
    providers = sources.get("providers") or []
    fallback = next((p for p in providers if p != "schwab"), None)
    kind = "cached" if cache_hit else "delayed"
    if computed is None:
        kind = "missing"
    payload["provenance"] = operator_provenance(
        kind=kind,
        source="position intel",
        as_of=computed,
        fetched_at=sources.get("account_fetched_at") or computed,
        stale=True if meta.get("freshness") == "stale" else None,
        stale_after_sec=CACHE_TTL_SEC,
        note=note,
        fallback=fallback,
    )
    return payload


def _compute_payload() -> dict[str, Any]:
    from schwab_auth import DualSchwabAuth

    with DualSchwabAuth(skill_dir=SKILL_DIR) as auth:
        return compute_position_intel_payload(SKILL_DIR, auth=auth)


def _compute_lookup_payload(ticker: str) -> dict[str, Any]:
    from schwab_auth import DualSchwabAuth

    with DualSchwabAuth(skill_dir=SKILL_DIR) as auth:
        return compute_position_intel_lookup_payload(ticker, SKILL_DIR, auth=auth)


# --------------------------------------------------------------------------- #
# Serving
# --------------------------------------------------------------------------- #
def _serve_entry(entry: PayloadEntry, status: str, research: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = copy.deepcopy(entry.payload)
    meta = dict(payload.get("meta") or {})
    hit = status != "miss"
    age = int(max(0.0, time.time() - entry.stored_at))
    freshness = {"miss": "fresh", "hit": "cached", "stale": "stale"}[status]
    meta.update(
        {
            "cache_hit": hit,
            "cache_age_sec": age if hit else 0,
            "freshness": freshness,
            "cache": {
                "status": status,
                "hit": hit,
                "age_sec": age,
                "ttl_sec": CACHE_TTL_SEC,
                "stored_at": iso(entry.stored_at),
                "data_timestamp": entry.key.data_timestamp,
                "key_id": entry.key.key_id,
            },
            "scope_id": entry.key.context.scope_id,
        }
    )
    payload["meta"] = meta
    payload["research"] = research or {
        "request_id": entry.key.request_id,
        "job_id": entry.job_id,
        "status": "complete",
        "sections": complete_sections(payload),
        "completed_at": meta.get("computed_at"),
        "elapsed_ms": (meta.get("timings_ms") or {}).get("research_ms"),
    }
    return _stamp_intel_provenance(payload, cache_hit=hit)


def _serve_partial(context: IntelContext, security: str, partial: dict[str, Any], info: dict[str, Any]):
    payload: dict[str, Any] = {name: partial.get(name) or [] for name in TABLES}
    payload["summary"] = partial.get("summary") or {}
    payload["garch_params"] = partial.get("garch_params") or {}
    payload["data_quality"] = partial.get("data_quality") or []
    payload["overview"] = partial.get("overview") or []
    meta = dict(partial.get("meta") or {})
    if security == PORTFOLIO:
        meta.setdefault("mode", "portfolio")
    else:
        meta.setdefault("mode", "lookup")
        meta.setdefault("ticker", security)
    meta.setdefault("sources", summarize_sources({}))
    meta.update(
        {
            "computed_at": None,
            "cache_ttl_sec": CACHE_TTL_SEC,
            "cache_hit": False,
            "cache_age_sec": 0,
            "freshness": "pending",
            "cache": {"status": "miss", "hit": False, "age_sec": 0, "ttl_sec": CACHE_TTL_SEC},
            "request_id": info["request_id"],
            "model_version": context.model_version,
            "scope_id": context.scope_id,
        }
    )
    payload["meta"] = meta
    payload["research"] = info
    return _stamp_intel_provenance(payload, cache_hit=False)


def _job_view(job: Any, entry: PayloadEntry | None, status: str, subscriber: str | None = None) -> dict[str, Any]:
    partial, info = job.snapshot()
    if info["status"] == "complete" and job.result is not None:
        result = job.result
        age = time.time() - result.stored_at
        if age >= CACHE_TTL_SEC:
            return _serve_entry(result, "stale", info)
        owned = subscriber is None or subscriber in job.subscribers
        return _serve_entry(result, "miss" if owned else "hit", info)
    if info["status"] == "error":
        raise job.error or RuntimeError("position intel research failed")
    if entry is not None:
        # Keep the previous result intact and labelled while the new one runs.
        info = {**info, "showing_previous": True}
        return _serve_entry(entry, status, info)
    return _serve_partial(job.context, job.security, partial, info)


def serve_intel(
    context: IntelContext,
    security: str,
    compute: Callable[[], dict[str, Any]],
    *,
    refresh: bool = False,
    hydrate: bool = False,
    job_id: str | None = None,
    subscriber: str | None = None,
) -> dict[str, Any]:
    """Shared serving path for local and tenant routers."""
    started = time.perf_counter()
    service = get_service()
    entry, status = service.cached(context, security)
    lookup_ms = (time.perf_counter() - started) * 1000.0

    def _done(payload: dict[str, Any]) -> dict[str, Any]:
        payload["meta"]["response_ms"] = round((time.perf_counter() - started) * 1000.0, 2)
        payload["meta"]["cache_lookup_ms"] = round(lookup_ms, 3)
        return payload

    if hydrate and job_id:
        job = service.find_job(context, security, job_id)
        if job is not None:
            return _done(_job_view(job, entry, status, subscriber))
        if entry is not None and entry.job_id == job_id:
            return _done(_serve_entry(entry, status))
        raise LookupError("position intel research job not found")

    if not refresh and entry is not None and status == "hit":
        running = service.active_job(context, security) if hydrate else None
        if running is not None:
            service.attach(running, subscriber)
            return _done(_job_view(running, entry, status, subscriber))
        return _done(_serve_entry(entry, "hit"))

    if hydrate:
        job, _joined = service.submit(context, security, compute, refresh=refresh, subscriber=subscriber)
        return _done(_job_view(job, entry, status, subscriber))

    if not refresh and entry is not None and status == "stale":
        try:
            service.submit(context, security, compute)
        except RuntimeError as exc:
            LOG.warning("position intel background refresh skipped: %s", exc)
        return _done(_serve_entry(entry, "stale"))

    job, joined = service.submit(context, security, compute, refresh=refresh, waiter=True)
    result = service.wait(job)
    return _done(_serve_entry(result, "hit" if joined and not refresh else "miss"))


def _subscriber(value: str | None) -> str | None:
    return value or None


@router.get("/api/position-intel", response_model=ApiResponse)
def position_intel(
    request: Request,
    refresh: int = Query(default=0, ge=0, le=1),
    hydrate: int = Query(default=0, ge=0, le=1),
    job_id: str | None = Query(default=None, pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    auth: dict[str, str] = Depends(_require_api_key_if_set),
) -> ApiResponse:
    """Four Intel tables for open positions; cached ~5 min, refresh=1 recomputes."""
    try:
        context = resolve_intel_context(request, auth)
        return _ok(
            serve_intel(
                context,
                PORTFOLIO,
                lambda: _compute_payload(),
                refresh=bool(refresh),
                hydrate=bool(hydrate),
                job_id=job_id,
                subscriber=_subscriber(subscriber),
            )
        )
    except Exception as exc:
        return _err_response("position_intel", exc)


@router.get("/api/position-intel/lookup", response_model=ApiResponse)
def position_intel_lookup(
    request: Request,
    ticker: str = Query(..., min_length=1, max_length=12),
    refresh: int = Query(default=0, ge=0, le=1),
    hydrate: int = Query(default=0, ge=0, le=1),
    job_id: str | None = Query(default=None, pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    auth: dict[str, str] = Depends(_require_api_key_if_set),
) -> ApiResponse:
    """Single-ticker Intel tables for a manually entered symbol."""
    try:
        symbol = _normalize_ticker(ticker)
        if symbol is None:
            return ApiResponse(
                ok=False,
                error="Invalid ticker — use 1–10 letters/digits (e.g. AAPL, BRK.B).",
            )
        context = resolve_intel_context(request, auth)
        return _ok(
            serve_intel(
                context,
                symbol,
                lambda: _compute_lookup_payload(symbol),
                refresh=bool(refresh),
                hydrate=bool(hydrate),
                job_id=job_id,
                subscriber=_subscriber(subscriber),
            )
        )
    except Exception as exc:
        return _err_response("position_intel_lookup", exc)


@router.post("/api/position-intel/cancel", response_model=ApiResponse)
def position_intel_cancel(
    request: Request,
    request_id: str = Query(..., pattern=_ID_PATTERN),
    job_id: str = Query(..., pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    auth: dict[str, str] = Depends(_require_api_key_if_set),
) -> ApiResponse:
    """Release this caller's interest in a running research job."""
    try:
        context = resolve_intel_context(request, auth)
        outcome = get_service().cancel(context, request_id, job_id, _subscriber(subscriber))
        return _ok({"request_id": request_id, "job_id": job_id, "outcome": outcome})
    except Exception as exc:
        return _err_response("position_intel_cancel", exc)


__all__ = [
    "CACHE_TTL_SEC",
    "compute_position_intel_lookup_payload",
    "compute_position_intel_payload",
    "normalize_ticker",
    "request_identity",
    "resolve_intel_context",
    "router",
    "serve_intel",
]
