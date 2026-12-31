"""Offline candidate company-history route preparation. Isolated TestClient, no main imports.

The reviewed evidence is not in git, so these tests build a synthetic evidence tree in a temp
folder, point the TRADINGBOT_CIO_* variables at it, and import the adapters fresh. The fixture
re-pins only the artifact digests to the synthetic bytes. Every shape, count, gap, identity, and
path check in the adapters still runs. The reviewed digests are asserted on their own, and the
synthetic bytes are proven to fail against them. When the reviewed folders are configured, the
last test also checks the real artifacts.
"""

from __future__ import annotations

import calendar
import csv
import hashlib
import importlib
import inspect
import io
import json
import os
import socket
import sys
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
OPERATOR_LIVE = SKILL_DIR / "webapp" / "routes" / "research_desk.py"
TENANT_LIVE = SKILL_DIR / "webapp" / "routes" / "tenant_research_desk.py"
MAIN_LIVE = SKILL_DIR / "webapp" / "main.py"
MAIN_SAAS_LIVE = SKILL_DIR / "webapp" / "main_saas.py"
PREP_ROUTE = SKILL_DIR / "webapp" / "routes" / "research_candidate_company_operating_history.py"
DISPATCH = SKILL_DIR / "core" / "research_candidate_history_dispatch.py"
CANDIDATE_ADAPTER = SKILL_DIR / "core" / "research_candidate_company_operating_history.py"
SHARD_ADAPTER = SKILL_DIR / "core" / "research_shard_company_operating_history.py"
FROZEN_CORE = SKILL_DIR / "core" / "research_company_operating_history.py"
AS_OF = "2026-12-29"
ROUTE = "/api/research-desk/candidate-company-operating-history"
CANDIDATE_SHA256 = "737f35d8670e36b371458249400bd71b8845fd39091f67a0979202bcfe743521"
SHARD_SHA256 = "488141c7c26c5f3f684cb8cb99693a649c1f915ad8600721f74a26e33fbc3048"
FROZEN_CORE_SHA256 = "a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153"
LIVE_OPERATOR_SHA256 = "d0e880dce92d8e47973a81bf9fd7a94faa290601bfaa40548c576d45b5e0b5a3"
LIVE_TENANT_SHA256 = "1fee78cf0ce41f28cd7cdce16e80c5948aad5cf00e1603e80fd3b81057a664d6"
CANDIDATE_BYTES = 39165
SHARD_BYTES = 41886
ADAPTER_MODULES = (
    "research_candidate_company_operating_history",
    "research_shard_company_operating_history",
    "research_candidate_history_dispatch",
)
EVIDENCE_ENV = {
    "TRADINGBOT_CIO_COMPANY_EXPANSION_DIR": "company_expansion",
    "TRADINGBOT_CIO_COMPANY_SHARDS_DIR": "company_shards",
    "TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR": "company_shard_adapter",
    "EODHD_COMPACT_DIR": "compact",
    "TRADINGBOT_CIO_COMPANYFACTS_ZIP": "sec/companyfacts.zip",
}
# Set by an operator who wants the reviewed artifacts checked too. Never set in CI.
REVIEWED_EVIDENCE_ENV = {name: (os.environ.get(name) or "").strip() for name in EVIDENCE_ENV}
FIXTURE_FILED = "2026-12-01"
FIXTURE_ACCEPTED = "2026-12-01T21:05:00.000Z"
REVIEWED_PINS: dict[str, dict[str, Any]] = {
    "MSFT": {
        "cik": "0000789019",
        "status": "ok",
        "receipts": 65,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": 92279000000,
        "latest_net_income_raw": 36629000000,
        "source_profile": "candidate_reviewed_quarantine",
        "history_sha256": "af2ec700950d67dd7c4c7a18d8b5abaeb0fdf188254f58b6b6f6b5a6f9cbb9a2",
    },
    "CAT": {
        "cik": "0000018230",
        "status": "partial",
        "receipts": 60,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": 20682000000,
        "latest_net_income_raw": None,
        "source_profile": "candidate_reviewed_quarantine",
        "history_sha256": "3877f82dcf444333e9007630f5622b2dc9680d1384054721dd1c9a4de5af1158",
    },
    "AMZN": {
        "cik": "0001018724",
        "status": "ok",
        "receipts": 75,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": 201944000000,
        "latest_net_income_raw": 20685000000,
        "source_profile": "candidate_reviewed_quarantine",
        "history_sha256": "32e19880be28bf67a7ec89ef362690fd67eefafdb77207cdb112ecf35f382c26",
    },
    "AVGO": {
        "cik": "0001730168",
        "status": "partial",
        "receipts": 48,
        "latest_end": "2026-11-01",
        "latest_revenue_raw": 35442000000,
        "latest_net_income_raw": None,
        "source_profile": "candidate_reviewed_quarantine",
        "history_sha256": "ea246c066d7e9f7efe709d891190e0d34ab4829e68c62af337f19b3d163157b8",
    },
    "AMD": {
        "cik": "0000002488",
        "status": "partial",
        "receipts": 72,
        "latest_end": "2026-09-26",
        "latest_revenue_raw": 13377000000,
        "latest_net_income_raw": 2428000000,
        "source_profile": "candidate_reviewed_quarantine",
        "history_sha256": "f4bc53878699bb27732f31d4486cbf01ff4e257227503382374b7e4f79ec4881",
    },
    "META": {
        "cik": "0001326801",
        "status": "ok",
        "receipts": 75,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": 64601000000,
        "latest_net_income_raw": 9860000000,
        "source_profile": "shard_reviewed_quarantine",
        "history_sha256": "113ebc016d2ec11dee2253f71e9b689a2872fee8ea776120ee5103b0f60f3688",
    },
    "GOOGL": {
        "cik": "0001652044",
        "status": "partial",
        "receipts": 74,
        "latest_end": "2026-09-30",
        "latest_revenue_raw": 127577000000,
        "latest_net_income_raw": 26468000000,
        "source_profile": "shard_reviewed_quarantine",
        "history_sha256": "93c535ff16e23682983c9f2a2448dc928db42b1e3eb20994bf99a8ce119d8970",
    },
    "WMT": {
        "cik": "0000104169",
        "status": "partial",
        "receipts": 60,
        "latest_end": "2026-10-31",
        "latest_revenue_raw": None,
        "latest_net_income_raw": 4945000000,
        "source_profile": "shard_reviewed_quarantine",
        "history_sha256": "0233ebd1a634b3bd2f986d358bd90b3076ecddb5368eec6d96dd2490d4191e83",
    },
}


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("dotenv blocked")


_ORIG_CREATE_CONNECTION = socket.create_connection
_ORIG_CONNECT = socket.socket.connect


def _is_loopback(address: Any) -> bool:
    host = ""
    if isinstance(address, tuple) and address:
        host = str(address[0])
    elif isinstance(address, str):
        host = address
    return host in {"127.0.0.1", "::1", "localhost"}


def _guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CREATE_CONNECTION(address, *args, **kwargs)
    raise RuntimeError("network blocked in offline candidate-history route preparation test")


def _guarded_connect(self: socket.socket, address: Any) -> Any:
    if _is_loopback(address):
        return _ORIG_CONNECT(self, address)
    raise RuntimeError("network blocked in offline candidate-history route preparation test")




def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _user() -> Any:
    return SimpleNamespace(id="tenant-a", email="tenant-a@example.test", auth_provider="supabase")


def _assert_closed(payload: dict[str, Any]) -> None:
    assert payload["quarters"] == []
    assert payload["receipts"] == []
    assert payload["quarter_count"] == 0
    assert payload["recommendation"] is None
    assert payload["promotion"] is False
    assert payload["pit_certified"] is False
    assert payload["pit_eligible"] is False
    assert payload["backtest_eligible"] is False
    assert payload["production_integration"] is False
    assert payload["alpha"] is None
    dumped = json.dumps(payload)
    assert '"revenue": 0' not in dumped


def _assert_no_secret_paths(blob: str) -> None:
    assert str(REPO_ROOT) not in blob
    assert str(SKILL_DIR) not in blob
    assert "D:\\TradingBot" not in blob
    assert "D:/TradingBot" not in blob
    assert ".env" not in blob
    assert "FINNHUB_API_KEY" not in blob
    assert "SCHWAB_APP_KEY" not in blob
    assert "SEC_USER_AGENT" not in blob


def _install_socket_guard() -> None:
    # The autouse fixture recorded the originals, so its teardown also undoes these.
    setattr(socket, "create_connection", _guarded_create_connection)
    setattr(socket.socket, "connect", _guarded_connect)


def _json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, indent=1).encode("utf-8")


def _quarter_ends(ticker: str, latest: str) -> list[str]:
    end = date.fromisoformat(latest)
    ends = [end]
    while len(ends) < 12:
        if ticker in {"AMD", "AVGO"}:
            end -= timedelta(days=91)
        else:
            year, month = (end.year, end.month - 3) if end.month > 3 else (end.year - 1, end.month + 9)
            end = date(year, month, calendar.monthrange(year, month)[1])
        ends.append(end)
    return [item.isoformat() for item in ends]


def _field_provenance(*, derived: bool, unit: str) -> dict[str, Any]:
    provenance: dict[str, Any] = {
        "filed": FIXTURE_FILED,
        "accepted_at": FIXTURE_ACCEPTED,
        "unit": unit,
        "pit_eligible": False,
        "backtest_eligible": False,
    }
    if derived:
        provenance["component_accessions"] = ["0000000000-26-000001", "0000000000-26-000002"]
        provenance["component_tags"] = ["SyntheticFixtureTag", "SyntheticFixtureTag"]
        provenance["component_filed"] = [FIXTURE_FILED, FIXTURE_FILED]
        provenance["component_accepted_at"] = [FIXTURE_ACCEPTED, FIXTURE_ACCEPTED]
    else:
        provenance["accn"] = "0000000000-26-000001"
        provenance["tag"] = "SyntheticFixtureTag"
    return provenance


def _gap(status: str, reason: str) -> dict[str, Any]:
    return {"status": status, "reason": reason, "raw": None, "value": None, "usd_millions": None}


def _known_gap(ticker: str, key: str, end: str) -> dict[str, Any] | None:
    """The gaps the independent review requires to stay unknown."""
    if key == "net_income" and ticker in {"CAT", "AVGO"}:
        return _gap("unavailable", "concept_unavailable")
    if key == "operating_cash_flow" and ticker == "AMD" and end in {"2025-12-27", "2025-09-27", "2025-06-28"}:
        return _gap("conflict", "alias_same_period_conflict")
    if ticker == "GOOGL" and end == "2025-12-31":
        if key == "revenue":
            return _gap("unavailable", "q4_derivation_unavailable")
        if key == "operating_margin":
            return _gap("unavailable", "operating_margin_unavailable")
    if ticker == "WMT" and key == "revenue":
        return _gap("conflict", "alias_same_period_conflict")
    if ticker == "WMT" and key == "operating_margin":
        return _gap("unavailable", "operating_margin_unavailable")
    return None


def _synthetic_history(ticker: str, adapter_pin: dict[str, Any]) -> dict[str, Any]:
    """A made-up history with the reviewed shape: counts, gaps, conflicts, and latest values."""
    pin = REVIEWED_PINS[ticker]
    ends = _quarter_ends(ticker, pin["latest_end"])
    direct_left = int(adapter_pin["direct_count"])
    quarters: list[dict[str, Any]] = []
    for index, end in enumerate(ends):
        start = date.fromisoformat(ends[index + 1]) + timedelta(days=1) if index < 11 else None
        row: dict[str, Any] = {
            "start": (start or date.fromisoformat(end) - timedelta(days=90)).isoformat(),
            "end": end,
        }
        for key in ("revenue", "operating_income", "operating_margin", "net_income", "operating_cash_flow", "capex"):
            gap = _known_gap(ticker, key, end)
            if gap is not None:
                row[key] = gap
                continue
            if key == "operating_margin":
                row[key] = {
                    "status": "measured",
                    "raw": "0.25",
                    "value": "0.25",
                    "usd_millions": None,
                    "raw_unit": "decimal",
                    "derived": True,
                    "provenance": _field_provenance(derived=True, unit="decimal"),
                }
                continue
            raw = 1_000_000_000 + index * 1_000_000
            if index == 0 and key in {"revenue", "net_income"}:
                raw = pin[f"latest_{key}_raw"]
            derived = direct_left <= 0
            direct_left -= 1
            row[key] = {
                "status": "measured",
                "raw": raw,
                "value": str(raw),
                "usd_millions": str(raw // 1_000_000),
                "raw_unit": "USD",
                "derived": derived,
                "provenance": _field_provenance(derived=derived, unit="USD"),
            }
        quarters.append(row)
    history: dict[str, Any] = {
        "synthetic_fixture": True,
        "ticker": ticker,
        "as_of": AS_OF,
        "status": pin["status"],
        "identity": {"cik": pin["cik"], "how": "symbol+name", "sec_name": adapter_pin["sec_name"]},
        "validated_quarter_count": 12,
        "quarters": quarters,
        "receipts": [
            {
                "accn": f"0000000000-26-{index:06d}",
                "tag": "SyntheticFixtureTag",
                "filed": FIXTURE_FILED,
                "accepted_at": FIXTURE_ACCEPTED,
                "availability_basis": "intraday_acceptance",
                "period_end": ends[index % 12],
                "pit_eligible": False,
                "backtest_eligible": False,
            }
            for index in range(pin["receipts"])
        ],
    }
    if ticker == "GOOGL":
        history["dual_class"] = {"class_label": "Alphabet Class A", "paired_ticker": "GOOG"}
    return history


def _write(path: Path, raw: bytes) -> tuple[str, int]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest(), len(raw)


def _build_evidence(root: Path, candidate: Any, shard: Any) -> list[tuple[Any, str, Any]]:
    """Write the synthetic tree and return the (module, attribute, value) digest overrides."""
    overrides: list[tuple[Any, str, Any]] = []

    def pin_file(module: Any, prefix: str, path: Path, raw: bytes) -> None:
        digest, size = _write(path, raw)
        overrides.extend([(module, f"{prefix}_SHA256", digest), (module, f"{prefix}_BYTES", size)])

    expansion = root / "company_expansion"
    shards = root / "company_shards"
    (root / "company_shard_adapter").mkdir(parents=True)
    pin_file(candidate, "COVERAGE", expansion / "out" / "coverage.json", _json_bytes({"fixture": "coverage"}))
    pin_file(
        candidate,
        "MANIFEST",
        expansion / "out" / "sec_submissions" / "manifest.json",
        _json_bytes({"fixture": "manifest"}),
    )
    pin_file(shard, "REPORT109", shards / "report109_company_history_shards.md", b"# Synthetic fixture report\n")
    for prefix, name in (
        ("COVERAGE", "coverage.json"),
        ("SUMMARY", "summary.json"),
        ("MERGE", "merge_report.json"),
        ("CROSSCHECK", "crosscheck.json"),
        ("MANIFEST", "raw_shards/manifest.json"),
    ):
        pin_file(shard, prefix, shards / "out" / name, _json_bytes({"fixture": name}))

    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=["code", "cik", "sec_name", "how"], lineterminator="\n")
    writer.writeheader()
    zip_path = root / "sec" / "companyfacts.zip"
    zip_path.parent.mkdir(parents=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for module, base in ((candidate, expansion), (shard, shards)):
            pins: dict[str, dict[str, Any]] = {}
            for ticker, original in module.REVIEWED_PINS.items():
                cik = original["cik"]
                writer.writerow({"code": ticker, "cik": cik, "sec_name": original["sec_name"], "how": "symbol+name"})
                member = _json_bytes({"cik": int(cik), "entityName": original["sec_name"], "facts": {}})
                archive.writestr(f"CIK{cik}.json", member)
                submissions = _write(
                    base / "out" / "sec_submissions" / f"CIK{cik}.json",
                    _json_bytes({"cik": cik, "name": original["sec_name"]}),
                )
                history = _write(
                    base.joinpath(*original["history_relpath"].split("/")),
                    _json_bytes(_synthetic_history(ticker, original)),
                )
                pins[ticker] = {
                    **original,
                    "submissions_sha256": submissions[0],
                    "submissions_bytes": submissions[1],
                    "member_sha256": hashlib.sha256(member).hexdigest(),
                    "member_bytes": len(member),
                    "history_sha256": history[0],
                    "history_bytes": history[1],
                }
            overrides.append((module, "REVIEWED_PINS", pins))
    cik_map = _write(root / "compact" / "cik_map.csv", table.getvalue().encode("utf-8"))
    for module in (candidate, shard):
        overrides.extend([(module, "CIK_MAP_SHA256", cik_map[0]), (module, "CIK_MAP_BYTES", cik_map[1])])
    return overrides


@contextmanager
def _fresh_adapters() -> Iterator[SimpleNamespace]:
    """Import the adapters again so their module constants see the current environment."""
    import core

    missing = object()
    saved_modules = {name: sys.modules.pop(f"core.{name}", None) for name in ADAPTER_MODULES}
    saved_attrs = {name: getattr(core, name, missing) for name in ADAPTER_MODULES}
    try:
        candidate, shard, dispatch = (importlib.import_module(f"core.{name}") for name in ADAPTER_MODULES)
        yield SimpleNamespace(candidate=candidate, shard=shard, dispatch=dispatch)
    finally:
        for name in ADAPTER_MODULES:
            sys.modules.pop(f"core.{name}", None)
            module = saved_modules[name]
            if module is not None:
                sys.modules[f"core.{name}"] = module
            if saved_attrs[name] is not missing:
                setattr(core, name, saved_attrs[name])
            elif hasattr(core, name):
                delattr(core, name)


@pytest.fixture
def evidence(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SimpleNamespace]:
    """Synthetic evidence reached through the environment, with digests pinned to its bytes."""
    # tmp_path carries the test name, and the adapters reject paths containing words such as
    # "credential", so the root needs a neutral name.
    root = tmp_path_factory.mktemp("cio_history")
    with pytest.MonkeyPatch.context() as patch:
        for name, relpath in EVIDENCE_ENV.items():
            patch.setenv(name, str(root / relpath))
        with _fresh_adapters() as modules:
            overrides = _build_evidence(root, modules.candidate, modules.shard)
            for module, attr, value in overrides:
                assert hasattr(module, attr), attr
                patch.setattr(module, attr, value)
            yield SimpleNamespace(root=root, overrides=overrides, **vars(modules))


def _operator_client(*, authenticated: bool) -> TestClient:
    _install_socket_guard()
    from webapp.routes import research_candidate_company_operating_history as prep

    app = FastAPI()
    app.include_router(prep.operator_router)
    if authenticated:
        app.dependency_overrides[prep._require_api_key_if_set] = lambda: {"actor": "operator-test"}
    return TestClient(app)


def _tenant_client(*, authenticated: bool) -> TestClient:
    _install_socket_guard()
    from webapp.routes import research_candidate_company_operating_history as prep
    from webapp.security import get_current_user

    app = FastAPI()
    app.include_router(prep.tenant_router)
    if authenticated:
        app.dependency_overrides[get_current_user] = _user
    else:

        def _deny() -> Any:
            raise HTTPException(status_code=401, detail="Missing authentication.")

        app.dependency_overrides[get_current_user] = _deny
    return TestClient(app)


def _interesting_source(text: str, root: Path) -> bool:
    lowered = text.replace("\\", "/").lower()
    return (
        str(root).replace("\\", "/").lower() in lowered
        or "/data/cio_evidence" in lowered
        or "companyfacts.zip" in lowered
        or "cik_map.csv" in lowered
        or "validated_history.json" in lowered
        or "sec_submissions" in lowered
        or "/data/eodhd/compact" in lowered
    )



@pytest.fixture(autouse=True)
def _isolate_network_and_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket, "create_connection", _guarded_create_connection)
    monkeypatch.setitem(sys.modules, "dotenv", _BlockedDotenv())


def test_copied_adapters_keep_reviewed_hashes_and_live_routers_stay_unmounted() -> None:
    assert _sha256(CANDIDATE_ADAPTER) == CANDIDATE_SHA256
    assert CANDIDATE_ADAPTER.stat().st_size == CANDIDATE_BYTES
    assert _sha256(SHARD_ADAPTER) == SHARD_SHA256
    assert SHARD_ADAPTER.stat().st_size == SHARD_BYTES
    assert _sha256(FROZEN_CORE) == FROZEN_CORE_SHA256
    live_blobs = (
        OPERATOR_LIVE.read_text(encoding="utf-8"),
        TENANT_LIVE.read_text(encoding="utf-8"),
        MAIN_LIVE.read_text(encoding="utf-8"),
        MAIN_SAAS_LIVE.read_text(encoding="utf-8"),
    )
    for blob in live_blobs[:2]:
        assert ROUTE not in blob
        assert "research_candidate_company_operating_history" not in blob
        assert "research_candidate_history_dispatch" not in blob
        assert "assemble_candidate_company_operating_history" not in blob
        assert "assemble_shard_company_operating_history" not in blob
    assert "include_router(candidate_history_operator_router)" in live_blobs[2]
    assert "candidate_history_tenant_router" not in live_blobs[2]
    assert "include_router(candidate_history_tenant_router)" in live_blobs[3]
    assert "candidate_history_operator_router" not in live_blobs[3]
    assert '@router.get("/api/research-desk/company-operating-history"' in live_blobs[0]
    assert '@router.get("/api/research-desk/company-operating-history"' in live_blobs[1]


def test_prep_route_uses_existing_auth_and_fixed_dispatch() -> None:
    from webapp.routes import research_candidate_company_operating_history as prep

    source = PREP_ROUTE.read_text(encoding="utf-8")
    dispatch = DISPATCH.read_text(encoding="utf-8")
    assert "dependencies=[Depends(_require_api_key_if_set)]" in source
    assert "from ..route_helpers import require_api_key_if_set as _require_api_key_if_set" in source
    assert "Depends(get_current_user)" in source
    assert prep.INTEGRATION_MOUNTED is True
    params = inspect.signature(prep.research_candidate_company_operating_history).parameters
    assert set(params) == {"request", "ticker", "as_of"}
    tenant_params = inspect.signature(prep.tenant_research_candidate_company_operating_history).parameters
    assert set(tenant_params) == {"request", "ticker", "as_of", "user"}
    for name in ("path", "dir", "file", "scope", "source_profile", "compact_dir", "companyfacts_zip"):
        assert name not in params
    assert "assemble_company_operating_history" not in source
    assert "assemble_company_operating_history" not in dispatch
    assert "importlib" not in source
    assert "importlib" not in dispatch
    assert "sys.path" not in source
    assert "AAPL" not in dispatch
    block = source.split("def research_candidate_company_operating_history")[1]
    assert block.index("_unexpected_query_keys") < block.index("assemble_reviewed_candidate_history")
    assert block.index("_parse_reviewed_ticker") < block.index("assemble_reviewed_candidate_history")
    tenant_block = source.split("def tenant_research_candidate_company_operating_history")[1]
    assert "assemble_reviewed_candidate_history" not in tenant_block
    assert "research_candidate_history_dispatch" not in tenant_block
    assert "from core.research_candidate_company_operating_history" not in tenant_block
    assert "from core.research_shard_company_operating_history" not in tenant_block
    assert "assemble_candidate_company_operating_history" not in tenant_block
    assert "assemble_shard_company_operating_history" not in tenant_block


def test_copied_adapter_modules_import_from_repo_core_only(evidence: SimpleNamespace) -> None:
    candidate, shard = evidence.candidate, evidence.shard

    assert evidence.dispatch.verify_reviewed_adapter_modules() is None
    assert Path(candidate.__file__).resolve() == CANDIDATE_ADAPTER.resolve()
    assert Path(shard.__file__).resolve() == SHARD_ADAPTER.resolve()
    assert candidate.QUARANTINE_ROOT.resolve() == (evidence.root / "company_expansion").resolve()
    assert shard.SOURCE_ROOT.resolve() == (evidence.root / "company_shards").resolve()
    assert shard.ADAPTER_ROOT.resolve() == (evidence.root / "company_shard_adapter").resolve()
    for module in (candidate, shard):
        assert module.COMPACT_DIR.resolve() == (evidence.root / "compact").resolve()
        assert module.COMPANYFACTS_ZIP.resolve() == (evidence.root / "sec" / "companyfacts.zip").resolve()
        assert module.FROZEN_CORE.resolve() == FROZEN_CORE.resolve()
    assert tuple(candidate.REVIEWED_TICKERS) == ("MSFT", "CAT", "AMZN", "AVGO", "AMD")
    assert tuple(shard.REVIEWED_TICKERS) == ("META", "GOOGL", "WMT")


def test_adapter_roots_default_to_repo_relative_evidence_folders(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in EVIDENCE_ENV:
        monkeypatch.delenv(name, raising=False)
    defaults = REPO_ROOT / "data" / "cio_evidence"
    with _fresh_adapters() as modules:
        assert modules.candidate.QUARANTINE_ROOT == defaults / "company_expansion"
        assert modules.shard.SOURCE_ROOT == defaults / "company_shards"
        assert modules.shard.ADAPTER_ROOT == defaults / "company_shard_adapter"
        assert modules.dispatch.CANDIDATE_QUARANTINE_ROOT == defaults / "company_expansion"
        assert modules.dispatch.SHARD_SOURCE_ROOT == defaults / "company_shards"


def test_adapters_keep_the_reviewed_artifact_pins() -> None:
    with _fresh_adapters() as modules:
        adapter_pins = {**modules.candidate.REVIEWED_PINS, **modules.shard.REVIEWED_PINS}
        assert set(adapter_pins) == set(REVIEWED_PINS)
        for ticker, pin in REVIEWED_PINS.items():
            assert adapter_pins[ticker]["history_sha256"] == pin["history_sha256"]
            assert adapter_pins[ticker]["cik"] == pin["cik"]
            assert adapter_pins[ticker]["status"] == pin["status"]
            assert adapter_pins[ticker]["receipt_count"] == pin["receipts"]
        assert modules.candidate.FROZEN_CORE_SHA256 == FROZEN_CORE_SHA256
        assert modules.shard.FROZEN_CORE_SHA256 == FROZEN_CORE_SHA256


def test_unreviewed_bytes_fail_closed_against_the_reviewed_pins(evidence: SimpleNamespace) -> None:
    """Same tree, reviewed digests: well-shaped but unreviewed evidence must not be served."""
    with _fresh_adapters() as modules:
        assert modules.candidate.QUARANTINE_ROOT == evidence.candidate.QUARANTINE_ROOT
        client = _operator_client(authenticated=True)
        for ticker, reason in (("MSFT", "coverage_pin_mismatch"), ("META", "report109_pin_mismatch")):
            payload = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF}).json()["data"]
            assert payload["status"] == "unavailable"
            assert payload["reason"] == reason
            _assert_closed(payload)


def _assert_eight_reviewed_cases(client: TestClient) -> None:
    total_quarters = 0
    total_receipts = 0
    for ticker, pin in REVIEWED_PINS.items():
        out = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF})
        assert out.status_code == 200
        body = out.json()
        assert body["ok"] is True
        assert body["error"] is None
        payload = body["data"]
        dumped = json.dumps(payload)
        assert payload["schema_id"] == "research_company_operating_history_v1"
        assert payload["audience"] == "operator"
        assert payload["authorized"] is True
        assert payload["authorization"] == "canonical_quarantine"
        assert payload["ticker"] == ticker
        assert payload["as_of"] == AS_OF
        assert payload["status"] == pin["status"]
        assert payload["source_profile"] == pin["source_profile"]
        assert payload["quarter_count"] == 12
        assert len(payload["quarters"]) == 12
        assert len(payload["receipts"]) == pin["receipts"]
        assert payload["identity"]["cik"] == pin["cik"]
        assert payload["identity"]["how"] == "symbol+name"
        assert payload["pit_certified"] is False
        assert payload["pit_eligible"] is False
        assert payload["backtest_eligible"] is False
        assert payload["promotion"] is False
        assert payload["production_integration"] is False
        assert payload["recommendation"] is None
        assert payload["alpha"] is None
        latest = payload["quarters"][0]
        assert latest["end"] == pin["latest_end"]
        assert latest["revenue"]["raw"] == pin["latest_revenue_raw"]
        assert latest["net_income"]["raw"] == pin["latest_net_income_raw"]
        if ticker in {"CAT", "AVGO"}:
            assert all(row["net_income"]["raw"] is None for row in payload["quarters"])
            assert all(row["net_income"]["value"] is None for row in payload["quarters"])
        if ticker == "AMD":
            conflict_ends = [
                row["end"]
                for row in payload["quarters"]
                if row["operating_cash_flow"].get("reason") == "alias_same_period_conflict"
            ]
            assert conflict_ends == ["2025-12-27", "2025-09-27", "2025-06-28"]
            assert all(
                row["operating_cash_flow"]["raw"] is None for row in payload["quarters"] if row["end"] in conflict_ends
            )
        if ticker == "GOOGL":
            q4 = next(row for row in payload["quarters"] if row["end"] == "2025-12-31")
            assert q4["revenue"]["raw"] is None
            assert q4["revenue"]["reason"] == "q4_derivation_unavailable"
            assert payload["dual_class"]["class_label"] == "Alphabet Class A"
        if ticker == "WMT":
            assert all(row["revenue"]["raw"] is None for row in payload["quarters"])
            assert all(row["operating_margin"]["raw"] is None for row in payload["quarters"])
            assert latest["revenue"]["reason"] == "alias_same_period_conflict"
        _assert_no_secret_paths(dumped)
        total_quarters += payload["quarter_count"]
        total_receipts += len(payload["receipts"])
    assert total_quarters == 96
    assert total_receipts == 529


def test_operator_testclient_returns_eight_reviewed_twelve_quarter_cases(evidence: SimpleNamespace) -> None:
    client = _operator_client(authenticated=True)
    missing = client.get(ROUTE)
    assert missing.status_code == 422
    _assert_eight_reviewed_cases(client)


@pytest.mark.skipif(
    not all(value and Path(value).exists() for name, value in REVIEWED_EVIDENCE_ENV.items() if "ADAPTER" not in name),
    reason="reviewed company-history evidence is not configured through TRADINGBOT_CIO_* and EODHD_COMPACT_DIR",
)
def test_reviewed_artifacts_still_match_every_pin_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in REVIEWED_EVIDENCE_ENV.items():
        if value:
            monkeypatch.setenv(name, value)
    with _fresh_adapters():
        _assert_eight_reviewed_cases(_operator_client(authenticated=True))


@pytest.mark.raw_auth
def test_operator_testclient_rejects_missing_credentials() -> None:
    denied = _operator_client(authenticated=False).get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
    assert denied.status_code in {401, 403, 503}
    denied_blob = denied.text
    assert "92279000000" not in denied_blob
    assert REVIEWED_PINS["MSFT"]["history_sha256"] not in denied_blob


def test_operator_invalid_params_fail_closed_before_filesystem(
    monkeypatch: pytest.MonkeyPatch, evidence: SimpleNamespace
) -> None:
    dispatch = evidence.dispatch
    probes: list[str] = []

    def _boom_assemble(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        probes.append("assemble")
        raise AssertionError("invalid ticker or cutoff must not dispatch candidate history")

    monkeypatch.setattr(dispatch, "assemble_reviewed_candidate_history", _boom_assemble)

    original_lstat = Path.lstat
    original_os_lstat = os.lstat
    original_read = Path.read_bytes

    def _guard_lstat(self: Path) -> Any:
        text = str(self)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not lstat candidate-history sources")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not lstat candidate-history sources")
        return original_os_lstat(path, *args, **kwargs)

    def _guard_read(self: Path) -> bytes:
        text = str(self)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("invalid ticker or cutoff must not read candidate-history sources")
        return original_read(self)

    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)
    monkeypatch.setattr(Path, "read_bytes", _guard_read)

    client = _operator_client(authenticated=True)
    bad = client.get(ROUTE, params={"ticker": "MSFT", "as_of": "2026-12-29T00:00:00"})
    assert bad.status_code == 200
    bad_payload = bad.json()["data"]
    assert bad_payload["status"] == "invalid"
    assert bad_payload["reason"] == "invalid_as_of"
    assert bad_payload["as_of"] is None
    assert bad_payload["ticker"] == "MSFT"
    _assert_closed(bad_payload)
    assert "2026-12-29T00:00:00" not in json.dumps(bad_payload)

    junk = client.get(ROUTE, params={"ticker": "../../secret", "as_of": AS_OF})
    junk_payload = junk.json()["data"]
    assert junk_payload["status"] == "rejected"
    assert junk_payload["reason"] == "ticker_not_reviewed"
    assert junk_payload["ticker"] is None
    _assert_closed(junk_payload)
    assert "../../secret" not in json.dumps(junk_payload)

    for unsupported in ("AAPL", "NVDA", "CVX", "GOOG", "ASML"):
        closed = client.get(ROUTE, params={"ticker": unsupported, "as_of": AS_OF}).json()["data"]
        assert closed["status"] == "rejected"
        assert closed["reason"] == "ticker_not_reviewed"
        assert closed["ticker"] is None
        _assert_closed(closed)

    wrong = client.get(ROUTE, params={"ticker": "MSFT", "as_of": "2026-12-28"})
    wrong_payload = wrong.json()["data"]
    assert wrong_payload["status"] == "invalid"
    assert wrong_payload["reason"] == "as_of_not_reviewed_cutoff"
    assert wrong_payload["as_of"] == "2026-12-28"
    _assert_closed(wrong_payload)

    extra = client.get(
        ROUTE,
        params={"ticker": "MSFT", "as_of": AS_OF, "source_profile": "reviewed_live", "compact_dir": "D:/tmp"},
    )
    extra_payload = extra.json()["data"]
    assert extra_payload["status"] == "invalid"
    assert extra_payload["reason"] == "unexpected_query_parameter"
    assert extra_payload["ticker"] is None
    assert extra_payload["as_of"] is None
    _assert_closed(extra_payload)
    extra_blob = json.dumps(extra_payload)
    assert "reviewed_live" not in extra_blob
    assert "D:/tmp" not in extra_blob

    repeated = client.get(f"{ROUTE}?ticker=MSFT&ticker=CAT&as_of={AS_OF}")
    repeated_payload = repeated.json()["data"]
    assert repeated_payload["reason"] == "unexpected_query_parameter"
    _assert_closed(repeated_payload)
    assert probes == []


def test_operator_redirected_root_and_tampered_history_fail_closed(
    monkeypatch: pytest.MonkeyPatch, evidence: SimpleNamespace
) -> None:
    redirected = evidence.root / "redirected"
    redirected.mkdir()
    client = _operator_client(authenticated=True)
    with monkeypatch.context() as patch:
        patch.setattr(evidence.candidate, "QUARANTINE_ROOT", redirected)
        closed_payload = client.get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF}).json()["data"]
    assert closed_payload["status"] == "unavailable"
    assert closed_payload["reason"] == "reviewed_adapter_root_unverified"
    _assert_closed(closed_payload)
    _assert_no_secret_paths(json.dumps(closed_payload))

    for ticker, folder in (("MSFT", "company_expansion"), ("META", "company_shards")):
        served = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF}).json()["data"]
        assert served["status"] == "ok"
        target = evidence.root / folder / "out" / f"{ticker.lower()}_validated_history.json"
        payload = json.loads(target.read_text(encoding="utf-8"))
        payload["quarters"][0]["revenue"]["raw"] = 1
        target.write_bytes(_json_bytes(payload))
        tampered_payload = client.get(ROUTE, params={"ticker": ticker, "as_of": AS_OF}).json()["data"]
        assert tampered_payload["status"] in {"unavailable", "rejected"}
        assert tampered_payload["reason"] == "history_pin_mismatch"
        _assert_closed(tampered_payload)
        assert tampered_payload["quarters"] == []
        dumped = json.dumps(tampered_payload)
        assert '"raw": 1' not in dumped
        _assert_no_secret_paths(dumped)


@pytest.mark.parametrize(
    ("relpath", "ticker", "reason"),
    [
        ("company_expansion/out/coverage.json", "MSFT", "coverage_pin_mismatch"),
        ("company_expansion/out/sec_submissions/manifest.json", "MSFT", "manifest_pin_mismatch"),
        ("company_expansion/out/sec_submissions/CIK0000789019.json", "MSFT", "submissions_pin_mismatch"),
        ("company_shards/report109_company_history_shards.md", "META", "report109_pin_mismatch"),
        ("company_shards/out/crosscheck.json", "META", "crosscheck_pin_mismatch"),
        ("company_shards/out/raw_shards/manifest.json", "META", "manifest_pin_mismatch"),
        ("compact/cik_map.csv", "MSFT", "cik_map_hash_mismatch"),
    ],
)
def test_same_size_tampering_of_any_pinned_input_fails_closed(
    evidence: SimpleNamespace, relpath: str, ticker: str, reason: str
) -> None:
    target = evidence.root / relpath
    raw = bytearray(target.read_bytes())
    raw[-2] ^= 1
    target.write_bytes(bytes(raw))
    out = _operator_client(authenticated=True).get(ROUTE, params={"ticker": ticker, "as_of": AS_OF})
    payload = out.json()["data"]
    assert payload["status"] == "unavailable"
    assert payload["reason"] == reason
    _assert_closed(payload)


def test_adapter_source_drift_fails_closed(monkeypatch: pytest.MonkeyPatch, evidence: SimpleNamespace) -> None:
    for attr in ("CANDIDATE_ADAPTER_SHA256", "SHARD_ADAPTER_SHA256", "FROZEN_CORE_SHA256"):
        with monkeypatch.context() as patch:
            patch.setattr(evidence.dispatch, attr, "0" * 64)
            out = _operator_client(authenticated=True).get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
        payload = out.json()["data"]
        assert payload["reason"] == "reviewed_adapter_hash_mismatch"
        _assert_closed(payload)


def test_tenant_testclient_denies_before_disk(monkeypatch: pytest.MonkeyPatch, evidence: SimpleNamespace) -> None:
    probes: list[str] = []
    original_read = Path.read_bytes
    original_lstat = Path.lstat
    original_os_lstat = os.lstat

    def _guard_read(self: Path) -> bytes:
        text = str(self)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("tenant must not read candidate-history bytes")
        return original_read(self)

    def _guard_lstat(self: Path) -> Any:
        text = str(self)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("tenant must not lstat candidate-history paths")
        return original_lstat(self)

    def _guard_os_lstat(path: Any, *args: Any, **kwargs: Any) -> Any:
        text = str(path)
        if _interesting_source(text, evidence.root):
            probes.append(text)
            raise AssertionError("tenant must not lstat candidate-history paths")
        return original_os_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", _guard_read)
    monkeypatch.setattr(Path, "lstat", _guard_lstat)
    monkeypatch.setattr(os, "lstat", _guard_os_lstat)

    out = _tenant_client(authenticated=True).get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
    assert out.status_code == 200
    payload = out.json()["data"]
    blob = json.dumps(payload)
    assert payload["audience"] == "tenant"
    assert payload["authorized"] is False
    assert payload["authorization"] == "not_authorized"
    assert payload["schema_id"] == "research_company_operating_history_v1"
    assert payload["status"] == "unavailable"
    assert payload["reason"] == "tenant_local_reads_forbidden"
    assert payload["ticker"] == "MSFT"
    assert payload["as_of"] == AS_OF
    _assert_closed(payload)
    malformed = _tenant_client(authenticated=True).get(ROUTE, params={"ticker": "../../secret", "as_of": "2026-12-29Z"})
    malformed_payload = malformed.json()["data"]
    assert malformed_payload["ticker"] is None
    assert malformed_payload["as_of"] is None
    assert malformed_payload["reason"] == "tenant_local_reads_forbidden"
    _assert_closed(malformed_payload)
    dumped_malformed = json.dumps(malformed_payload)
    assert "../../secret" not in dumped_malformed
    assert "2026-12-29Z" not in dumped_malformed
    extra = _tenant_client(authenticated=True).get(
        ROUTE, params={"ticker": "META", "as_of": AS_OF, "source_profile": "reviewed_live"}
    )
    extra_payload = extra.json()["data"]
    assert extra_payload["reason"] == "unexpected_query_parameter"
    _assert_closed(extra_payload)
    assert probes == []
    _assert_no_secret_paths(blob)
    assert "92279000000" not in blob
    assert "64601000000" not in blob


@pytest.mark.raw_auth
def test_tenant_testclient_rejects_missing_credentials() -> None:
    denied = _tenant_client(authenticated=False).get(ROUTE, params={"ticker": "MSFT", "as_of": AS_OF})
    assert denied.status_code == 401
    assert "92279000000" not in denied.text


def test_owned_prep_sources_stay_offline_and_do_not_import_live_main() -> None:
    route = PREP_ROUTE.read_text(encoding="utf-8")
    dispatch = DISPATCH.read_text(encoding="utf-8")
    test_src = Path(__file__).read_text(encoding="utf-8")
    imported_main = [
        line.strip()
        for line in test_src.splitlines()
        if line.startswith("from webapp") or line.startswith("import webapp")
    ]
    assert imported_main == []
    for blob in (route, dispatch):
        assert "load_dotenv" not in blob
        assert "DualSchwabAuth" not in blob
        assert "requests." not in blob
        assert "webapp.main" not in blob
        assert "from webapp import main" not in blob
        assert "127.0.0.1:8182" not in blob
        assert "127.0.0.1:8183" not in blob
        assert "place_order" not in blob
        assert "test_fixture" not in blob
    assert "INTEGRATION_MOUNTED = True" in route
    assert CANDIDATE_SHA256 in dispatch
    assert SHARD_SHA256 in dispatch
