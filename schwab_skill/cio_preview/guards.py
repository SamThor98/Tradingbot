"""Runtime guards for the isolated research cache preview.

Install before importing dashboard modules. Uses sys.addaudithook as the
primary control, plus import denial for broker/runtime modules.
"""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path
from typing import Any

SERVE_HOST = "127.0.0.1"
SERVE_PORT = 8183
REPO_ROOT = Path(__file__).resolve().parents[2]

_INSTALLED = False
_SERVE_MODE = False
_DENIED_IMPORTS = frozenset(
    {
        "webapp.main",
        "execution",
        "schwab_auth",
    }
)
_DENIED_IMPORT_PREFIXES = (
    "webapp.main.",
    "execution.",
    "schwab_auth.",
)
_MUTATION_EVENTS = frozenset(
    {
        "os.remove",
        "os.unlink",
        "os.rename",
        "os.replace",
        "os.rmdir",
        "os.mkdir",
        "os.chmod",
        "os.truncate",
        "os.link",
        "os.symlink",
        "os.utime",
        "shutil.copyfile",
        "shutil.copymode",
        "shutil.copystat",
        "shutil.copytree",
        "shutil.move",
        "shutil.rmtree",
        "shutil.unpack_archive",
    }
)


class PreviewGuardError(RuntimeError):
    """Raised when a preview isolation rule is violated."""


class _BlockedDotenv:
    def __getattr__(self, name: str) -> Any:
        raise PreviewGuardError(f"dotenv blocked: {name}")

    def load_dotenv(self, *_args: Any, **_kwargs: Any) -> None:
        raise PreviewGuardError("dotenv blocked")

    def dotenv_values(self, *_args: Any, **_kwargs: Any) -> dict[str, str]:
        raise PreviewGuardError("dotenv blocked")

    def find_dotenv(self, *_args: Any, **_kwargs: Any) -> str:
        raise PreviewGuardError("dotenv blocked")


class _DenySensitiveImports:
    def find_spec(self, fullname: str, path: Any = None, target: Any = None) -> None:
        if _is_denied_module(fullname):
            raise PreviewGuardError(f"preview denied import: {fullname}")
        return None


def _is_denied_module(fullname: str) -> bool:
    name = str(fullname or "")
    if name in _DENIED_IMPORTS:
        return True
    return any(name.startswith(prefix) for prefix in _DENIED_IMPORT_PREFIXES)


def _is_dotenv_path(value: Any) -> bool:
    if value is None or isinstance(value, int):
        return False
    try:
        text = str(value).replace("\\", "/").lower()
    except Exception:
        return False
    if not text:
        return False
    name = text.rsplit("/", 1)[-1]
    return name == ".env" or name.startswith(".env.")


def _resolved_path(value: Any) -> Path | None:
    if value is None or isinstance(value, int):
        return None
    try:
        return Path(str(value)).resolve()
    except (OSError, RuntimeError, ValueError):
        return None


def _under_repo(value: Any) -> bool:
    resolved = _resolved_path(value)
    if resolved is None:
        return False
    try:
        resolved.relative_to(REPO_ROOT.resolve())
    except (OSError, ValueError):
        return False
    return True


def _open_is_write(mode: Any, flags: Any) -> bool:
    if isinstance(mode, str) and any(char in mode for char in "wax+"):
        return True
    if isinstance(flags, int):
        access = flags & (os.O_WRONLY | os.O_RDWR)
        if access in {os.O_WRONLY, os.O_RDWR}:
            return True
        if flags & getattr(os, "O_APPEND", 0) or flags & getattr(os, "O_TRUNC", 0) or flags & getattr(os, "O_CREAT", 0):
            return True
    return False


def _deny_repo_mutation(path: Any) -> None:
    if _under_repo(path):
        raise PreviewGuardError("repo write or mutation blocked")


def _inet_address(address: Any) -> tuple[str, int] | None:
    if not isinstance(address, tuple) or len(address) < 2:
        return None
    try:
        return str(address[0]), int(address[1])
    except (TypeError, ValueError):
        return None


def _bind_allowed(sock: Any, address: Any) -> bool:
    family = getattr(sock, "family", None)
    parsed = _inet_address(address)
    if family != socket.AF_INET or parsed is None:
        return False
    host, port_n = parsed
    if host != SERVE_HOST:
        return False
    return bool(_SERVE_MODE and port_n == SERVE_PORT)


def _getaddrinfo_allowed(args: tuple[Any, ...]) -> bool:
    host = args[0] if args else None
    return bool(_SERVE_MODE and str(host) == SERVE_HOST)


def _audit_hook(event: str, args: tuple[Any, ...]) -> None:
    if event == "open":
        path = args[0] if args else None
        mode = args[1] if len(args) > 1 else None
        flags = args[2] if len(args) > 2 else None
        if _is_dotenv_path(path):
            raise PreviewGuardError("dotenv file access blocked")
        if _open_is_write(mode, flags):
            _deny_repo_mutation(path)
        return
    if event in _MUTATION_EVENTS:
        for item in args:
            if isinstance(item, (str, Path)):
                _deny_repo_mutation(item)
        return
    if event == "socket.bind":
        sock = args[0] if args else None
        address = args[1] if len(args) > 1 else None
        if not _bind_allowed(sock, address):
            raise PreviewGuardError("socket bind blocked")
        return
    if event == "socket.getaddrinfo":
        if not _getaddrinfo_allowed(args):
            raise PreviewGuardError("socket.getaddrinfo blocked")
        return
    if event in {
        "socket.connect",
        "socket.gethostbyname",
        "socket.gethostbyaddr",
        "socket.getnameinfo",
        "socket.sendto",
        "socket.sendmsg",
        "subprocess.Popen",
        "os.system",
        "os.spawn",
        "os.posix_spawn",
        "os.exec",
        "os.startfile",
        "os.startfile/2",
    }:
        raise PreviewGuardError(f"{event} blocked")
    if event == "import":
        module = args[0] if args else ""
        if _is_denied_module(str(module)):
            raise PreviewGuardError(f"preview denied import: {module}")


def enable_serve_bind() -> None:
    """Allow AF_INET bind to 127.0.0.1:8183 for the real preview server only."""
    global _SERVE_MODE
    _SERVE_MODE = True


def serve_mode_enabled() -> bool:
    return _SERVE_MODE


def install_preview_guards() -> None:
    global _INSTALLED
    if _INSTALLED:
        return
    sys.dont_write_bytecode = True
    sys.modules["dotenv"] = _BlockedDotenv()  # type: ignore[assignment]
    sys.meta_path.insert(0, _DenySensitiveImports())
    for name in list(sys.modules):
        if _is_denied_module(name):
            raise PreviewGuardError(f"preview denied already-imported module: {name}")
    sys.addaudithook(_audit_hook)
    _INSTALLED = True
