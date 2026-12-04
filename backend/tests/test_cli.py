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
