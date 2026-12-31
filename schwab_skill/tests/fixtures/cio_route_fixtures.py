"""Small committed hermetic fixtures for CIO research route integration tests."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from core import research_compact_price_pins as pins

NAMES = ("AAPL", "NVDA", "CVX", "CAT", "WMT")
CIK_MAP_CSV = 'code,cik,how,sp_names,sec_name,indices,delisted,active_now\nAAPL,0000320193,symbol+name,Apple Inc.,Apple Inc.,sp500,False,True\nCAT,0000018230,symbol+name,Caterpillar Inc,CATERPILLAR INC,sp500,False,True\nCVX,0000093410,symbol+name,Chevron Corp,Chevron Corp,sp500,False,True\nNVDA,0001045810,symbol+name,NVIDIA Corporation,NVIDIA CORP,sp500,False,True\nWMT,0000104169,symbol+name,Walmart Inc.,Walmart Inc.,sp500,False,True\n'


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sessions(end: str, count: int) -> list[date]:
    cursor = date.fromisoformat(end)
    stamps: list[date] = []
    while len(stamps) < count:
        if cursor.weekday() < 5:
            stamps.append(cursor)
        cursor -= timedelta(days=1)
    stamps.reverse()
    return stamps


def _write_bars(path: Path, stamps: list[date], closes: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["date,open,high,low,close,volume"]
    for stamp, close in zip(stamps, closes, strict=True):
        lines.append(f"{stamp.isoformat()},{close},{close},{close},{close},1000")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_hermetic_compact(tmp_path: Path, *, as_of: str = "2026-12-29") -> tuple[Path, Path]:
    """Create a small hermetic compact price cache and matching v2 pin manifest."""
    compact = tmp_path / "compact"
    compact.mkdir(parents=True, exist_ok=True)
    (compact / "price_jump_flagged.txt").write_text("# fixture flagged list\n", encoding="utf-8")
    (compact / "cik_map.csv").write_text(CIK_MAP_CSV, encoding="utf-8")
    (compact / "README.md").write_text("# fixture compact cache\n", encoding="utf-8")
    (compact / "build_summary.json").write_text("{}\n", encoding="utf-8")

    stamps = _sessions(as_of, 280)
    sources = {}
    for idx, symbol in enumerate(NAMES):
        closes = [40.0 + idx * 3.0 + (day % 9) * 0.35 + day * 0.02 for day in range(len(stamps))]
        bar_path = compact / "eod" / f"{symbol}.csv"
        _write_bars(bar_path, stamps, closes)
        hashed = pins.hash_price_file_up_to(bar_path, as_of)
        assert hashed is not None
        sources[symbol] = {
            "relpath": f"eod/{symbol}.csv",
            "pinned_end_date": as_of,
            "row_count": hashed[1],
            "sha256": hashed[0],
        }
    spy_closes = [100.0 + (day % 7) * 0.4 + day * 0.015 for day in range(len(stamps))]
    spy_path = compact / "eod_extra" / "SPY.csv"
    _write_bars(spy_path, stamps, spy_closes)
    spy_hash = pins.hash_price_file_up_to(spy_path, as_of)
    assert spy_hash is not None
    sources["SPY"] = {
        "relpath": "eod_extra/SPY.csv",
        "pinned_end_date": as_of,
        "row_count": spy_hash[1],
        "sha256": spy_hash[0],
    }

    manifest = tmp_path / "compact_price_pins.fixture.v2.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_id": pins.MANIFEST_SCHEMA_ID_V2,
                "version": 2,
                "reviewed_as_of": as_of,
                "sources": sources,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return compact, manifest


def activate_hermetic_compact(
    monkeypatch: pytest.MonkeyPatch,
    compact: Path,
    manifest: Path,
) -> None:
    """Point relationship & tail-risk studies and research_desk scopes at the hermetic fixture."""
    resolved = compact.resolve()
    flagged = compact / "price_jump_flagged.txt"
    cik = compact / "cik_map.csv"
    readme = compact / "README.md"
    summary = compact / "build_summary.json"
    f_sha, f_bytes = _sha(flagged), flagged.stat().st_size
    c_sha, c_bytes = _sha(cik), cik.stat().st_size
    r_sha, r_bytes = _sha(readme), readme.stat().st_size
    s_sha, s_bytes = _sha(summary), summary.stat().st_size

    monkeypatch.setenv("EODHD_COMPACT_DIR", str(resolved))
    monkeypatch.setenv(pins.MANIFEST_ENV, str(manifest))
    monkeypatch.setattr("webapp.routes.research_desk._REPO_ROOT", resolved.parent)
    monkeypatch.setattr("webapp.routes.research_desk._RELATIONSHIP_STUDY_COMPACT_DIR", resolved)
    monkeypatch.setattr("webapp.routes.research_desk._TAIL_RISK_COMPACT_DIR", resolved)
    for mod in ("core.research_relationship_study", "core.research_tail_risk_evidence"):
        monkeypatch.setattr(f"{mod}.TRUSTED_COMPACT_ROOT", resolved)
        monkeypatch.setattr(f"{mod}.REVIEWED_FLAGGED_SHA256", f_sha)
        monkeypatch.setattr(f"{mod}.REVIEWED_FLAGGED_BYTES", f_bytes)
        monkeypatch.setattr(f"{mod}.REVIEWED_CIK_SHA256", c_sha)
        monkeypatch.setattr(f"{mod}.REVIEWED_CIK_BYTES", c_bytes)
    import core.research_tail_risk_evidence as tail_mod
    for attr, val in (
        ("REVIEWED_README_SHA256", r_sha),
        ("REVIEWED_README_BYTES", r_bytes),
        ("REVIEWED_BUILD_SUMMARY_SHA256", s_sha),
        ("REVIEWED_BUILD_SUMMARY_BYTES", s_bytes),
    ):
        if hasattr(tail_mod, attr):
            monkeypatch.setattr(tail_mod, attr, val)
