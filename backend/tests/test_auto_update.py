"""Unattended installation of stable releases: only when the remote is idle, never twice for a bad version."""

from __future__ import annotations

import json

import pytest
from test_updater import manager

from media_remote import updater as up


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


def auto_manager(tmp_path, clock, activity=0.0, **kw):
    return manager(
        tmp_path,
        state_path=tmp_path / "update-state.json",
        auto_install=True,
        clock=clock,
        last_activity=lambda: activity,
        **kw,
    )


def test_waits_until_the_remote_is_idle(tmp_path, clock):
    mgr = auto_manager(tmp_path, clock)
    mgr.check()
    assert mgr.auto_install_version() is None  # just started: maybe someone is about to use it
    assert mgr.next_check_delay() == up.AUTO_WAIT_INTERVAL
    clock.now += up.AUTO_IDLE_SECONDS + 1
    assert mgr.auto_install_version() == "9.0.0"


def test_recent_phone_activity_defers_install(tmp_path, clock):
    mgr = auto_manager(tmp_path, clock, activity=clock.now + up.AUTO_IDLE_SECONDS)
    clock.now += up.AUTO_IDLE_SECONDS + 60
    mgr.check()
    assert mgr.auto_install_version() is None


def test_disabled_or_up_to_date_or_no_layout(tmp_path, clock):
    clock.now += 10 * up.AUTO_IDLE_SECONDS
    mgr = auto_manager(tmp_path, clock)
    mgr.auto_install = False
    mgr.check()
    assert mgr.auto_install_version() is None
    assert mgr.next_check_delay() == up.CHECK_INTERVAL

    mgr = auto_manager(tmp_path, clock)
    mgr.current = "9.0.0"
    mgr.check()
    assert mgr.auto_install_version() is None
    assert mgr.next_check_delay() == up.CHECK_INTERVAL

    mgr = auto_manager(tmp_path, clock)
    mgr.layout = None
    mgr.check()
    assert mgr.auto_install_version() is None


def test_attempts_are_limited_and_persisted(tmp_path, clock):
    mgr = auto_manager(tmp_path, clock)
    clock.now += up.AUTO_IDLE_SECONDS + 1
    mgr.check()
    for _ in range(up.MAX_AUTO_ATTEMPTS):
        assert mgr.auto_install_version() == "9.0.0"
    assert mgr.auto_install_version() is None
    assert mgr.next_check_delay() == up.CHECK_INTERVAL
    # survives a restart
    again = auto_manager(tmp_path, clock)
    again.check()
    assert again.auto_install_version() is None
    # a manual install from the phone is still possible
    assert again.snapshot()["can_install"]


def test_rolled_back_version_is_not_installed_automatically_again(tmp_path, clock):
    result = tmp_path / "update-result.json"
    result.write_text(json.dumps({"status": "rolled_back", "from": "1.1.0", "to": "9.0.0"}))
    mgr = auto_manager(tmp_path, clock, result_path=result)
    clock.now += up.AUTO_IDLE_SECONDS + 1
    mgr.check()
    assert mgr.snapshot()["available"]
    assert mgr.auto_install_version() is None
    assert "9.0.0" in json.loads((tmp_path / "update-state.json").read_text())["skipped"]


def test_failed_check_retries_sooner(tmp_path, clock):
    mgr = auto_manager(tmp_path, clock)

    def offline():
        raise up.UpdateError("offline")

    mgr.fetch = offline
    mgr.check()
    assert mgr.next_check_delay() == up.RETRY_INTERVAL


def test_corrupt_state_file_is_ignored(tmp_path, clock):
    (tmp_path / "update-state.json").write_text("{not json")
    mgr = auto_manager(tmp_path, clock)
    clock.now += up.AUTO_IDLE_SECONDS + 1
    mgr.check()
    assert mgr.auto_install_version() == "9.0.0"


def test_snapshot_reports_auto_mode(tmp_path, clock):
    assert auto_manager(tmp_path, clock).snapshot()["auto"] is True
    assert manager(tmp_path).snapshot()["auto"] is False


def test_concurrent_install_is_refused(tmp_path, clock):
    mgr = auto_manager(tmp_path, clock)
    mgr.check()
    assert mgr._lock.acquire(blocking=False)
    try:
        with pytest.raises(up.UpdateError):
            mgr.install("9.0.0")
    finally:
        mgr._lock.release()
    assert mgr.install("9.0.0") is True


def test_phone_commands_count_as_activity(app, client):
    service = app.state.service
    before = service.last_activity
    client.post("/api/media/play_pause")
    assert service.last_activity > before
