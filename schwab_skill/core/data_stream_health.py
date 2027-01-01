"""Read-only health for research data streams.

Reports last refresh, row counts, staleness versus the expected cadence,
the last error, and the next scheduled run. Missing caches fail closed
with a clear ``no data yet`` state. This module never starts a refresh.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from core.dataops_jobs import (
    STREAM_ORDER,
    expected_label,
    load_stream_status,
    next_run_ct,
    stream_enabled,
)
from core.filing_intel.settings import CHICAGO
from core.ops_automation import chicago_now

LOG = logging.getLogger(__name__)

# Green within the cadence, yellow inside the grace window, red after that.
CADENCE = {
    "form4": (timedelta(hours=36), timedelta(hours=60)),
    "form13f": (timedelta(days=100), timedelta(days=130)),
    "xbrl": (timedelta(days=8), timedelta(days=16)),
    "finra_si": (timedelta(days=18), timedelta(days=28)),
    "earnings": (timedelta(hours=36), timedelta(hours=60)),
    "fred": (timedelta(hours=36), timedelta(hours=60)),
    "sector_strength": (timedelta(hours=36), timedelta(hours=60)),
    "precompute": (timedelta(hours=36), timedelta(hours=60)),
    "filing_intel": (timedelta(hours=36), timedelta(hours=60)),
    "companyfacts": (timedelta(days=8), timedelta(days=16)),
    "macro_canonical": (timedelta(hours=36), timedelta(hours=60)),
}

STREAM_LABELS = {
    "form4": "SEC Form 4",
    "form13f": "SEC 13F",
    "xbrl": "XBRL fundamentals",
    "finra_si": "FINRA short interest",
    "earnings": "Earnings dates",
    "fred": "FRED macro",
    "sector_strength": "Sector strength",
    "precompute": "Universe feature precompute",
    "filing_intel": "Filing Intelligence",
    "companyfacts": "SEC companyfacts",
    "macro_canonical": "Macro canonical",
}

MANIFEST_DIRS = {
    "form4": "form4",
    "form13f": "13f",
    "xbrl": "xbrl",
    "finra_si": "finra_si",
    "earnings": "earnings",
    "fred": "fred_macro",
    "sector_strength": "sector_strength",
    "precompute": "universe_features",
}


def _parse_stamp(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        try:
            parsed = datetime.strptime(text[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=CHICAGO)
    return parsed


def _tone_for_age(age: timedelta | None, green: timedelta, yellow: timedelta) -> tuple[str, str]:
    if age is None:
        return "no_data", "bad"
    if age <= green:
        return "fresh", "ok"
    if age <= yellow:
        return "aging", "warn"
    return "stale", "bad"


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Data health could not read %s: %s", path.name, exc)
        return {"last_error": "manifest unreadable"}
    return payload if isinstance(payload, dict) else None


def _manifest_probe(cache_dir: Path, stream_id: str) -> dict[str, Any]:
    folder = MANIFEST_DIRS.get(stream_id)
    if not folder:
        return {}
    payload = _read_json(Path(cache_dir) / folder / "manifest.json")
    return payload or {}


def _count_files(folder: Path, pattern: str) -> tuple[int, datetime | None]:
    if not folder.is_dir():
        return 0, None
    newest: datetime | None = None
    count = 0
    for path in folder.glob(pattern):
        if not path.is_file():
            continue
        count += 1
        try:
            stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        except OSError:
            continue
        if newest is None or stamp > newest:
            newest = stamp
    return count, newest


def _count_files_recursive(folder: Path, pattern: str) -> tuple[int, datetime | None]:
    """Count matching files under folder with scandir. pathlib.rglob took minutes on the live Filing Intel tree."""
    if not folder.is_dir():
        return 0, None
    suffix = pattern[1:] if pattern.startswith("*") else None
    newest: datetime | None = None
    count = 0
    stack = [str(folder)]
    while stack:
        current = stack.pop()
        try:
            entries = os.scandir(current)
        except OSError:
            continue
        with entries:
            for entry in entries:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    if suffix is not None:
                        if not entry.name.endswith(suffix):
                            continue
                    elif not Path(entry.name).match(pattern):
                        continue
                    count += 1
                    stamp = datetime.fromtimestamp(entry.stat(follow_symlinks=False).st_mtime, tz=timezone.utc)
                except OSError:
                    continue
                if newest is None or stamp > newest:
                    newest = stamp
    return count, newest


def _probe_filing_intel(skill_dir: Path) -> dict[str, Any]:
    cache = Path(skill_dir) / ".filing_intel"
    # Filing Intel stores its documents in subfolders (filings, submissions, sections, facts).
    count, newest = _count_files_recursive(cache, "*.json")
    extra_count, extra_newest = _count_files_recursive(cache, "*.db")
    count += extra_count
    if extra_newest is not None and (newest is None or extra_newest > newest):
        newest = extra_newest
    last_error = None
    status_file = cache / "status.json"
    payload = _read_json(status_file) if status_file.is_file() else None
    if payload:
        last_error = payload.get("last_error") or payload.get("error")
        newest = _parse_stamp(payload.get("last_refresh") or payload.get("as_of")) or newest
        if payload.get("row_count") is not None:
            count = int(payload.get("row_count") or 0)
    if count == 0 and newest is None:
        return {"row_count": None, "last_refresh": None, "last_error": last_error, "source": "filing_intel"}
    return {
        "row_count": count,
        "last_refresh": newest.isoformat() if newest else None,
        "last_error": last_error,
        "as_of": newest.isoformat() if newest else None,
        "source": "filing_intel.cache",
    }


def _probe_companyfacts(skill_dir: Path) -> dict[str, Any]:
    facts = Path(skill_dir) / ".companyfacts" / "facts"
    count, newest = _count_files(facts, "CIK*.json")
    # Meta sidecars match CIK*.json; count only facts documents.
    if facts.is_dir():
        count = sum(1 for path in facts.glob("CIK*.json") if not path.name.endswith(".meta.json"))
    if count == 0:
        return {"row_count": None, "last_refresh": None, "source": "companyfacts"}
    return {
        "row_count": count,
        "last_refresh": newest.isoformat() if newest else None,
        "as_of": newest.isoformat() if newest else None,
        "source": "companyfacts.cache",
        "last_error": None,
    }


def _probe_macro_canonical() -> dict[str, Any]:
    try:
        from core.research_macro_canonical import load_manifest, macro_canonical_dir
    except Exception as exc:
        LOG.warning("Macro canonical health import failed: %s", exc)
        return {"row_count": None, "last_refresh": None, "last_error": "macro canonical unavailable"}
    evidence_dir = macro_canonical_dir()
    try:
        manifest, reason = load_manifest(evidence_dir)
    except Exception as exc:
        return {"row_count": None, "last_refresh": None, "last_error": str(exc), "source": "macro_canonical"}
    if not isinstance(manifest, dict) or not manifest:
        return {
            "row_count": None,
            "last_refresh": None,
            "last_error": reason or "no data yet",
            "source": str(evidence_dir),
        }
    sources = manifest.get("sources") if isinstance(manifest.get("sources"), dict) else {}
    as_of = manifest.get("as_of") or manifest.get("generated_at")
    if not as_of:
        # The pinned manifest carries no timestamp; the file's own write time is when it was pinned.
        try:
            as_of = datetime.fromtimestamp((evidence_dir / "manifest.json").stat().st_mtime, tz=timezone.utc).isoformat()
        except (OSError, NameError):
            as_of = None
    return {
        "row_count": len(sources) if sources else manifest.get("row_count"),
        "last_refresh": as_of,
        "as_of": as_of,
        "source": "macro_canonical.manifest",
        "last_error": manifest.get("last_error"),
    }


def _merge_probe(primary: dict[str, Any], fallback: dict[str, Any]) -> dict[str, Any]:
    merged = dict(fallback)
    for key, value in primary.items():
        if value not in (None, "", []):
            merged[key] = value
    return merged


def _row_for_stream(
    stream_id: str,
    *,
    skill_dir: Path,
    cache_dir: Path,
    now: datetime,
) -> dict[str, Any]:
    green, yellow = CADENCE[stream_id]
    enabled = stream_enabled(stream_id, skill_dir) if stream_id in STREAM_ORDER else None
    status_payload = load_stream_status(cache_dir, stream_id) or {}
    manifest = _manifest_probe(cache_dir, stream_id)
    probe = _merge_probe(status_payload, manifest)
    last_refresh = _parse_stamp(probe.get("last_refresh") or probe.get("as_of") or probe.get("updated_at"))
    last_error = probe.get("last_error") or probe.get("error")
    row_count = probe.get("row_count")
    age = (now - last_refresh.astimezone(now.tzinfo)) if last_refresh is not None else None
    freshness, tone = _tone_for_age(age, green, yellow)
    if last_refresh is None:
        freshness, tone = "no_data", "warn" if enabled is False else "bad"
        detail = "no data yet"
    elif last_error:
        freshness, tone = "error", "bad"
        detail = str(last_error)
    elif freshness == "fresh":
        detail = "Within expected cadence"
    elif freshness == "aging":
        detail = "Aging past the expected cadence"
    else:
        detail = "Stale versus the expected cadence"
    next_run = next_run_ct(stream_id, now, skill_dir).isoformat() if stream_id in STREAM_ORDER else None
    return {
        "id": stream_id,
        "label": STREAM_LABELS.get(stream_id, stream_id),
        "enabled": enabled,
        "expected": expected_label(stream_id, skill_dir) if stream_id in STREAM_ORDER else None,
        "last_refresh": last_refresh.isoformat() if last_refresh else None,
        "row_count": row_count,
        "freshness": freshness,
        "tone": tone,
        "last_error": last_error if last_error else (None if last_refresh else "no data yet"),
        "next_run": next_run,
        "as_of": probe.get("as_of") or (last_refresh.date().isoformat() if last_refresh else None),
        "source": probe.get("source"),
        "detail": detail,
    }


def _existing_row(
    stream_id: str,
    probe: dict[str, Any],
    *,
    now: datetime,
    expected: str,
    next_run: str | None,
) -> dict[str, Any]:
    green, yellow = CADENCE[stream_id]
    last_refresh = _parse_stamp(probe.get("last_refresh") or probe.get("as_of"))
    last_error = probe.get("last_error")
    age = (now - last_refresh.astimezone(now.tzinfo)) if last_refresh is not None else None
    freshness, tone = _tone_for_age(age, green, yellow)
    if last_refresh is None:
        freshness, tone = "no_data", "bad"
        detail = "no data yet"
        last_error = last_error or "no data yet"
    elif last_error:
        freshness, tone = "error", "bad"
        detail = str(last_error)
    elif freshness == "fresh":
        detail = "Within expected cadence"
    elif freshness == "aging":
        detail = "Aging past the expected cadence"
    else:
        detail = "Stale versus the expected cadence"
    return {
        "id": stream_id,
        "label": STREAM_LABELS[stream_id],
        "enabled": None,
        "expected": expected,
        "last_refresh": last_refresh.isoformat() if last_refresh else None,
        "row_count": probe.get("row_count"),
        "freshness": freshness,
        "tone": tone,
        "last_error": last_error,
        "next_run": next_run,
        "as_of": probe.get("as_of") or (last_refresh.date().isoformat() if last_refresh else None),
        "source": probe.get("source"),
        "detail": detail,
    }


def _reconcile_13f(streams: list[dict[str, Any]]) -> None:
    """A failed 13F refresh leaves an error status behind after later refreshes succeed.

    If the per-ticker institution files are present and newer than that status, report them.
    """
    row = next((s for s in streams if s.get("id") == "form13f"), None)
    if row is None or row.get("freshness") not in {"error", "no_data"}:
        return
    try:
        from core.platform_data import platform_data_dir

        folder = platform_data_dir() / "secdata" / "institutions"
    except Exception:
        return
    if not folder.is_dir():
        return
    ok_count = 0
    newest: datetime | None = None
    for path in folder.glob("*.json"):
        payload = _read_json(path)
        if not isinstance(payload, dict) or str(payload.get("status") or "").lower() != "ok":
            continue
        ok_count += 1
        try:
            stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        except OSError:
            continue
        if newest is None or stamp > newest:
            newest = stamp
    if not ok_count or newest is None:
        return
    status_stamp = _parse_stamp(row.get("last_refresh"))
    row["freshness"] = "fresh"
    row["tone"] = "ok"
    row["row_count"] = ok_count
    row["last_refresh"] = newest.isoformat()
    row["as_of"] = newest.isoformat()
    row["last_error"] = None
    row["source"] = "secdata.institutions"
    row["detail"] = f"{ok_count} tickers with institutional holdings cached"
    _ = status_stamp


def build_data_stream_health(
    skill_dir: Path | str,
    *,
    cache_dir: Path | str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """One row per data stream. ``now`` and ``cache_dir`` are injectable for tests."""
    from config import get_dataops_cache_dir, get_filing_intel_nightly_time_ct

    root = Path(skill_dir)
    current = chicago_now(now)
    cache = Path(cache_dir) if cache_dir is not None else get_dataops_cache_dir(root)
    streams = [_row_for_stream(stream_id, skill_dir=root, cache_dir=cache, now=current) for stream_id in STREAM_ORDER]
    _reconcile_13f(streams)
    filing_time = get_filing_intel_nightly_time_ct(root)
    streams.append(
        _existing_row(
            "filing_intel",
            _probe_filing_intel(root),
            now=current,
            expected=f"Weekdays {filing_time} America/Chicago",
            next_run=None,
        )
    )
    streams.append(
        _existing_row(
            "companyfacts",
            _probe_companyfacts(root),
            now=current,
            expected="On-demand cache; weekly refresh when DATAOPS_XBRL_ENABLED",
            next_run=next_run_ct("xbrl", current, root).isoformat(),
        )
    )
    streams.append(
        _existing_row(
            "macro_canonical",
            _probe_macro_canonical(),
            now=current,
            expected="Pinned public macro brief; daily FRED job when DATAOPS_FRED_ENABLED",
            next_run=next_run_ct("fred", current, root).isoformat(),
        )
    )
    counts = {"fresh": 0, "aging": 0, "stale": 0, "no_data": 0, "error": 0}
    for row in streams:
        key = str(row.get("freshness") or "no_data")
        counts[key] = counts.get(key, 0) + 1
    worst = "ok"
    if counts.get("stale") or counts.get("error") or counts.get("no_data"):
        worst = "bad" if (counts.get("stale") or counts.get("error")) else "warn"
    elif counts.get("aging"):
        worst = "warn"
    return {
        "read_only": True,
        "as_of": current.isoformat(),
        "cache_dir": str(cache),
        "worst_tone": worst,
        "counts": counts,
        "streams": streams,
        "note": "Read-only. Missing caches stay no data yet. Jobs stay off until the matching DATAOPS_* flag is true.",
    }
