"""Process-level helpers: single instance lock, the "stopped on purpose" flag and the watchdog."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from .config import config_dir

log = logging.getLogger(__name__)

UPDATE_MARKER = "applying.json"  # written by apply_update.py in <root>/.update while files are swapped
UPDATE_MARKER_MAX_AGE = 20 * 60


def stop_flag() -> Path:
    return config_dir() / "stopped.flag"


def set_stopped(stopped: bool) -> None:
    """stop.bat sets this so the watchdog leaves the remote off until it is started again."""
    path = stop_flag()
    if stopped:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(datetime.now(UTC).isoformat(timespec="seconds"), encoding="utf-8")
    else:
        path.unlink(missing_ok=True)


class InstanceLock:
    """An exclusive lock file held for the server's lifetime: a second server exits immediately."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or config_dir() / "instance.lock"
        self._fh = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.path, "a+b")  # noqa: SIM115 - kept open while locked
        try:
            if sys.platform == "win32":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return False
        self._fh = fh
        return True

    def release(self) -> None:
        if self._fh is None:
            return
        try:
            if sys.platform == "win32":
                import msvcrt

                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        self._fh.close()
        self._fh = None


def healthy(port: int, timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=timeout) as resp:
            return bool(json.loads(resp.read()).get("ok"))
    except Exception:
        return False


def update_in_progress(root: Path, now: float | None = None) -> bool:
    marker = root / ".update" / UPDATE_MARKER
    try:
        age = (now or time.time()) - marker.stat().st_mtime
    except OSError:
        return False
    return age < UPDATE_MARKER_MAX_AGE


def _watchdog_log(message: str) -> None:
    path = config_dir() / "watchdog.log"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = "w" if path.exists() and path.stat().st_size > 200_000 else "a"
        with open(path, mode, encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {message}\n")
    except OSError:
        pass


def watchdog(port: int, root: Path, start, recheck_delay: float = 5.0) -> str:
    """One watchdog pass (run by Task Scheduler every few minutes). Returns what it did.

    `start` launches the server detached. It is never called while the remote answers, was stopped on
    purpose, or an update is being installed.
    """
    if stop_flag().exists():
        return "stopped"
    if update_in_progress(root):
        return "updating"
    if healthy(port):
        return "ok"
    time.sleep(recheck_delay)  # e.g. a restart after an update: give it a moment
    if healthy(port) or update_in_progress(root):
        return "ok"
    _watchdog_log("Пульт не відповідає: запуск")
    try:
        start()
    except Exception as exc:
        _watchdog_log(f"Не вдалося запустити: {exc!r}")
        return "failed"
    return "started"


def start_detached(root: Path, pythonw: Path) -> None:
    from .updater import spawn_detached

    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "backend")
    spawn_detached([str(pythonw), "-m", "media_remote", "--background"], cwd=root, env=env)
