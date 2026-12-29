from __future__ import annotations

import itertools
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Mapping


class EnvOverrideActive(RuntimeError):
    """Raised when an order lease and a process-env override would overlap."""


@dataclass(frozen=True)
class ActiveOverride:
    source: str
    keys: tuple[str, ...]


_cond = threading.Condition(threading.RLock())
_tokens = itertools.count(1)
_active: dict[int, ActiveOverride] = {}
_base: dict[str, str | None] = {}
_stacks: dict[str, list[tuple[int, str]]] = {}
_leases: dict[int, int] = {}
_exclusive_lease: int | None = None


def _env_key(key: object) -> str:
    text = str(key)
    return text.upper() if os.name == "nt" else text


def _set_env(key: str, value: str | None) -> None:
    if value is None:
        os.environ.pop(key, None)
    else:
        os.environ[key] = value


def _wait_for_order_leases_locked() -> None:
    me = threading.get_ident()
    if me in _leases.values():
        raise EnvOverrideActive("A process env override cannot start inside an order placement.")
    while _leases:
        _cond.wait()


def _apply_locked(token: int, overrides: Mapping[str, object]) -> None:
    applied: list[str] = []
    try:
        for key, value in overrides.items():
            name = _env_key(key)
            text = str(value)
            stack = _stacks.get(name)
            if stack is None:
                _base[name] = os.environ.get(name)
                stack = _stacks[name] = []
            stack.append((token, text))
            applied.append(name)
            os.environ[name] = text
    except BaseException:
        _restore_locked(token, applied)
        raise


def _restore_locked(token: int, keys: list[str] | tuple[str, ...]) -> None:
    for name in dict.fromkeys(keys):
        stack = _stacks.get(name)
        if stack is None:
            continue
        stack[:] = [entry for entry in stack if entry[0] != token]
        if stack:
            os.environ[name] = stack[-1][1]
        else:
            del _stacks[name]
            _set_env(name, _base.pop(name, None))


@contextmanager
def temporary_env(overrides: Mapping[str, object] | None, *, source: str = "temporary_env") -> Iterator[None]:
    """Temporarily apply process env overrides and restore exact previous state.

    The override is registered for the order interlock before any value changes.
    Overlapping overrides on one key restore the value that preceded the first.
    """
    if not overrides:
        yield
        return
    keys = tuple(dict.fromkeys(_env_key(key) for key in overrides))
    with _cond:
        _wait_for_order_leases_locked()
        token = next(_tokens)
        _apply_locked(token, overrides)
        _active[token] = ActiveOverride(source=source, keys=keys)
    try:
        yield
    finally:
        with _cond:
            _restore_locked(token, keys)
            _active.pop(token, None)
            _cond.notify_all()


@contextmanager
def research_env_scope(source: str, keys: tuple[str, ...] = ()) -> Iterator[None]:
    """Mark a research run that may mutate process env outside ``temporary_env``."""
    with _cond:
        _wait_for_order_leases_locked()
        token = next(_tokens)
        _active[token] = ActiveOverride(source=source, keys=tuple(dict.fromkeys(_env_key(k) for k in keys)))
    try:
        yield
    finally:
        with _cond:
            _active.pop(token, None)
            _cond.notify_all()


def active_env_overrides() -> list[ActiveOverride]:
    with _cond:
        return list(_active.values())


def env_override_refusal(active: list[ActiveOverride]) -> str:
    sources = sorted({item.source for item in active})
    keys = sorted({key for item in active for key in item.keys})
    shown = ", ".join(keys[:8]) + (f" (+{len(keys) - 8} more)" if len(keys) > 8 else "")
    detail = f" Active keys: {shown}." if shown else ""
    return (
        "Order placement is blocked while a research or scan env override is active in the dashboard process "
        f"({', '.join(sources)}).{detail} Wait for the scan or backtest to finish, then retry."
    )


def env_mutation_refusal(action: str) -> str | None:
    """Return a fail-closed message when operator env must stay frozen."""
    with _cond:
        if _active:
            sources = sorted({item.source for item in _active.values()})
            keys = sorted({key for item in _active.values() for key in item.keys})
            shown = ", ".join(keys[:8]) + (f" (+{len(keys) - 8} more)" if len(keys) > 8 else "")
            detail = f" Active keys: {shown}." if shown else ""
            return (
                f"{action} is blocked while a research or scan env override is active "
                f"({', '.join(sources)}).{detail} Wait for the scan or backtest to finish, then retry."
            )
        if _leases or _exclusive_lease is not None:
            return f"{action} is blocked while an order is using process env. Retry shortly."
        return None


@contextmanager
def order_env_lease(exclusive_overrides: Mapping[str, object] | None = None) -> Iterator[str | None]:
    """Hold process env steady for an order.

    Yields ``None`` when the lease is held, or a refusal message when an
    override is active. New overrides wait until every lease is released.
    ``exclusive_overrides`` applies values owned by this lease alone.
    """
    global _exclusive_lease
    refusal: str | None = None
    token = 0
    keys: tuple[str, ...] = ()
    with _cond:
        if _active:
            refusal = env_override_refusal(list(_active.values()))
        elif _exclusive_lease is not None or (exclusive_overrides and _leases):
            refusal = "Order placement is blocked while another order is using process env. Retry shortly."
        else:
            token = next(_tokens)
            if exclusive_overrides:
                keys = tuple(dict.fromkeys(_env_key(key) for key in exclusive_overrides))
                _apply_locked(token, exclusive_overrides)
                _exclusive_lease = token
            _leases[token] = threading.get_ident()
    try:
        yield refusal
    finally:
        if token:
            with _cond:
                if keys:
                    _restore_locked(token, keys)
                if _exclusive_lease == token:
                    _exclusive_lease = None
                _leases.pop(token, None)
                _cond.notify_all()


@contextmanager
def operator_env_mutation_lease(action: str) -> Iterator[str | None]:
    """Hold process env steady for an operator write.

    Yields ``None`` when the lease is held, or a refusal message when a
    research override or any order lease is already active. Unlike
    ``order_env_lease``, a second mutation cannot start beside an in-flight
    order, so a profile or plugin-mode write cannot change a live fill.
    """
    refusal: str | None = None
    token = 0
    with _cond:
        refusal = env_mutation_refusal(action)
        if refusal is None:
            token = next(_tokens)
            _leases[token] = threading.get_ident()
    try:
        yield refusal
    finally:
        if token:
            with _cond:
                _leases.pop(token, None)
                _cond.notify_all()
