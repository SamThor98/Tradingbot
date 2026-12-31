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
    assert read_json(path)["done"] == ["profile:ACME"]
    raw = json.loads((FIXTURES / "tickers.json").read_text(encoding="utf-8"))
    assert "ACME" in raw["tickers"]
