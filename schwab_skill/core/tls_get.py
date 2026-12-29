"""One-shot HTTPS GET that reuses a process-wide TLS trust context.

``requests.get`` parses the CA bundle on every new connection. This helper keeps
the same one-shot session semantics and shares only the verified ``SSLContext``.
No socket, cookie, header, credential, or response is shared between calls.
"""

from __future__ import annotations

import logging
import os
import ssl
import threading
from typing import Any

import requests
import requests.api
from requests.adapters import DEFAULT_CA_BUNDLE_PATH, HTTPAdapter
from requests.utils import get_environ_proxies
from urllib3.util import ssl_ as urllib3_ssl

LOG = logging.getLogger(__name__)

_STOCK_GET = requests.api.get
_STOCK_REQUEST = requests.api.request
_lock = threading.Lock()
_context: ssl.SSLContext | None = None
_context_failed = False


def shared_tls_context() -> ssl.SSLContext | None:
    """Return the shared verifying context, or None when it cannot be built."""
    global _context, _context_failed
    if _context is not None or _context_failed:
        return _context
    with _lock:
        if _context is None and not _context_failed:
            try:
                if urllib3_ssl.IS_PYOPENSSL or not os.path.isfile(DEFAULT_CA_BUNDLE_PATH):
                    raise RuntimeError("unsupported TLS configuration")
                ctx = urllib3_ssl.create_urllib3_context(cert_reqs=ssl.CERT_REQUIRED)
                ctx.load_verify_locations(DEFAULT_CA_BUNDLE_PATH)
                if ctx.verify_mode != ssl.CERT_REQUIRED or not ctx.check_hostname:
                    raise RuntimeError("TLS context is not verifying")
                _context = ctx
            except Exception as exc:
                _context_failed = True
                LOG.warning("Shared TLS context unavailable: %s", exc)
    return _context


class _SharedContextAdapter(HTTPAdapter):
    def __init__(self, context: ssl.SSLContext) -> None:
        self._context = context
        super().__init__()

    def init_poolmanager(self, connections: int, maxsize: int, block: bool = False, **pool_kwargs: Any) -> None:
        pool_kwargs["ssl_context"] = self._context
        super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)

    def cert_verify(self, conn: Any, url: str, verify: Any, cert: Any) -> None:
        if verify is not True or cert is not None:
            raise requests.exceptions.SSLError("shared TLS context requires default certificate verification")
        super().cert_verify(conn, url, verify, cert)
        conn.ca_certs = None
        conn.ca_cert_dir = None


def _stock_path_required(url: str) -> bool:
    if requests.get is not _STOCK_GET or requests.api.request is not _STOCK_REQUEST:
        return True
    if requests.request is not _STOCK_REQUEST:
        return True
    if not url.lower().startswith("https://"):
        return True
    if os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE"):
        return True
    return bool(get_environ_proxies(url))


def getter_for(module: Any) -> Any:
    """Use ``tls_get`` only when the caller still holds the real ``requests`` module."""
    return tls_get if module is requests else module.get


def tls_get(
    url: str, *, headers: dict[str, str], timeout: float, params: dict[str, Any] | None = None
) -> requests.Response:
    """Equivalent of ``requests.get(url, headers=..., params=..., timeout=...)``."""
    if _stock_path_required(url):
        return requests.get(url, headers=headers, params=params, timeout=timeout)
    context = shared_tls_context()
    if context is None:
        return requests.get(url, headers=headers, params=params, timeout=timeout)
    with requests.Session() as session:
        session.mount("https://", _SharedContextAdapter(context))
        return session.request("get", url, headers=headers, params=params, timeout=timeout)
