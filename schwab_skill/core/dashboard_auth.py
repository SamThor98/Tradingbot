"""Resolve credentials for internal clients calling the dashboard API.

Uses the same precedence as the dashboard: process environment, then the
skill's .env (which the dashboard promotes at startup), then the existing local
operator key file. Never creates a key.
"""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def dashboard_operator_key(base_url: str, skill_dir: Path | None = None) -> str:
    env_key = (os.environ.get("WEB_API_KEY") or "").strip()
    if env_key:
        return env_key

    try:
        host = (urlparse(str(base_url or "")).hostname or "").lower()
    except ValueError:
        return ""
    # Fallback credentials belong to this machine's dashboard only.
    if host not in _LOOPBACK:
        return ""

    import config
    from webapp import local_auth

    file_env = config._load_env(Path(skill_dir) if skill_dir is not None else None)

    def value(name: str) -> str:
        return str(os.environ.get(name) or "").strip() or str(file_env.get(name) or "").strip()

    web_key = value("WEB_API_KEY")
    if web_key:
        return web_key
    local_override = value("WEB_LOCAL_OPERATOR_KEY")
    if local_override:
        return local_override

    environment = (value("ENV") or value("APP_ENV")).lower()
    if environment in ("prod", "production", "staging") or value("RENDER"):
        return ""

    return local_auth.configured_operator_secret(create_local_file=False)
