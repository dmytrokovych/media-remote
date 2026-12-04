"""Standalone update installer, run as a separate process from <root>/.update/.

Stdlib only and import-free from the app, because it replaces the app's own files. Steps:
wait for the app to exit -> move current files to a backup -> move the new files in -> pip install if
requirements changed -> start the app -> health-check the new version. Any failure restores the
backup and restarts the previous version. The outcome is written to --result for the app to report.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

PROTECTED = {".venv", ".update", ".git"}
MARKER = "applying.json"  # tells the watchdog (media_remote --watchdog) not to start the app meanwhile
log = logging.getLogger("apply_update")


class Failed(Exception):
    pass


def pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT -> still running
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def wait_for_exit(pid: int, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while pid_alive(pid):
        if time.monotonic() > deadline:
            log.warning("App (pid %s) did not exit; terminating it", pid)
            with contextlib.suppress(OSError):
                os.kill(pid, 15)
            time.sleep(2)
            if pid_alive(pid):
                raise Failed("Не вдалося зупинити запущений пульт")
            return
        time.sleep(0.25)


def health_version(port: int) -> str | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as resp:
            return json.loads(resp.read()).get("version")
    except Exception:
        return None


def wait_port_free(port: int, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while health_version(port) is not None and time.monotonic() < deadline:
        time.sleep(0.3)


def move(src: Path, dst: Path, attempts: int = 40) -> None:
    """Rename with retries: on Windows a just-exited process or antivirus can hold files briefly."""
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except OSError:
            if i == attempts - 1:
                raise
            time.sleep(0.25)


def remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    elif path.exists():
        path.unlink(missing_ok=True)


def run_pip(python: str, requirements: Path) -> None:
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    log.info("Installing dependencies from %s", requirements)
    proc = subprocess.run(
        [python, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", str(requirements)],
        capture_output=True,
        text=True,
        timeout=900,
        creationflags=flags,
    )
    if proc.returncode != 0:
        log.error("pip failed: %s", proc.stdout[-2000:] + proc.stderr[-2000:])
        raise Failed("Не вдалося встановити нові залежності")


def start_app(root: Path, pythonw: str, start_args: list[str]) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root / "backend")
    kwargs: dict = {
        "cwd": str(root),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    args = [pythonw, "-m", "media_remote", *start_args]
    log.info("Starting: %s", args)
    if sys.platform == "win32":
        try:
            return subprocess.Popen(args, creationflags=0x8 | 0x200 | 0x08000000 | 0x01000000, **kwargs)
        except OSError:
            return subprocess.Popen(args, creationflags=0x8 | 0x200 | 0x08000000, **kwargs)
    return subprocess.Popen(args, start_new_session=True, **kwargs)


def wait_healthy(port: int, version: str, proc: subprocess.Popen, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if health_version(port) == version:
            return True
        if proc.poll() is not None:
            return False
        time.sleep(0.5)
    return False


def stop_proc(proc: subprocess.Popen | None) -> None:
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


def write_result(path: Path, **data) -> None:
    data["time"] = datetime.now(UTC).isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def apply(args: argparse.Namespace) -> int:
    root = Path(args.root)
    staging = Path(args.staging)
    work = root / ".update"
    backup = work / "backup"
    start_args = json.loads(args.start_args)
    names = sorted(os.listdir(staging))
    if not names or any(n in PROTECTED or n in ("", ".", "..") or "/" in n or "\\" in n for n in names):
        raise Failed("Некоректний вміст оновлення")

    wait_for_exit(args.pid, 30)
    wait_port_free(args.port, 15)
    remove(backup)
    backup.mkdir(parents=True)
    old_req = (
        (root / "backend" / "requirements.txt").read_bytes() if (root / "backend/requirements.txt").exists() else b""
    )
    new_req = (staging / "backend" / "requirements.txt").read_bytes()
    deps_changed = old_req != new_req

    backed_up: list[str] = []
    placed: list[str] = []
    proc: subprocess.Popen | None = None
    try:
        for name in names:
            if (root / name).exists():
                move(root / name, backup / name)
                backed_up.append(name)
        for name in names:
            move(staging / name, root / name)
            placed.append(name)
        if deps_changed:
            run_pip(args.python, root / "backend" / "requirements.txt")
        proc = start_app(root, args.pythonw, start_args)
        if not wait_healthy(args.port, args.to_version, proc, 60):
            raise Failed(f"Версія {args.to_version} не запустилася")
    except Exception as exc:
        log.exception("Update failed, restoring %s", args.from_version)
        stop_proc(proc)
        failed = work / "failed"
        remove(failed)
        failed.mkdir(parents=True, exist_ok=True)
        for name in placed:
            move(root / name, failed / name)
        for name in backed_up:
            move(backup / name, root / name)
        if deps_changed and old_req:
            try:
                run_pip(args.python, root / "backend" / "requirements.txt")
            except Exception:
                log.exception("Restoring previous dependencies failed")
        restarted = start_app(root, args.pythonw, start_args)
        ok = wait_healthy(args.port, args.from_version, restarted, 60)
        message = str(exc) if isinstance(exc, Failed) else "Не вдалося встановити оновлення"
        write_result(
            Path(args.result),
            status="rolled_back" if ok else "failed",
            **{"from": args.from_version, "to": args.to_version},
            message=message + (f". Відновлено версію {args.from_version}" if ok else ". Запустіть start.bat"),
        )
        remove(failed)
        return 1

    write_result(Path(args.result), status="success", **{"from": args.from_version, "to": args.to_version})
    remove(backup)
    remove(staging.parent)
    remove(work / "downloads")
    log.info("Updated %s -> %s", args.from_version, args.to_version)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    for name in ("root", "staging", "python", "pythonw", "from-version", "to-version", "start-args", "result", "log"):
        p.add_argument(f"--{name}", required=True)
    p.add_argument("--pid", type=int, required=True)
    p.add_argument("--port", type=int, required=True)
    args = p.parse_args(argv)
    logging.basicConfig(
        filename=args.log, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8"
    )
    marker = Path(args.root) / ".update" / MARKER
    with contextlib.suppress(OSError):
        marker.write_text(json.dumps({"pid": os.getpid(), "to": args.to_version}), encoding="utf-8")
    try:
        return apply(args)
    except Exception as exc:
        # Nothing was moved yet (validation / waiting failed): the old files are untouched.
        log.exception("Update aborted before changing files")
        if health_version(args.port) is None:
            start_app(Path(args.root), args.pythonw, json.loads(args.start_args))
        write_result(
            Path(args.result),
            status="failed",
            **{"from": args.from_version, "to": args.to_version},
            message=str(exc) if isinstance(exc, Failed) else "Оновлення скасовано",
        )
        return 1
    finally:
        with contextlib.suppress(OSError):
            marker.unlink()


if __name__ == "__main__":
    sys.exit(main())
