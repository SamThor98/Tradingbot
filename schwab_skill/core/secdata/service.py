"""Public payload builders for the SEC research data APIs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .clocks import require_as_of
from .fundamentals import build_fundamentals
from .insiders import build_cluster_buy_list, build_insiders
from .institutions import build_institutions
from .profile import build_profile
from .settings import TICKER_RE_PATTERN, skill_root

TICKER_RE = re.compile(TICKER_RE_PATTERN)


def normalize_symbol(symbol: str) -> str | None:
    ticker = str(symbol or "").strip().upper()
    if not TICKER_RE.match(ticker):
        return None
    return ticker


def profile_payload(
    symbol: str, *, as_of: str | None = None, skill_dir: Path | None = None, **kwargs: Any
) -> dict[str, Any]:
    ticker = normalize_symbol(symbol)
    if ticker is None:
        raise ValueError("invalid ticker")
    kwargs.setdefault("allow_fetch", False)
    return build_profile(ticker, skill_dir=skill_dir or skill_root(), as_of=require_as_of(as_of), **kwargs)


def insiders_payload(
    symbol: str, *, as_of: str | None = None, skill_dir: Path | None = None, **kwargs: Any
) -> dict[str, Any]:
    ticker = normalize_symbol(symbol)
    if ticker is None:
        raise ValueError("invalid ticker")
    kwargs.setdefault("allow_fetch", False)
    return build_insiders(ticker, skill_dir=skill_dir or skill_root(), as_of=require_as_of(as_of), **kwargs)


def cluster_buys_payload(*, as_of: str | None = None, skill_dir: Path | None = None) -> dict[str, Any]:
    return build_cluster_buy_list(skill_dir=skill_dir or skill_root(), as_of=require_as_of(as_of))


def institutions_payload(
    symbol: str, *, as_of: str | None = None, skill_dir: Path | None = None, **kwargs: Any
) -> dict[str, Any]:
    ticker = normalize_symbol(symbol)
    if ticker is None:
        raise ValueError("invalid ticker")
    kwargs.setdefault("allow_fetch", False)
    return build_institutions(ticker, skill_dir=skill_dir or skill_root(), as_of=require_as_of(as_of), **kwargs)


def fundamentals_payload(
    symbol: str, *, as_of: str | None = None, skill_dir: Path | None = None, **kwargs: Any
) -> dict[str, Any]:
    ticker = normalize_symbol(symbol)
    if ticker is None:
        raise ValueError("invalid ticker")
    kwargs.setdefault("allow_fetch", False)
    return build_fundamentals(ticker, skill_dir=skill_dir or skill_root(), as_of=require_as_of(as_of), **kwargs)
