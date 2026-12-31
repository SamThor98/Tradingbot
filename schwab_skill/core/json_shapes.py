"""Typed narrowing for values read out of loosely shaped JSON payloads.

``x.get(k) if isinstance(x.get(k), dict) else {}`` is safe at runtime, but a type
checker cannot carry the ``isinstance`` result across two separate calls. These
helpers do the same check once and return the original object, never a copy.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def dict_or_empty(value: Any) -> dict[str, Any]:
    """Return ``value`` itself when it is a dict, otherwise a new empty dict."""
    return value if isinstance(value, dict) else {}


def mapping_or_empty(value: Any) -> Mapping[str, Any]:
    """Return ``value`` itself when it is a mapping, otherwise a new empty dict."""
    return value if isinstance(value, Mapping) else {}


def mapping_or_none(value: Any) -> Mapping[str, Any] | None:
    """Return ``value`` itself when it is a mapping, otherwise ``None``."""
    return value if isinstance(value, Mapping) else None


def list_or_empty(value: Any) -> list[Any]:
    """Return ``value`` itself when it is a list, otherwise a new empty list."""
    return value if isinstance(value, list) else []
