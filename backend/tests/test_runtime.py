"""Start-up and recovery: single instance, watchdog, stop flag, update marker and the scheduled task."""

from __future__ import annotations

import os
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from media_remote import autostart, runtime

NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


def test_instance_lock_is_exclusive(tmp_path):
    first = runtime.InstanceLock(tmp_path / "instance.lock")
    second = runtime.InstanceLock(tmp_path / "instance.lock")
    assert first.acquire()
    try:
        if sys.platform != "win32":  # flock is per open file description, so a 2nd open conflicts
            assert not second.acquire()
    finally:
        first.release()
    assert second.acquire()
    second.release()


@pytest.fixture
def calls(monkeypatch):
    started: list[str] = []
    state = {"healthy": False}
    monkeypatch.setattr(runtime, "healthy", lambda port, timeout=3.0: state["healthy"])
    return started, state


def test_watchdog_starts_a_dead_server(tmp_path, calls):
    started, _ = calls
    assert runtime.watchdog(8765, tmp_path, lambda: started.append("start"), recheck_delay=0) == "started"
    assert started == ["start"]


def test_watchdog_leaves_a_healthy_server(tmp_path, calls):
    started, state = calls
    state["healthy"] = True
    assert runtime.watchdog(8765, tmp_path, lambda: started.append("start"), recheck_delay=0) == "ok"
    assert started == []


def test_watchdog_respects_stop(tmp_path, calls):
    started, _ = calls
    runtime.set_stopped(True)
    assert runtime.watchdog(8765, tmp_path, lambda: started.append("start"), recheck_delay=0) == "stopped"
    runtime.set_stopped(False)
    assert not runtime.stop_flag().exists()
    assert started == []


def test_watchdog_waits_for_an_update(tmp_path, calls):
    started, _ = calls
    marker = tmp_path / ".update" / runtime.UPDATE_MARKER
    marker.parent.mkdir()
    marker.write_text("{}")
    assert runtime.watchdog(8765, tmp_path, lambda: started.append("start"), recheck_delay=0) == "updating"
    # a marker left behind by a crashed helper does not block recovery forever
    old = time.time() - runtime.UPDATE_MARKER_MAX_AGE - 10
    os.utime(marker, (old, old))
    assert runtime.watchdog(8765, tmp_path, lambda: started.append("start"), recheck_delay=0) == "started"


def test_watchdog_reports_start_failure(tmp_path, calls):
    def boom():
        raise OSError("no python")

    assert runtime.watchdog(8765, tmp_path, boom, recheck_delay=0) == "failed"
    assert "Не вдалося" in (tmp_path / "watchdog.log").read_text(encoding="utf-8")


def test_task_xml_is_per_user_hidden_and_never_overlaps():
    xml = autostart.task_xml(Path(r"C:\Media Remote\.venv\Scripts\pythonw.exe"), Path(r"C:\Media Remote"))
    root = ET.fromstring(xml.replace('encoding="UTF-16"', ""))
    principal = root.find("t:Principals/t:Principal", NS)
    assert principal.find("t:RunLevel", NS).text == "LeastPrivilege"
    assert principal.find("t:LogonType", NS).text == "InteractiveToken"
    settings = root.find("t:Settings", NS)
    assert settings.find("t:MultipleInstancesPolicy", NS).text == "IgnoreNew"
    assert settings.find("t:Hidden", NS).text == "true"
    assert root.find("t:Triggers/t:TimeTrigger/t:Repetition/t:Interval", NS).text == "PT5M"
    exec_ = root.find("t:Actions/t:Exec", NS)
    assert exec_.find("t:Command", NS).text.endswith("pythonw.exe")
    assert exec_.find("t:Arguments", NS).text == "-m media_remote --watchdog"  # never opens the browser


def test_task_xml_escapes_paths():
    xml = autostart.task_xml(Path("C:/A&B/pythonw.exe"), Path("C:/A&B"))
    assert "A&amp;B" in xml
    ET.fromstring(xml.replace('encoding="UTF-16"', ""))


@pytest.mark.skipif(sys.platform == "win32", reason="non-Windows behaviour")
def test_migrate_is_a_no_op_off_windows():
    assert autostart.migrate() == "unsupported"


def test_migrate_keeps_disabled_autostart_disabled(monkeypatch):
    monkeypatch.setattr(autostart.sys, "platform", "win32")
    monkeypatch.setattr(autostart, "read_run_value", lambda value_name=autostart.VALUE_NAME: None)
    monkeypatch.setattr(autostart, "write_run_value", lambda *a, **k: pytest.fail("must not write"))
    monkeypatch.setattr(autostart, "install_task", lambda *a, **k: pytest.fail("must not create task"))
    assert autostart.migrate() == "disabled"


def test_migrate_upgrades_a_v110_entry(monkeypatch):
    written, tasks = [], []
    monkeypatch.setattr(autostart.sys, "platform", "win32")
    monkeypatch.setattr(
        autostart,
        "read_run_value",
        lambda value_name=autostart.VALUE_NAME: '"pythonw.exe" -m media_remote --background',
    )
    monkeypatch.setattr(autostart, "write_run_value", lambda cmd, value_name=autostart.VALUE_NAME: written.append(cmd))
    monkeypatch.setattr(autostart, "task_exists", lambda name=autostart.TASK_NAME: False)
    monkeypatch.setattr(autostart, "install_task", lambda *a, **k: tasks.append(1) or True)
    assert autostart.migrate() == "migrated"
    assert written == [autostart.autostart_command()] and written[0].endswith("--background --logon")
    assert tasks == [1]


def test_migrate_is_idempotent(monkeypatch):
    monkeypatch.setattr(autostart.sys, "platform", "win32")
    monkeypatch.setattr(
        autostart, "read_run_value", lambda value_name=autostart.VALUE_NAME: autostart.autostart_command()
    )
    monkeypatch.setattr(autostart, "task_exists", lambda name=autostart.TASK_NAME: True)
    monkeypatch.setattr(autostart, "write_run_value", lambda *a, **k: pytest.fail("must not write"))
    monkeypatch.setattr(autostart, "install_task", lambda *a, **k: pytest.fail("must not create task"))
    assert autostart.migrate() == "ok"


@pytest.mark.skipif(sys.platform != "win32", reason="uses Task Scheduler and the registry")
def test_scheduled_task_roundtrip_on_windows():
    name = "MediaRemote Watchdog Test"
    autostart.remove_task(name)
    try:
        assert autostart.install_task(name)
        assert autostart.task_exists(name)
        assert autostart.install_task(name)  # /F: re-creating does not duplicate
    finally:
        autostart.remove_task(name)
    assert not autostart.task_exists(name)


@pytest.mark.skipif(sys.platform != "win32", reason="uses the registry")
def test_run_value_roundtrip_on_windows():
    name = "MediaRemoteTest"
    try:
        autostart.write_run_value("x", name)
        assert autostart.read_run_value(name) == "x"
    finally:
        autostart.write_run_value(None, name)
    assert autostart.read_run_value(name) is None
