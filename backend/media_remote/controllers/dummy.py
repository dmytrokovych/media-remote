"""In-memory controller: records actions. Used by tests and on non-Windows hosts."""

from __future__ import annotations

import logging
from pathlib import Path

from .base import Controller, MediaKey, MouseButton, VolumeState

log = logging.getLogger(__name__)


class DummyController(Controller):
    name = "dummy"

    def __init__(self, log_actions: bool = False) -> None:
        self.actions: list[tuple] = []
        self.level = 50
        self.muted = False
        self._log = log_actions

    def _record(self, *action) -> None:
        self.actions.append(action)
        if self._log:
            log.info("action: %s", action)

    def media_key(self, key: MediaKey) -> None:
        self._record("media", key)

    def press_key(self, key: str, modifiers: tuple[str, ...] = (), repeat: int = 1) -> None:
        self._record("key", key, tuple(modifiers), repeat)

    def type_text(self, text: str) -> None:
        self._record("text", text)

    def mouse_move(self, dx: int, dy: int) -> None:
        self._record("move", dx, dy)

    def mouse_click(self, button: MouseButton, double: bool = False) -> None:
        self._record("click", button, double)

    def mouse_button(self, button: MouseButton, down: bool) -> None:
        self._record("button", button, down)

    def scroll(self, dx: int, dy: int) -> None:
        self._record("scroll", dx, dy)

    def get_volume(self) -> VolumeState:
        return VolumeState(self.level, self.muted)

    def set_volume(self, level: int) -> None:
        self.level = level
        self._record("volume", level)

    def set_mute(self, muted: bool) -> None:
        self.muted = muted
        self._record("mute", muted)

    def volume_step(self, up: bool) -> None:
        self.level = max(0, min(100, self.level + (2 if up else -2)))
        self._record("volume_step", up)

    def open_url(self, url: str) -> None:
        self._record("open", url)

    def open_dashboard(self, page: Path) -> None:
        self._record("dashboard", page.name)
