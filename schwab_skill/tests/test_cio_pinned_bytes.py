"""Pinned evidence must keep the exact bytes its loader hashes, on any checkout."""

from __future__ import annotations

import hashlib
import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
PREVIEW = SKILL / "cio_preview"
SHA_RE = re.compile(r"\b[0-9a-f]{64}\b")
PINNED_ADAPTERS = (
    "core/research_candidate_company_operating_history.py",
    "core/research_shard_company_operating_history.py",
    "core/research_company_operating_history.py",
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_no_preview_pin_is_broken_by_line_ending_conversion() -> None:
    raw: set[str] = set()
    converted: dict[str, str] = {}
    for path in PREVIEW.rglob("*"):
        if not path.is_file() or path.suffix == ".pyc":
            continue
        data = path.read_bytes()
        raw.add(_sha(data))
        unix = data.replace(b"\r\n", b"\n")
        for variant in (unix, unix.replace(b"\n", b"\r\n")):
            converted[_sha(variant)] = path.relative_to(PREVIEW).as_posix()
    broken = {
        f"{module.name} -> {converted[digest]}"
        for module in PREVIEW.rglob("*.py")
        if not module.name.startswith("test_")
        for digest in SHA_RE.findall(module.read_text(encoding="utf-8"))
        if digest not in raw and digest in converted
    }
    assert not broken, sorted(broken)


def test_preview_session_calendar_receipts_verify() -> None:
    spec = importlib.util.spec_from_file_location("_r4_nyse_clock", PREVIEW / "nyse_session_clock.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.load_verified_calendar()["verified"] is True


@pytest.mark.parametrize("relpath", PINNED_ADAPTERS)
def test_pinned_history_adapters_are_checked_out_with_crlf(relpath: str) -> None:
    try:
        done = subprocess.run(
            ["git", "check-attr", "eol", "--", relpath], cwd=SKILL, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git metadata is not available")
    assert done.stdout.strip().endswith("eol: crlf")
