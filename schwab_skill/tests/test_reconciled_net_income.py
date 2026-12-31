"""Reconciled net income: engine, reviewed pins, and routes. No network and no .env."""

from __future__ import annotations

import copy
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import reconciled_net_income as rni
from webapp.routes import research_reconciled_net_income as routes

SKILL_DIR = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures" / "reconciled_net_income"
AS_OF = "2026-12-29"
M = 1_000_000

Pin = dict[str, Any]


def _fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def pin() -> Pin:
    return _fixture("synthetic_pin.json")


@pytest.fixture(autouse=True)
def _default_pin_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(rni.PIN_DIR_ENV, raising=False)


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(routes.operator_router)
    return TestClient(app)


def _fact(pin: Pin, start: str, end: str) -> dict[str, Any]:
    return next(f for f in pin["facts"] if (f["line_id"], f["start"], f["end"]) == ("net_income", start, end))


def _get(client: TestClient, path: str, **params: str) -> dict[str, Any]:
    response = client.get(path, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    return body["data"]


# --- engine -----------------------------------------------------------------


def test_engine_output_matches_the_payload_the_ui_tests_use(pin: Pin) -> None:
    assert rni.reconcile_pin(pin) == _fixture("synthetic_payload.json")


def test_reconciled_quarter_cites_accession_section_and_period(pin: Pin) -> None:
    payload = rni.reconcile_pin(pin)
    assert (payload["status"], payload["reason"], payload["as_of"]) == ("ok", None, AS_OF)
    point = payload["quarters"][1]["net_income"]
    assert (point["value"], point["statement_value"], point["companyfacts_value"]) == (120 * M, 120 * M, 120 * M)
    assert point["difference"] == 0
    citation = point["citation"]
    assert citation["accession"] == "0000000000-25-000003"
    assert citation["section"] == "Consolidated Statements of Income"
    assert citation["period"] == {"start": "2025-07-01", "end": "2025-09-30"}


def test_q4_is_annual_minus_three_quarters_with_its_work_shown(pin: Pin) -> None:
    point = rni.reconcile_pin(pin)["quarters"][0]["net_income"]
    assert (point["status"], point["derived"], point["value"]) == ("reconciled", True, 130 * M)
    assert point["derivation"]["first_three_sum"] == point["derivation"]["nine_month"]["value"] == 330 * M


def test_mismatch_serves_no_value_and_blocks_q4(pin: Pin) -> None:
    _fact(pin, "2025-04-01", "2025-06-30")["companyfacts_value"] = 111 * M
    payload = rni.reconcile_pin(pin)
    q4, _, q2, _ = [quarter["net_income"] for quarter in payload["quarters"]]
    assert (q2["status"], q2["value"], q2["difference"]) == ("mismatch", None, -M)
    assert (q4["status"], q4["value"]) == ("mismatch", None)
    assert (payload["status"], payload["reason"]) == ("partial", "filing_and_companyfacts_differ")


def test_q4_closes_when_three_quarters_miss_the_nine_month_total(pin: Pin) -> None:
    nine_month = _fact(pin, "2025-01-01", "2025-09-30")
    nine_month["statement_value"] = nine_month["companyfacts_value"] = 331 * M
    q4 = rni.reconcile_pin(pin)["quarters"][0]["net_income"]
    assert (q4["status"], q4["value"]) == ("unavailable", None)
    assert q4["reason"] == "first_three_quarters_do_not_match_nine_month_total"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda pin: pin["filings"][0].update(sha256=None), "original_filing_not_fetched"),
        (lambda pin: None, "line_not_printed_in_filing"),
    ],
)
def test_missing_statement_value_is_unavailable(pin: Pin, change: Callable[[Pin], None], reason: str) -> None:
    _fact(pin, "2025-01-01", "2025-03-31")["statement_value"] = None
    change(pin)
    payload = rni.reconcile_pin(pin)
    for point in (payload["quarters"][3]["net_income"], payload["quarters"][0]["net_income"]):
        assert (point["status"], point["reason"], point["value"]) == ("unavailable", reason, None)
    assert payload["counts"] == {"reconciled": 2, "xbrl_only": 0, "mismatch": 0, "unavailable": 2}


def test_pin_without_filing_text_never_claims_a_match(pin: Pin) -> None:
    pin["statement_text_available"] = False
    for fact in pin["facts"]:
        fact.update(statement_value=None, caption=None, section=None)
    payload = rni.reconcile_pin(pin)
    assert payload["counts"]["xbrl_only"] == 4
    assert (payload["status"], payload["reason"]) == ("partial", rni.NO_STATEMENT_TEXT)
    citation = payload["quarters"][1]["net_income"]["citation"]
    assert (citation["section"], citation["section_reason"]) == (None, "statement_section_not_verified")


def test_statement_amounts_without_a_hashed_filing_never_reconcile(pin: Pin) -> None:
    for filing in pin["filings"]:
        filing["sha256"] = None
    payload = rni.reconcile_pin(pin)
    assert (payload["ok"], payload["status"], payload["counts"]["reconciled"]) == (False, "unavailable", 0)
    assert payload["quarters"][1]["net_income"]["reason"] == "original_filing_not_fetched"
    assert payload["quarters"][1]["net_income"]["value"] is None


def test_comparison_mismatch_is_not_reported_as_ok(pin: Pin) -> None:
    fact = next(f for f in pin["facts"] if f["line_id"] == "parent_net_income" and f["start"] == "2025-07-01")
    fact["companyfacts_value"] += 1
    payload = rni.reconcile_pin(pin)
    assert payload["counts"]["reconciled"] == 4
    assert (payload["ok"], payload["status"], payload["reason"]) == (True, "partial", "comparison_line_differs")
    point = payload["quarters"][1]["comparisons"]["parent_net_income"]
    assert (point["status"], point["value"]) == ("mismatch", None)


def test_no_usable_quarter_closes_the_whole_view(pin: Pin) -> None:
    pin["facts"] = []
    payload = rni.reconcile_pin(pin)
    assert (payload["ok"], payload["status"]) == (False, "unavailable")
    assert payload["reason"] == "no_quarter_could_be_reconciled"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (lambda pin: pin.update(schema_id="other"), "pin_schema_invalid"),
        (lambda pin: pin.pop("facts"), "pin_schema_invalid"),
        (lambda pin: pin["filings"][3].update(filed="2026-12-30"), "filing_after_cutoff"),
        (lambda pin: pin["filings"].append(pin["filings"][0]), "pin_duplicate_filing"),
        (lambda pin: pin["lines"].reverse(), "pin_lines_invalid"),
        (lambda pin: pin["facts"].append(pin["facts"][0]), "pin_facts_invalid"),
        (lambda pin: pin["facts"][0].update(statement_value=1.5), "pin_facts_invalid"),
        (lambda pin: pin["facts"][0].update(section=None), "pin_facts_invalid"),
        (lambda pin: pin["facts"][0].update(caption=""), "pin_facts_invalid"),
        (lambda pin: pin.update(statement_text_available=False), "pin_facts_invalid"),
        (lambda pin: pin.update(statement_text_available="false"), "pin_schema_invalid"),
        (lambda pin: pin["quarters"].reverse(), "pin_quarters_invalid"),
        (lambda pin: pin["quarters"][0]["legs"].pop(), "pin_quarters_invalid"),
    ],
)
def test_malformed_pin_is_rejected(pin: Pin, change: Callable[[Pin], object], reason: str) -> None:
    change(pin)
    with pytest.raises(rni.PinError, match=f"^{reason}$"):
        rni.reconcile_pin(pin)


# --- reviewed pins ----------------------------------------------------------


@pytest.mark.parametrize(
    ("ticker", "status", "counts", "fy2025_q4"),
    [
        ("CAT", "partial", (11, 0, 0, 1), 2_401 * M),
        ("AVGO", "ok", (12, 0, 0, 0), None),
        ("WMT", "ok", (12, 0, 0, 0), None),
        ("CVX", "partial", (0, 12, 0, 0), 2_770 * M),
    ],
)
def test_reviewed_pins_load_and_reconcile(
    ticker: str, status: str, counts: tuple[int, ...], fy2025_q4: int | None
) -> None:
    payload = rni.assemble_reconciled_net_income(ticker, AS_OF)
    assert (payload["ok"], payload["status"], payload["quarter_count"]) == (True, status, 12)
    assert tuple(payload["counts"][key] for key in ("reconciled", "xbrl_only", "mismatch", "unavailable")) == counts
    for quarter in payload["quarters"]:
        for point in (quarter["net_income"], *quarter["comparisons"].values()):
            assert point["citation"]["accession"]
            assert point["citation"]["period"]["end"] == quarter["end"]
            if point["status"] == "reconciled":
                assert point["citation"]["section"]
    if fy2025_q4 is not None:
        q4 = next(q for q in payload["quarters"] if q["end"] == "2025-12-31")
        assert q4["net_income"]["value"] == fy2025_q4


def test_cat_2023_q4_stays_unavailable_until_the_originals_are_fetched() -> None:
    payload = rni.assemble_reconciled_net_income("CAT", AS_OF)
    q4 = next(q for q in payload["quarters"] if q["end"] == "2023-12-31")["net_income"]
    assert (q4["status"], q4["reason"], q4["value"]) == ("unavailable", "original_filing_not_fetched", None)


def test_env_override_wins_and_a_missing_pin_closes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(rni.PIN_DIR_ENV, str(tmp_path))
    payload = rni.assemble_reconciled_net_income("CAT", AS_OF)
    assert (payload["ok"], payload["status"], payload["reason"]) == (False, "unavailable", "pin_missing")
    assert (payload["quarters"], payload["as_of"]) == ([], AS_OF)

    shutil.copy(rni.DEFAULT_PIN_DIR / "cat.v1.json", tmp_path)
    assert rni.assemble_reconciled_net_income("CAT", AS_OF)["ok"] is True


def test_altered_or_unreadable_pin_closes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(rni.PIN_DIR_ENV, str(tmp_path))
    target = tmp_path / "wmt.v1.json"
    altered = json.loads((rni.DEFAULT_PIN_DIR / "wmt.v1.json").read_text(encoding="utf-8"))
    altered["facts"][0]["statement_value"] += 1
    for text, reason in (
        (json.dumps(altered), "pin_content_mismatch"),
        ("{", "pin_unreadable"),
        ("[]", "pin_unreadable"),
        (" " * (rni.MAX_PIN_BYTES + 1), "pin_too_large"),
    ):
        target.write_text(text, encoding="utf-8")
        assert rni.assemble_reconciled_net_income("WMT", AS_OF)["reason"] == reason


def test_pin_hash_ignores_line_endings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    text = (rni.DEFAULT_PIN_DIR / "avgo.v1.json").read_text(encoding="utf-8")
    monkeypatch.setenv(rni.PIN_DIR_ENV, str(tmp_path))
    for newline in ("\n", "\r\n"):
        (tmp_path / "avgo.v1.json").write_text(text, encoding="utf-8", newline=newline)
        assert rni.assemble_reconciled_net_income("AVGO", AS_OF)["ok"] is True


# --- routes -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "ticker"),
    [
        (routes.NET_INCOME_PATH, "CAT"),
        (routes.NET_INCOME_PATH, "AVGO"),
        (routes.WMT_PATH, "WMT"),
        (routes.CVX_PATH, "CVX"),
    ],
)
def test_route_serves_its_reviewed_ticker(client: TestClient, path: str, ticker: str) -> None:
    data = _get(client, path, ticker=ticker, as_of=AS_OF)
    assert data == rni.assemble_reconciled_net_income(ticker, AS_OF)
    assert (data["read_only"], data["research_only"], data["promotion"]) == (True, True, False)
    assert (data["pit_certified"], data["backtest_eligible"], data["recommendation"]) == (False, False, None)
    assert not re.search(r"[A-Za-z]:[\\/](?!/)|TradingBot", json.dumps(data))


def test_route_defaults_to_the_reviewed_cutoff(client: TestClient) -> None:
    assert _get(client, routes.WMT_PATH, ticker="wmt")["as_of"] == AS_OF


@pytest.mark.parametrize(
    ("query", "status", "reason"),
    [
        ("ticker=WMT", "rejected", "ticker_not_reviewed"),
        ("ticker=%3Cscript%3E", "rejected", "ticker_not_reviewed"),
        ("", "invalid", "unexpected_query_parameter"),
        ("ticker=CAT&ticker=AVGO", "invalid", "unexpected_query_parameter"),
        ("ticker=CAT&path=secret", "invalid", "unexpected_query_parameter"),
        ("ticker=CAT&as_of=2026-02-30", "invalid", "invalid_as_of"),
        ("ticker=CAT&as_of=20261229", "invalid", "invalid_as_of"),
        ("ticker=CAT&as_of=2026-12-28", "invalid", "as_of_not_reviewed_cutoff"),
    ],
)
def test_route_rejects_bad_queries_without_reading_a_pin(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, query: str, status: str, reason: str
) -> None:
    monkeypatch.setattr(rni, "load_pin", lambda ticker: pytest.fail("pin was read"))
    response = client.get(f"{routes.NET_INCOME_PATH}?{query}")
    data = response.json()["data"]
    assert (data["ok"], data["status"], data["reason"]) == (False, status, reason)
    assert (data["quarters"], data["reviewed_as_of"]) == ([], AS_OF)
    assert "script" not in response.text and "secret" not in response.text


def test_route_hides_unexpected_errors(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(ticker: str, as_of: str) -> dict[str, Any]:
        raise RuntimeError("private detail")

    monkeypatch.setattr(routes, "assemble_reconciled_net_income", _boom)
    body = client.get(routes.CVX_PATH, params={"ticker": "CVX"}).json()
    assert body["ok"] is False
    assert "private detail" not in json.dumps(body)


def test_routes_are_get_only(client: TestClient) -> None:
    for path in routes.ROUTE_TICKERS:
        assert client.post(path).status_code == 405


@pytest.mark.raw_auth
def test_routes_require_the_operator_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEB_API_KEY", "expected-key")
    for path in routes.ROUTE_TICKERS:
        assert client.get(path).status_code == 401


def test_local_app_mounts_the_router_and_saas_does_not() -> None:
    from webapp.main import app

    assert set(routes.ROUTE_TICKERS) <= set(app.openapi()["paths"])
    for name in ("main_saas.py", "tenant_dashboard.py"):
        assert "reconciled_net_income" not in (SKILL_DIR / "webapp" / name).read_text(encoding="utf-8")


def test_runtime_code_has_no_sibling_paths() -> None:
    for source in (rni.__file__, routes.__file__):
        text = Path(str(source)).read_text(encoding="utf-8")
        assert "sys.path" not in text
        assert not re.search(r"[A-Z]:[\\/]", text)


def test_engine_does_not_change_its_input(pin: Pin) -> None:
    before = copy.deepcopy(pin)
    rni.reconcile_pin(pin)
    assert pin == before
