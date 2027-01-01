"""
Dual-session OAuth2 authentication for Schwab Developer API.

Maintains TWO separate authenticated sessions:
- Market Session: SCHWAB_MARKET_APP_KEY / SCHWAB_MARKET_APP_SECRET (OHLCV, quotes)
- Account Session: SCHWAB_ACCOUNT_APP_KEY / SCHWAB_ACCOUNT_APP_SECRET (orders, balances)

Tokens saved securely in local JSON files. Background refresh before expiry.

Each saved token payload is stamped with `_last_refresh_at` (ISO-8601 UTC)
so the dashboard can surface "refresh token expires in N days" warnings
before the 7-day Schwab TTL silently runs out. The marker is private — it
lives alongside the OAuth fields but is never sent back to Schwab.
"""

import base64
import json
import logging
import os
import threading
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from circuit_breaker import maybe_trip_breaker, schwab_circuit

LOG = logging.getLogger(__name__)

AUTH_URL = "https://api.schwabapi.com/v1/oauth/authorize"
TOKEN_URL = "https://api.schwabapi.com/v1/oauth/token"
REFRESH_INTERVAL_SEC = 25 * 60  # 25 minutes
KEY_ENV_VAR = "SCHWAB_TOKEN_ENCRYPTION_KEY"

# Schwab refresh token TTL is 7 days from issue. We surface warnings well
# before that so the operator has time to re-OAuth.
REFRESH_TOKEN_TTL_DAYS = 7
TOKEN_HEALTH_WARN_DAYS_REMAINING = 2.0  # < 2 days left  -> "warn"
TOKEN_HEALTH_CRITICAL_DAYS_REMAINING = 0.5  # < 12h left     -> "critical"


def _stamp_refresh_at(tokens: dict[str, Any]) -> dict[str, Any]:
    """Inject the wall-clock UTC time the refresh/exchange just succeeded.
    The marker is `_last_refresh_at` (private — not part of the OAuth spec)."""
    out = dict(tokens)
    out["_last_refresh_at"] = datetime.now(timezone.utc).isoformat()
    return out


def _parse_refresh_at(tokens: dict[str, Any] | None) -> datetime | None:
    if not tokens:
        return None
    raw = tokens.get("_last_refresh_at")
    if not isinstance(raw, str):
        return None
    try:
        # Python 3.11+ accepts trailing 'Z'; coerce just in case.
        normalized = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def compute_token_health(tokens: dict[str, Any] | None, now: datetime | None = None) -> dict[str, Any]:
    """Pure helper (testable without I/O): compute refresh-token age + status.

    Returns a dict with:
      - has_tokens (bool)
      - last_refresh_at (ISO str or None)
      - refresh_token_age_hours (float or None)
      - refresh_token_expires_at_estimate (ISO str or None)
      - hours_until_expiry (float or None — negative if past TTL)
      - status: "unknown" | "healthy" | "warn" | "critical" | "expired"
    """
    has_tokens = bool(tokens and tokens.get("refresh_token"))
    refreshed = _parse_refresh_at(tokens)
    now_dt = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)

    if not has_tokens:
        return {
            "has_tokens": False,
            "last_refresh_at": None,
            "refresh_token_age_hours": None,
            "refresh_token_expires_at_estimate": None,
            "hours_until_expiry": None,
            "status": "expired",
        }
    if refreshed is None:
        return {
            "has_tokens": True,
            "last_refresh_at": None,
            "refresh_token_age_hours": None,
            "refresh_token_expires_at_estimate": None,
            "hours_until_expiry": None,
            "status": "unknown",
        }

    age_hours = max(0.0, (now_dt - refreshed).total_seconds() / 3600.0)
    expires_at = refreshed + timedelta(days=REFRESH_TOKEN_TTL_DAYS)
    hours_until_expiry = (expires_at - now_dt).total_seconds() / 3600.0
    days_until_expiry = hours_until_expiry / 24.0

    if hours_until_expiry <= 0:
        status = "expired"
    elif days_until_expiry < TOKEN_HEALTH_CRITICAL_DAYS_REMAINING:
        status = "critical"
    elif days_until_expiry < TOKEN_HEALTH_WARN_DAYS_REMAINING:
        status = "warn"
    else:
        status = "healthy"

    return {
        "has_tokens": True,
        "last_refresh_at": refreshed.isoformat(),
        "refresh_token_age_hours": round(age_hours, 2),
        "refresh_token_expires_at_estimate": expires_at.isoformat(),
        "hours_until_expiry": round(hours_until_expiry, 2),
        "status": status,
    }


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    return base64.urlsafe_b64encode(kdf.derive(password.encode()))


def _get_encryption_key(secret: str) -> bytes:
    key_b64 = os.environ.get(KEY_ENV_VAR)
    if key_b64:
        return key_b64.encode() if isinstance(key_b64, str) else key_b64
    return _derive_key(secret, b"schwab_dual_auth_v1")


def _encrypt(data: dict, key: bytes) -> bytes:
    return Fernet(key).encrypt(json.dumps(data).encode())


def write_encrypted_token_file(token_path: Path, tokens: dict, client_secret: str) -> None:
    """
    Persist an OAuth token payload in the same Fernet format used by SchwabSession.
    Used by SaaS workers when materializing a per-tenant skill directory.

    Stamps `_last_refresh_at` so the dashboard's token-age health probe works
    for SaaS-materialised skill dirs too. Existing callers don't need to pass
    the timestamp — we capture it here at write time.
    """
    key = _get_encryption_key(client_secret)
    token_path = Path(token_path)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    with open(token_path, "wb") as f:
        f.write(_encrypt(_stamp_refresh_at(tokens), key))


def read_encrypted_token_file(token_path: Path, client_secret: str) -> dict | None:
    """Read a token payload written by ``write_encrypted_token_file``/SchwabSession.

    Returns the decrypted token dict, or ``None`` if the file is missing or
    cannot be decrypted. Used by SaaS workers to persist refreshed tokens back
    to the database after an operation (tokens are refreshed in-process and
    written to the per-tenant skill dir; this reads them back out).
    """
    token_path = Path(token_path)
    if not token_path.is_file():
        return None
    key = _get_encryption_key(client_secret)
    try:
        with open(token_path, "rb") as f:
            data = _decrypt(f.read(), key)
    except Exception:
        return None
    if not isinstance(data, dict) or "access_token" not in data:
        return None
    return data


def _decrypt(encrypted: bytes, key: bytes) -> dict | None:
    try:
        return json.loads(Fernet(key).decrypt(encrypted).decode())
    except Exception:
        return None


def _load_env(env_path: Path | None) -> dict:
    path = env_path or Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return {}
    creds = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, _, v = line.partition("=")
                creds[k.strip()] = v.strip().strip("\"'")
                if k.strip() not in os.environ:
                    os.environ[k.strip()] = creds[k.strip()]
    return creds


def get_authorization_url(client_id: str, redirect_uri: str) -> str:
    return f"{AUTH_URL}?{urllib.parse.urlencode({'response_type': 'code', 'client_id': client_id, 'redirect_uri': redirect_uri})}"


def extract_code_from_redirect(redirect_url: str) -> str | None:
    parsed = urllib.parse.urlparse(redirect_url)
    qs = urllib.parse.parse_qs(parsed.query)
    codes = qs.get("code", [])
    return urllib.parse.unquote(codes[0]) if codes else None


def exchange_code(client_id: str, client_secret: str, code: str, redirect_uri: str) -> dict:
    creds = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            resp = requests.post(
                TOKEN_URL,
                headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri},
                timeout=60,
            )
            if not resp.ok:
                detail = ""
                try:
                    payload = resp.json()
                    detail = str(payload)
                except Exception:
                    detail = (resp.text or "").strip()
                raise RuntimeError(
                    "OAuth code exchange failed "
                    f"(status={resp.status_code}, redirect_uri={redirect_uri}, detail={detail[:300]})"
                )
            schwab_circuit.record_success()
            return resp.json()
        except requests.exceptions.RequestException as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
                continue
            raise RuntimeError(f"OAuth code exchange request failed after retries: {exc}") from exc
    assert last_exc is not None
    raise RuntimeError(f"OAuth code exchange request failed: {last_exc}")


def refresh_tokens(client_id: str, client_secret: str, refresh_token: str) -> dict:
    creds = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            resp = requests.post(
                TOKEN_URL,
                headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "refresh_token", "refresh_token": refresh_token},
                timeout=60,
            )
            resp.raise_for_status()
            schwab_circuit.record_success()
            return resp.json()
        except requests.exceptions.RequestException as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(1.0 * (attempt + 1))
                continue
            raise RuntimeError(f"OAuth refresh request failed after retries: {exc}") from exc
    assert last_exc is not None
    raise RuntimeError(f"OAuth refresh request failed: {last_exc}")


class SchwabSession:
    """Single OAuth session with background token refresh."""

    def __init__(
        self,
        session_name: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        token_path: Path,
        skill_dir: Path,
        auto_refresh: bool | None = None,
    ):
        self.session_name = session_name
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.token_path = token_path
        self.skill_dir = skill_dir
        # When False, do NOT spawn the 25-min background refresh thread on token
        # load. Used by SaaS code paths that build an ephemeral DualSchwabAuth
        # per request: leaving the thread alive after the request finishes
        # leaks orphan threads that race on Schwab's single-use refresh tokens
        # and cause `400 unsupported_token_type` storms. If `auto_refresh` is
        # None (the default), the value is taken from the env var
        # SCHWAB_AUTO_REFRESH (set to "0"/"false" to disable globally).
        if auto_refresh is None:
            env_val = (os.environ.get("SCHWAB_AUTO_REFRESH") or "").strip().lower()
            if env_val in ("0", "false", "no", "off"):
                auto_refresh = False
            else:
                auto_refresh = True
        self.auto_refresh = auto_refresh
        self._tokens: dict | None = None
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def get_authorization_url(self) -> str:
        return get_authorization_url(self.client_id, self.redirect_uri)

    def complete_auth(self, redirect_url_or_code: str) -> dict:
        code = redirect_url_or_code
        if "code=" in redirect_url_or_code:
            code = extract_code_from_redirect(redirect_url_or_code) or redirect_url_or_code
        tokens = exchange_code(self.client_id, self.client_secret, code, self.redirect_uri)
        self._save_tokens(tokens)
        self._tokens = tokens
        self._start_refresh()
        return tokens

    def _save_tokens(self, tokens: dict) -> None:
        # Stamp `_last_refresh_at` on every save (initial OAuth, refresh loop,
        # and force_refresh all flow through here) so the dashboard health
        # probe can compute "days until refresh-token expiry" accurately.
        stamped = _stamp_refresh_at(tokens)
        key = _get_encryption_key(self.client_secret)
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        encrypted = _encrypt(stamped, key)
        with open(self.token_path, "wb") as f:
            f.write(encrypted)
        if self._token_sync_enabled:
            self._synced_raw = encrypted
        # Reflect the stamp into the in-memory cache so callers reading
        # `self._tokens["_last_refresh_at"]` see the persisted value.
        self._tokens = stamped

    def get_token_health(self) -> dict[str, Any]:
        """Return health info for this session's refresh token.
        Loads tokens from disk if not yet cached. Pure read — never refreshes."""
        with self._lock:
            cached = self._tokens
        if not cached and self.token_path.exists():
            # Read-only load; do not start the refresh thread for a health probe.
            key = _get_encryption_key(self.client_secret)
            try:
                with open(self.token_path, "rb") as f:
                    decrypted = _decrypt(f.read(), key)
                if decrypted and "access_token" in decrypted:
                    cached = decrypted
            except Exception as exc:
                LOG.debug("Token health read failed for %s (%s): %s", self.session_name, self.token_path, exc)
                cached = None
        return compute_token_health(cached)

    def load_tokens(self) -> bool:
        if not self.token_path.exists():
            return False
        key = _get_encryption_key(self.client_secret)
        with open(self.token_path, "rb") as f:
            data = _decrypt(f.read(), key)
        if not data or "access_token" not in data:
            return False
        self._tokens = data
        return True

    _token_sync_enabled = False

    def enable_token_sync(self) -> None:
        """Keep a long-lived session consistent with token files written by other processes."""
        self._sync_lock = threading.RLock()
        self._synced_raw: bytes | None = None
        self._synced_started = False
        self._token_sync_enabled = True

    def _sync_tokens_from_disk(self) -> None:
        try:
            with open(self.token_path, "rb") as f:
                raw = f.read()
        except OSError:
            return
        if raw == self._synced_raw and self._tokens:
            return
        key = _get_encryption_key(self.client_secret)
        data = _decrypt(raw, key)
        # Another process may be midway through a write; retry on the next call.
        if not isinstance(data, dict) or "access_token" not in data:
            return
        with self._lock:
            self._tokens = data
            self._synced_raw = raw

    def _refresh_synced_locked(self) -> bool:
        t = self._tokens
        if not t or "refresh_token" not in t:
            return False
        new = refresh_tokens(self.client_id, self.client_secret, t["refresh_token"])
        merged = {**t, **new}
        with self._lock:
            self._tokens = merged
        self._save_tokens(merged)
        return True

    def _refresh_synced(self, rejected_token: str | None = None) -> bool:
        with self._sync_lock:
            try:
                self._sync_tokens_from_disk()
                t = self._tokens
                current = t.get("access_token") if t else None
                # Another thread or process already replaced the rejected token.
                if rejected_token and current and current != rejected_token:
                    return True
                return self._refresh_synced_locked()
            except Exception as e:
                try:
                    maybe_trip_breaker(e, schwab_circuit)
                except Exception as inner:
                    LOG.debug("Circuit breaker hook failed during force_refresh: %s", inner)
                return False

    def _synced_background_refresh(self) -> float:
        """Refresh unless the saved token is still fresh; return seconds until the next check."""
        with self._sync_lock:
            if self._stop.is_set():
                return REFRESH_INTERVAL_SEC
            self._sync_tokens_from_disk()
            t = self._tokens
            if not t or "refresh_token" not in t:
                return REFRESH_INTERVAL_SEC
            last = _parse_refresh_at(t)
            if last is not None:
                age = (datetime.now(timezone.utc) - last).total_seconds()
                if 0 <= age < REFRESH_INTERVAL_SEC - 60:
                    return max(1.0, REFRESH_INTERVAL_SEC - age)
            self._refresh_synced_locked()
            LOG.debug("Token refresh succeeded for %s", self.session_name)
            return REFRESH_INTERVAL_SEC

    def _refresh_loop(self) -> None:
        import logging

        log = logging.getLogger(f"schwab_auth.{self.session_name}")
        wait_sec: float = REFRESH_INTERVAL_SEC
        while not self._stop.wait(timeout=wait_sec):
            wait_sec = REFRESH_INTERVAL_SEC
            if self._token_sync_enabled:
                try:
                    wait_sec = self._synced_background_refresh()
                except Exception as e:
                    maybe_trip_breaker(e, schwab_circuit)
                    log.warning("Token refresh failed for %s: %s", self.session_name, e)
                continue
            with self._lock:
                t = self._tokens
            if t and "refresh_token" in t:
                try:
                    new = refresh_tokens(self.client_id, self.client_secret, t["refresh_token"])
                    merged = {**t, **new}
                    with self._lock:
                        self._tokens = merged
                    self._save_tokens(merged)
                    log.debug("Token refresh succeeded for %s", self.session_name)
                except Exception as e:
                    # If network/DNS is unstable, avoid repeated refresh attempts.
                    maybe_trip_breaker(e, schwab_circuit)
                    log.warning("Token refresh failed for %s: %s", self.session_name, e)

    def _start_refresh(self) -> None:
        if not self.auto_refresh:
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._refresh_loop, daemon=True)
        self._thread.start()

    def stop_refresh(self) -> None:
        """Signal the background refresh thread to exit. Safe to call multiple times."""
        try:
            self._stop.set()
        except Exception as exc:
            LOG.debug("stop_refresh signal failed (%s): %s", self.session_name, exc)

    def get_access_token(self) -> str | None:
        if self._token_sync_enabled:
            with self._sync_lock:
                self._sync_tokens_from_disk()
                with self._lock:
                    t = self._tokens
                if t and not self._synced_started:
                    self._synced_started = True
                    self._start_refresh()
                return t.get("access_token") if t else None
        with self._lock:
            t = self._tokens
        if not t:
            if not self.load_tokens():
                return None
            self._start_refresh()
            with self._lock:
                t = self._tokens
        return t.get("access_token") if t else None

    def force_refresh(self) -> bool:
        """Refresh token now (for 401 recovery during long operations). Returns True if successful."""
        if self._token_sync_enabled:
            return self._refresh_synced()
        with self._lock:
            t = self._tokens
        if not t or "refresh_token" not in t:
            return False
        try:
            new = refresh_tokens(self.client_id, self.client_secret, t["refresh_token"])
            merged = {**t, **new}
            with self._lock:
                self._tokens = merged
            self._save_tokens(merged)
            return True
        except Exception as e:
            # If we fail due to unstable connectivity, mark the circuit.
            try:
                maybe_trip_breaker(e, schwab_circuit)
            except Exception as inner:
                LOG.debug("Circuit breaker hook failed during force_refresh: %s", inner)
            return False

    def ensure_authenticated(self) -> str:
        token = self.get_access_token()
        if not token:
            raise RuntimeError(
                f"Not authenticated for {self.session_name}. "
                f"Run auth: open {self.get_authorization_url()}, then complete_auth(redirect_url)"
            )
        return token


class DualSchwabAuth:
    """
    Dual-session manager: Market Session + Account Session.
    """

    def __init__(
        self,
        skill_dir: Path | str | None = None,
        auto_refresh: bool | None = None,
        token_dir: Path | str | None = None,
    ):
        self.skill_dir = Path(skill_dir or Path(__file__).resolve().parent)
        env = _load_env(self.skill_dir / ".env")

        # Where the encrypted token files live. Defaults to ``skill_dir`` to
        # preserve historical behaviour (and per-tenant isolation in SaaS,
        # which constructs one ``DualSchwabAuth`` per tenant skill dir and
        # never sets ``token_dir``/``SCHWAB_TOKEN_DIR``). The override exists so
        # single-user deploys on ephemeral hosts (e.g. Render web instances)
        # can point token storage at a persistent disk mount that lives
        # *outside* the read-only source tree.
        token_base = Path(token_dir or os.getenv("SCHWAB_TOKEN_DIR") or env.get("SCHWAB_TOKEN_DIR") or self.skill_dir)

        account_callback = (
            os.getenv("SCHWAB_CALLBACK_URL") or env.get("SCHWAB_CALLBACK_URL") or "https://127.0.0.1"
        ).strip()
        market_callback = (
            os.getenv("SCHWAB_MARKET_CALLBACK_URL") or env.get("SCHWAB_MARKET_CALLBACK_URL") or account_callback
        ).strip()

        market_key = (os.getenv("SCHWAB_MARKET_APP_KEY") or env.get("SCHWAB_MARKET_APP_KEY") or "").strip()
        market_secret = (os.getenv("SCHWAB_MARKET_APP_SECRET") or env.get("SCHWAB_MARKET_APP_SECRET") or "").strip()
        account_key = (os.getenv("SCHWAB_ACCOUNT_APP_KEY") or env.get("SCHWAB_ACCOUNT_APP_KEY") or "").strip()
        account_secret = (os.getenv("SCHWAB_ACCOUNT_APP_SECRET") or env.get("SCHWAB_ACCOUNT_APP_SECRET") or "").strip()

        self.market_session = SchwabSession(
            session_name="market",
            client_id=market_key,
            client_secret=market_secret,
            redirect_uri=market_callback,
            token_path=token_base / "tokens_market.enc",
            skill_dir=self.skill_dir,
            auto_refresh=auto_refresh,
        )
        self.account_session = SchwabSession(
            session_name="account",
            client_id=account_key,
            client_secret=account_secret,
            redirect_uri=account_callback,
            token_path=token_base / "tokens_account.enc",
            skill_dir=self.skill_dir,
            auto_refresh=auto_refresh,
        )

    def close(self) -> None:
        """Stop background refresh threads on both sessions. Idempotent."""
        try:
            self.market_session.stop_refresh()
        except Exception as exc:
            LOG.debug("market_session.stop_refresh cleanup: %s", exc)
        try:
            self.account_session.stop_refresh()
        except Exception as exc:
            LOG.debug("account_session.stop_refresh cleanup: %s", exc)

    def __enter__(self) -> "DualSchwabAuth":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def get_market_token(self) -> str:
        return self.market_session.ensure_authenticated()

    def get_account_token(self) -> str:
        return self.account_session.ensure_authenticated()

    def ensure_authenticated(self) -> str:
        """Alias for get_account_token for compatibility with guardrail client."""
        return self.get_account_token()

    def get_token_health(self) -> dict[str, Any]:
        """Aggregated refresh-token health for both sessions.

        Returns a dict with `market`, `account`, and a roll-up `status` set to
        the worst severity across the two (so the dashboard chip can pick
        a single colour). Severity order: expired > critical > warn > unknown
        > healthy.
        """
        market = self.market_session.get_token_health()
        account = self.account_session.get_token_health()
        severity = {"expired": 4, "critical": 3, "warn": 2, "unknown": 1, "healthy": 0}
        worst = max(market["status"], account["status"], key=lambda s: severity.get(s, 0))
        return {"market": market, "account": account, "status": worst}
