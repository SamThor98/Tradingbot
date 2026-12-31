"""Shared helpers for Filing Intelligence tests."""

from __future__ import annotations

import gzip
import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import event

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "filing_intel"
SKILL = Path(__file__).resolve().parents[1]


@contextmanager
def seeded_template(workdir: Path, tickers: list[str] | None = None) -> Iterator[Path]:
    """Seed the recorded filings once, with the filing cache under ``workdir``.

    A full seed stores 7,587 filings, each with one pending file and two commits.
    Doing that per test inside the repo's own ``.filing_intel`` took long enough to
    look like a hang, and it wrote into the operator's cache.
    """
    from core.filing_intel import changes, ingest, pipeline, settings
    from core.filing_intel.store import make_session

    cache = workdir / ".filing_intel"
    template = workdir / "template.db"
    with pytest.MonkeyPatch.context() as patch:
        for module in (settings, ingest, pipeline, changes):
            patch.setattr(module, "cache_root", lambda skill_dir=None: cache)
        session = make_session(f"sqlite:///{template}")
        engine = session.get_bind()
        # The template is disposable, so its commits don't need to reach the disk.
        event.listen(engine, "connect", lambda connection, _record: connection.execute("PRAGMA synchronous=OFF"))
        engine.dispose()
        pipeline.seed_from_fixtures(session, FIXTURES, skill_dir=SKILL, as_of="2026-12-28", tickers=tickers)
        session.close()
        yield template


def open_seeded_copy(template: Path, target: Path) -> Any:
    """Give one test its own copy of the seeded database."""
    from core.filing_intel.store import make_session

    with closing(sqlite3.connect(template)) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)
    return make_session(f"sqlite:///{target}")


def load_json(path: Path) -> Any:
    if path.suffix == ".gz" and path.is_file():
        return json.loads(gzip.open(path, "rt", encoding="utf-8").read())
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    gz = Path(str(path) + ".gz")
    if gz.is_file():
        return json.loads(gzip.open(gz, "rt", encoding="utf-8").read())
    raise FileNotFoundError(path)


def load_text(path: Path) -> str:
    if path.suffix == ".gz" and path.is_file():
        return gzip.open(path, "rt", encoding="utf-8", errors="replace").read()
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="replace")
    gz = Path(str(path) + ".gz")
    if gz.is_file():
        return gzip.open(gz, "rt", encoding="utf-8", errors="replace").read()
    raise FileNotFoundError(path)


def ticker_dir(ticker: str) -> Path:
    return FIXTURES / ticker.upper()


def load_submissions(ticker: str) -> dict[str, Any]:
    return load_json(ticker_dir(ticker) / "submissions.json")


def load_facts(ticker: str) -> dict[str, Any]:
    return load_json(ticker_dir(ticker) / "companyfacts.json")


def latest_doc(ticker: str, prefix: str) -> Path:
    matches = sorted(ticker_dir(ticker).glob(f"{prefix}*"))
    if not matches:
        raise FileNotFoundError(prefix)
    return matches[0]
