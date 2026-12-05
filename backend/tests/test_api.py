import pytest
from conftest import TOKEN, make_client


def test_health_is_public(anon):
    r = anon.get("/api/health")
    assert r.status_code == 200 and r.json()["name"] == "media-pc"


def test_security_headers(anon):
    r = anon.get("/api/health")
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/state"),
        ("post", "/api/media/play_pause"),
        ("post", "/api/browser/back"),
        ("post", "/api/open/youtube"),
        ("get", "/api/volume"),
    ],
)
def test_commands_require_token(anon, controller, method, path):
    assert getattr(anon, method)(path).status_code == 401
    assert getattr(anon, method)(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert controller.actions == []


def test_pairing_with_pin(anon):
    assert anon.post("/api/pair", json={"pin": "000000"}).status_code == 401
    r = anon.post("/api/pair", json={"pin": "123456"})
    assert r.status_code == 200 and r.json()["token"] == TOKEN


def test_pairing_rate_limited(anon):
    for _ in range(5):
        anon.post("/api/pair", json={"pin": "000000"})
    r = anon.post("/api/pair", json={"pin": "123456"})
    assert r.status_code == 429 and "retry-after" in r.headers


def test_public_ip_rejected(app):
    with make_client(app, client=("203.0.113.7", 4000)) as c:
        assert c.get("/api/health").status_code == 403


def test_foreign_host_header_rejected(app):
    with make_client(app, base_url="http://attacker.example:8765") as c:
        assert c.get("/api/health").status_code == 403


def test_setup_page_only_on_this_pc(app, anon):
    assert anon.get("/setup").status_code == 403
    with make_client(app, client=("127.0.0.1", 1234), auth=False) as local:
        r = local.get("/setup")
    assert r.status_code == 200
    assert "<svg" in r.text and "123456" in r.text


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("play_pause", ("media", "play_pause")),
        ("next", ("media", "next")),
        ("previous", ("media", "previous")),
        ("seek_forward", ("key", "right", (), 1)),
        ("seek_backward", ("key", "left", (), 1)),
        ("fullscreen", ("key", "f", (), 1)),
    ],
)
def test_media_actions(client, controller, action, expected):
    assert client.post(f"/api/media/{action}").json() == {"ok": True}
    assert controller.actions == [expected]


def test_play_pause_keyboard_mode(client, controller):
    client.post("/api/media/play_pause", json={"mode": "keyboard"})
    assert controller.actions == [("key", "space", (), 1)]


def test_unknown_media_action_rejected(client, controller):
    assert client.post("/api/media/shutdown").status_code == 422
    assert controller.actions == []


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("back", ("key", "left", ("alt",), 1)),
        ("forward", ("key", "right", ("alt",), 1)),
        ("refresh", ("key", "f5", (), 1)),
        ("close_tab", ("key", "w", ("ctrl",), 1)),
        ("prev_tab", ("key", "tab", ("ctrl", "shift"), 1)),
        ("next_tab", ("key", "tab", ("ctrl",), 1)),
        ("fullscreen", ("key", "f11", (), 1)),
    ],
)
def test_browser_actions(client, controller, action, expected):
    client.post(f"/api/browser/{action}")
    assert controller.actions == [expected]


def test_volume_set_and_mute(client, controller):
    assert client.get("/api/volume").json() == {"volume": 50, "muted": False, "supported": True}
    assert client.post("/api/volume", json={"level": 30}).json()["volume"] == 30
    assert client.post("/api/volume", json={"delta": -40}).json()["volume"] == 0
    assert client.post("/api/volume", json={"muted": True}).json()["muted"] is True
    # changing the level while muted unmutes, like the Windows slider
    assert client.post("/api/volume", json={"level": 10}).json() == {"volume": 10, "muted": False, "supported": True}
    assert client.post("/api/volume", json={"level": 101}).status_code == 422


def test_volume_fallback_when_unsupported(client, controller, monkeypatch):
    from media_remote.controllers.base import VolumeState

    monkeypatch.setattr(controller, "get_volume", lambda: VolumeState(0, False, supported=False))
    client.post("/api/volume", json={"delta": 5})
    client.post("/api/volume", json={"delta": -5})
    assert controller.actions == [("volume_step", True), ("volume_step", False)]


def test_open_url(client, controller):
    r = client.post("/api/open", json={"url": "https://www.netflix.com/watch/123"})
    assert r.status_code == 200
    assert controller.actions == [("open", "https://www.netflix.com/watch/123")]


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///C:/x.exe", "calc.exe", "https://a b"])
def test_open_url_rejects_unsafe(client, controller, url):
    r = client.post("/api/open", json={"url": url})
    assert r.status_code == 422
    assert controller.actions == []


def test_shortcuts(client, controller):
    for name in ("youtube", "netflix", "hbomax", "kyivstar"):
        assert client.post(f"/api/open/{name}").status_code == 200
    assert [a[1] for a in controller.actions] == [
        "https://www.youtube.com/",
        "https://www.netflix.com/browse",
        "https://play.hbomax.com/",
        "https://tv.kyivstar.ua/",
    ]
    assert client.post("/api/open/evil").status_code == 422


def test_shortcuts_match_the_home_screen_services():
    import json
    from pathlib import Path

    from media_remote.service import SHORTCUTS

    home = json.loads((Path(__file__).parents[2] / "dashboard/content/home.json").read_text(encoding="utf-8"))
    assert {s["id"]: s["url"] for s in home["services"]} == SHORTCUTS


def test_shortcuts_require_auth(anon, controller):
    assert anon.post("/api/open/hbomax").status_code == 401
    assert controller.actions == []


def test_keyboard(client, controller):
    client.post("/api/keyboard/key", json={"key": "backspace", "repeat": 3})
    client.post("/api/keyboard/key", json={"key": "a", "modifiers": ["ctrl", "ctrl"]})
    client.post("/api/keyboard/text", json={"text": "hello world"})
    assert controller.actions == [
        ("key", "backspace", (), 3),
        ("key", "a", ("ctrl",), 1),
        ("text", "hello world"),
    ]


@pytest.mark.parametrize(
    "body",
    [
        {"key": "win"},
        {"key": "r", "modifiers": ["win"]},
        {"key": "enter", "repeat": 1000},
        {"key": "enter", "extra": 1},
    ],
)
def test_keyboard_rejects_disallowed(client, controller, body):
    assert client.post("/api/keyboard/key", json=body).status_code == 422
    assert controller.actions == []


def test_text_length_limit(client):
    assert client.post("/api/keyboard/text", json={"text": "x" * 1001}).status_code == 422


def test_mouse_click(client, controller):
    client.post("/api/mouse/click", json={"button": "right"})
    assert controller.actions == [("click", "right", False)]


def test_shutdown_only_from_this_pc(app, client):
    assert client.post("/api/shutdown").status_code == 403
    with make_client(app, client=("127.0.0.1", 1)) as local:
        assert local.post("/api/shutdown").status_code == 200


def test_frontend_or_placeholder_served(anon):
    assert anon.get("/").status_code == 200


def test_static_mime_types(anon):
    import pytest as _pytest

    from media_remote.app import STATIC_DIR

    if not (STATIC_DIR / "index.html").exists():
        _pytest.skip("frontend not built")
    index = anon.get("/")
    assert "text/html" in index.headers["content-type"]
    js = next((STATIC_DIR / "assets").glob("*.js")).name
    r = anon.get(f"/assets/{js}")
    assert r.headers["content-type"].startswith("text/javascript")
    assert "immutable" in r.headers["cache-control"]
    assert anon.get("/manifest.webmanifest").headers["content-type"].startswith("application/manifest+json")
