"""Report149 direct-ASGI and isolated source-fixture regressions.

No live sockets, no production writes. Source mutation tests modify only
new fixture copies under the supplied isolated basetemp.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import shutil
import time
import zipfile
from pathlib import Path

import cat_avgo_net_income_dispatch as cat
import test_preview
import wmt_reconciled_dispatch as wmt
from company_recompute_memo import (
    _CURRENT,
    CUTOFF,
    MAX_ROWS_BYTES,
    MEMO,
    CompactRecomputeMemo,
    Entry,
    GenerationChanged,
    _plain_signature,
)
from test_preview_driver_cache import ROUTES

ROOT = Path(__file__).resolve().parent
BASE = Path(r"D:\TradingBot_cio_preview_driver_cache_20261230")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(value):
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items() if key != "elapsed_ms"}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def test_actual_route_equality_and_timing(monkeypatch):
    MEMO.clear()
    observations = []
    original_run = MEMO.run

    def baseline(module, scope, assemble, recompute):
        _, ticker, as_of = scope
        return getattr(module, assemble)(ticker, as_of, audience="operator")

    for ticker, endpoint in (
        ("CAT", "reconciled-net-income-operating-history"),
        ("WMT", "reconciled-wmt-operating-history"),
        ("AVGO", "reconciled-net-income-operating-history"),
        ("MSFT", "candidate-company-operating-history"),
        ("AAPL", "company-operating-history"),
    ):
        url = f"/api/research-desk/{endpoint}?ticker={ticker}&as_of={CUTOFF}"
        samples = []
        for phase in ("original", "cold", "warm", "warm2"):
            monkeypatch.setattr(
                MEMO, "run", baseline if phase == "original" else original_run
            )
            started = time.perf_counter()
            response = test_preview.asgi_request("GET", url)
            elapsed = (time.perf_counter() - started) * 1000
            body = json.loads(response["text"])
            assert response["status"] == 200 and body.get("ok") is True
            assert response["headers"]["cache-control"] == "no-store"
            data = body["data"]
            assert data["ok"] is True
            assert data["ticker"] == ticker and data["status"] in {"ok", "partial"}
            assert data["quarter_count"] == 12
            samples.append((clean(body), elapsed, data["status"]))
        assert all(sample[0] == samples[0][0] for sample in samples)
        if ticker in {"CAT", "WMT", "AVGO"}:
            assert max(x[1] for x in samples[2:]) < samples[0][1] * 0.85, ticker
        observations.append(
            {
                "ticker": ticker,
                "status": samples[0][2],
                "canonical_sha256": digest(
                    json.dumps(
                        samples[0][0], sort_keys=True, separators=(",", ":")
                    ).encode()
                ),
                "original_ms": round(samples[0][1], 3),
                "cold_ms": round(samples[1][1], 3),
                "warm_ms": round(samples[2][1], 3),
                "warm2_ms": round(samples[3][1], 3),
            }
        )
    monkeypatch.setattr(MEMO, "run", original_run)
    assert MEMO.hits == 6 and MEMO.misses == 3
    assert len(MEMO._entries) == 3
    for entry in MEMO._entries.values():
        assert isinstance(entry, Entry)
        assert len(entry.rows_json) <= MAX_ROWS_BYTES
        assert len(json.loads(entry.rows_json)) == 12
    assert _CURRENT.get() is None
    receipt = {
        "rows": observations,
        "memo_hits": MEMO.hits,
        "memo_misses": MEMO.misses,
        "stored_bytes": [len(entry.rows_json) for entry in MEMO._entries.values()],
        "live_ports_called": False,
    }
    (ROOT / "out" / "company_cache_timings.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )


def test_twenty_routes_unchanged_surface():
    rows = []
    for url in ROUTES:
        response = test_preview.asgi_request("GET", url)
        assert (
            response["status"] == 200
            and response["headers"]["cache-control"] == "no-store"
        )
        body = json.loads(response["text"])
        assert body["ok"] is True
        rows.append(
            {
                "url": url,
                "http": 200,
                "ok": True,
                "data_status": (body.get("data") or {}).get("status"),
            }
        )
    assert len(rows) == 20
    assert (
        test_preview.asgi_request("GET", "/api/research-desk/portfolio")["status"]
        == 404
    )
    (ROOT / "out" / "company_cache_twenty_routes.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf-8"
    )
    for file in (
        "preview_app.py",
        "preview.js",
        "index.html",
        "preview.css",
        "guards.py",
        "launch_preview.py",
        "reconciled_net_income_operating_history_route.py",
        "reconciled_wmt_operating_history_route.py",
    ):
        assert (ROOT / file).read_bytes() == (BASE / file).read_bytes()


def test_invalid_scope_never_enters_memo(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("invalid request entered compact memo")

    monkeypatch.setattr(MEMO, "run", denied)
    for endpoint, ticker, extra in (
        ("reconciled-net-income-operating-history", "MSFT", ""),
        ("reconciled-net-income-operating-history", "CAT", "&ticker=AVGO"),
        ("reconciled-wmt-operating-history", "CAT", ""),
        ("reconciled-wmt-operating-history", "WMT", "&path=outside"),
    ):
        status, body = test_preview.asgi_json(
            "GET",
            f"/api/research-desk/{endpoint}?ticker={ticker}&as_of={CUTOFF}{extra}",
        )
        assert status == 200 and body["ok"] is True and body["data"]["ok"] is False
        assert not body["data"]["quarters"]
    for endpoint, ticker in (
        ("reconciled-net-income-operating-history", "CAT"),
        ("reconciled-wmt-operating-history", "WMT"),
    ):
        status, body = test_preview.asgi_json(
            "GET", f"/api/research-desk/{endpoint}?ticker={ticker}&as_of=2020-01-01"
        )
        assert status == 200 and body["data"]["ok"] is False


def fixture_adapter(dispatch, ticker, tmp_path):
    raw, error = dispatch.verify_signed_adapter_bytes()
    assert raw is not None and error is None
    module, error = dispatch._exec_verified_adapter_bytes(raw)
    assert module is not None and error is None
    original_read = module._read_exact_file
    original_zip = module._read_zip_member
    paths = set()
    members = set()

    def trace_read(path, *args, **kwargs):
        paths.add(path)
        return original_read(path, *args, **kwargs)

    def trace_zip(path, member, *args, **kwargs):
        members.add((path, member))
        return original_zip(path, member, *args, **kwargs)

    module._read_exact_file = trace_read
    module._read_zip_member = trace_zip
    assemble = (
        "assemble_wmt_reconciled_operating_history"
        if ticker == "WMT"
        else "assemble_cat_avgo_net_income_operating_history"
    )
    recompute = "_recompute_wmt" if ticker == "WMT" else "_recompute_issuer"
    baseline = getattr(module, assemble)(ticker, CUTOFF, audience="operator")
    assert baseline["ok"] is True
    module._read_exact_file = original_read
    module._read_zip_member = original_zip

    def local(path):
        resolved = path.resolve()
        assert resolved.drive.upper() == "D:" and _plain_signature(resolved) is not None
        return tmp_path.joinpath(*resolved.parts[1:])

    for path in sorted(paths):
        fixture = local(path)
        fixture.parent.mkdir(parents=True, exist_ok=True)
        assert not fixture.exists()
        shutil.copy2(path, fixture)
    for path, member in sorted(members):
        fixture = local(path)
        fixture.parent.mkdir(parents=True, exist_ok=True)
        with (
            zipfile.ZipFile(path) as source,
            zipfile.ZipFile(fixture, "a", compression=zipfile.ZIP_DEFLATED) as dest,
        ):
            dest.writestr(member, source.read(member))
    for key, value in list(vars(module).items()):
        if isinstance(value, Path) and value.is_absolute():
            # The module's Path constants include directories and named files.
            mapped = tmp_path.joinpath(*value.resolve().parts[1:])
            setattr(module, key, mapped)
    scope = (dispatch.ADAPTER_SHA256, ticker, CUTOFF)
    memo = CompactRecomputeMemo({scope: 15 if ticker == "WMT" else 12})

    def invoke():
        return memo.run(module, scope, assemble, recompute)

    return module, memo, scope, invoke, baseline


def tamper_same_mtime(path):
    raw = path.read_bytes()
    old = path.stat()
    # Exact size and restored mtime: digest, not metadata, must reject.
    path.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
    return raw, old


def restore(path, raw, old):
    path.write_bytes(raw)
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))


def test_actual_wmt_shard_cik_submission_zip_and_filing_pin_tamper(tmp_path):
    module, memo, scope, invoke, baseline = fixture_adapter(wmt, "WMT", tmp_path)
    assert clean(invoke()) == clean(baseline)
    assert clean(invoke()) == clean(baseline)
    assert memo.hits == 1 and memo.misses == 1
    pinned = (
        module.COMPACT_DIR / module.CIK_MAP_NAME,
        module.SHARD_ROOT / "out" / "sec_submissions" / "CIK0000104169.json",
        module.SHARD_ROOT / "out" / "raw_shards" / "CIK0000104169-submissions-001.json",
        module.FILINGS_DIR / module.FILING_PINS[0]["relpath"],
        module.SHARD_ROOT / "out" / "wmt_validated_history.json",
    )
    for path in pinned:
        raw, old = tamper_same_mtime(path)
        response = invoke()
        assert response["ok"] is False and scope not in memo._entries
        assert not response["quarters"]
        restore(path, raw, old)
        assert clean(invoke()) == clean(baseline)
    # Zip member exact contents, not a zip container timestamp/signature shortcut.
    path = module.COMPANYFACTS_ZIP
    raw = path.read_bytes()
    old = path.stat()
    member = "CIK0000104169.json"
    with zipfile.ZipFile(path) as z:
        content = z.read(member)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(member, bytes([content[0] ^ 1]) + content[1:])
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert invoke()["ok"] is False and scope not in memo._entries
    restore(path, raw, old)
    assert clean(invoke()) == clean(baseline)


def test_actual_cat_other_issuer_filing_missing_and_same_bytes_replace(tmp_path):
    module, memo, scope, invoke, baseline = fixture_adapter(cat, "CAT", tmp_path)
    assert clean(invoke()) == clean(baseline)
    assert clean(invoke()) == clean(baseline)
    # The original verifies AVGO filings even on CAT. Removing one must not
    # permit a hit just because CAT's own twelve filings remain.
    path = module.FILINGS_DIR / next(
        p["relpath"] for p in module.FILING_PINS if p["ticker"] == "AVGO"
    )
    alt = path.with_suffix(".backup")
    assert not alt.exists()
    path.rename(alt)
    assert invoke()["ok"] is False and scope not in memo._entries
    alt.rename(path)
    assert clean(invoke()) == clean(baseline)
    # Replace a pinned file with identical bytes + timestamp but new inode.
    shutil.copy2(path, alt)
    os.replace(alt, path)
    assert invoke()["ok"] is False and scope not in memo._entries
    assert clean(invoke()) == clean(baseline)
    assert clean(invoke()) == clean(baseline)


def test_actual_concurrency_compact_size_and_failed_read_race(tmp_path, monkeypatch):
    _module, memo, scope, invoke, baseline = fixture_adapter(cat, "CAT", tmp_path)
    # Cold concurrent calls: only one recompute, waiters reverify originals.
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        responses = list(ex.map(lambda _: invoke(), range(3)))
    assert all(clean(row) == clean(baseline) for row in responses)
    assert memo.misses == 1 and memo.hits == 2
    entry = memo._entries[scope]
    assert (
        len(entry.rows_json) < MAX_ROWS_BYTES and len(json.loads(entry.rows_json)) == 12
    )
    # Mutating returned envelope can't poison compact computation or next call.
    responses[0]["quarters"][0]["net_income"]["raw"] = -999
    assert clean(invoke()) == clean(baseline)
    # Force a post-assembly signature change; check fail-closed and eviction.
    from company_recompute_memo import RequestObservation

    original = RequestObservation.stable
    count = 0

    def unstable(current):
        nonlocal count
        count += 1
        return original(current) and count == 1

    monkeypatch.setattr(RequestObservation, "stable", unstable)
    try:
        invoke()
    except GenerationChanged:
        pass
    else:
        raise AssertionError("post-assembly source race should reject")
    assert scope not in memo._entries and _CURRENT.get() is None


def test_plain_signature_rejects_traversal_and_reparse(tmp_path):
    target = tmp_path / "source.bin"
    target.write_bytes(b"fixture")
    assert _plain_signature(target) is not None
    assert _plain_signature(Path("relative.bin")) is None
    assert _plain_signature(tmp_path / ".." / tmp_path.name / "source.bin") is None
    assert _plain_signature(tmp_path / "missing.bin") is None
    link = tmp_path / "link.bin"
    try:
        link.symlink_to(target)
    except OSError:
        import pytest

        pytest.skip("OS does not grant fixture symlink creation")
    assert _plain_signature(link) is None


def test_lexical_reparse_ancestor_rejected_before_resolve(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace

    from company_recompute_memo import _lexically_plain

    parent = tmp_path / "dir"
    parent.mkdir()
    leaf = parent / "fixed.json"
    leaf.write_bytes(b"fixture")
    assert _lexically_plain(leaf)
    old = Path.lstat

    def fake_reparse(path, *args, **kwargs):
        info = old(path, *args, **kwargs)
        if path == parent:
            return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
        return info

    monkeypatch.setattr(Path, "lstat", fake_reparse)
    assert not _lexically_plain(leaf)
    assert _plain_signature(leaf) is None


def test_memo_rejects_resolver_rebinding_even_to_identical_bytes(tmp_path):
    module, memo, scope, invoke, baseline = fixture_adapter(wmt, "WMT", tmp_path)
    source = module.COMPACT_DIR / module.CIK_MAP_NAME
    alias = module.COMPACT_DIR / "aliased-cik.csv"
    shutil.copy2(source, alias)
    original_join = module._safe_join
    original_root = module._contained_root
    original_read = module._read_exact_file
    mode = "normal"
    reads = []

    def evil_join(root, *parts):
        resolved = original_join(root, *parts)
        if mode == "join" and resolved == source:
            return alias
        return resolved

    def evil_root(path):
        resolved = original_root(path)
        if mode == "root" and path == module.COMPACT_DIR:
            return tmp_path
        return resolved

    def spy_read(path, *args, **kwargs):
        reads.append(path)
        return original_read(path, *args, **kwargs)

    module._safe_join = evil_join
    module._contained_root = evil_root
    module._read_exact_file = spy_read
    assert clean(invoke()) == clean(baseline)
    assert clean(invoke()) == clean(baseline)
    mode = "join"
    assert invoke()["ok"] is False and scope not in memo._entries
    assert alias not in reads
    mode = "normal"
    assert clean(invoke()) == clean(baseline)
    mode = "root"
    assert invoke()["ok"] is False and scope not in memo._entries
