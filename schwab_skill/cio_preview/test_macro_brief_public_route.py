"""Dedicated macro brief route: query/peer reject before I/O, pin, reparse."""

# ruff: noqa: I001
# test_preview must import first so its event loop exists before preview guards.

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import test_preview as tp
import macro_brief_public_static as brief
import preview_app

PIN_SHA = "6236c53a607df42290af46d07384c5382157d18adb0ca5c2548b49d827517ac5"
PIN_BYTES = 51698
ROOT = Path(__file__).resolve().parent


async def _asgi(url: str, client: tuple[str, int] = ("127.0.0.1", 50000)) -> dict[str, object]:
    parsed = urlsplit(url)
    messages: list[dict[str, object]] = []

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, object]) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": parsed.path or "/",
        "raw_path": (url.split("#", 1)[0] if "?" in url else (parsed.path or "/")).encode("ascii"),
        "query_string": parsed.query.encode("ascii"),
        "headers": list(tp.DEFAULT_HEADERS),
        "client": client,
        "server": ("127.0.0.1", 8183),
    }
    await preview_app.app(scope, receive, send)
    start = next(item for item in messages if item.get("type") == "http.response.start")
    body = b"".join(item.get("body", b"") for item in messages if item.get("type") == "http.response.body")
    return {"status": start.get("status"), "body": body}


def asgi(url: str, client: tuple[str, int] = ("127.0.0.1", 50000)) -> dict[str, object]:
    return tp.LOOP.run_until_complete(_asgi(url, client))


def test_good_payload_exact_bytes() -> None:
    response = asgi("/MACRO_BRIEF_PUBLIC.json")
    assert response["status"] == 200
    body = response["body"]
    assert isinstance(body, (bytes, bytearray))
    assert len(body) == PIN_BYTES
    assert brief.sha256_bytes(body) == PIN_SHA
    assert body == (ROOT / "MACRO_BRIEF_PUBLIC.json").read_bytes()
    assert body == (ROOT / "transfer_macro_component" / "MACRO_BRIEF_PUBLIC.json").read_bytes()


def test_query_and_nonpeer_reject_before_io() -> None:
    opens: list[str] = []
    stats: list[str] = []
    original_open = Path.open
    original_stat = Path.stat
    original_lstat = Path.lstat

    def spy_open(self: Path, *args: object, **kwargs: object):
        opens.append(str(self))
        return original_open(self, *args, **kwargs)

    def spy_stat(self: Path, *args: object, **kwargs: object):
        stats.append(str(self))
        return original_stat(self, *args, **kwargs)

    def spy_lstat(self: Path, *args: object, **kwargs: object):
        stats.append("lstat:" + str(self))
        return original_lstat(self, *args, **kwargs)

    with patch.object(Path, "open", spy_open), patch.object(Path, "stat", spy_stat), patch.object(Path, "lstat", spy_lstat):
        query = asgi("/MACRO_BRIEF_PUBLIC.json?x=1")
        empty = asgi("/MACRO_BRIEF_PUBLIC.json?")
        peer = asgi("/MACRO_BRIEF_PUBLIC.json", client=("8.8.8.8", 50000))
    assert query["status"] == 400
    assert empty["status"] == 400
    assert peer["status"] == 403
    payload_hits = [item for item in opens + stats if item.endswith("MACRO_BRIEF_PUBLIC.json") or "MACRO_BRIEF_PUBLIC.json" in item]
    assert payload_hits == []


def test_hash_size_reparse_negative() -> None:
    with patch.object(brief, "is_reparse", return_value=True):
        assert brief.canonical_payload_path() is None
        assert brief.read_verified_payload() is None
        denied = asgi("/MACRO_BRIEF_PUBLIC.json")
        assert denied["status"] == 404

    original_stat = Path.stat

    def short_stat(self: Path, *args: object, **kwargs: object):
        info = original_stat(self, *args, **kwargs)
        if self.name == "MACRO_BRIEF_PUBLIC.json":
            return type("Stat", (), {"st_size": PIN_BYTES - 1, "st_mode": info.st_mode})()
        return info

    opens: list[str] = []
    original_open = Path.open

    def spy_open(self: Path, *args: object, **kwargs: object):
        opens.append(str(self))
        return original_open(self, *args, **kwargs)

    with patch.object(Path, "stat", short_stat), patch.object(Path, "open", spy_open):
        assert brief.read_verified_payload() is None
    assert not any(item.endswith("MACRO_BRIEF_PUBLIC.json") for item in opens)

    real = (ROOT / "MACRO_BRIEF_PUBLIC.json").read_bytes()
    tampered = bytes([real[0] ^ 1]) + real[1:]

    def fake_open(self: Path, *args: object, **kwargs: object):
        if self.name == "MACRO_BRIEF_PUBLIC.json":
            from io import BytesIO

            return BytesIO(tampered)
        return original_open(self, *args, **kwargs)

    with patch.object(Path, "open", fake_open):
        assert brief.read_verified_payload() is None
        denied = asgi("/MACRO_BRIEF_PUBLIC.json")
        assert denied["status"] == 404


def test_generic_static_path_removed() -> None:
    assert "/MACRO_BRIEF_PUBLIC.json" not in preview_app.STATIC_ALLOWLIST
    source = (ROOT / "preview_app.py").read_text(encoding="utf-8")
    assert "def preview_macro_brief_public" in source
    assert '@app.get("/MACRO_BRIEF_PUBLIC.json")\ndef preview_static' not in source.replace("\r\n", "\n")
