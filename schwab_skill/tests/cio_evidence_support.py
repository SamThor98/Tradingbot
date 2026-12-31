"""Synthetic CIO evidence for tests that must run without the operator's data roots.

Nothing here is market data. Prices come from a seeded random walk, and the
sector total-return bundle only satisfies the loader's structural checks.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
import tempfile
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from core import industry_total_return_evidence as industry_tr

STUDY_AS_OF = date(2026, 12, 29)
_STUDY_SESSIONS = 2_700
_STOCKS = ("CVX", "XOM", "CAT", "GE", "WMT")


def write_price_cache(compact_dir: Path, tickers: Iterable[str]) -> None:
    """Write seeded random-walk daily bars for SPY and ``tickers`` under ``compact_dir/eod``."""
    eod = compact_dir / "eod"
    eod.mkdir(parents=True)
    sessions = pd.bdate_range(end=STUDY_AS_OF, periods=_STUDY_SESSIONS)
    rng = np.random.default_rng(20261229)
    market = rng.normal(0.0003, 0.009, _STUDY_SESSIONS)
    for ticker in dict.fromkeys(("SPY", *tickers)):
        own = np.zeros(_STUDY_SESSIONS) if ticker == "SPY" else rng.normal(0.0, 0.008, _STUDY_SESSIONS)
        close = np.round(100.0 * np.exp(np.cumsum(market + own)), 4)
        pd.DataFrame(
            {
                "date": sessions.strftime("%Y-%m-%d"),
                "open": close,
                "high": close,
                "low": close,
                "close": close,
                "volume": 1_000_000,
            }
        ).to_parquet(eod / f"{ticker}.parquet", index=False)


@functools.cache
def _study_payload(name: str) -> dict[str, Any]:
    from core import driver_study_service as service
    from core.driver_study_sources import SECTOR_ETF_TICKERS

    with tempfile.TemporaryDirectory(prefix="driver-study-", ignore_cleanup_errors=True) as tmp:
        compact_dir = Path(tmp) / "compact"
        write_price_cache(compact_dir, (*SECTOR_ETF_TICKERS, *_STOCKS))
        scope = {"compact_dir": str(compact_dir)}
        # The live 45s cold budget can expire under pytest-xdist load and emit
        # unmeasured exposures. Fixture builds need a complete measured payload.
        original_budget = service.COLD_COMPUTE_BUDGET_SEC
        service.COLD_COMPUTE_BUDGET_SEC = max(float(original_budget), 180.0)
        try:
            if name == "industry":
                controls = {
                    "dataset": "local_sector_etf_proxy",
                    "signal": "momentum",
                    "lookback": 12,
                    "skip": 1,
                    "trading_cost_bps": 10.0,
                    "annual_borrow_bps": 50.0,
                    "start": None,
                    "end": None,
                }
                payload = service._run_industry_payload(controls, as_of=STUDY_AS_OF, data_scope=scope)
            else:
                payload = service._run_driver_study_payload(frequency=name, as_of=STUDY_AS_OF, data_scope=scope)
        finally:
            service.COLD_COMPUTE_BUDGET_SEC = original_budget
    return json.loads(json.dumps(payload, default=str))


def study_payload(name: str) -> dict[str, Any]:
    """Private copy of the ``daily``, ``weekly``, or ``industry`` payload the service builds."""
    return copy.deepcopy(_study_payload(name))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _synthetic_study(basis: str) -> dict[str, Any]:
    holding_dates = pd.date_range(
        industry_tr.LOCKED_FIRST_HOLDING, industry_tr.LOCKED_LAST_HOLDING, freq="ME"
    ).strftime("%Y-%m-%d")
    month = {"eligible_count": 11, "longs": ["XLK"], "shorts": ["XLE"], "weights": {"XLK": 0.5, "XLE": -0.5}}
    return {
        "ok": True,
        "status": "complete",
        "engine": industry_tr.LOCKED_ENGINE,
        "research_only": True,
        "promotion": False,
        "profitability_claim": False,
        "spec": dict(industry_tr.LOCKED_SPEC),
        "source": {
            "return_basis": basis,
            "price_basis": industry_tr.LOCKED_PRICE_BASIS,
            "price_field": industry_tr.LOCKED_PRICE_FIELD,
            "etf_proxy": True,
            "french_industry_dataset": False,
            "row_count": industry_tr.LOCKED_PANEL_ROWS,
            "groups": list(industry_tr.LOCKED_GROUPS),
        },
        "months": [{"holding_date": stamp, **month} for stamp in holding_dates],
        "summary": dict(industry_tr.PINNED_SUMMARIES[basis]),
    }


def repin_locked_bundle(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Rewrite the manifest for the files on disk and pin their hashes for this test."""
    pins = {name: _sha256(root / name) for name in industry_tr.ALLOWLIST_FILES if name != industry_tr.MANIFEST_NAME}
    engine_sha256 = industry_tr._engine_sha256()
    manifest = {
        "status": industry_tr.PINNED_MANIFEST_STATUS,
        "engine_sha256": engine_sha256,
        "issuer_workbook": {
            "sha256": industry_tr.PINNED_ISSUER_WORKBOOK_SHA256,
            "extract_sha256": pins[industry_tr.EXTRACT_NAME],
        },
        "common_price_start": industry_tr.LOCKED_COMMON_PRICE_START,
        "common_price_end": industry_tr.LOCKED_COMMON_PRICE_END,
        "monthly_panel_rows": industry_tr.LOCKED_PANEL_ROWS,
        "panel_months": industry_tr.LOCKED_PANEL_MONTHS,
        "spec": dict(industry_tr.LOCKED_SPEC),
        "artifact_sha256": pins,
        "summaries": industry_tr.PINNED_SUMMARIES,
        "issuer_total_rows": industry_tr.LOCKED_ISSUER_TOTAL_ROWS,
        "candidate_rows": industry_tr.LOCKED_CANDIDATE_ROWS,
        "excluded_candidate_rows": industry_tr.LOCKED_EXCLUDED_CANDIDATE_ROWS,
        "common_panel_distribution_rows": industry_tr.LOCKED_COMMON_PANEL_DISTRIBUTION_ROWS,
        "coverage": {
            "XLY": {
                "action_qa": {
                    "strict_0_006_amount_pass": False,
                    "annual_amount_abs_error_usd": industry_tr.LOCKED_XLY_ABS_ERROR_USD,
                }
            }
        },
        "changed_books": industry_tr.LOCKED_ORDERED_BOOK_LIST_CHANGES,
        "limitations": ["Synthetic test bundle."],
    }
    manifest_path = root / industry_tr.MANIFEST_NAME
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    pins[industry_tr.MANIFEST_NAME] = _sha256(manifest_path)
    monkeypatch.setattr(industry_tr, "PINNED_SHA256", pins)
    # The production engine pin is a raw-byte hash, so it depends on checkout line endings.
    monkeypatch.setattr(industry_tr, "PINNED_ENGINE_SHA256", engine_sha256)


def synthetic_locked_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Sector total-return bundle that passes every loader check before book counts.

    The loader is pointed at it and its hashes are pinned for the test. The books
    never change, so an untouched bundle stops at the locked book-change count.
    """
    root = tmp_path / "locked_copy"
    root.mkdir()
    for name in industry_tr.ALLOWLIST_FILES:
        (root / name).write_text(f"synthetic,{name}\n", encoding="utf-8")
    for name, basis in (
        (industry_tr.PRICE_STUDY_NAME, "price_only"),
        (industry_tr.CASH_STUDY_NAME, "cash_reinvested"),
    ):
        (root / name).write_text(json.dumps(_synthetic_study(basis)), encoding="utf-8")
    repin_locked_bundle(root, monkeypatch)
    monkeypatch.setattr(industry_tr, "LOCKED_ARTIFACT_DIR", root)
    return root
