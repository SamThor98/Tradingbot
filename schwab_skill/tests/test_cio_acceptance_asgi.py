"""CIO acceptance comparator: every Research Desk and decision-inbox route, in process.

The real dashboard app answers each request twice, once over synthetic evidence
and once over an empty repo root. Both answers are compared with the contract
below. See ``cio_acceptance_world`` for what is synthetic and what is stubbed.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from cio_acceptance_world import (
    AS_OF,
    EARLIER_AS_OF,
    MODE_FIXTURE,
    MODE_MISSING,
    STUDY_FIVE,
    World,
    acceptance_world,
    build_fixture_repo,
    checkout_files,
    load_dashboard_app,
    submissions_dir,
)
from fastapi.testclient import TestClient

DESK = "/api/research-desk"
INBOX = "/api/decision-inbox"
PROBLEM_AS_OF = "not-a-date"
FIVE = ",".join(STUDY_FIVE)
# When a file was fetched, not what it measures. These may be later than as_of.
RETRIEVAL_CLOCKS = frozenset({"retrieved_at", "retrieval_date"})
ABSOLUTE_PATH = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/](?![\\/])|/(?:home|Users|tmp|var)/")

# core.prospective_readiness_adapter calls names from these modules even when
# their import failed, so the route errors until they are in the repo.
PROSPECTIVE_MODULES = (
    "research.edge_issuer_receipt_swarm",
    "research.edge_prospective_outcome_readiness",
)
AUDIT_MODULE = "research.edge_prospective_readiness_audit"


def _absent(*modules: str) -> bool:
    return any(importlib.util.find_spec(name) is None for name in modules)


@dataclass(frozen=True)
class Route:
    """One GET route and what it must answer in each mode. ``None`` means the route has no such field."""

    path: str
    query: tuple[tuple[str, str], ...] = ()
    schema_id: str | None = None
    fixture: tuple[str | None, str | None] = (None, None)
    missing: tuple[str | None, str | None] = (None, None)
    declares_no_order: bool = False

    @property
    def name(self) -> str:
        return self.path.rsplit("/api/", 1)[1].replace("research-desk/", "")

    @property
    def url(self) -> str:
        return self.path.replace("{ticker}", "AAPL")


def _desk(name: str, **kwargs: Any) -> Route:
    query = tuple(kwargs.pop("query", {}).items())
    return Route(f"{DESK}/{name}", query=query, **kwargs)


CUTOFF = {"as_of": AS_OF}
PLAIN = tuple(
    _desk(name)
    for name in (
        "brief",
        "sectors",
        "map",
        "screener",
        "company/{ticker}",
        "earnings",
        "financing",
        "following",
        "notes",
        "library",
        "guide",
    )
)
EVIDENCE = (
    _desk("edge", fixture=("missing", None), missing=("missing", None)),
    _desk(
        "foundations",
        schema_id="research_foundations_v1",
        fixture=("partial", "partial_sources"),
        missing=("unknown", "partial_sources"),
        declares_no_order=True,
    ),
    _desk(
        "source-coverage",
        schema_id="research_source_coverage_v1",
        fixture=("partial", None),
        missing=("unavailable", "data_scope_required"),
    ),
    _desk("driver-studies", query=CUTOFF, fixture=("ok", None), missing=("unknown", "no_measured_exposures")),
    _desk("industry-study", query=CUTOFF, fixture=("ok", None), missing=("failed", "empty_panel")),
    _desk(
        "market-terrain",
        query=CUTOFF,
        schema_id="market_terrain_v1",
        fixture=("ok", None),
        missing=("unavailable", "data_scope_required"),
    ),
    _desk(
        "valuation-prefill",
        query={"ticker": "AAPL", **CUTOFF},
        schema_id="valuation_workbook_sources_v1",
        fixture=("partial", "partial_measured_coverage"),
        missing=("unavailable", "data_scope_required"),
    ),
    _desk(
        "industry-total-return-evidence",
        schema_id="industry_total_return_evidence_v1",
        fixture=("invalid", "sha256_mismatch:manifest.json"),
        missing=("invalid", "locked_artifact_dir_missing"),
    ),
    _desk(
        "data-repair-readiness",
        schema_id="research_data_repair_readiness_v1",
        fixture=("BLOCKED_NOT_QUALIFIED", None),
        missing=("FAIL_CLOSED", "missing_evidence_scope"),
    ),
    _desk(
        "watchlist-market-data",
        query={"tickers": "AAPL,NVDA", **CUTOFF},
        schema_id="research_watchlist_market_data_v1",
        fixture=("ok", None),
        missing=("unavailable", "compact_dir_unverified"),
        declares_no_order=True,
    ),
    _desk(
        "macro-sources",
        query=CUTOFF,
        schema_id="research_macro_sources_v1",
        fixture=("ok", None),
        missing=("unavailable", "evidence_dir_unverified"),
        declares_no_order=True,
    ),
    _desk(
        "cached-screener",
        query=CUTOFF,
        schema_id="research_cached_screener_v1",
        fixture=("ok", None),
        missing=("unavailable", "snapshot_dir_unverified"),
        declares_no_order=True,
    ),
    _desk(
        "company-operating-history",
        query={"ticker": "AAPL", **CUTOFF},
        schema_id="research_company_operating_history_v1",
        fixture=("ok", None),
        missing=("unavailable", "source_scope_unverified"),
    ),
    _desk(
        "relationship-study",
        query={"tickers": FIVE, **CUTOFF},
        schema_id="research_relationship_study_v1",
        fixture=("ok", None),
        missing=("unavailable", "compact_dir_unverified"),
        declares_no_order=True,
    ),
    _desk(
        "tail-risk-evidence",
        query={"tickers": FIVE, **CUTOFF},
        schema_id="research_tail_risk_evidence_v1",
        fixture=("ok", None),
        missing=("unavailable", "compact_dir_unverified"),
        declares_no_order=True,
    ),
    _desk(
        "benchmark-qualification-evidence",
        query=CUTOFF,
        schema_id="research_benchmark_qualification_evidence_v1",
        fixture=("FAIL_CLOSED", "hash_or_source_invalid"),
        missing=("unavailable", "canonical_root_unavailable"),
    ),
)
AUDIT = _desk("prospective-readiness-audit", schema_id="edge_prospective_readiness_audit_v1")
PROSPECTIVE = _desk("prospective-evidence")
DECISION_INBOX = Route(INBOX, declares_no_order=True)
ANSWERING = (*PLAIN, *EVIDENCE, AUDIT, DECISION_INBOX)
ROUTES = (*ANSWERING, PROSPECTIVE)
# Routes that wrap their answer in the readiness envelope and must carry its closed flags.
ENVELOPED = (
    "data-repair-readiness",
    "industry-total-return-evidence",
    "watchlist-market-data",
    "macro-sources",
    "cached-screener",
    "company-operating-history",
    "relationship-study",
    "tail-risk-evidence",
    "benchmark-qualification-evidence",
    "prospective-readiness-audit",
)
POSTS = frozenset({f"{DESK}/notes", f"{DESK}/library", INBOX})

BY_NAME = {route.name: route for route in ROUTES}
FIXED_CUTOFF = (
    "cached-screener",
    "company-operating-history",
    "relationship-study",
    "tail-risk-evidence",
    "benchmark-qualification-evidence",
)
STRICT_QUERY = tuple(name for name in FIXED_CUTOFF if name != "cached-screener")
FLEXIBLE_CUTOFF = (
    "driver-studies",
    "industry-study",
    "market-terrain",
    "valuation-prefill",
    "watchlist-market-data",
    "macro-sources",
)
REQUIRED_CUTOFF = (*FIXED_CUTOFF, "watchlist-market-data", "macro-sources")


@dataclass(frozen=True)
class Answer:
    status_code: int
    body: dict[str, Any]

    @property
    def data(self) -> dict[str, Any]:
        data = self.body.get("data")
        assert isinstance(data, dict), self.body
        return data

    @property
    def verdict(self) -> tuple[Any, Any]:
        return self.data.get("status"), self.data.get("reason")


Ask = Callable[..., Answer]


def _client(world: World) -> TestClient:
    return TestClient(world.app, headers={"X-API-Key": "pytest-operator-key"}, raise_server_exceptions=False)


def _asker(client: TestClient) -> Ask:
    def ask(route: Route, *, drop: tuple[str, ...] = (), extra: str = "", **changes: str) -> Answer:
        query = {k: v for k, v in {**dict(route.query), **changes}.items() if k not in drop}
        response = client.get(f"{route.url}{extra}", params=query or None)
        return Answer(response.status_code, response.json())

    return ask


@dataclass(frozen=True)
class Capture:
    """Answers recorded while a world was up, plus what its guards saw."""

    routes: dict[str, Answer]
    earlier: dict[str, Answer]
    malformed: dict[str, Answer]
    omitted: dict[str, Answer]
    openapi_paths: dict[str, Any]
    order_calls: list[str]
    network_attempts: list[str]


def _capture(world: World) -> Capture:
    ask = _asker(_client(world))
    dated = [BY_NAME[name] for name in (*FIXED_CUTOFF, *FLEXIBLE_CUTOFF)]
    return Capture(
        routes={route.name: ask(route) for route in ROUTES},
        earlier={route.name: ask(route, as_of=EARLIER_AS_OF) for route in dated},
        malformed={route.name: ask(route, as_of=PROBLEM_AS_OF) for route in dated},
        omitted={name: ask(BY_NAME[name], drop=("as_of",)) for name in REQUIRED_CUTOFF},
        openapi_paths=world.app.openapi()["paths"],
        order_calls=world.order_calls,
        network_attempts=world.network_attempts,
    )


@pytest.fixture(scope="module")
def fixture_repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_fixture_repo(tmp_path_factory.mktemp("cio-evidence"))


@pytest.fixture(scope="module")
def captures(fixture_repo: Path, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Capture]:
    load_dashboard_app()
    from webapp.db import engine as harness_engine

    harness_engine.dispose()
    before = checkout_files()
    with acceptance_world(MODE_FIXTURE, tmp_path_factory.mktemp("cio-fixture"), repo=fixture_repo) as world:
        measured = _capture(world)
    with acceptance_world(MODE_MISSING, tmp_path_factory.mktemp("cio-missing")) as world:
        closed = _capture(world)
    assert checkout_files() == before, "a desk route wrote to the checkout"
    return {MODE_FIXTURE: measured, MODE_MISSING: closed}


@pytest.fixture
def writable_world(fixture_repo: Path, tmp_path: Path) -> Iterator[World]:
    """A world over its own copy of the evidence, for tests that write or tamper."""
    repo = tmp_path / "copy" / "repo"
    shutil.copytree(fixture_repo, repo)
    with acceptance_world(MODE_FIXTURE, tmp_path, repo=repo.resolve()) as world:
        yield world


def _walk(value: Any, key: str = "") -> Iterator[tuple[str, Any]]:
    yield key, value
    if isinstance(value, dict):
        for name, child in value.items():
            yield from _walk(child, str(name))
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child, key)


def _tree(root: Path) -> dict[str, tuple[int, int]]:
    files = (path for path in root.rglob("*") if path.is_file())
    return {path.relative_to(root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns) for path in files}


both_modes = pytest.mark.parametrize("mode", [MODE_FIXTURE, MODE_MISSING])


def _each(routes: tuple[Route, ...]) -> Any:
    return pytest.mark.parametrize("route", routes, ids=lambda route: route.name)


def test_harness_engine_is_not_the_checkout_sqlite() -> None:
    load_dashboard_app()
    from webapp.db import engine

    checkout = Path(__file__).resolve().parents[1] / "webapp" / "webapp.db"
    database = engine.url.database
    assert database
    assert Path(str(database)).resolve() != checkout.resolve()


def test_every_desk_and_inbox_route_is_covered(captures: dict[str, Capture]) -> None:
    served = {
        (method, path)
        for path, methods in captures[MODE_FIXTURE].openapi_paths.items()
        if path.startswith(f"{DESK}/") or path == INBOX
        for method in methods
    }
    merged_slice_gets = {
        ("get", f"{DESK}/{name}")
        for name in (
            "alpha-digest",
            "alpha-disposition-evidence",
            "amd-tagged-cash-scopes",
            "annual-cash-conversion",
            "candidate-company-operating-history",
            "company-evidence-universe",
            "company-financing",
            "company-profit-bridge",
            "earnings-calendar",
            "macro-brief",
            "macro-canonical",
            "reconciled-cvx-operating-history",
            "reconciled-net-income-operating-history",
            "reconciled-wmt-operating-history",
            "weekly-stage",
        )
    }
    expected = {("get", route.path) for route in ROUTES} | merged_slice_gets | {("post", path) for path in POSTS}
    assert served == expected


@both_modes
@_each(ANSWERING)
def test_envelope_and_schema(captures: dict[str, Capture], mode: str, route: Route) -> None:
    answer = captures[mode].routes[route.name]
    assert answer.status_code == 200
    assert set(answer.body) == {"ok", "data", "error"}
    assert answer.body["ok"] is True, answer.body["error"]
    assert answer.data.get("schema_id") == route.schema_id


@both_modes
def test_prospective_evidence_answers(captures: dict[str, Capture], mode: str) -> None:
    answer = captures[mode].routes[PROSPECTIVE.name]
    assert answer.status_code == 200
    assert answer.body["ok"] is True, answer.body["error"]


@both_modes
def test_prospective_evidence_never_leaks_a_partial_answer(captures: dict[str, Capture], mode: str) -> None:
    body = captures[mode].routes[PROSPECTIVE.name].body
    if body["ok"] is not True:
        assert body["data"] is None
        assert body["error"]


@_each(EVIDENCE)
def test_fixture_evidence_verdict(captures: dict[str, Capture], route: Route) -> None:
    assert captures[MODE_FIXTURE].routes[route.name].verdict == route.fixture


@_each(EVIDENCE)
def test_missing_evidence_fails_closed(captures: dict[str, Capture], route: Route) -> None:
    answer = captures[MODE_MISSING].routes[route.name]
    assert answer.verdict == route.missing
    assert answer.data.get("status") not in {"ok", "partial", "measured"}


@pytest.mark.parametrize(
    "name",
    [route.name for route in EVIDENCE if route.missing[0] == "unavailable" and route.name != "source-coverage"],
)
def test_unavailable_evidence_is_not_authorized(captures: dict[str, Capture], name: str) -> None:
    data = captures[MODE_MISSING].routes[name].data
    assert data["authorized"] is False
    assert not data.get("rows")
    assert not data.get("measured_count")


@pytest.mark.skipif(not _absent(AUDIT_MODULE), reason="the audit module is present, so this path is not reachable")
@both_modes
def test_readiness_audit_closes_without_its_module(captures: dict[str, Capture], mode: str) -> None:
    answer = captures[mode].routes[AUDIT.name]
    assert answer.verdict == ("unavailable", "prospective_audit_module_unavailable")
    assert answer.data["authorized"] is False


@both_modes
@pytest.mark.parametrize("name", ENVELOPED)
def test_readiness_envelope_claims_nothing(captures: dict[str, Capture], mode: str, name: str) -> None:
    data = captures[mode].routes[name].data
    assert data["research_only"] is True
    assert data["read_only"] is True
    for flag in ("promotion", "alpha_claim", "profitability_claim"):
        assert data[flag] is False, flag
    assert data["qualification"] == ("NOT_CERTIFIED" if name == "data-repair-readiness" else False)


@both_modes
def test_places_order_is_never_true(captures: dict[str, Capture], mode: str) -> None:
    capture = captures[mode]
    answers = {**capture.routes, **{f"{k}@earlier": v for k, v in capture.earlier.items()}}
    claims = [
        (name, key, value)
        for name, answer in answers.items()
        for key, value in _walk(answer.body)
        if key.startswith("places_order") and value is not False
    ]
    assert claims == []


@both_modes
def test_places_order_is_declared_where_expected(captures: dict[str, Capture], mode: str) -> None:
    """Exact on purpose. The routes that omit the flag are listed in the acceptance report."""
    declared = {
        name
        for name, answer in captures[mode].routes.items()
        if isinstance(answer.body["data"], dict) and answer.body["data"].get("places_order") is False
    }
    assert declared == {route.name for route in ROUTES if route.declares_no_order}


@both_modes
def test_nothing_reached_the_network_or_the_order_path(captures: dict[str, Capture], mode: str) -> None:
    assert captures[mode].network_attempts == []
    assert captures[mode].order_calls == []


@both_modes
def test_no_answer_leaks_an_absolute_path(captures: dict[str, Capture], mode: str) -> None:
    leaks = {
        name: match.group(0)
        for name, answer in captures[mode].routes.items()
        for _, value in _walk(answer.body)
        if isinstance(value, str) and (match := ABSOLUTE_PATH.search(value))
    }
    assert leaks == {}


@pytest.mark.parametrize("name", FLEXIBLE_CUTOFF)
def test_as_of_is_echoed_and_bounds_the_evidence(captures: dict[str, Capture], name: str) -> None:
    data = captures[MODE_FIXTURE].earlier[name].data
    assert data["as_of"] == EARLIER_AS_OF
    late = [
        (key, value)
        for key, value in _walk(data)
        if isinstance(value, str)
        and re.match(r"\d{4}-\d{2}-\d{2}", value)
        and value[:10] > EARLIER_AS_OF
        and key not in RETRIEVAL_CLOCKS
    ]
    assert late == []


@pytest.mark.parametrize("name", FIXED_CUTOFF)
def test_fixed_cutoff_routes_refuse_another_date(captures: dict[str, Capture], name: str) -> None:
    answer = captures[MODE_FIXTURE].earlier[name]
    assert answer.verdict == ("invalid", "as_of_must_be_fixed_cutoff")
    assert answer.data["as_of"] == EARLIER_AS_OF


@both_modes
@pytest.mark.parametrize("name", (*FIXED_CUTOFF, *FLEXIBLE_CUTOFF))
def test_malformed_as_of_is_never_measured(captures: dict[str, Capture], mode: str, name: str) -> None:
    answer = captures[mode].malformed[name]
    assert answer.status_code == 200
    if answer.body["ok"] is not True:
        assert answer.body["data"] is None
        assert answer.body["error"].startswith("as_of must be an")
        return
    assert answer.data["status"] in {"invalid", "unavailable"}
    assert not answer.data.get("rows")


@pytest.mark.parametrize("name", FIXED_CUTOFF)
def test_fixed_cutoff_routes_drop_a_malformed_as_of(captures: dict[str, Capture], name: str) -> None:
    answer = captures[MODE_FIXTURE].malformed[name]
    assert answer.verdict == ("invalid", "invalid_as_of")
    assert answer.data["as_of"] is None


@both_modes
@pytest.mark.parametrize("name", REQUIRED_CUTOFF)
def test_required_as_of_cannot_be_omitted(captures: dict[str, Capture], mode: str, name: str) -> None:
    assert captures[mode].omitted[name].status_code == 422


def test_strict_routes_refuse_extra_and_repeated_query_keys(writable_world: World) -> None:
    ask = _asker(_client(writable_world))
    for name in STRICT_QUERY:
        route = BY_NAME[name]
        assert ask(route, data_dir="elsewhere").verdict == ("invalid", "unexpected_query_parameter"), name
        doubled = [*route.query, ("as_of", EARLIER_AS_OF)]
        response = _client(writable_world).get(route.url, params=doubled)
        assert response.json()["data"]["reason"] == "unexpected_query_parameter", name


def test_unreviewed_tickers_are_rejected(writable_world: World) -> None:
    ask = _asker(_client(writable_world))
    for name, key in (
        ("company-operating-history", "ticker"),
        ("relationship-study", "tickers"),
        ("tail-risk-evidence", "tickers"),
    ):
        assert ask(BY_NAME[name], **{key: "ZZZZ"}).verdict == ("rejected", "ticker_not_reviewed"), name


def test_tampered_evidence_is_refused(writable_world: World) -> None:
    """One changed byte in any pinned file closes the route that reads it."""
    ask = _asker(_client(writable_world))
    evidence = writable_world.evidence
    price_file = writable_world.compact / "eod" / "NVDA.csv"
    submissions = next(submissions_dir(writable_world.repo).glob("CIK*.json"))
    for name, path in (
        ("relationship-study", price_file),
        ("tail-risk-evidence", price_file),
        ("macro-sources", next((evidence / "macro_evidence" / "csv").glob("*.csv"))),
        ("cached-screener", evidence / "screener" / "snapshot.json"),
        ("company-operating-history", submissions),
    ):
        route = BY_NAME[name]
        original = path.read_bytes()
        assert ask(route).data["status"] == "ok", name
        path.write_bytes(original[:-2] + b" " + original[-1:])
        writable_world.clear_caches()
        tampered = ask(route)
        path.write_bytes(original)
        writable_world.clear_caches()
        assert tampered.data["status"] != "ok", (name, tampered.verdict)
        assert ask(route).data["status"] == "ok", name


@pytest.mark.raw_auth
def test_every_route_requires_the_operator_key(writable_world: World) -> None:
    anonymous = TestClient(writable_world.app, raise_server_exceptions=False)
    wrong = TestClient(writable_world.app, headers={"X-API-Key": "wrong"}, raise_server_exceptions=False)
    before = _tree(writable_world.skill_dir)
    for client in (anonymous, wrong):
        for route in ROUTES:
            assert client.get(route.url, params=dict(route.query)).status_code == 401, route.name
        for path in POSTS:
            assert client.post(path, json={}).status_code == 401, path
    assert _tree(writable_world.skill_dir) == before


def test_records_are_saved_in_the_workspace_and_place_no_order(writable_world: World) -> None:
    client = _client(writable_world)
    before = _tree(writable_world.repo)

    note = client.post(f"{DESK}/notes", json={"column": "observation", "body": "acceptance note", "ticker": "AAPL"})
    upload = client.post(f"{DESK}/library", params={"filename": "acceptance.txt"}, content=b"acceptance library text")
    decision = client.post(INBOX, json={"ticker": "AAPL", "action": "watch", "note": "acceptance decision"})
    for response in (note, upload, decision):
        assert response.status_code == 200
        assert response.json()["ok"] is True, response.json()

    written = {name for name, stamp in _tree(writable_world.repo).items() if before.get(name) != stamp}
    assert written
    assert all(name.startswith("schwab_skill/") for name in written)
    assert "acceptance note" in client.get(f"{DESK}/notes").text
    assert "acceptance.txt" in client.get(f"{DESK}/library").text
    inbox = client.get(INBOX).json()["data"]
    assert inbox["places_order"] is False
    assert "acceptance decision" in json.dumps(inbox)
    for response in (note, upload, decision):
        assert all(value is False for key, value in _walk(response.json()) if key.startswith("places_order"))
    assert writable_world.order_calls == []
    assert writable_world.network_attempts == []


def test_a_recorded_decision_leaves_the_pending_trade_alone(writable_world: World) -> None:
    from webapp import db as webapp_db
    from webapp.models import PendingTrade

    client = _client(writable_world)
    for action in ("acknowledge", "defer", "challenge", "watch", "pass"):
        body = {"ticker": "AAPL", "action": action, "note": f"acceptance {action}", "challenge": "what would change it"}
        assert client.post(INBOX, json=body).json()["ok"] is True, action
    with webapp_db.SessionLocal() as db:
        trades = [(trade.id, trade.ticker, trade.qty, trade.status) for trade in db.query(PendingTrade)]
    assert trades == [("acceptance-1", "AAPL", 1, "pending")]
    assert writable_world.order_calls == []


def test_refused_records_write_nothing(writable_world: World) -> None:
    client = _client(writable_world)
    before = _tree(writable_world.repo)
    refused = (
        client.post(INBOX, json={"ticker": "AAPL", "action": "buy", "note": "not a decision-inbox action"}),
        client.post(f"{DESK}/notes", json={"column": "elsewhere", "body": "unknown column"}),
        client.post(f"{DESK}/library", params={"filename": "payload.exe"}, content=b"MZ"),
    )
    for response in refused:
        assert response.status_code == 200
        assert response.json()["ok"] is False
        assert response.json()["error"]
    assert client.post(INBOX, json={"ticker": "AAPL", "action": "watch"}).status_code == 422
    assert _tree(writable_world.repo) == before


@pytest.mark.xfail(
    reason="repo defect: /api/sectors adds its done callback while holding the lock that callback needs",
    strict=True,
)
def test_sectors_survives_an_instant_heatmap(monkeypatch: pytest.MonkeyPatch) -> None:
    """The browser matrix found this: a heatmap that finishes at once hangs the route for good."""
    main = load_dashboard_app()

    class InstantExecutor:
        def submit(self, _compute: Callable[[], Any]) -> Future[Any]:
            done: Future[Any] = Future()
            done.set_result({"rows": []})
            return done

    lock = threading.Lock()
    monkeypatch.setattr(main, "_sectors_lock", lock)
    monkeypatch.setattr(main, "_sectors_future", None)
    monkeypatch.setattr(main, "_sectors_cache", {"data": None, "at": None})
    monkeypatch.setattr(main, "_sectors_executor", InstantExecutor())
    request = threading.Thread(target=main.sectors, daemon=True)
    request.start()
    request.join(2)
    hung = request.is_alive()
    if hung:
        lock.release()  # free the stuck thread so it does not outlive the test
        request.join(5)
    assert not hung
