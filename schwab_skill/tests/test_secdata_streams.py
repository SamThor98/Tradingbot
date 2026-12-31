"""SEC research streams: Form 4, 13F, XBRL, SIC. Fixtures only; no network."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.secdata.client import reset_client
from core.secdata.fundamentals import build_fundamentals
from core.secdata.insiders import build_cluster_buy_list, build_insiders, detect_cluster_buys
from core.secdata.institutions import build_institutions, ingest_13f_tables
from core.secdata.profile import build_profile
from core.secdata.settings import cache_dir
from webapp.routes.secdata import router

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "secdata"


@pytest.fixture
def skill_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    cache = tmp_path / "secdata-cache"
    cache.mkdir()
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(cache))
    monkeypatch.setenv("SECDATA_OFFLINE", "1")
    monkeypatch.setenv("EDGAR_USER_AGENT", "Sam Thoresen samthoresen1@gmail.com")
    reset_client()
    _seed_cache(cache)
    return tmp_path


def _seed_cache(cache: Path) -> None:
    shutil.copy(FIXTURES / "tickers.json", cache / "tickers.json")
    (cache / "submissions").mkdir()
    shutil.copy(FIXTURES / "submissions_ACME.json", cache / "submissions" / "CIK0000000001.json")
    (cache / "facts").mkdir()
    shutil.copy(FIXTURES / "companyfacts_ACME.json", cache / "facts" / "CIK0000000001.json")
    (cache / "form4").mkdir()
    shutil.copy(FIXTURES / "form4_a.xml", cache / "form4" / "0000000001-26-000002.xml")
    shutil.copy(FIXTURES / "form4_b.xml", cache / "form4" / "0000000001-26-000003.xml")


def test_profile_reads_sic_from_cached_submissions(skill_dir: Path) -> None:
    payload = build_profile("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "ok"
    assert payload["sic"] == "3674"
    assert payload["sic_description"] == "Semiconductors & Related Devices"
    assert payload["sic_division"] == "Manufacturing"
    assert payload["source"] == "sec_edgar_submissions"
    assert payload["accepted_at"]


def test_profile_fail_closed_when_missing(skill_dir: Path) -> None:
    payload = build_profile("ZZZZ", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "no_data_yet"
    assert payload["message"] == "CIK not found for this symbol."
    assert payload["sic"] is None


def test_insiders_parse_form4_and_detect_cluster(skill_dir: Path) -> None:
    payload = build_insiders("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "ok"
    codes = {row["code"] for row in payload["transactions"]}
    assert codes == {"P", "S"}
    buy = next(row for row in payload["transactions"] if row["code"] == "P" and row["owner_name"] == "Jane Buyer")
    assert buy["shares"] == 1000
    assert buy["price"] == 10.5
    assert buy["value_usd"] == 10500
    assert buy["role"] == "director"
    assert buy["filing_date"] == "2026-03-10"
    assert buy["accepted_at"] == "2026-03-10T16:01:00Z"
    assert payload["cluster_buy"]["detected"] is True
    assert payload["cluster_buy"]["latest"]["insider_count"] == 2
    listed = build_cluster_buy_list(skill_dir=skill_dir)
    assert listed["status"] == "ok"
    assert listed["items"][0]["symbol"] == "ACME"


def test_insiders_point_in_time_excludes_later_acceptance(skill_dir: Path) -> None:
    payload = build_insiders("ACME", skill_dir=skill_dir, as_of="2026-03-15", allow_fetch=False)
    owners = {row["owner_name"] for row in payload["transactions"]}
    assert owners == {"Jane Buyer"}
    assert payload["cluster_buy"]["detected"] is False


def test_cluster_detector_requires_two_insiders_within_30_days() -> None:
    trades = [
        {
            "code": "P",
            "owner_cik": "1",
            "owner_name": "A",
            "transaction_date": "2026-01-01",
            "filing_date": "2026-01-02",
            "accepted_at": "2026-01-02T16:00:00Z",
            "value_usd": 10,
        },
        {
            "code": "P",
            "owner_cik": "2",
            "owner_name": "B",
            "transaction_date": "2026-02-15",
            "filing_date": "2026-02-16",
            "accepted_at": "2026-02-16T16:00:00Z",
            "value_usd": 10,
        },
    ]
    assert detect_cluster_buys(trades)["detected"] is False
    trades[1]["transaction_date"] = "2026-01-20"
    assert detect_cluster_buys(trades)["detected"] is True


def test_fundamentals_quarterly_growth_and_inflection(skill_dir: Path) -> None:
    payload = build_fundamentals("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "ok"
    latest = payload["latest"]
    assert latest["period_end"] == "2026-03-31"
    assert latest["revenue"] == 160
    assert latest["gross_profit"] == 72
    assert latest["operating_income"] == 22
    assert latest["net_income"] == 3
    assert latest["shares_outstanding"] == 10200000
    assert latest["revenue_yoy"] == pytest.approx(0.6)
    assert latest["gross_margin"] == pytest.approx(72 / 160)
    inflection = payload["inflection"]
    assert inflection["revenue_growth_accelerating"] is True
    assert inflection["margins_turning_up"] is True
    assert inflection["losses_narrowing"] is True
    assert inflection["dilution_ok"] is True
    assert inflection["score"] == 4


def test_fundamentals_as_of_hides_later_quarter(skill_dir: Path) -> None:
    payload = build_fundamentals("ACME", skill_dir=skill_dir, as_of="2026-03-01", allow_fetch=False)
    ends = [row["period_end"] for row in payload["quarters"]]
    assert "2026-03-31" not in ends
    assert payload["latest"]["period_end"] == "2025-12-31"


def test_institutions_qoq_holder_changes(skill_dir: Path) -> None:
    cache = cache_dir(skill_dir)
    for dataset_id, folder in (("prior", "13f_prior"), ("latest", "13f_latest")):
        tables = {
            name: (FIXTURES / folder / name).read_text(encoding="utf-8")
            for name in ("SUBMISSION.tsv", "COVERPAGE.tsv", "INFOTABLE.tsv")
        }
        ingest_13f_tables(dataset_id, tables, skill_dir)
    payload = build_institutions("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "ok"
    assert payload["period"] == "2025-12-31"
    assert payload["prior_period"] == "2025-09-30"
    assert payload["holder_count"] == 2
    assert payload["prior_holder_count"] == 2
    assert payload["shares_change"] == 1000
    assert payload["changes"]["new_count"] == 1
    assert payload["changes"]["exited_count"] == 1
    assert payload["changes"]["increased_count"] == 1
    assert payload["mapping"]["method"] in {"issuer_name", "issuer_filing"}
    assert payload["cusip"] == "000000001"
    assert any("CUSIP" in item for item in payload["limits"])
    assert cache.joinpath("13f", "index.json").is_file()


def test_institutions_fail_closed_without_13f_cache(skill_dir: Path) -> None:
    payload = build_institutions("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert payload["status"] == "no_data_yet"
    assert payload["message"] == "No data yet"


def test_data_routes_serve_cached_payloads(skill_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECDATA_OFFLINE", "1")
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    profile = client.get("/api/data/profile/ACME")
    assert profile.status_code == 200
    body = profile.json()
    assert body["ok"] is True
    assert body["data"]["sic"] == "3674"
    missing = client.get("/api/data/profile/ZZZZ")
    assert missing.json()["ok"] is True
    assert missing.json()["data"]["status"] == "no_data_yet"
    bad = client.get("/api/data/profile/not a ticker")
    assert bad.json()["ok"] is False
    insiders = client.get("/api/data/insiders/ACME")
    assert insiders.json()["data"]["cluster_buy"]["detected"] is True
    clusters = client.get("/api/data/insiders/cluster-buys")
    assert clusters.json()["ok"] is True
    fundamentals = client.get("/api/data/fundamentals/ACME")
    assert fundamentals.json()["data"]["inflection"]["score"] == 4
    institutions = client.get("/api/data/institutions/ACME")
    assert institutions.json()["data"]["status"] == "no_data_yet"


def test_refresh_state_resume_file_roundtrip(skill_dir: Path) -> None:
    from core.secdata.cache import read_json, write_json
    from core.secdata.settings import safe_cache_path

    path = safe_cache_path(cache_dir(skill_dir), "refresh_state.json")
    write_json(path, {"done": ["profile:ACME"], "last": "profile:ACME"})
    cached_state = read_json(path)
    assert cached_state is not None
    assert cached_state["done"] == ["profile:ACME"]
    raw = json.loads((FIXTURES / "tickers.json").read_text(encoding="utf-8"))
    assert "ACME" in raw["tickers"]


def test_form4_parser_keeps_award_and_exercise_codes() -> None:
    from core.filing_intel.form4 import parse_form4

    xml = """<?xml version="1.0"?>
<ownershipDocument>
  <reportingOwner>
    <reportingOwnerId><rptOwnerCik>1</rptOwnerCik><rptOwnerName>Pat Insider</rptOwnerName></reportingOwnerId>
    <reportingOwnerRelationship><isDirector>1</isDirector><isOfficer>0</isOfficer></reportingOwnerRelationship>
  </reportingOwner>
  <nonDerivativeTable>
    <nonDerivativeTransaction>
      <transactionDate><value>2026-01-01</value></transactionDate>
      <transactionCoding><transactionCode>A</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>10</value></transactionShares>
        <transactionPricePerShare><value>0</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
    <nonDerivativeTransaction>
      <transactionDate><value>2026-01-02</value></transactionDate>
      <transactionCoding><transactionCode>M</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>5</value></transactionShares>
        <transactionPricePerShare><value>1</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
  </nonDerivativeTable>
</ownershipDocument>
"""
    parsed = parse_form4(xml, ticker="ACME", cik="1", accession="x", filing_date="2026-01-03")
    assert [row["code"] for row in parsed["trades"]] == ["A", "M"]


def test_invalid_as_of_is_rejected(skill_dir: Path) -> None:
    from core.secdata.service import insiders_payload

    with pytest.raises(ValueError, match="as_of"):
        insiders_payload("ACME", as_of="yesterday", skill_dir=skill_dir)


def test_as_of_query_does_not_clobber_cluster_index(skill_dir: Path) -> None:
    full = build_insiders("ACME", skill_dir=skill_dir, allow_fetch=False)
    assert full["cluster_buy"]["detected"] is True
    pit = build_insiders("ACME", skill_dir=skill_dir, as_of="2026-03-15", allow_fetch=False)
    assert pit["cluster_buy"]["detected"] is False
    listed = build_cluster_buy_list(skill_dir=skill_dir)
    assert listed["status"] == "ok"
    assert listed["items"][0]["symbol"] == "ACME"


def test_refresh_force_updates_cached_submissions(skill_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.secdata.submissions import load_submissions

    monkeypatch.delenv("SECDATA_OFFLINE", raising=False)

    def fetcher(url: str) -> dict:
        payload = json.loads((FIXTURES / "submissions_ACME.json").read_text(encoding="utf-8"))
        payload["sic"] = "9999"
        return payload

    stale = load_submissions("0000000001", skill_dir, allow_fetch=True, fetcher=fetcher)
    assert stale is not None
    assert stale["sic"] == "3674"
    fresh = load_submissions("0000000001", skill_dir, allow_fetch=True, fetcher=fetcher, force=True)
    assert fresh is not None
    assert fresh["sic"] == "9999"


def test_download_follows_sec_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.filing_intel.edgar_client import RateLimiter
    from core.secdata import client as sec_client

    class FakeResp:
        def __init__(self, status_code: int, *, location: str = "", body: bytes = b"") -> None:
            self.status_code = status_code
            self.headers = {"Location": location} if location else {}
            self.is_redirect = status_code in {301, 302, 303, 307, 308}
            self.is_permanent_redirect = status_code in {301, 308}
            self._body = body

        def iter_content(self, chunk_size: int = 1):
            yield self._body

        def close(self) -> None:
            return None

    hops = [
        FakeResp(302, location="https://www.sec.gov/files/form13f.zip"),
        FakeResp(200, body=b"PK\x03\x04zip"),
    ]

    def fake_get(url: str, headers=None, timeout=None, allow_redirects=False, stream=False):
        return hops.pop(0)

    monkeypatch.setattr(sec_client.requests, "get", fake_get)
    monkeypatch.setattr(
        sec_client,
        "shared_client",
        lambda skill_dir=None: type("C", (), {"limiter": RateLimiter(rps=10, sleeper=lambda _s: None)})(),
    )
    data = sec_client._download_large("https://www.sec.gov/files/old.zip", skill_dir=None, max_bytes=1000)
    assert data.startswith(b"PK")


def test_routes_are_cache_only_and_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "empty-cache"
    cache.mkdir()
    monkeypatch.setenv("SECDATA_CACHE_DIR", str(cache))
    monkeypatch.delenv("SECDATA_OFFLINE", raising=False)
    reset_client()

    def boom(url: str, *args, **kwargs):
        raise AssertionError(f"dashboard route hit live HTTP: {url}")

    monkeypatch.setattr("core.secdata.identity.get_json", boom)
    monkeypatch.setattr("core.secdata.client.get_json", boom)
    monkeypatch.setattr("core.secdata.client.get_text", boom)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    for path in (
        "/api/data/profile/ACME",
        "/api/data/insiders/ACME",
        "/api/data/fundamentals/ACME",
        "/api/data/institutions/ACME",
    ):
        body = client.get(path).json()
        assert body["ok"] is True
        assert body["data"]["status"] == "no_data_yet"
        assert body["data"]["message"] == "No data yet"


def test_routes_reject_bad_tickers_as_of_and_missing_auth(skill_dir: Path) -> None:
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    for path in ("/api/data/profile/..", "/api/data/profile/%2e%2e", "/api/data/profile/ACME%2F..%2FMSFT"):
        resp = client.get(path)
        body = resp.json()
        assert resp.status_code in {404, 422} or body.get("ok") is False
    bad_ticker = client.get("/api/data/profile/not a ticker")
    assert bad_ticker.json()["ok"] is False
    bad_as_of = client.get("/api/data/insiders/ACME", params={"as_of": "yesterday"})
    assert bad_as_of.json()["ok"] is False
    assert "as_of" in str(bad_as_of.json()["error"])


@pytest.mark.raw_auth
def test_secdata_routes_require_operator_auth(skill_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "pytest-operator-key")
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    denied = client.get("/api/data/profile/ACME")
    assert denied.status_code == 401
    allowed = client.get("/api/data/profile/ACME", headers={"X-API-Key": "pytest-operator-key"})
    assert allowed.status_code == 200
    assert allowed.json()["ok"] is True
