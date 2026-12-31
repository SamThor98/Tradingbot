"""Read-only Catalyst Impact Estimator for Tier 1 and Tier 2 events.

Display and research only. Estimates how much a catalyst could move company
revenue using local filings and fundamentals. Missing figures stay
``unmeasured``. This module does not fetch paid APIs, call an LLM, place
orders, or change a scan.
"""

from __future__ import annotations

import gzip
import json
import logging
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from core.catalyst_calendar import KEEP_TIERS, load_calendar_snapshot
from core.catalyst_tiers import classify_catalyst_tier
from core.filing_intel.fundamentals import REVENUE_TAGS, _facts_ns, ttm_flow

LOG = logging.getLogger(__name__)

PILLAR4_LABEL_FALLBACK = "Business about to inflect"
FOUR_PILLARS_CONFIG_ENV = "FOUR_PILLARS_CONFIG_PATH"
MATERIALITY_BANDS = ("transformative", "material", "moderate", "minor", "unmeasured")
IMPACT_BASES = (
    "contract_vs_ttm",
    "phase3_tam_vs_ttm",
    "guidance_vs_ttm",
    "buyout_premium",
    "unmeasured",
)
PHASE3_TYPES = {
    "phase_3",
    "phase3",
    "phase_iii",
    "fda",
    "pdufa",
    "fda_decision",
    "pdufa_decision",
}
GUIDANCE_TYPES = {
    "earnings",
    "earnings_release",
    "guidance",
    "guidance_raise",
    "guidance_cut",
}
BUYOUT_TYPES = {
    "acquisition",
    "buyout",
    "merger",
    "merger_or_termination",
    "tender_offer",
}
CONTRACT_TYPES = {
    "large_contract",
    "major_contract",
    "customer_win",
    "material_agreement",
}
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
MONEY_RE = re.compile(
    r"(?:(?:US)?\$|USD\s*)\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)"
    r"\s*(billion|million|thousand|bn|mm|m|b|k)?"
    r"|"
    r"\b([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)\s*"
    r"(billion|million|thousand)\s+(?:U\.?S\.?\s+)?dollars\b",
    re.IGNORECASE,
)
TERM_YEARS_RE = re.compile(
    r"(?:over|for|during)\s+(\d+(?:\.\d+)?)\s+years?"
    r"|"
    r"\b(\d+(?:\.\d+)?)\s*[- ]year(?:s)?\b",
    re.IGNORECASE,
)
WORD_YEARS = {
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
}
WORD_YEARS_RE = re.compile(
    r"(?:over|for|during)\s+(one|two|three|four|five|six|seven|eight|nine|ten)\s+years?"
    r"|"
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s*[- ]year(?:s)?\b",
    re.IGNORECASE,
)
CONTRACT_HINT_RE = re.compile(
    r"\b(contract|agreement|award|order|purchase order|customer win|deal value|"
    r"transaction value|consideration|enterprise value|offer price)\b",
    re.IGNORECASE,
)
TAM_HINT_RE = re.compile(
    r"\b(addressable market|total addressable|tam\b|peak sales|peak annual sales|"
    r"peak[- ]year sales|market opportunity|commercial opportunity)\b",
    re.IGNORECASE,
)
GUIDANCE_HINT_RE = re.compile(
    r"\b(guidance|outlook|expects? revenue|revenue of|full[- ]year revenue|"
    r"fy\s*20\d{2}\s+revenue|raises? guidance|cuts? guidance)\b",
    re.IGNORECASE,
)
GUIDANCE_RANGE_RE = re.compile(
    r"(?:(?:US)?\$|USD\s*)\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)"
    r"\s*(billion|million|thousand|bn|mm|m|b|k)?"
    r"\s*(?:to|-|–|—)\s*"
    r"(?:(?:US)?\$|USD\s*)?\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)"
    r"\s*(billion|million|thousand|bn|mm|m|b|k)?",
    re.IGNORECASE,
)

RevenueLoader = Callable[[str], dict[str, Any] | None]
FilingLoader = Callable[[dict[str, Any]], dict[str, Any] | None]


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(moment: datetime | None = None) -> str:
    current = moment or _utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_ticker(value: Any) -> str:
    ticker = str(value or "").strip().upper()
    return ticker if TICKER_RE.match(ticker) else ""


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _round_pct(value: float | None) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return round(number, 4)


def _round_usd(value: float | None) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return round(number, 2)


def _read_json(path: Path) -> Any:
    try:
        if path.name.endswith(".gz"):
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                return json.load(handle)
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, gzip.BadGzipFile) as exc:
        LOG.warning("catalyst impact could not read %s: %s", path, exc)
        return None


def _as_label(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        return _as_label(value.get("label") or value.get("name") or value.get("title"))
    return None


def _entry_is_pillar4(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    entry_id = str(entry.get("id") or "").strip()
    if entry_id in {"pillar_4", "business_about_to_inflect", "quality_growth_business", "4"}:
        return True
    number = entry.get("number", entry.get("pillar", entry.get("n")))
    return number in (4, "4")


def pillar4_label_from_payload(payload: Any) -> str | None:
    """Extract a Pillar 4 label from a shared-config payload."""
    if isinstance(payload, list):
        for entry in payload:
            if _entry_is_pillar4(entry):
                label = _as_label(entry)
                if label:
                    return label
        return None
    if not isinstance(payload, dict):
        return None
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        label = _as_label(
            pillars.get("pillar_4")
            or pillars.get("business_about_to_inflect")
            or pillars.get("quality_growth_business")
        )
        if label:
            return label
        nested = pillars.get("labels")
        if isinstance(nested, dict):
            label = _as_label(nested.get("pillar_4") or nested.get("business_about_to_inflect"))
            if label:
                return label
    if isinstance(pillars, list):
        label = pillar4_label_from_payload(pillars)
        if label:
            return label
    label = _as_label(payload.get("pillar_4"))
    if label:
        return label
    labels = payload.get("pillar_labels")
    if isinstance(labels, dict):
        label = _as_label(
            labels.get("pillar_4")
            or labels.get("business_about_to_inflect")
            or labels.get("quality_growth_business")
        )
        if label:
            return label
    if isinstance(labels, list):
        return pillar4_label_from_payload(labels)
    return None


def four_pillars_config_paths(
    *,
    skill_dir: Path | None = None,
    config_path: str | Path | None = None,
) -> list[Path]:
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    ordered: list[Path] = []
    seen: set[str] = set()

    def _add(raw: str | Path | None) -> None:
        if raw in (None, ""):
            return
        path = Path(str(raw))
        key = str(path)
        if key not in seen:
            seen.add(key)
            ordered.append(path)

    if config_path not in (None, ""):
        _add(config_path)
    env_raw = os.environ.get(FOUR_PILLARS_CONFIG_ENV, "").strip()
    if env_raw:
        _add(env_raw)
    try:
        from config import get_four_pillars_config_path

        _add(get_four_pillars_config_path(root))
    except Exception:
        pass
    _add(root / "config" / "four_pillars.json")
    try:
        from config import get_catalyst_tiers_config_path

        _add(get_catalyst_tiers_config_path(root))
    except Exception:
        _add(root / "config" / "catalyst_tiers.json")
    return ordered


def load_pillar4_label(
    *,
    skill_dir: Path | None = None,
    config_path: str | Path | None = None,
) -> str:
    """Return the config-driven Pillar 4 label, or the inflection fallback."""
    for path in four_pillars_config_paths(skill_dir=skill_dir, config_path=config_path):
        if not path.is_file():
            continue
        label = pillar4_label_from_payload(_read_json(path))
        if label:
            return label
    return PILLAR4_LABEL_FALLBACK


def default_impact_cache_path(skill_dir: Path | None = None) -> Path:
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    try:
        from config import get_catalyst_impact_cache_path

        raw = str(get_catalyst_impact_cache_path(root) or "").strip()
        if raw:
            return Path(raw)
    except Exception:
        pass
    env_raw = os.environ.get("CATALYST_IMPACT_CACHE_PATH", "").strip()
    if env_raw:
        return Path(env_raw)
    return root / "state" / "catalyst_impact_cache.json"


def _scale_unit(amount: float, unit: str | None) -> float:
    token = str(unit or "").strip().lower()
    if token in {"billion", "bn", "b"}:
        return amount * 1_000_000_000
    if token in {"million", "mm", "m"}:
        return amount * 1_000_000
    if token in {"thousand", "k"}:
        return amount * 1_000
    return amount


def parse_usd_amount(raw_amount: str, unit: str | None) -> float | None:
    try:
        amount = float(str(raw_amount).replace(",", ""))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(amount) or amount < 0:
        return None
    return _scale_unit(amount, unit)


def _excerpt(text: str, start: int, end: int, radius: int = 90) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    snippet = re.sub(r"\s+", " ", text[left:right]).strip()
    return snippet[:280]


def _term_years(window: str) -> float | None:
    match = TERM_YEARS_RE.search(window)
    if match:
        raw = match.group(1) or match.group(2)
        years = _finite(raw)
        if years and years > 0:
            return years
    word = WORD_YEARS_RE.search(window)
    if word:
        token = (word.group(1) or word.group(2) or "").lower()
        years = WORD_YEARS.get(token)
        if years:
            return years
    return None


def _citation(
    *,
    source_type: str,
    form_type: str = "",
    filing_date: str = "",
    accession_number: str = "",
    url: str = "",
    excerpt: str = "",
    as_of: str = "",
) -> dict[str, str]:
    return {
        "source_type": source_type,
        "form_type": form_type,
        "filing_date": filing_date,
        "accession_number": accession_number,
        "url": url,
        "excerpt": excerpt,
        "as_of": as_of,
    }


def _money_matches(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for match in MONEY_RE.finditer(text):
        if match.group(1) is not None:
            usd = parse_usd_amount(match.group(1), match.group(2))
        else:
            usd = parse_usd_amount(match.group(3), match.group(4))
        if usd is None:
            continue
        rows.append(
            {
                "usd": usd,
                "start": match.start(),
                "end": match.end(),
                "excerpt": _excerpt(text, match.start(), match.end()),
            }
        )
    return rows


def extract_filing_figures(
    text: str,
    *,
    citation_base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic filing-text extractor. Zero LLM calls. Never invents a figure."""
    blob = str(text or "")
    base = citation_base or {}
    as_of = str(base.get("as_of") or "")
    figures: dict[str, Any] = {
        "contract_usd": None,
        "contract_annualized_usd": None,
        "contract_term_years": None,
        "annualization_note": "",
        "tam_usd": None,
        "guidance_low_usd": None,
        "guidance_high_usd": None,
        "guidance_mid_usd": None,
        "buyout_usd": None,
        "citations": [],
    }
    if not blob.strip():
        return figures

    citations: list[dict[str, str]] = []

    def _cite(excerpt: str) -> dict[str, str]:
        row = _citation(
            source_type=str(base.get("source_type") or "filing_text"),
            form_type=str(base.get("form_type") or ""),
            filing_date=str(base.get("filing_date") or ""),
            accession_number=str(base.get("accession_number") or ""),
            url=str(base.get("url") or ""),
            excerpt=excerpt,
            as_of=as_of,
        )
        citations.append(row)
        return row

    range_match = GUIDANCE_RANGE_RE.search(blob)
    if range_match and GUIDANCE_HINT_RE.search(blob[max(0, range_match.start() - 80) : range_match.end() + 80] or blob):
        low = parse_usd_amount(range_match.group(1), range_match.group(2) or range_match.group(4))
        high = parse_usd_amount(range_match.group(3), range_match.group(4) or range_match.group(2))
        if low is not None and high is not None:
            if high < low:
                low, high = high, low
            figures["guidance_low_usd"] = _round_usd(low)
            figures["guidance_high_usd"] = _round_usd(high)
            figures["guidance_mid_usd"] = _round_usd((low + high) / 2.0)
            _cite(_excerpt(blob, range_match.start(), range_match.end()))

    for hit in _money_matches(blob):
        window = blob[max(0, hit["start"] - 100) : min(len(blob), hit["end"] + 100)]
        usd = float(hit["usd"])
        if figures["tam_usd"] is None and TAM_HINT_RE.search(window):
            figures["tam_usd"] = _round_usd(usd)
            _cite(hit["excerpt"])
            continue
        if figures["guidance_mid_usd"] is None and GUIDANCE_HINT_RE.search(window):
            figures["guidance_mid_usd"] = _round_usd(usd)
            figures["guidance_low_usd"] = _round_usd(usd)
            figures["guidance_high_usd"] = _round_usd(usd)
            _cite(hit["excerpt"])
            continue
        buyout_hit = re.search(r"\b(buyout|acquisition|merger|tender offer|acquired)\b", window, re.I)
        if figures["contract_usd"] is None and (CONTRACT_HINT_RE.search(window) or buyout_hit):
            years = _term_years(window)
            annualized = usd / years if years and years > 0 else usd
            note = ""
            if years and years > 0 and abs(annualized - usd) > 0.009:
                note = f"${usd:,.0f} over {years:g} years -> ${annualized:,.0f}/yr annualized"
            figures["contract_usd"] = _round_usd(usd)
            figures["contract_term_years"] = years
            figures["contract_annualized_usd"] = _round_usd(annualized)
            figures["annualization_note"] = note
            if buyout_hit:
                figures["buyout_usd"] = _round_usd(usd)
            _cite(hit["excerpt"])

    figures["citations"] = citations
    return figures


def _sec_filing_url(cik: str, accession: str) -> str:
    cik_digits = re.sub(r"\D", "", str(cik or ""))
    accn = str(accession or "").strip()
    if not cik_digits or not accn:
        return ""
    nodash = accn.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik_digits)}/{nodash}/{accn}-index.html"


def _lookup_cik(ticker: str, skill_dir: Path) -> str:
    symbol = _normalize_ticker(ticker)
    if not symbol:
        return ""
    fixture = skill_dir / "tests" / "fixtures" / "filing_intel" / symbol / "submissions.json"
    payload = _read_json(fixture) if fixture.is_file() else None
    if isinstance(payload, dict) and payload.get("cik"):
        return str(payload.get("cik")).zfill(10)
    for cache in (
        skill_dir / ".companyfacts" / "tickers.json",
        skill_dir / ".filing_intel" / "tickers.json",
    ):
        data = _read_json(cache) if cache.is_file() else None
        if isinstance(data, dict):
            rows = data.values() if all(isinstance(v, dict) for v in data.values()) else data.get("data") or []
            if isinstance(data.get("0"), dict):
                rows = data.values()
            for row in rows:
                if not isinstance(row, dict):
                    continue
                if str(row.get("ticker") or "").upper() == symbol and row.get("cik_str"):
                    return str(row.get("cik_str")).zfill(10)
                if str(row.get("ticker") or "").upper() == symbol and row.get("cik"):
                    return str(row.get("cik")).zfill(10)
    return ""


def _facts_candidates(ticker: str, skill_dir: Path) -> list[Path]:
    symbol = _normalize_ticker(ticker)
    cik = _lookup_cik(symbol, skill_dir)
    paths: list[Path] = []
    fixture_dir = skill_dir / "tests" / "fixtures" / "filing_intel" / symbol
    paths.extend(
        [
            fixture_dir / "companyfacts.json",
            fixture_dir / "companyfacts.json.gz",
            skill_dir / "data" / "fundamentals" / f"{symbol}.json",
            skill_dir / "data" / "companyfacts" / f"{symbol}.json",
        ]
    )
    if cik:
        paths.extend(
            [
                skill_dir / ".filing_intel" / "facts" / f"CIK{cik}.json",
                skill_dir / ".companyfacts" / "facts" / f"CIK{cik}.json",
            ]
        )
    return paths


def _fact_for_ttm(facts: dict[str, Any], ttm: dict[str, Any]) -> dict[str, Any]:
    ns = _facts_ns(facts, "us-gaap")
    tag = str(ttm.get("tag") or "")
    end = str(ttm.get("end") or "")[:10]
    filed = str(ttm.get("filed") or "")
    concept = ns.get(tag) or {}
    best: dict[str, Any] | None = None
    for unit_rows in (concept.get("units") or {}).values():
        for item in unit_rows or []:
            if str(item.get("end") or "")[:10] != end:
                continue
            if filed and str(item.get("filed") or "") != filed:
                continue
            best = item
            break
        if best:
            break
    return best or {}


def ttm_from_companyfacts(
    facts: dict[str, Any],
    *,
    ticker: str = "",
    cutoff: str | None = None,
) -> dict[str, Any] | None:
    """Compute TTM revenue from a local companyfacts document. Never invents a number."""
    if not isinstance(facts, dict) or not facts:
        return None
    ns = _facts_ns(facts, "us-gaap")
    flow = ttm_flow(ns, REVENUE_TAGS, cutoff)
    if not flow:
        return None
    value = _finite(flow.get("val"))
    if value is None:
        return None
    fact = _fact_for_ttm(facts, flow)
    cik = str(facts.get("cik") or "").zfill(10) if facts.get("cik") else ""
    accession = str(fact.get("accn") or "")
    form = str(fact.get("form") or "")
    filed = str(fact.get("filed") or flow.get("filed") or "")
    return {
        "ticker": _normalize_ticker(ticker),
        "ttm_revenue_usd": _round_usd(value),
        "ttm_period_end": str(flow.get("end") or "")[:10],
        "ttm_source": {
            "form": form,
            "filing_date": filed,
            "accession_number": accession,
            "url": _sec_filing_url(cik, accession),
        },
        "method": str(flow.get("method") or ""),
        "tag": str(flow.get("tag") or ""),
        "unmeasured_reason": "",
    }


def load_ttm_revenue(
    ticker: str,
    *,
    skill_dir: Path | None = None,
    facts: dict[str, Any] | None = None,
    revenue_loader: RevenueLoader | None = None,
    cutoff: str | None = None,
) -> dict[str, Any]:
    """Read-only TTM revenue loader. Returns unmeasured when local filings lack revenue."""
    symbol = _normalize_ticker(ticker)
    empty = {
        "ticker": symbol,
        "ttm_revenue_usd": None,
        "ttm_period_end": None,
        "ttm_source": None,
        "unmeasured_reason": "Trailing revenue is not available in local filings.",
    }
    if not symbol:
        empty["unmeasured_reason"] = "Ticker is missing."
        return empty
    if revenue_loader is not None:
        loaded = revenue_loader(symbol)
        if isinstance(loaded, dict) and _finite(loaded.get("ttm_revenue_usd")) is not None:
            return loaded
        if isinstance(loaded, dict):
            return {**empty, **loaded, "ttm_revenue_usd": _finite(loaded.get("ttm_revenue_usd"))}
        return empty
    if isinstance(facts, dict):
        parsed = ttm_from_companyfacts(facts, ticker=symbol, cutoff=cutoff)
        return parsed or empty
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    for path in _facts_candidates(symbol, root):
        if not path.is_file():
            continue
        payload = _read_json(path)
        if not isinstance(payload, dict):
            continue
        if _finite(payload.get("ttm_revenue_usd")) is not None:
            source = payload.get("ttm_source") if isinstance(payload.get("ttm_source"), dict) else {}
            return {
                "ticker": symbol,
                "ttm_revenue_usd": _round_usd(_finite(payload.get("ttm_revenue_usd"))),
                "ttm_period_end": payload.get("ttm_period_end"),
                "ttm_source": source,
                "unmeasured_reason": "",
            }
        parsed = ttm_from_companyfacts(payload, ticker=symbol, cutoff=cutoff)
        if parsed:
            return parsed
    return empty


def _event_tier(event: dict[str, Any]) -> int | None:
    raw = event.get("tier", event.get("catalyst_tier"))
    try:
        tier = int(raw) if raw is not None else 0
    except (TypeError, ValueError):
        classified = classify_catalyst_tier(
            catalyst_type=str(event.get("event_type") or "") or None,
            text=str(event.get("title") or event.get("text") or ""),
            form_type=str(event.get("form_type") or "") or None,
        )
        tier = int(classified.get("tier") or 0)
    return tier if tier in KEEP_TIERS else None


def _event_kind(event: dict[str, Any]) -> str:
    event_type = str(event.get("event_type") or event.get("catalyst_type") or "").strip().lower()
    text = f"{event.get('title') or ''} {event.get('text') or ''}".lower()
    if event_type in PHASE3_TYPES or re.search(r"\b(phase\s*3|phase iii|pdufa|fda)\b", text):
        return "phase3"
    if event_type in BUYOUT_TYPES or re.search(r"\b(buyout|acquisition|merger|tender offer|acquired by)\b", text):
        return "buyout"
    if event_type in GUIDANCE_TYPES or re.search(r"\b(earnings|guidance|outlook)\b", text):
        return "guidance"
    if event_type in CONTRACT_TYPES or re.search(r"\b(contract|customer win|agreement)\b", text):
        return "contract"
    return "other"


def materiality_band(
    pct_of_ttm: float | None,
    *,
    impact_basis: str,
    tier: int | None,
    tam_usd: float | None = None,
    ttm_usd: float | None = None,
) -> str:
    if impact_basis == "phase3_tam_vs_ttm" and tier == 1:
        tam = _finite(tam_usd)
        ttm = _finite(ttm_usd)
        if tam is not None and ttm is not None and ttm > 0 and tam >= 2.0 * ttm:
            return "transformative"
    pct = _finite(pct_of_ttm)
    if pct is None:
        return "unmeasured"
    magnitude = abs(pct)
    if magnitude >= 25.0:
        return "transformative"
    if magnitude >= 10.0:
        return "material"
    if magnitude >= 3.0:
        return "moderate"
    return "minor"


def _pct_of_ttm(numerator: float | None, ttm: float | None) -> float | None:
    top = _finite(numerator)
    base = _finite(ttm)
    if top is None or base is None or base == 0:
        return None
    return _round_pct(100.0 * top / base)


def _event_citation(event: dict[str, Any], as_of: str) -> dict[str, str]:
    return _citation(
        source_type=str(event.get("source") or "calendar_event"),
        form_type=str(event.get("form_type") or ""),
        filing_date=str(event.get("filing_date") or event.get("event_date") or ""),
        accession_number=str(event.get("accession_number") or event.get("accession") or ""),
        url=str(event.get("source_url") or event.get("url") or ""),
        excerpt=str(event.get("title") or event.get("text") or "")[:280],
        as_of=str(event.get("as_of") or as_of),
    )


def _ttm_citation(ttm: dict[str, Any], as_of: str) -> dict[str, str] | None:
    source = ttm.get("ttm_source") if isinstance(ttm.get("ttm_source"), dict) else None
    if not source:
        return None
    return _citation(
        source_type="companyfacts",
        form_type=str(source.get("form") or ""),
        filing_date=str(source.get("filing_date") or ""),
        accession_number=str(source.get("accession_number") or ""),
        url=str(source.get("url") or ""),
        excerpt=f"TTM revenue {ttm.get('ttm_revenue_usd')} for period ending {ttm.get('ttm_period_end')}",
        as_of=as_of,
    )


def estimate_event_impact(
    event: dict[str, Any],
    *,
    ttm: dict[str, Any] | None = None,
    filing_text: str | None = None,
    filing_meta: dict[str, Any] | None = None,
    skill_dir: Path | None = None,
    revenue_loader: RevenueLoader | None = None,
    pillar4_label: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Estimate revenue impact for one Tier 1/2 event. Never fabricates a missing figure."""
    stamp = as_of or _iso_utc()
    label = pillar4_label or load_pillar4_label(skill_dir=skill_dir)
    ticker = _normalize_ticker(event.get("ticker"))
    tier = _event_tier(event)
    kind = _event_kind(event)
    text_parts = [
        str(filing_text or ""),
        str(event.get("text") or ""),
        str(event.get("title") or ""),
        str(event.get("excerpt") or ""),
    ]
    blob = "\n".join(part for part in text_parts if part.strip())
    meta = filing_meta or {}
    citation_base = {
        "source_type": str(meta.get("source_type") or event.get("source") or "filing_text"),
        "form_type": str(meta.get("form_type") or event.get("form_type") or ""),
        "filing_date": str(meta.get("filing_date") or event.get("filing_date") or event.get("event_date") or ""),
        "accession_number": str(
            meta.get("accession_number") or event.get("accession_number") or event.get("accession") or ""
        ),
        "url": str(meta.get("url") or event.get("source_url") or ""),
        "as_of": stamp,
    }
    figures = extract_filing_figures(blob, citation_base=citation_base)
    ttm_row = ttm if isinstance(ttm, dict) else load_ttm_revenue(
        ticker, skill_dir=skill_dir, revenue_loader=revenue_loader
    )
    ttm_usd = _finite(ttm_row.get("ttm_revenue_usd")) if isinstance(ttm_row, dict) else None

    impact_basis = "unmeasured"
    annual_impact: float | None = None
    tam_usd: float | None = None
    notes: list[str] = []
    unmeasured_reason = ""

    if kind == "phase3":
        tam_usd = _finite(figures.get("tam_usd"))
        if tam_usd is not None:
            impact_basis = "phase3_tam_vs_ttm"
            annual_impact = tam_usd
        else:
            unmeasured_reason = "Phase 3 / FDA filing text has no TAM or peak-sales figure."
    elif kind == "guidance":
        mid = _finite(figures.get("guidance_mid_usd"))
        if mid is not None and ttm_usd is not None:
            impact_basis = "guidance_vs_ttm"
            annual_impact = _round_usd(mid - ttm_usd)
            notes.append("Guidance delta is the filing midpoint minus trailing revenue.")
        elif mid is not None:
            impact_basis = "guidance_vs_ttm"
            annual_impact = mid
            unmeasured_reason = "Guidance figure is present, but trailing revenue is unmeasured."
        else:
            unmeasured_reason = "Earnings / guidance text has no revenue range."
    elif kind == "buyout":
        deal = _finite(figures.get("buyout_usd") or figures.get("contract_usd"))
        if deal is not None:
            impact_basis = "buyout_premium"
            annual_impact = deal
        else:
            unmeasured_reason = "Buyout / M&A filing text has no deal-size figure."
    else:
        annualized = _finite(figures.get("contract_annualized_usd") or figures.get("contract_usd"))
        if annualized is not None:
            impact_basis = "contract_vs_ttm"
            annual_impact = annualized
            if figures.get("annualization_note"):
                notes.append(str(figures["annualization_note"]))
        elif _finite(figures.get("tam_usd")) is not None:
            tam_usd = _finite(figures.get("tam_usd"))
            impact_basis = "phase3_tam_vs_ttm"
            annual_impact = tam_usd
        else:
            unmeasured_reason = "Filing text has no contract, TAM, guidance, or deal-size figure."

    pct = None
    if impact_basis == "guidance_vs_ttm" and annual_impact is not None and ttm_usd is not None:
        pct = _pct_of_ttm(annual_impact, ttm_usd)
    elif impact_basis == "phase3_tam_vs_ttm":
        pct = _pct_of_ttm(tam_usd if tam_usd is not None else annual_impact, ttm_usd)
    elif annual_impact is not None:
        pct = _pct_of_ttm(annual_impact, ttm_usd)

    if annual_impact is not None and ttm_usd is None and not unmeasured_reason:
        unmeasured_reason = "Trailing revenue is not available in local filings."

    band = materiality_band(
        pct,
        impact_basis=impact_basis,
        tier=tier,
        tam_usd=tam_usd,
        ttm_usd=ttm_usd,
    )
    if pct is None:
        band = "unmeasured"
        if impact_basis != "unmeasured" and ttm_usd is None:
            notes.append("Percent of TTM revenue stays unmeasured until local trailing revenue is present.")
        if impact_basis == "unmeasured":
            annual_impact = None
            tam_usd = None

    citations = list(figures.get("citations") or [])
    event_cite = _event_citation(event, stamp)
    if event_cite not in citations:
        citations.append(event_cite)
    ttm_cite = _ttm_citation(ttm_row, stamp) if isinstance(ttm_row, dict) else None
    if ttm_cite:
        citations.append(ttm_cite)

    measured = band != "unmeasured" and pct is not None
    if not measured:
        confidence = "unmeasured"
    elif citation_base.get("accession_number") and ttm_cite:
        confidence = "high"
    elif figures.get("citations"):
        confidence = "medium"
    else:
        confidence = "low"

    inflection = bool(tier in KEEP_TIERS and band in {"transformative", "material"})
    shrinking_ok = tier == 1
    notes.append(
        f"{label}: transformative or material Tier 1-2 impact can change the revenue trajectory."
    )
    notes.append("Shrinking revenue is allowed only when a Tier 1 catalyst is pending.")
    if unmeasured_reason:
        notes.append(unmeasured_reason)

    return {
        "ticker": ticker,
        "event_date": event.get("event_date"),
        "event_type": event.get("event_type"),
        "title": event.get("title"),
        "tier": tier,
        "tier_label": event.get("tier_label") or event.get("catalyst_tier_label") or "",
        "short_label": event.get("short_label") or event.get("catalyst_tier_label") or "",
        "impact_basis": impact_basis if measured or annual_impact is not None or tam_usd is not None else "unmeasured",
        "estimated_annual_revenue_impact_usd": _round_usd(annual_impact) if measured or annual_impact is not None else None,
        "estimated_tam_usd": _round_usd(tam_usd),
        "ttm_revenue_usd": _round_usd(ttm_usd),
        "ttm_period_end": ttm_row.get("ttm_period_end") if isinstance(ttm_row, dict) else None,
        "ttm_source": ttm_row.get("ttm_source") if isinstance(ttm_row, dict) else None,
        "pct_of_ttm_revenue": pct,
        "materiality_band": band,
        "pillar4_trajectory_inflection": inflection,
        "allows_shrinking_revenue_exception": shrinking_ok,
        "pillar_4_label": label,
        "citations": citations,
        "confidence": confidence,
        "notes": " ".join(notes).strip(),
        "unmeasured_reason": unmeasured_reason if not measured else "",
        "annualization_note": figures.get("annualization_note") or "",
        "read_only": True,
    }


def _local_filing_text(event: dict[str, Any], skill_dir: Path) -> dict[str, Any] | None:
    ticker = _normalize_ticker(event.get("ticker"))
    if not ticker:
        return None
    fixture_dir = skill_dir / "tests" / "fixtures" / "filing_intel" / ticker
    if fixture_dir.is_dir():
        for path in sorted(fixture_dir.glob("8-K_*.html.gz")) + sorted(fixture_dir.glob("8-K_*.html")):
            payload = None
            try:
                if path.name.endswith(".gz"):
                    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
                        payload = handle.read()
                else:
                    payload = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                payload = None
            if payload:
                accession = path.name.split("_", 1)[-1].replace(".html.gz", "").replace(".html", "")
                return {
                    "text": re.sub(r"<[^>]+>", " ", payload),
                    "form_type": "8-K",
                    "accession_number": accession,
                    "url": str(event.get("source_url") or ""),
                    "source_type": "filing_intel_fixture",
                }
    try:
        from sqlalchemy import select

        from core.filing_intel.store import make_session
        from webapp.models import FiFiling
    except Exception:
        return None
    db_path = skill_dir / "webapp" / "webapp.db"
    if not db_path.is_file():
        return None
    session = None
    try:
        session = make_session(f"sqlite:///{db_path.as_posix()}")
        rows = list(
            session.scalars(
                select(FiFiling).where(FiFiling.ticker == ticker).order_by(FiFiling.filing_date.desc()).limit(8)
            ).all()
        )
        chunks: list[str] = []
        meta: dict[str, Any] = {}
        for row in rows:
            text_path = str(getattr(row, "text_path", "") or "")
            if not text_path or not Path(text_path).is_file():
                continue
            chunks.append(Path(text_path).read_text(encoding="utf-8", errors="replace"))
            if not meta:
                meta = {
                    "form_type": str(getattr(row, "form", "") or ""),
                    "filing_date": str(getattr(row, "filing_date", "") or ""),
                    "accession_number": str(getattr(row, "accession", "") or ""),
                    "url": str(getattr(row, "filing_url", "") or ""),
                    "source_type": "filing_intel",
                }
        if not chunks:
            return None
        meta["text"] = "\n".join(chunks)
        return meta
    except Exception as exc:
        LOG.warning("catalyst impact filing store read failed for %s: %s", ticker, exc)
        return None
    finally:
        if session is not None:
            session.close()


def filter_impact_items(
    items: list[dict[str, Any]],
    *,
    ticker: str | None = None,
    tier: int | str | None = None,
    materiality: str | None = None,
    only_measured: bool = False,
) -> list[dict[str, Any]]:
    want_ticker = _normalize_ticker(ticker) if ticker else ""
    want_tier: int | None = None
    if tier not in (None, ""):
        try:
            parsed = int(tier)
        except (TypeError, ValueError):
            parsed = 0
        want_tier = parsed if parsed in KEEP_TIERS else -1
    want_band = str(materiality or "").strip().lower()
    filtered: list[dict[str, Any]] = []
    for item in items:
        if want_ticker and str(item.get("ticker") or "").upper() != want_ticker:
            continue
        if want_tier == -1:
            continue
        if want_tier in KEEP_TIERS and int(item.get("tier") or 0) != want_tier:
            continue
        if want_band and str(item.get("materiality_band") or "") != want_band:
            continue
        if only_measured and str(item.get("materiality_band") or "") == "unmeasured":
            continue
        filtered.append(item)
    return filtered


def _summary_counts(items: list[dict[str, Any]]) -> dict[str, int]:
    counts = {
        "total": len(items),
        "measured": 0,
        "unmeasured": 0,
        "transformative": 0,
        "material": 0,
        "moderate": 0,
        "minor": 0,
        "pillar4_inflection": 0,
        "tier_1": 0,
        "tier_2": 0,
    }
    for item in items:
        band = str(item.get("materiality_band") or "unmeasured")
        if band == "unmeasured":
            counts["unmeasured"] += 1
        else:
            counts["measured"] += 1
            if band in counts:
                counts[band] += 1
        if item.get("pillar4_trajectory_inflection"):
            counts["pillar4_inflection"] += 1
        if item.get("tier") == 1:
            counts["tier_1"] += 1
        elif item.get("tier") == 2:
            counts["tier_2"] += 1
    return counts


def build_catalyst_impact_report(
    calendar_snapshot: dict[str, Any] | None = None,
    *,
    skill_dir: Path | None = None,
    revenue_loader: RevenueLoader | None = None,
    filing_loader: FilingLoader | None = None,
    cache_path: str | Path | None = None,
    persist: bool = False,
    ticker: str | None = None,
    tier: int | str | None = None,
    materiality: str | None = None,
    only_measured: bool = False,
    pillar_config_path: str | Path | None = None,
) -> dict[str, Any]:
    """Build a read-only impact report from a catalyst calendar snapshot."""
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    snapshot = calendar_snapshot if isinstance(calendar_snapshot, dict) else load_calendar_snapshot()
    as_of = str(snapshot.get("as_of") or _iso_utc())
    label = load_pillar4_label(skill_dir=root, config_path=pillar_config_path)
    items: list[dict[str, Any]] = []
    for event in list(snapshot.get("events") or []):
        if not isinstance(event, dict):
            continue
        event_tier = _event_tier(event)
        if event_tier not in KEEP_TIERS:
            continue
        filing = filing_loader(event) if filing_loader is not None else _local_filing_text(event, root)
        filing_text = ""
        filing_meta: dict[str, Any] = {}
        if isinstance(filing, dict):
            filing_text = str(filing.get("text") or "")
            filing_meta = filing
        elif isinstance(filing, str):
            filing_text = filing
        ttm = None
        if revenue_loader is not None:
            ttm = load_ttm_revenue(str(event.get("ticker") or ""), revenue_loader=revenue_loader)
        items.append(
            estimate_event_impact(
                event,
                ttm=ttm,
                filing_text=filing_text,
                filing_meta=filing_meta,
                skill_dir=root,
                revenue_loader=None if ttm is not None else revenue_loader,
                pillar4_label=label,
                as_of=as_of,
            )
        )
    filtered = filter_impact_items(
        items,
        ticker=ticker,
        tier=tier,
        materiality=materiality,
        only_measured=only_measured,
    )
    caveats = [
        "Display and research only. Figures come from local filings and stay unmeasured when the number is absent.",
        "No paid APIs or LLM calls. Spend is $0.",
        f"{label}: transformative or material Tier 1-2 impact can change revenue trajectory.",
        "Shrinking revenue is allowed only when a Tier 1 catalyst is pending.",
    ]
    if not snapshot.get("events"):
        caveats.append(str(snapshot.get("note") or "No catalyst calendar snapshot cached yet."))
    report = {
        "items": filtered,
        "summary": _summary_counts(filtered),
        "pillar_4_label": label,
        "as_of": as_of,
        "caveats": caveats,
        "cache_hit": bool(snapshot.get("cache_hit")),
        "read_only": True,
        "spend_usd": 0,
    }
    if persist:
        target = Path(cache_path) if cache_path is not None else default_impact_cache_path(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        report["cache_path"] = str(target)
    return report


def load_impact_snapshot(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path) if path is not None else default_impact_cache_path()
    if not target.is_file():
        return {
            "items": [],
            "summary": _summary_counts([]),
            "pillar_4_label": load_pillar4_label(),
            "as_of": _iso_utc(),
            "caveats": ["No catalyst impact snapshot cached yet."],
            "cache_hit": False,
            "read_only": True,
            "spend_usd": 0,
        }
    payload = _read_json(target)
    if not isinstance(payload, dict):
        return load_impact_snapshot(path=target.parent / "__missing_impact_cache__.json")
    payload["cache_hit"] = True
    return payload
