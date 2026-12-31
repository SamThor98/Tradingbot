"""Read-only forward catalyst calendar for Ready Bench, scanner, and flowscan names.

Display and research only. Uses free public sources, classifies every candidate
through ``catalyst_tiers``, and keeps Tier 1 (binary) and Tier 2 (major) events.
This module does not place orders or change a scan.
"""

from __future__ import annotations

import json
import logging
import math
import re
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse
from xml.etree import ElementTree

from core.catalyst_tiers import TIER_NAMES, classify_catalyst_tier, load_catalyst_tiers_config
from core.filing_intel.edgar_client import ALLOWED_HOSTS, DEFAULT_TIMEOUT, EdgarClient, EdgarError, RateLimiter
from core.filing_intel.settings import in_blackout

LOG = logging.getLogger(__name__)

SEC_USER_AGENT = "Sam Thoresen samthoresen1@gmail.com"
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
FDA_CALENDAR_URL = "https://www.fda.gov/advisory-committees/advisory-committee-calendar"
DEFAULT_BENCH = ["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]
FLOWSCAN_TOP_N = 20
DEFAULT_DAYS_AHEAD = 90
EIGHT_K_LOOKBACK_DAYS = 180
MAX_EIGHT_K_DOCS = 8
KEEP_TIERS = (1, 2)
PILLAR4_LABEL_FALLBACK = "Business about to inflect"
HEAVY_DILUTION_SHARES_YOY_PCT = 5.0
PILLAR4_IDS = frozenset({"pillar_4", "p4", "4", "quality_growth_business", "business_about_to_inflect"})
TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
MDY_SLASH_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b")
MONTH_NAME_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(\d{1,2}),?\s+(20\d{2})\b",
    re.IGNORECASE,
)
MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
ITEM_EVENT_TYPES = {
    "2.02": "earnings",
    "1.01": "material_agreement",
    "2.01": "acquisition",
    "5.01": "buyout",
    "8.01": "other",
    "7.01": "other",
}

SecFetcher = Callable[[str, dict[str, str]], Any]
FdaFetcher = Callable[[], Any]
IrFetcher = Callable[[str], Any]

_SEC_LIMITER = RateLimiter(rps=6.0)
_SEC_CLIENT: EdgarClient | None = None


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso_utc(moment: datetime | None = None) -> str:
    current = moment or _utcnow()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _as_date(value: date | datetime | str | None, fallback: date | None = None) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value or "").strip()
    if raw:
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            pass
    return fallback or _utcnow().date()


def _normalize_ticker(value: Any) -> str:
    ticker = str(value or "").strip().upper()
    return ticker if TICKER_RE.match(ticker) else ""


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("catalyst calendar could not read %s: %s", path, exc)
        return None


def _tickers_from_payload(payload: Any) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()

    def _add(raw: Any) -> None:
        ticker = _normalize_ticker(raw)
        if ticker and ticker not in seen:
            seen.add(ticker)
            found.append(ticker)

    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, str):
                _add(item)
            elif isinstance(item, dict):
                _add(item.get("ticker") or item.get("symbol"))
        return found
    if not isinstance(payload, dict):
        return found
    for key in ("tickers", "bench", "ready_bench", "names", "symbols"):
        rows = payload.get(key)
        if isinstance(rows, list):
            for item in rows:
                if isinstance(item, str):
                    _add(item)
                elif isinstance(item, dict):
                    _add(item.get("ticker") or item.get("symbol"))
    for key in ("rows", "ranked", "results", "top", "items", "data"):
        rows = payload.get(key)
        if isinstance(rows, list):
            for item in rows:
                if isinstance(item, str):
                    _add(item)
                elif isinstance(item, dict):
                    _add(item.get("ticker") or item.get("symbol"))
    return found


def _config_path(getter_name: str, env_key: str, default: Path) -> Path:
    try:
        from config import (
            get_capital_flow_scanner_output,
            get_catalyst_calendar_cache_path,
            get_catalyst_calendar_tickers,
            get_ready_bench_config_path,
        )

        getters = {
            "get_ready_bench_config_path": get_ready_bench_config_path,
            "get_capital_flow_scanner_output": get_capital_flow_scanner_output,
            "get_catalyst_calendar_tickers": get_catalyst_calendar_tickers,
            "get_catalyst_calendar_cache_path": get_catalyst_calendar_cache_path,
        }
        raw = str(getters[getter_name]() or "").strip()
        if raw:
            return Path(raw)
    except Exception:
        pass
    import os

    env_raw = os.environ.get(env_key, "").strip()
    if env_raw:
        return Path(env_raw)
    return default


def default_cache_path(skill_dir: Path | None = None) -> Path:
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    return _config_path(
        "get_catalyst_calendar_cache_path",
        "CATALYST_CALENDAR_CACHE_PATH",
        root / "state" / "catalyst_calendar_cache.json",
    )


def _label_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("label", "name", "title", "short_label"):
            text = str(value.get(key) or "").strip()
            if text:
                return text
    return ""


def _is_pillar4_entry(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    ident = str(entry.get("id") or entry.get("pillar_id") or entry.get("key") or "").strip().lower()
    if ident in PILLAR4_IDS:
        return True
    number = entry.get("number", entry.get("pillar", entry.get("n")))
    if number is None or isinstance(number, bool):
        return False
    try:
        return int(number) == 4
    except (TypeError, ValueError):
        return False


def _pillar4_label_from_payload(payload: Any) -> str:
    if isinstance(payload, list):
        for entry in payload:
            if _is_pillar4_entry(entry):
                label = _label_text(entry)
                if label:
                    return label
        return ""
    if not isinstance(payload, dict):
        return ""
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        for key in ("pillar_4", "p4", 4, "4"):
            label = _label_text(pillars.get(key))
            if label:
                return label
        for entry in pillars.values():
            if _is_pillar4_entry(entry):
                label = _label_text(entry)
                if label:
                    return label
    elif isinstance(pillars, list):
        nested = _pillar4_label_from_payload(pillars)
        if nested:
            return nested
    label = _label_text(payload.get("pillar_4"))
    if label:
        return label
    labels = payload.get("pillar_labels")
    if isinstance(labels, dict):
        for key in ("pillar_4", "p4", 4, "4"):
            label = _label_text(labels.get(key))
            if label:
                return label
    for key in ("items", "entries"):
        rows = payload.get(key)
        if isinstance(rows, list):
            nested = _pillar4_label_from_payload(rows)
            if nested:
                return nested
    return ""


def _pillar_labels_from_payload(payload: Any) -> dict[str, str]:
    found: dict[str, str] = {}
    if not isinstance(payload, dict):
        if isinstance(payload, list):
            for entry in payload:
                if not isinstance(entry, dict):
                    continue
                ident = str(entry.get("id") or "").strip()
                label = _label_text(entry)
                if ident and label:
                    found[ident] = label
                elif _is_pillar4_entry(entry) and label:
                    found["pillar_4"] = label
        return found
    raw_labels = payload.get("pillar_labels")
    if isinstance(raw_labels, dict):
        for key, value in raw_labels.items():
            label = _label_text(value)
            if label:
                found[str(key)] = label
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        for key, value in pillars.items():
            label = _label_text(value)
            if label:
                found[str(key)] = label
    elif isinstance(pillars, list):
        found.update(_pillar_labels_from_payload(pillars))
    p4 = _pillar4_label_from_payload(payload)
    if p4:
        found["pillar_4"] = p4
    return found


def four_pillars_config_candidates(skill_dir: Path | None = None) -> list[Path]:
    """Search order: FOUR_PILLARS_CONFIG_PATH, four_pillars.json, catalyst_tiers.json."""
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    ordered: list[Path] = []
    seen: set[str] = set()

    def _add(raw: str | Path | None) -> None:
        text = str(raw or "").strip()
        if not text:
            return
        path = Path(text)
        key = str(path)
        if key in seen:
            return
        seen.add(key)
        ordered.append(path)

    configured = ""
    try:
        from config import get_four_pillars_config_path

        configured = str(get_four_pillars_config_path(root) or "").strip()
    except Exception:
        import os

        configured = os.environ.get("FOUR_PILLARS_CONFIG_PATH", "").strip()
    if configured:
        _add(configured)
    else:
        import os

        _add(os.environ.get("FOUR_PILLARS_CONFIG_PATH", "").strip())
    _add(root / "config" / "four_pillars.json")
    tiers_path = ""
    try:
        from config import get_catalyst_tiers_config_path

        tiers_path = str(get_catalyst_tiers_config_path(root) or "").strip()
    except Exception:
        import os

        tiers_path = os.environ.get("CATALYST_TIERS_CONFIG_PATH", "").strip()
    _add(tiers_path or (root / "config" / "catalyst_tiers.json"))
    return ordered


def load_pillar_labels(skill_dir: Path | None = None) -> dict[str, str]:
    """Read pillar labels from shared config. Later files fill missing keys only."""
    labels: dict[str, str] = {}
    for path in four_pillars_config_candidates(skill_dir):
        if not path.is_file():
            continue
        payload = _read_json(path)
        extracted = _pillar_labels_from_payload(payload)
        for key, value in extracted.items():
            labels.setdefault(key, value)
        p4 = _pillar4_label_from_payload(payload)
        if p4:
            labels.setdefault("pillar_4", p4)
        if labels.get("pillar_4"):
            break
    if not labels.get("pillar_4"):
        labels["pillar_4"] = PILLAR4_LABEL_FALLBACK
    return labels


def load_pillar4_label(skill_dir: Path | None = None) -> str:
    """Config-driven Pillar 4 label. Falls back when no shared file defines it."""
    return load_pillar_labels(skill_dir).get("pillar_4") or PILLAR4_LABEL_FALLBACK


def _ensure_event_pillar4_stamps(event: dict[str, Any]) -> dict[str, Any]:
    row = dict(event)
    raw_tier = row.get("tier") if row.get("tier") is not None else row.get("catalyst_tier")
    try:
        tier = int(raw_tier) if raw_tier is not None and not isinstance(raw_tier, bool) else 0
    except (TypeError, ValueError):
        tier = 0
    if tier in KEEP_TIERS:
        row["pillar4_inflection_eligible"] = True
        row["allows_shrinking_revenue_exception"] = tier == 1
    return row


def apply_pillar4_calendar_fields(snapshot: dict[str, Any], *, skill_dir: Path | None = None) -> dict[str, Any]:
    payload = dict(snapshot)
    labels = load_pillar_labels(skill_dir)
    payload["pillar_labels"] = labels
    payload["pillar_4_label"] = labels.get("pillar_4") or PILLAR4_LABEL_FALLBACK
    payload["events"] = [
        _ensure_event_pillar4_stamps(event) if isinstance(event, dict) else event
        for event in list(payload.get("events") or [])
    ]
    return payload


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _margin_expanding(latest: float | None, prior: float | None) -> bool:
    return latest is not None and prior is not None and latest > prior


def _loss_narrowing(latest: float | None, prior: float | None) -> bool:
    if latest is None or prior is None:
        return False
    if prior >= 0:
        return False
    return latest > prior


def score_pillar4_inflection(
    fundamentals: dict[str, Any] | None = None,
    pending_events: list[dict[str, Any]] | None = None,
    *,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    """Score Pillar 4 inflection from optional financials and pending calendar events.

    Heavy dilution still fails. Shrinking revenue fails unless a Tier 1 catalyst is pending.
    """
    data = fundamentals or {}
    events = [_ensure_event_pillar4_stamps(row) for row in (pending_events or []) if isinstance(row, dict)]
    tier12 = [
        row for row in events if int(row.get("tier") or 0) in KEEP_TIERS or bool(row.get("pillar4_inflection_eligible"))
    ]
    tier1_pending = any(
        int(row.get("tier") or 0) == 1 or bool(row.get("allows_shrinking_revenue_exception")) for row in events
    )
    rev_latest = _finite_number(
        data.get("revenue_growth_latest", data.get("revenue_yoy_pct", data.get("revenue_growth")))
    )
    rev_prior = _finite_number(data.get("revenue_growth_prior", data.get("revenue_yoy_prior_pct")))
    accelerating = rev_latest is not None and rev_prior is not None and rev_latest > rev_prior
    shrinking = rev_latest is not None and rev_latest < 0
    gross_up = _margin_expanding(
        _finite_number(data.get("gross_margin_latest", data.get("gross_margin_pct"))),
        _finite_number(data.get("gross_margin_prior", data.get("gross_margin_prior_pct"))),
    )
    operating_margin_up = _margin_expanding(
        _finite_number(data.get("operating_margin_latest", data.get("operating_margin_pct"))),
        _finite_number(data.get("operating_margin_prior", data.get("operating_margin_prior_pct"))),
    )
    margins_up = gross_up or operating_margin_up
    losses_narrowing = _loss_narrowing(
        _finite_number(data.get("operating_income_latest", data.get("operating_income"))),
        _finite_number(data.get("operating_income_prior")),
    ) or _loss_narrowing(
        _finite_number(data.get("net_income_latest", data.get("net_income", data.get("ttm_eps_diluted")))),
        _finite_number(data.get("net_income_prior", data.get("eps_prior"))),
    )
    shares = _finite_number(data.get("shares_yoy_pct"))
    heavy_dilution = bool(data.get("heavy_dilution")) or (shares is not None and shares > HEAVY_DILUTION_SHARES_YOY_PCT)
    inflection = accelerating or margins_up or losses_narrowing
    fail_reasons: list[str] = []
    if heavy_dilution:
        fail_reasons.append("heavy_dilution")
    if shrinking and not tier1_pending:
        fail_reasons.append("shrinking_revenue")
    if not tier12:
        fail_reasons.append("no_tier_1_2_catalyst")
    if not inflection:
        fail_reasons.append("no_inflection_evidence")
    passed = not fail_reasons
    return {
        "pillar_4_label": load_pillar4_label(skill_dir),
        "passed": passed,
        "failed": not passed,
        "instant_pass": bool(heavy_dilution or (shrinking and not tier1_pending)),
        "fail_reasons": fail_reasons,
        "checks": {
            "accelerating_revenue_growth": accelerating,
            "margins_inflecting_up": margins_up,
            "losses_narrowing": losses_narrowing,
            "tier_1_2_catalyst_pending": bool(tier12),
            "tier_1_catalyst_pending": tier1_pending,
            "shrinking_revenue": shrinking,
            "heavy_dilution": heavy_dilution,
            "shrinking_revenue_allowed": bool(shrinking and tier1_pending),
        },
    }


def discover_universe(skill_dir: Path | None = None) -> dict[str, list[str]]:
    """Return ticker -> universe tags. Missing optional files fall back cleanly."""
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    sources: dict[str, list[str]] = {}

    def _mark(tickers: list[str], tag: str) -> None:
        for ticker in tickers:
            tags = sources.setdefault(ticker, [])
            if tag not in tags:
                tags.append(tag)

    bench_path = _config_path(
        "get_ready_bench_config_path",
        "READY_BENCH_CONFIG_PATH",
        root / "config" / "ready_bench.json",
    )
    bench = _tickers_from_payload(_read_json(bench_path)) if bench_path.is_file() else []
    _mark(bench or list(DEFAULT_BENCH), "bench")

    flow_path_raw = ""
    try:
        from config import get_capital_flow_scanner_output

        flow_path_raw = str(get_capital_flow_scanner_output() or "").strip()
    except Exception:
        import os

        flow_path_raw = os.environ.get("CAPITAL_FLOW_SCANNER_OUTPUT", "").strip()
    flow_candidates = []
    if flow_path_raw:
        flow_candidates.append(Path(flow_path_raw))
    flow_candidates.extend(
        [
            root / "capital_flow_snapshot.json",
            root / "state" / "capital_flow_snapshot.json",
            root / ".runtime" / "capital_flow_snapshot.json",
        ]
    )
    flow_tickers: list[str] = []
    for path in flow_candidates:
        if path.is_file():
            flow_tickers = _tickers_from_payload(_read_json(path))[:FLOWSCAN_TOP_N]
            if flow_tickers:
                break
    _mark(flow_tickers, "flowscan")

    scanner_raw = ""
    try:
        from config import get_catalyst_calendar_tickers

        scanner_raw = str(get_catalyst_calendar_tickers() or "").strip()
    except Exception:
        import os

        scanner_raw = os.environ.get("CATALYST_CALENDAR_TICKERS", "").strip()
    scanner = [_normalize_ticker(part) for part in scanner_raw.split(",") if _normalize_ticker(part)]
    if not scanner:
        try:
            from core.filing_intel.store import BENCH, WATCH

            scanner = [_normalize_ticker(item) for item in list(BENCH) + list(WATCH)]
            scanner = [item for item in scanner if item]
        except Exception as exc:
            LOG.warning("filing intel universe unavailable for catalyst calendar: %s", exc)
            scanner = []
    _mark(scanner, "scanner")
    return sources


def sec_request_headers() -> dict[str, str]:
    return {
        "User-Agent": SEC_USER_AGENT,
        "Accept": "application/json, text/html, application/xhtml+xml;q=0.9, */*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }


def _sec_client() -> EdgarClient:
    global _SEC_CLIENT
    if _SEC_CLIENT is None or _SEC_CLIENT.user_agent != SEC_USER_AGENT:
        _SEC_CLIENT = EdgarClient(SEC_USER_AGENT, limiter=_SEC_LIMITER)
    return _SEC_CLIENT


def default_sec_fetcher(url: str, headers: dict[str, str] | None = None) -> Any:
    """Fetch a public SEC URL. Always sends ``SEC_USER_AGENT`` and honors RateLimiter."""
    sent = dict(headers or sec_request_headers())
    if sent.get("User-Agent") != SEC_USER_AGENT:
        raise EdgarError("edgar_user_agent_mismatch", "SEC requests must send SEC_USER_AGENT")
    host = urlparse(url).hostname or ""
    if host not in ALLOWED_HOSTS:
        raise EdgarError("host_not_allowed", host)
    client = _sec_client()
    if url.endswith(".json") or "data.sec.gov" in url:
        return client.get_json(url)
    return client.get_text(url)


def default_fda_fetcher() -> Any:
    import requests

    try:
        response = requests.get(
            FDA_CALENDAR_URL,
            headers={"User-Agent": SEC_USER_AGENT, "Accept": "text/html, application/json"},
            timeout=DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        content_type = str(response.headers.get("Content-Type") or "")
        if "json" in content_type:
            return response.json()
        return response.text
    except Exception as exc:
        LOG.warning("FDA calendar fetch failed: %s", exc)
        raise


def default_ir_fetcher(ticker: str, url: str | None = None) -> Any:
    import requests

    target = str(url or "").strip()
    if not target:
        return []
    try:
        response = requests.get(
            target,
            headers={"User-Agent": SEC_USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, text/html"},
            timeout=DEFAULT_TIMEOUT,
        )
        response.raise_for_status()
        return response.text
    except Exception as exc:
        LOG.warning("IR calendar fetch failed for %s: %s", ticker, exc)
        raise


def parse_company_tickers(payload: Any) -> dict[str, str]:
    mapping: dict[str, str] = {}
    rows: list[Any]
    if isinstance(payload, dict):
        rows = list(payload.values())
    elif isinstance(payload, list):
        rows = payload
    else:
        return mapping
    for row in rows:
        if not isinstance(row, dict):
            continue
        ticker = _normalize_ticker(row.get("ticker") or row.get("Ticker"))
        cik_raw = row.get("cik_str") if row.get("cik_str") is not None else row.get("cik")
        if not ticker or cik_raw in (None, ""):
            continue
        mapping[ticker] = str(cik_raw).zfill(10)
    return mapping


def extract_dates(text: str) -> list[date]:
    found: list[date] = []
    seen: set[date] = set()

    def _add(parsed: date | None) -> None:
        if parsed is None or parsed in seen:
            return
        seen.add(parsed)
        found.append(parsed)

    blob = str(text or "")
    for match in ISO_DATE_RE.finditer(blob):
        try:
            _add(date.fromisoformat(match.group(1)))
        except ValueError:
            continue
    for match in MONTH_NAME_RE.finditer(blob):
        month = MONTHS.get(match.group(1).lower())
        if not month:
            continue
        try:
            _add(date(int(match.group(3)), month, int(match.group(2))))
        except ValueError:
            continue
    for match in MDY_SLASH_RE.finditer(blob):
        try:
            _add(date(int(match.group(3)), int(match.group(1)), int(match.group(2))))
        except ValueError:
            continue
    return found


def _future_event_date(text: str, as_of: date, filing_date: date | None = None) -> date | None:
    floor = filing_date or as_of
    upcoming = [item for item in extract_dates(text) if item >= as_of and item >= floor]
    if upcoming:
        return min(upcoming)
    return None


def _event_type_from_text(text: str, items: str = "") -> str:
    blob = f"{items} {text}".lower()
    item_tokens = {part.strip() for part in str(items or "").replace(";", ",").split(",") if part.strip()}
    if "pdufa" in blob or "fda decision" in blob or "fda approval" in blob:
        return "pdufa" if "pdufa" in blob else "fda"
    if "phase 3" in blob or "phase iii" in blob or "phase-3" in blob:
        return "phase_3"
    if "phase 2" in blob or "phase ii" in blob:
        return "phase_2"
    if any(token in blob for token in ("buyout", "tender offer", "to be acquired", "merger agreement")):
        return "buyout"
    if "acquisition" in blob or "acquired by" in blob:
        return "acquisition"
    if "guidance" in blob:
        return "guidance"
    if "earnings" in blob or "2.02" in item_tokens:
        return "earnings"
    if "customer win" in blob or "contract win" in blob:
        return "customer_win"
    if "material share of revenue" in blob or "large share of revenue" in blob:
        return "large_contract"
    if "major contract" in blob or "1.01" in item_tokens:
        return "major_contract"
    for item in item_tokens:
        mapped = ITEM_EVENT_TYPES.get(item)
        if mapped and mapped != "other":
            return mapped
    return "other"


def classify_calendar_event(
    *,
    catalyst_type: str | None = None,
    text: str | None = None,
    form_type: str | None = None,
    explicit_tier: int | str | None = None,
) -> dict[str, Any]:
    """Classify through the shared Pillar 3 tiers. Calendar keeps Tier 1-2 only."""
    load_catalyst_tiers_config()
    return classify_catalyst_tier(
        catalyst_type=catalyst_type,
        text=text,
        explicit_tier=explicit_tier,
        form_type=form_type,
    )


def pillar3_passes(classified: dict[str, Any] | None) -> bool:
    if not classified:
        return False
    return classified.get("tier") in KEEP_TIERS and bool(classified.get("pillar3_eligible"))


def _stamp_event(
    *,
    ticker: str,
    event_date: date,
    as_of: date,
    as_of_ts: str,
    source: str,
    source_url: str,
    event_type: str,
    title: str,
    universe_sources: list[str],
    classified: dict[str, Any],
) -> dict[str, Any]:
    tier = int(classified["tier"])
    return {
        "ticker": ticker,
        "event_date": event_date.isoformat(),
        "days_until": (event_date - as_of).days,
        "tier": tier,
        "tier_label": str(classified.get("tier_label") or TIER_NAMES.get(tier) or ""),
        "short_label": str(classified.get("short_label") or ""),
        "event_type": event_type,
        "title": title,
        "source": source,
        "source_url": source_url,
        "as_of": as_of_ts,
        "universe_sources": list(universe_sources),
        "catalyst_tier": tier,
        "catalyst_tier_label": str(classified.get("short_label") or classified.get("tier_label") or ""),
        "pillar3_eligible": True,
        "pillar4_inflection_eligible": True,
        "allows_shrinking_revenue_exception": tier == 1,
    }


def _consider_candidate(
    candidate: dict[str, Any],
    *,
    as_of: date,
    as_of_ts: str,
    kept: list[dict[str, Any]],
    dropped: list[int],
) -> None:
    classified = classify_calendar_event(
        catalyst_type=str(candidate.get("event_type") or "") or None,
        text=str(candidate.get("title") or candidate.get("text") or ""),
        form_type=str(candidate.get("form_type") or "") or None,
        explicit_tier=candidate.get("tier"),
    )
    if not pillar3_passes(classified):
        dropped[0] += 1
        return
    raw_date = str(candidate.get("event_date") or "").strip()
    try:
        event_date = date.fromisoformat(raw_date[:10])
    except ValueError:
        dropped[0] += 1
        return
    if event_date < as_of:
        return
    ticker = _normalize_ticker(candidate.get("ticker"))
    if not ticker:
        dropped[0] += 1
        return
    kept.append(
        _stamp_event(
            ticker=ticker,
            event_date=event_date,
            as_of=as_of,
            as_of_ts=as_of_ts,
            source=str(candidate.get("source") or ""),
            source_url=str(candidate.get("source_url") or ""),
            event_type=str(candidate.get("event_type") or "other"),
            title=str(candidate.get("title") or candidate.get("text") or ticker),
            universe_sources=list(candidate.get("universe_sources") or []),
            classified=classified,
        )
    )


def _recent_eight_k_rows(submissions: dict[str, Any], as_of: date) -> list[dict[str, Any]]:
    recent = ((submissions.get("filings") or {}).get("recent") or {}) if isinstance(submissions, dict) else {}
    forms = list(recent.get("form") or [])
    rows: list[dict[str, Any]] = []
    cutoff = as_of - timedelta(days=EIGHT_K_LOOKBACK_DAYS)
    for idx, form in enumerate(forms):
        form_name = str(form or "").upper()
        if form_name not in {"8-K", "8-K/A"}:
            continue
        filing_raw = ""
        filing_dates = recent.get("filingDate") or []
        if idx < len(filing_dates):
            filing_raw = str(filing_dates[idx] or "")
        try:
            filing_date = date.fromisoformat(filing_raw[:10])
        except ValueError:
            continue
        if filing_date < cutoff:
            continue
        accession = ""
        accessions = recent.get("accessionNumber") or []
        if idx < len(accessions):
            accession = str(accessions[idx] or "")
        items = ""
        item_rows = recent.get("items") or []
        if idx < len(item_rows):
            items = str(item_rows[idx] or "")
        description = ""
        descriptions = recent.get("primaryDocDescription") or []
        if idx < len(descriptions):
            description = str(descriptions[idx] or "")
        primary = ""
        docs = recent.get("primaryDocument") or []
        if idx < len(docs):
            primary = str(docs[idx] or "")
        rows.append(
            {
                "form": form_name,
                "filing_date": filing_date,
                "accession": accession,
                "items": items,
                "description": description,
                "primary": primary,
            }
        )
        if len(rows) >= MAX_EIGHT_K_DOCS:
            break
    return rows


def parse_edgar_candidates(
    *,
    ticker: str,
    submissions: dict[str, Any],
    cik: str,
    universe_sources: list[str],
    as_of: date,
    document_text_by_accession: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    docs = document_text_by_accession or {}
    out: list[dict[str, Any]] = []
    cik_nolead = str(cik or submissions.get("cik") or "").lstrip("0") or "0"
    for row in _recent_eight_k_rows(submissions, as_of):
        accession = str(row.get("accession") or "")
        text = " ".join(
            part
            for part in (
                str(row.get("description") or ""),
                str(row.get("items") or ""),
                docs.get(accession, ""),
            )
            if part
        )
        event_type = _event_type_from_text(text, str(row.get("items") or ""))
        event_date = _future_event_date(text, as_of, row.get("filing_date"))
        if event_date is None:
            continue
        nodash = accession.replace("-", "")
        primary = str(row.get("primary") or "")
        source_url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik_nolead}/{nodash}/{primary}"
            if accession and primary
            else f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=8-K"
        )
        title = str(row.get("description") or "").strip() or f"{ticker} {event_type.replace('_', ' ')}"
        if text and title.lower() not in text.lower()[:80]:
            title = f"{title}: {text[:160]}".strip()
        form_type = "8-K Item 2.02" if "2.02" in str(row.get("items") or "") else "8-K"
        out.append(
            {
                "ticker": ticker,
                "event_date": event_date.isoformat(),
                "event_type": event_type,
                "title": title,
                "text": text,
                "form_type": form_type,
                "source": "sec_edgar",
                "source_url": source_url,
                "universe_sources": list(universe_sources),
            }
        )
    return out


def _candidate_from_mapping(
    row: dict[str, Any], *, source: str, default_url: str, universe: dict[str, list[str]]
) -> dict[str, Any] | None:
    ticker = _normalize_ticker(row.get("ticker") or row.get("symbol"))
    if not ticker:
        return None
    event_date = str(row.get("event_date") or row.get("date") or row.get("pdufa_date") or "").strip()
    title = str(row.get("title") or row.get("event") or row.get("description") or "").strip()
    event_type = str(row.get("event_type") or row.get("catalyst_type") or _event_type_from_text(title)).strip()
    return {
        "ticker": ticker,
        "event_date": event_date,
        "event_type": event_type or "other",
        "title": title or f"{ticker} {event_type}",
        "text": title,
        "form_type": row.get("form_type"),
        "tier": row.get("tier"),
        "source": source,
        "source_url": str(row.get("source_url") or row.get("url") or default_url),
        "universe_sources": list(universe.get(ticker) or []),
    }


class _CalendarHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        text = str(data or "").strip()
        if text:
            self.chunks.append(text)


def _html_text(raw: str) -> str:
    parser = _CalendarHTMLParser()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:
        return re.sub(r"<[^>]+>", " ", raw)
    return " ".join(parser.chunks)


def parse_fda_candidates(payload: Any, universe: dict[str, list[str]], as_of: date) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        maybe = payload.get("events") or payload.get("results") or payload.get("items") or payload.get("data")
        if isinstance(maybe, list):
            payload = maybe
        else:
            payload = [payload]
    if isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict):
                candidate = _candidate_from_mapping(item, source="fda", default_url=FDA_CALENDAR_URL, universe=universe)
                if candidate:
                    rows.append(candidate)
        return rows
    text = _html_text(str(payload or ""))
    tickers = list(universe)
    for ticker in tickers:
        if ticker not in text.upper() and ticker not in text:
            # Company names are unknown; keep scanning windows around ticker mentions only.
            continue
        window_idx = text.upper().find(ticker)
        window = text[max(0, window_idx - 180) : window_idx + 220]
        event_date = _future_event_date(window, as_of)
        if event_date is None:
            continue
        event_type = _event_type_from_text(window)
        if event_type not in {"pdufa", "fda", "phase_3", "phase_2"}:
            event_type = "fda"
        rows.append(
            {
                "ticker": ticker,
                "event_date": event_date.isoformat(),
                "event_type": event_type,
                "title": window[:180].strip() or f"{ticker} FDA calendar",
                "text": window,
                "source": "fda",
                "source_url": FDA_CALENDAR_URL,
                "universe_sources": list(universe.get(ticker) or []),
            }
        )
    return rows


def _parse_rss_items(raw: str) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError:
        return items
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1].lower()
        if tag not in {"item", "entry"}:
            continue
        title = ""
        link = ""
        summary = ""
        published = ""
        for child in list(node):
            child_tag = child.tag.rsplit("}", 1)[-1].lower()
            text = (child.text or "").strip()
            if child_tag == "title":
                title = text
            elif child_tag in {"link", "id"}:
                link = text or str(child.attrib.get("href") or "")
            elif child_tag in {"description", "summary", "content"}:
                summary = text
            elif child_tag in {"pubdate", "published", "updated", "date"}:
                published = text
        items.append({"title": title, "link": link, "summary": summary, "published": published})
    return items


def parse_ir_candidates(
    ticker: str,
    payload: Any,
    universe_sources: list[str],
    as_of: date,
    source_url: str = "",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        payload = payload.get("events") or payload.get("items") or payload.get("entries") or [payload]
    if isinstance(payload, list):
        for item in payload:
            if not isinstance(item, dict):
                continue
            mapped = dict(item)
            mapped.setdefault("ticker", ticker)
            candidate = _candidate_from_mapping(
                mapped,
                source="ir",
                default_url=source_url,
                universe={ticker: universe_sources},
            )
            if candidate:
                rows.append(candidate)
        return rows
    raw = str(payload or "")
    rss_items = _parse_rss_items(raw) if raw.lstrip().startswith("<") else []
    blobs = rss_items or [{"title": _html_text(raw), "link": source_url, "summary": raw, "published": ""}]
    for item in blobs:
        text = " ".join(part for part in (item.get("title"), item.get("summary"), item.get("published")) if part)
        event_date = _future_event_date(text, as_of)
        if event_date is None:
            continue
        event_type = _event_type_from_text(text)
        rows.append(
            {
                "ticker": ticker,
                "event_date": event_date.isoformat(),
                "event_type": event_type,
                "title": str(item.get("title") or text[:160] or f"{ticker} IR calendar"),
                "text": text,
                "source": "ir",
                "source_url": str(item.get("link") or source_url),
                "universe_sources": list(universe_sources),
            }
        )
    return rows


def _empty_snapshot(as_of_ts: str, note: str = "", skill_dir: Path | None = None) -> dict[str, Any]:
    payload = {
        "events": [],
        "counts": {"total": 0, "tier_1": 0, "tier_2": 0, "bench": 0, "flowscan": 0, "scanner": 0},
        "sources": [],
        "dropped_low_tier_count": 0,
        "dropped_count": 0,
        "as_of": as_of_ts,
        "universe": {},
        "cache_hit": False,
        "note": note,
        "blackout_note": "",
    }
    return apply_pillar4_calendar_fields(payload, skill_dir=skill_dir)


def _counts_for(events: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"total": len(events), "tier_1": 0, "tier_2": 0, "bench": 0, "flowscan": 0, "scanner": 0}
    for event in events:
        if event.get("tier") == 1:
            counts["tier_1"] += 1
        elif event.get("tier") == 2:
            counts["tier_2"] += 1
        tags = event.get("universe_sources") or []
        for tag in ("bench", "flowscan", "scanner"):
            if tag in tags:
                counts[tag] += 1
    return counts


def sort_calendar_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        events,
        key=lambda row: (
            str(row.get("event_date") or "9999-99-99"),
            int(row.get("tier") or 9),
            str(row.get("ticker") or ""),
        ),
    )


def _dedupe(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for event in events:
        key = (
            str(event.get("ticker") or ""),
            str(event.get("event_date") or ""),
            str(event.get("event_type") or ""),
            str(event.get("title") or ""),
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(event)
    return out


def write_calendar_snapshot(snapshot: dict[str, Any], path: Path | None = None) -> Path:
    target = Path(path) if path is not None else default_cache_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
    return target


def load_calendar_snapshot(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path) if path is not None else default_cache_path()
    as_of_ts = _iso_utc()
    if not target.is_file():
        empty = _empty_snapshot(as_of_ts, note="No catalyst calendar snapshot cached yet.")
        empty["cache_hit"] = False
        return empty
    payload = _read_json(target)
    if not isinstance(payload, dict):
        empty = _empty_snapshot(as_of_ts, note="Catalyst calendar cache was unreadable.")
        empty["cache_hit"] = False
        return empty
    payload.setdefault("events", [])
    payload.setdefault("sources", [])
    payload.setdefault("dropped_low_tier_count", payload.get("dropped_count") or 0)
    payload.setdefault("dropped_count", payload.get("dropped_low_tier_count") or 0)
    payload.setdefault("as_of", as_of_ts)
    payload["events"] = sort_calendar_events(list(payload.get("events") or []))
    payload["counts"] = payload.get("counts") or _counts_for(payload["events"])
    payload["cache_hit"] = True
    return apply_pillar4_calendar_fields(payload)


def filter_calendar_events(
    snapshot: dict[str, Any],
    *,
    ticker: str | None = None,
    tier: int | str | None = None,
    days_ahead: int | None = None,
    universe: str | None = None,
) -> dict[str, Any]:
    events = list(snapshot.get("events") or [])
    want_ticker = _normalize_ticker(ticker) if ticker else ""
    want_tier: int | None = None
    if tier not in (None, ""):
        try:
            parsed = int(tier)
        except (TypeError, ValueError):
            parsed = 0
        want_tier = parsed if parsed in KEEP_TIERS else -1
    horizon = DEFAULT_DAYS_AHEAD if days_ahead is None else max(0, int(days_ahead))
    want_universe = str(universe or "").strip().lower()
    filtered: list[dict[str, Any]] = []
    for event in events:
        if want_ticker and str(event.get("ticker") or "").upper() != want_ticker:
            continue
        if want_tier == -1:
            continue
        if want_tier in KEEP_TIERS and int(event.get("tier") or 0) != want_tier:
            continue
        days_until = event.get("days_until")
        try:
            days_int = int(days_until)
        except (TypeError, ValueError):
            days_int = 0
        if days_int < 0 or days_int > horizon:
            continue
        if want_universe in {"bench", "flowscan", "scanner"}:
            tags = event.get("universe_sources") or []
            if want_universe not in tags:
                continue
        filtered.append(event)
    out = dict(snapshot)
    out["events"] = sort_calendar_events(filtered)
    out["counts"] = _counts_for(out["events"])
    return apply_pillar4_calendar_fields(out)


def _call_sec(fetcher: SecFetcher, url: str) -> Any:
    headers = sec_request_headers()
    if headers.get("User-Agent") != SEC_USER_AGENT:
        raise EdgarError("edgar_user_agent_mismatch")
    return fetcher(url, headers)


def refresh_calendar_snapshot(
    tickers: list[str] | None = None,
    fetchers: dict[str, Any] | None = None,
    *,
    skill_dir: Path | None = None,
    cache_path: str | Path | None = None,
    as_of: date | datetime | str | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Rebuild the calendar from injectable public fetchers. Source failures degrade."""
    root = Path(skill_dir) if skill_dir is not None else _skill_dir()
    now = _utcnow()
    as_of_date = _as_date(as_of, fallback=now.date())
    as_of_ts = _iso_utc(
        now if as_of is None else datetime.combine(as_of_date, datetime.min.time(), tzinfo=timezone.utc)
    )
    universe = discover_universe(root)
    if tickers:
        wanted = [_normalize_ticker(item) for item in tickers]
        wanted = [item for item in wanted if item]
        universe = {ticker: universe.get(ticker) or ["scanner"] for ticker in wanted}
    fetch = fetchers or {}
    sec_fetcher: SecFetcher = fetch.get("sec") or default_sec_fetcher
    fda_fetcher: FdaFetcher = fetch.get("fda") or default_fda_fetcher
    ir_fetcher: IrFetcher = fetch.get("ir") or default_ir_fetcher

    kept: list[dict[str, Any]] = []
    dropped = [0]
    sources: list[dict[str, Any]] = []

    cik_map: dict[str, str] = {}
    sec_events_before = 0
    sec_status = "ok"
    sec_error = ""
    try:
        ticker_payload = _call_sec(sec_fetcher, SEC_TICKERS_URL)
        cik_map = parse_company_tickers(ticker_payload)
        for ticker, tags in universe.items():
            cik = cik_map.get(ticker)
            if not cik:
                continue
            submissions_url = SEC_SUBMISSIONS_URL.format(cik=cik)
            submissions = _call_sec(sec_fetcher, submissions_url)
            if not isinstance(submissions, dict):
                continue
            docs: dict[str, str] = {}
            cik_nolead = cik.lstrip("0") or "0"
            for row in _recent_eight_k_rows(submissions, as_of_date):
                accession = str(row.get("accession") or "")
                primary = str(row.get("primary") or "")
                if not accession or not primary:
                    continue
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_nolead}/{accession.replace('-', '')}/{primary}"
                try:
                    raw_doc = _call_sec(sec_fetcher, doc_url)
                    docs[accession] = raw_doc if isinstance(raw_doc, str) else json.dumps(raw_doc)
                except Exception as exc:
                    LOG.warning("SEC 8-K document fetch failed for %s: %s", ticker, exc)
            candidates = parse_edgar_candidates(
                ticker=ticker,
                submissions=submissions,
                cik=cik,
                universe_sources=tags,
                as_of=as_of_date,
                document_text_by_accession=docs,
            )
            before = len(kept)
            for candidate in candidates:
                _consider_candidate(candidate, as_of=as_of_date, as_of_ts=as_of_ts, kept=kept, dropped=dropped)
            sec_events_before += len(kept) - before
    except Exception as exc:
        sec_status = "error"
        sec_error = str(exc)
        LOG.warning("SEC catalyst calendar source failed: %s", exc)
    sources.append(
        {
            "source": "sec_edgar",
            "source_url": SEC_SUBMISSIONS_URL,
            "as_of": as_of_ts,
            "status": sec_status,
            "event_count": sec_events_before,
            "error": sec_error,
        }
    )

    fda_count = 0
    fda_status = "ok"
    fda_error = ""
    try:
        fda_payload = fda_fetcher()
        before = len(kept)
        for candidate in parse_fda_candidates(fda_payload, universe, as_of_date):
            if candidate.get("ticker") not in universe:
                continue
            _consider_candidate(candidate, as_of=as_of_date, as_of_ts=as_of_ts, kept=kept, dropped=dropped)
        fda_count = len(kept) - before
    except Exception as exc:
        fda_status = "error"
        fda_error = str(exc)
        LOG.warning("FDA catalyst calendar source failed: %s", exc)
    sources.append(
        {
            "source": "fda",
            "source_url": FDA_CALENDAR_URL,
            "as_of": as_of_ts,
            "status": fda_status,
            "event_count": fda_count,
            "error": fda_error,
        }
    )

    ir_count = 0
    ir_status = "ok"
    ir_error = ""
    try:
        before = len(kept)
        for ticker, tags in universe.items():
            try:
                ir_payload = ir_fetcher(ticker)
            except Exception as exc:
                LOG.warning("IR calendar fetch failed for %s: %s", ticker, exc)
                ir_status = "degraded"
                ir_error = str(exc)
                continue
            for candidate in parse_ir_candidates(ticker, ir_payload, tags, as_of_date):
                _consider_candidate(candidate, as_of=as_of_date, as_of_ts=as_of_ts, kept=kept, dropped=dropped)
        ir_count = len(kept) - before
        if ir_status == "ok" and ir_count == 0 and ir_error:
            ir_status = "degraded"
    except Exception as exc:
        ir_status = "error"
        ir_error = str(exc)
        LOG.warning("IR catalyst calendar source failed: %s", exc)
    sources.append(
        {
            "source": "ir",
            "source_url": "",
            "as_of": as_of_ts,
            "status": ir_status,
            "event_count": ir_count,
            "error": ir_error,
        }
    )

    events = sort_calendar_events(_dedupe(kept))
    snapshot = {
        "events": events,
        "counts": _counts_for(events),
        "sources": sources,
        "dropped_low_tier_count": dropped[0],
        "dropped_count": dropped[0],
        "as_of": as_of_ts,
        "universe": universe,
        "cache_hit": False,
        "note": "",
        "blackout_note": "",
        "read_only": True,
        "spend_usd": 0,
    }
    snapshot = apply_pillar4_calendar_fields(snapshot, skill_dir=root)
    if persist:
        write_calendar_snapshot(snapshot, Path(cache_path) if cache_path is not None else default_cache_path(root))
    return snapshot


def close_blackout_active(now_ct: datetime | None = None) -> bool:
    return bool(in_blackout(now_ct))
