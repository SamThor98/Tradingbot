"""Wave 6 platform a11y matrix: structural HTML checks plus ephemeral Playwright."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from scripts.run_a11y_matrix import (  # noqa: E402
    INDEX_HTML,
    RESERVED_PORTS,
    SCREENS,
    TOKENS_CSS,
    VIEWPORTS,
    bind_ephemeral_port,
    isolated_child_env,
    run_matrix,
    structural_html_findings,
    tokens_css_findings,
)


def test_index_html_structural_a11y_contract() -> None:
    findings = structural_html_findings()
    assert findings == [], "\n".join(f"{item.check}: {item.detail}" for item in findings)


def test_platform_a11y_tokens_cover_wcag_enhancements() -> None:
    findings = tokens_css_findings()
    assert findings == [], "\n".join(item.detail for item in findings)
    css = TOKENS_CSS.read_text(encoding="utf-8")
    assert "#0b1f18" in css
    assert "#f4efe4" in css
    assert "44px" in css


def test_ephemeral_bind_never_uses_reserved_dashboard_ports() -> None:
    listener, port = bind_ephemeral_port()
    try:
        assert port not in RESERVED_PORTS
        assert listener.getsockname()[0] == "127.0.0.1"
        assert port > 0
    finally:
        listener.close()


def test_isolated_child_env_points_at_temp_sqlite_and_skips_dotenv(tmp_path: Path) -> None:
    db_path = tmp_path / "matrix.db"
    env = isolated_child_env(db_path, "matrix-key", base={"PATH": "x", "EODHD_API_KEY": "secret"})
    assert env["DATABASE_URL"] == f"sqlite:///{db_path.as_posix()}"
    assert env["WEB_API_KEY"] == "matrix-key"
    assert env["WEBAPP_SKIP_ALEMBIC"] == "1"
    assert env["A11Y_MATRIX_WORKDIR"] == str(tmp_path)
    assert "EODHD_API_KEY" not in env
    assert "LLM_MODEL_NAME" not in env or env.get("LLM_MODEL_NAME") == os.environ.get("LLM_MODEL_NAME")
    source = (SKILL_DIR / "scripts" / "run_a11y_matrix.py").read_text(encoding="utf-8")
    assert "schwab_skill/.env" in source or ".env" in source
    assert "_block_repo_dotenv" in source
    assert INDEX_HTML.is_file()


def test_screen_map_covers_primary_dashboard_surfaces() -> None:
    assert set(SCREENS) == {
        "operations",
        "cockpit",
        "research",
        "backtest",
        "positionIntel",
        "diagnostics",
        "settings",
        "os",
    }
    assert VIEWPORTS["mobile"] == (375, 812)
    assert VIEWPORTS["tablet"] == (768, 1024)
    assert VIEWPORTS["desktop"] == (1440, 900)


def _unavailable(reason: str) -> None:
    if (os.environ.get("A11Y_REQUIRE_BROWSER") or "").strip() == "1":
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.mark.a11y
def test_playwright_matrix_desktop_light_operations(tmp_path: Path) -> None:
    pytest.importorskip("playwright.sync_api")
    try:
        report = run_matrix(
            out_dir=tmp_path,
            screens=["operations"],
            viewports=["desktop"],
            themes=["light"],
            include_axe=False,
        )
    except RuntimeError as exc:
        message = str(exc)
        if "Playwright is not installed" in message or "Chromium" in message:
            _unavailable(message)
        raise
    except Exception as exc:
        text = str(exc)
        if "Executable doesn't exist" in text or "chromium" in text.lower():
            _unavailable(text.splitlines()[0])
        raise

    assert report.port not in RESERVED_PORTS
    assert report.origin.startswith("http://127.0.0.1:")
    assert Path(report.json_path).is_file()
    assert Path(report.markdown_path).is_file()
    assert report.cases, "matrix produced no cases"
    case = report.cases[0]
    blocking = [
        item
        for item in case.findings
        if item.check in {"skip_link", "landmarks", "duplicate_ids", "headings", "escape"}
    ]
    assert blocking == [], "\n".join(f"{item.check}: {item.detail}" for item in blocking)


@pytest.mark.a11y
def test_playwright_matrix_mobile_dark_research_has_no_horizontal_overflow(tmp_path: Path) -> None:
    pytest.importorskip("playwright.sync_api")
    try:
        report = run_matrix(
            out_dir=tmp_path,
            screens=["research"],
            viewports=["mobile"],
            themes=["dark"],
            include_axe=False,
        )
    except RuntimeError as exc:
        message = str(exc)
        if "Playwright is not installed" in message or "Chromium" in message:
            _unavailable(message)
        raise
    except Exception as exc:
        text = str(exc)
        if "Executable doesn't exist" in text or "chromium" in text.lower():
            _unavailable(text.splitlines()[0])
        raise

    overflow = [item for case in report.cases for item in case.findings if item.check == "overflow"]
    names = [item for case in report.cases for item in case.findings if item.check == "accessible_name"]
    # Overflow and unnamed controls are recorded even when the assertion is limited
    # to the overflow contract the slice requires on a phone viewport.
    assert overflow == [], "\n".join(item.detail for item in overflow)
    assert names == [], "\n".join(item.detail for item in names)
