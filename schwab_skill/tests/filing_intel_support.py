"""Shared helpers for Filing Intelligence tests."""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "filing_intel"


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
