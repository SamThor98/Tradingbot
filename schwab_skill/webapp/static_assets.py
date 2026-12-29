"""Content-versioned static-asset helpers.

There is no JS build step. The server keeps an in-memory manifest of the
static tree's content hashes and derives one build version from that manifest
and the loaded backend tree. The manifest is re-checked with a stat scan when
HTML is rendered; only changed files are rehashed.

Every module URL on a page carries the same ``?v=<build>``. An import map in
``<head>`` rewrites bare ``/static/*.js`` specifiers, including relative
nested imports, to that URL so each ES module has a single identity.
JS, CSS and HTML keep ``Cache-Control: no-cache, must-revalidate`` so an
unversioned request still revalidates.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import posixpath
import re
import stat
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import anyio
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .runtime_identity import UI_CONTRACT_VERSION, RuntimeIdentity, combine_digests, file_digest, runtime_identity

LOG = logging.getLogger(__name__)

STATIC_ROOT = Path(__file__).resolve().parent / "static"
_ASSET_SUFFIXES = frozenset(
    {
        ".js",
        ".mjs",
        ".css",
        ".html",
        ".json",
        ".map",
        ".svg",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".ico",
        ".woff",
        ".woff2",
    }
)
_MODULE_SUFFIXES = (".js", ".mjs")
_IMPORT_MAP_TOKEN = "__ASSET_IMPORT_MAP__"
_IDENTITY_TOKEN = "__RUNTIME_IDENTITY_JSON__"
_IMPORT_MAP_RE = re.compile(r"<script\s+type=[\"']importmap[\"']\s*>.*?</script>", re.IGNORECASE | re.DOTALL)
_BARE_ASSET_RE = re.compile(r"""(["'])(/static/[^"'?#\s]+\.(?:js|mjs|css))\1""")
_CSS_IMPORT_RE = re.compile(r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)""", re.IGNORECASE)
_CSS_IMPORT_TARGET_RE = re.compile(r"""(@import\s+(?:url\(\s*)?["']?)([^"')\s;]+)""", re.IGNORECASE)


@dataclass(frozen=True)
class AssetManifest:
    root: Path
    assets: dict[str, str]
    assets_tree: str
    build: str
    version: str
    identity: RuntimeIdentity
    css_imports: dict[str, tuple[str, ...]]

    def url(self, rel: str) -> str:
        return f"/static/{quote(rel)}?v={self.version}"

    def import_map(self) -> dict[str, dict[str, str]]:
        imports = {
            f"/static/{quote(rel)}": self.url(rel) for rel in sorted(self.assets) if rel.endswith(_MODULE_SUFFIXES)
        }
        return {"imports": imports}

    def public(self) -> dict[str, Any]:
        return {
            **self.identity.public(),
            "assets_tree": self.assets_tree,
            "build": self.build,
            "asset_version": self.version,
            "asset_files": len(self.assets),
        }


def _build_version(identity: RuntimeIdentity, build: str) -> str:
    marker = {"committed": "", "working_tree": "-dirty", "unknown": "-unverified"}.get(identity.source_state, "")
    return f"{identity.revision}{marker}-{build}"


class AssetManifestCache:
    """Stat-checked content manifest for one static directory."""

    def __init__(self, root: Path, identity: RuntimeIdentity | None = None) -> None:
        self.root = Path(root).resolve()
        self._identity = identity
        self._lock = threading.Lock()
        self._files: dict[str, tuple[tuple[int, int], str]] = {}
        self._css: dict[str, tuple[str, ...]] = {}
        self._manifest: AssetManifest | None = None
        self.hashes_computed = 0

    def _scan(self) -> dict[str, tuple[int, int]]:
        seen: dict[str, tuple[int, int]] = {}
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "node_modules"]
            for filename in filenames:
                if filename.startswith(".") or Path(filename).suffix.lower() not in _ASSET_SUFFIXES:
                    continue
                full = Path(dirpath, filename)
                try:
                    info = full.stat()
                except OSError:
                    continue
                seen[full.relative_to(self.root).as_posix()] = (info.st_mtime_ns, info.st_size)
        return seen

    def refresh(self) -> AssetManifest:
        with self._lock:
            seen = self._scan()
            changed = self._manifest is None or set(seen) != set(self._files)
            files: dict[str, tuple[tuple[int, int], str]] = {}
            for rel, signature in seen.items():
                prior = self._files.get(rel)
                if prior is not None and prior[0] == signature:
                    files[rel] = prior
                    continue
                path = self.root / rel
                try:
                    digest = file_digest(path)
                except OSError:
                    changed = True
                    continue
                self.hashes_computed += 1
                files[rel] = (signature, digest)
                changed = True
                if rel.endswith(".css"):
                    try:
                        text = path.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        text = ""
                    imports = tuple(_CSS_IMPORT_RE.findall(text))
                    if imports:
                        self._css[rel] = imports
                    else:
                        self._css.pop(rel, None)
            self._files = files
            if changed or self._manifest is None:
                identity = self._identity or runtime_identity()
                assets = {rel: digest for rel, (_, digest) in files.items()}
                assets_tree = combine_digests(assets.items())
                build = combine_digests((("backend", identity.backend_tree), ("assets", assets_tree)))
                self._manifest = AssetManifest(
                    root=self.root,
                    assets=assets,
                    assets_tree=assets_tree,
                    build=build,
                    version=_build_version(identity, build),
                    identity=identity,
                    css_imports={rel: refs for rel, refs in self._css.items() if rel in assets},
                )
            return self._manifest

    def built(self) -> AssetManifest | None:
        return self._manifest

    def current(self) -> AssetManifest:
        manifest = self._manifest
        return manifest if manifest is not None else self.refresh()


_caches: dict[Path, AssetManifestCache] = {}
_caches_lock = threading.Lock()


def manifest_cache(root: Path = STATIC_ROOT) -> AssetManifestCache:
    key = Path(root).resolve()
    with _caches_lock:
        cache = _caches.get(key)
        if cache is None:
            cache = _caches[key] = AssetManifestCache(key)
        return cache


def asset_manifest(root: Path = STATIC_ROOT, *, refresh: bool = False) -> AssetManifest:
    cache = manifest_cache(root)
    return cache.refresh() if refresh else cache.current()


def app_version() -> str:
    """Content-based build version used for cache-busting URLs."""
    return asset_manifest(refresh=True).version


_HTML_NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, must-revalidate",
    "Pragma": "no-cache",
}


def _inline_json(payload: Any) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")


def version_html(text: str, manifest: AssetManifest, extra_replacements: dict[str, str] | None = None) -> str:
    """Return HTML whose static references all share one build version."""
    has_modules = 'type="module"' in text or "type='module'" in text
    import_map = _inline_json(manifest.import_map())
    placeholder = "\x00IMPORT_MAP\x00"
    if _IMPORT_MAP_TOKEN in text:
        text = text.replace(_IMPORT_MAP_TOKEN, placeholder)
    elif has_modules:
        text = _IMPORT_MAP_RE.sub("", text)
        head_end = text.lower().find("</head>")
        if head_end >= 0:
            tag = f'<script type="importmap">{placeholder}</script>\n  '
            text = text[:head_end] + tag + text[head_end:]

    def _versioned(match: re.Match[str]) -> str:
        rel = match.group(2)[len("/static/") :]
        if rel not in manifest.assets:
            return match.group(0)
        return f"{match.group(1)}{manifest.url(rel)}{match.group(1)}"

    text = _BARE_ASSET_RE.sub(_versioned, text)
    text = text.replace("__APP_VERSION__", manifest.version)
    text = text.replace(_IDENTITY_TOKEN, _inline_json(manifest.public()))
    text = text.replace(placeholder, import_map)
    for token, value in (extra_replacements or {}).items():
        text = text.replace(token, value)
    return text


def version_css_imports(text: str, rel: str, manifest: AssetManifest) -> str:
    """Point local ``@import`` targets at the manifest's versioned URLs."""
    base = posixpath.dirname(rel)

    def _rewrite(match: re.Match[str]) -> str:
        target = match.group(2)
        if "?" in target or "#" in target or "://" in target or target.startswith("//"):
            return match.group(0)
        if target.startswith("/static/"):
            resolved = target[len("/static/") :]
        elif target.startswith("/"):
            return match.group(0)
        else:
            resolved = posixpath.normpath(posixpath.join(base, target))
        if resolved not in manifest.assets:
            return match.group(0)
        return f"{match.group(1)}{manifest.url(resolved)}"

    return _CSS_IMPORT_TARGET_RE.sub(_rewrite, text)


def _html_response(text: str, manifest: AssetManifest) -> HTMLResponse:
    headers = {
        **_HTML_NO_CACHE_HEADERS,
        "X-Runtime-Build": manifest.build,
        "X-Asset-Version": manifest.version,
        "X-UI-Contract": UI_CONTRACT_VERSION,
    }
    return HTMLResponse(content=text, headers=headers)


def _root_for(path: Path) -> Path:
    parent = Path(path).resolve().parent
    return STATIC_ROOT if parent == STATIC_ROOT or STATIC_ROOT in parent.parents else parent


def render_versioned_html(
    path: Path,
    extra_replacements: dict[str, str] | None = None,
) -> HTMLResponse:
    """Read an HTML file, inject the content version, return no-cache HTML.

    The HTML may include ``__APP_VERSION__`` in any asset URL it wants
    cache-busted (e.g. ``/static/app.js?v=__APP_VERSION__``).
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        LOG.warning("render_versioned_html: missing %s", path)
        return HTMLResponse(status_code=404, content="Not Found")
    manifest = asset_manifest(_root_for(path), refresh=True)
    return _html_response(version_html(text, manifest, extra_replacements), manifest)


def render_dashboard_html(path: Path) -> HTMLResponse:
    """Dashboard HTML with cache-busted assets plus an inline Scan studio catalog.

    Restarting uvicorn is not enough if the browser keeps a cached ES module
    that never called ``/api/scan-catalog``. Embedding the catalog in the
    no-cache HTML means a refresh after restart paints all sleeves immediately.
    """
    from core.scan_catalog import build_scan_catalog_payload

    payload = json.dumps(build_scan_catalog_payload(), separators=(",", ":"), ensure_ascii=True)
    payload = payload.replace("<", "\\u003c")
    return render_versioned_html(path, extra_replacements={"__SCAN_CATALOG_JSON__": payload})


class NoCacheStaticFiles(StaticFiles):
    """``StaticFiles`` that forces browser revalidation on JS/CSS/HTML.

    Falls back to default behavior for fonts, images, etc. so they keep
    benefiting from heuristic caching.
    """

    _REVALIDATE_SUFFIXES = (".js", ".mjs", ".css", ".html", ".map", ".json")

    async def get_response(self, path: str, scope: Any) -> Response:
        lowered = path.lower()
        if lowered.endswith(".html") and scope.get("method") == "GET" and self.directory is not None:
            rendered = await anyio.to_thread.run_sync(self._render_html, path)
            if rendered is not None:
                return rendered
        if lowered.endswith(".css") and scope.get("method") == "GET" and self.directory is not None:
            cache = manifest_cache(Path(str(self.directory)))
            rel = path.replace("\\", "/")
            built = cache.built()
            if built is not None and rel in built.css_imports:
                rewritten = await anyio.to_thread.run_sync(self._render_css, path, rel, scope)
                if rewritten is not None:
                    return rewritten
        response = await super().get_response(path, scope)
        if lowered.endswith(self._REVALIDATE_SUFFIXES):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    def _render_css(self, path: str, rel: str, scope: Any) -> Response | None:
        try:
            full_path, info = self.lookup_path(path)
            if info is None or not stat.S_ISREG(info.st_mode):
                return None
            text = Path(full_path).read_text(encoding="utf-8")
        except (OSError, ValueError, UnicodeDecodeError):
            return None
        manifest = asset_manifest(Path(str(self.directory)))
        body = version_css_imports(text, rel, manifest).encode("utf-8")
        etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
        headers = {"Cache-Control": "no-cache, must-revalidate", "ETag": etag}
        for name, value in scope.get("headers") or ():
            if name == b"if-none-match" and etag in value.decode("latin-1"):
                return Response(status_code=304, headers=headers)
        return Response(content=body, media_type="text/css", headers=headers)

    def _render_html(self, path: str) -> HTMLResponse | None:
        try:
            full_path, info = self.lookup_path(path)
        except (OSError, ValueError):
            return None
        if info is None or not stat.S_ISREG(info.st_mode):
            return None
        target = Path(full_path)
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        if "/static/" not in text:
            return None
        if "__SCAN_CATALOG_JSON__" in text:
            return render_dashboard_html(target)
        manifest = asset_manifest(Path(str(self.directory)), refresh=True)
        return _html_response(version_html(text, manifest), manifest)


__all__ = [
    "AssetManifest",
    "AssetManifestCache",
    "app_version",
    "asset_manifest",
    "render_versioned_html",
    "render_dashboard_html",
    "version_html",
    "NoCacheStaticFiles",
]
