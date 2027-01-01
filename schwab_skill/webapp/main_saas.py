from __future__ import annotations

import copy
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import stripe
from celery.result import AsyncResult
from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from config import bootstrap_dotenv_into_environ
from execution import get_account_status

from ._shared import manual_jwt_entry_enabled as _shared_manual_jwt
from .audit import log_audit
from .backtest_hub import (
    annotate_run_list_item,
    artifact_detail,
    build_hub,
    compact_hub_payload,
    list_artifact_catalog,
    previous_summary_map,
    public_trade_progress,
    queue_position_map,
    resolve_artifact_path,
    result_metrics_summary,
    serialize_run,
    stored_result_parts,
)
from .backtest_labels import attach_run_labels
from .backtest_leaderboard import SCAN_CAP, leaderboard_item_from_parts
from .backtest_queue import create_and_queue_backtest
from .billing_stripe import (
    billing_enforcement_enabled,
    create_billing_portal_session,
    create_subscription_checkout_session,
    handle_stripe_event,
    stripe_event_id,
    stripe_event_type,
    stripe_event_type_supported,
    try_claim_stripe_webhook_event,
    user_has_paid_entitlement,
)
from .cors_config import build_allowed_origins
from .db import DATABASE_URL, Base, SessionLocal, engine
from .models import AppState, BacktestRun, Order, Position, ScanResult, User, UserCredential
from .prometheus_metrics import render_prometheus_text
from .redaction import safe_exception_message
from .response_helpers import json_default
from .route_helpers import (
    ok as _shared_ok,
)
from .route_helpers import (
    request_id as _shared_request_id,
)
from .route_helpers import (
    simple_err as _shared_simple_err,
)
from .routes.catalyst_scorecard import router as catalyst_scorecard_router
from .routes.platform_data import tenant_router as platform_data_tenant_router
from .routes.research_amd_tagged_cash_scopes import tenant_router as amd_tagged_cash_scopes_tenant_router
from .routes.research_candidate_company_operating_history import tenant_router as candidate_history_tenant_router
from .routes.research_company_evidence import tenant_router as research_company_evidence_router
from .routes.research_macro_canonical import tenant_router as macro_canonical_router
from .routes.secdata import router as secdata_router
from .routes.tenant_book import router as tenant_book_router
from .routes.tenant_event_probability import router as tenant_event_probability_router
from .routes.tenant_manual_portfolio import router as tenant_manual_portfolio_router
from .routes.tenant_position_intel import router as tenant_position_intel_router
from .routes.tenant_pricing import router as tenant_pricing_router
from .routes.tenant_research_desk import router as research_desk_router
from .routes.tenant_sharadar import router as tenant_sharadar_router
from .saas_redis import acquire_scan_cooldown, fixed_window_rate_limit, redis_ping, worker_busy_hint
from .scan_payload import parse_scan_run_body
from .schemas import (
    AnalyticsEventPayload,
    ApiResponse,
    BillingCheckoutPayload,
    EnableLiveTradingRequest,
    QueueUserBacktestRequest,
    SchwabCredentialUpsert,
    StrategyChatRequest,
    UpdateTradingHaltRequest,
)
from .security import (
    auth_session_cookie_name,
    decode_supabase_jwt,
    encrypt_secret,
    get_current_user,
    parse_json,
    parse_scopes,
    parse_token_expiry,
    require_paid_entitlement,
    utcnow_iso,
)
from .security_headers import SecurityHeadersMiddleware
from .static_assets import NoCacheStaticFiles, asset_manifest, render_dashboard_html
from .strategy_chat import run_strategy_chat
from .tasks import celery_app, phase2_stage1_for_user, scan_for_user
from .tenant_dashboard import _tenant_api_health_snapshot
from .tenant_dashboard import router as tenant_dashboard_router
from .tenant_runtime import (
    scan_runtime_prerequisite_errors,
    tenant_skill_dir,
    user_can_materialize_for_scan,
    user_has_account_session,
    user_schwab_ready_for_live_trading,
)

# Mirror local-mode behavior: promote schwab_skill/.env into process env
# before startup config and module imports read os.getenv.
bootstrap_dotenv_into_environ()

# Multi-tenant safety: SCHWAB_TOKEN_DIR is a single-user (local) setting that
# pins DualSchwabAuth's token files to one directory. In SaaS, tokens are
# per-tenant — materialized into an ephemeral skill dir from the DB. If this var
# is set on a SaaS host it overrides the per-tenant skill dir, so every request
# (and every tenant) reads/writes ONE shared token file on disk -> stale tokens,
# failed refreshes, and cross-tenant bleed. Strip it so per-tenant resolution
# always wins. (Root cause of a prod incident where re-auth never "stuck".)
_stray_token_dir = (os.environ.pop("SCHWAB_TOKEN_DIR", "") or "").strip()
if _stray_token_dir:
    logging.getLogger("webapp.saas").warning(
        "Ignoring SCHWAB_TOKEN_DIR=%s in SaaS mode; Schwab tokens are per-tenant.",
        _stray_token_dir,
    )

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
_ALEMBIC_INI = APP_DIR.parent / "alembic.ini"
LOG = logging.getLogger("webapp.saas")
_CELERY_INSPECT_CACHE_TTL_SEC = max(0.0, float(os.getenv("SAAS_CELERY_INSPECT_CACHE_SEC", "6")))
_CELERY_QUEUE_ESTIMATE_CACHE: tuple[float, dict[str, Any]] | None = None
_CELERY_WORKER_HEALTH_CACHE: tuple[float, dict[str, Any]] | None = None


def _alembic_config() -> Any:
    """Alembic Config pointing at this repo's migrations regardless of cwd.

    The web service may start from any working directory, so resolve
    ``script_location`` to an absolute path instead of relying on the relative
    value in ``alembic.ini``. The DB URL is supplied by ``alembic/env.py`` via
    ``webapp.db.DATABASE_URL``.
    """
    from alembic.config import Config

    cfg = Config(str(_ALEMBIC_INI))
    cfg.set_main_option("script_location", str(APP_DIR.parent / "alembic"))
    return cfg


if os.getenv("SAAS_BOOTSTRAP_SCHEMA", "").lower() in ("1", "true", "yes"):
    Base.metadata.create_all(bind=engine)
    if _ALEMBIC_INI.is_file():
        from alembic import command

        command.stamp(_alembic_config(), "saas006")
elif DATABASE_URL.startswith("sqlite"):
    Base.metadata.create_all(bind=engine)
# Production DB migrations: the Docker entrypoint runs Alembic when
# SAAS_RUN_ALEMBIC is set, but the live web service may run uvicorn directly.
# Self-heal by applying pending migrations at web startup so a deploy can never
# run new ORM models against an older schema. Idempotent (`upgrade head` is a
# no-op when current) and safe with a single web instance; if it fails the app
# refuses to start and Render keeps the previous (working) version live.
# Disable with SAAS_WEB_AUTO_MIGRATE=0 when migrations are applied out-of-band.
elif os.getenv("SAAS_WEB_AUTO_MIGRATE", "1").lower() in ("1", "true", "yes", "on") and _ALEMBIC_INI.is_file():
    from alembic import command

    LOG.info("Applying Alembic migrations on web startup (SAAS_WEB_AUTO_MIGRATE).")
    command.upgrade(_alembic_config(), "head")
    LOG.info("Alembic migrations are up to date.")


def _validate_startup_configuration() -> None:
    if not _is_production_like():
        return
    required = (
        "DATABASE_URL",
        "REDIS_URL",
        "CREDENTIAL_ENCRYPTION_KEY",
        "OAUTH_STATE_SECRET",
        "SUPABASE_URL",
        "SUPABASE_ANON_KEY",
        "SUPABASE_JWT_SECRET",
        "SUPABASE_JWT_AUDIENCE",
        "SUPABASE_JWT_ISSUER",
        "WEB_ALLOWED_ORIGINS",
    )
    missing = [key for key in required if not (os.getenv(key) or "").strip()]
    if missing:
        joined = ", ".join(missing)
        raise RuntimeError(f"Missing required production configuration: {joined}")


# SaaS workers and API processes use ephemeral, per-request DualSchwabAuth
# instances backed by tokens materialised from the per-tenant DB row. The
# 25-min background refresh thread that SchwabSession spawns by default leaks
# orphan threads across requests that race on Schwab's single-use refresh
# tokens and produce `400 unsupported_token_type` storms (which then degrade
# market quotes for the user). Disable the background refresh loop globally
# for SaaS processes; tokens get refreshed on demand via `force_refresh()`
# inside `get_current_quote_with_status()` and friends.
os.environ.setdefault("SCHWAB_AUTO_REFRESH", "0")

app = FastAPI(
    title="TradingBot SaaS API",
    version="1.0.0",
    description="Multi-tenant TradingBot API with JWT auth, encrypted credentials, and async workers.",
)

allowed_origins = build_allowed_origins()

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID", "Idempotency-Key"],
)

app.add_middleware(SecurityHeadersMiddleware)

app.mount("/static", NoCacheStaticFiles(directory=STATIC_DIR), name="static")

app.include_router(tenant_dashboard_router)
app.include_router(catalyst_scorecard_router)
app.include_router(secdata_router)
app.include_router(tenant_book_router)
app.include_router(tenant_position_intel_router)
app.include_router(tenant_manual_portfolio_router)
app.include_router(tenant_event_probability_router)
app.include_router(tenant_pricing_router)
app.include_router(tenant_sharadar_router)
app.include_router(research_desk_router)
app.include_router(amd_tagged_cash_scopes_tenant_router)
app.include_router(candidate_history_tenant_router)
app.include_router(research_company_evidence_router)
app.include_router(macro_canonical_router)
app.include_router(platform_data_tenant_router)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict):
        msg = str(detail.get("message") or detail.get("error") or detail)
    elif isinstance(detail, list):
        msg = "; ".join(str(item) for item in detail)
    else:
        msg = str(detail or "Request failed.")
    payload = _err(msg).model_dump()
    payload["detail"] = msg
    return JSONResponse(status_code=exc.status_code, content=payload)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse | PlainTextResponse:
    if request.url.path.startswith("/api/"):
        LOG.exception("Unhandled API error on %s: %s", request.url.path, exc)
        if _is_production_like():
            msg = "Internal server error."
        else:
            msg = f"Internal server error: {type(exc).__name__}: {str(exc)[:220]}"
        payload = _err(msg).model_dump()
        payload["detail"] = msg
        return JSONResponse(status_code=500, content=payload)
    LOG.exception("Unhandled non-API error on %s: %s", request.url.path, exc)
    return PlainTextResponse("Internal server error.", status_code=500)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next: Any) -> Any:
    rid = request.headers.get("x-request-id") or str(uuid.uuid4())
    request.state.request_id = rid
    t0 = time.perf_counter()
    ctx_token = None
    try:
        from logger_setup import request_id_var

        ctx_token = request_id_var.set(rid)
    except Exception as exc:
        LOG.debug("request_id context not set: %s", exc)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        try:
            from .prometheus_metrics import inc, observe

            inc("http_requests_total")
            if int(getattr(response, "status_code", 200)) >= 500:
                inc("http_5xx_total")
            observe("http_request_duration", time.perf_counter() - t0)
        except Exception as exc:
            LOG.debug("HTTP telemetry increment failed: %s", exc)
        return response
    finally:
        if ctx_token is not None:
            try:
                from logger_setup import request_id_var

                request_id_var.reset(ctx_token)
            except Exception as exc:
                LOG.debug("request_id context reset failed: %s", exc)


def _request_id(request: Request) -> str | None:
    return _shared_request_id(request)


def _ok(data: Any = None) -> ApiResponse:
    return _shared_ok(data)


def _err(message: str, data: Any = None) -> ApiResponse:
    return _shared_simple_err(message, data)


def _db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _auth_cookie_secure() -> bool:
    """Use Secure cookies on HTTPS / PaaS; allow plain HTTP for local dev."""
    raw = (os.getenv("AUTH_SESSION_COOKIE_SECURE") or "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    env = (os.getenv("ENV") or os.getenv("APP_ENV") or "").strip().lower()
    if env in ("dev", "development", "local"):
        return False
    if env in ("production", "prod", "staging"):
        return True
    # Render often omits ENV; without Secure, browsers may drop the session cookie on https://.
    if (os.getenv("RENDER") or "").strip():
        return True
    public_base = (
        (os.getenv("RENDER_EXTERNAL_URL") or "").strip()
        or (os.getenv("WEB_PUBLIC_ORIGIN") or "").strip()
        or (os.getenv("SAAS_FRONTEND_URL") or "").strip()
    ).lower()
    if public_base.startswith("https://"):
        return True
    return False


def _set_auth_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=auth_session_cookie_name(),
        value=token,
        httponly=True,
        secure=_auth_cookie_secure(),
        samesite="lax",
        max_age=60 * 60 * 24 * 7,  # 7 days; token exp still governs auth validity
        path="/",
    )


def _clear_auth_session_cookie(response: Response) -> None:
    # Must match set_cookie flags or browsers keep the Secure HttpOnly session cookie.
    response.delete_cookie(
        key=auth_session_cookie_name(),
        path="/",
        secure=_auth_cookie_secure(),
        httponly=True,
        samesite="lax",
    )


def _json_default(value: Any) -> Any:
    return json_default(value)


def _save_state(db: Session, user_id: str, key: str, payload: dict[str, Any]) -> None:
    row = db.query(AppState).filter(AppState.user_id == user_id, AppState.key == key).first()
    if not row:
        row = AppState(user_id=user_id, key=key, value_json=json.dumps(payload, default=_json_default))
        db.add(row)
    else:
        row.value_json = json.dumps(payload, default=_json_default)
    db.commit()


def _load_state(db: Session, user_id: str, key: str, default: dict[str, Any]) -> dict[str, Any]:
    row = db.query(AppState).filter(AppState.user_id == user_id, AppState.key == key).first()
    if not row:
        return default
    parsed = parse_json(row.value_json, default)
    return parsed if isinstance(parsed, dict) else default


def _save_user_task_binding(db: Session, user_id: str, task_scope: str, task_id: str) -> None:
    key = f"task_binding:{task_scope}:{task_id}"
    _save_state(
        db,
        user_id,
        key,
        {
            "task_id": task_id,
            "scope": task_scope,
            "bound_at": datetime.now(timezone.utc).isoformat(),
        },
    )


def _require_user_task_binding(db: Session, user_id: str, task_scope: str, task_id: str) -> None:
    key = f"task_binding:{task_scope}:{task_id}"
    row = db.query(AppState).filter(AppState.user_id == user_id, AppState.key == key).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found for this user.")


def _is_production_like() -> bool:
    env = (os.getenv("ENV") or os.getenv("APP_ENV") or "").strip().lower()
    if env in ("prod", "production", "staging"):
        return True
    if (os.getenv("RENDER") or "").strip():
        return True
    return False


_validate_startup_configuration()


def _require_metrics_access(
    request: Request,
    x_internal_key: str | None = Header(default=None, alias="X-Internal-Key"),
) -> None:
    configured = (os.getenv("WEB_INTERNAL_API_KEY") or "").strip()
    if configured:
        if not x_internal_key or x_internal_key != configured:
            raise HTTPException(status_code=401, detail="Invalid or missing X-Internal-Key.")
        return
    host = (request.client.host if request.client else "").strip()
    if host in ("127.0.0.1", "::1", "localhost"):
        return
    if _is_production_like():
        raise HTTPException(
            status_code=503,
            detail="Metrics endpoint requires WEB_INTERNAL_API_KEY in production.",
        )


def _is_schwab_linked(db: Session, user_id: str) -> bool:
    return user_has_account_session(db, user_id)


def _stripe_webhook_enabled() -> bool:
    return (os.getenv("SAAS_ENABLE_STRIPE_WEBHOOK", "1") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _scan_lifecycle_payload(
    task_id: str,
    task_status: str,
    *,
    worker_queue: dict[str, Any] | None = None,
    task_result: dict[str, Any] | None = None,
    last_scan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status = str(task_status or "pending").lower()
    phase_map = {
        "pending": "queued",
        "received": "queued",
        "started": "running",
        "retry": "running",
        "success": "completed",
        "failure": "failed",
        "revoked": "failed",
    }
    out: dict[str, Any] = {
        "mode": "saas",
        "transport": "celery",
        "job_id": (task_result or {}).get("job_id"),
        "task_id": task_id,
        "status": status,
        "phase": phase_map.get(status, status),
        "worker_queue": worker_queue or {},
        "signals_found": (task_result or {}).get("signals_found"),
        "scan_id": ((task_result or {}).get("diagnostics") or {}).get("scan_id")
        if isinstance((task_result or {}).get("diagnostics"), dict)
        else None,
    }
    if task_result is not None:
        out["result"] = task_result
    if last_scan is not None:
        out["last_scan"] = last_scan
    return out


def _scan_rate_limit(user_id: str) -> None:
    limit = int(os.getenv("SAAS_RATE_SCAN_PER_MIN", "12"))
    window = int(os.getenv("SAAS_RATE_LIMIT_WINDOW_SEC", "60"))
    ok, n = fixed_window_rate_limit(user_id, "scan", limit, window)
    if not ok:
        raise HTTPException(status_code=429, detail=f"Scan rate limit exceeded ({n}/{limit} per {window}s).")


def _scan_daily_limit_for_user(user: User) -> int:
    default = int(os.getenv("SAAS_SCAN_DAILY_LIMIT", "200"))
    trial = int(os.getenv("SAAS_SCAN_DAILY_LIMIT_TRIAL", "30"))
    status = (user.subscription_status or "").strip().lower()
    return trial if status == "trialing" else default


def _scan_daily_limit_check(user_id: str, user: User) -> tuple[int, int]:
    limit = _scan_daily_limit_for_user(user)
    if limit <= 0:
        return limit, 0
    ok, n = fixed_window_rate_limit(user_id, "scan_daily", limit, 86400)
    if not ok:
        raise HTTPException(
            status_code=429,
            detail=f"Daily scan quota exceeded ({n}/{limit} per rolling 24h window).",
        )
    return limit, n


def _celery_queue_estimate() -> dict[str, Any]:
    global _CELERY_QUEUE_ESTIMATE_CACHE
    now = time.monotonic()
    cached = _CELERY_QUEUE_ESTIMATE_CACHE
    if cached and (now - cached[0]) < _CELERY_INSPECT_CACHE_TTL_SEC:
        return cached[1]
    busy = worker_busy_hint()
    try:
        insp = celery_app.control.inspect(timeout=0.75)
        if not insp:
            out: dict[str, Any] = {
                "inspect_available": False,
                "busy_hint": busy,
                "worker_busy": bool(busy.get("busy")),
            }
            _CELERY_QUEUE_ESTIMATE_CACHE = (now, out)
            return out
        reserved = insp.reserved() or {}
        scheduled = insp.scheduled() or {}
        active = insp.active() or {}
        active_total = sum(len(v) for v in active.values())
        reserved_total = sum(len(v) for v in reserved.values())
        out = {
            "inspect_available": True,
            "reserved_total": reserved_total,
            "scheduled_total": sum(len(v) for v in scheduled.values()),
            "active_total": active_total,
            "busy_hint": busy,
            "worker_busy": bool(busy.get("busy")) or (active_total + reserved_total) > 0,
        }
        _CELERY_QUEUE_ESTIMATE_CACHE = (now, out)
        return out
    except Exception:
        if cached:
            return {
                **cached[1],
                "inspect_cached": True,
                "inspect_error": True,
                "busy_hint": busy,
                "worker_busy": bool(busy.get("busy")) or bool(cached[1].get("worker_busy")),
            }
        return {
            "inspect_available": False,
            "inspect_error": True,
            "busy_hint": busy,
            "worker_busy": bool(busy.get("busy")),
        }


def _celery_worker_health() -> dict[str, Any]:
    global _CELERY_WORKER_HEALTH_CACHE
    now = time.monotonic()
    cached = _CELERY_WORKER_HEALTH_CACHE
    if cached and (now - cached[0]) < _CELERY_INSPECT_CACHE_TTL_SEC:
        return cached[1]
    busy = worker_busy_hint()
    try:
        insp = celery_app.control.inspect(timeout=0.75)
        if not insp:
            out = {"reachable": False, "workers": 0, "queues": [], "busy_hint": busy}
            if busy.get("busy"):
                # Solo pool workers cannot answer inspect mid-scan.
                out.update(
                    {
                        "reachable": True,
                        "workers": 1,
                        "queues": ["scan", "orders", "celery"],
                        "busy_inferred": True,
                    }
                )
            _CELERY_WORKER_HEALTH_CACHE = (now, out)
            return out
        ping = insp.ping() or {}
        active_queues = insp.active_queues() or {}
        queues: set[str] = set()
        for worker_queues in active_queues.values():
            if not isinstance(worker_queues, list):
                continue
            for queue in worker_queues:
                if not isinstance(queue, dict):
                    continue
                name = str(queue.get("name") or "").strip()
                if name:
                    queues.add(name)
        out: dict[str, Any] = {
            "reachable": bool(ping),
            "workers": len(ping),
            "queues": sorted(queues),
            "busy_hint": busy,
        }
        if not ping and busy.get("busy"):
            out.update(
                {
                    "reachable": True,
                    "workers": 1,
                    "queues": sorted(queues | {"scan", "orders", "celery"}),
                    "busy_inferred": True,
                }
            )
        _CELERY_WORKER_HEALTH_CACHE = (now, out)
        return out
    except Exception:
        if busy.get("busy"):
            out = {
                "reachable": True,
                "workers": 1,
                "queues": ["scan", "orders", "celery"],
                "busy_inferred": True,
                "busy_hint": busy,
                "inspect_error": True,
            }
            _CELERY_WORKER_HEALTH_CACHE = (now, out)
            return out
        if cached:
            return {
                **cached[1],
                "inspect_cached": True,
                "inspect_error": True,
            }
        return {"reachable": False, "workers": 0, "queues": [], "inspect_error": True, "busy_hint": busy}


def _order_rate_limit(user_id: str) -> None:
    limit = int(os.getenv("SAAS_RATE_ORDER_PER_MIN", "30"))
    window = int(os.getenv("SAAS_RATE_LIMIT_WINDOW_SEC", "60"))
    ok, n = fixed_window_rate_limit(user_id, "order", limit, window)
    if not ok:
        raise HTTPException(status_code=429, detail=f"Order rate limit exceeded ({n}/{limit} per {window}s).")


def _backtest_rate_limit(user_id: str) -> None:
    limit = int(os.getenv("SAAS_RATE_BACKTEST_PER_HOUR", "6"))
    window = 3600
    ok, n = fixed_window_rate_limit(user_id, "backtest", limit, window)
    if not ok:
        raise HTTPException(status_code=429, detail=f"Backtest rate limit exceeded ({n}/{limit} per hour).")


@app.get("/")
def index() -> HTMLResponse:
    return render_dashboard_html(STATIC_DIR / "index.html")


@app.get("/simple")
def simple_dashboard() -> RedirectResponse:
    """Legacy focused-scan page, now a display-mode preset of the dashboard."""
    return RedirectResponse("/?display=simple", status_code=302)


@app.get("/cockpit")
def cockpit_page() -> RedirectResponse:
    """Legacy standalone cockpit page, now a screen of the main dashboard."""
    return RedirectResponse("/?screen=research#cockpitSection", status_code=302)


@app.get("/login")
def login_page() -> HTMLResponse:
    """Handoff for Supabase email / magic-link / PKCE callbacks.

    Supabase Site URL is often ``https://<host>/login``. A 302 to
    ``/?section=connect`` drops ``#access_token=…`` (implicit/magic-link) and
    ``?code=…`` (PKCE), so the dashboard never sees a session and users loop
    on "request another email". Serve a tiny same-document bounce that keeps
    query + hash, then lands on the connect deep link.
    """
    return HTMLResponse(
        """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <meta name="robots" content="noindex"/>
  <title>Signing in…</title>
</head>
<body>
  <p>Signing you in…</p>
  <script>
(function () {
  try {
    var params = new URLSearchParams(window.location.search || "");
    if (!params.has("section")) params.set("section", "connect");
    var q = params.toString();
    var dest = "/" + (q ? "?" + q : "") + (window.location.hash || "");
    window.location.replace(dest);
  } catch (err) {
    window.location.replace("/?section=connect");
  }
})();
  </script>
  <noscript><p><a href="/?section=connect">Continue to dashboard</a></p></noscript>
</body>
</html>
""",
        headers={"Cache-Control": "no-store"},
    )


def _scan_studio_public_config() -> dict[str, Any]:
    from core.scan_catalog import scan_studio_public_config

    return scan_studio_public_config()


@app.get("/api/public-config", response_model=ApiResponse)
def public_config() -> ApiResponse:
    """Non-secret client config (e.g. Supabase URL + anon key for browser sign-in)."""
    url = (os.getenv("SUPABASE_URL") or "").strip().rstrip("/")
    anon = (os.getenv("SUPABASE_ANON_KEY") or "").strip()
    configured_api_key = (os.getenv("WEB_API_KEY") or "").strip()
    supabase: dict[str, str] | None = None
    if url and anon:
        supabase = {"url": url, "anon_key": anon}
    schwab_oauth = bool(
        (os.getenv("SCHWAB_ACCOUNT_APP_KEY") or "").strip() and (os.getenv("SCHWAB_CALLBACK_URL") or "").strip()
    )
    schwab_market_oauth = bool(
        (os.getenv("SCHWAB_MARKET_APP_KEY") or "").strip() and (os.getenv("SCHWAB_MARKET_CALLBACK_URL") or "").strip()
    )
    plat_kill = (os.getenv("LIVE_TRADING_KILL_SWITCH") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    jwt_secret_ok = bool((os.getenv("SUPABASE_JWT_SECRET") or "").strip())
    jwks_ready = bool(url)  # ES256/RS256 access tokens verify via SUPABASE_URL + JWKS
    data: dict[str, Any] = {
        "supabase": supabase,
        "schwab_oauth": schwab_oauth,
        "schwab_market_oauth": schwab_market_oauth,
        "saas_mode": True,
        "runtime_mode": "saas",
        "ui_contract_version": "2026-04-webapp-stabilization",
        "scan_transport": "celery",
        "backtest_transport": "celery",
        "sse_enabled": False,
        "manual_jwt_entry_enabled": _shared_manual_jwt(default=False),
        "platform_live_trading_kill_switch": plat_kill,
        "api_key_required": bool(configured_api_key),
        "plugin_mode_writes_enabled": False,
        "ablation_writes_enabled": False,
        "scan_studio": _scan_studio_public_config(),
        # Helps hosted dashboards explain “works locally, not on Render” without exposing secrets.
        "auth_setup": {
            "supabase_sign_in_available": bool(url and anon),
            "jwt_secret_configured": jwt_secret_ok,
            "supabase_jwks_ready": jwks_ready,
            # True if server can verify at least one Supabase access-token style (HS256 via secret or asymmetric via JWKS).
            "jwt_verification_ready": jwt_secret_ok or jwks_ready,
        },
    }
    impl = (os.getenv("WEB_IMPLEMENTATION_GUIDE_URL") or "").strip()
    if impl.startswith(("http://", "https://")):
        data["implementation_guide_url"] = impl
    elif schwab_oauth or schwab_market_oauth:
        # Built-in end-user steps when the host does not set WEB_IMPLEMENTATION_GUIDE_URL
        data["implementation_guide_url"] = "/static/connect-schwab-guide.html"
    return _ok(data)


@app.get("/api/config", response_model=ApiResponse)
def config() -> ApiResponse:
    return _ok(
        {
            "trade_api_key_required": bool(os.getenv("WEB_API_KEY", "").strip()),
            "allowed_origins": allowed_origins,
        }
    )


@app.get("/api/scan-catalog", response_model=ApiResponse)
def scan_catalog() -> ApiResponse:
    """Timeframes, strategy descriptions, and scan universe presets for the dashboard studio."""
    from core.scan_catalog import build_scan_catalog_payload

    return _ok(build_scan_catalog_payload())


@app.get("/api/runtime-contract", response_model=ApiResponse)
def runtime_contract() -> ApiResponse:
    return _ok(
        {
            "runtime_mode": "saas",
            "scan_transport": "celery",
            "sse_enabled": False,
            "api_envelope": "ApiResponse",
            "ui_contract_version": "2026-04-webapp-stabilization",
            "identity": asset_manifest(STATIC_DIR).public(),
        }
    )


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics(
    request: Request,
    _auth: None = Depends(_require_metrics_access),
) -> PlainTextResponse:
    return PlainTextResponse(
        render_prometheus_text(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/api/health", response_model=ApiResponse)
def health() -> ApiResponse:
    url = (os.getenv("SUPABASE_URL") or "").strip()
    anon = (os.getenv("SUPABASE_ANON_KEY") or "").strip()
    rb = str(celery_app.conf.result_backend or "").strip()
    redis_ok = bool(rb) and not rb.startswith("memory")
    return _ok(
        {
            "status": "ok",
            "time": datetime.now(timezone.utc).isoformat(),
            "auth_mode": "jwt",
            "supabase_browser_auth": bool(url and anon),
            "supabase_jwt_secret_configured": bool((os.getenv("SUPABASE_JWT_SECRET") or "").strip()),
            "supabase_jwt_legacy_configured": bool((os.getenv("SUPABASE_JWT_SECRET_LEGACY") or "").strip()),
            "cors_allowed_origin_count": len(allowed_origins),
            "celery_redis_backend_configured": redis_ok,
        }
    )


@app.post("/api/auth/session", response_model=ApiResponse)
def auth_create_session(
    response: Response,
    payload: dict[str, Any] | None = Body(default=None),
) -> ApiResponse:
    """Exchange client JWT for HttpOnly cookie session (JWT remains validation source)."""
    body = payload or {}
    token = str(body.get("access_token") or body.get("token") or "").strip()
    if not token:
        raise HTTPException(status_code=400, detail="access_token is required.")
    claims = decode_supabase_jwt(token)
    if not str(claims.get("sub") or "").strip():
        raise HTTPException(status_code=401, detail="JWT missing subject claim.")
    _set_auth_session_cookie(response, token)
    return _ok({"session_cookie_set": True})


@app.delete("/api/auth/session", response_model=ApiResponse)
def auth_destroy_session(response: Response) -> ApiResponse:
    _clear_auth_session_cookie(response)
    return _ok({"session_cookie_cleared": True})


@app.get("/api/auth/session", response_model=ApiResponse)
def auth_session_status(
    request: Request,
    response: Response,
) -> ApiResponse:
    token = (request.cookies.get(auth_session_cookie_name()) or "").strip()
    if not token:
        return _ok({"authenticated": False, "email_verified": False})
    try:
        claims = decode_supabase_jwt(token)
    except HTTPException as exc:
        # Stale/invalid cookies should degrade to unauthenticated instead of
        # returning an auth error from this status endpoint.
        if 400 <= exc.status_code < 500:
            _clear_auth_session_cookie(response)
            return _ok({"authenticated": False, "email_verified": False})
        raise
    # A valid session implies the email was confirmed (OTP/magic link), so the UI
    # can treat the user as verified and never re-prompt "Verify email".
    return _ok(
        {
            "authenticated": True,
            "sub": claims.get("sub"),
            "email": claims.get("email"),
            "email_verified": True,
        }
    )


@app.get("/api/health/live", response_model=ApiResponse)
def health_live() -> ApiResponse:
    return _ok({"status": "live", "time": datetime.now(timezone.utc).isoformat()})


@app.get("/healthz", response_class=PlainTextResponse, include_in_schema=False)
def healthz_plaintext() -> PlainTextResponse:
    """Tiny plaintext liveness probe for uptime monitors and Render health checks."""
    return PlainTextResponse("ok", media_type="text/plain")


@app.get("/api/health/ready", response_model=ApiResponse)
def health_ready(response: Response) -> ApiResponse:
    db_ok = False
    try:
        s = SessionLocal()
        try:
            s.execute(text("SELECT 1"))
            db_ok = True
        finally:
            s.close()
    except Exception:
        db_ok = False
    redis_ok = redis_ping()
    worker = _celery_worker_health()
    worker_ok = bool(worker.get("reachable")) and bool(worker.get("workers", 0))
    required_queues = {"scan", "orders"}
    # Solo-pool workers cannot answer inspect mid-scan; busy_inferred already
    # synthesizes the required queues, but treat that path as queues_ok anyway.
    queues_ok = bool(worker.get("busy_inferred")) or required_queues.issubset(
        {str(q) for q in worker.get("queues", [])}
    )
    require_redis = os.getenv("SAAS_HEALTH_REQUIRE_REDIS", "1").lower() in ("1", "true", "yes")
    require_workers = os.getenv("SAAS_HEALTH_REQUIRE_WORKERS", "1").lower() in ("1", "true", "yes")
    ready = (
        db_ok
        and (redis_ok if require_redis else True)
        and (worker_ok if require_workers else True)
        and (queues_ok if require_workers else True)
    )
    if not ready:
        response.status_code = 503
    return _ok(
        {
            "status": "ready" if ready else "not_ready",
            "database": db_ok,
            "redis": redis_ok,
            "workers": worker,
            "required_queues": sorted(required_queues),
            "worker_ok": worker_ok,
            "queues_ok": queues_ok,
            "require_redis": require_redis,
            "require_workers": require_workers,
            "time": datetime.now(timezone.utc).isoformat(),
        }
    )


@app.get("/api/me", response_model=ApiResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(_db)) -> ApiResponse:
    linked = _is_schwab_linked(db, user.id)
    period_end = user.subscription_current_period_end.isoformat() if user.subscription_current_period_end else None
    next_steps: list[str] = []
    if not linked:
        next_steps.append("Connect Schwab account and market OAuth in Setup.")
    if linked and not bool(getattr(user, "live_execution_enabled", False)):
        next_steps.append("Review risk acknowledgement and enable live trading when ready.")
    if bool(getattr(user, "trading_halted", False)):
        next_steps.append("Trading is paused. Disable account pause in Strategy Presets to approve orders.")
    return _ok(
        {
            "id": user.id,
            "email": user.email,
            "email_verified": getattr(user, "email_verified_at", None) is not None,
            "email_verified_at": (
                user.email_verified_at.isoformat() if getattr(user, "email_verified_at", None) else None
            ),
            "provider": user.auth_provider,
            "schwab_linked": linked,
            "onboarding_required": not linked,
            "live_execution_enabled": bool(getattr(user, "live_execution_enabled", False)),
            "trading_halted": bool(getattr(user, "trading_halted", False)),
            "subscription_status": user.subscription_status,
            "subscription_current_period_end": period_end,
            "has_stripe_customer": bool(user.stripe_customer_id),
            "billing_enforced": billing_enforcement_enabled(),
            "subscription_active": user_has_paid_entitlement(user),
            "next_steps": next_steps,
        }
    )


@app.post("/api/analytics/event", response_model=ApiResponse)
def analytics_event(
    request: Request,
    payload: AnalyticsEventPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    event_name = str(payload.event or "").strip().lower().replace(" ", "_")
    if not event_name:
        raise HTTPException(status_code=400, detail="event is required.")
    props = payload.properties if isinstance(payload.properties, dict) else {}
    log_audit(
        db,
        action="product_analytics_event",
        user_id=user.id,
        detail={
            "event": event_name[:64],
            "properties": props,
            "occurred_at": utcnow_iso(),
            "source": "webapp_dashboard",
        },
        request_id=_request_id(request),
    )
    return _ok({"recorded": True, "event": event_name[:64]})


@app.post("/api/settings/enable-live-trading", response_model=ApiResponse)
def enable_live_trading(
    request: Request,
    payload: EnableLiveTradingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    if not payload.risk_acknowledged:
        raise HTTPException(status_code=400, detail="risk_acknowledged must be true.")
    if (payload.typed_phrase or "").strip() != "ENABLE":
        raise HTTPException(
            status_code=400,
            detail="Type the word ENABLE exactly to confirm you understand live orders are irreversible at market.",
        )
    ready, reason = user_schwab_ready_for_live_trading(db, user.id)
    if not ready:
        raise HTTPException(status_code=409, detail=reason)
    row = db.query(User).filter(User.id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    if row.live_execution_enabled:
        return _ok({"live_execution_enabled": True, "already_enabled": True})
    row.live_execution_enabled = True
    db.commit()
    db.refresh(row)
    log_audit(
        db,
        action="live_execution_enabled",
        user_id=row.id,
        detail={"source": "settings_enable_live_trading"},
        request_id=_request_id(request),
    )
    return _ok({"live_execution_enabled": True})


@app.patch("/api/settings/trading-halt", response_model=ApiResponse)
def update_trading_halt(
    request: Request,
    payload: UpdateTradingHaltRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    row = db.query(User).filter(User.id == user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    row.trading_halted = bool(payload.halted)
    db.commit()
    db.refresh(row)
    log_audit(
        db,
        action="trading_halt_updated",
        user_id=row.id,
        detail={"halted": row.trading_halted},
        request_id=_request_id(request),
    )
    return _ok({"trading_halted": row.trading_halted})


@app.post("/api/billing/checkout-session", response_model=ApiResponse)
def billing_checkout_session(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
    payload: BillingCheckoutPayload = Body(),
) -> ApiResponse:
    body = payload
    success = str(body.success_url) if body.success_url else (os.getenv("STRIPE_CHECKOUT_SUCCESS_URL") or "").strip()
    cancel = str(body.cancel_url) if body.cancel_url else (os.getenv("STRIPE_CHECKOUT_CANCEL_URL") or "").strip()
    if not success or not cancel:
        raise HTTPException(
            status_code=503,
            detail="Set STRIPE_CHECKOUT_SUCCESS_URL and STRIPE_CHECKOUT_CANCEL_URL or pass success_url and cancel_url in the request body.",
        )
    try:
        url = create_subscription_checkout_session(user, success, cancel)
    except RuntimeError as exc:
        LOG.warning(
            "billing_checkout_session failed for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="checkout_error"),
        )
        raise HTTPException(status_code=503, detail="Checkout session is temporarily unavailable.") from exc
    log_audit(
        db,
        action="billing_checkout_session_created",
        user_id=user.id,
        detail={},
        request_id=_request_id(request),
    )
    return _ok({"url": url})


@app.post("/api/billing/portal-session", response_model=ApiResponse)
def billing_portal_session(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    return_url = (os.getenv("STRIPE_PORTAL_RETURN_URL") or "").strip()
    if not return_url:
        raise HTTPException(
            status_code=503,
            detail="STRIPE_PORTAL_RETURN_URL is not configured.",
        )
    if not user.stripe_customer_id:
        raise HTTPException(
            status_code=409,
            detail="No Stripe customer on file. Complete checkout first.",
        )
    try:
        url = create_billing_portal_session(user, return_url)
    except RuntimeError as exc:
        LOG.warning(
            "billing_portal_session failed for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="portal_error"),
        )
        raise HTTPException(status_code=503, detail="Billing portal is temporarily unavailable.") from exc
    log_audit(
        db,
        action="billing_portal_session_created",
        user_id=user.id,
        detail={},
        request_id=_request_id(request),
    )
    return _ok({"url": url})


@app.post("/api/billing/webhook/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(_db)) -> Response:
    wh_secret = (os.getenv("STRIPE_WEBHOOK_SECRET") or "").strip()
    if not wh_secret:
        raise HTTPException(status_code=503, detail="STRIPE_WEBHOOK_SECRET is not configured.")

    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    if not sig:
        raise HTTPException(status_code=400, detail="Missing Stripe-Signature header.")

    try:
        event = stripe.Webhook.construct_event(payload, sig, wh_secret)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook payload.") from exc
    except stripe.error.SignatureVerificationError as exc:
        raise HTTPException(status_code=400, detail="Invalid Stripe signature.") from exc

    eid = stripe_event_id(event)
    if not eid:
        raise HTTPException(status_code=400, detail="Event missing id.")

    etype = stripe_event_type(event)
    supported = stripe_event_type_supported(etype)
    if not _stripe_webhook_enabled():
        LOG.warning(
            "Stripe webhook processing disabled; acknowledged event_id=%s type=%s supported=%s",
            eid,
            etype,
            supported,
        )
        return Response(status_code=200, content="disabled")

    if not try_claim_stripe_webhook_event(db, eid):
        return Response(status_code=200, content="duplicate")

    LOG.info("Stripe webhook received event_id=%s type=%s supported=%s", eid, etype, supported)
    try:
        handle_stripe_event(db, event)
        db.commit()
    except Exception:
        db.rollback()
        raise
    log_audit(
        db,
        action="billing_stripe_webhook",
        user_id=None,
        detail={"event_id": eid, "type": etype},
        request_id=_request_id(request),
    )
    return Response(status_code=200, content="ok")


@app.post("/api/credentials/schwab", response_model=ApiResponse)
def upsert_schwab_credentials(
    request: Request,
    payload: SchwabCredentialUpsert,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    row = db.query(UserCredential).filter(UserCredential.user_id == user.id).first()
    if not row:
        row = UserCredential(user_id=user.id)
        db.add(row)

    if payload.access_token:
        row.access_token_enc = encrypt_secret(payload.access_token)
    if payload.refresh_token:
        row.refresh_token_enc = encrypt_secret(payload.refresh_token)
    if payload.token_type is not None:
        row.token_type = payload.token_type
    row.expires_at = parse_token_expiry(payload.expires_at)
    row.scopes = parse_scopes(payload.scopes)

    if payload.account_oauth_json and payload.account_oauth_json.strip():
        row.account_token_payload_enc = encrypt_secret(payload.account_oauth_json.strip())
    if payload.market_oauth_json and payload.market_oauth_json.strip():
        row.market_token_payload_enc = encrypt_secret(payload.market_oauth_json.strip())

    if payload.access_token and payload.refresh_token and not (payload.account_oauth_json or "").strip():
        row.account_token_payload_enc = encrypt_secret(
            json.dumps(
                {
                    "access_token": payload.access_token,
                    "refresh_token": payload.refresh_token,
                    "token_type": (payload.token_type or "Bearer").strip() or "Bearer",
                }
            )
        )

    db.commit()
    db.refresh(row)

    _save_state(
        db,
        user.id,
        "onboarding",
        {
            "linked_at": utcnow_iso(),
            "schwab_linked": True,
            "wizard_required": False,
        },
    )
    log_audit(
        db,
        action="credentials_schwab_upsert",
        user_id=user.id,
        detail={"has_market_blob": bool(row.market_token_payload_enc)},
        request_id=_request_id(request),
    )
    return _ok({"schwab_linked": True, "updated_at": row.updated_at.isoformat() if row.updated_at else None})


@app.get("/api/credentials/status", response_model=ApiResponse)
def credential_status(user: User = Depends(get_current_user), db: Session = Depends(_db)) -> ApiResponse:
    row = db.query(UserCredential).filter(UserCredential.user_id == user.id).first()
    linked = _is_schwab_linked(db, user.id)
    expires_at = row.expires_at.isoformat() if row and row.expires_at else None
    return _ok({"schwab_linked": linked, "expires_at": expires_at, "onboarding_required": not linked})


@app.get("/api/onboarding/status", response_model=ApiResponse)
def onboarding_status(user: User = Depends(get_current_user), db: Session = Depends(_db)) -> ApiResponse:
    """Match local `main.py` onboarding payload shape: steps/start/elapsed at top level (not only under `wizard`)."""
    try:
        linked = _is_schwab_linked(db, user.id)
        api_health = _tenant_api_health_snapshot(db, user.id)
        target_mins = 20
        wizard_default: dict[str, Any] = {
            "started_at": None,
            "target_minutes": target_mins,
            "steps": {
                "connect": {"ok": False},
                "verify_token_health": {"ok": False},
                "test_scan": {"ok": False},
                "test_paper_order": {"ok": False},
            },
        }
        wizard = _load_state(db, user.id, "onboarding_wizard", default=copy.deepcopy(wizard_default))
        if not isinstance(wizard.get("steps"), dict):
            wizard["steps"] = dict(wizard_default["steps"])
        meta = _load_state(
            db,
            user.id,
            "onboarding",
            default={
                "linked_at": None,
                "schwab_linked": linked,
                "wizard_required": not linked,
            },
        )
        started_at = wizard.get("started_at")
        elapsed_minutes = None
        if isinstance(started_at, str) and started_at:
            try:
                dt = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
                elapsed_minutes = round((datetime.now(timezone.utc) - dt).total_seconds() / 60.0, 1)
            except Exception:
                elapsed_minutes = None
        _wsteps = wizard.get("steps")
        steps: dict[str, Any] = _wsteps if isinstance(_wsteps, dict) else {}
        completion = (
            bool((steps.get("connect") or {}).get("ok"))
            and bool((steps.get("verify_token_health") or {}).get("ok"))
            and bool((steps.get("test_scan") or {}).get("ok"))
            and bool((steps.get("test_paper_order") or {}).get("ok"))
        )
        tm = int(wizard.get("target_minutes") or target_mins)
        completed_under_target = bool(completion and elapsed_minutes is not None and elapsed_minutes <= tm)
        payload: dict[str, Any] = {
            **meta,
            "started_at": wizard.get("started_at"),
            "target_minutes": tm,
            "steps": steps,
            "elapsed_minutes": elapsed_minutes,
            "completed_under_target": completed_under_target,
            "schwab_linked": linked,
            "onboarding_required": not linked,
            "connection_status": "connected" if linked else "disconnected",
            "api_health": api_health,
            "wizard": wizard,
        }
        return _ok(payload)
    except Exception as exc:
        LOG.warning(
            "onboarding_status failed for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="onboarding_status_error"),
        )
        return _err("Unable to load onboarding status right now.")


@app.post("/api/scan", response_model=ApiResponse)
def run_scan(
    request: Request,
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
    body: dict[str, Any] | None = Body(default=None),
) -> ApiResponse:
    if not _is_schwab_linked(db, user.id):
        raise HTTPException(status_code=409, detail="Link Schwab account before running scans.")
    ok_scan, reason = user_can_materialize_for_scan(db, user.id)
    if not ok_scan:
        raise HTTPException(status_code=409, detail=reason)
    runtime_errors = scan_runtime_prerequisite_errors(require_llm_key=False)
    if runtime_errors:
        raise HTTPException(status_code=503, detail="; ".join(runtime_errors))
    try:
        scan_opts = parse_scan_run_body(body)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    # Forward platform model/runtime env into the queued scan context so the
    # worker always evaluates with the same enrichment config as the API
    # process (important when services drift in Render env settings).
    env_overrides = scan_opts.get("env_overrides") if isinstance(scan_opts, dict) else {}
    env_overrides = dict(env_overrides) if isinstance(env_overrides, dict) else {}
    env_overrides.setdefault("SIGNAL_TOP_N", "0")
    for key in (
        "MIROFISH_API_KEY",
        "XAI_API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_KEY",
        "LLM_BASE_URL",
        "LLM_MODEL_NAME",
        "DAYTIME_LLM_MODEL",
        "DAYTIME_LLM_BASE_URL",
        "ADVISORY_MODEL_ENABLED",
        "ADVISORY_MODEL_PATH",
        "ADVISORY_CONFIDENCE_HIGH",
        "ADVISORY_CONFIDENCE_LOW",
        "ADVISORY_REQUIRE_MODEL",
    ):
        val = (os.getenv(key) or "").strip()
        if val and key not in env_overrides:
            env_overrides[key] = val
    if env_overrides:
        scan_opts["env_overrides"] = env_overrides
    _scan_rate_limit(user.id)
    _scan_daily_limit_check(user.id, user)
    cooldown = int(os.getenv("SAAS_SCAN_COOLDOWN_SEC", "60"))
    if not acquire_scan_cooldown(user.id, cooldown):
        raise HTTPException(
            status_code=409,
            detail=f"A scan was started recently; wait up to {cooldown}s before retrying.",
        )
    scan_queue = "scan"
    task = scan_for_user.apply_async(args=[user.id, scan_opts], queue=scan_queue)
    LOG.info("Enqueued scan task user_id=%s task_id=%s queue=%s", user.id, task.id, scan_queue)
    _save_user_task_binding(db, user.id, "scan", task.id)
    log_audit(
        db,
        action="scan_queued",
        user_id=user.id,
        detail={
            "task_id": task.id,
            "scan_universe_mode": scan_opts.get("universe_mode"),
            "scan_universe_preset": scan_opts.get("universe_preset"),
            "scan_timeframe": scan_opts.get("scan_timeframe"),
            "scan_strategy_ids": list(scan_opts.get("strategy_ids") or []),
            "scan_custom_ticker_count": len(scan_opts.get("tickers") or []),
            "scan_has_strategy_overrides": bool(scan_opts.get("env_overrides")),
        },
        request_id=_request_id(request),
    )
    return _ok(
        {
            "task_id": task.id,
            "status": "queued",
            "worker_queue": _celery_queue_estimate(),
            "daily_scan_limit": _scan_daily_limit_for_user(user),
        }
    )


@app.get("/api/scan/{task_id}", response_model=ApiResponse)
def scan_task_status(
    task_id: str,
    include_recent: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    _require_user_task_binding(db, user.id, "scan", task_id)
    try:
        task = AsyncResult(task_id, app=celery_app)
        task_status = str(task.status or "unknown").lower()
        payload: dict[str, Any] = {
            "task_id": task_id,
            "status": task_status,
            "worker_queue": _celery_queue_estimate(),
        }
        if task.ready():
            result = task.result if isinstance(task.result, dict) else {"raw_result": str(task.result)}
            payload["result"] = result
    except Exception as exc:
        # Keep this endpoint JSON-stable even when broker/backend is flaky.
        LOG.warning(
            "scan_task_status unavailable task_id=%s: %s",
            task_id,
            safe_exception_message(exc, fallback="scan_task_status_error"),
        )
        busy = worker_busy_hint()
        return _ok(
            {
                "task_id": task_id,
                "status": "unknown",
                "worker_queue": {
                    "inspect_available": False,
                    "inspect_error": True,
                    "busy_hint": busy,
                    "worker_busy": bool(busy.get("busy")),
                },
                "status_error": safe_exception_message(exc, fallback="scan_task_status_error"),
            }
        )
    if include_recent:
        recent = (
            db.query(ScanResult)
            .filter(ScanResult.user_id == user.id)
            .order_by(ScanResult.created_at.desc())
            .limit(25)
            .all()
        )
        payload["recent_results"] = [
            {
                "id": row.id,
                "job_id": row.job_id,
                "ticker": row.ticker,
                "signal_score": row.signal_score,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "payload": parse_json(row.payload_json, {}),
            }
            for row in recent
        ]
    return _ok(payload)


@app.get("/api/scan-lifecycle", response_model=ApiResponse)
def scan_lifecycle(
    task_id: str | None = Query(default=None, max_length=64),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    worker_queue = _celery_queue_estimate()
    tid = (task_id or "").strip()
    if tid:
        _require_user_task_binding(db, user.id, "scan", tid)
        try:
            task = AsyncResult(tid, app=celery_app)
            result = None
            if task.ready():
                result = task.result if isinstance(task.result, dict) else {"raw_result": str(task.result)}
            return _ok(
                _scan_lifecycle_payload(
                    tid,
                    task.status,
                    worker_queue=worker_queue,
                    task_result=result,
                )
            )
        except Exception as exc:
            LOG.warning(
                "scan_lifecycle unavailable task_id=%s: %s",
                tid,
                safe_exception_message(exc, fallback="scan_lifecycle_error"),
            )
            # Return a degradable payload instead of bubbling non-JSON gateway errors.
            busy = worker_busy_hint()
            return _ok(
                _scan_lifecycle_payload(
                    tid,
                    "unknown",
                    worker_queue={
                        "inspect_available": False,
                        "inspect_error": True,
                        "busy_hint": busy,
                        "worker_busy": bool(busy.get("busy")),
                    },
                    task_result={"ok": False, "error": safe_exception_message(exc, fallback="scan_lifecycle_error")},
                )
            )
    last_scan = _load_state(
        db,
        user.id,
        "last_scan",
        default={
            "at": None,
            "signals_found": None,
            "job_id": None,
            "diagnostics": None,
            "diagnostics_summary": None,
            "strategy_summary": None,
        },
    )
    out = _scan_lifecycle_payload(
        "",
        "idle",
        worker_queue=worker_queue,
        task_result=None,
        last_scan=last_scan,
    )
    out["task_id"] = None
    out["status"] = "idle"
    out["phase"] = "idle"
    return _ok(out)


@app.get("/api/scan-results", response_model=ApiResponse)
def list_scan_results(
    limit: int = Query(default=5000, ge=1, le=5000),
    job_id: str | None = Query(default=None, max_length=64),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    q = db.query(ScanResult).filter(ScanResult.user_id == user.id)
    jid = (job_id or "").strip()
    if jid:
        q = q.filter(ScanResult.job_id == jid)
    rows = q.order_by(ScanResult.signal_score.desc(), ScanResult.created_at.desc()).limit(limit).all()
    tickers = sorted({str(row.ticker or "").upper() for row in rows if str(row.ticker or "").strip()})
    flagged_days_map: dict[str, int] = {}
    if tickers:
        day_counts = (
            db.query(
                ScanResult.ticker,
                func.count(func.distinct(func.date(ScanResult.created_at))),
            )
            .filter(ScanResult.user_id == user.id, ScanResult.ticker.in_(tickers))
            .group_by(ScanResult.ticker)
            .all()
        )
        flagged_days_map = {
            str(ticker or "").upper(): int(days or 0) for ticker, days in day_counts if str(ticker or "").strip()
        }
    return _ok(
        [
            {
                "id": row.id,
                "job_id": row.job_id,
                "ticker": row.ticker,
                "flagged_days": int(flagged_days_map.get(str(row.ticker or "").upper(), 0)),
                "signal_score": row.signal_score,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "payload": parse_json(row.payload_json, {}),
            }
            for row in rows
        ]
    )


@app.post("/api/orders/execute")
def execute_order(request: Request) -> None:
    """Removed: live orders must be staged (pending) then confirmed in-app with typed ticker."""
    LOG.warning(
        "Deprecated route called: /api/orders/execute request_id=%s client=%s",
        _request_id(request),
        request.client.host if request.client else "unknown",
    )
    raise HTTPException(
        status_code=410,
        detail={
            "message": "Direct order execution is disabled. Stage a trade with POST /api/pending-trades, then confirm with POST /api/trades/{id}/approve and a JSON body re-typing the ticker.",
            "pending_trades": "POST /api/pending-trades",
            "confirm": "POST /api/trades/{trade_id}/approve",
        },
    )


@app.get("/api/orders/{task_id}", response_model=ApiResponse)
def order_task_status(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(_db)) -> ApiResponse:
    _require_user_task_binding(db, user.id, "order", task_id)
    task = AsyncResult(task_id, app=celery_app)
    rows = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(25).all()
    return _ok(
        {
            "task_id": task_id,
            "task_status": task.status.lower(),
            "task_result": task.result if task.ready() else None,
            "orders": [
                {
                    "id": row.id,
                    "ticker": row.ticker,
                    "qty": row.qty,
                    "side": row.side,
                    "order_type": row.order_type,
                    "status": row.status,
                    "broker_order_id": row.broker_order_id,
                    "result": parse_json(row.result_json, {}),
                    "error_message": row.error_message,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ],
        }
    )


@app.get("/api/orders", response_model=ApiResponse)
def list_orders(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    rows = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(limit).all()
    return _ok(
        [
            {
                "id": row.id,
                "ticker": row.ticker,
                "qty": row.qty,
                "side": row.side,
                "order_type": row.order_type,
                "status": row.status,
                "result": parse_json(row.result_json, {}),
                "error_message": row.error_message,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    )


@app.get("/api/positions/sync", response_model=ApiResponse)
def sync_positions(
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
) -> ApiResponse:
    if not _is_schwab_linked(db, user.id):
        raise HTTPException(status_code=409, detail="Link Schwab account before syncing positions.")
    try:
        with tenant_skill_dir(db, user.id) as skill_dir:
            status_data = get_account_status(skill_dir=skill_dir)
    except Exception as exc:
        LOG.warning(
            "positions sync failed for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="positions_sync_error"),
        )
        return _err("Unable to sync positions right now.")
    if isinstance(status_data, str):
        return _err(status_data)

    inserted = 0
    accounts = status_data.get("accounts", [])
    for acc in accounts:
        sec = acc.get("securitiesAccount", acc)
        for pos in sec.get("positions", []):
            inst = pos.get("instrument", {})
            symbol = str(inst.get("symbol") or "").upper()
            if not symbol:
                continue
            qty = float(pos.get("longQuantity", 0) or pos.get("shortQuantity", 0) or 0)
            row = Position(
                user_id=user.id,
                symbol=symbol,
                qty=qty,
                avg_cost=float(pos.get("averagePrice", 0) or 0),
                market_value=float(pos.get("marketValue", 0) or 0),
            )
            db.add(row)
            inserted += 1
    db.commit()
    return _ok({"synced_positions": inserted})


@app.get("/api/positions", response_model=ApiResponse)
def list_positions(
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    rows = (
        db.query(Position)
        .filter(Position.user_id == user.id)
        .order_by(Position.as_of.desc(), Position.id.desc())
        .limit(limit)
        .all()
    )
    return _ok(
        [
            {
                "id": row.id,
                "symbol": row.symbol,
                "qty": row.qty,
                "avg_cost": row.avg_cost,
                "market_value": row.market_value,
                "as_of": row.as_of.isoformat() if row.as_of else None,
            }
            for row in rows
        ]
    )


@app.post("/api/backtest-runs", response_model=ApiResponse)
def queue_backtest_run(
    request: Request,
    payload: QueueUserBacktestRequest,
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
) -> ApiResponse:
    if not _is_schwab_linked(db, user.id):
        raise HTTPException(status_code=409, detail="Link Schwab account before running backtests.")
    ok_scan, reason = user_can_materialize_for_scan(db, user.id)
    if not ok_scan:
        raise HTTPException(status_code=409, detail=reason)
    _backtest_rate_limit(user.id)
    try:
        out = create_and_queue_backtest(db, user.id, payload.spec)
    except Exception as exc:
        LOG.warning(
            "backtest queue failed for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="backtest_queue_error"),
        )
        raise HTTPException(
            status_code=400, detail="Unable to queue backtest from the supplied strategy spec."
        ) from exc
    log_audit(
        db,
        action="backtest_queued",
        user_id=user.id,
        detail={"task_id": out.get("task_id"), "run_id": out.get("run_id")},
        request_id=_request_id(request),
    )
    return _ok(out)


def _backtest_result_summary(result: Any) -> dict[str, Any] | None:
    """Short metrics for list UI; full JSON remains on the run row."""
    if not isinstance(result, dict) or "total_trades" not in result:
        return None
    out: dict[str, Any] = {
        "total_trades": result.get("total_trades"),
        "win_rate_net": result.get("win_rate_net"),
        "total_return_net_pct": result.get("total_return_net_pct"),
        "cagr_net_pct": result.get("cagr_net_pct"),
        "max_drawdown_net_pct": result.get("max_drawdown_net_pct"),
        "profit_factor_net": result.get("profit_factor_net"),
    }
    findings = result.get("findings")
    if isinstance(findings, str) and findings.strip():
        snippet = findings.strip()
        out["findings_preview"] = snippet[:280] + ("…" if len(snippet) > 280 else "")
    return out


@app.get("/api/backtest-runs", response_model=ApiResponse)
def list_backtest_runs(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    rows = (
        db.query(BacktestRun)
        .filter(BacktestRun.user_id == user.id)
        .order_by(BacktestRun.created_at.desc())
        .limit(limit)
        .all()
    )
    payload: list[dict[str, Any]] = []
    for row in rows:
        parsed_result = parse_json(row.result_json, {}) if row.result_json else {}
        item: dict[str, Any] = {
            "id": row.id,
            "celery_task_id": row.celery_task_id,
            "status": row.status,
            "spec": parse_json(row.spec_json, {}),
            "error_message": row.error_message,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        annotate_run_list_item(item, parsed_result)
        payload.append(attach_run_labels(item))
    return _ok(payload)


@app.get("/api/backtest-runs/tasks/{task_id}", response_model=ApiResponse)
def backtest_run_task_status(
    task_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    row = db.query(BacktestRun).filter(BacktestRun.user_id == user.id, BacktestRun.celery_task_id == task_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found for this user.")
    task = AsyncResult(task_id, app=celery_app)
    payload: dict[str, Any] = {"task_id": task_id, "celery_status": task.status.lower()}
    if row:
        payload["run_id"] = row.id
        payload["db_status"] = row.status
        payload["error_message"] = row.error_message
        parsed = parse_json(row.result_json, {}) if row.result_json else {}
        final, _progress = stored_result_parts(parsed)
        if final is not None:
            payload["result"] = final
    if task.ready():
        tr = task.result
        payload["task_result"] = tr if isinstance(tr, dict) else {"raw_result": str(tr)}
    return _ok(payload)


def _serialize_saas_run(
    row: BacktestRun,
    *,
    include_result: bool = False,
    queue_position: int | None = None,
    previous_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = parse_json(row.result_json, {}) if row.result_json else {}
    final, progress = stored_result_parts(raw if isinstance(raw, dict) else {})
    spec = parse_json(row.spec_json, {})
    item = serialize_run(
        row,
        result=final,
        spec=spec if isinstance(spec, dict) else {},
        include_result=include_result,
        queue_busy=row.status in {"queued", "running"},
        queue_position=queue_position,
        previous_summary=previous_summary,
    )
    if row.status == "running":
        tape = public_trade_progress(progress)
        if tape is not None:
            item["progress"] = tape
    return item


def _saas_parse_result(raw: Any) -> dict[str, Any]:
    parsed = parse_json(raw, {}) if raw else {}
    return parsed if isinstance(parsed, dict) else {}


def _saas_queue_positions(db: Session, user_id: str) -> dict[str, int]:
    active = (
        db.query(BacktestRun)
        .filter(BacktestRun.user_id == user_id, BacktestRun.status.in_(("queued", "running")))
        .order_by(BacktestRun.created_at.asc())
        .all()
    )
    return queue_position_map(active)


@app.get("/api/backtest-hub", response_model=ApiResponse)
def saas_backtest_hub(
    limit: int = Query(default=15, ge=1, le=50),
    view: str = Query(default="summary"),
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    view_key = "full" if str(view or "").strip().lower() == "full" else "summary"
    rows = (
        db.query(BacktestRun)
        .filter(BacktestRun.user_id == user.id)
        .order_by(BacktestRun.created_at.desc())
        .limit(limit)
        .all()
    )
    positions = _saas_queue_positions(db, user.id)
    prev_map = previous_summary_map(rows, parse_result=_saas_parse_result)
    runs = [
        _serialize_saas_run(
            row,
            queue_position=positions.get(str(row.id)),
            previous_summary=prev_map.get(str(row.id)),
        )
        for row in rows
    ]
    last_scan: dict[str, Any] = {}
    board_rows = (
        db.query(BacktestRun)
        .filter(
            BacktestRun.user_id == user.id,
            BacktestRun.status == "success",
            BacktestRun.result_json.isnot(None),
        )
        .order_by(BacktestRun.created_at.desc())
        .limit(SCAN_CAP)
        .all()
    )
    leaderboard_runs = [
        leaderboard_item_from_parts(
            run_id=row.id,
            status=row.status,
            spec=parse_json(row.spec_json, {}) if row.spec_json else {},
            summary=_backtest_result_summary(_saas_parse_result(row.result_json)),
            created_at=row.created_at.isoformat() if row.created_at else None,
        )
        for row in board_rows
    ]
    try:
        with tenant_skill_dir(db, user.id) as skill_dir:
            payload = build_hub(
                skill_dir=skill_dir,
                runs=runs,
                queue_busy=any(r.get("status") == "running" for r in runs),
                concurrency_note="Hosted backtests share a worker queue (about 6 per hour).",
                last_scan=last_scan,
                leaderboard_runs=leaderboard_runs,
            )
            if view_key != "full" and isinstance(payload, dict):
                payload = compact_hub_payload(payload)
            elif isinstance(payload, dict):
                payload["view"] = "full"
            return _ok(payload)
    except Exception:
        payload = build_hub(
            skill_dir=Path("."),
            runs=runs,
            queue_busy=any(r.get("status") == "running" for r in runs),
            concurrency_note="Hosted backtests share a worker queue (about 6 per hour).",
            last_scan=last_scan,
            leaderboard_runs=leaderboard_runs,
        )
        if view_key != "full" and isinstance(payload, dict):
            payload = compact_hub_payload(payload)
        elif isinstance(payload, dict):
            payload["view"] = "full"
        return _ok(payload)


@app.get("/api/backtest-runs/{run_id}", response_model=ApiResponse)
def saas_backtest_run_detail(
    run_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    row = db.query(BacktestRun).filter(BacktestRun.user_id == user.id, BacktestRun.id == run_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Backtest run not found.")
    older = (
        db.query(BacktestRun)
        .filter(
            BacktestRun.user_id == user.id,
            BacktestRun.status == "success",
            BacktestRun.created_at < row.created_at,
        )
        .order_by(BacktestRun.created_at.desc())
        .first()
    )
    prev = result_metrics_summary(_saas_parse_result(older.result_json)) if older is not None else None
    positions = _saas_queue_positions(db, user.id)
    return _ok(
        _serialize_saas_run(
            row,
            include_result=True,
            queue_position=positions.get(str(row.id)),
            previous_summary=prev,
        )
    )


@app.post("/api/backtest-runs/{run_id}/cancel", response_model=ApiResponse)
def saas_cancel_backtest_run(
    run_id: str,
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
) -> ApiResponse:
    row = db.query(BacktestRun).filter(BacktestRun.user_id == user.id, BacktestRun.id == run_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Backtest run not found.")
    if row.status != "queued":
        raise HTTPException(
            status_code=409,
            detail="Only waiting jobs can be cancelled. A running replay cannot be stopped mid-flight.",
        )
    if row.celery_task_id:
        try:
            celery_app.control.revoke(row.celery_task_id, terminate=False)
        except Exception:
            LOG.warning("Could not revoke celery task %s", row.celery_task_id)
    row.status = "cancelled"
    row.error_message = "Cancelled before start."
    db.commit()
    return _ok({"id": row.id, "status": row.status})


@app.get("/api/backtest-artifacts", response_model=ApiResponse)
def saas_backtest_artifacts(
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    try:
        with tenant_skill_dir(db, user.id) as skill_dir:
            return _ok({"items": list_artifact_catalog(skill_dir)})
    except Exception:
        return _ok({"items": list_artifact_catalog(Path("."))})


@app.get("/api/backtest-artifacts/{name}", response_model=ApiResponse)
def saas_backtest_artifact_detail(
    name: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    try:
        with tenant_skill_dir(db, user.id) as skill_dir:
            if resolve_artifact_path(skill_dir, name) is None:
                raise HTTPException(status_code=404, detail="Artifact is not on the allowlist.")
            detail = artifact_detail(skill_dir, name)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="Artifact is not on the allowlist.") from None
    if detail is None:
        raise HTTPException(status_code=404, detail="Artifact is not on the allowlist.")
    return _ok(detail)


@app.post("/api/phase2/stage1-runs", response_model=ApiResponse)
def queue_phase2_stage1_run(
    request: Request,
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
) -> ApiResponse:
    if not _is_schwab_linked(db, user.id):
        raise HTTPException(status_code=409, detail="Link Schwab account before running Stage 1.")
    ok_scan, reason = user_can_materialize_for_scan(db, user.id)
    if not ok_scan:
        raise HTTPException(status_code=409, detail=reason)
    _backtest_rate_limit(user.id)
    phase2_queue = "phase2"
    task = phase2_stage1_for_user.apply_async(args=[user.id], queue=phase2_queue)
    LOG.info("Enqueued phase2 stage1 task user_id=%s task_id=%s queue=%s", user.id, task.id, phase2_queue)
    _save_user_task_binding(db, user.id, "phase2_stage1", task.id)
    log_audit(
        db,
        action="phase2_stage1_queued",
        user_id=user.id,
        detail={"task_id": task.id},
        request_id=_request_id(request),
    )
    return _ok({"task_id": task.id, "status": "queued"})


@app.get("/api/phase2/stage1-runs/tasks/{task_id}", response_model=ApiResponse)
def phase2_stage1_status(
    task_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(_db),
) -> ApiResponse:
    _require_user_task_binding(db, user.id, "phase2_stage1", task_id)
    task = AsyncResult(task_id, app=celery_app)
    payload: dict[str, Any] = {"task_id": task_id, "celery_status": task.status.lower()}
    row = db.query(AppState).filter(AppState.user_id == user.id, AppState.key == "phase2_stage1_status").first()
    if row and row.value_json:
        payload["status"] = parse_json(row.value_json, {})
    if task.ready():
        tr = task.result
        payload["task_result"] = tr if isinstance(tr, dict) else {"raw_result": str(tr)}
    return _ok(payload)


@app.post("/api/strategy-chat", response_model=ApiResponse)
def strategy_chat_endpoint(
    request: Request,
    payload: StrategyChatRequest,
    user: User = Depends(require_paid_entitlement),
    db: Session = Depends(_db),
) -> ApiResponse:
    if not (
        os.getenv("XAI_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or os.getenv("MIROFISH_API_KEY")
        or ""
    ).strip():
        raise HTTPException(
            status_code=503,
            detail="Strategy chat requires XAI_API_KEY, MIROFISH_API_KEY, or OPENAI_API_KEY.",
        )
    if not _is_schwab_linked(db, user.id):
        raise HTTPException(status_code=409, detail="Link Schwab account before using strategy chat.")
    ok_scan, reason = user_can_materialize_for_scan(db, user.id)
    if not ok_scan:
        raise HTTPException(status_code=409, detail=reason)
    _backtest_rate_limit(user.id)
    try:
        out = run_strategy_chat(db, user.id, payload.messages)
    except RuntimeError as exc:
        LOG.warning(
            "strategy chat runtime failure for user %s: %s",
            user.id,
            safe_exception_message(exc, fallback="strategy_chat_runtime_error"),
        )
        raise HTTPException(status_code=503, detail="Strategy chat is temporarily unavailable.") from exc
    except Exception:
        LOG.exception("strategy chat failed for user %s", user.id)
        return _err("Strategy chat request failed.")
    log_audit(
        db,
        action="strategy_chat",
        user_id=user.id,
        detail={"model": out.get("model")},
        request_id=_request_id(request),
    )
    return _ok(out)
