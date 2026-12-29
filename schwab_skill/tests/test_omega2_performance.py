from __future__ import annotations

import datetime as dt
import importlib.util
import ipaddress
import json
import ssl
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
import requests

from core import tls_get as tls_mod

ROOT = Path(__file__).resolve().parent.parent


def _load_bench() -> Any:
    pytest.importorskip("psutil")
    spec = importlib.util.spec_from_file_location("omega2_runtime_bench", ROOT / "scripts" / "omega2_runtime_bench.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


bench = _load_bench()


@pytest.fixture
def plain_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REQUESTS_CA_BUNDLE", raising=False)
    monkeypatch.delenv("CURL_CA_BUNDLE", raising=False)
    monkeypatch.setattr(tls_mod, "get_environ_proxies", lambda url: {})


def test_shared_context_verifies_and_is_reused() -> None:
    ctx = tls_mod.shared_tls_context()
    assert ctx is not None
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True
    assert tls_mod.shared_tls_context() is ctx


def test_each_call_uses_its_own_session(monkeypatch: pytest.MonkeyPatch, plain_env: None) -> None:
    seen: list[tuple[requests.Session, dict[str, Any]]] = []

    def fake_request(self: requests.Session, method: str, url: str, **kwargs: Any) -> str:
        seen.append((self, kwargs))
        self.cookies.set("sid", "x")
        return "ok"

    monkeypatch.setattr(requests.Session, "request", fake_request)
    for token in ("a", "b"):
        tls_mod.tls_get("https://example.test/x", headers={"Authorization": token}, params={"f": "1"}, timeout=5)
    (s1, k1), (s2, k2) = seen
    assert s1 is not s2
    assert "Authorization" not in s2.headers
    assert k1["headers"] == {"Authorization": "a"} and k2["headers"] == {"Authorization": "b"}
    assert k2["params"] == {"f": "1"} and k2["timeout"] == 5
    assert isinstance(s2.get_adapter("https://example.test/x"), tls_mod._SharedContextAdapter)


def test_patched_requests_get_is_honored(monkeypatch: pytest.MonkeyPatch, plain_env: None) -> None:
    calls: list[str] = []

    def patched(url: str, **kw: Any) -> str:
        calls.append(url)
        return "patched"

    monkeypatch.setattr(requests, "get", patched)
    assert tls_mod.tls_get("https://example.test/", headers={}, timeout=1) == "patched"
    assert calls == ["https://example.test/"]


@pytest.mark.parametrize("var", ["REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"])
def test_custom_ca_bundle_uses_stock_path(monkeypatch: pytest.MonkeyPatch, plain_env: None, var: str) -> None:
    monkeypatch.setenv(var, "bundle.pem")
    assert tls_mod._stock_path_required("https://example.test/")


def test_proxy_and_plain_http_use_stock_path(monkeypatch: pytest.MonkeyPatch, plain_env: None) -> None:
    assert tls_mod._stock_path_required("http://example.test/")
    monkeypatch.setattr(tls_mod, "get_environ_proxies", lambda url: {"https": "http://proxy:1"})
    assert tls_mod._stock_path_required("https://example.test/")


def test_adapter_refuses_unverified_requests() -> None:
    ctx = tls_mod.shared_tls_context()
    assert ctx is not None
    adapter = tls_mod._SharedContextAdapter(ctx)
    with pytest.raises(requests.exceptions.SSLError):
        adapter.cert_verify(object(), "https://example.test/", False, None)


def _self_signed(tmp_path: Path) -> tuple[Path, Path]:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = dt.datetime.now(dt.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), False)
        .sign(key, hashes.SHA256())
    )
    cert_path, key_path = tmp_path / "c.pem", tmp_path / "k.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    return cert_path, key_path


def test_untrusted_certificate_is_rejected(tmp_path: Path, plain_env: None) -> None:
    cert_path, key_path = _self_signed(tmp_path)
    server = HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    sctx.load_cert_chain(cert_path, key_path)
    server.socket = sctx.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with pytest.raises(requests.exceptions.SSLError):
            tls_mod.tls_get(f"https://127.0.0.1:{server.server_address[1]}/", headers={}, timeout=5)
    finally:
        server.shutdown()
        server.server_close()


def test_account_status_uses_tls_get(monkeypatch: pytest.MonkeyPatch) -> None:
    import execution

    class Resp:
        status_code = 200
        ok = True

        def json(self) -> list[dict[str, Any]]:
            return [{"securitiesAccount": {"accountNumber": "1"}}]

    class Auth:
        def get_account_token(self) -> str:
            return "tok"

    calls: list[dict[str, Any]] = []

    def fake(url: str, **kw: Any) -> Resp:
        calls.append({"url": url, **kw})
        return Resp()

    monkeypatch.setattr(tls_mod, "tls_get", fake)
    monkeypatch.setattr(type(execution.schwab_circuit), "connection_stable", property(lambda self: True), raising=False)
    out = execution.get_account_status(auth=Auth())
    assert out == {"accounts": [{"securitiesAccount": {"accountNumber": "1"}}], "account_ids": ["1"]}
    assert calls[0]["url"].endswith("/trader/v1/accounts")
    assert calls[0]["params"] == {"fields": "positions"}
    assert calls[0]["headers"]["Authorization"] == "Bearer tok"


def test_bench_defaults_and_smoke() -> None:
    full = bench.parse_args([])
    assert full.warm >= 50 and full.legacy_intel_refresh is True
    smoke = bench.parse_args(["--smoke"])
    assert smoke.warm < full.warm and smoke.legacy_intel_refresh is False
    assert bench.PORT == 8182


def test_bench_redacts_secret_and_classifies() -> None:
    client = bench.Client("s3cret", 1)
    assert client.redact("bad s3cret") == "bad [redacted]"
    assert bench.classify(bench.Sample("x", 200, 0.1, freshness="fresh")) == "miss"
    assert bench.classify(bench.Sample("x", 200, 0.1, freshness="pending")) == "miss_background"
    assert (
        bench.classify(bench.Sample("x", 200, 0.1, freshness="stale", cache_status="hit")) == "stale_while_revalidate"
    )
    assert bench.classify(bench.Sample("x", 200, 0.1, freshness="cached")) == "hit"
    assert bench.classify(bench.Sample("x", 200, 0.1, ok=False)) == "error"
    stats = bench.latency_stats([float(i) for i in range(101)])
    assert stats["p50"] == 50.0 and stats["p99"] == 99.0


def test_bench_polls_intel_until_complete() -> None:
    states = iter(["queued", "running", "complete"])
    paths: list[str] = []

    class Fake:
        def get(self, ep: Any, path: str, **kw: Any) -> Any:
            paths.append(path)
            status = next(states)
            data = {
                "meta": {"freshness": "fresh" if status == "complete" else "pending", "cache": {"status": "miss"}},
                "research": {"job_id": "j1", "status": status, "sections": {"overview": {"status": "ready"}}},
            }
            fresh, cache = bench._freshness(data)
            return bench.Sample("position_intel", 200, 0.01, ok=True, freshness=fresh, cache_status=cache, data=data)

    out = bench.intel_background(Fake(), 5.0, 0.0, "actor", True)
    primary = out["primary"]
    assert out["measured"] == "primary"
    assert primary["mode"] == "background" and primary["completed"] and primary["polls"] == 2
    assert "hydrate=1" in paths[0] and "job_id=j1" in paths[1]
    assert "overview" in primary["section_ready_seconds"]


def test_bench_report_refuses_historical_artifact(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        bench.write_report({}, tmp_path / "apex_omega_runtime_bench.json")
    path = bench.write_report({"a": 1}, tmp_path / "x.json")
    assert json.loads(path.read_text(encoding="utf-8")) == {"a": 1}
