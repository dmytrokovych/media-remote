"""Persistent settings stored as a small JSON file in the user's profile."""

from __future__ import annotations

import json
import os
import secrets
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "MediaRemote"
DEFAULT_PORT = 8765


def config_dir() -> Path:
    override = os.environ.get("MEDIA_REMOTE_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "media-remote"


def new_token() -> str:
    return secrets.token_urlsafe(24)


@dataclass
class Settings:
    token: str = field(default_factory=new_token)
    port: int = DEFAULT_PORT
    bind: str = "0.0.0.0"
    # CIDR ranges allowed to connect. Empty = loopback + private (RFC 1918 / ULA / link-local).
    allowed_networks: list[str] = field(default_factory=list)
    # Install stable releases automatically (when the remote has been idle for a while).
    auto_update: bool = True
    # After Windows sign-in, Media Remote opens «Домашній екран» in Chrome. Set to false if Chrome itself
    # is set up to open the dashboard on start-up and you prefer Chrome to do it.
    open_dashboard_at_logon: bool = True

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:
        path = path or config_dir() / "config.json"
        data: dict = {}
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        settings = cls(**known)
        if not isinstance(settings.token, str) or len(settings.token) < 16:
            settings.token = new_token()
        if known != asdict(settings):
            settings.save(path)
        return settings

    def save(self, path: Path | None = None) -> None:
        path = path or config_dir() / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(tmp, path)
