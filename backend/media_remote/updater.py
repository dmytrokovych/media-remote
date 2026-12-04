"""Self-update from the official GitHub repository's latest stable release.

Trust model: release metadata comes only from the pinned repository over HTTPS. The ZIP must be the
release's versioned Windows asset at the canonical download URL, and its SHA-256 must match the digest
GitHub computed for the asset and/or the release's SHA256SUMS.txt. The phone can only trigger
"check" and "install <version it was shown>"; it never supplies URLs or files.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from . import __version__

log = logging.getLogger(__name__)

REPO = "dmytrokovych/media-remote"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
TAG_RE = re.compile(r"^v(\d{1,4})\.(\d{1,4})\.(\d{1,4})$")
SUMS_NAME = "SHA256SUMS.txt"
ZIP_TOP = "MediaRemote"
MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_UNPACKED_BYTES = 150 * 1024 * 1024
MAX_FILES = 3000
MAX_NOTES = 4000
CHECK_INTERVAL = 6 * 3600
RETRY_INTERVAL = 30 * 60  # after a failed check or download
AUTO_IDLE_SECONDS = 15 * 60  # install automatically only when the remote was not used for this long
AUTO_WAIT_INTERVAL = 10 * 60  # re-check for idleness while an automatic install waits
MAX_AUTO_ATTEMPTS = 3  # per version; after that only a manual install from the phone is offered
MANUAL_CHECK_MIN_INTERVAL = 10
REQUIRED_FILES = (
    "backend/requirements.txt",
    "backend/media_remote/__init__.py",
    "backend/media_remote/__main__.py",
    "backend/media_remote/apply_update.py",
    "backend/media_remote/static/index.html",
)


class UpdateError(Exception):
    """A user-presentable update failure."""


def parse_version(text: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})", text.strip())
    if not m:
        raise ValueError(f"not a version: {text!r}")
    return int(m[1]), int(m[2]), int(m[3])


def asset_name(version: str) -> str:
    return f"MediaRemote-{version}-windows.zip"


@dataclass(frozen=True)
class Release:
    version: str
    tag: str
    notes: str
    published: str | None
    url: str
    size: int
    sha256: str | None  # from GitHub's asset digest; may be absent
    sums_url: str | None


def _canonical_url(tag: str, name: str) -> str:
    return f"{DOWNLOAD_PREFIX}{tag}/{name}"


def parse_release(data: dict) -> Release:
    """Validates GitHub release JSON and extracts the Windows asset. Raises UpdateError."""
    tag = data.get("tag_name")
    if not isinstance(tag, str) or not TAG_RE.match(tag):
        raise UpdateError("Остання версія має неочікуваний номер")
    if data.get("draft") or data.get("prerelease"):
        raise UpdateError("Остання версія не є стабільною")
    version = tag[1:]
    assets = {a.get("name"): a for a in data.get("assets") or [] if isinstance(a, dict)}
    asset = assets.get(asset_name(version))
    if not asset:
        raise UpdateError("В останній версії немає пакета для Windows")
    url = asset.get("browser_download_url")
    if url != _canonical_url(tag, asset_name(version)):
        raise UpdateError("Пакет оновлення розміщено не в офіційному репозиторії")
    size = asset.get("size")
    if not isinstance(size, int) or not 0 < size <= MAX_ZIP_BYTES:
        raise UpdateError("Пакет оновлення має некоректний розмір")
    sha256 = None
    digest = asset.get("digest")
    if isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        sha256 = digest.split(":", 1)[1]
    sums = assets.get(SUMS_NAME)
    sums_url = None
    if sums and sums.get("browser_download_url") == _canonical_url(tag, SUMS_NAME):
        sums_url = sums["browser_download_url"]
    if not sha256 and not sums_url:
        raise UpdateError("Для пакета оновлення немає контрольної суми")
    notes = data.get("body") if isinstance(data.get("body"), str) else ""
    published = data.get("published_at") if isinstance(data.get("published_at"), str) else None
    return Release(version, tag, notes[:MAX_NOTES], published, url, size, sha256, sums_url)


def parse_sums(text: str, name: str) -> str | None:
    for line in text.splitlines():
        m = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(\S+)", line.strip())
        if m and m[2] == name:
            return m[1].lower()
    return None


# --- HTTP (stdlib only) ---------------------------------------------------------


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError("refusing non-HTTPS redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_HttpsOnlyRedirect())


def http_open(url: str, headers: dict[str, str] | None = None, timeout: float = 20.0):
    if not url.startswith("https://"):
        raise UpdateError("Дозволено лише HTTPS-адреси")
    req = urllib.request.Request(url, headers={"User-Agent": f"MediaRemote/{__version__}", **(headers or {})})
    return _opener.open(req, timeout=timeout)


def _network_error(exc: Exception) -> UpdateError:
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (403, 429):
            return UpdateError("GitHub тимчасово обмежив запити. Спробуйте пізніше.")
        if exc.code == 404:
            return UpdateError("Опублікованих версій не знайдено")
        return UpdateError(f"GitHub повернув помилку HTTP {exc.code}")
    return UpdateError("Немає зв’язку з GitHub. Перевірте інтернет на комп’ютері.")


def fetch_latest(opener=http_open) -> Release:
    try:
        with opener(API_LATEST, {"Accept": "application/vnd.github+json"}) as resp:
            data = json.loads(resp.read(2_000_000))
    except UpdateError:
        raise
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise _network_error(exc) from exc
    except ValueError as exc:
        raise UpdateError("GitHub повернув некоректні дані про версію") from exc
    return parse_release(data)


def download(
    release: Release,
    dest_dir: Path,
    opener=http_open,
    progress: Callable[[int, int], None] = lambda done, total: None,
) -> Path:
    """Downloads (resuming a partial download) and verifies the package. Returns the verified ZIP path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    expected = release.sha256
    if release.sums_url:
        try:
            with opener(release.sums_url) as resp:
                from_sums = parse_sums(resp.read(100_000).decode("utf-8", "replace"), asset_name(release.version))
        except UpdateError:
            raise
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise _network_error(exc) from exc
        if expected and from_sums and from_sums != expected:
            raise UpdateError("Контрольні суми не збігаються, оновлення відхилено")
        expected = expected or from_sums
    if not expected:
        raise UpdateError("Для пакета Windows немає контрольної суми")

    final = dest_dir / asset_name(release.version)
    part = final.with_suffix(".zip.part")
    offset = part.stat().st_size if part.exists() else 0
    if offset > release.size:
        part.unlink()
        offset = 0
    if offset < release.size:
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with opener(release.url, headers, 60.0) as resp:
                if offset and getattr(resp, "status", 200) != 206:
                    offset = 0  # server ignored the range: start over
                with open(part, "ab" if offset else "wb") as out:
                    done = offset
                    while chunk := resp.read(256 * 1024):
                        done += len(chunk)
                        if done > release.size:
                            raise UpdateError("Завантажений файл більший, ніж заявлено")
                        out.write(chunk)
                        progress(done, release.size)
        except UpdateError:
            part.unlink(missing_ok=True)
            raise
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            # Keep the partial file: the next attempt resumes it.
            raise UpdateError("Завантаження перервалося. Спробуйте ще раз, щоб продовжити.") from exc

    digest = hashlib.sha256()
    with open(part, "rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    if part.stat().st_size != release.size or digest.hexdigest() != expected:
        part.unlink(missing_ok=True)
        raise UpdateError("Завантажений файл не пройшов перевірку і був видалений. Спробуйте ще раз.")
    os.replace(part, final)
    return final


def safe_extract(zip_path: Path, dest: Path, expected_version: str) -> Path:
    """Extracts the release ZIP into dest, refusing traversal, links and oversized archives.

    Returns the extracted MediaRemote/ directory.
    """
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    root = dest.resolve()
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as exc:
        raise UpdateError("Пакет оновлення пошкоджений") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_FILES:
            raise UpdateError("Пакет оновлення містить забагато файлів")
        if sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES:
            raise UpdateError("Пакет оновлення завеликий")
        written = 0
        for info in infos:
            name = info.filename
            parts = name.split("/")
            if (
                not name.startswith(f"{ZIP_TOP}/")
                or "\\" in name
                or ":" in name
                or any(p in ("..", ".") for p in parts)
                or stat.S_ISLNK(info.external_attr >> 16)
            ):
                raise UpdateError(f"Небезпечний шлях у пакеті оновлення: {name[:80]}")
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise UpdateError(f"Небезпечний шлях у пакеті оновлення: {name[:80]}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                while chunk := src.read(1024 * 1024):
                    written += len(chunk)
                    if written > MAX_UNPACKED_BYTES:
                        raise UpdateError("Пакет оновлення завеликий")
                    out.write(chunk)
    top = root / ZIP_TOP
    for rel in REQUIRED_FILES:
        if not (top / rel).is_file():
            raise UpdateError(f"Пакет оновлення неповний (бракує {rel})")
    init = (top / "backend/media_remote/__init__.py").read_text(encoding="utf-8")
    m = re.search(r'__version__ = "([^"]+)"', init)
    if not m or m[1] != expected_version:
        raise UpdateError("Пакет оновлення містить іншу версію")
    return top


# --- installation layout and helper launch ----------------------------------------


@dataclass(frozen=True)
class Layout:
    root: Path  # folder containing backend/, start.bat, .venv/
    python: Path  # console interpreter (used for pip)
    pythonw: Path  # windowless interpreter (used to restart the app)

    @property
    def work_dir(self) -> Path:
        return self.root / ".update"


def detect_layout() -> tuple[Layout | None, str | None]:
    """Updates are only applied to a standard install created by install.bat."""
    root = Path(__file__).resolve().parent.parent.parent
    if (root / ".git").exists():
        return None, "Це копія вихідного коду. Оновлюйте її через git pull."
    if sys.platform != "win32":
        return None, "Автоматичні оновлення доступні лише у Windows."
    venv = root / ".venv"
    if Path(sys.prefix).resolve() != venv.resolve():
        return None, "Пульт запущено не зі встановленого середовища .venv. Запустіть install.bat."
    scripts = venv / "Scripts"
    if not os.access(root, os.W_OK):
        return None, f"Немає дозволу на запис у теку встановлення: {root}"
    pythonw = scripts / "pythonw.exe"
    return Layout(root, scripts / "python.exe", pythonw if pythonw.exists() else scripts / "python.exe"), None


def spawn_detached(args: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.Popen:
    kwargs: dict = {
        "cwd": str(cwd),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform == "win32":
        detached, new_group, no_window, breakaway = 0x8, 0x200, 0x08000000, 0x01000000
        try:
            return subprocess.Popen(args, creationflags=detached | new_group | no_window | breakaway, **kwargs)
        except OSError:  # the parent's job object may forbid breakaway
            return subprocess.Popen(args, creationflags=detached | new_group | no_window, **kwargs)
    return subprocess.Popen(args, start_new_session=True, **kwargs)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class UpdateManager:
    layout: Layout | None
    blocked_reason: str | None = None
    port: int = 8765
    restart_args: list[str] = field(default_factory=lambda: ["--background"])
    result_path: Path | None = None
    current: str = __version__
    fetch: Callable[[], Release] = fetch_latest
    downloader: Callable[..., Path] = download
    spawner: Callable[..., object] = spawn_detached
    on_change: Callable[[], None] = lambda: None
    auto_check: bool = True
    # Automatic installation (approved by the owner for stable releases). Versions that failed to
    # install or were rolled back are not installed automatically again.
    state_path: Path | None = None
    auto_install: bool = False
    last_activity: Callable[[], float] = lambda: 0.0  # time.monotonic() of the last phone command
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        self.state = "idle"
        self.release: Release | None = None
        self.progress: int | None = None
        self.error: str | None = None
        self.checked_at: str | None = None
        self.last_result: dict | None = None
        self._last_check = 0.0
        self._lock = threading.Lock()
        self._started = self.clock()
        if self.layout is None and self.blocked_reason is None:
            self.blocked_reason = "У цьому режимі оновлення недоступні."
        self._auto = self._load_state()
        self._read_last_result()

    # -- state ---------------------------------------------------------------
    def _set(self, **changes) -> None:
        for key, value in changes.items():
            setattr(self, key, value)
        try:
            self.on_change()
        except Exception:
            log.exception("update notification failed")

    def snapshot(self) -> dict:
        available = self.release is not None and parse_version(self.release.version) > parse_version(self.current)
        return {
            "current": self.current,
            "latest": self.release.version if self.release else None,
            "available": available,
            "notes": self.release.notes if available and self.release else "",
            "published": self.release.published if self.release else None,
            "state": self.state,
            "progress": self.progress,
            "error": self.error,
            "checked_at": self.checked_at,
            "can_install": available and self.layout is not None and self.state not in ("downloading", "installing"),
            "blocked_reason": self.blocked_reason,
            "last_result": self.last_result,
            "auto": self.auto_install and self.layout is not None,
        }

    # -- automatic installation ---------------------------------------------------------
    def _load_state(self) -> dict:
        data: dict = {}
        if self.state_path and self.state_path.exists():
            try:
                data = json.loads(self.state_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
        skipped = data.get("skipped") if isinstance(data, dict) else None
        attempts = data.get("attempts") if isinstance(data, dict) else None
        return {
            "skipped": [v for v in skipped or [] if isinstance(v, str)],
            "attempts": {k: v for k, v in (attempts or {}).items() if isinstance(v, int)},
        }

    def _save_state(self) -> None:
        if not self.state_path:
            return
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._auto), encoding="utf-8")
            os.replace(tmp, self.state_path)
        except OSError:
            log.exception("Saving the update state failed")

    def _skip(self, version: str) -> None:
        if version not in self._auto["skipped"]:
            self._auto["skipped"] = [*self._auto["skipped"], version][-20:]
            self._save_state()

    def idle_seconds(self) -> float:
        last = self.last_activity() or self._started
        return max(0.0, self.clock() - last)

    def auto_install_version(self) -> str | None:
        """The version to install automatically now, or None (disabled, nothing new, skipped, or busy)."""
        if not self.auto_install or self.layout is None or self.release is None:
            return None
        if self.state not in ("available", "error"):
            return None
        version = self.release.version
        if parse_version(version) <= parse_version(self.current) or version in self._auto["skipped"]:
            return None
        if self._auto["attempts"].get(version, 0) >= MAX_AUTO_ATTEMPTS:
            return None
        if self.idle_seconds() < AUTO_IDLE_SECONDS:
            log.info("Update %s waits until the remote has been idle for a while", version)
            return None
        self._auto["attempts"][version] = self._auto["attempts"].get(version, 0) + 1
        self._save_state()
        return version

    def next_check_delay(self) -> float:
        if self.state == "error":
            return RETRY_INTERVAL
        if self.auto_install and self.layout is not None and self.snapshot()["available"]:
            version = self.release.version if self.release else ""
            if version not in self._auto["skipped"] and self._auto["attempts"].get(version, 0) < MAX_AUTO_ATTEMPTS:
                return AUTO_WAIT_INTERVAL
        return CHECK_INTERVAL

    def _read_last_result(self) -> None:
        if not self.result_path or not self.result_path.exists():
            return
        try:
            self.last_result = json.loads(self.result_path.read_text(encoding="utf-8"))
            log.info("Last update: %s", self.last_result)
        except (OSError, ValueError):
            self.last_result = None
        self.result_path.unlink(missing_ok=True)
        result = self.last_result if isinstance(self.last_result, dict) else {}
        if result.get("status") in ("rolled_back", "failed") and isinstance(result.get("to"), str):
            self._skip(result["to"])  # do not retry a version that failed to start automatically

    # -- check ------------------------------------------------------------------
    def check(self, manual: bool = False) -> dict:
        if not self._lock.acquire(blocking=False):
            return self.snapshot()  # an install or check is already running
        try:
            if manual and time.monotonic() - self._last_check < MANUAL_CHECK_MIN_INTERVAL:
                return self.snapshot()
            self._last_check = time.monotonic()
            self._set(state="checking", error=None)
            try:
                release = self.fetch()
            except UpdateError as exc:
                log.info("Update check failed: %s", exc)
                self._set(state="error", error=str(exc))
                return self.snapshot()
            newer = parse_version(release.version) > parse_version(self.current)
            self._set(release=release, checked_at=_now(), state="available" if newer else "up_to_date")
            if newer:
                log.info("Update available: %s -> %s", self.current, release.version)
            return self.snapshot()
        finally:
            self._lock.release()

    # -- install ------------------------------------------------------------------
    def validate_install(self, version: str) -> None:
        snap = self.snapshot()
        if self.layout is None:
            raise UpdateError(self.blocked_reason or "Оновлення недоступні")
        if not snap["available"] or self.release is None or self.release.version != version:
            raise UpdateError("Ця версія не є доступним оновленням. Перевірте ще раз.")
        if self.state in ("downloading", "installing", "checking"):
            raise UpdateError("Оновлення вже виконується")

    def install(self, version: str) -> bool:
        """Downloads, verifies, extracts and hands over to the helper. Returns True if the app must exit."""
        if not self._lock.acquire(blocking=False):
            raise UpdateError("Оновлення вже виконується")
        try:
            self.validate_install(version)
            assert self.layout is not None and self.release is not None
            layout, release = self.layout, self.release
            work = layout.work_dir
            self._set(state="downloading", progress=0, error=None)
            last = [-1]

            def progress(done: int, total: int) -> None:
                pct = int(done * 100 / total)
                if pct >= last[0] + 2:
                    last[0] = pct
                    self._set(progress=pct)

            try:
                zip_path = self.downloader(release, work / "downloads", progress=progress)
                self._set(state="installing", progress=None)
                staging = safe_extract(zip_path, work / "staging", release.version)
                helper = work / "apply_update.py"
                shutil.copy2(Path(__file__).with_name("apply_update.py"), helper)
                args = [
                    str(layout.python),
                    "-I",
                    str(helper),
                    "--root", str(layout.root),
                    "--staging", str(staging),
                    "--pid", str(os.getpid()),
                    "--python", str(layout.python),
                    "--pythonw", str(layout.pythonw),
                    "--port", str(self.port),
                    "--from-version", self.current,
                    "--to-version", release.version,
                    "--start-args", json.dumps(self.restart_args),
                    "--result", str(self.result_path or work / "update-result.json"),
                    "--log", str(work / "update.log"),
                ]  # fmt: skip
                self.spawner(args, cwd=work)
                log.info("Update helper started; shutting down for update to %s", release.version)
                return True
            except UpdateError as exc:
                self._set(state="error", error=str(exc), progress=None)
                raise
            except Exception as exc:
                log.exception("Update failed")
                self._set(state="error", error="Не вдалося підготувати оновлення", progress=None)
                raise UpdateError("Не вдалося підготувати оновлення") from exc
        finally:
            self._lock.release()
