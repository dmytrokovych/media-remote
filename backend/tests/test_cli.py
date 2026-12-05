import json
import sys

import pytest

from media_remote.__main__ import main
from media_remote.autostart import autostart_command, set_autostart
from media_remote.config import Settings, config_dir


def test_reset_token_changes_token(capsys):
    old = Settings.load().token
    assert main(["--reset-token"]) == 0
    new = json.loads((config_dir() / "config.json").read_text())["token"]
    assert new != old and "підключити знову" in capsys.readouterr().out


def test_stop_when_not_running(capsys):
    assert main(["--stop", "--port", "1"]) == 0
    assert "не був запущений" in capsys.readouterr().out


def test_autostart_command_runs_module_in_background():
    cmd = autostart_command()
    assert cmd.endswith("-m media_remote --background --logon") and cmd.startswith('"')


@pytest.mark.skipif(sys.platform == "win32", reason="non-Windows behaviour")
def test_autostart_requires_windows():
    with pytest.raises(RuntimeError):
        set_autostart(True)


# --- opening «Домашній екран» at sign-in ------------------------------------------------------


@pytest.fixture
def logon_env(monkeypatch, tmp_path):
    """Runs main() up to the "already running" exit, recording which pages it opens in the browser."""
    import media_remote.__main__ as entry
    from media_remote import browser, dashboard

    opened: list[tuple[str, str | None]] = []
    home = tmp_path / "home" / "index.html"
    home.parent.mkdir(parents=True, exist_ok=True)
    home.write_text("x")
    monkeypatch.setattr(dashboard, "safe_install_dashboard", lambda port: home)
    monkeypatch.setattr(browser, "open_local_page", lambda path, marker=None: opened.append((path.name, marker)))
    monkeypatch.setattr(entry, "_request", lambda *a, **k: {"ok": True})  # server already answering
    monkeypatch.setattr(entry, "_redirect_output_to_log", lambda: None)
    return opened


def test_logon_opens_the_dashboard_once_with_the_marker(logon_env):
    assert main(["--background", "--logon"]) == 0
    assert logon_env == [("index.html", "logon")]


def test_logon_respects_the_preference(logon_env):
    settings = Settings.load()
    settings.open_dashboard_at_logon = False
    settings.save()
    assert main(["--background", "--logon"]) == 0
    assert logon_env == []


def test_restarts_without_logon_never_open_the_browser(logon_env):
    # the watchdog and the updater restart with --background only
    assert main(["--background"]) == 0
    assert logon_env == []


def test_local_page_url_marker(tmp_path):
    from media_remote.browser import local_page_url

    page = tmp_path / "index.html"
    assert local_page_url(page) == page.resolve().as_uri()
    assert local_page_url(page, "logon").endswith("index.html#mr-open=logon")
    assert local_page_url(page, "remote").endswith("#mr-open=remote")
    with pytest.raises(ValueError):
        local_page_url(page, "evil")
