import time
from contextlib import contextmanager

import pytest
from conftest import TOKEN, make_client
from starlette.websockets import WebSocketDisconnect

HOST = {"host": "127.0.0.1:8765"}


@contextmanager
def connect(client):
    with client.websocket_connect("/ws", headers=HOST) as ws:
        ws.send_json({"t": "auth", "token": TOKEN})
        hello = ws.receive_json()
        assert hello["t"] == "hello" and hello["volume"] == 50
        yield ws


def sync(ws):
    """Messages are handled in order, so a pong means everything before it was executed."""
    ws.send_json({"t": "ping"})
    while ws.receive_json()["t"] != "pong":
        pass


def test_ws_rejects_bad_token(client):
    with client.websocket_connect("/ws", headers=HOST) as ws:
        ws.send_json({"t": "auth", "token": "nope"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
    assert exc.value.code == 4401


def test_ws_rejects_non_auth_first_message(client, controller):
    with client.websocket_connect("/ws", headers=HOST) as ws:
        ws.send_json({"t": "move", "dx": 5, "dy": 5})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    assert controller.actions == []


def test_ws_rejects_foreign_origin(client):
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws", headers={**HOST, "origin": "http://evil.example"}),
    ):
        pass


def test_ws_rejects_public_ip(app):
    with (
        make_client(app, client=("8.8.8.8", 1)) as c,
        pytest.raises(WebSocketDisconnect),
        c.websocket_connect("/ws", headers=HOST),
    ):
        pass


def test_ws_input_commands(client, controller):
    with connect(client) as ws:
        ws.send_json({"t": "move", "dx": 12, "dy": -7})
        ws.send_json({"t": "scroll", "dy": 120})
        ws.send_json({"t": "click", "button": "left", "double": True})
        ws.send_json({"t": "button", "button": "left", "down": True})
        ws.send_json({"t": "button", "button": "left", "down": False})
        ws.send_json({"t": "key", "key": "enter"})
        ws.send_json({"t": "text", "text": "héllo"})
        ws.send_json({"t": "volume", "level": 42})
        sync(ws)
    assert controller.actions == [
        ("move", 12, -7),
        ("scroll", 0, 120),
        ("click", "left", True),
        ("button", "left", True),
        ("button", "left", False),
        ("key", "enter", (), 1),
        ("text", "héllo"),
        ("volume", 42),
    ]


def test_ws_invalid_messages_do_not_disconnect(client, controller):
    with connect(client) as ws:
        ws.send_text("not json")
        assert ws.receive_json()["t"] == "error"
        ws.send_json({"t": "move", "dx": 999999, "dy": 0})
        assert ws.receive_json()["t"] == "error"
        ws.send_json({"t": "key", "key": "win"})
        assert ws.receive_json()["t"] == "error"
        sync(ws)
    assert controller.actions == []


def test_ws_receives_state_after_rest_change(client):
    with connect(client) as ws:
        client.post("/api/volume", json={"level": 77})
        msg = ws.receive_json()
        while msg["t"] != "state":
            msg = ws.receive_json()
        assert msg["volume"] == 77


def test_ws_syncs_volume_changed_on_pc(client, controller):
    with connect(client) as ws:
        controller.level = 12  # e.g. changed with the laptop's volume keys
        controller.muted = True
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            msg = ws.receive_json()
            if msg["t"] == "state" and msg["volume"] == 12:
                assert msg["muted"] is True
                break
        else:
            pytest.fail("no state update")
