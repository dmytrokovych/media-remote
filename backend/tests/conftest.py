from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from media_remote.app import create_app
from media_remote.config import Settings
from media_remote.controllers import DummyController
from media_remote.security import PairingManager

TOKEN = "test-token-0123456789abcdef"
BASE = "http://127.0.0.1:8765"
LAN_CLIENT = ("192.168.1.20", 50000)


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_REMOTE_HOME", str(tmp_path))


@pytest.fixture
def controller() -> DummyController:
    return DummyController()


@pytest.fixture
def app(controller):
    return create_app(
        Settings(token=TOKEN), controller, PairingManager(pin="123456"), hostname="media-pc", poll_interval=0.05
    )


def make_client(app, client=LAN_CLIENT, base_url=BASE, auth=True) -> TestClient:
    headers = {"Authorization": f"Bearer {TOKEN}"} if auth else {}
    return TestClient(app, base_url=base_url, client=client, headers=headers)


@pytest.fixture
def client(app):
    with make_client(app) as c:
        yield c


@pytest.fixture
def anon(app):
    with make_client(app, auth=False) as c:
        yield c
