"""SIC group labels and a local ticker fallback map.

Sector relative strength prefers Filing Intelligence / SEC submissions SIC
codes. When those are missing, this fallback map is used. Groups are 2-digit
SIC divisions so names can be ranked even before the secdata profile stream
is populated.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.platform_data import cache_path, read_json

# Public SIC 2-digit titles (OSHA / SEC SIC manual).
SIC2_LABELS: dict[str, str] = {
    "01": "Agricultural production - crops",
    "10": "Metal mining",
    "12": "Coal mining",
    "13": "Oil and gas extraction",
    "15": "Building construction",
    "20": "Food and kindred products",
    "28": "Chemicals and allied products",
    "29": "Petroleum refining",
    "35": "Industrial and commercial machinery",
    "36": "Electronic and other electrical equipment",
    "37": "Transportation equipment",
    "38": "Measuring and analyzing instruments",
    "48": "Communications",
    "49": "Electric, gas, and sanitary services",
    "50": "Wholesale trade - durable goods",
    "53": "General merchandise stores",
    "57": "Home furniture and furnishings stores",
    "58": "Eating and drinking places",
    "60": "Depository institutions",
    "62": "Security and commodity brokers",
    "63": "Insurance carriers",
    "67": "Holding and other investment offices",
    "73": "Business services",
    "80": "Health services",
    "87": "Engineering and management services",
}

# Small built-in fallback so the ranker can run before secdata profiles exist.
BUILTIN_SIC: dict[str, dict[str, str]] = {
    "AAPL": {"sic": "3571", "sic_description": "Electronic Computers"},
    "MSFT": {"sic": "7372", "sic_description": "Services-Prepackaged Software"},
    "NVDA": {"sic": "3674", "sic_description": "Semiconductors and Related Devices"},
    "XOM": {"sic": "2911", "sic_description": "Petroleum Refining"},
    "GME": {"sic": "5734", "sic_description": "Radio, Television, and Consumer Electronics Stores"},
    "JPM": {"sic": "6021", "sic_description": "National Commercial Banks"},
    "SPY": {"sic": "", "sic_description": "benchmark"},
}


def sic2(code: str | None) -> str | None:
    digits = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(digits) < 2:
        return None
    return digits[:2]


def sic_group_label(code: str | None) -> str:
    key = sic2(code)
    if not key:
        return "Unknown SIC"
    return SIC2_LABELS.get(key, f"SIC {key}")


def load_fallback_map(*, skill_dir: Path | None = None, fixture_dir: Path | None = None) -> dict[str, dict[str, str]]:
    mapping = {ticker: dict(row) for ticker, row in BUILTIN_SIC.items()}
    paths: list[Path] = []
    if fixture_dir is not None:
        paths.append(Path(fixture_dir) / "sic_fallback.json")
    paths.append(cache_path("sector", "sic_fallback.json", skill_dir=skill_dir))
    for path in paths:
        payload = read_json(path)
        if not isinstance(payload, dict):
            continue
        for ticker, row in payload.items():
            if isinstance(row, dict) and row.get("sic"):
                mapping[str(ticker).upper()] = {
                    "sic": str(row.get("sic")),
                    "sic_description": str(row.get("sic_description") or ""),
                }
    return mapping


def filing_intel_sic(skill_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    """Read SIC codes already stored by Filing Intelligence. No network."""
    try:
        from webapp.db import SessionLocal
        from webapp.models import FiCompany
    except Exception:
        return {}
    out: dict[str, dict[str, Any]] = {}
    session = SessionLocal()
    try:
        for row in session.query(FiCompany).all():
            ticker = str(row.ticker or "").upper()
            if ticker and row.sic:
                out[ticker] = {"sic": str(row.sic), "sic_description": "", "source": "filing_intel"}
    except Exception:
        return {}
    finally:
        session.close()
    return out
