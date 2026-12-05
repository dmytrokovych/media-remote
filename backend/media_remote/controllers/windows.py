"""Windows controller: SendInput for keyboard/mouse, Core Audio for volume, ShellExecute for URLs.

The INPUT structures and builder functions are plain ctypes and are importable on any
platform, so they can be unit-tested; only WindowsController touches Windows DLLs.
"""

from __future__ import annotations

import ctypes
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

from .base import Controller, MediaKey, MouseButton, VolumeState
from .keys import EXTENDED_VKS, MEDIA_KEYS, MODIFIER_KEYS, NAMED_KEYS, key_to_vk

log = logging.getLogger(__name__)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
BUTTON_FLAGS: dict[str, tuple[int, int]] = {
    "left": (0x0002, 0x0004),
    "right": (0x0008, 0x0010),
    "middle": (0x0020, 0x0040),
}

# Fixed-width types so the layout matches Windows on every host (LONG is 64-bit on Linux).
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_uint16),
        ("wScan", ctypes.c_uint16),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_uint32), ("wParamL", ctypes.c_uint16), ("wParamH", ctypes.c_uint16)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", ctypes.c_uint32), ("u", _INPUTUNION)]


ScanFn = Callable[[int], int]


def _no_scan(_vk: int) -> int:
    return 0


def key_input(vk: int, up: bool, scan: ScanFn = _no_scan) -> INPUT:
    flags = KEYEVENTF_KEYUP if up else 0
    if vk in EXTENDED_VKS:
        flags |= KEYEVENTF_EXTENDEDKEY
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.ki = KEYBDINPUT(wVk=vk, wScan=scan(vk) & 0xFFFF, dwFlags=flags)
    return inp


def unicode_input(code_unit: int, up: bool) -> INPUT:
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.ki = KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0))
    return inp


def mouse_input(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> INPUT:
    inp = INPUT(type=INPUT_MOUSE)
    inp.mi = MOUSEINPUT(dx=dx, dy=dy, mouseData=data & 0xFFFFFFFF, dwFlags=flags)
    return inp


def build_key_press(vk: int, modifier_vks: list[int] | tuple[int, ...] = (), scan: ScanFn = _no_scan) -> list[INPUT]:
    inputs = [key_input(m, False, scan) for m in modifier_vks]
    inputs += [key_input(vk, False, scan), key_input(vk, True, scan)]
    inputs += [key_input(m, True, scan) for m in reversed(modifier_vks)]
    return inputs


def build_text(text: str, scan: ScanFn = _no_scan) -> list[INPUT]:
    inputs: list[INPUT] = []
    for ch in text:
        if ch == "\r":
            continue
        if ch == "\n":
            inputs += build_key_press(NAMED_KEYS["enter"], scan=scan)
            continue
        if ch == "\t":
            inputs += build_key_press(NAMED_KEYS["tab"], scan=scan)
            continue
        data = ch.encode("utf-16-le")
        units = [int.from_bytes(data[i : i + 2], "little") for i in range(0, len(data), 2)]
        inputs += [unicode_input(u, False) for u in units]
        inputs += [unicode_input(u, True) for u in units]
    return inputs


def build_click(button: str, double: bool = False) -> list[INPUT]:
    down, up = BUTTON_FLAGS[button]
    once = [mouse_input(down), mouse_input(up)]
    return once * 2 if double else once


def build_scroll(dx: int, dy: int) -> list[INPUT]:
    inputs = []
    if dy:
        # Windows: positive wheel = scroll up; our protocol: positive dy = content moves down.
        inputs.append(mouse_input(MOUSEEVENTF_WHEEL, data=-dy))
    if dx:
        inputs.append(mouse_input(MOUSEEVENTF_HWHEEL, data=dx))
    return inputs


class WindowsController(Controller):
    name = "windows"
    ENDPOINT_TTL = 5.0  # re-resolve the default audio device periodically (e.g. HDMI switch)

    def __init__(self) -> None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
        user32.SendInput.argtypes = (ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int)
        user32.SendInput.restype = ctypes.c_uint
        user32.MapVirtualKeyW.argtypes = (ctypes.c_uint, ctypes.c_uint)
        user32.MapVirtualKeyW.restype = ctypes.c_uint
        self._user32 = user32
        self._endpoint = None
        self._endpoint_time = 0.0
        self._audio_error_logged = False

    def thread_init(self) -> None:
        try:
            import comtypes

            comtypes.CoInitialize()
        except Exception:  # pragma: no cover - depends on the host
            log.exception("COM initialisation failed; volume control will fall back to media keys")

    def thread_close(self) -> None:
        # COM objects must be released on the thread (apartment) that created them, before it uninitialises;
        # releasing them later from another thread or at interpreter exit crashes the process.
        self._endpoint = None
        try:
            import comtypes

            comtypes.CoUninitialize()
        except Exception:  # pragma: no cover - depends on the host
            log.debug("CoUninitialize failed", exc_info=True)

    # -- input ---------------------------------------------------------------
    def _scan(self, vk: int) -> int:
        return self._user32.MapVirtualKeyW(vk, 0)

    def _send(self, inputs: list[INPUT]) -> None:
        if not inputs:
            return
        array = (INPUT * len(inputs))(*inputs)
        sent = self._user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))
        if sent != len(inputs):
            log.warning(
                "SendInput injected %d/%d events (error %d). Input to elevated windows or the "
                "secure desktop is blocked by Windows.",
                sent,
                len(inputs),
                ctypes.get_last_error(),
            )

    def media_key(self, key: MediaKey) -> None:
        self._send(build_key_press(MEDIA_KEYS[key], scan=self._scan))

    def press_key(self, key: str, modifiers: tuple[str, ...] = (), repeat: int = 1) -> None:
        vk = key_to_vk(key)
        mods = [MODIFIER_KEYS[m] for m in modifiers]
        self._send(build_key_press(vk, mods, self._scan) * max(1, repeat))

    def type_text(self, text: str) -> None:
        self._send(build_text(text, self._scan))

    def mouse_move(self, dx: int, dy: int) -> None:
        self._send([mouse_input(MOUSEEVENTF_MOVE, dx, dy)])

    def mouse_click(self, button: MouseButton, double: bool = False) -> None:
        self._send(build_click(button, double))

    def mouse_button(self, button: MouseButton, down: bool) -> None:
        self._send([mouse_input(BUTTON_FLAGS[button][0 if down else 1])])

    def scroll(self, dx: int, dy: int) -> None:
        self._send(build_scroll(dx, dy))

    # -- volume --------------------------------------------------------------
    def _endpoint_volume(self):
        now = time.monotonic()
        if self._endpoint is None or now - self._endpoint_time > self.ENDPOINT_TTL:
            from comtypes import CLSCTX_ALL, CLSCTX_INPROC_SERVER, CoCreateInstance
            from pycaw.constants import CLSID_MMDeviceEnumerator
            from pycaw.pycaw import IAudioEndpointVolume, IMMDeviceEnumerator

            enumerator = CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, CLSCTX_INPROC_SERVER)
            device = enumerator.GetDefaultAudioEndpoint(0, 1)  # eRender, eMultimedia
            iface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            self._endpoint = iface.QueryInterface(IAudioEndpointVolume)
            self._endpoint_time = now
        return self._endpoint

    def _audio_failed(self, exc: Exception) -> None:
        self._endpoint = None
        if not self._audio_error_logged:
            self._audio_error_logged = True
            # Log text only: a record holding the exception (exc_info or as an argument) keeps its traceback,
            # whose frames keep this thread's COM objects alive; releasing them later from another thread
            # crashes the process.
            log.warning("Core Audio unavailable (%s); volume falls back to media keys", repr(exc))

    def get_volume(self) -> VolumeState:
        try:
            ep = self._endpoint_volume()
            state = VolumeState(round(ep.GetMasterVolumeLevelScalar() * 100), bool(ep.GetMute()))
            self._audio_error_logged = False
            return state
        except Exception as exc:
            self._audio_failed(exc)
            return VolumeState(0, False, supported=False)

    def set_volume(self, level: int) -> None:
        try:
            self._endpoint_volume().SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100.0, None)
        except Exception as exc:
            self._audio_failed(exc)

    def set_mute(self, muted: bool) -> None:
        try:
            self._endpoint_volume().SetMute(int(muted), None)
        except Exception as exc:
            self._audio_failed(exc)
            self.media_key_raw("volume_mute")  # state unknown: best effort toggle

    def volume_step(self, up: bool) -> None:
        self.media_key_raw("volume_up" if up else "volume_down")

    def media_key_raw(self, key: str) -> None:
        self._send(build_key_press(MEDIA_KEYS[key], scan=self._scan))

    # -- browser -------------------------------------------------------------
    def open_url(self, url: str) -> None:
        # The URL has been validated as http(s); ShellExecute hands it to the default browser.
        self._user32.AllowSetForegroundWindow(ctypes.c_uint(0xFFFFFFFF))  # ASFW_ANY
        os.startfile(url)  # type: ignore[attr-defined]

    def open_dashboard(self, page: Path) -> None:
        from ..browser import open_local_page

        open_local_page(page, "remote")
