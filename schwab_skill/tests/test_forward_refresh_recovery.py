from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import types
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name: str) -> Any:  # noqa: ANN401
    spec = importlib.util.spec_from_file_location(f"_recovery_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def rb(monkeypatch: pytest.MonkeyPatch) -> Any:  # noqa: ANN401
    mod = load("refresh_backtest_bars")
    mod.RETRY_DELAYS = (0, 0)
    return mod


def fake_market(monkeypatch: pytest.MonkeyPatch, results: list[dict[str, Any]]) -> list[str]:
    calls: list[str] = []

    def get(sym: str, **kwargs: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
        calls.append(sym)
        meta = results[min(len(calls) - 1, len(results) - 1)]
        return pd.DataFrame(), meta

    monkeypatch.setitem(sys.modules, "market_data", types.SimpleNamespace(get_daily_history_with_meta=get))
    return calls


def test_transient_ssl_error_is_retried(rb: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_market(monkeypatch, [{"fallback_reason": "SSLError"}, {"fallback_reason": "SSLError"}, {}])
    now = datetime.now(timezone.utc)
    _, sym, err = rb.fetch(None, "SPY", date(2026, 12, 31), now, {})
    assert err is None
    assert sym == "SPY"
    assert calls == ["SPY", "SPY", "SPY"]


def test_nontransient_error_is_not_retried(rb: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = fake_market(monkeypatch, [{"fallback_reason": "not found"}])
    _, _, err = rb.fetch(None, "SPY", date(2026, 12, 31), datetime.now(timezone.utc), {})
    assert err == "not found"
    assert calls == ["SPY"]


def prepare(rb: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, codes: list[str]) -> argparse.Namespace:
    session = types.SimpleNamespace(_tokens={}, load_tokens=lambda: False, force_refresh=None)
    auth = types.SimpleNamespace(market_session=session)
    monkeypatch.setitem(sys.modules, "schwab_auth", types.SimpleNamespace(DualSchwabAuth=lambda **kw: auth))
    monkeypatch.setattr(rb, "load_universe", lambda data_dir: {c: "sp" for c in codes})
    monkeypatch.setattr(rb, "bar_path", lambda data_dir, code, source: tmp_path / code)
    (tmp_path / "refresh").mkdir()
    return argparse.Namespace(
        tickers=None,
        limit=0,
        no_deadline=False,
        deadline="18:20",
        max_new_files=400,
        dry_run=True,
        no_export=True,
        no_home_export=True,
        home_export=str(tmp_path),
    )


def test_deadline_failure_returns_retryable_exit(rb: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    args = prepare(rb, monkeypatch, tmp_path, ["SPY", "QQQ"])
    started = datetime(2026, 12, 31, 17, 30, tzinfo=rb.CT)

    class Clock(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:  # type: ignore[override]  # noqa: ANN401
            value = datetime(2026, 12, 31, 18, 21, tzinfo=rb.CT)
            return value.astimezone(tz) if tz else value

    monkeypatch.setattr(rb, "datetime", Clock)
    status: dict[str, Any] = {}
    code = rb._run(args, tmp_path, tmp_path / "refresh", started, status)
    assert code == rb.INCOMPLETE_EXIT
    assert status["result"] == "incomplete"
    assert status["skipped_deadline"] == 2


def test_repeated_ssl_failures_abort_for_task_retry(rb: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    args = prepare(rb, monkeypatch, tmp_path, [f"T{i}" for i in range(20)])
    args.no_deadline = True
    monkeypatch.setattr(rb, "CIRCUIT_PAUSE_SEC", 0)
    monkeypatch.setattr(rb, "process_ticker", lambda *a, **k: {"status": "failed", "reason": "SSLError"})
    status: dict[str, Any] = {}
    code = rb._run(args, tmp_path, tmp_path / "refresh", datetime.now(rb.CT), status)
    assert code == 2
    assert status["result"] == "aborted"
    assert status["failures_count"] == 9


def test_successful_and_individual_nontransient_runs_still_succeed(
    rb: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    args = prepare(rb, monkeypatch, tmp_path, ["SPY", "QQQ"])
    args.no_deadline = True

    def process(code: str, *a: Any, **k: Any) -> dict[str, Any]:
        if code == "QQQ":
            return {"status": "failed", "reason": "not found"}
        return {"status": "current", "last": date(2026, 12, 31)}

    monkeypatch.setattr(rb, "process_ticker", process)
    status: dict[str, Any] = {}
    assert rb._run(args, tmp_path, tmp_path / "refresh", datetime.now(rb.CT), status) == 0


def bundle(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.writestr(
            "manifest.json", json.dumps({"sha256": {n: hashlib.sha256(d).hexdigest() for n, d in files.items()}})
        )
    return path


def test_ledger_install_is_append_only_and_idempotent(tmp_path: Path) -> None:
    mod = load("install_stage2_forward_ledger")
    dst = tmp_path / "ledger"
    backups = tmp_path / "backups"
    first = b"as_of,recorded_on\n2026-12-30,2026-12-30T19:53:05\n"
    second = first + b"2026-12-31,2026-12-31T19:53:04\n"
    archive = tmp_path / "ledger.zip"
    mod.apply(bundle(archive, {"runs.csv": first, "config_lock.json": b"{}"}), dst, backups)
    out = mod.apply(bundle(archive, {"runs.csv": second, "config_lock.json": b"{}"}), dst, backups)
    assert out["as_of"] == "2026-12-31"
    assert (Path(out["backup"]) / "runs.csv").read_bytes() == first
    assert mod.apply(archive, dst, backups)["changed"] == []
    with pytest.raises(SystemExit):
        mod.apply(bundle(archive, {"runs.csv": first, "config_lock.json": b"{}"}), dst, backups)
    assert (dst / "runs.csv").read_bytes() == second
