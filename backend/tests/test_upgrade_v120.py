"""Upgrade 1.2.0 -> this version, driven by unmodified copies of 1.2.0's updater and helper.

This is what the owner's PC runs: 1.2.0's UpdateManager notices the release, waits until the remote has been
idle for 15 minutes, downloads and verifies the package, extracts it and starts 1.2.0's apply_update.py,
which swaps the files, restarts the app and rolls back if the new version does not come up.

Only the network is replaced (GitHub's release JSON and the download are served from the built package) and
the helper is told the PID of the running test server instead of pytest's own.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import importlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest
from test_apply_update import free_port, health, release_zip, shutdown, wait_version

from media_remote import __version__

LEGACY = Path(__file__).resolve().parent / "legacy_v1_2_0"
REPO = "dmytrokovych/media-remote"


def load_v120():
    spec = importlib.util.spec_from_file_location(
        "legacy_v1_2_0", LEGACY / "__init__.py", submodule_search_locations=[str(LEGACY)]
    )
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["legacy_v1_2_0"] = pkg
    spec.loader.exec_module(pkg)
    return importlib.import_module("legacy_v1_2_0.updater")


def v120_tree(dest: Path) -> None:
    """The real v1.2.0 backend and desktop dashboard from its git tag, built with v1.2.0's own script
    (the phone frontend is not needed to serve the API)."""
    dest.mkdir(parents=True)
    archive = subprocess.run(
        [
            "git",
            "archive",
            "v1.2.0",
            "backend/media_remote",
            "backend/requirements.txt",
            "README.md",
            "dashboard",
            "scripts/build_dashboard.py",
        ],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        check=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")
    subprocess.run([sys.executable, str(dest / "scripts/build_dashboard.py")], check=True, capture_output=True)
    shutil.rmtree(dest / "dashboard")
    shutil.rmtree(dest / "scripts")
    assert '__version__ = "1.2.0"' in (dest / "backend/media_remote/__init__.py").read_text(encoding="utf-8")


def update_status(port: int) -> dict:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/update", headers={"Authorization": "Bearer paired-phone-token-0123456789"}
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def update_result(port: int, home: Path, timeout: float = 30) -> dict:
    """The helper's outcome: reported by the app if it read it at startup, else still in the file for the next start."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(Exception):
            reported = update_status(port).get("last_result")
            if reported:
                return reported
        with contextlib.suppress(Exception):
            return json.loads((home / "update-result.json").read_text(encoding="utf-8"))
        time.sleep(0.2)
    raise AssertionError("no update result")


class FakeGitHub:
    """Serves one release: the canonical asset URLs map to local bytes."""

    def __init__(self, version: str, package: bytes, digest_in_json: bool = True) -> None:
        self.version = version
        self.package = package
        self.tag = f"v{version}"
        name = f"MediaRemote-{version}-windows.zip"
        self.base = f"https://github.com/{REPO}/releases/download/{self.tag}/"
        sha = hashlib.sha256(package).hexdigest()
        self.files = {self.base + name: package, self.base + "SHA256SUMS.txt": f"{sha}  {name}\n".encode()}
        self.release = {
            "tag_name": self.tag,
            "draft": False,
            "prerelease": False,
            "body": "## 1.3.0\n- test",
            "published_at": "2026-12-05T12:00:00Z",
            "assets": [
                {
                    "name": name,
                    "browser_download_url": self.base + name,
                    "size": len(package),
                    **({"digest": f"sha256:{sha}"} if digest_in_json else {}),
                },
                {"name": "SHA256SUMS.txt", "browser_download_url": self.base + "SHA256SUMS.txt", "size": 100},
            ],
        }
        self.served: list[str] = []

    def opener(self, url, headers=None, timeout=20.0):
        self.served.append(url)
        data = self.files[url]
        offset = int(re.match(r"bytes=(\d+)-", (headers or {}).get("Range", "bytes=0-"))[1])
        return _Resp(data[offset:], 206 if offset else 200)


class _Resp(io.BytesIO):
    def __init__(self, data: bytes, status: int) -> None:
        super().__init__(data)
        self.status = status


def start_old(root: Path, home: Path, port: int) -> subprocess.Popen:
    env = {**__import__("os").environ, "PYTHONPATH": str(root / "backend"), "MEDIA_REMOTE_HOME": str(home)}
    old = subprocess.Popen(
        [sys.executable, "-m", "media_remote", "--background", "--port", str(port), "--dummy"], cwd=root, env=env
    )
    threading.Thread(target=old.wait, daemon=True).start()
    assert wait_version(port, "1.2.0"), "1.2.0 did not start"
    return old


def v120_manager(v120, root: Path, home: Path, port: int, github: FakeGitHub, old_pid: int, clock: list[float]):
    def spawner(args, cwd):
        args = list(args)
        args[args.index("--pid") + 1] = str(old_pid)  # the app being replaced is the test server
        return v120.spawn_detached(args, cwd=cwd)

    return v120.UpdateManager(
        layout=v120.Layout(root, Path(sys.executable), Path(sys.executable)),
        port=port,
        # 1.2.0 restarts itself with these (see 1.2.0 __main__): no --logon, so no browser is opened
        restart_args=["--background", "--port", str(port), "--dummy"],
        result_path=home / "update-result.json",
        state_path=home / "update-state.json",
        auto_install=True,
        auto_check=False,
        fetch=lambda: v120.parse_release(github.release),
        downloader=functools.partial(v120.download, opener=github.opener),
        spawner=spawner,
        clock=lambda: clock[0],
        last_activity=lambda: clock[1],
    )


@pytest.fixture
def old_install(tmp_path, monkeypatch):
    root = tmp_path / "MediaRemote"
    home = tmp_path / "home"
    v120_tree(root)
    # the app, its updater and the helper it starts all share one profile folder
    monkeypatch.setenv("MEDIA_REMOTE_HOME", str(home))
    # settings of an existing 1.2.0 install, paired phones included
    home.mkdir()
    settings = {
        "token": "paired-phone-token-0123456789",
        "port": 8765,
        "bind": "0.0.0.0",
        "allowed_networks": [],
        "auto_update": True,
    }
    (home / "config.json").write_text(json.dumps(settings), encoding="utf-8")
    port = free_port()
    old = start_old(root, home, port)
    yield root, home, port, old
    with contextlib.suppress(Exception):
        shutdown(port, json.loads((home / "config.json").read_text())["token"])
    time.sleep(0.5)


def test_v120_installs_this_version_automatically_after_idle(tmp_path, old_install):
    v120 = load_v120()
    root, home, port, old = old_install
    package = release_zip(tmp_path).read_bytes()
    github = FakeGitHub(__version__, package)
    old_dashboard = (home / "home/index.html").read_text(encoding="utf-8")
    old_assets = re.findall(r'(?:src|href)="(assets/[^"]+)"', old_dashboard)
    clock = [10_000.0, 10_000.0]  # now, last phone command
    manager = v120_manager(v120, root, home, port, github, old.pid, clock)

    assert manager.check()["available"] is True
    assert manager.auto_install_version() is None  # the remote was just used
    clock[0] += v120.AUTO_IDLE_SECONDS - 1
    assert manager.auto_install_version() is None
    clock[0] += 2
    assert manager.auto_install_version() == __version__  # idle for 15 minutes

    assert manager.install(__version__) is True  # helper started; the app must now exit
    shutdown(port, "paired-phone-token-0123456789")  # what the app does after install() returns True
    assert wait_version(port, __version__, timeout=90), (root / ".update/update.log").read_text()

    # integrity: the package came from the canonical URL and matched both checksums
    assert github.base + f"MediaRemote-{__version__}-windows.zip" in github.served
    assert github.base + "SHA256SUMS.txt" in github.served
    result = update_result(port, home)
    assert result["status"] == "success" and result["from"] == "1.2.0" and result["to"] == __version__

    # pairing and settings preserved, the new preference added with its default
    config = json.loads((home / "config.json").read_text())
    assert config["token"] == "paired-phone-token-0123456789" and config["auto_update"] is True
    assert config["open_dashboard_at_logon"] is True

    # new phone frontend in the stable install path
    static = (root / "backend/media_remote/static/index.html").read_text(encoding="utf-8")
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        assert static == z.read("MediaRemote/backend/media_remote/static/index.html").decode()

    # new desktop dashboard content in the profile folder
    music = (home / "home/music.html").read_text(encoding="utf-8")
    assert "RDCLAK5uy_l6iwn_NChNpDeUQkGxLIX1AedfkRmIXcs" in music and "tab-guard" in music
    assert "PLWDVZJbMQT-YkW_eOnMV96xfD5epNZgSH" in (home / "home/index.html").read_text(encoding="utf-8")
    # a dashboard tab still showing the 1.2.0 page keeps all its files until it is reloaded
    for asset in old_assets:
        assert (home / "home" / asset).is_file(), asset

    # the phone sees the new version (and reloads itself, see connection.test.ts)
    assert health(port) == __version__


def test_v120_rejects_a_tampered_package_and_keeps_running(tmp_path, old_install):
    v120 = load_v120()
    root, home, port, old = old_install
    package = release_zip(tmp_path).read_bytes()
    github = FakeGitHub(__version__, package)
    url = github.base + f"MediaRemote-{__version__}-windows.zip"
    github.files[url] = package[:-10] + b"x" * 10  # same size, different bytes
    clock = [10_000.0, 0.0]
    manager = v120_manager(v120, root, home, port, github, old.pid, clock)
    manager.check()
    with pytest.raises(v120.UpdateError, match="не пройшов перевірку"):
        manager.install(__version__)
    assert manager.state == "error"
    assert not list((root / ".update/downloads").glob("*.zip*"))  # nothing half-verified left behind
    assert health(port) == "1.2.0"


def test_v120_rolls_back_a_version_that_does_not_start(tmp_path, old_install):
    v120 = load_v120()
    root, home, port, old = old_install
    zip_path = release_zip(tmp_path)
    broken = tmp_path / "broken.zip"
    with zipfile.ZipFile(zip_path) as src, zipfile.ZipFile(broken, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info)
            if info.filename == "MediaRemote/backend/media_remote/__main__.py":
                data = b"raise SystemExit(3)\n"
            dst.writestr(info, data)
    github = FakeGitHub(__version__, broken.read_bytes())
    clock = [10_000.0, 1.0]  # last phone command long ago
    manager = v120_manager(v120, root, home, port, github, old.pid, clock)
    manager.check()
    assert manager.auto_install_version() == __version__
    assert manager.install(__version__) is True
    shutdown(port, "paired-phone-token-0123456789")
    assert wait_version(port, "1.2.0", timeout=120), (root / ".update/update.log").read_text()
    assert update_result(port, home)["status"] == "rolled_back"
    assert json.loads((home / "config.json").read_text())["token"] == "paired-phone-token-0123456789"
    # after the restart 1.2.0 reads the result and never installs this version automatically again
    again = v120_manager(v120, root, home, port, github, old.pid, clock)
    again.check()
    assert again.auto_install_version() is None
    shutil.rmtree(root / ".update", ignore_errors=True)
