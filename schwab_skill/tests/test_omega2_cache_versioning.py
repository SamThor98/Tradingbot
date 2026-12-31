"""Content-based asset versioning, snapshot methodology, and the order env interlock."""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from pathlib import Path
from urllib.parse import urljoin

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import env_overrides
from env_overrides import (
    EnvOverrideActive,
    active_env_overrides,
    order_env_lease,
    research_env_scope,
    temporary_env,
)
from webapp import runtime_identity as rid
from webapp import static_assets as sa

STATIC = Path(__file__).resolve().parents[1] / "webapp" / "static"


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def source_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name in rid._DEPLOY_ENV:
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "repo"
    (root / "core").mkdir(parents=True)
    (root / "webapp" / "static" / "panels").mkdir(parents=True)
    (root / "signal_scanner.py").write_text("X = 1\n", encoding="utf-8")
    (root / "backtest.py").write_text("Y = 1\n", encoding="utf-8")
    (root / "core" / "scoring.py").write_text("Z = 1\n", encoding="utf-8")
    (root / "webapp" / "main.py").write_text("M = 1\n", encoding="utf-8")
    static = root / "webapp" / "static"
    (static / "app.js").write_text('import { a } from "./panels/a.js";\n', encoding="utf-8")
    (static / "panels" / "a.js").write_text("export const a = 1;\n", encoding="utf-8")
    (static / "styles.css").write_text('@import "base.css";\n', encoding="utf-8")
    (static / "base.css").write_text("body {}\n", encoding="utf-8")
    (static / "page.html").write_text(
        '<html><head><link rel="stylesheet" href="/static/styles.css"></head>'
        '<body><script type="module" src="/static/app.js?v=__APP_VERSION__"></script></body></html>',
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "init")
    return root


def _bump(path: Path, text: str) -> None:
    before = path.stat().st_mtime_ns
    path.write_text(text, encoding="utf-8")
    os.utime(path, ns=(before + 5_000_000_000, before + 5_000_000_000))


def test_nested_module_edit_changes_version_under_same_sha(source_tree: Path) -> None:
    static = source_tree / "webapp" / "static"
    first_identity = rid.build_runtime_identity(source_tree)
    first = sa.AssetManifestCache(static, first_identity).refresh()
    assert first_identity.source_state == "committed"

    _bump(static / "panels" / "a.js", "export const a = 2;\n")
    second_identity = rid.build_runtime_identity(source_tree)
    second = sa.AssetManifestCache(static, second_identity).refresh()

    assert second_identity.revision == first_identity.revision
    assert second_identity.source_state == "working_tree"
    assert second_identity.changed_static == 1
    assert second.version != first.version
    assert "-dirty-" in second.version
    assert second.import_map()["imports"]["/static/panels/a.js"].endswith(second.version)


def test_manifest_rehashes_only_changed_files(source_tree: Path) -> None:
    static = source_tree / "webapp" / "static"
    cache = sa.AssetManifestCache(static, rid.build_runtime_identity(source_tree))
    first = cache.refresh()
    computed = cache.hashes_computed
    assert cache.refresh() is first
    assert cache.hashes_computed == computed
    _bump(static / "app.js", 'import { a } from "./panels/a.js";\n// edit\n')
    second = cache.refresh()
    assert cache.hashes_computed == computed + 1
    assert second.version != first.version


def test_backend_identity_distinguishes_working_tree(source_tree: Path) -> None:
    clean = rid.build_runtime_identity(source_tree)
    (source_tree / "core" / "scoring.py").write_text("Z = 2\n", encoding="utf-8")
    drift = rid.backend_drift(clean)
    assert drift["restart_required"] is True
    assert drift["changed_files"] == ["core/scoring.py"]
    dirty = rid.build_runtime_identity(source_tree)
    assert dirty.revision == clean.revision
    assert dirty.backend_tree != clean.backend_tree
    assert dirty.source_state == "working_tree"
    assert "+dirty." in dirty.source_identity
    assert dirty.methodology["scan"] != clean.methodology["scan"]
    assert dirty.methodology["backtest_hub"] == clean.methodology["backtest_hub"]


def test_backend_change_moves_asset_version(source_tree: Path) -> None:
    static = source_tree / "webapp" / "static"
    first = sa.AssetManifestCache(static, rid.build_runtime_identity(source_tree)).refresh()
    (source_tree / "webapp" / "main.py").write_text("M = 2\n", encoding="utf-8")
    second = sa.AssetManifestCache(static, rid.build_runtime_identity(source_tree)).refresh()
    assert first.assets_tree == second.assets_tree
    assert first.build != second.build


def test_methodology_stamp_and_read_only_description(source_tree: Path) -> None:
    identity = rid.build_runtime_identity(source_tree)
    stamp = rid.methodology_stamp("backtest", overrides={"EXIT_MANAGER_MODE": "off"}, identity=identity)
    assert stamp["override_keys"] == ["EXIT_MANAGER_MODE"]
    assert "off" not in json.dumps(stamp)
    assert rid.describe_methodology({"methodology": stamp}, "backtest", identity)["status"] == "current"

    legacy = {"total_trades": 3}
    assert rid.describe_methodology(legacy, "backtest", identity)["status"] == "unstamped"
    assert legacy == {"total_trades": 3}

    (source_tree / "backtest.py").write_text("Y = 2\n", encoding="utf-8")
    newer = rid.build_runtime_identity(source_tree)
    assert rid.describe_methodology({"methodology": stamp}, "backtest", newer)["status"] == "superseded"
    assert rid.derived_cache_is_current({"tree": identity.backend_tree}, newer) is False
    assert rid.derived_cache_is_current({"tree": newer.backend_tree}, newer) is True


def test_static_mount_versions_html_and_css_imports(source_tree: Path) -> None:
    static = source_tree / "webapp" / "static"
    app = FastAPI()
    app.mount("/static", sa.NoCacheStaticFiles(directory=static))
    client = TestClient(app)
    page = client.get("/static/page.html")
    version = page.headers["x-asset-version"]
    assert "__APP_VERSION__" not in page.text
    assert f"/static/styles.css?v={version}" in page.text
    assert page.text.index('type="importmap"') < page.text.index('type="module"')
    css = client.get("/static/styles.css")
    assert f"/static/base.css?v={version}" in css.text
    assert client.get("/static/styles.css", headers={"If-None-Match": css.headers["etag"]}).status_code == 304
    js = client.get(f"/static/app.js?v={version}")
    assert "no-cache" in js.headers["cache-control"]


def _import_map(html: str) -> dict[str, str]:
    maps = re.findall(r'<script type="importmap">(.*?)</script>', html, re.DOTALL)
    assert len(maps) == 1
    return json.loads(maps[0])["imports"]


def test_dashboard_modules_have_single_identity() -> None:
    response = sa.render_dashboard_html(STATIC / "index.html")
    html = response.body.decode("utf-8")
    version = response.headers["x-asset-version"]
    for token in ("__APP_VERSION__", "__ASSET_IMPORT_MAP__", "__RUNTIME_IDENTITY_JSON__"):
        assert token not in html
    assert html.index('type="importmap"') < html.index('type="module"')
    imports = _import_map(html)

    identities: dict[str, set[str]] = {}

    def record(url: str) -> None:
        resolved = imports.get(url, url)
        identities.setdefault(resolved.split("?", 1)[0], set()).add(resolved)

    for src in re.findall(r'<script src="(/static/[^"]+)" type="module"', html):
        identities.setdefault(src.split("?", 1)[0], set()).add(src)
    for spec in re.findall(r'from "(/static/[^"]+)"', html):
        record(spec)

    spec_re = re.compile(
        r"""(?:^|[;\s])(?:import|export)\s[^;]*?from\s*["']([^"']+)["']|import\(\s*["']([^"']+)["']\s*\)|^\s*import\s*["']([^"']+)["']""",
        re.MULTILINE,
    )
    for path in STATIC.rglob("*.js"):
        rel = path.relative_to(STATIC).as_posix()
        if rel.startswith("vendor/"):
            continue
        base = imports[f"/static/{rel}"]
        raw_js = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", path.read_text(encoding="utf-8"))
        for match in spec_re.finditer(raw_js):
            spec = next(group for group in match.groups() if group)
            if spec.startswith((".", "/static/")):
                record(urljoin(base, spec))

    assert "/static/panels/governmentNews.js" in identities
    assert "/static/panels/scanStudio.js" in identities
    duplicated = {key: urls for key, urls in identities.items() if len(urls) > 1}
    assert duplicated == {}
    for key, urls in identities.items():
        assert urls == {f"{key}?v={version}"}, key

    identity_match = re.search(r'id="runtimeIdentity">(.*?)</script>', html)
    assert identity_match is not None
    identity = json.loads(identity_match.group(1))
    assert identity["asset_version"] == version
    assert identity["backend_tree"] == rid.runtime_identity().backend_tree


def test_no_service_worker_registered() -> None:
    for path in STATIC.rglob("*.js"):
        if "vendor" in path.parts:
            continue
        assert "serviceWorker" not in path.read_text(encoding="utf-8"), path


def test_overlapping_overrides_restore_original(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMEGA2_OVERLAP", "base")
    a_in, b_in, a_out = threading.Event(), threading.Event(), threading.Event()

    def first() -> None:
        with temporary_env({"OMEGA2_OVERLAP": "a"}):
            a_in.set()
            b_in.wait(5)
        a_out.set()

    thread = threading.Thread(target=first)
    thread.start()
    assert a_in.wait(5)
    with temporary_env({"OMEGA2_OVERLAP": "b"}):
        b_in.set()
        assert a_out.wait(5)
        assert os.environ["OMEGA2_OVERLAP"] == "b"
    thread.join(5)
    assert os.environ["OMEGA2_OVERLAP"] == "base"
    assert active_env_overrides() == []


def test_override_waits_for_order_lease(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMEGA2_LEASE", "base")
    entered = threading.Event()

    def research() -> None:
        with temporary_env({"OMEGA2_LEASE": "research"}):
            entered.set()

    thread = threading.Thread(target=research)
    with order_env_lease() as refusal:
        assert refusal is None
        thread.start()
        assert not entered.wait(0.2)
        assert os.environ["OMEGA2_LEASE"] == "base"
        with pytest.raises(EnvOverrideActive):
            with temporary_env({"OMEGA2_LEASE": "nested"}):
                pass
    thread.join(5)
    assert entered.is_set()
    assert os.environ["OMEGA2_LEASE"] == "base"


def test_order_lease_refuses_during_override() -> None:
    with temporary_env({"OMEGA2_SECRETISH": "do-not-echo"}):
        with order_env_lease() as refusal:
            assert refusal is not None
            assert "OMEGA2_SECRETISH" in refusal
            assert "do-not-echo" not in refusal
    with research_env_scope("local_backtest"):
        with order_env_lease() as refusal:
            assert refusal is not None and "local_backtest" in refusal
    with temporary_env({}):
        with order_env_lease() as refusal:
            assert refusal is None
    assert env_overrides._leases == {}


@pytest.fixture
def dashboard(monkeypatch: pytest.MonkeyPatch):
    from webapp import main as webapp_main
    from webapp.db import Base
    from webapp.models import User

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    db = factory()
    db.add(User(id=webapp_main.LOCAL_DASHBOARD_USER_ID, email=None, auth_provider="local_dashboard"))
    db.commit()
    db.close()

    def override_db():
        session = factory()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setenv("WEB_API_KEY", "omega2-cache-key")
    monkeypatch.delenv("LIVE_TRADING_KILL_SWITCH", raising=False)
    monkeypatch.setattr(webapp_main, "SessionLocal", factory)
    monkeypatch.setattr(webapp_main, "_audit_event", lambda *_a, **_k: None)
    webapp_main.app.dependency_overrides[webapp_main.get_db] = override_db
    client = TestClient(webapp_main.app)
    client.headers["X-API-Key"] = "omega2-cache-key"
    try:
        yield webapp_main, client, factory
    finally:
        webapp_main.app.dependency_overrides.pop(webapp_main.get_db, None)


def _stage(webapp_main, factory) -> str:
    from webapp.models import PendingTrade

    db = factory()
    db.add(
        PendingTrade(
            id="omega2trade",
            user_id=webapp_main.LOCAL_DASHBOARD_USER_ID,
            ticker="AAPL",
            qty=1,
            price=100.0,
            status="pending",
            signal_json="{}",
        )
    )
    db.commit()
    db.close()
    return "omega2trade"


def test_approve_refuses_while_override_active(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp.models import PendingTrade

    webapp_main, client, factory = dashboard
    calls: list[dict] = []

    def _stub_place_order(**kw: object) -> str:
        calls.append(kw)
        return "stubbed"

    monkeypatch.setattr(webapp_main, "place_order", _stub_place_order)
    trade_id = _stage(webapp_main, factory)
    url = f"/api/trades/{trade_id}/approve?confirm_live=true"

    with temporary_env({"EXIT_MANAGER_MODE": "off"}):
        wrong = client.post(url, json={"typed_ticker": "MSFT"}).json()
        assert wrong["ok"] is False and "typed_ticker" in wrong["error"]
        blocked = client.post(url, json={"typed_ticker": "AAPL"}).json()
    assert blocked["ok"] is False
    assert blocked["data"]["blocked_by"] == "env_override_interlock"
    assert "EXIT_MANAGER_MODE" in blocked["error"]
    assert calls == []

    db = factory()
    assert db.get(PendingTrade, trade_id).status == "pending"
    db.close()

    with research_env_scope("local_backtest"):
        assert client.post(url, json={"typed_ticker": "AAPL"}).json()["ok"] is False
    assert calls == []

    client.post(url, json={"typed_ticker": "AAPL"})
    assert len(calls) == 1


def test_approve_holds_lease_during_place_order(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client, factory = dashboard
    seen: dict[str, int] = {}

    def fake_order(**_kw):
        seen["leases"] = len(env_overrides._leases)
        return "stubbed"

    monkeypatch.setattr(webapp_main, "place_order", fake_order)
    trade_id = _stage(webapp_main, factory)
    client.post(f"/api/trades/{trade_id}/approve?confirm_live=true", json={"typed_ticker": "AAPL"})
    assert seen["leases"] == 1
    assert env_overrides._leases == {}


def test_paper_order_refuses_during_override(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    webapp_main, client, _factory = dashboard
    monkeypatch.setattr(webapp_main, "place_order", lambda **_kw: pytest.fail("order placed"))
    with research_env_scope("dashboard_scan"):
        body = client.post("/api/onboarding/step/test_paper_order").json()
    step = body["data"]["steps"]["test_paper_order"]
    assert step["ok"] is False
    assert step["details"]["blocked_by"] == "env_override_interlock"


def test_dashboard_scan_is_scoped_and_stamped(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.scan_service import ScanRunResult

    webapp_main, client, factory = dashboard
    seen: list[str] = []

    def fake_scan(**_kw):
        seen.extend(item.source for item in active_env_overrides())
        return ScanRunResult(signals=[{"ticker": "AAPL", "signal_score": 70}], diagnostics={"watchlist_size": 1})

    monkeypatch.setattr(webapp_main, "run_scan", fake_scan)
    monkeypatch.setattr(webapp_main, "_record_scan_outcomes", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "_harvest_experiment_scan", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "_enrich_signals_with_flagged_days", lambda *_a, **_k: None)
    assert client.post("/api/scan?async_mode=false", json={}).json()["ok"] is True
    assert "dashboard_scan" in seen
    assert active_env_overrides() == []
    db = factory()
    stored = webapp_main._load_state(db, "last_scan", {})
    db.close()
    assert stored["methodology"]["methodology_id"] == rid.methodology_id("scan")
    assert "SIGNAL_TOP_N" in stored["methodology"]["override_keys"]


def test_local_backtest_is_scoped_and_stamped(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    from core.trading_os import record
    from webapp import backtest_spec
    from webapp.models import BacktestRun

    webapp_main, client, factory = dashboard
    seen: list[str] = []

    def fake_run(*_a, **_k):
        seen.extend(item.source for item in active_env_overrides())
        return {"total_trades": 0, "execution_clock": "next_open_pending"}

    monkeypatch.setattr(backtest_spec, "run_strategy_backtest", fake_run)
    monkeypatch.setattr(record, "register_dashboard_backtest", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "_continue_auto_study", lambda *_a, **_k: None)
    monkeypatch.setattr(webapp_main, "_kick_next_local_backtest_locked", lambda _db: None)
    db = factory()
    db.add(
        BacktestRun(
            id="omega2run",
            user_id=webapp_main.LOCAL_DASHBOARD_USER_ID,
            status="queued",
            spec_json={
                "schema_version": 1,
                "universe_mode": "tickers",
                "tickers": ["AAPL"],
                "start_date": "2020-01-01",
                "end_date": "2021-01-01",
            },
        )
    )
    db.commit()
    db.close()
    webapp_main._local_backtest_worker("omega2run")
    assert "local_backtest" in seen
    detail = client.get("/api/backtest-runs/omega2run").json()["data"]
    assert detail["methodology_status"]["status"] == "current"
    assert detail["methodology_status"]["labels"]["execution_clock"] == "next_open_pending"


def test_stale_hub_snapshot_is_ignored_not_deleted(dashboard, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    webapp_main, _client, _factory = dashboard
    snap = tmp_path / "hub.json"
    original = json.dumps({"limit": 5, "view": "summary", "tree": "oldtree", "payload": {"x": 1}})
    snap.write_text(original, encoding="utf-8")
    monkeypatch.setattr(webapp_main, "_BACKTEST_HUB_SNAPSHOT", snap)
    monkeypatch.setattr(webapp_main, "_hub_snapshot_enabled", lambda: True)
    monkeypatch.setattr(webapp_main, "_backtest_hub_cache", {"at": 0.0, "payload": None, "loaded_disk": False})
    webapp_main._hydrate_hub_snapshot(5, "summary")
    assert webapp_main._backtest_hub_cache["payload"] is None
    assert snap.read_text(encoding="utf-8") == original


def test_api_and_page_share_build_identity(dashboard) -> None:
    _webapp_main, client, _factory = dashboard
    page = client.get("/")
    version = page.headers["x-asset-version"]
    for path in ("/api/health", "/api/public-config", "/api/runtime-contract"):
        resp = client.get(path)
        assert resp.headers["x-asset-version"] == version
        assert resp.json()["data"]["identity"]["asset_version"] == version
    detail = client.get("/api/runtime-identity").json()["data"]
    assert detail["asset_version"] == version
    assert "app.js" in detail["assets"]


def test_effective_config_route(dashboard, monkeypatch: pytest.MonkeyPatch) -> None:
    from core import effective_config

    webapp_main, client, _factory = dashboard
    monkeypatch.setattr(effective_config, "inspect_effective_config", lambda root: {"root": str(root)})
    body = client.get("/api/config/effective").json()
    assert body["ok"] is True
    assert body["data"]["root"] == str(webapp_main.SKILL_DIR)


@pytest.mark.raw_auth
@pytest.mark.parametrize("path", ["/api/config/effective", "/api/runtime-identity"])
def test_new_routes_require_auth(path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from webapp import main as webapp_main
    from webapp.local_auth import PUBLIC_EXACT_PATHS

    monkeypatch.setenv("WEB_API_KEY", "omega2-cache-key")
    assert path not in PUBLIC_EXACT_PATHS
    assert TestClient(webapp_main.app).get(path).status_code == 401
