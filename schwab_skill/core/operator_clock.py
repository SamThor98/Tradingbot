"""The operator-desk and tradeable-brief clock, with one owner per skill directory.

The bot loop (``main.py``) and the local dashboard can both run this clock. An OS
file lock decides which one ticks. The other stays on standby and takes over
after the owner exits, including after a crash, because the OS drops the lock
with the process.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

CLOCK_THREAD_NAME = "operator-desk-clock"
CLOCK_INTERVAL_SEC = 20.0
CLOCK_LOCK_NAME = "operator_clock.lock"

# Windows byte locks also block reads of the locked byte. Locking far past the
# end of the file keeps the owner record at the start readable.
_LOCK_OFFSET = 1 << 30


def clock_lock_path(skill_dir: Path) -> Path:
    return Path(skill_dir) / "artifacts" / "ops_automation" / CLOCK_LOCK_NAME


def _lock_fd(fd: int) -> None:
    """Take the lock without waiting. Raises ``OSError`` when another handle has it."""
    if sys.platform == "win32":
        import msvcrt

        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_fd(fd: int) -> None:
    if sys.platform == "win32":
        import msvcrt

        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


class SingleOwnerLock:
    """Non-blocking exclusive file lock. A second holder is refused, even in one process."""

    def __init__(self, path: Path, owner: str) -> None:
        self.path = Path(path)
        self.owner = owner
        self._fd: int | None = None
        self._guard = threading.Lock()

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> bool:
        """True when this object holds the lock. Fails closed when the file is unusable."""
        with self._guard:
            if self._fd is not None:
                return True
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            except OSError as exc:
                LOG.warning("Owner lock %s could not be opened: %s", self.path.name, exc)
                return False
            try:
                _lock_fd(fd)
            except OSError:
                os.close(fd)
                return False
            self._fd = fd
            self._write_owner(fd)
            return True

    def release(self) -> None:
        with self._guard:
            fd, self._fd = self._fd, None
            if fd is None:
                return
            try:
                _unlock_fd(fd)
            except OSError as exc:
                LOG.warning("Owner lock %s unlock failed: %s", self.path.name, exc)
            finally:
                os.close(fd)

    def _write_owner(self, fd: int) -> None:
        record = {
            "pid": os.getpid(),
            "owner": self.owner,
            "since": datetime.now(timezone.utc).isoformat(),
        }
        try:
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, (json.dumps(record) + "\n").encode("utf-8"))
        except OSError as exc:
            LOG.warning("Owner lock %s record write failed: %s", self.path.name, exc)


def current_clock_owner(skill_dir: Path) -> dict[str, Any] | None:
    """The process that holds the clock right now, or None when nobody does."""
    path = clock_lock_path(skill_dir)
    try:
        fd = os.open(path, os.O_RDWR)
    except OSError:
        return None
    try:
        try:
            _lock_fd(fd)
        except OSError:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                record = None
            return record if isinstance(record, dict) else {"pid": None, "owner": "unknown"}
        _unlock_fd(fd)
        return None
    finally:
        os.close(fd)


class OperatorClock:
    """Tick the operator desk and tradeable brief while this process owns the lock."""

    def __init__(self, skill_dir: Path, owner: str, *, interval_sec: float = CLOCK_INTERVAL_SEC) -> None:
        self.skill_dir = Path(skill_dir)
        self.lock = SingleOwnerLock(clock_lock_path(self.skill_dir), owner)
        self._interval_sec = interval_sec
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name=CLOCK_THREAD_NAME)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        """Ask the clock to stop. The thread releases the lock after any tick in progress."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def tick(self) -> None:
        try:
            from operator_desk import tick_operator_desk

            tick_operator_desk(self.skill_dir)
        except Exception as exc:
            LOG.warning("Operator desk clock failed: %s", exc)
        try:
            from core.tradeable_brief import tick_tradeable_brief

            tick_tradeable_brief(self.skill_dir)
        except Exception as exc:
            LOG.warning("Tradeable brief clock failed: %s", exc)

    def _run(self) -> None:
        was_owner: bool | None = None
        try:
            while not self._stop.is_set():
                is_owner = self.lock.acquire()
                if is_owner != was_owner:
                    LOG.info("Operator clock (%s): %s", self.lock.owner, "owner" if is_owner else "standby")
                    was_owner = is_owner
                if is_owner:
                    self.tick()
                if self._stop.wait(self._interval_sec):
                    break
        finally:
            self.lock.release()
