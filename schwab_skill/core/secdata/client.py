"""Polite SEC EDGAR HTTP helpers for the research data streams."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import requests

from core.filing_intel.edgar_client import ALLOWED_HOSTS, EdgarClient, EdgarError, RateLimiter

from .settings import cache_dir, edgar_rps, safe_cache_path, user_agent

JsonFetcher = Callable[[str], dict[str, Any]]
TextFetcher = Callable[[str], str]
BytesFetcher = Callable[[str], bytes]

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn}/index.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn}/{name}"
FORM13F_LIST_URL = "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets"

_CLIENT: EdgarClient | None = None
_LIMITER: RateLimiter | None = None


def shared_client(skill_dir: Path | None = None) -> EdgarClient:
    global _CLIENT, _LIMITER
    if _CLIENT is None:
        _LIMITER = RateLimiter(rps=edgar_rps(skill_dir))
        _CLIENT = EdgarClient(user_agent(skill_dir), rps=edgar_rps(skill_dir), limiter=_LIMITER)
    return _CLIENT


def reset_client() -> None:
    global _CLIENT, _LIMITER
    _CLIENT = None
    _LIMITER = None


def get_json(url: str, *, client: EdgarClient | None = None, fetcher: JsonFetcher | None = None) -> dict[str, Any]:
    if fetcher is not None:
        return fetcher(url)
    return (client or shared_client()).get_json(url)


def get_text(url: str, *, client: EdgarClient | None = None, fetcher: TextFetcher | None = None) -> str:
    if fetcher is not None:
        return fetcher(url)
    return (client or shared_client()).get_text(url)


def download_bytes(
    url: str,
    dest: Path,
    *,
    client: EdgarClient | None = None,
    fetcher: BytesFetcher | None = None,
    max_bytes: int = 150_000_000,
    skill_dir: Path | None = None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if fetcher is not None:
        data = fetcher(url)
    else:
        data = _download_large(url, skill_dir=skill_dir, max_bytes=max_bytes, client=client)
    if len(data) > max_bytes:
        raise EdgarError("response_too_large")
    dest.write_bytes(data)
    return dest


def _allowed_https(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise EdgarError("host_not_allowed", parsed.hostname or "")
    return url


def _download_large(
    url: str,
    *,
    skill_dir: Path | None = None,
    max_bytes: int,
    client: EdgarClient | None = None,
) -> bytes:
    current = _allowed_https(url)
    edgar = client or shared_client(skill_dir)
    headers = {
        "User-Agent": user_agent(skill_dir),
        "Accept-Encoding": "gzip, deflate",
    }
    for _hop in range(5):
        edgar.limiter.wait()
        try:
            response = requests.get(current, headers=headers, timeout=120, allow_redirects=False, stream=True)
        except requests.RequestException as exc:
            raise EdgarError("fetch_failed", str(exc)) from exc
        try:
            if (
                response.is_redirect
                or response.is_permanent_redirect
                or response.status_code in {301, 302, 303, 307, 308}
            ):
                location = str(response.headers.get("Location") or "").strip()
                if not location:
                    raise EdgarError("http_error", f"HTTP {response.status_code}")
                next_url = location if location.startswith("https://") else f"https://www.sec.gov{location}"
                current = _allowed_https(next_url)
                continue
            if response.status_code == 403:
                raise EdgarError("forbidden", "HTTP 403")
            if response.status_code == 404:
                raise EdgarError("not_found", "HTTP 404")
            if response.status_code >= 400:
                raise EdgarError("http_error", f"HTTP {response.status_code}")
            chunks: list[bytes] = []
            total = 0
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise EdgarError("response_too_large")
                chunks.append(chunk)
            return b"".join(chunks)
        finally:
            response.close()
    raise EdgarError("fetch_failed", "too many redirects")


def submissions_cache_path(cik: str, skill_dir: Path | None = None) -> Path:
    return safe_cache_path(cache_dir(skill_dir), "submissions", f"CIK{str(cik).zfill(10)}.json")


def facts_cache_path(cik: str, skill_dir: Path | None = None) -> Path:
    return safe_cache_path(cache_dir(skill_dir), "facts", f"CIK{str(cik).zfill(10)}.json")
