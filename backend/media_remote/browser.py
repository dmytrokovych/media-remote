"""Opens the local dashboard in Google Chrome (Windows), falling back to the default browser."""

from __future__ import annotations

import contextlib
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

APP_PATHS = r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"


def find_chrome() -> Path | None:
    if sys.platform != "win32":
        return None
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        with contextlib.suppress(OSError), winreg.OpenKey(hive, APP_PATHS) as key:
            value, _ = winreg.QueryValueEx(key, "")
            if value and Path(value).is_file():
                return Path(value)
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(base)
        if root:
            candidate = Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
            if candidate.is_file():
                return candidate
    return None


# Marks a dashboard tab opened by Media Remote. The page removes the marker at once and closes older,
# untouched dashboard tabs (see dashboard/src/tab-guard.js), so Chrome's own start-up page or a previous
# phone command does not leave a second «Домашній екран» tab.
OPEN_MARKERS = ("logon", "remote")


def local_page_url(path: Path, marker: str | None = None) -> str:
    url = path.resolve().as_uri()
    if marker is not None:
        if marker not in OPEN_MARKERS:
            raise ValueError(f"Unknown marker: {marker!r}")
        url += f"#mr-open={marker}"
    return url


def open_local_page(path: Path, marker: str | None = None) -> str:
    """Opens a local HTML file in Chrome (new tab in the running Chrome, or a new window).

    Only ever called with the dashboard's fixed pages. Returns how it was opened, for logging/tests.
    """
    url = local_page_url(path, marker)
    if sys.platform != "win32":
        log.info("Would open %s", url)
        return "logged"
    import ctypes

    with contextlib.suppress(Exception):
        ctypes.windll.user32.AllowSetForegroundWindow(ctypes.c_uint(0xFFFFFFFF))  # ASFW_ANY
    chrome = find_chrome()
    if chrome:
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        try:
            subprocess.Popen(
                [str(chrome), url],
                close_fds=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags | 0x01000000,  # CREATE_BREAKAWAY_FROM_JOB
            )
            return "chrome"
        except OSError:
            with contextlib.suppress(OSError):
                subprocess.Popen([str(chrome), url], close_fds=True, creationflags=flags)
                return "chrome"
    os.startfile(str(path))  # type: ignore[attr-defined]  # default browser for .html (no marker)
    return "default"
