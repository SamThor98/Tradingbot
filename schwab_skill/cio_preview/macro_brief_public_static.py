"""Dedicated pinned public macro brief reader. No generic path, no query trust."""

from __future__ import annotations

import hashlib
import stat
from pathlib import Path

PREVIEW_ROOT = Path(__file__).absolute().parent
ALLOWLIST_NAME = "MACRO_BRIEF_PUBLIC.json"
PAYLOAD_SHA256 = "6236c53a607df42290af46d07384c5382157d18adb0ca5c2548b49d827517ac5"
PAYLOAD_BYTES = 51698
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
HOST = "127.0.0.1"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    if stat.S_ISLNK(info.st_mode):
        return True
    attrs = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def path_chain_plain(path: Path) -> bool:
    current = path
    seen: set[Path] = set()
    while current not in seen:
        seen.add(current)
        if (current.exists() or current.is_symlink()) and is_reparse(current):
            return False
        parent = current.parent
        if parent == current:
            break
        current = parent
    return True


def canonical_payload_path() -> Path | None:
    name = ALLOWLIST_NAME
    if "/" in name or "\\" in name or name != Path(name).name:
        return None
    candidate = PREVIEW_ROOT / name
    if not path_chain_plain(PREVIEW_ROOT) or not path_chain_plain(candidate):
        return None
    try:
        resolved_root = PREVIEW_ROOT.resolve()
        resolved = candidate.resolve()
        resolved.relative_to(resolved_root)
    except (OSError, ValueError):
        return None
    if resolved.parent != resolved_root:
        return None
    if resolved.name != ALLOWLIST_NAME:
        return None
    if not resolved.is_file() or is_reparse(resolved):
        return None
    return resolved


def read_verified_payload() -> bytes | None:
    path = canonical_payload_path()
    if path is None:
        return None
    try:
        info = path.stat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    if info.st_size != PAYLOAD_BYTES:
        return None
    try:
        with path.open("rb") as handle:
            data = handle.read(PAYLOAD_BYTES + 1)
    except OSError:
        return None
    if len(data) != PAYLOAD_BYTES:
        return None
    if sha256_bytes(data) != PAYLOAD_SHA256:
        return None
    return data


def peer_is_trusted_loopback(client_host: str | None) -> bool:
    return client_host == HOST
