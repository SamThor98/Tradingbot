"""Write and read one run folder: config, metrics, trades, equity, summary."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any

from core.trading_os.paths import run_folder, safe_slug


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")


def write_run_folder(
    *,
    strategy: str,
    run_date: str,
    run_id: str,
    config: dict[str, Any],
    metrics: dict[str, Any],
    trades: list[dict[str, Any]],
    equity_curve: list[dict[str, Any]],
    provenance: dict[str, Any],
    summary: dict[str, Any],
    skill_dir: Path | None = None,
) -> Path:
    folder = run_folder(strategy, run_date, run_id, skill_dir=skill_dir)
    folder.mkdir(parents=True, exist_ok=True)
    _write_json(folder / "config.json", config)
    _write_json(folder / "metrics.json", metrics)
    _write_json(folder / "provenance.json", provenance)
    _write_json(folder / "summary.json", summary)
    _write_json(folder / "equity.json", equity_curve)
    _write_trades(folder / "trades.csv", trades)
    _write_equity_csv(folder / "equity.csv", equity_curve)
    (folder / "summary.md").write_text(_summary_markdown(strategy, run_id, summary, metrics), encoding="utf-8")
    manifest = {
        "strategy": safe_slug(strategy),
        "run_id": run_id,
        "run_date": run_date,
        "folder": str(folder),
    }
    _write_json(folder / "manifest.json", manifest)
    return folder


def _write_trades(path: Path, trades: list[dict[str, Any]]) -> None:
    fields = [
        "ticker",
        "entry_date",
        "exit_date",
        "entry_price",
        "exit_price",
        "return_pct",
        "tranche",
        "exit_reason",
    ]
    extra = []
    for trade in trades:
        for key in trade:
            if key not in fields and key not in extra:
                extra.append(key)
    headers = fields + extra
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for trade in trades:
            writer.writerow({key: trade.get(key, "") for key in headers})


def _write_equity_csv(path: Path, curve: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "equity"])
        writer.writeheader()
        for point in curve:
            writer.writerow({"date": point.get("date", ""), "equity": point.get("equity", "")})


def _summary_markdown(strategy: str, run_id: str, summary: dict[str, Any], metrics: dict[str, Any]) -> str:
    lines = [
        f"# {strategy} / {run_id}",
        "",
        f"- Win rate: {metrics.get('win_rate_pct')}%",
        f"- Expectancy: {metrics.get('expectancy_pct')}%",
        f"- Max drawdown: {metrics.get('max_drawdown_pct')}% (limit {summary.get('drawdown_limit_pct')}%)",
        f"- Profit factor: {metrics.get('profit_factor')}",
        f"- Passed bar: {summary.get('passed')}",
        f"- Relevance: {summary.get('relevance')}",
        f"- Next step: {summary.get('next_step')}",
        "",
    ]
    reasons = summary.get("reasons") or []
    if reasons:
        lines.append("## Why it missed the bar")
        lines.extend(f"- {reason}" for reason in reasons)
        lines.append("")
    return "\n".join(lines)


def read_run_folder(folder: Path) -> dict[str, Any]:
    def _load(name: str, default: Any) -> Any:
        path = folder / name
        if not path.is_file():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    trades: list[dict[str, Any]] = []
    trades_path = folder / "trades.csv"
    if trades_path.is_file():
        with trades_path.open(encoding="utf-8", newline="") as handle:
            trades = list(csv.DictReader(handle))
    return {
        "config": _load("config.json", {}),
        "metrics": _load("metrics.json", {}),
        "provenance": _load("provenance.json", {}),
        "summary": _load("summary.json", {}),
        "equity_curve": _load("equity.json", []),
        "trades": trades,
        "folder": str(folder),
    }


def move_folder(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(src), str(dest))
