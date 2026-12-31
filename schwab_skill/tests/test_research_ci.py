"""The research CI workflow must stay hermetic, and its type check must catch new errors."""

from __future__ import annotations

import json
import re
from pathlib import Path

from scripts.check_research_types import BASELINE, count_errors, module_paths, regressions

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = (REPO / ".github" / "workflows" / "research-ci.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    match = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", WORKFLOW, re.MULTILINE | re.DOTALL)
    assert match, f"job {name} is missing"
    return match[1]


def test_workflow_runs_on_every_pull_request_without_secrets() -> None:
    assert re.search(r"^  pull_request:\n(?!    )", WORKFLOW, re.MULTILINE), "pull_request must have no filters"
    assert "secrets." not in WORKFLOW
    assert "permissions:\n  contents: read\n" in WORKFLOW


def test_every_pytest_step_blocks_the_network_and_has_a_timeout() -> None:
    assert "--disable-socket" in WORKFLOW
    assert "--timeout=180" in WORKFLOW
    assert "--override-ini addopts=" in WORKFLOW
    for name in ("research-tests", "property-tests", "browser-tests"):
        job = _job(name)
        assert job.count("python -m pytest") == 1
        assert '"${hermetic[@]}"' in job
        assert "HTTPS_PROXY: http://127.0.0.1:9" in job


def test_browser_tests_only_run_when_asked() -> None:
    research = _job("research-tests")
    assert '-m "not a11y and not browser_smoke and not browser and not hypothesis"' in research
    browser = _job("browser-tests")
    assert "github.event_name == 'workflow_dispatch' && inputs.run_browser_tests" in browser
    assert '-m "a11y or browser_smoke or browser"' in browser
    assert 'A11Y_REQUIRE_BROWSER: "1"' in browser


def test_property_job_runs_hypothesis_and_fails_when_suites_skip() -> None:
    job = _job("property-tests")
    assert "import hypothesis" in job
    assert "mark\\.hypothesis" in job
    assert "hypothesis tests skipped" in job
    assert "cache: pip" in job


def test_fast_job_covers_ruff_types_and_js_on_node_20() -> None:
    fast = _job("fast")
    assert 'node-version: "20"' in fast
    assert "node --test tests/js/*.test.mjs" in fast
    assert "ruff check ." in fast
    assert "scripts/check_research_types.py" in fast
    assert "cache: pip" in fast
    assert "actions/cache@v4" in fast


def test_type_check_counts_errors_per_file_on_both_path_styles() -> None:
    output = "\n".join(
        [
            "core\\research_desk.py:10: error: Bad thing  [arg-type]",
            "core/research_desk.py:11:5: error: Other thing  [index]",
            "core/research_desk.py:11: note: error: only a note",
            "Found 2 errors in 1 file (checked 58 source files)",
        ]
    )
    assert count_errors(output) == {"core/research_desk.py": 2}


def test_type_check_flags_only_files_above_their_baseline() -> None:
    allowed = {"core/a.py": 2, "core/b.py": 1}
    assert regressions({"core/a.py": 1, "core/b.py": 1}, allowed) == []
    assert regressions({"core/a.py": 0, "core/b.py": 2}, allowed) == ["core/b.py: 2 errors, 1 allowed"]
    assert regressions({"core/new.py": 1}, allowed) == ["core/new.py: 1 errors, 0 allowed"]


def test_type_baseline_names_only_checked_modules() -> None:
    stored = json.loads(BASELINE.read_text(encoding="utf-8"))["errors_by_file"]
    assert set(stored) <= set(module_paths())


def test_candidate_history_pins_keep_crlf_checkouts() -> None:
    attrs = (REPO / "schwab_skill" / ".gitattributes").read_text(encoding="utf-8")
    for path in (
        "core/research_candidate_company_operating_history.py",
        "core/research_shard_company_operating_history.py",
        "core/research_company_operating_history.py",
        "webapp/routes/tenant_research_desk.py",
    ):
        assert f"{path} text eol=crlf" in attrs
