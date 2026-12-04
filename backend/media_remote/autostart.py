"""Optional start-with-Windows via the per-user Run registry key (no admin rights needed)."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MediaRemote"


def autostart_command() -> str:
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return f'"{pythonw if pythonw.exists() else exe}" -m media_remote --background'


def set_autostart(enabled: bool) -> str:
    if sys.platform != "win32":
        raise RuntimeError("Autostart is only supported on Windows")
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, autostart_command())
            return "Media Remote will start automatically when you sign in to Windows."
        with contextlib.suppress(FileNotFoundError):
            winreg.DeleteValue(key, VALUE_NAME)
        return "Automatic start disabled."
