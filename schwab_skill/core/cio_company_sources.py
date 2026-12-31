"""Local SEC sources for the CIO company-evidence views.

Two kinds of company are covered:

* reviewed companies, whose SEC submissions and companyfacts files are pinned
  here by SHA-256 and size at ``REVIEWED_CUTOFF``;
* Filing Intelligence companies, whose cached files are refreshed nightly, so
  they are identity-checked and their observed SHA-256 is reported instead.

Paths come from environment variables with repo-relative defaults. Nothing here
reads .env, uses the network, or writes. Every failure raises
``EvidenceUnavailable`` with a short reason code that is safe to show.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.cio_evidence_paths import CIO_EVIDENCE_DIR, SKILL_DIR, companyfacts_zip, evidence_dir

LOG = logging.getLogger(__name__)

NEW_YORK = ZoneInfo("America/New_York")
REVIEWED_CUTOFF = "2026-12-29"
SUBMISSIONS_DIR_ENV = "TRADINGBOT_CIO_SEC_SUBMISSIONS_DIR"
FILING_INTEL_DIR_ENV = "TRADINGBOT_CIO_FILING_INTEL_DIR"
MAX_SUBMISSIONS_BYTES = 8_000_000
MAX_FACTS_BYTES = 25_000_000
EDGAR_CLOSE_HOUR = 22  # EDGAR accepts filings until 10 PM New York time

KIND_PINNED = "reviewed_pin"
KIND_FILING_INTEL = "filing_intel_cache"


class EvidenceUnavailable(Exception):
    """A required source is missing or failed verification."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class FilePin:
    sha256: str
    size: int


@dataclass(frozen=True)
class Company:
    ticker: str
    cik: str
    name: str
    group: str
    submissions: FilePin | None = None
    facts: FilePin | None = None
    # Set only where a reviewer matched the tag to the income-statement total.
    revenue_concept: str | None = None

    @property
    def pinned(self) -> bool:
        return self.submissions is not None and self.facts is not None

    @property
    def member(self) -> str:
        return f"CIK{self.cik}.json"


@dataclass(frozen=True)
class SourceFile:
    payload: dict[str, Any]
    sha256: str
    kind: str
    through: str  # last New York date whose filings this file covers in full


def _reviewed(
    ticker: str,
    cik: str,
    name: str,
    group: str,
    submissions: tuple[str, int],
    facts: tuple[str, int],
    revenue_concept: str | None = None,
) -> Company:
    return Company(ticker, cik, name, group, FilePin(*submissions), FilePin(*facts), revenue_concept)


_COMPANIES: tuple[Company, ...] = (
    _reviewed(
        "MSFT",
        "0000789019",
        "Microsoft",
        "candidate",
        ("79ffac766dceefdf0106ec4152e1b7d401cb804c791cf99c05abe3f59dbf1ff4", 186996),
        ("8c1903c041f5c27e86ed15f37debb1f41882b7904bba129ef9edc76478b1e8ea", 4938072),
    ),
    _reviewed(
        "CAT",
        "0000018230",
        "Caterpillar",
        "candidate",
        ("5f259c8148a54fdefeda3847a5c59f5c28c73a201180127d0579cc70e1ea6822", 167163),
        ("0fe50d57bf90ee91f2997ca309353b4b86c2adc192ba9c469623ea7c2f52cfb7", 5937122),
    ),
    _reviewed(
        "AMZN",
        "0001018724",
        "Amazon",
        "candidate",
        ("718793cf61a484505c028d5d5fa3e0ae623a76f8e30f3b1a095fe36d00119d7b", 159820),
        ("acddb7c0a6973a1fd08372de3b292298a34eae7f42a7eedc4bdebd3ac659c8fd", 4554378),
    ),
    _reviewed(
        "AVGO",
        "0001730168",
        "Broadcom",
        "candidate",
        ("1543a9f1133cfb0586a20a44a8e08c51d3bff860c37188c86b4b9bb94ff753d7", 161304),
        ("41cb318ed73daae2eff67e236942c4eaeb39eb8971baa6a3416e8da627967011", 2436735),
    ),
    _reviewed(
        "AMD",
        "0000002488",
        "AMD",
        "candidate",
        ("52cdbe2a661456d66d72c69bee5104e7ca19bf1317044cf8924f715686827874", 162078),
        ("dcde3491321ccee802ee64ede0c7253ea4f7e4708709122b685ba2a1d7488be8", 3733700),
    ),
    _reviewed(
        "META",
        "0001326801",
        "Meta Platforms",
        "candidate",
        ("7f68af56c34b2643fc905cfce4e61518d4a083c9c883237cc8ef1b8497f73131", 596078),
        ("f8e539cea9d363752df2f9bb33078c19ae897ff7f34d49fe4d9a732d032b94f7", 2810958),
    ),
    _reviewed(
        "GOOGL",
        "0001652044",
        "Alphabet",
        "candidate",
        ("12ceceabada5b9f4c0776ddedc9bacbc8d773f7711f7f7e1d8630877cd0f295e", 390494),
        ("e4b7685f57b8d6fc9be74c23dc891dfd81de5716d0551338914385fa11bf43a6", 3251685),
    ),
    _reviewed(
        "WMT",
        "0000104169",
        "Walmart",
        "candidate",
        ("bd26f0f2663da0582ab51ff084d80862b5328add2e1b9dd3bf9f770f65c42809", 625791),
        ("05aff527f9a1343daa31292b3747885b9dc4dade59223c65e2e142698f9fe93b", 3818425),
        revenue_concept="Revenues",
    ),
    _reviewed(
        "AAPL",
        "0000320193",
        "Apple",
        "reference",
        ("221a81c10669d7a810d5ced67d05a99b87751a0ea497564b2c52ac51786ee0b6", 163474),
        ("f085735b4d08fb116ade18d24247ffabe11df8eb52eae6556b165831f15ef1ad", 3859564),
    ),
    _reviewed(
        "NVDA",
        "0001045810",
        "NVIDIA",
        "reference",
        ("eb8fee5ad3a03994d7bab7b41140ed84d7a3db7ba2887be2b3d6363b7dccde71", 159647),
        ("7988499a02062e73c52c5e49154dcd9c69f82a1d0809af3b5432f087e701de66", 4146627),
    ),
    _reviewed(
        "CVX",
        "0000093410",
        "Chevron",
        "reference",
        ("de3241d46a1f7a8b61024bd5da4a9713866c15e4e6b00bb17de6ffaa78362f76", 158359),
        ("43eaec6a9fa044700a81b6c2283acf92d0e29e710c1c33150429ef5e68e70336", 4868252),
    ),
    _reviewed(
        "AMAT",
        "0000006951",
        "Applied Materials",
        "semicap",
        ("8828b860e4acf403ff26f24ed3b36b811c0cc141c00b96aecbf990842bac4cb2", 159789),
        ("7113a5f5e94e1c64fc1e6ce049e0f938af9a6d324bd38b696d460c8ab678eacf", 4637385),
    ),
    _reviewed(
        "LRCX",
        "0000707549",
        "Lam Research",
        "semicap",
        ("98940affa0f846e923ced8dda46cd2a3cebfb0115c636ceecf4cc603d5819acf", 165015),
        ("46289dd93caeb9cf61ad8a0884f51999549c8179f17ad7b0ef9bdadfe9aff626", 4110780),
    ),
    _reviewed(
        "KLAC",
        "0000319201",
        "KLA",
        "semicap",
        ("3eb76cfb6d67ca130730955560ed1710edb7a8a18e30a046c2b0a8d0d361a45f", 159118),
        ("8ea6c6f7736584ef70736dfcaea371bcad8d442708a590ad93332f13cff9125f", 4956605),
    ),
    _reviewed(
        "ACMR",
        "0001680062",
        "ACM Research",
        "semicap",
        ("b1002c2bf4c398d64a01ff64071ad6bd28968a31c49cff4eaf10608f8083e3f9", 100720),
        ("a8c14bb57c99cb5ee290961b9659da3e52e65d2b3c6107105a08636244ddddf1", 2098361),
    ),
    _reviewed(
        "AEHR",
        "0001040470",
        "Aehr Test Systems",
        "semicap",
        ("a99cad9ac1d51feb1e78c5090af51e8cfadac8cfc858bc2328e91bc32085498a", 160340),
        ("2db889c59130bf07549930fcf6f0f38e3dc16ef4387c6f4668490c0c3de4fdf7", 2724607),
    ),
    Company("NTCT", "0001078075", "NetScout Systems", "filing_intel"),
    Company("KLIC", "0000056978", "Kulicke & Soffa", "filing_intel"),
    Company("PLAB", "0000810136", "Photronics", "filing_intel"),
    Company("STAA", "0000718937", "STAAR Surgical", "filing_intel"),
    Company("PEGA", "0001013857", "Pegasystems", "filing_intel"),
    Company("USLM", "0000082020", "United States Lime & Minerals", "filing_intel"),
    Company("ATEX", "0001304492", "Anterix", "filing_intel"),
    Company("NPK", "0000080172", "National Presto", "filing_intel"),
    Company("COLM", "0001050797", "Columbia Sportswear", "filing_intel"),
    Company("UFPI", "0000912767", "UFP Industries", "filing_intel"),
    Company("BOOT", "0001610250", "Boot Barn", "filing_intel"),
    Company("ITRI", "0000780571", "Itron", "filing_intel"),
)

COMPANIES: dict[str, Company] = {company.ticker: company for company in _COMPANIES}


def _env_dir(name: str, default: Path) -> Path:
    raw = (os.environ.get(name) or "").strip()
    return Path(raw) if raw else default


def submissions_dirs() -> tuple[Path, ...]:
    """Folders that may hold reviewed SEC submissions. Pins decide which copy is used."""
    return (
        _env_dir(SUBMISSIONS_DIR_ENV, CIO_EVIDENCE_DIR / "sec_submissions"),
        evidence_dir("company_shards") / "out" / "sec_submissions",
        evidence_dir("company_expansion") / "out" / "sec_submissions",
    )


def filing_intel_dir() -> Path:
    return _env_dir(FILING_INTEL_DIR_ENV, SKILL_DIR / ".filing_intel")


def _parse(raw: bytes, company: Company, label: str) -> dict[str, Any]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise EvidenceUnavailable(f"{label}_unreadable") from None
    if not isinstance(payload, dict) or str(payload.get("cik") or "").zfill(10) != company.cik:
        raise EvidenceUnavailable(f"{label}_identity_mismatch")
    return payload


def _check_ticker(payload: dict[str, Any], company: Company) -> None:
    tickers = payload.get("tickers")
    if not isinstance(tickers, list) or company.ticker not in {str(item).upper() for item in tickers}:
        raise EvidenceUnavailable("submissions_ticker_mismatch")


def _matches(raw: bytes, pin: FilePin) -> bool:
    return len(raw) == pin.size and hashlib.sha256(raw).hexdigest() == pin.sha256


def _pinned_submissions(company: Company, pin: FilePin) -> SourceFile:
    found = False
    for folder in submissions_dirs():
        path = folder / company.member
        try:
            if not path.is_file():
                continue
            found = True
            if path.stat().st_size != pin.size:
                continue
            raw = path.read_bytes()
        except OSError as exc:
            LOG.warning("CIO submissions unreadable for %s: %s", company.ticker, type(exc).__name__)
            continue
        if _matches(raw, pin):
            payload = _parse(raw, company, "submissions")
            return SourceFile(payload, pin.sha256, KIND_PINNED, REVIEWED_CUTOFF)
    raise EvidenceUnavailable("submissions_pin_mismatch" if found else "submissions_missing")


def _pinned_facts(company: Company, pin: FilePin) -> SourceFile:
    path = companyfacts_zip()
    if not path.is_file():
        raise EvidenceUnavailable("companyfacts_missing")
    try:
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo(company.member).file_size != pin.size:
                raise EvidenceUnavailable("companyfacts_pin_mismatch")
            raw = archive.read(company.member)
    except KeyError:
        raise EvidenceUnavailable("companyfacts_member_missing") from None
    except (OSError, zipfile.BadZipFile) as exc:
        LOG.warning("CIO companyfacts unreadable for %s: %s", company.ticker, type(exc).__name__)
        raise EvidenceUnavailable("companyfacts_unreadable") from None
    if not _matches(raw, pin):
        raise EvidenceUnavailable("companyfacts_pin_mismatch")
    return SourceFile(_parse(raw, company, "companyfacts"), pin.sha256, KIND_PINNED, REVIEWED_CUTOFF)


def _covered_through(saved: datetime) -> str:
    """Last full filing day in a file saved at ``saved``. That day itself counts only after EDGAR closes."""
    local = saved.astimezone(NEW_YORK)
    day = local.date() if local.hour >= EDGAR_CLOSE_HOUR else local.date() - timedelta(days=1)
    return day.isoformat()


def _cached(company: Company, folder: str, label: str, max_bytes: int) -> SourceFile:
    path = filing_intel_dir() / folder / company.member
    try:
        if not path.is_file():
            raise EvidenceUnavailable(f"{label}_missing")
        info = path.stat()
        if info.st_size > max_bytes:
            raise EvidenceUnavailable(f"{label}_too_large")
        raw = path.read_bytes()
    except OSError as exc:
        LOG.warning("Filing-intel %s unreadable for %s: %s", label, company.ticker, type(exc).__name__)
        raise EvidenceUnavailable(f"{label}_unreadable") from None
    return SourceFile(
        _parse(raw, company, label),
        hashlib.sha256(raw).hexdigest(),
        KIND_FILING_INTEL,
        _covered_through(datetime.fromtimestamp(info.st_mtime, tz=timezone.utc)),
    )


def load_submissions(company: Company) -> SourceFile:
    if company.submissions is not None:
        source = _pinned_submissions(company, company.submissions)
    else:
        source = _cached(company, "submissions", "submissions", MAX_SUBMISSIONS_BYTES)
    _check_ticker(source.payload, company)
    return source


def load_facts(company: Company) -> SourceFile:
    if company.facts is not None:
        return _pinned_facts(company, company.facts)
    return _cached(company, "facts", "companyfacts", MAX_FACTS_BYTES)
