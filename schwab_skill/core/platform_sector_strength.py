"""SIC-group relative strength from the local daily bar cache.

Each group is the equal-weight mean total-price return of its members over
1-, 3-, and 6-month windows (21 / 63 / 126 sessions), minus SPY over the same
window. Bars are clipped to ``as_of``. Missing SPY or missing group bars fail
closed. This is the sector-tailwind check; it does not replace the existing
SPDR ETF heatmap at ``/api/sectors``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from core.platform_data import (
    STATUS_OK,
    cache_path,
    no_data,
    parse_as_of,
    stamp,
    utc_now_iso,
    write_json,
)
from core.platform_sic import filing_intel_sic, load_fallback_map, sic2, sic_group_label

LOG = logging.getLogger(__name__)

STREAM = "sector_strength"
SOURCE = "local daily bar cache + SIC"
WINDOWS = {"1m": 21, "3m": 63, "6m": 126}
MIN_MEMBERS = 1


def _return_over(closes: list[float], sessions: int) -> float | None:
    if len(closes) <= sessions:
        return None
    start = closes[-(sessions + 1)]
    end = closes[-1]
    if start == 0:
        return None
    return (end / start) - 1.0


def _closes(
    symbol: str, as_of: str, skill_dir: Path | None, fixture_dir: Path | None
) -> tuple[list[float], str | None]:
    from core.filing_intel.prices import load_daily_bars_with_source

    frame, source = load_daily_bars_with_source(
        symbol,
        skill_dir=skill_dir,
        as_of=as_of,
        fixture_dir=fixture_dir,
        allow_fetch=False,
    )
    if frame is None or frame.empty:
        return [], None
    closes = [float(value) for value in frame["close"].tolist() if value == value]
    return closes, source


def _universe(
    *,
    skill_dir: Path | None,
    fixture_dir: Path | None,
    symbols: list[str] | None,
) -> dict[str, dict[str, Any]]:
    mapping: dict[str, dict[str, Any]] = {}
    fallback = load_fallback_map(skill_dir=skill_dir, fixture_dir=fixture_dir)
    stored = {} if fixture_dir is not None else filing_intel_sic(skill_dir)
    tickers = [str(item).upper() for item in (symbols or [])]
    if not tickers:
        tickers = sorted(set(fallback) | set(stored))
        if fixture_dir is not None:
            tickers = sorted(
                path.name for path in Path(fixture_dir).iterdir() if path.is_dir() and (path / "bars.csv").is_file()
            )
    for ticker in tickers:
        if ticker == "SPY":
            continue
        row = stored.get(ticker) or fallback.get(ticker)
        if not row or not row.get("sic"):
            continue
        mapping[ticker] = {
            "sic": str(row.get("sic")),
            "sic_description": str(row.get("sic_description") or ""),
            "sic_source": row.get("source") or ("fixture" if fixture_dir is not None else "fallback"),
        }
    return mapping


def build_sector_strength(
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
    symbols: list[str] | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of", extra={"groups": []})
    spy_closes, spy_source = _closes("SPY", cutoff, skill_dir, fixture_dir)
    if not spy_closes:
        return no_data(
            stream=STREAM, as_of=cutoff, source=SOURCE, extra={"groups": [], "reason_detail": "spy_bars_missing"}
        )
    spy_returns = {name: _return_over(spy_closes, sessions) for name, sessions in WINDOWS.items()}
    if any(value is None for value in spy_returns.values()):
        return no_data(
            stream=STREAM,
            as_of=cutoff,
            source=SOURCE,
            extra={"groups": [], "reason_detail": "spy_history_short"},
        )
    universe = _universe(skill_dir=skill_dir, fixture_dir=fixture_dir, symbols=symbols)
    groups: dict[str, dict[str, Any]] = {}
    bar_sources: set[str] = set()
    if spy_source:
        bar_sources.add(spy_source)
    for ticker, meta in universe.items():
        closes, source = _closes(ticker, cutoff, skill_dir, fixture_dir)
        if source:
            bar_sources.add(source)
        rets = {name: _return_over(closes, sessions) for name, sessions in WINDOWS.items()}
        if any(value is None for value in rets.values()):
            continue
        key = sic2(meta["sic"]) or "??"
        bucket = groups.setdefault(
            key,
            {
                "sic2": key,
                "label": sic_group_label(meta["sic"]),
                "members": [],
                "returns": {name: [] for name in WINDOWS},
            },
        )
        bucket["members"].append(ticker)
        for name in WINDOWS:
            bucket["returns"][name].append(rets[name])
    ranked: list[dict[str, Any]] = []
    for key, bucket in groups.items():
        if len(bucket["members"]) < MIN_MEMBERS:
            continue
        row: dict[str, Any] = {
            "sic2": key,
            "label": bucket["label"],
            "members": sorted(bucket["members"]),
            "member_count": len(bucket["members"]),
        }
        for name in WINDOWS:
            values = bucket["returns"][name]
            mean_ret = sum(values) / len(values)
            spy_ret = float(spy_returns[name] or 0.0)
            row[f"return_{name}"] = mean_ret
            row[f"spy_return_{name}"] = spy_ret
            row[f"rs_{name}"] = mean_ret - spy_ret
        ranked.append(row)
    if not ranked:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"groups": []})
    for name in WINDOWS:
        ordered = sorted(ranked, key=lambda item: float(item[f"rs_{name}"]), reverse=True)
        for rank, item in enumerate(ordered, start=1):
            item[f"rank_{name}"] = rank
    ranked.sort(key=lambda item: int(item.get("rank_1m") or 999))
    retrieved_at = utc_now_iso()
    payload = {
        "stream": STREAM,
        "groups": ranked,
        "windows": WINDOWS,
        "benchmark": "SPY",
        "bar_sources": sorted(bar_sources),
        "sic_note": "Groups use 2-digit SIC. Filing Intelligence SIC is preferred; otherwise the local fallback map.",
    }
    write_json(cache_path("sector", f"rank_{cutoff}.json", skill_dir=skill_dir), payload)
    return stamp(payload, as_of=cutoff, source=SOURCE, retrieved_at=retrieved_at, status=STATUS_OK)
