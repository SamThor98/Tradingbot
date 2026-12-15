"""The dashboard JS suite must run in CI, not only when a developer has Node."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci.yml"
JS_BRIDGE = Path(__file__).resolve().parent / "test_js_unit.py"


def test_ci_workflow_runs_dashboard_js_tests() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "actions/setup-node@v4" in text
    assert 'node-version: "22"' in text
    assert "node --test tests/js/*.test.mjs" in text


def test_pytest_bridge_still_invokes_node_test_runner() -> None:
    text = JS_BRIDGE.read_text(encoding="utf-8")
    assert '"--test"' in text or "'--test'" in text
    assert "tests/js" in text or "JS_TEST_DIR" in text
