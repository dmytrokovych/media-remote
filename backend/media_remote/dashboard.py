"""Installs the standalone desktop dashboard («Домашній екран») to a stable folder.

The built dashboard ships inside the package (media_remote/home). Chrome opens a copy in the user's
profile, %APPDATA%\\MediaRemote\\home\\index.html, which keeps the same path across updates and works
while this server is stopped, restarting or being updated.

The copy is updated so that an open dashboard never sees a half-written state:
1. new assets are written first (content-hashed names, so existing files are never modified),
2. each HTML page is then replaced atomically (os.replace),
3. assets used by neither the new nor the previous version are deleted.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path

from .config import config_dir

log = logging.getLogger(__name__)

SOURCE_DIR = Path(__file__).parent / "home"
MANIFEST = "manifest.json"
PAGES = {"home": "index.html", "music": "music.html", "ambience": "ambience.html"}
LOCAL_CONFIG = "local-config.js"


def dashboard_dir() -> Path:
    return config_dir() / "home"


def page_path(page: str = "home", dest: Path | None = None) -> Path:
    return (dest or dashboard_dir()) / PAGES[page]


def page_url(page: str = "home", dest: Path | None = None) -> str:
    return page_path(page, dest).resolve().as_uri()


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _read_manifest(dest: Path) -> list[str]:
    try:
        data = json.loads((dest / MANIFEST).read_text(encoding="utf-8"))
        assets = data.get("assets", [])
        return [a for a in assets if isinstance(a, str)]
    except (OSError, ValueError, AttributeError):
        return []


def install_dashboard(port: int, source: Path = SOURCE_DIR, dest: Path | None = None) -> Path | None:
    """Copies the dashboard to its stable folder. Returns the index page, or None if not built."""
    dest = dest or dashboard_dir()
    if not (source / "index.html").is_file():
        log.info("Dashboard not built (%s missing); skipping install", source / "index.html")
        return None
    assets_dir = dest / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    new_assets = sorted(p.name for p in (source / "assets").iterdir() if p.is_file())
    for name in new_assets:
        target = assets_dir / name
        src = source / "assets" / name
        if not target.is_file() or target.stat().st_size != src.stat().st_size:
            _write_atomic(target, src.read_bytes())

    _write_atomic(dest / LOCAL_CONFIG, f'window.MEDIA_REMOTE_LOCAL = {{"port": {int(port)}}};\n'.encode())
    for filename in PAGES.values():
        _write_atomic(dest / filename, (source / filename).read_bytes())

    keep = set(new_assets) | set(_read_manifest(dest))
    for stale in assets_dir.iterdir():
        if stale.name not in keep:
            try:
                if stale.is_dir():
                    shutil.rmtree(stale)
                else:
                    stale.unlink()
            except OSError:
                log.debug("Could not remove %s", stale)
    _write_atomic(dest / MANIFEST, json.dumps({"assets": new_assets}).encode())
    return dest / PAGES["home"]


def safe_install_dashboard(port: int) -> Path | None:
    """install_dashboard that never raises: the remote must start even if this fails."""
    try:
        return install_dashboard(port)
    except Exception:
        log.exception("Installing the dashboard failed")
        existing = page_path()
        return existing if existing.is_file() else None
