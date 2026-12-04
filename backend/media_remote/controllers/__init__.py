"""Platform controllers that turn remote commands into local input."""

from __future__ import annotations

import logging
import sys

from .base import Controller, VolumeState
from .dummy import DummyController

log = logging.getLogger(__name__)

__all__ = ["Controller", "DummyController", "VolumeState", "create_controller"]


def create_controller(force_dummy: bool = False) -> Controller:
    if force_dummy or sys.platform != "win32":
        if not force_dummy:
            log.warning("Not running on Windows: using a dummy controller (commands are only logged).")
        return DummyController(log_actions=True)
    from .windows import WindowsController

    return WindowsController()
