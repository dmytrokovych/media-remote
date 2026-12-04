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
