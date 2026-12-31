"""Configurable locations for local CIO research evidence.

The dot agent stored reviewed CIO evidence in sibling folders next to the repo
(folders named TradingBot_alpha_*, TradingBot_cio_*, TradingBot_macro_*). Those paths
are not portable, so every location is resolved here instead:

* an environment variable, when set to a non-empty value, wins;
* otherwise the default is repo-relative (data/cio_evidence/<name> under the
  repo root for reviewed evidence, data/... under the repo root for shared
  market and SEC data).

Resolution never reads .env, never touches the network, and never creates
directories. A missing location is returned as a path that does not exist; the
callers already fail closed and report the view as unavailable.
"""

from __future__ import annotations

import os
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
CIO_EVIDENCE_DIR = REPO_ROOT / "data" / "cio_evidence"

# Environment variable -> default subdirectory under data/cio_evidence.
EVIDENCE_DIRS: dict[str, tuple[str, str]] = {
    "industry_tr": ("TRADINGBOT_CIO_INDUSTRY_TR_DIR", "industry_tr"),
    "benchmark_qual": ("TRADINGBOT_CIO_BENCHMARK_QUAL_DIR", "benchmark_qual"),
    "screener": ("TRADINGBOT_CIO_SCREENER_DIR", "screener"),
    "company_expansion": ("TRADINGBOT_CIO_COMPANY_EXPANSION_DIR", "company_expansion"),
    "company_shards": ("TRADINGBOT_CIO_COMPANY_SHARDS_DIR", "company_shards"),
    "company_shard_adapter": ("TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR", "company_shard_adapter"),
    "alpha_evidence": ("TRADINGBOT_CIO_EVIDENCE_ROOT", "alpha_evidence"),
    "spy_benchmark": ("TRADINGBOT_CIO_SPY_BENCHMARK_DIR", "spy_benchmark"),
    "price_repair": ("TRADINGBOT_CIO_PRICE_REPAIR_DIR", "price_repair"),
    "macro_evidence": ("TRADINGBOT_CIO_MACRO_EVIDENCE_DIR", "macro_evidence"),
    "amd_tagged_cash_scopes": ("TRADINGBOT_CIO_AMD_CASH_SCOPES_DIR", "amd_tagged_cash_scopes"),
    "alpha_disposition": ("TRADINGBOT_CIO_ALPHA_DISPOSITION_DIR", "alpha_disposition"),
    "net_income_adapter": ("TRADINGBOT_CIO_NET_INCOME_ADAPTER_DIR", "net_income_adapter"),
    "net_income_reconcile": ("TRADINGBOT_CIO_NET_INCOME_RECONCILE_DIR", "net_income_reconcile"),
    "wmt_reconciled_adapter": ("TRADINGBOT_CIO_WMT_RECONCILED_ADAPTER_DIR", "wmt_reconciled_adapter"),
    "statement_reconcile": ("TRADINGBOT_CIO_STATEMENT_RECONCILE_DIR", "statement_reconcile"),
    "semicap_history": ("TRADINGBOT_CIO_SEMICAP_HISTORY_DIR", "semicap_history"),
}

COMPACT_DIR_ENV = "EODHD_COMPACT_DIR"
COMPANYFACTS_ZIP_ENV = "TRADINGBOT_CIO_COMPANYFACTS_ZIP"


def _env_path(name: str) -> Path | None:
    raw = (os.environ.get(name) or "").strip()
    return Path(raw) if raw else None


def evidence_dir(name: str) -> Path:
    """Reviewed CIO evidence directory for a key of EVIDENCE_DIRS."""
    env_name, subdir = EVIDENCE_DIRS[name]
    return _env_path(env_name) or (CIO_EVIDENCE_DIR / subdir)


def compact_dir() -> Path:
    """EODHD compact daily-bar folder (same env override as core.trading_os.bars)."""
    return _env_path(COMPACT_DIR_ENV) or (REPO_ROOT / "data" / "eodhd" / "compact")


def companyfacts_zip() -> Path:
    """SEC companyfacts bulk zip."""
    return _env_path(COMPANYFACTS_ZIP_ENV) or (REPO_ROOT / "data" / "sec" / "companyfacts.zip")


def frozen_company_history_core() -> Path:
    """Repo copy of the frozen company operating-history core module."""
    return SKILL_DIR / "core" / "research_company_operating_history.py"


VALIDATION_ARTIFACTS_ENV = "TRADINGBOT_VALIDATION_ARTIFACTS_DIR"


def validation_artifacts_dir() -> Path:
    """Validation artifacts directory (env-overridable for hermetic CI)."""
    return _env_path(VALIDATION_ARTIFACTS_ENV) or (SKILL_DIR / "validation_artifacts")


def us_all_compact_dir() -> Path:
    return _env_path("TRADINGBOT_US_ALL_COMPACT_DIR") or (REPO_ROOT / "data" / "eodhd" / "us_all" / "compact")


def us_all_eod_dir() -> Path:
    return _env_path("TRADINGBOT_US_ALL_EOD_DIR") or (REPO_ROOT / "data" / "eodhd" / "us_all" / "eod")


def price_cache_dir() -> Path:
    return _env_path("TRADINGBOT_PRICE_CACHE_DIR") or (REPO_ROOT / "price_cache")
