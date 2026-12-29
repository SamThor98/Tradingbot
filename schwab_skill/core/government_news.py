"""Read-only government-news headlines tagged to sector ETFs.

This is a display feed. It does not place orders, size positions, or change
Stage 2. Sector Stage 2 status is ``stage_analysis.is_stage_2`` on daily bars.

Live headlines use Finnhub ``/news?category=general`` when ``FINNHUB_API_KEY``
is already configured for the research dossier. No new paid service and no
new secret are added. Without that key, or when the live call fails, the
panel shows ``data/government_news_fixtures.json``.

``GOVERNMENT_NEWS_PROVIDER`` may be ``auto`` (default), ``finnhub``, or
``fixture``. Process env wins. The subject map is
``data/government_news_subjects.json`` and is meant to be edited.

Sector ETF symbols prefer ``config/themes.json`` (or ``.yaml`` / ``.yml``)
when that catalog is on disk and a theme id matches. Until then the subject
file's own ETF is the default.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Protocol

LOG = logging.getLogger(__name__)

SUBJECTS_NAME = "government_news_subjects.json"
FIXTURES_NAME = "government_news_fixtures.json"
MAX_TAGGED = 15
MIN_STAGE2_BARS = 200
_HISTORY_TTL_SEC = 15 * 60
_HISTORY_CACHE: dict[str, tuple[float, Any]] = {}

# TODO: once config/themes.* lands on main, it is the ETF source for a
# matching theme id. These paths are read-only lookups. This module does
# not create that file.
_THEME_RELATIVE = (
    ("config", "themes.json"),
    ("config", "themes.yaml"),
    ("config", "themes.yml"),
    ("data", "themes.json"),
    ("data", "themes.yaml"),
    ("data", "themes.yml"),
)

_FINNHUB_DETAIL = (
    "Live headlines from Finnhub general news (category=general), using the "
    "FINNHUB_API_KEY this app already uses for research. No new key was added."
)
_FIXTURE_DETAIL = (
    "Showing the checked-in fixture headlines. Live general news uses Finnhub "
    "category=general when FINNHUB_API_KEY is already set."
)
_NEEDS_KEY = (
    "FINNHUB_API_KEY (already read by the research dossier) is required for live "
    "Finnhub general headlines. No new paid service was added. "
    "GOVERNMENT_NEWS_PROVIDER=fixture keeps this fixture list."
)


class HeadlineProvider(Protocol):
    name: str
    detail: str

    def fetch(self) -> list[dict[str, Any]]:
        """Recent headlines. Each row has headline, summary, url, outlet, published_at, id."""


def _redact(text: str, secret: str = "") -> str:
    cleaned = str(text or "")
    if secret:
        cleaned = cleaned.replace(secret, "[redacted]")
    return re.sub(r"(token=)[^&\s]+", r"\1[redacted]", cleaned, flags=re.IGNORECASE)


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    body = re.escape(keyword.strip().lower())
    return re.compile(rf"\b{body}s?\b", re.IGNORECASE)


def keyword_hits(text: str, keywords: list[str]) -> list[str]:
    """Keywords that appear in ``text``. Matching is case-insensitive with word boundaries."""
    haystack = text or ""
    found: list[str] = []
    for keyword in keywords:
        token = str(keyword or "").strip()
        if not token:
            continue
        if _keyword_pattern(token).search(haystack):
            found.append(token)
    return found


def _slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower())
    return text.strip("_")


def subjects_path(skill_dir: Path) -> Path:
    return Path(skill_dir) / "data" / SUBJECTS_NAME


def fixtures_path(skill_dir: Path) -> Path:
    return Path(skill_dir) / "data" / FIXTURES_NAME


def load_subjects(skill_dir: Path) -> dict[str, Any]:
    path = subjects_path(skill_dir)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("subjects"), list):
        raise ValueError(f"subject map at {path} needs a subjects list")
    return raw


class FixtureHeadlineProvider:
    name = "fixture"
    detail = _FIXTURE_DETAIL

    def __init__(self, skill_dir: Path | None = None, rows: list[dict[str, Any]] | None = None) -> None:
        self._skill_dir = skill_dir
        self._rows = rows

    def fetch(self) -> list[dict[str, Any]]:
        if self._rows is not None:
            return [dict(row) for row in self._rows]
        path = fixtures_path(self._skill_dir or Path(__file__).resolve().parent.parent)
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload.get("headlines") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            return []
        return [dict(row) for row in rows if isinstance(row, dict)]


class FinnhubGeneralNewsProvider:
    """Finnhub market-wide headlines. Uses the existing API key only."""

    name = "finnhub"
    detail = _FINNHUB_DETAIL

    def __init__(self, api_key: str, skill_dir: Path | None = None, timeout_sec: float | None = None) -> None:
        self._api_key = api_key.strip()
        self._skill_dir = skill_dir
        self._timeout = timeout_sec

    def fetch(self) -> list[dict[str, Any]]:
        if not self._api_key:
            raise RuntimeError("FINNHUB_API_KEY is empty")
        import requests

        from config import get_finnhub_timeout_sec

        timeout = self._timeout if self._timeout is not None else get_finnhub_timeout_sec(self._skill_dir)
        try:
            response = requests.get(
                "https://finnhub.io/api/v1/news",
                params={"category": "general", "token": self._api_key},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            raise RuntimeError(_redact(str(exc), self._api_key)) from None
        if not isinstance(payload, list):
            raise RuntimeError("Finnhub general news did not return a list")
        rows: list[dict[str, Any]] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            headline = str(item.get("headline") or "").strip()
            if not headline:
                continue
            published = _unix_to_iso(item.get("datetime"))
            rows.append(
                {
                    "id": str(item.get("id") or ""),
                    "headline": headline,
                    "summary": str(item.get("summary") or "").strip(),
                    "url": str(item.get("url") or "").strip(),
                    "outlet": str(item.get("source") or "").strip(),
                    "published_at": published,
                }
            )
        return rows


def _unix_to_iso(value: Any) -> str:
    try:
        stamp = int(value)
    except (TypeError, ValueError):
        return ""
    if stamp <= 0:
        return ""
    return datetime.fromtimestamp(stamp, tz=timezone.utc).isoformat()


def _provider_choice() -> str:
    raw = os.environ.get("GOVERNMENT_NEWS_PROVIDER", "auto").strip().lower() or "auto"
    if raw not in {"auto", "fixture", "finnhub"}:
        return "auto"
    return raw


def resolve_headlines(
    skill_dir: Path,
    provider: HeadlineProvider | None = None,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Pick a provider. A caller-supplied provider is used as-is."""
    if provider is not None:
        return provider.fetch(), {
            "source": str(getattr(provider, "name", "injected") or "injected"),
            "source_detail": str(getattr(provider, "detail", "Caller-supplied headlines.")),
            "needs": "",
            "live_error": "",
        }
    choice = _provider_choice()
    if choice == "fixture":
        return FixtureHeadlineProvider(skill_dir).fetch(), {
            "source": "fixture",
            "source_detail": _FIXTURE_DETAIL,
            "needs": _NEEDS_KEY,
            "live_error": "",
        }
    key = ""
    try:
        from config import get_finnhub_api_key

        key = get_finnhub_api_key(skill_dir)
    except Exception as exc:
        LOG.warning("Finnhub key lookup failed: %s", _redact(str(exc)))
    if key:
        try:
            rows = FinnhubGeneralNewsProvider(key, skill_dir=skill_dir).fetch()
            return rows, {
                "source": "finnhub",
                "source_detail": _FINNHUB_DETAIL,
                "needs": "",
                "live_error": "",
            }
        except Exception as exc:
            message = _redact(str(exc), key)
            LOG.warning("Finnhub general news failed: %s", message)
            detail = f"{_FIXTURE_DETAIL} Live fetch failed: {message}"
            return FixtureHeadlineProvider(skill_dir).fetch(), {
                "source": "fixture",
                "source_detail": detail,
                "needs": _NEEDS_KEY,
                "live_error": message,
            }
    detail = _FIXTURE_DETAIL
    if choice == "finnhub":
        detail = f"{_FIXTURE_DETAIL} GOVERNMENT_NEWS_PROVIDER=finnhub but FINNHUB_API_KEY is empty."
    return FixtureHeadlineProvider(skill_dir).fetch(), {
        "source": "fixture",
        "source_detail": detail,
        "needs": _NEEDS_KEY,
        "live_error": "",
    }


def _load_theme_document(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            f"{path.name} is YAML and PyYAML is not installed, so sector ETFs stay on the local default."
        ) from exc
    loaded = yaml.safe_load(text)
    return loaded


def _symbols_from_node(node: Any) -> list[str]:
    if isinstance(node, dict):
        raw = node.get("reference_etfs")
        if not raw:
            raw = node.get("etfs")
        if not raw:
            raw = node.get("etf")
        if not raw:
            raw = node.get("tickers")
        if not raw:
            raw = node.get("symbols")
        if not raw:
            raw = node.get("members")
    else:
        raw = node
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    symbols: list[str] = []
    for item in raw:
        if isinstance(item, dict):
            symbol = item.get("etf") or item.get("ticker") or item.get("symbol")
        else:
            symbol = item
        text = str(symbol or "").strip().upper()
        if text and text not in symbols:
            symbols.append(text)
    return symbols


def _index_theme_document(document: Any) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}

    def _add(key: Any, node: Any) -> None:
        slug = _slug(str(key or ""))
        symbols = _symbols_from_node(node)
        if isinstance(node, dict):
            for extra in (node.get("id"), node.get("name"), node.get("theme"), node.get("label")):
                extra_slug = _slug(str(extra or ""))
                if extra_slug and symbols:
                    index.setdefault(extra_slug, symbols)
        if slug and symbols:
            index.setdefault(slug, symbols)

    if isinstance(document, list):
        for node in document:
            if isinstance(node, dict):
                _add(node.get("id") or node.get("name") or node.get("theme") or node.get("label"), node)
        return index
    if not isinstance(document, dict):
        return index
    themes = document.get("themes")
    if isinstance(themes, list):
        for node in themes:
            if isinstance(node, dict):
                _add(node.get("id") or node.get("name") or node.get("theme") or node.get("label"), node)
        return index
    if isinstance(themes, dict):
        for key, node in themes.items():
            _add(key, node)
        return index
    for key, node in document.items():
        if key in {"version", "note", "updated"}:
            continue
        _add(key, node)
    return index


def load_theme_etfs(skill_dir: Path) -> tuple[dict[str, list[str]], str, str]:
    """Return (id -> symbols, relative path or '', note).

    TODO: prefer the parallel themes catalog when it is on main. Missing
    files keep the subject-map defaults.
    """
    root = Path(skill_dir)
    candidates = [root.joinpath(*parts) for parts in _THEME_RELATIVE]
    parent = root.parent
    if parent != root:
        candidates.extend(parent.joinpath(*parts) for parts in _THEME_RELATIVE[:3])
    found: Path | None = None
    for path in candidates:
        if path.is_file():
            found = path
            break
    if found is None:
        return (
            {},
            "",
            (
                "TODO: config/themes.* is not on main yet. Sector ETFs are the local "
                "defaults in data/government_news_subjects.json."
            ),
        )
    try:
        relative = str(found.relative_to(root)) if str(found).startswith(str(root)) else str(found)
    except ValueError:
        relative = str(found)
    relative = relative.replace("\\", "/")
    try:
        document = _load_theme_document(found)
        index = _index_theme_document(document)
    except Exception as exc:
        return (
            {},
            relative,
            (
                f"Themes file {relative} could not be read ({exc}). "
                "Sector ETFs stayed on the local subject-map defaults."
            ),
        )
    if not index:
        return (
            {},
            relative,
            (f"Themes file {relative} had no theme ETF lists. Sector ETFs stayed on the local subject-map defaults."),
        )
    return (
        index,
        relative,
        (
            f"Sector ETFs were read from {relative} when a theme id matched. "
            "Unmatched sectors still use the local subject map."
        ),
    )


def _stage2_status(frame: Any, skill_dir: Path) -> dict[str, Any]:
    try:
        count = 0 if frame is None else int(len(frame))
    except TypeError:
        count = 0
    if count < MIN_STAGE2_BARS:
        return {
            "stage2": None,
            "bars": count,
            "error": f"only {count} daily bars; Stage 2 needs the 200-day average",
        }
    from stage_analysis import is_stage_2

    try:
        flag = bool(is_stage_2(frame, skill_dir=skill_dir))
    except Exception as exc:
        return {"stage2": None, "bars": count, "error": str(exc)}
    return {"stage2": flag, "bars": count, "error": None}


def _default_history(symbol: str, skill_dir: Path) -> Any:
    now = time.monotonic()
    cached = _HISTORY_CACHE.get(symbol)
    if cached is not None and now - cached[0] < _HISTORY_TTL_SEC:
        frame = cached[1]
        if isinstance(frame, Exception):
            raise frame
        return frame
    try:
        from market_data import get_daily_history

        frame = get_daily_history(symbol, days=420, skill_dir=skill_dir)
    except Exception as exc:
        _HISTORY_CACHE[symbol] = (now, exc)
        raise
    _HISTORY_CACHE[symbol] = (now, frame)
    return frame


def _sector_rows(
    sectors: list[dict[str, Any]],
    theme_index: dict[str, list[str]],
    stage2_by_symbol: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for sector in sectors:
        if not isinstance(sector, dict):
            continue
        sector_id = str(sector.get("id") or "")
        label = str(sector.get("label") or sector_id)
        default_etf = str(sector.get("etf") or "").strip().upper()
        keys = [sector_id, label]
        extra = sector.get("theme_id")
        if extra is None:
            extra = sector.get("theme_ids")
        if isinstance(extra, str):
            keys.append(extra)
        elif isinstance(extra, list):
            keys.extend(str(item) for item in extra)
        themed: list[str] = []
        for key in keys:
            for symbol in theme_index.get(_slug(str(key))) or []:
                if symbol not in themed:
                    themed.append(symbol)
        symbols = themed or ([default_etf] if default_etf else [])
        source = "themes" if themed else "default"
        for symbol in symbols:
            key = f"{sector_id}:{symbol}"
            if not symbol or key in seen:
                continue
            seen.add(key)
            status = stage2_by_symbol.get(symbol) or {
                "stage2": None,
                "bars": 0,
                "error": "stage 2 was not evaluated",
            }
            rows.append(
                {
                    "id": sector_id,
                    "label": label,
                    "etf": symbol,
                    "etf_source": source,
                    "stage2": status.get("stage2"),
                    "bars": status.get("bars"),
                    "stage2_error": status.get("error"),
                }
            )
    return rows


def tag_headlines(
    headlines: list[dict[str, Any]],
    subjects: list[dict[str, Any]],
    theme_index: dict[str, list[str]],
    stage2_by_symbol: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep headlines that match at least one subject keyword list."""
    tagged: list[dict[str, Any]] = []
    for row in headlines:
        if not isinstance(row, dict):
            continue
        headline = str(row.get("headline") or "").strip()
        if not headline:
            continue
        summary = str(row.get("summary") or "").strip()
        blob = f"{headline}\n{summary}"
        matched_subjects: list[dict[str, Any]] = []
        sectors: list[dict[str, Any]] = []
        for subject in subjects:
            if not isinstance(subject, dict):
                continue
            keywords = [str(item) for item in (subject.get("keywords") or [])]
            hits = keyword_hits(blob, keywords)
            if not hits:
                continue
            subject_sectors = subject.get("sectors") if isinstance(subject.get("sectors"), list) else []
            subject_id = str(subject.get("id") or "")
            sector_rows = _sector_rows(subject_sectors, theme_index, stage2_by_symbol)
            matched_subjects.append(
                {
                    "id": subject_id,
                    "label": str(subject.get("label") or subject_id),
                    "matched_keywords": hits,
                }
            )
            for sector in sector_rows:
                marker = f"{sector['id']}:{sector['etf']}"
                if marker not in {f"{item['id']}:{item['etf']}" for item in sectors}:
                    sectors.append(sector)
        if not matched_subjects:
            continue
        tagged.append(
            {
                "id": str(row.get("id") or ""),
                "headline": headline,
                "summary": summary,
                "url": str(row.get("url") or ""),
                "outlet": str(row.get("outlet") or ""),
                "published_at": str(row.get("published_at") or ""),
                "subjects": matched_subjects,
                "sectors": sectors,
            }
        )
    tagged.sort(key=lambda item: item.get("published_at") or "", reverse=True)
    return tagged[:MAX_TAGGED]


def _symbols_for_stage2(
    subjects: list[dict[str, Any]],
    theme_index: dict[str, list[str]],
) -> list[str]:
    symbols: list[str] = []
    for subject in subjects:
        if not isinstance(subject, dict):
            continue
        sectors = subject.get("sectors") if isinstance(subject.get("sectors"), list) else []
        for sector in _sector_rows(sectors, theme_index, {}):
            symbol = str(sector.get("etf") or "")
            if symbol and symbol not in symbols:
                symbols.append(symbol)
    return symbols


def build_government_news(
    skill_dir: Path | str,
    *,
    provider: HeadlineProvider | None = None,
    history_loader: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Tagged headlines plus each affected sector ETF's Stage 2 flag."""
    root = Path(skill_dir)
    catalog = load_subjects(root)
    subjects = [row for row in catalog.get("subjects") or [] if isinstance(row, dict)]
    headlines, source_meta = resolve_headlines(root, provider)
    theme_index, theme_path, theme_note = load_theme_etfs(root)
    loader = history_loader or (lambda symbol: _default_history(symbol, root))
    stage2_by_symbol: dict[str, dict[str, Any]] = {}
    for symbol in _symbols_for_stage2(subjects, theme_index):
        try:
            frame = loader(symbol)
        except Exception as exc:
            stage2_by_symbol[symbol] = {"stage2": None, "bars": 0, "error": str(exc)}
            continue
        stage2_by_symbol[symbol] = _stage2_status(frame, root)
    items = tag_headlines(headlines, subjects, theme_index, stage2_by_symbol)
    errors = sorted(
        {f"{symbol}: {status.get('error')}" for symbol, status in stage2_by_symbol.items() if status.get("error")}
    )
    # Only surface errors for symbols that actually appear on tagged rows.
    shown = {sector["etf"] for item in items for sector in item["sectors"]}
    shown_errors = [line for line in errors if line.split(":", 1)[0] in shown]
    return {
        "tagging": "keyword",
        "disclaimer": str(
            catalog.get("disclaimer")
            or "Tags are keyword matches. They are not a model judgment of which sectors will move."
        ),
        "source": source_meta["source"],
        "source_detail": source_meta["source_detail"],
        "needs": source_meta["needs"],
        "live_error": source_meta["live_error"],
        "themes_file": theme_path or None,
        "themes_note": theme_note,
        "data_quality": "degraded" if shown_errors else "ok",
        "stage2_errors": shown_errors,
        "items": items,
    }
