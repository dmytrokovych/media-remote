"""Start with Windows and automatic recovery, per user, without administrator rights.

- Sign-in: the per-user Run registry key starts `pythonw -m media_remote --background --logon`, which
  opens the dashboard in Chrome once and runs the server (no console window).
- Recovery: a per-user Task Scheduler task runs `pythonw -m media_remote --watchdog` every 5 minutes. The
  watchdog restarts the server if it is not answering, unless it was stopped on purpose (stop.bat) or an
  update is being installed. It never opens the browser.

Both entries are created or removed together by `--enable-autostart` / `--disable-autostart`. Installs
from v1.1.0 (Run key only) are migrated on first start of this version, keeping the user's choice.
"""

from __future__ import annotations

import contextlib
import logging
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MediaRemote"
TASK_NAME = "MediaRemote Watchdog"
WATCHDOG_INTERVAL = "PT5M"
CREATE_NO_WINDOW = 0x08000000


def _pythonw() -> Path:
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else exe


def autostart_command() -> str:
    return f'"{_pythonw()}" -m media_remote --background --logon'


def task_xml(pythonw: Path, workdir: Path, interval: str = WATCHDOG_INTERVAL) -> str:
    """Task Scheduler definition for the watchdog (current user, interactive session, least privilege)."""
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Media Remote: перезапускає пульт, якщо він зупинився. Перевірка кожні 5 хвилин.</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>2020-01-01T00:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <Repetition>
        <Interval>{interval}</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>false</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>true</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT2M</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(pythonw))}</Command>
      <Arguments>-m media_remote --watchdog</Arguments>
      <WorkingDirectory>{escape(str(workdir))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(*args: str, timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["schtasks", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )


def install_task(name: str = TASK_NAME, pythonw: Path | None = None, workdir: Path | None = None) -> bool:
    import tempfile

    pythonw = pythonw or _pythonw()
    workdir = workdir or Path(__file__).resolve().parent.parent.parent
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "task.xml"
        xml.write_text(task_xml(pythonw, workdir), encoding="utf-16")
        proc = _schtasks("/Create", "/TN", name, "/XML", str(xml), "/F")
    if proc.returncode != 0:
        log.warning("Creating the watchdog task failed: %s", (proc.stderr or proc.stdout).strip())
    return proc.returncode == 0


def task_exists(name: str = TASK_NAME) -> bool:
    return _schtasks("/Query", "/TN", name).returncode == 0


def remove_task(name: str = TASK_NAME) -> None:
    if task_exists(name):
        _schtasks("/Delete", "/TN", name, "/F")


def read_run_value(value_name: str = VALUE_NAME) -> str | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, value_name)
            return value if isinstance(value, str) else None
    except OSError:
        return None


def write_run_value(command: str | None, value_name: str = VALUE_NAME) -> None:
    import winreg

    if command is None:
        with (
            contextlib.suppress(FileNotFoundError),
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key,
        ):
            winreg.DeleteValue(key, value_name)
        return
    # CreateKeyEx also opens the key, and creates it on a fresh profile where it does not exist yet.
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, value_name, 0, winreg.REG_SZ, command)


def set_autostart(enabled: bool) -> str:
    if sys.platform != "win32":
        raise RuntimeError("Автозапуск доступний лише у Windows")
    if not enabled:
        write_run_value(None)
        remove_task()
        return "Автозапуск вимкнено. Пульт більше не запускатиметься і не відновлюватиметься автоматично."
    write_run_value(autostart_command())
    if install_task():
        return (
            "Готово. Після входу у Windows пульт запускатиметься у фоні, а домашній екран відкриватиметься "
            "у Chrome. Якщо пульт зупиниться, він перезапуститься протягом 5 хвилин."
        )
    return (
        "Пульт запускатиметься після входу у Windows, але не вдалося створити завдання автоматичного "
        "відновлення у Планувальнику завдань. Подробиці в журналі."
    )


def migrate() -> str:
    """Brings an existing autostart (e.g. from v1.1.0) up to date. Never enables it if it was off."""
    if sys.platform != "win32":
        return "unsupported"
    current = read_run_value()
    if current is None:
        return "disabled"
    changed = False
    if current != autostart_command():
        write_run_value(autostart_command())
        changed = True
    if not task_exists():
        changed = install_task() or changed
    return "migrated" if changed else "ok"
