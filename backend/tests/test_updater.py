import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest
from conftest import make_client

from media_remote import updater as up
from media_remote.updater import Layout, Release, UpdateError, UpdateManager

TAG = "v9.0.0"
NAME = "MediaRemote-9.0.0-windows.zip"
URL = f"https://github.com/dmytrokovych/media-remote/releases/download/{TAG}/{NAME}"
SUMS_URL = f"https://github.com/dmytrokovych/media-remote/releases/download/{TAG}/SHA256SUMS.txt"


def make_zip(version="9.0.0", extra: dict[str, bytes] | None = None, drop: str | None = None) -> bytes:
    files = {
        "MediaRemote/README.md": b"readme",
        "MediaRemote/backend/requirements.txt": b"fastapi\n",
        "MediaRemote/backend/media_remote/__init__.py": f'__version__ = "{version}"\n'.encode(),
        "MediaRemote/backend/media_remote/__main__.py": b"",
        "MediaRemote/backend/media_remote/apply_update.py": b"",
        "MediaRemote/backend/media_remote/static/index.html": b"<html>",
        **(extra or {}),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            if name != drop:
                zf.writestr(name, data)
    return buf.getvalue()


def release_json(data: bytes, **over) -> dict:
    asset = {"name": NAME, "browser_download_url": URL, "size": len(data), "digest": "sha256:" + sha(data)}
    base = {"tag_name": TAG, "draft": False, "prerelease": False, "body": "Notes", "assets": [asset]}
    base.update(over)
    return base


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Resp(io.BytesIO):
    def __init__(self, data: bytes, status: int = 200, fail_after: int | None = None):
        super().__init__(data)
        self.status = status
        self.fail_after = fail_after
        self.sent = 0

    def read(self, n=-1):
        if self.fail_after is not None and self.sent >= self.fail_after:
            raise OSError("connection reset")
        chunk = super().read(n if n > 0 else -1)
        if self.fail_after is not None:
            chunk = chunk[: self.fail_after - self.sent]
        self.sent += len(chunk)
        return chunk


# --- metadata -------------------------------------------------------------------


def test_parse_release_ok():
    data = make_zip()
    rel = up.parse_release(release_json(data))
    assert (rel.version, rel.url, rel.sha256, rel.notes) == ("9.0.0", URL, sha(data), "Notes")


@pytest.mark.parametrize(
    "over",
    [
        {"tag_name": "9.0.0"},
        {"tag_name": "v9.0.0-beta"},
        {"prerelease": True},
        {"draft": True},
        {"assets": []},
    ],
)
def test_parse_release_rejects(over):
    with pytest.raises(UpdateError):
        up.parse_release(release_json(make_zip(), **over))


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/MediaRemote-9.0.0-windows.zip",
        f"https://github.com/someone-else/media-remote/releases/download/{TAG}/{NAME}",
        f"http://github.com/dmytrokovych/media-remote/releases/download/{TAG}/{NAME}",
    ],
)
def test_parse_release_rejects_foreign_urls(url):
    data = release_json(make_zip())
    data["assets"][0]["browser_download_url"] = url
    with pytest.raises(UpdateError, match="офіційному"):
        up.parse_release(data)


def test_parse_release_needs_a_checksum():
    data = release_json(make_zip())
    del data["assets"][0]["digest"]
    with pytest.raises(UpdateError, match="контрольн"):
        up.parse_release(data)
    data["assets"].append({"name": "SHA256SUMS.txt", "browser_download_url": SUMS_URL, "size": 100})
    assert up.parse_release(data).sums_url == SUMS_URL


def test_parse_sums():
    text = f"{'a' * 64}  other.zip\n{'B' * 64} *{NAME}\n"
    assert up.parse_sums(text, NAME) == "b" * 64
    assert up.parse_sums(text, "missing.zip") is None


def test_version_compare():
    assert up.parse_version("1.10.0") > up.parse_version("1.9.9")
    with pytest.raises(ValueError):
        up.parse_version("1.0")


# --- download ---------------------------------------------------------------------


def test_download_resumes_after_interruption(tmp_path):
    data = make_zip(extra={"MediaRemote/big.bin": bytes(range(256)) * 4000})
    rel = up.parse_release(release_json(data))
    calls = []

    def flaky(url, headers=None, timeout=None):
        calls.append(dict(headers or {}))
        if len(calls) == 1:
            return Resp(data, fail_after=len(data) // 2)
        start = int(headers["Range"].split("=")[1].rstrip("-"))
        return Resp(data[start:], status=206)

    with pytest.raises(UpdateError, match="перервалося"):
        up.download(rel, tmp_path, opener=flaky)
    assert (tmp_path / (NAME + ".part")).stat().st_size == len(data) // 2
    path = up.download(rel, tmp_path, opener=flaky)
    assert path.read_bytes() == data
    assert calls[1]["Range"] == f"bytes={len(data) // 2}-"


def test_download_rejects_tampered_file(tmp_path):
    data = make_zip()
    rel = up.parse_release(release_json(data))
    tampered = data[:-1] + bytes([data[-1] ^ 1])
    with pytest.raises(UpdateError, match="перевірку"):
        up.download(rel, tmp_path, opener=lambda *a, **k: Resp(tampered))
    assert not list(tmp_path.iterdir())


def test_download_rejects_disagreeing_checksums(tmp_path):
    data = make_zip()
    rel = Release("9.0.0", TAG, "", None, URL, len(data), sha(data), SUMS_URL)
    sums = f"{'0' * 64}  {NAME}\n".encode()
    with pytest.raises(UpdateError, match="не збігаються"):
        up.download(rel, tmp_path, opener=lambda url, *a, **k: Resp(sums if url == SUMS_URL else data))


def test_download_offline(tmp_path):
    rel = up.parse_release(release_json(make_zip()))

    def offline(*a, **k):
        raise OSError("no route")

    with pytest.raises(UpdateError, match="перервалося"):
        up.download(rel, tmp_path, opener=offline)


def test_fetch_latest_offline():
    def offline(*a, **k):
        raise OSError("no route")

    with pytest.raises(UpdateError, match="інтернет"):
        up.fetch_latest(opener=offline)


# --- extraction ----------------------------------------------------------------------


def write(tmp_path: Path, data: bytes) -> Path:
    p = tmp_path / "u.zip"
    p.write_bytes(data)
    return p


def test_safe_extract_ok(tmp_path):
    top = up.safe_extract(write(tmp_path, make_zip()), tmp_path / "out", "9.0.0")
    assert (top / "backend/media_remote/static/index.html").read_bytes() == b"<html>"


@pytest.mark.parametrize(
    "bad",
    [
        "MediaRemote/../../evil.txt",
        "/etc/evil",
        "C:/evil",
        "MediaRemote/..\\evil",
        "Other/file.txt",
    ],
)
def test_safe_extract_rejects_unsafe_paths(tmp_path, bad):
    with pytest.raises(UpdateError, match="Небезпечний"):
        up.safe_extract(write(tmp_path, make_zip(extra={bad: b"x"})), tmp_path / "out", "9.0.0")
    assert not (tmp_path / "evil.txt").exists()


def test_safe_extract_rejects_symlinks(tmp_path):
    buf = io.BytesIO(make_zip())
    with zipfile.ZipFile(buf, "a") as zf:
        info = zipfile.ZipInfo("MediaRemote/link")
        info.external_attr = 0o120777 << 16
        zf.writestr(info, "/etc/passwd")
    with pytest.raises(UpdateError, match="Небезпечний"):
        up.safe_extract(write(tmp_path, buf.getvalue()), tmp_path / "out", "9.0.0")


def test_safe_extract_checks_version_and_completeness(tmp_path):
    with pytest.raises(UpdateError, match="іншу версію"):
        up.safe_extract(write(tmp_path, make_zip(version="8.0.0")), tmp_path / "out", "9.0.0")
    missing = "MediaRemote/backend/media_remote/static/index.html"
    with pytest.raises(UpdateError, match="неповний"):
        up.safe_extract(write(tmp_path, make_zip(drop=missing)), tmp_path / "out", "9.0.0")
    with pytest.raises(UpdateError, match="пошкоджений"):
        up.safe_extract(write(tmp_path, b"not a zip"), tmp_path / "out", "9.0.0")


def test_safe_extract_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(up, "MAX_FILES", 3)
    with pytest.raises(UpdateError, match="забагато"):
        up.safe_extract(write(tmp_path, make_zip()), tmp_path / "out", "9.0.0")


# --- manager ------------------------------------------------------------------------


def manager(tmp_path, data=None, **kw) -> UpdateManager:
    data = data or make_zip()
    rel = up.parse_release(release_json(data))
    zip_path = tmp_path / "dl.zip"
    zip_path.write_bytes(data)
    spawned = []
    layout = Layout(tmp_path / "root", Path("py"), Path("pyw"))
    (tmp_path / "root").mkdir(exist_ok=True)
    mgr = UpdateManager(
        layout=layout,
        current="1.1.0",
        fetch=lambda: rel,
        downloader=lambda release, dest, progress: zip_path,
        spawner=lambda args, cwd: spawned.append(args),
        auto_check=False,
        **kw,
    )
    mgr.spawned = spawned
    return mgr


def test_manager_check_and_install(tmp_path):
    mgr = manager(tmp_path)
    snap = mgr.check()
    assert snap["available"] and snap["latest"] == "9.0.0" and snap["can_install"] and snap["notes"] == "Notes"
    with pytest.raises(UpdateError):
        mgr.install("9.0.1")  # only the version shown to the user
    assert mgr.install("9.0.0") is True
    args = mgr.spawned[0]
    assert args[args.index("--to-version") + 1] == "9.0.0"
    assert (tmp_path / "root/.update/apply_update.py").exists()
    assert (tmp_path / "root/.update/staging/MediaRemote/README.md").exists()


def test_manager_up_to_date_and_offline(tmp_path):
    mgr = manager(tmp_path)
    mgr.current = "9.0.0"
    assert mgr.check()["state"] == "up_to_date"

    def offline():
        raise UpdateError("Cannot reach GitHub")

    mgr.fetch = offline
    mgr._last_check = 0
    snap = mgr.check(manual=True)
    assert snap["state"] == "error" and "GitHub" in snap["error"]


def test_manager_without_layout_cannot_install(tmp_path):
    mgr = UpdateManager(layout=None, blocked_reason="source checkout", current="1.0.0", auto_check=False)
    mgr.release = up.parse_release(release_json(make_zip()))
    assert mgr.snapshot()["can_install"] is False
    with pytest.raises(UpdateError, match="source checkout"):
        mgr.install("9.0.0")


def test_manager_reports_previous_result(tmp_path):
    result = tmp_path / "update-result.json"
    result.write_text(json.dumps({"status": "rolled_back", "from": "1.0.0", "to": "9.0.0"}))
    mgr = UpdateManager(layout=None, result_path=result, auto_check=False)
    assert mgr.snapshot()["last_result"]["status"] == "rolled_back"
    assert not result.exists()


# --- API ------------------------------------------------------------------------------


@pytest.fixture
def update_app(tmp_path, controller):
    from conftest import TOKEN

    from media_remote.app import create_app
    from media_remote.config import Settings
    from media_remote.security import PairingManager

    mgr = manager(tmp_path)
    app = create_app(Settings(token=TOKEN), controller, PairingManager(pin="123456"), hostname="pc", updater=mgr)
    return app, mgr


def test_update_endpoints_require_auth(update_app):
    app, mgr = update_app
    with make_client(app, auth=False) as c:
        assert c.get("/api/update").status_code == 401
        assert c.post("/api/update/check").status_code == 401
        assert c.post("/api/update/install", json={"version": "9.0.0"}).status_code == 401
    assert mgr.spawned == []


def test_update_install_flow(update_app):
    app, mgr = update_app
    with make_client(app) as c:
        assert c.get("/api/update").json()["available"] is False
        assert c.post("/api/update/check").json()["latest"] == "9.0.0"
        assert c.post("/api/update/install", json={"version": "9.0.1"}).status_code == 409
        assert c.post("/api/update/install", json={"version": "https://evil/x.zip"}).status_code == 422
        assert c.post("/api/update/install", json={"version": "9.0.0", "url": "x"}).status_code == 422
        assert c.post("/api/update/install", json={"version": "9.0.0"}).status_code == 202
        for _ in range(100):
            if mgr.spawned:
                break
            import time

            time.sleep(0.02)
    assert mgr.spawned and mgr.state == "installing"
