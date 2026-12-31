#!/usr/bin/env python3
"""Precompute point-in-time universe features from the local daily bar cache.

Reads bars read-only. Writes partitioned parquet outside the repo. Incremental
and resumable: a ticker is skipped when its input hash is unchanged. Process
priority is BelowNormal. On weekdays the job pauses from 15:00 to 16:45
America/Chicago.

Usage (from schwab_skill/):
  python scripts/precompute_universe_features.py
  python scripts/precompute_universe_features.py --limit 20
  python scripts/precompute_universe_features.py --tickers AAPL,MSFT,SPY
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.universe_features import (  # noqa: E402
    SCHEMA_VERSION,
    feature_partition_path,
    file_sha256,
    input_hash,
    label_partition_path,
    set_below_normal_priority,
    worker_compute,
    worker_init,
)

LOG = logging.getLogger("precompute_universe_features")

LIVE_ROOT = Path(r"D:\TradingBot")
DEFAULT_STORE_DIR = Path(r"D:\TradingBot_w6_precompute_out")
CT = ZoneInfo("America/Chicago")
PAUSE_START = (15, 0)
PAUSE_END = (16, 45)
BENCHMARKS = ("SPY", "IWM")


def store_dir_from_env(override: str | None = None) -> Path:
    if override:
        return Path(override)
    try:
        from config import get_feature_store_dir

        configured = get_feature_store_dir(SKILL_DIR).strip()
        if configured:
            return Path(configured)
    except Exception:
        pass
    env = (os.getenv("FEATURE_STORE_DIR") or "").strip()
    return Path(env) if env else DEFAULT_STORE_DIR


def _existing_dir(path: Path) -> Path | None:
    try:
        if path.is_dir():
            return path
    except OSError:
        return None
    return None


def discover_bar_dir(skill_dir: Path, override: str | None = None) -> Path:
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    env = (os.getenv("FEATURE_PRECOMPUTE_BAR_DIR") or "").strip()
    if env:
        candidates.append(Path(env))
    try:
        from config import get_feature_precompute_bar_dir

        configured = get_feature_precompute_bar_dir(skill_dir).strip()
        if configured:
            candidates.append(Path(configured))
    except Exception:
        pass
    repo = skill_dir.parent
    candidates.extend(
        [
            skill_dir / "data" / "eodhd" / "us_all" / "compact",
            repo / "data" / "eodhd" / "us_all" / "compact",
            LIVE_ROOT / "data" / "eodhd" / "us_all" / "compact",
            skill_dir / "data" / "eodhd" / "compact" / "eod",
            repo / "data" / "eodhd" / "compact" / "eod",
            LIVE_ROOT / "data" / "eodhd" / "compact" / "eod",
            LIVE_ROOT / "price_cache",
            repo / "price_cache",
        ]
    )
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        found = _existing_dir(candidate)
        if found is not None and any(found.glob("*.parquet")):
            return found
    raise FileNotFoundError("No local daily bar cache with parquet files was found")


def discover_benchmark_path(symbol: str, bar_dir: Path, skill_dir: Path) -> Path | None:
    repo = skill_dir.parent
    folders = [
        bar_dir,
        bar_dir.parent / "eod",
        bar_dir.parent / "eod_extra",
        LIVE_ROOT / "data" / "eodhd" / "compact" / "eod_extra",
        LIVE_ROOT / "data" / "eodhd" / "compact" / "eod",
        LIVE_ROOT / "data" / "eodhd" / "us_all" / "compact",
        LIVE_ROOT / "price_cache",
        repo / "price_cache",
        skill_dir / "price_cache",
    ]
    names = (f"{symbol}.parquet", f"{symbol}.csv")
    seen: set[str] = set()
    for folder in folders:
        key = str(folder)
        if key in seen:
            continue
        seen.add(key)
        if not folder.is_dir():
            continue
        for name in names:
            path = folder / name
            if path.is_file():
                return path
    return None


def list_universe_files(bar_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(bar_dir.glob("*.parquet")):
        stem = path.stem
        if stem.endswith("_old") or stem.startswith("_"):
            continue
        files.append(path)
    if files:
        return files
    for path in sorted(bar_dir.glob("*.csv")):
        stem = path.stem
        if stem.endswith("_old") or stem.startswith("_"):
            continue
        files.append(path)
    return files


def in_pause_window(now: datetime | None = None) -> bool:
    stamp = now.astimezone(CT) if now is not None else datetime.now(CT)
    if stamp.weekday() >= 5:
        return False
    minutes = stamp.hour * 60 + stamp.minute
    start = PAUSE_START[0] * 60 + PAUSE_START[1]
    end = PAUSE_END[0] * 60 + PAUSE_END[1]
    return start <= minutes < end


def pause_until_open(now: datetime | None = None) -> datetime:
    stamp = now.astimezone(CT) if now is not None else datetime.now(CT)
    end = stamp.replace(hour=PAUSE_END[0], minute=PAUSE_END[1], second=0, microsecond=0)
    if stamp >= end:
        end = end + timedelta(days=1)
    return end


def wait_if_paused(log: logging.Logger, *, clock=None, sleeper=None) -> None:
    clock = clock or (lambda: datetime.now(CT))
    sleeper = sleeper or time.sleep
    while in_pause_window(clock()):
        resume_at = pause_until_open(clock())
        remaining = max(1.0, (resume_at - clock()).total_seconds())
        log.info(
            "Pausing until %s CT (%.0fs) so the weekday 15:00-16:45 window stays quiet",
            resume_at.isoformat(),
            remaining,
        )
        sleeper(min(remaining, 60.0))


def _done_index_path(store_dir: Path) -> Path:
    return store_dir / "done.jsonl"


def load_done_index(store_dir: Path) -> dict[str, str]:
    path = _done_index_path(store_dir)
    done: dict[str, str] = {}
    if not path.is_file():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        ticker = str(row.get("ticker") or "").upper()
        digest = str(row.get("input_hash") or "")
        if ticker and digest and row.get("status") == "ok":
            done[ticker] = digest
    return done


def append_done(store_dir: Path, row: dict[str, Any]) -> None:
    path = _done_index_path(store_dir)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def ticker_is_done(store_dir: Path, ticker: str, digest: str, done: dict[str, str]) -> bool:
    if done.get(ticker) != digest:
        return False
    return feature_partition_path(store_dir, ticker).is_file() and label_partition_path(store_dir, ticker).is_file()


class CpuSampler:
    def __init__(self) -> None:
        self.peak = 0.0
        self._stop = False

    def sample_once(self) -> float:
        try:
            import psutil

            value = float(psutil.cpu_percent(interval=None))
        except Exception:
            value = 0.0
        if value > self.peak:
            self.peak = value
        return value

    def run(self) -> None:
        try:
            import psutil

            psutil.cpu_percent(interval=None)
        except Exception:
            return
        while not self._stop:
            self.sample_once()
            time.sleep(1.0)

    def stop(self) -> None:
        self._stop = True


def _setup_logging(store_dir: Path) -> None:
    store_dir.mkdir(parents=True, exist_ok=True)
    log_path = store_dir / "precompute.log"
    LOG.setLevel(logging.INFO)
    LOG.handlers.clear()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(formatter)
    LOG.addHandler(file_handler)
    LOG.addHandler(stream)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bar-dir", default=None)
    parser.add_argument("--store-dir", default=None)
    parser.add_argument("--tickers", default=None, help="Comma-separated tickers")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=0, help="0 means os.cpu_count()")
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-pause", action="store_true", help="Tests only; production runs honor the CT pause")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    set_below_normal_priority()
    skill_dir = SKILL_DIR
    bar_dir = discover_bar_dir(skill_dir, args.bar_dir)
    store_dir = store_dir_from_env(args.store_dir)
    resolved_store = store_dir.resolve()
    try:
        resolved_store.relative_to(LIVE_ROOT.resolve())
    except ValueError:
        pass
    else:
        raise SystemExit("Refusing to write the feature store inside the live install")
    store_dir.mkdir(parents=True, exist_ok=True)
    _setup_logging(store_dir)

    spy_path = discover_benchmark_path("SPY", bar_dir, skill_dir)
    iwm_path = discover_benchmark_path("IWM", bar_dir, skill_dir)
    spy_hash = None
    iwm_hash = None
    if spy_path is not None:
        spy_hash = file_sha256(spy_path)
    if iwm_path is not None:
        iwm_hash = file_sha256(iwm_path)

    files = list_universe_files(bar_dir)
    if args.tickers:
        wanted = {item.strip().upper() for item in args.tickers.split(",") if item.strip()}
        files = [path for path in files if path.stem.upper() in wanted]
        missing = sorted(wanted - {path.stem.upper() for path in files})
        for symbol in missing:
            bench = discover_benchmark_path(symbol, bar_dir, skill_dir)
            if bench is not None:
                files.append(bench)
    if args.limit and args.limit > 0:
        files = files[: int(args.limit)]

    workers = int(args.workers) if args.workers and args.workers > 0 else (os.cpu_count() or 1)
    batch_size = max(1, int(args.batch_size))
    done = {} if args.force else load_done_index(store_dir)

    jobs: list[dict[str, str]] = []
    skipped = 0
    LOG.info("Hashing %s input files for incremental resume", len(files))
    for index, path in enumerate(files, start=1):
        ticker = path.stem.upper()
        digest = input_hash(path, spy_hash=spy_hash, iwm_hash=iwm_hash)
        if index == 1 or index % 1000 == 0 or index == len(files):
            LOG.info("Hashed %s/%s", index, len(files))
        if not args.force and ticker_is_done(store_dir, ticker, digest, done):
            skipped += 1
            continue
        jobs.append(
            {
                "ticker": ticker,
                "bar_path": str(path),
                "store_dir": str(store_dir),
                "input_hash": digest,
            }
        )

    started = time.time()
    LOG.info(
        "Starting precompute universe=%s jobs=%s skipped=%s workers=%s bar_dir=%s store_dir=%s spy=%s iwm=%s",
        len(files),
        len(jobs),
        skipped,
        workers,
        bar_dir,
        store_dir,
        spy_path,
        iwm_path,
    )
    progress = {
        "status": "running",
        "schema_version": SCHEMA_VERSION,
        "bar_dir": str(bar_dir),
        "store_dir": str(store_dir),
        "universe": len(files),
        "jobs": len(jobs),
        "skipped": skipped,
        "completed": 0,
        "errors": 0,
        "rows": 0,
        "workers": workers,
        "started_at": datetime.now(CT).isoformat(),
    }
    _write_json(store_dir / "progress.json", progress)

    sampler = CpuSampler()
    import threading

    monitor = threading.Thread(target=sampler.run, name="cpu-sampler", daemon=True)
    monitor.start()

    completed = 0
    errors = 0
    rows = 0
    as_of_values: list[str] = []
    try:
        if jobs:
            with ProcessPoolExecutor(
                max_workers=workers,
                initializer=worker_init,
                initargs=(str(spy_path) if spy_path else None, str(iwm_path) if iwm_path else None, str(bar_dir)),
            ) as pool:
                set_below_normal_priority()
                for offset in range(0, len(jobs), batch_size):
                    set_below_normal_priority()
                    if not args.skip_pause:
                        wait_if_paused(LOG)
                    batch = jobs[offset : offset + batch_size]
                    futures = [pool.submit(worker_compute, job) for job in batch]
                    for future in as_completed(futures):
                        result = future.result()
                        completed += 1
                        rows += int(result.get("rows") or 0)
                        if result.get("as_of"):
                            as_of_values.append(str(result["as_of"]))
                        if result.get("status") != "ok":
                            errors += 1
                            LOG.warning(
                                "Ticker %s status=%s error=%s",
                                result.get("ticker"),
                                result.get("status"),
                                result.get("error"),
                            )
                        else:
                            append_done(store_dir, result)
                        if completed % 25 == 0 or completed == len(jobs):
                            progress.update(
                                {
                                    "completed": completed,
                                    "errors": errors,
                                    "rows": rows,
                                    "peak_cpu_pct": sampler.peak,
                                    "elapsed_sec": round(time.time() - started, 1),
                                }
                            )
                            _write_json(store_dir / "progress.json", progress)
                            LOG.info(
                                "Progress %s/%s rows=%s errors=%s peak_cpu=%.1f",
                                completed,
                                len(jobs),
                                rows,
                                errors,
                                sampler.peak,
                            )
    finally:
        sampler.stop()

    elapsed = time.time() - started
    as_of = max(as_of_values) if as_of_values else None
    ticker_names = []
    features_root = store_dir / "features"
    if features_root.is_dir():
        ticker_names = sorted(
            child.name.split("=", 1)[1].upper()
            for child in features_root.iterdir()
            if child.is_dir() and child.name.startswith("ticker=")
        )
    ticker_count = len(ticker_names)
    previous: dict[str, Any] = {}
    previous_path = store_dir / "manifest.json"
    if previous_path.is_file():
        try:
            loaded = json.loads(previous_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                previous = loaded
        except Exception:
            previous = {}
    if as_of is None:
        as_of = previous.get("as_of")
    manifest = {
        "status": "ready" if ticker_count else "no_data",
        "schema_version": SCHEMA_VERSION,
        "source": SCHEMA_VERSION,
        "as_of": as_of,
        "bar_dir": str(bar_dir),
        "store_dir": str(store_dir),
        "spy_path": str(spy_path) if spy_path else None,
        "iwm_path": str(iwm_path) if iwm_path else None,
        "universe": previous.get("universe") if skipped and not completed and previous.get("universe") else len(files),
        "computed": completed,
        "skipped": skipped,
        "errors": errors,
        "rows_this_run": rows if rows or not previous.get("rows_this_run") else previous.get("rows_this_run"),
        "ticker_count": ticker_count,
        "workers": workers,
        "elapsed_sec": round(elapsed, 1)
        if completed or not previous.get("elapsed_sec")
        else previous.get("elapsed_sec"),
        "peak_cpu_pct": sampler.peak if completed or not previous.get("peak_cpu_pct") else previous.get("peak_cpu_pct"),
        "finished_at": datetime.now(CT).isoformat(),
        "research_labels": "labels/ holds fwd_ret_5/20/60 and is research-only",
    }
    if skipped and not completed and previous.get("status") == "ready":
        manifest["universe"] = previous.get("universe") or ticker_count
        manifest["elapsed_sec"] = previous.get("elapsed_sec")
        manifest["peak_cpu_pct"] = previous.get("peak_cpu_pct")
        manifest["rows_this_run"] = previous.get("rows_this_run")
        manifest["last_resume_skipped"] = skipped
        manifest["last_resume_at"] = manifest["finished_at"]
    _write_json(store_dir / "manifest.json", manifest)
    _write_json(store_dir / "tickers.json", ticker_names)
    progress.update({"status": "complete", **manifest})
    _write_json(store_dir / "progress.json", progress)
    LOG.info(
        "Finished tickers=%s rows=%s elapsed=%.1fs peak_cpu=%.1f errors=%s skipped=%s",
        ticker_count,
        rows,
        elapsed,
        sampler.peak,
        errors,
        skipped,
    )
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
