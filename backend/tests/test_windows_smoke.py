"""Runs only on Windows (CI windows-latest): exercises the real ctypes / COM code paths."""

import ctypes
import sys
import threading

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


def test_windows_controller_initialises_and_reads_volume():
    from media_remote.controllers.base import VolumeState
    from media_remote.controllers.windows import INPUT, WindowsController

    assert ctypes.sizeof(INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
    controller = WindowsController()
    result = {}

    def worker():
        controller.thread_init()
        result["volume"] = controller.get_volume()  # CI runners may have no audio device: must not raise
        controller.thread_close()  # releases COM objects on this thread; leaking them crashed the process later

    t = threading.Thread(target=worker)
    t.start()
    t.join(30)
    assert isinstance(result["volume"], VolumeState)


def test_layout_detection_refuses_non_install():
    from media_remote.updater import detect_layout

    layout, reason = detect_layout()
    assert layout is None and reason


def test_helper_sees_own_process_alive():
    import os

    from media_remote.apply_update import pid_alive

    assert pid_alive(os.getpid())
    assert not pid_alive(2**31 - 7)
