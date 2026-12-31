"""SEC data cache paths, User-Agent, and rate limits."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_USER_AGENT = "Sam Thoresen samthoresen1@gmail.com"
TICKER_RE_PATTERN = r"^[A-Z][A-Z0-9.\-]{0,9}$"


def skill_root(skill_dir: Path | None = None) -> Path:
    if skill_dir is not None:
        return Path(skill_dir)
    return Path(__file__).resolve().parents[2]


def default_cache_dir() -> Path:
    from core.platform_data import platform_data_dir

    return platform_data_dir() / "secdata"


def cache_dir(skill_dir: Path | None = None) -> Path:
    from config import get_secdata_cache_dir

    raw = get_secdata_cache_dir(skill_dir)
    path = Path(raw).expanduser() if raw else default_cache_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_agent(skill_dir: Path | None = None) -> str:
    from config import get_edgar_user_agent, get_sec_user_agent, is_real_edgar_user_agent

    for candidate in (
        get_sec_user_agent(skill_dir),
        get_edgar_user_agent(skill_dir),
        DEFAULT_USER_AGENT,
    ):
        if is_real_edgar_user_agent(candidate):
            return str(candidate).strip()
    return DEFAULT_USER_AGENT


def edgar_rps(skill_dir: Path | None = None) -> float:
    from config import get_secdata_edgar_rps

    return get_secdata_edgar_rps(skill_dir)


def cache_hours(skill_dir: Path | None = None) -> float:
    from config import get_secdata_cache_hours

    return get_secdata_cache_hours(skill_dir)


def offline(skill_dir: Path | None = None) -> bool:
    from config import get_secdata_offline

    if get_secdata_offline(skill_dir):
        return True
    raw = (os.environ.get("SECDATA_OFFLINE") or "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def safe_cache_path(root: Path, *parts: str) -> Path:
    root = root.resolve()
    candidate = root.joinpath(*parts).resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError("cache path escaped secdata root")
    return candidate
