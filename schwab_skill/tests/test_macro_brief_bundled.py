from __future__ import annotations

import json
import shutil
import urllib.request
from pathlib import Path

import pytest

from core import research_macro_canonical as macro
from scripts import refresh_macro_canonical as command


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("network used in a hermetic test")

    monkeypatch.setattr(urllib.request, "urlopen", blocked)


def test_default_import_uses_reviewed_bundled_brief(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "macro"
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(root))
    assert command.main(["--import-brief"]) == 0
    stored = json.loads((root / macro.PINNED_BRIEF_NAME).read_text(encoding="utf-8"))
    assert macro.canonical_sha256(stored) == macro.PINNED_BRIEF_SHA256
    brief = macro.build_macro_brief("2026-12-31", audience="operator")
    groups = [g for section in brief["sections"] for g in section["groups"]]
    pinned = [g for g in groups if g["basis"] == "pinned_brief_20261230"]
    assert len(pinned) == 7
    assert all(g["status"] == "ok" for g in pinned)


def test_full_refresh_installs_only_a_missing_brief(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "macro"
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(root))
    monkeypatch.setattr(command, "refresh_macro_canonical", lambda *_a, **_k: {"bea_gdp": "ok: cached"})
    stored = root / macro.PINNED_BRIEF_NAME

    assert command.main(["--source", "bea_gdp"]) == 0
    assert not stored.exists()

    assert command.main([]) == 0
    assert macro.canonical_sha256(json.loads(stored.read_text(encoding="utf-8"))) == macro.PINNED_BRIEF_SHA256

    stored.write_text('{"changed": true}', encoding="utf-8")
    assert command.main([]) == 0
    assert json.loads(stored.read_text(encoding="utf-8")) == {"changed": True}
    brief = macro.build_macro_brief("2026-12-31", audience="operator")
    groups = {g["id"]: g for section in brief["sections"] for g in section["groups"]}
    assert groups["retail"]["reason"] == "pinned_brief_hash_mismatch"


def test_bundled_import_rejects_changed_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "macro"
    changed = tmp_path / "changed.json"
    shutil.copy(command.BUNDLED_BRIEF, changed)
    doc = json.loads(changed.read_text(encoding="utf-8"))
    doc["extra"] = 1
    changed.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(root))
    assert command.main(["--import-brief", str(changed)]) == 1
    assert not (root / macro.PINNED_BRIEF_NAME).exists()
