"""Scripts in scripts/archive are unwired. The dashboard still loads."""

from __future__ import annotations

import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ARCHIVE = SKILL / "scripts" / "archive"


def test_archived_scripts_are_not_imported() -> None:
    stems = sorted(path.stem for path in ARCHIVE.glob("*.py"))
    assert len(stems) >= 29
    patterns = [re.compile(rf"\b{re.escape(stem)}\b") for stem in stems]
    for path in SKILL.rglob("*.py"):
        posix = path.as_posix()
        if "/scripts/archive/" in posix or path.name == "test_archived_scripts.py":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for stem, pattern in zip(stems, patterns, strict=True):
            assert pattern.search(text) is None, f"{stem} is still named in {path.relative_to(SKILL)}"


def test_archived_script_still_finds_the_skill_root() -> None:
    sample = ARCHIVE / "analyze_fast_slope.py"
    skill = next(parent for parent in sample.resolve().parents if (parent / "main.py").is_file())
    assert skill == SKILL


def _route_paths(routes: list[object]) -> set[str]:
    found: set[str] = set()
    for route in routes:
        path = str(getattr(route, "path", "") or "")
        if path:
            found.add(path)
        nested = getattr(route, "routes", None)
        if nested:
            found.update(_route_paths(list(nested)))
    return found


def test_dashboard_app_imports_and_core_routes_load() -> None:
    from webapp.main import app

    paths = _route_paths(list(app.routes))
    spec_paths = set((app.openapi().get("paths") or {}))
    assert "/api/health" in paths
    assert "/healthz" in paths
    assert "/api/health" in spec_paths
    assert any(path.startswith("/api/chart/") for path in spec_paths)
