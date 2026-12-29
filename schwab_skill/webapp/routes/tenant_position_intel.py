"""SaaS Position Intelligence routes.

Mirrors ``routes/position_intel.py`` with JWT auth, per-tenant skill dirs,
and the shared scoped intel service keyed by tenant and brokerage session.
"""

from __future__ import annotations

import os
import threading
import weakref
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..billing_stripe import user_has_paid_entitlement
from ..db import SessionLocal, get_db
from ..models import User, UserCredential
from ..position_intel_service import IntelContext, current_run, digest, get_service, token_account_identity
from ..recovery_map import map_failure
from ..schemas import ApiResponse
from ..security import get_current_user
from ..tenant_runtime import (
    _account_token_dict,
    _market_token_dict,
    tenant_skill_dir,
    user_can_materialize_for_scan,
    user_has_account_session,
)
from .position_intel import (
    _ID_PATTERN,
    CACHE_TTL_SEC,
    PORTFOLIO,
    SKILL_DIR,
    compute_position_intel_lookup_payload,
    compute_position_intel_payload,
    model_version,
    normalize_ticker,
    research_config,
    serve_intel,
)

router = APIRouter(tags=["position-intel"])

_tenant_locks_guard = threading.Lock()
_tenant_locks: weakref.WeakValueDictionary[str, threading.Lock] = weakref.WeakValueDictionary()
_rotations: dict[str, str] = {}


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err_response(endpoint: str, exc: Exception) -> ApiResponse:
    mapped = map_failure(str(exc), source=endpoint)
    headline = f"{mapped.get('title', 'Error')}: {mapped.get('summary', 'Something went wrong.')}"
    raw = str(mapped.get("raw_error") or "").strip()
    summary = str(mapped.get("summary") or "")
    err_out = headline
    if raw and raw.lower() not in summary.lower():
        err_out = f"{headline} — {raw[:220]}"
    return ApiResponse(ok=False, error=err_out, data={"recovery": mapped})


def _credential(db: Session, user_id: str) -> UserCredential | None:
    return db.query(UserCredential).filter(UserCredential.user_id == user_id).first()


def _account_from_tokens(account: dict[str, Any] | None, market: dict[str, Any] | None) -> str:
    return digest("tenant-account", token_account_identity(account), token_account_identity(market))


def _tenant_account(row: UserCredential | None) -> str:
    if row is None:
        return _account_from_tokens(None, None)
    return _account_from_tokens(_account_token_dict(row), _market_token_dict(row))


def tenant_intel_context(db: Session, user: User) -> IntelContext:
    row = _credential(db, user.id)
    plan = str(getattr(user, "subscription_status", None) or "none").strip().lower()
    scope = "|".join(
        (
            "tenant",
            plan,
            "entitled" if user_has_paid_entitlement(user) else "unentitled",
            "live" if getattr(user, "live_execution_enabled", False) else "read",
            str(getattr(row, "scopes", None) or ""),
        )
    )
    return IntelContext(
        operator=digest("tenant", user.id),
        account=_tenant_account(row),
        permission_scope=scope,
        research_config=research_config(SKILL_DIR),
        model_version=model_version(),
    )


def _tenant_lock(user_id: str) -> threading.Lock:
    with _tenant_locks_guard:
        lock = _tenant_locks.get(user_id)
        if lock is None:
            lock = threading.Lock()
            _tenant_locks[user_id] = lock
        return lock


def _materialized_account(skill_dir: Path, *, own_market: bool) -> str | None:
    from schwab_auth import read_encrypted_token_file

    account_secret = (os.environ.get("SCHWAB_ACCOUNT_APP_SECRET") or "").strip()
    market_secret = (os.environ.get("SCHWAB_MARKET_APP_SECRET") or "").strip()
    if not account_secret or not (skill_dir / "tokens_account.enc").is_file():
        return None
    account = read_encrypted_token_file(skill_dir / "tokens_account.enc", account_secret)
    market = None
    if own_market and market_secret:
        market = read_encrypted_token_file(skill_dir / "tokens_market.enc", market_secret)
    return _account_from_tokens(account, market)


def _tenant_compute(
    user_id: str, context: IntelContext, compute: Callable[[Path, Any], dict[str, Any]]
) -> Callable[[], dict[str, Any]]:
    def _run() -> dict[str, Any]:
        from schwab_auth import DualSchwabAuth

        run = current_run()
        # One job per tenant at a time, so two jobs never rotate the same refresh token.
        lock = _tenant_lock(user_id)
        with lock:
            db = SessionLocal()
            try:
                row = _credential(db, user_id)
                current = _tenant_account(row)
                if current != context.account:
                    if _rotations.get(context.account) != current:
                        raise PermissionError("Schwab session changed before position intel started; retry.")
                    if run is not None:
                        run.service.follow_account_refresh(run.job, context.account, current)
                own_market = row is not None and _market_token_dict(row) is not None
                db.rollback()
                with tenant_skill_dir(db, user_id) as skill_dir:
                    with DualSchwabAuth(skill_dir=skill_dir, auto_refresh=False) as auth:
                        payload = compute(skill_dir, auth)
                    refreshed = _materialized_account(Path(skill_dir), own_market=own_market)
                if refreshed and refreshed != current and _tenant_account(_credential(db, user_id)) == refreshed:
                    with _tenant_locks_guard:
                        if len(_rotations) >= 256:
                            _rotations.clear()
                        _rotations[current] = refreshed
                    if run is not None:
                        run.service.follow_account_refresh(run.job, current, refreshed)
                return payload
            finally:
                db.close()

    return _run


@router.get("/api/position-intel", response_model=ApiResponse)
def tenant_position_intel(
    refresh: int = Query(default=0, ge=0, le=1),
    hydrate: int = Query(default=0, ge=0, le=1),
    job_id: str | None = Query(default=None, pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse:
    if not user_has_account_session(db, user.id):
        return ApiResponse(ok=False, error="Link Schwab account before loading position intel.")
    try:
        context = tenant_intel_context(db, user)
        compute = _tenant_compute(
            user.id, context, lambda skill_dir, auth: compute_position_intel_payload(skill_dir, auth=auth)
        )
        return _ok(
            serve_intel(
                context,
                PORTFOLIO,
                compute,
                refresh=bool(refresh),
                hydrate=bool(hydrate),
                job_id=job_id,
                subscriber=subscriber or None,
            )
        )
    except Exception as exc:
        return _err_response("position_intel", exc)


@router.get("/api/position-intel/lookup", response_model=ApiResponse)
def tenant_position_intel_lookup(
    ticker: str = Query(..., min_length=1, max_length=12),
    refresh: int = Query(default=0, ge=0, le=1),
    hydrate: int = Query(default=0, ge=0, le=1),
    job_id: str | None = Query(default=None, pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse:
    ok, reason = user_can_materialize_for_scan(db, user.id)
    if not ok:
        return ApiResponse(ok=False, error=reason)
    try:
        symbol = normalize_ticker(ticker)
        if symbol is None:
            return ApiResponse(
                ok=False,
                error="Invalid ticker — use 1–10 letters/digits (e.g. AAPL, BRK.B).",
            )
        context = tenant_intel_context(db, user)
        compute = _tenant_compute(
            user.id,
            context,
            lambda skill_dir, auth: compute_position_intel_lookup_payload(symbol, skill_dir, auth=auth),
        )
        return _ok(
            serve_intel(
                context,
                symbol,
                compute,
                refresh=bool(refresh),
                hydrate=bool(hydrate),
                job_id=job_id,
                subscriber=subscriber or None,
            )
        )
    except Exception as exc:
        return _err_response("position_intel_lookup", exc)


@router.post("/api/position-intel/cancel", response_model=ApiResponse)
def tenant_position_intel_cancel(
    request_id: str = Query(..., pattern=_ID_PATTERN),
    job_id: str = Query(..., pattern=_ID_PATTERN),
    subscriber: str | None = Query(default=None, pattern=_ID_PATTERN),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApiResponse:
    try:
        context = tenant_intel_context(db, user)
        outcome = get_service().cancel(context, request_id, job_id, subscriber or None)
        return _ok({"request_id": request_id, "job_id": job_id, "outcome": outcome})
    except Exception as exc:
        return _err_response("position_intel_cancel", exc)


__all__ = ["CACHE_TTL_SEC", "router", "tenant_intel_context"]
