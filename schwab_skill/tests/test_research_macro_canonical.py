"""Macro release snapshot, brief digest, refresh command and routes. No network.

Fixtures are trimmed copies of the public release pages saved on 2026-12-30.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from core import macro_canonical_refresh as refresh
from core import research_macro_canonical as macro

SKILL_DIR = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures" / "macro_canonical"
AS_OF = "2026-12-29"
RETRIEVED_AT = "2026-12-30T12:00:00Z"
GDP_URL = "https://www.bea.gov/news/2026/gdp-third-estimate-3rd-quarter-2026"
PCE_URL = "https://www.bea.gov/news/2026/personal-income-and-outlays-november-2026"

PAGES: dict[str, bytes] = {
    refresh.BEA_GDP_LANDING_URL: b'<a href="/news/2026/gdp-third-estimate-3rd-quarter-2026">Current Release</a>',
    refresh.BEA_PCE_LANDING_URL: b'<a href="/news/2026/personal-income-and-outlays-november-2026">Current Release</a>',
    GDP_URL: (FIXTURES / "bea_gdp.html").read_bytes(),
    PCE_URL: (FIXTURES / "bea_pce.html").read_bytes(),
    refresh.FED_G17_URL: (FIXTURES / "fed_g17.html").read_bytes(),
    refresh.BLS_ECI_URL: (FIXTURES / "bls_eci.html").read_bytes(),
    refresh.BLS_JOLTS_RELEASE_URL: (FIXTURES / "bls_jolts.html").read_bytes(),
    refresh.BLS_API_URL: (FIXTURES / "bls_jolts_api.json").read_bytes(),
}


def fake_fetch(overrides: dict[str, bytes] | None = None) -> refresh.Fetcher:
    pages = {**PAGES, **(overrides or {})}

    def fetch(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        return refresh.Fetched(url, pages[url], RETRIEVED_AT)

    return fetch


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("network used in a hermetic test")

    monkeypatch.setattr(urllib.request, "urlopen", blocked)


@pytest.fixture
def snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "macro"
    results = refresh.refresh_macro_canonical(root, fetch=fake_fetch(), today=date(2026, 12, 30), ttl_hours=0)
    assert all(line.startswith("ok") for line in results.values()), results
    assert refresh.import_pinned_brief(FIXTURES / macro.PINNED_BRIEF_NAME, root).startswith("ok")
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(root))
    return root


def operator_canonical(as_of: str = AS_OF) -> dict[str, Any]:
    return macro.build_macro_canonical(as_of, audience="operator")


def operator_brief(as_of: str = AS_OF) -> dict[str, Any]:
    return macro.build_macro_brief(as_of, audience="operator")


def by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in items}


def brief_groups(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return by_id([group for section in payload["sections"] for group in section["groups"]])


# --------------------------------------------------------------------------
# Release values
# --------------------------------------------------------------------------


def test_every_source_reads_the_published_numbers(snapshot: Path) -> None:
    payload = operator_canonical()
    assert (payload["status"], payload["available_count"]) == ("ok", 5)
    sources = by_id(payload["sources"])
    values = {
        row["id"]: (row["value_printed"], row["period"], {c["horizon"]: c["value_printed"] for c in row["changes"]})
        for source in sources.values()
        for row in source["indicators"]
    }
    assert values == {
        "real_gdp_saar": ("4.3", "2026-Q3", {"prior_quarter": "2.2"}),
        "current_dollar_gdp_saar": ("6.3", "2026-Q3", {}),
        "real_gdi_saar": ("4.6", "2026-Q3", {}),
        "pce_price_index_mom": ("0.1", "2026-11", {"yoy": "3.8"}),
        "core_pce_price_index_mom": ("0.2", "2026-11", {"yoy": "3.4"}),
        "real_pce_mom": ("0.3", "2026-11", {}),
        "eci_civilian_compensation_3m_sa": ("0.8", "2026-Q3", {}),
        "eci_civilian_compensation_12m_nsa": ("3.4", "2026-Q3", {}),
        "eci_civilian_wages_12m_nsa": ("3.1", "2026-Q3", {}),
        "g17_total_industry_ip": ("102.3", "2026-11", {"mom": "-0.1", "yoy": "1.89"}),
        "g17_total_industry_utilization": ("76.7", "2026-11", {"mom": "-0.2", "yoy": "0.3"}),
        "jolts_job_openings_level": ("7739", "2026-10", {"mom": "214", "yoy": "7.94"}),
        "jolts_job_openings_rate": ("4.6", "2026-10", {"mom": "0.1", "yoy": "0.3"}),
        "jolts_quits_rate": ("2.1", "2026-10", {"mom": "-0.1", "yoy": "0.2"}),
    }
    assert {key: source["release"]["publication_date"] for key, source in sources.items()} == {
        "bea_gdp": "2026-12-23",
        "bea_pce": "2026-12-23",
        "fed_g17": "2026-12-16",
        "bls_eci": "2026-10-30",
        "bls_jolts": "2026-12-01",
    }
    for source in sources.values():
        assert source["as_of"] == source["release"]["publication_date"]
        assert source["source_url"] == source["receipts"][0]["url"]
        assert source["fetched_at_utc"] == RETRIEVED_AT
        assert source["receipts"][0]["fetched_at_utc"] == RETRIEVED_AT
        assert len(source["content_sha256"]) == 64
        assert len(source["payload_sha256"]) == 64
        assert (
            source["payload_sha256"]
            == json.loads((snapshot / macro.MANIFEST_NAME).read_text(encoding="utf-8"))["sources"][source["id"]][
                "payload_sha256"
            ]
        )
    # Eastern time converts with daylight saving in October and without it in December.
    assert sources["bls_eci"]["release"]["publication_at_utc"] == "2026-10-30T12:30:00Z"
    assert sources["bea_gdp"]["release"]["publication_at_utc"] == "2026-12-23T13:30:00Z"
    assert sources["fed_g17"]["release"]["publication_at_utc"] is None


def test_values_agree_with_the_independent_reviewed_brief(snapshot: Path) -> None:
    reviewed = json.loads((FIXTURES / macro.PINNED_BRIEF_NAME).read_text(encoding="utf-8"))
    expected = {
        row["id"].replace("_q3_third", ""): float(row.get("value_printed", row.get("value")))
        for group in reviewed["source_groups"]
        if group["dataset_id"] in {"bea_gdp", "bea_pce", "fed_g17", "bls_eci", "jolts"}
        for row in group["rows"]
    }
    actual = {
        row["id"]: float(row["value_printed"])
        for source in operator_canonical()["sources"]
        for row in source["indicators"]
    }
    assert actual == expected
    assert len(actual) == 14


def test_unpublished_cells_stay_none(snapshot: Path) -> None:
    sources = by_id(operator_canonical()["sources"])
    gdi = next(row for row in sources["bea_gdp"]["table"]["rows"] if row["label"] == "Real GDI")
    assert gdi["values"] == [None, "4.4", "4.6"]
    health = next(row for row in sources["bls_eci"]["table"]["rows"] if row["label"] == "Health benefits")
    assert health["values"].count(None) == 5
    assert "2026-12" not in [row["label"] for row in sources["fed_g17"]["table"]["rows"]]


def test_advance_gdp_release_has_unknown_gdi() -> None:
    page = refresh.Fetched(GDP_URL, (FIXTURES / "bea_gdp_advance.html").read_bytes(), RETRIEVED_AT)
    doc = refresh.parse_bea_gdp(page)
    assert macro.validate_source_document(doc, "bea_gdp") is None
    rows = by_id(macro.SOURCES["bea_gdp"].indicators(doc))
    assert rows["real_gdp_saar"]["value_printed"] == "3.4"
    assert rows["real_gdi_saar"]["value_printed"] is None


# --------------------------------------------------------------------------
# As-of and fail-closed behavior
# --------------------------------------------------------------------------


def test_release_published_after_as_of_is_withheld(snapshot: Path) -> None:
    sources = by_id(operator_canonical("2026-12-22")["sources"])
    gdp = sources["bea_gdp"]
    assert (gdp["status"], gdp["reason"]) == ("unavailable", "published_after_as_of")
    assert gdp["table"] is None and gdp["indicators"] == [] and gdp["facts"] == {} and gdp["receipts"] == []
    assert gdp["release"] == {"publication_date": "2026-12-23"}
    assert sources["fed_g17"]["status"] == "ok"
    assert by_id(operator_canonical("2026-12-23")["sources"])["bea_gdp"]["status"] == "ok"


def test_newer_release_flag_follows_the_printed_schedule(snapshot: Path) -> None:
    today = date(2027, 1, 5)
    before = by_id(macro.build_macro_canonical("2027-01-04", audience="operator", today=today)["sources"])
    after = by_id(macro.build_macro_canonical("2027-01-05", audience="operator", today=today)["sources"])
    assert before["bls_jolts"]["newer_release_due"] is False
    assert after["bls_jolts"]["newer_release_due"] is True
    assert after["fed_g17"]["newer_release_due"] is None


@pytest.mark.parametrize("as_of", [None, "", "2026-12-32", "20261229", "2026-12-29T00:00:00Z", " 2026-12-29", 20261229])
def test_as_of_must_be_an_exact_date(snapshot: Path, as_of: Any) -> None:
    for build in (macro.build_macro_canonical, macro.build_macro_brief):
        payload = build(as_of, audience="operator")
        assert (payload["status"], payload["reason"], payload["as_of"]) == ("invalid", "invalid_as_of", None)


def test_future_as_of_is_rejected(snapshot: Path) -> None:
    today = date(2026, 12, 30)
    for build in (macro.build_macro_canonical, macro.build_macro_brief):
        assert build("2026-12-30", audience="operator", today=today)["status"] == "ok"
        payload = build("2026-12-31", audience="operator", today=today)
        assert (payload["status"], payload["reason"], payload["as_of"]) == ("invalid", "as_of_in_future", None)
        assert build("2999-01-01", audience="operator")["reason"] == "as_of_in_future"


def test_missing_snapshot_is_unavailable_with_a_reason(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(tmp_path / "absent"))
    payload = operator_canonical()
    assert (payload["status"], payload["reason"]) == ("unavailable", "evidence_dir_missing")
    assert payload["as_of"] == AS_OF
    brief = operator_brief()
    assert brief["status"] == "unavailable" and brief["row_count"] == 0
    assert {group["reason"] for group in brief_groups(brief).values()} == {
        "evidence_dir_missing",
        "pinned_brief_missing",
    }
    (tmp_path / "absent").mkdir()
    assert operator_canonical()["reason"] == "manifest_missing"


def _edit(path: Path, change: Callable[[dict[str, Any]], None], *, repin: bool = False) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    change(doc)
    path.write_text(json.dumps(doc), encoding="utf-8")
    if repin:
        manifest_path = path.parent / macro.MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["sources"][path.stem]["payload_sha256"] = macro.canonical_sha256(doc)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")


def test_changed_value_fails_the_hash_check(snapshot: Path) -> None:
    _edit(snapshot / "bea_gdp.json", lambda doc: doc["table"]["rows"][0]["values"].__setitem__(-1, "9.9"))
    payload = operator_canonical()
    gdp = by_id(payload["sources"])["bea_gdp"]
    assert (gdp["reason"], gdp["indicators"]) == ("source_hash_mismatch", [])
    assert (payload["status"], payload["available_count"]) == ("partial", 4)


def test_line_endings_do_not_break_the_hash(snapshot: Path) -> None:
    path = snapshot / "bea_gdp.json"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert by_id(operator_canonical()["sources"])["bea_gdp"]["status"] == "ok"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda doc: doc.update(schema_id="other"), "source_schema_invalid"),
        (lambda doc: doc["release"].update(publication_date=None), "publication_date_invalid"),
        (lambda doc: doc["receipts"][0].update(url="https://example.com/gdp"), "source_receipt_invalid"),
        (lambda doc: doc["receipts"][0].update(url="http://www.bea.gov/gdp"), "source_receipt_invalid"),
        (lambda doc: doc["table"]["rows"][0].update(values=["1.0"]), "source_table_invalid"),
        (lambda doc: doc["table"]["rows"][0].update(values=["1.0", "NaN", "2.0"]), "source_table_invalid"),
        (lambda doc: doc["table"]["rows"][0].update(label="Renamed"), "source_rows_missing"),
    ],
)
def test_invalid_document_is_rejected_even_with_a_matching_hash(
    snapshot: Path, change: Callable[[dict[str, Any]], None], reason: str
) -> None:
    _edit(snapshot / "bea_gdp.json", change, repin=True)
    assert by_id(operator_canonical()["sources"])["bea_gdp"]["reason"] == reason


# --------------------------------------------------------------------------
# Brief
# --------------------------------------------------------------------------


def test_brief_combines_live_sources_and_the_pinned_brief(snapshot: Path) -> None:
    brief = operator_brief("2026-12-30")
    assert (brief["status"], brief["available_group_count"], brief["row_count"]) == ("ok", 12, 29)
    assert [section["id"] for section in brief["sections"]] == [key for key, _ in macro.SECTIONS]
    groups = brief_groups(brief)
    retail = groups["retail"]["rows"][0]
    assert retail["value_printed"] == "748738"
    assert [change["value_printed"] for change in retail["changes"]] == ["0.01", "6.25"]
    assert groups["retail"]["publication_date"] is None
    assert groups["ppi"]["publication_date"] == "2026-12-15"
    assert groups["ppi"]["rows"][0]["changes"][1]["note"].startswith("not the official")
    assert groups["treasury_curve"]["rows"][2]["value_printed"] == "22.0"


def test_group_without_a_release_date_waits_for_its_download_day(snapshot: Path) -> None:
    groups = brief_groups(operator_brief("2026-12-29"))
    for group_id in ("inflation", "labor", "retail"):
        assert groups[group_id]["reason"] == "publication_date_unverified"
        assert groups[group_id]["rows"] == []
    # A stated release date, or the Treasury entry's own update time, is proof enough.
    for group_id in ("ppi", "housing_final", "fed_g19", "treasury_curve"):
        assert groups[group_id]["status"] == "ok", group_id


def test_pinned_groups_need_the_reviewed_file_and_date(snapshot: Path) -> None:
    earlier = brief_groups(operator_brief("2026-12-28"))
    assert earlier["treasury_curve"]["reason"] == "before_pinned_brief_cutoff"
    assert earlier["treasury_curve"]["rows"] == []
    assert earlier["bea_gdp"]["status"] == "ok"

    _edit(snapshot / macro.PINNED_BRIEF_NAME, lambda doc: doc.update(extra=1))
    assert brief_groups(operator_brief())["retail"]["reason"] == "pinned_brief_hash_mismatch"
    assert refresh.import_pinned_brief(snapshot / macro.PINNED_BRIEF_NAME, snapshot).startswith("failed")

    (snapshot / macro.PINNED_BRIEF_NAME).unlink()
    brief = operator_brief()
    assert (brief["status"], brief["available_group_count"], brief["row_count"]) == ("partial", 5, 14)
    assert brief_groups(brief)["retail"]["reason"] == "pinned_brief_missing"


# --------------------------------------------------------------------------
# Refresh
# --------------------------------------------------------------------------


def test_bea_gdp_link_skips_a_county_note_that_appears_first() -> None:
    html = (
        '<a href="/news/2026/gdp-by-county-2025">County</a>'
        '<a href="/news/2026/gdp-third-estimate-3rd-quarter-2026">Current Release</a>'
    )
    assert refresh.find_bea_release_url(html, r"gdp-[a-z0-9-]+") == GDP_URL
    with pytest.raises(refresh.MacroParseError, match="BEA release link"):
        refresh.find_bea_release_url('<a href="/news/2026/gdp-by-county-2025">County</a>', r"gdp-[a-z0-9-]+")


def test_failed_source_keeps_its_stored_release(snapshot: Path) -> None:
    before = (snapshot / "bea_gdp.json").read_bytes()
    results = refresh.refresh_macro_canonical(
        snapshot,
        fetch=fake_fetch({GDP_URL: b"<html>redesigned page</html>"}),
        today=date(2026, 12, 30),
        force=True,
        ttl_hours=0,
    )
    assert results["bea_gdp"].startswith("failed: MacroParseError")
    assert results["fed_g17"].startswith("ok")
    assert (snapshot / "bea_gdp.json").read_bytes() == before
    assert operator_canonical()["status"] == "ok"


def test_older_release_does_not_replace_a_newer_one(snapshot: Path) -> None:
    advance = (FIXTURES / "bea_gdp_advance.html").read_bytes()
    results = refresh.refresh_macro_canonical(
        snapshot, source_ids=["bea_gdp"], fetch=fake_fetch({GDP_URL: advance}), force=True, ttl_hours=0
    )
    assert "older than the stored one" in results["bea_gdp"]
    assert by_id(operator_canonical()["sources"])["bea_gdp"]["release"]["publication_date"] == "2026-12-23"


def test_jolts_values_and_release_page_must_cover_the_same_month() -> None:
    api = json.loads(PAGES[refresh.BLS_API_URL])
    for series in api["Results"]["series"]:
        series["data"] = [item for item in series["data"] if (item["year"], item["period"]) != ("2026", "M10")]
    with pytest.raises(refresh.MacroParseError, match="covers 2026-10 but the API ends at 2026-09"):
        refresh.parse_bls_jolts(
            refresh.Fetched(refresh.BLS_API_URL, json.dumps(api).encode(), RETRIEVED_AT),
            refresh.Fetched(refresh.BLS_JOLTS_RELEASE_URL, PAGES[refresh.BLS_JOLTS_RELEASE_URL], RETRIEVED_AT),
        )


@pytest.mark.parametrize("url", ["http://www.bea.gov/x", "https://example.com/x", "https://www.bea.gov.example.com/x"])
def test_fetch_refuses_other_hosts(url: str) -> None:
    with pytest.raises(ValueError, match="not allowlisted"):
        refresh.fetch_public(url)


def test_app_side_modules_never_import_the_downloader() -> None:
    code = (
        "import sys; import core.research_macro_canonical; "
        "assert 'core.macro_canonical_refresh' not in sys.modules; assert 'urllib.request' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], cwd=SKILL_DIR, check=True, timeout=60)
    route = (SKILL_DIR / "webapp" / "routes" / "research_macro_canonical.py").read_text(encoding="utf-8")
    assert "macro_canonical_refresh" not in route


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

ROUTES = ("/api/research-desk/macro-canonical", "/api/research-desk/macro-brief")


def _client(audience: str) -> TestClient:
    from webapp.routes import research_macro_canonical as routes

    app = FastAPI()
    if audience == "tenant":
        app.include_router(routes.tenant_router)
        app.dependency_overrides[routes.get_current_user] = lambda: SimpleNamespace(id="tenant-a")
    else:
        app.include_router(routes.operator_router)
        if audience == "operator":
            app.dependency_overrides[routes._require_api_key_if_set] = lambda: None
        else:

            def deny() -> None:
                raise HTTPException(status_code=401, detail="Missing API key")

            app.dependency_overrides[routes._require_api_key_if_set] = deny
    return TestClient(app)


@pytest.mark.parametrize("route", ROUTES)
def test_operator_route_is_read_only_research(snapshot: Path, route: str) -> None:
    before = {path.name: path.read_bytes() for path in snapshot.iterdir() if path.is_file()}
    response = _client("operator").get(route, params={"as_of": AS_OF})
    body = response.json()
    assert response.status_code == 200 and body["ok"] is True
    data = body["data"]
    # Three brief groups state no release date, so they are withheld on this date.
    expected = "partial" if route.endswith("macro-brief") else "ok"
    assert (data["status"], data["as_of"], data["audience"]) == (expected, AS_OF, "operator")
    assert data["research_only"] is True and data["read_only"] is True
    assert not any(data[key] for key in ("promotion", "alpha_claim", "profitability_claim", "places_order", "fetches"))
    assert snapshot.parent.name not in response.text and str(SKILL_DIR) not in response.text
    assert {path.name: path.read_bytes() for path in snapshot.iterdir() if path.is_file()} == before
    assert _client("operator").post(route, params={"as_of": AS_OF}).status_code == 405


@pytest.mark.parametrize("route", ROUTES)
def test_operator_route_rejects_bad_queries(snapshot: Path, route: str) -> None:
    client = _client("operator")
    assert client.get(route).status_code == 422
    assert client.get(f"{route}?as_of=yesterday").json()["data"]["reason"] == "invalid_as_of"
    for query in (f"as_of={AS_OF}&path=x", f"as_of={AS_OF}&as_of=2026-12-28"):
        data = client.get(f"{route}?{query}").json()["data"]
        assert (data["status"], data["reason"]) == ("invalid", "unexpected_query_parameter")


@pytest.mark.parametrize("route", ROUTES)
def test_operator_route_needs_the_api_key(snapshot: Path, route: str) -> None:
    assert _client("anonymous").get(route, params={"as_of": AS_OF}).status_code == 401


@pytest.mark.parametrize("route", ROUTES)
def test_tenant_route_is_closed_without_reading_files(
    snapshot: Path, route: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_reads(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("tenant request read the snapshot")

    monkeypatch.setattr(macro, "macro_canonical_dir", no_reads)
    data = _client("tenant").get(route, params={"as_of": AS_OF}).json()["data"]
    assert (data["status"], data["reason"]) == ("unavailable", "tenant_local_reads_forbidden")
    assert data["authorized"] is False and data["audience"] == "tenant"
    assert not data.get("sources") and not data.get("sections")


@pytest.mark.parametrize(("module", "router"), [("main.py", "operator_router"), ("main_saas.py", "tenant_router")])
def test_each_app_mounts_only_its_own_router(module: str, router: str) -> None:
    source = (SKILL_DIR / "webapp" / module).read_text(encoding="utf-8")
    assert f"from .routes.research_macro_canonical import {router} as macro_canonical_router" in source
    assert source.count("app.include_router(macro_canonical_router)") == 1


def test_default_snapshot_directory_is_inside_the_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(macro.EVIDENCE_DIR_ENV, raising=False)
    assert macro.macro_canonical_dir() == SKILL_DIR.parent / "data" / "cio_evidence" / "macro_canonical"
    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(tmp_path))
    assert macro.macro_canonical_dir() == tmp_path


def test_refresh_command_imports_the_brief_and_reports_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts import refresh_macro_canonical as command

    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(tmp_path / "macro"))
    assert command.main(["--import-brief", str(FIXTURES / macro.PINNED_BRIEF_NAME)]) == 0
    changed = tmp_path / "changed.json"
    shutil.copy(FIXTURES / macro.PINNED_BRIEF_NAME, changed)
    _edit(changed, lambda doc: doc.update(extra=1))
    assert command.main(["--import-brief", str(changed)]) == 1
    assert "does not match the pinned brief hash" in capsys.readouterr().out


def test_source_documents_record_url_fetch_time_as_of_and_hash(snapshot: Path) -> None:
    for source_id in refresh.REFRESHERS:
        doc = json.loads((snapshot / f"{source_id}.json").read_text(encoding="utf-8"))
        assert doc["source_url"] == doc["receipts"][0]["url"]
        assert doc["fetched_at_utc"] == RETRIEVED_AT
        assert doc["as_of"] == doc["release"]["publication_date"]
        assert doc["content_sha256"]
        assert all(item["fetched_at_utc"] == RETRIEVED_AT for item in doc["receipts"])
        assert macro.validate_source_document(doc, source_id) is None


def test_refresh_inside_ttl_is_idempotent_and_force_bypasses_cache(snapshot: Path) -> None:
    calls = {"n": 0}
    inner = fake_fetch()

    def counting(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        calls["n"] += 1
        return inner(url, body)

    before = {path.name: path.read_bytes() for path in snapshot.glob("*.json")}
    clock = datetime(2026, 12, 30, 13, 0, tzinfo=timezone.utc)
    skipped = refresh.refresh_macro_canonical(
        snapshot, fetch=counting, today=date(2026, 12, 30), ttl_hours=12, now=clock
    )
    assert all(line.startswith("ok: cached") for line in skipped.values()), skipped
    assert calls["n"] == 0
    assert {path.name: path.read_bytes() for path in snapshot.glob("*.json")} == before

    forced = refresh.refresh_macro_canonical(
        snapshot, fetch=counting, today=date(2026, 12, 30), ttl_hours=12, now=clock, force=True
    )
    assert all(line.startswith("ok: unchanged") for line in forced.values()), forced
    assert calls["n"] > 0
    assert {path.name: path.read_bytes() for path in snapshot.glob("*.json")} == before


def test_force_refresh_keeps_snapshot_when_only_wrapper_bytes_change(snapshot: Path) -> None:
    before = (snapshot / "fed_g17.json").read_bytes()
    mutated = PAGES[refresh.FED_G17_URL] + b"<!-- cache-bust -->"
    results = refresh.refresh_macro_canonical(
        snapshot,
        source_ids=["fed_g17"],
        fetch=fake_fetch({refresh.FED_G17_URL: mutated}),
        today=date(2026, 12, 30),
        force=True,
        ttl_hours=0,
    )
    assert results["fed_g17"].startswith("ok: unchanged")
    assert (snapshot / "fed_g17.json").read_bytes() == before
    assert by_id(operator_canonical()["sources"])["fed_g17"]["status"] == "ok"


def test_failed_fetch_reuses_http_cache_and_does_not_overwrite_release(snapshot: Path) -> None:
    before = (snapshot / "bea_gdp.json").read_bytes()
    cache_files = list((snapshot / refresh.CACHE_DIRNAME).glob("*.json"))
    assert cache_files

    def boom(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        raise TimeoutError(f"blocked {url}")

    results = refresh.refresh_macro_canonical(
        snapshot,
        source_ids=["bea_gdp"],
        fetch=boom,
        today=date(2026, 12, 30),
        force=True,
        ttl_hours=0,
        now=datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc),
    )
    assert results["bea_gdp"].startswith("ok: unchanged")
    assert (snapshot / "bea_gdp.json").read_bytes() == before
    assert operator_canonical()["status"] == "ok"


def test_unparseable_download_does_not_poison_last_good_http_cache(snapshot: Path) -> None:
    before = (snapshot / "bea_gdp.json").read_bytes()
    poisoned = refresh.refresh_macro_canonical(
        snapshot,
        source_ids=["bea_gdp"],
        fetch=fake_fetch({GDP_URL: b"<html>redesigned page</html>"}),
        today=date(2026, 12, 30),
        force=True,
        ttl_hours=0,
    )
    assert poisoned["bea_gdp"].startswith("failed: MacroParseError")
    assert (snapshot / "bea_gdp.json").read_bytes() == before

    def boom(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        raise TimeoutError(f"blocked {url}")

    offline = refresh.refresh_macro_canonical(
        snapshot,
        source_ids=["bea_gdp"],
        fetch=boom,
        today=date(2026, 12, 30),
        force=True,
        ttl_hours=0,
        now=datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc),
    )
    assert offline["bea_gdp"].startswith("ok: unchanged")
    assert (snapshot / "bea_gdp.json").read_bytes() == before
    assert operator_canonical()["status"] == "ok"


def test_corrupt_http_cache_is_ignored_and_does_not_erase_the_release(snapshot: Path) -> None:
    before = (snapshot / "fed_g17.json").read_bytes()
    for path in (snapshot / refresh.CACHE_DIRNAME).glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["sha256"] = "0" * 64
        path.write_text(json.dumps(payload), encoding="utf-8")

    def boom(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        raise TimeoutError(f"blocked {url}")

    results = refresh.refresh_macro_canonical(
        snapshot, source_ids=["fed_g17"], fetch=boom, today=date(2026, 12, 30), force=True, ttl_hours=0
    )
    assert results["fed_g17"].startswith("failed: TimeoutError")
    assert (snapshot / "fed_g17.json").read_bytes() == before
    assert by_id(operator_canonical()["sources"])["fed_g17"]["status"] == "ok"

    recovered = refresh.refresh_macro_canonical(
        snapshot, source_ids=["fed_g17"], fetch=fake_fetch(), today=date(2026, 12, 30), force=True, ttl_hours=0
    )
    assert recovered["fed_g17"].startswith("ok: unchanged")
    assert (snapshot / "fed_g17.json").read_bytes() == before


def test_incomplete_http_body_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Headers(dict):
        def get(self, key: str, default: Any = None) -> Any:
            return super().get(key, default)

    class _Response:
        headers = _Headers({"Content-Length": "12"})

        def geturl(self) -> str:
            return refresh.FED_G17_URL

        def read(self, _n: int) -> bytes:
            return b"short"

        def __enter__(self) -> "_Response":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    monkeypatch.setattr(refresh.urllib.request, "urlopen", lambda *_args, **_kwargs: _Response())
    with pytest.raises(ValueError, match="Incomplete response"):
        refresh.fetch_public(refresh.FED_G17_URL)


def test_failed_fetch_without_cache_keeps_stored_release(snapshot: Path) -> None:
    before = (snapshot / "fed_g17.json").read_bytes()
    for path in (snapshot / refresh.CACHE_DIRNAME).glob("*.json"):
        path.unlink()

    def boom(url: str, body: dict[str, Any] | None = None) -> refresh.Fetched:
        raise TimeoutError(f"blocked {url}")

    results = refresh.refresh_macro_canonical(
        snapshot, source_ids=["fed_g17"], fetch=boom, today=date(2026, 12, 30), force=True, ttl_hours=0
    )
    assert results["fed_g17"].startswith("failed: TimeoutError")
    assert (snapshot / "fed_g17.json").read_bytes() == before
    assert by_id(operator_canonical()["sources"])["fed_g17"]["status"] == "ok"


def test_refresh_command_accepts_force_and_ttl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import refresh_macro_canonical as command

    monkeypatch.setenv(macro.EVIDENCE_DIR_ENV, str(tmp_path / "macro"))
    monkeypatch.setattr(refresh, "fetch_public", fake_fetch())
    assert command.main(["--ttl-hours", "0", "--source", "fed_g17"]) == 0
    assert (tmp_path / "macro" / "fed_g17.json").is_file()
    assert command.main(["--force", "--source", "fed_g17"]) == 0
