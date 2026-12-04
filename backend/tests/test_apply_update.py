"""Real-process test of the update helper: old app running -> files swapped -> new app healthy.

Uses only the OS, Python and the dummy controller, so it runs on Linux and Windows CI.
"""

import contextlib
import json
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parent.parent / "media_remote"
REQ = Path(__file__).resolve().parent.parent / "requirements.txt"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_tree(dest: Path, version: str, broken: bool = False) -> None:
    shutil.copytree(PKG, dest / "backend/media_remote", ignore=shutil.ignore_patterns("__pycache__", "static"))
    shutil.copy(REQ, dest / "backend/requirements.txt")
    init = dest / "backend/media_remote/__init__.py"
    init.write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    (dest / "README.md").write_text(version, encoding="utf-8")
    if broken:
        (dest / "backend/media_remote/__main__.py").write_text("raise SystemExit(3)\n", encoding="utf-8")


def health(port: int):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
            return json.loads(r.read())["version"]
    except Exception:
        return None


def wait_version(port: int, version: str, timeout: float = 30) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if health(port) == version:
            return True
        time.sleep(0.2)
    return False


def shutdown(port: int, token: str) -> None:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/shutdown", method="POST", data=b"", headers={"Authorization": f"Bearer {token}"}
    )
    urllib.request.urlopen(req, timeout=5).read()


@pytest.fixture
def install(tmp_path, monkeypatch):
    root = tmp_path / "MediaRemote"
    home = tmp_path / "home"
    make_tree(root, "1.0.0")
    port = free_port()
    monkeypatch.setenv("MEDIA_REMOTE_HOME", str(home))
    env = {**__import__("os").environ, "PYTHONPATH": str(root / "backend"), "MEDIA_REMOTE_HOME": str(home)}
    old = subprocess.Popen(
        [sys.executable, "-m", "media_remote", "--dummy", "--background", "--port", str(port)], cwd=root, env=env
    )
    threading.Thread(target=old.wait, daemon=True).start()  # reap it so its pid disappears
    assert wait_version(port, "1.0.0"), "old version did not start"
    token = json.loads((home / "config.json").read_text())["token"]
    yield root, home, port, old, token
    with contextlib.suppress(Exception):
        shutdown(port, json.loads((home / "config.json").read_text())["token"])
    time.sleep(0.5)


def run_helper(root: Path, home: Path, port: int, pid: int, to_version: str) -> subprocess.Popen:
    work = root / ".update"
    shutil.copy(PKG / "apply_update.py", work / "apply_update.py")
    args = [
        sys.executable, "-I", str(work / "apply_update.py"),
        "--root", str(root), "--staging", str(work / "staging/MediaRemote"), "--pid", str(pid),
        "--python", sys.executable, "--pythonw", sys.executable, "--port", str(port),
        "--from-version", "1.0.0", "--to-version", to_version,
        "--start-args", json.dumps(["--dummy", "--background", "--port", str(port)]),
        "--result", str(home / "update-result.json"), "--log", str(work / "update.log"),
    ]  # fmt: skip
    return subprocess.Popen(args, cwd=work)


def test_update_replaces_files_and_restarts(install):
    root, home, port, old, token = install
    make_tree(root / ".update/staging/MediaRemote", "2.0.0")
    helper = run_helper(root, home, port, old.pid, "2.0.0")
    shutdown(port, token)  # the app stops itself after launching the helper
    assert helper.wait(120) == 0, (root / ".update/update.log").read_text()
    assert health(port) == "2.0.0"
    assert (root / "README.md").read_text() == "2.0.0"
    result = json.loads((home / "update-result.json").read_text())
    assert result["status"] == "success" and result["to"] == "2.0.0"
    assert not (root / ".update/backup").exists() and not (root / ".update/staging").exists()
    assert json.loads((home / "config.json").read_text())["token"] == token  # pairing preserved


def test_failed_update_rolls_back(install):
    root, home, port, old, token = install
    make_tree(root / ".update/staging/MediaRemote", "2.0.0", broken=True)
    helper = run_helper(root, home, port, old.pid, "2.0.0")
    shutdown(port, token)
    assert helper.wait(180) == 1
    assert health(port) == "1.0.0"
    assert (root / "README.md").read_text() == "1.0.0"
    assert '"1.0.0"' in (root / "backend/media_remote/__init__.py").read_text()
    result = json.loads((home / "update-result.json").read_text())
    assert result["status"] == "rolled_back" and "1.0.0" in result["message"]
