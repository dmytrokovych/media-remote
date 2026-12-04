"""Controller interface shared by the Windows and dummy implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MediaKey = Literal["play_pause", "next", "previous", "stop"]
MouseButton = Literal["left", "right", "middle"]


@dataclass(frozen=True)
class VolumeState:
    level: int  # 0..100
    muted: bool
    supported: bool = True

    def as_dict(self) -> dict:
        return {"volume": self.level, "muted": self.muted, "supported": self.supported}


class Controller(ABC):
    """All methods are called from a single dedicated worker thread."""

    name = "base"

    def thread_init(self) -> None:  # noqa: B027 - optional hook
        """Called once in the worker thread before any other method."""

    def thread_close(self) -> None:  # noqa: B027 - optional hook
        """Called last in the worker thread, to release per-thread resources."""

    @abstractmethod
    def media_key(self, key: MediaKey) -> None: ...

    @abstractmethod
    def press_key(self, key: str, modifiers: tuple[str, ...] = (), repeat: int = 1) -> None: ...

    @abstractmethod
    def type_text(self, text: str) -> None: ...

    @abstractmethod
    def mouse_move(self, dx: int, dy: int) -> None: ...

    @abstractmethod
    def mouse_click(self, button: MouseButton, double: bool = False) -> None: ...

    @abstractmethod
    def mouse_button(self, button: MouseButton, down: bool) -> None: ...

    @abstractmethod
    def scroll(self, dx: int, dy: int) -> None:
        """dx/dy in wheel units (120 = one notch); positive dy scrolls content down."""

    @abstractmethod
    def get_volume(self) -> VolumeState: ...

    @abstractmethod
    def set_volume(self, level: int) -> None: ...

    @abstractmethod
    def set_mute(self, muted: bool) -> None: ...

    @abstractmethod
    def volume_step(self, up: bool) -> None:
        """Nudge the volume; used when absolute control is unavailable."""

    @abstractmethod
    def open_url(self, url: str) -> None: ...

    @abstractmethod
    def open_dashboard(self, page: Path) -> None:
        """Shows one of the local dashboard's fixed pages in the browser."""
