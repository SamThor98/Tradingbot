"""Local dashboard operator authentication.

Private reads and every write require a configured operator secret.
Loopback binding is not authentication. When ``WEB_API_KEY`` is unset, a
gitignored local key file is created for the operator desk. The secret is
never logged and never placed in URLs or static JavaScript.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

LOG = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
LOCAL_OPERATOR_KEY_PATH = SKILL_DIR / ".runtime" / "local_operator_key"
SESSION_COOKIE = "olc_operator_session"
SESSION_TTL_SEC = 12 * 60 * 60
_SESSION_VERSION = "v1"

PUBLIC_EXACT_PATHS = frozenset(
    {
        "/",
        "/os",
        "/os/",
        "/OS",
        "/simple",
        "/login",
        "/legal.html",
        "/cockpit",
        "/healthz",
        "/api/health",
        "/api/public-config",
        "/api/auth/session",
        "/api/scan-catalog",
        "/favicon.ico",
    }
)
PUBLIC_PREFIXES = (
    "/static/",
    "/api/oauth/",
)

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_production_like() -> bool:
    env = (os.getenv("ENV") or os.getenv("APP_ENV") or "").strip().lower()
    return env in ("prod", "production", "staging") or bool((os.getenv("RENDER") or "").strip())


def _read_key_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def configured_operator_secret(*, create_local_file: bool = True) -> str:
    """Return the operator secret, or empty when authentication cannot be established."""
    env_key = (os.getenv("WEB_API_KEY") or "").strip()
    if env_key:
        return env_key
    local_override = (os.getenv("WEB_LOCAL_OPERATOR_KEY") or "").strip()
    if local_override:
        return local_override
    if is_production_like():
        return ""
    existing = _read_key_file(LOCAL_OPERATOR_KEY_PATH)
    if existing:
        return existing
    if not create_local_file:
        return ""
    if os.getenv("PYTEST_CURRENT_TEST"):
        return ""
    try:
        LOCAL_OPERATOR_KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_urlsafe(32)
        LOCAL_OPERATOR_KEY_PATH.write_text(generated + "\n", encoding="utf-8")
        try:
            os.chmod(LOCAL_OPERATOR_KEY_PATH, 0o600)
        except OSError:
            pass
        LOG.warning(
            "WEB_API_KEY is unset. A local operator key file was created at %s. "
            "Enter that key in the dashboard. The secret is not logged.",
            LOCAL_OPERATOR_KEY_PATH,
        )
        return generated
    except OSError as exc:
        LOG.warning("Could not create local operator key file: %s", exc)
        return ""


def operator_auth_configured() -> bool:
    return bool(configured_operator_secret(create_local_file=not bool(os.getenv("PYTEST_CURRENT_TEST"))))


def _sign_session(secret: str, expires_at: int, nonce: str) -> str:
    payload = f"{_SESSION_VERSION}.{expires_at}.{nonce}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def issue_session_token(secret: str, *, now: int | None = None) -> str:
    issued = int(now if now is not None else time.time())
    expires_at = issued + SESSION_TTL_SEC
    nonce = secrets.token_hex(16)
    sig = _sign_session(secret, expires_at, nonce)
    return f"{_SESSION_VERSION}.{expires_at}.{nonce}.{sig}"


def session_token_valid(secret: str, token: str, *, now: int | None = None) -> bool:
    parts = str(token or "").split(".")
    if len(parts) != 4 or parts[0] != _SESSION_VERSION:
        return False
    try:
        expires_at = int(parts[1])
    except ValueError:
        return False
    nonce = parts[2]
    sig = parts[3]
    if not nonce or not sig:
        return False
    current = int(now if now is not None else time.time())
    if expires_at < current:
        return False
    expected = _sign_session(secret, expires_at, nonce)
    return hmac.compare_digest(expected, sig)


def _header_key(request: Request, x_api_key: str | None) -> str:
    if x_api_key and str(x_api_key).strip():
        return str(x_api_key).strip()
    return str(request.headers.get("x-api-key") or "").strip()


def operator_key_matches(provided: str, secret: str | None = None) -> bool:
    expected = secret if secret is not None else configured_operator_secret()
    got = str(provided or "").strip()
    if not expected or not got:
        return False
    return hmac.compare_digest(got, expected)


def request_is_authenticated(request: Request, *, x_api_key: str | None = None) -> bool:
    secret = configured_operator_secret()
    if not secret:
        return False
    provided = _header_key(request, x_api_key)
    if provided and hmac.compare_digest(provided, secret):
        return True
    cookie = str(request.cookies.get(SESSION_COOKIE) or "").strip()
    return bool(cookie) and session_token_valid(secret, cookie)


def is_public_path(path: str, method: str) -> bool:
    if method.upper() == "OPTIONS":
        return True
    clean = path.split("?", 1)[0]
    if clean in PUBLIC_EXACT_PATHS:
        return True
    return any(clean.startswith(prefix) for prefix in PUBLIC_PREFIXES)


def authenticate_operator(
    request: Request,
    *,
    x_api_key: str | None = None,
    x_user: str | None = None,
    write: bool = False,
) -> dict[str, str]:
    secret = configured_operator_secret()
    actor = (x_user or request.headers.get("x-user") or "web-user").strip() or "web-user"
    if not secret:
        raise HTTPException(
            status_code=503,
            detail=(
                "Operator authentication is not configured. Set WEB_API_KEY or unlock "
                "the local operator key file. Private data and trade writes are locked."
            ),
        )
    if not request_is_authenticated(request, x_api_key=x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing operator credentials.")
    return {"actor": actor}


def apply_no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"


def attach_session_cookie(response: Response, token: str, *, secure: bool) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        secure=secure,
        samesite="strict",
        max_age=SESSION_TTL_SEC,
        path="/",
    )


def clear_session_cookie(response: Response, *, secure: bool) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/", secure=secure, httponly=True, samesite="strict")


class LocalOperatorAuthMiddleware:
    """Fail closed on private local API reads and every API write."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = str(scope.get("method") or "GET").upper()
        path = str(scope.get("path") or "")
        if is_public_path(path, method) or not path.startswith("/api/"):
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive=receive)
        secret = configured_operator_secret()
        if not secret:
            response = JSONResponse(
                status_code=503,
                content={
                    "ok": False,
                    "error": (
                        "Operator authentication is not configured. Set WEB_API_KEY or unlock "
                        "the local operator key file. Private data and trade writes are locked."
                    ),
                    "data": None,
                },
            )
            apply_no_store(response)
            await response(scope, receive, send)
            return
        if not request_is_authenticated(request):
            response = JSONResponse(
                status_code=401,
                content={
                    "ok": False,
                    "error": "Invalid or missing operator credentials.",
                    "data": None,
                },
            )
            apply_no_store(response)
            await response(scope, receive, send)
            return

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                existing = {k.lower() for k, _v in headers}
                if b"cache-control" not in existing:
                    headers.append((b"cache-control", b"no-store, max-age=0"))
                if b"pragma" not in existing:
                    headers.append((b"pragma", b"no-cache"))
                message = dict(message)
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


def public_auth_flags() -> dict[str, Any]:
    configured = operator_auth_configured()
    source = "unset"
    if (os.getenv("WEB_API_KEY") or "").strip():
        source = "web_api_key"
    elif (os.getenv("WEB_LOCAL_OPERATOR_KEY") or "").strip():
        source = "local_operator_env"
    elif configured:
        source = "local_operator_file"
    return {
        "api_key_required": True,
        "operator_auth_configured": configured,
        "operator_auth_source": source,
        "private_data_locked": not configured,
        "trade_writes_locked": not configured,
        "local_operator_key_file": str(LOCAL_OPERATOR_KEY_PATH) if source == "local_operator_file" else None,
    }
