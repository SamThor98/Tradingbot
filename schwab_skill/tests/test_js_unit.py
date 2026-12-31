"""Bridge the Node-based JS unit tests into pytest.

The dashboard's ES modules under ``webapp/static/`` are tested in-process with
Node's built-in test runner (``tests/js/*.test.mjs``); no bundler or npm
install is required (``webapp/static/package.json`` only marks the tree as
ESM). This wrapper runs the whole JS suite as one pytest case so the standard
``python -m pytest -q`` loop catches frontend regressions, and skips cleanly
on machines without Node.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
JS_TEST_DIR = REPO / "tests" / "js"

# ``researchTickerContext.test.mjs`` is pinned by hash in a sibling test, so its
# hard-coded evidence directory cannot be edited. The same envelopes are committed.
_REDIRECT_CONTEXT_ENVELOPES = """
import fs from "node:fs";
import { syncBuiltinESMExports } from "node:module";
const read = fs.readFileSync;
fs.readFileSync = (path, ...rest) =>
  read(typeof path === "string" ? path.replace("D:/TradingBot_cio_context_20261229/envelopes", %s) : path, ...rest);
syncBuiltinESMExports();
"""


def test_js_unit_suite(tmp_path: Path) -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed; skipping JS unit tests")
    assert node is not None  # narrow Optional for mypy; pytest.skip never returns
    test_files = sorted(JS_TEST_DIR.glob("*.test.mjs"))
    assert test_files, f"no *.test.mjs files found in {JS_TEST_DIR}"
    envelopes = REPO / "tests" / "fixtures" / "js_envelopes" / "report107_ticker_context_host"
    preload = tmp_path / "redirect.mjs"
    preload.write_text(_REDIRECT_CONTEXT_ENVELOPES % json.dumps(envelopes.as_posix()), encoding="utf-8")
    proc = subprocess.run(
        [node, "--import", preload.as_uri(), "--test", *[str(p) for p in test_files]],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
        check=False,
    )
    if proc.returncode != 0:
        pytest.fail(
            "node --test reported failures:\n"
            f"--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}"
        )
