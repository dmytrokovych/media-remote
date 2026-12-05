import json

from media_remote.config import Settings, config_dir


def test_settings_created_and_persisted():
    first = Settings.load()
    path = config_dir() / "config.json"
    assert path.exists()
    assert len(first.token) >= 16
    assert Settings.load().token == first.token


def test_corrupt_or_weak_config_is_repaired():
    path = config_dir() / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert len(Settings.load().token) >= 16
    path.write_text(json.dumps({"token": "short", "port": 9000, "unknown": 1}), encoding="utf-8")
    s = Settings.load()
    assert s.port == 9000 and len(s.token) >= 16


def test_config_from_v120_keeps_values_and_gains_the_logon_preference():
    path = config_dir() / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    old = {"token": "t" * 32, "port": 8765, "bind": "0.0.0.0", "allowed_networks": ["10.0.0.0/8"], "auto_update": False}
    path.write_text(json.dumps(old), encoding="utf-8")
    s = Settings.load()
    assert (s.token, s.allowed_networks, s.auto_update) == ("t" * 32, ["10.0.0.0/8"], False)
    assert s.open_dashboard_at_logon is True
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["token"] == "t" * 32 and saved["open_dashboard_at_logon"] is True
