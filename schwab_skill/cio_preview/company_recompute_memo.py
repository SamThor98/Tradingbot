"""Preview-only compact recomputation memo for exact signed history adapters.

Postpones expensive filing parsing on a prospective memo hit. All original
scope, pin, digest, identity, submission, clock, signed-result and response
checks still execute. A hit is admitted only after the original assembler
has successfully read all exact pinned inputs and verified its base history.
No original bytes, parsed HTML/facts, or response envelopes are retained.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
from collections import OrderedDict
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from types import ModuleType
from typing import Any

ADAPTER_CAT = "3dff717c1080fd0ba82ee51170f451765fd4341e1aae2d95679b3497212fa849"
ADAPTER_WMT = "16531eacce5f616ef652f313988443b163d7a10765bc04dde05f4273a2e31289"
CUTOFF = "2026-12-29"
Scope = tuple[str, str, str]
Signature = tuple[tuple[int, ...], ...]
MAX_ROWS_BYTES = 256_000
MAX_OBSERVATIONS = 128
REPARSE_POINT = 0x400


class GenerationChanged(RuntimeError):
    """Current request did not observe a stable verified source generation."""


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def _lexical_signature(
    path: Path, *, allow_directory: bool = False, allow_missing: bool = False
) -> Signature | None:
    """Check the original lexical path and every ancestor, root first.

    Directory identity is tracked even when only its child is a pinned file.
    Missing path is admissible only before original helper/first file check.
    """
    if not path.is_absolute() or ".." in path.parts:
        return None
    result = []
    try:
        for item in (*reversed(path.parents), path):
            try:
                info = item.lstat()
            except FileNotFoundError:
                if not allow_missing:
                    return None
                result.append((0,))
                continue
            if (
                stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & REPARSE_POINT
            ):
                return None
            if stat.S_ISDIR(info.st_mode):
                if item == path and not allow_directory:
                    return None
                result.append((1, info.st_dev, info.st_ino))
            elif item == path and stat.S_ISREG(info.st_mode):
                result.append(
                    (
                        2,
                        info.st_dev,
                        info.st_ino,
                        info.st_size,
                        info.st_mtime_ns,
                        info.st_ctime_ns,
                    )
                )
            else:
                return None
    except OSError:
        return None
    return tuple(result)


def _lexically_plain(path: Path) -> bool:
    return (
        _lexical_signature(path, allow_directory=True, allow_missing=True) is not None
    )


def _plain_signature(path: Path) -> Signature | None:
    return _lexical_signature(path)


def _same_lexical_path(original: Path, resolved: Path) -> bool:
    # normpath/normcase do not resolve symlinks or junctions. A rebound path
    # from the original resolver must never become the cached read target.
    return (
        original.is_absolute()
        and resolved.is_absolute()
        and ".." not in original.parts
        and ".." not in resolved.parts
        and os.path.normcase(os.path.normpath(str(original)))
        == os.path.normcase(os.path.normpath(str(resolved)))
    )


@dataclass(frozen=True)
class Entry:
    manifest_sha256: str
    rows_json: bytes


@dataclass
class RequestObservation:
    module: ModuleType
    scope: Scope
    candidate: Entry | None
    paths: dict[Path, Signature] = field(default_factory=dict)
    observations: list[tuple[str, str, int, Signature]] = field(default_factory=list)
    parse_count: int = 0
    pending: Entry | None = None
    hit: bool = False

    def observe_path(self, path: Path, signature: Signature) -> bool:
        if len(self.paths) >= MAX_OBSERVATIONS and path not in self.paths:
            return False
        if path in self.paths and self.paths[path] != signature:
            return False
        self.paths[path] = signature
        return True

    def path_helper(self, original: Callable, path: Path, args: tuple):
        before = _lexical_signature(path, allow_directory=True, allow_missing=True)
        if before is None or not self.observe_path(path, before):
            return None
        resolved = original(*args)
        if resolved is None or not _same_lexical_path(path, resolved):
            return None
        after = _lexical_signature(path, allow_directory=True, allow_missing=True)
        if after != before:
            return None
        return resolved

    def read(
        self,
        original: Callable,
        path: Path,
        member: str | None,
        args: tuple,
        kwargs: dict,
    ):
        # Original functions retain their own canonical-root, path, size and
        # zip-member validation; no source path is synthesized by this memo.
        before = _plain_signature(path)
        if before is None:
            return None, "fixed_input_missing_or_unsafe"
        if not self.observe_path(path, before):
            return None, "fixed_input_read_race"
        raw, error = original(path, *args, **kwargs)
        if error is not None or raw is None:
            return raw, error
        after = _plain_signature(path)
        if after != before:
            return None, "fixed_input_read_race"
        if len(self.observations) >= MAX_OBSERVATIONS:
            raise GenerationChanged("too many fixed source observations")
        # The unchanged original adapter independently compares this exact raw
        # reading's SHA-256 to its fixed pin after this wrapper returns.
        self.observations.append(
            (
                str(path) + (f"::{member}" if member else ""),
                _digest(raw),
                len(raw),
                before,
            )
        )
        return raw, None

    def stable(self) -> bool:
        return bool(self.paths) and all(
            _lexical_signature(path, allow_directory=True, allow_missing=True)
            == signature
            for path, signature in self.paths.items()
        )

    def identity(self) -> str:
        # Adapter SHA commits the entire reviewed code and its fixed pin
        # constants, including validation policy. The ordered fresh manifest
        # commits every observed original file/member and generation.
        path_generations = sorted(
            ((str(path), sig) for path, sig in self.paths.items()),
            key=lambda row: os.path.normcase(row[0]),
        )
        return _digest(
            _canonical(
                (self.scope, self.observations, path_generations, self.parse_count)
            )
        )


_CURRENT: ContextVar[RequestObservation | None] = ContextVar(
    "company_recompute_request", default=None
)
_INSTALL_LOCK = Lock()


class CompactRecomputeMemo:
    def __init__(self, scopes: dict[Scope, int], *, max_entries: int = 3):
        if not 1 <= max_entries <= 3:
            raise ValueError("invalid memo bound")
        self._scopes = dict(scopes)
        self._scope_locks = {scope: Lock() for scope in scopes}
        self._lock = Lock()
        self._entries: OrderedDict[Scope, Entry] = OrderedDict()
        self._max_entries = max_entries
        self.hits = 0
        self.misses = 0

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self.hits = self.misses = 0

    def _install(self, module: ModuleType, recompute_name: str) -> None:
        # Signed adapter is loaded/verified before this call; wrappers are
        # permanently installed once, not toggled per thread/request.
        with _INSTALL_LOCK:
            if getattr(module, "_preview_compact_wrapper_installed", False):
                return
            original_read = module._read_exact_file
            original_zip = module._read_zip_member
            original_join = module._safe_join
            original_root = module._contained_root
            original_parse = module.parse_ixbrl_bytes
            original_recompute = getattr(module, recompute_name)

            def ctx():
                current = _CURRENT.get()
                return (
                    current
                    if current is not None and current.module is module
                    else None
                )

            def safe_root(path):
                current = ctx()
                if current is None:
                    return original_root(path)
                return current.path_helper(original_root, path, (path,))

            def safe_join(root, *parts):
                current = ctx()
                if current is None:
                    return original_join(root, *parts)
                if any(
                    not str(part)
                    or str(part) in {".", ".."}
                    or "/" in str(part)
                    or "\\" in str(part)
                    or ":" in str(part)
                    for part in parts
                ):
                    return None
                return current.path_helper(
                    original_join, root.joinpath(*parts), (root, *parts)
                )

            def read(path, *args, **kwargs):
                current = ctx()
                if current is None:
                    return original_read(path, *args, **kwargs)
                return current.read(original_read, path, None, args, kwargs)

            def read_zip(zip_path, member, *args, **kwargs):
                current = ctx()
                if current is None:
                    return original_zip(zip_path, member, *args, **kwargs)
                return current.read(
                    original_zip, zip_path, member, (member, *args), kwargs
                )

            def parse(raw):
                current = ctx()
                if current is None:
                    return original_parse(raw)
                current.parse_count += 1
                if current.candidate is not None:
                    # Only the reviewed recompute function consumes "parsed".
                    # No raw or parsed data gets stored by this branch.
                    return {"deferred_verified_filing": _digest(raw)}
                return original_parse(raw)

            def recompute(*args, **kwargs):
                current = ctx()
                if current is None:
                    return original_recompute(*args, **kwargs)
                if (
                    current.parse_count != self._scopes[current.scope]
                    or not current.stable()
                ):
                    return None, "verified_source_generation_changed"
                manifest = current.identity()
                if current.candidate is not None:
                    if current.candidate.manifest_sha256 != manifest:
                        return None, "verified_source_generation_changed"
                    current.hit = True
                    # Fresh object every time; no caller mutation of memo.
                    return json.loads(current.candidate.rows_json), None
                rows, error = original_recompute(*args, **kwargs)
                if error is None and isinstance(rows, list) and len(rows) == 12:
                    encoded = _canonical(rows)
                    if len(encoded) <= MAX_ROWS_BYTES:
                        current.pending = Entry(manifest, encoded)
                return rows, error

            module._safe_join = safe_join
            module._contained_root = safe_root
            module._read_exact_file = read
            module._read_zip_member = read_zip
            module.parse_ixbrl_bytes = parse
            setattr(module, recompute_name, recompute)
            module._preview_compact_wrapper_installed = True

    def run(
        self, module: ModuleType, scope: Scope, assemble_name: str, recompute_name: str
    ):
        """Call unchanged assembler; only compact calculations may be reused."""
        if scope not in self._scopes:
            raise GenerationChanged("invalid fixed memo scope")
        _, ticker, cutoff = scope
        self._install(module, recompute_name)
        # Per approved scope only; serializes same-scope cold misses and
        # bounds cold parse allocations. Other scope requests have own context.
        with self._scope_locks[scope]:
            with self._lock:
                candidate = self._entries.get(scope)
            current = RequestObservation(module, scope, candidate)
            token = _CURRENT.set(current)
            try:
                payload = getattr(module, assemble_name)(
                    ticker, cutoff, audience="operator"
                )
                if not isinstance(payload, dict) or payload.get("ok") is not True:
                    with self._lock:
                        self._entries.pop(scope, None)
                    return payload
                if not current.stable():
                    raise GenerationChanged("changed during completed assembly")
                with self._lock:
                    if current.hit:
                        self.hits += 1
                        if scope in self._entries:
                            self._entries.move_to_end(scope)
                    elif current.pending:
                        self.misses += 1
                        self._entries[scope] = current.pending
                        self._entries.move_to_end(scope)
                        while len(self._entries) > self._max_entries:
                            self._entries.popitem(last=False)
                return payload
            except Exception:
                with self._lock:
                    self._entries.pop(scope, None)
                raise
            finally:
                _CURRENT.reset(token)


MEMO = CompactRecomputeMemo(
    {
        (ADAPTER_CAT, "CAT", CUTOFF): 12,
        (ADAPTER_CAT, "AVGO", CUTOFF): 12,
        (ADAPTER_WMT, "WMT", CUTOFF): 15,
    }
)
