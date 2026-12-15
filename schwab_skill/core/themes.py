"""Load the version-controlled theme map.

The file maps Sam's themes to tickers and reference ETFs. It does not
scan, rank, or place orders. A member with ``unresolved: true`` stays in
the file and is left out of any price series.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

THEMES_FILENAME = "themes.json"
BASKET = "basket"
PLACEHOLDER = "placeholder"
KIND_VALUES = frozenset({BASKET, PLACEHOLDER})


def themes_path(skill_dir: Path | None = None) -> Path:
    root = Path(skill_dir) if skill_dir is not None else Path(__file__).resolve().parent.parent
    return root / "data" / THEMES_FILENAME


def _symbol(raw: Any) -> str:
    return str(raw or "").strip().upper()


def _member(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        return {"symbol": _symbol(raw), "unresolved": False}
    if not isinstance(raw, dict):
        raise ValueError(f"theme member must be a symbol or object, got {type(raw).__name__}")
    symbol = _symbol(raw.get("symbol"))
    if not symbol:
        raise ValueError("theme member is missing a symbol")
    return {"symbol": symbol, "unresolved": bool(raw.get("unresolved"))}


def _theme(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("theme entry must be an object")
    theme_id = str(raw.get("id") or "").strip()
    name = str(raw.get("name") or "").strip()
    kind = str(raw.get("kind") or "").strip().lower()
    if not theme_id or not name:
        raise ValueError("theme entry needs id and name")
    if kind not in KIND_VALUES:
        raise ValueError(f"theme {theme_id} has unknown kind {kind!r}")
    members = [_member(item) for item in list(raw.get("members") or [])]
    if kind == PLACEHOLDER and members:
        raise ValueError(f"placeholder theme {theme_id} cannot list members")
    reference = [_symbol(item) for item in list(raw.get("reference_etfs") or [])]
    reference = [item for item in reference if item]
    return {
        "id": theme_id,
        "name": name,
        "kind": kind,
        "reference_etfs": reference,
        "members": members,
        "member_source": str(raw.get("member_source") or "").strip(),
        "note": str(raw.get("note") or "").strip(),
    }


def load_themes(skill_dir: Path | None = None, *, path: Path | None = None) -> dict[str, Any]:
    """Read and validate the theme file.

    Returns ``{"version", "themes", "path"}``. Raises ``ValueError`` when
    the file is missing, unreadable, or does not match the expected shape.
    """
    source = Path(path) if path is not None else themes_path(skill_dir)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"theme file not found: {source}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"theme file is not valid JSON: {source}") from exc
    if not isinstance(payload, dict):
        raise ValueError("theme file must be a JSON object")
    raw_themes = payload.get("themes")
    if not isinstance(raw_themes, list) or not raw_themes:
        raise ValueError("theme file needs a non-empty themes list")
    themes = [_theme(item) for item in raw_themes]
    ids = [item["id"] for item in themes]
    if len(ids) != len(set(ids)):
        raise ValueError("theme ids must be unique")
    return {"version": int(payload.get("version") or 0), "themes": themes, "path": str(source)}


def theme_by_id(catalog: dict[str, Any], theme_id: str) -> dict[str, Any] | None:
    wanted = str(theme_id or "").strip()
    for theme in catalog.get("themes") or []:
        if theme.get("id") == wanted:
            return theme
    return None


def resolved_members(theme: dict[str, Any]) -> list[str]:
    """Symbols that can be priced. Unresolved members stay in the file only."""
    if str(theme.get("kind") or "") != BASKET:
        return []
    out: list[str] = []
    for member in theme.get("members") or []:
        if not isinstance(member, dict) or member.get("unresolved"):
            continue
        symbol = _symbol(member.get("symbol"))
        if symbol and symbol not in out:
            out.append(symbol)
    return out


def unresolved_symbols(catalog: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for theme in catalog.get("themes") or []:
        for member in theme.get("members") or []:
            if isinstance(member, dict) and member.get("unresolved"):
                symbol = _symbol(member.get("symbol"))
                if symbol and symbol not in found:
                    found.append(symbol)
    return found
