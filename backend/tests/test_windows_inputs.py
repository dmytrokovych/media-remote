"""The Windows INPUT builders are pure ctypes, so their layout and contents are testable anywhere."""

import ctypes

from media_remote.controllers import windows as w
from media_remote.controllers.keys import MEDIA_KEYS, NAMED_KEYS, is_valid_key, key_to_vk


def test_input_struct_matches_windows_layout():
    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(w.INPUT) == expected


def test_key_press_with_modifiers_is_balanced():
    inputs = w.build_key_press(key_to_vk("w"), [0x11])
    seq = [(i.ki.wVk, bool(i.ki.dwFlags & w.KEYEVENTF_KEYUP)) for i in inputs]
    assert seq == [(0x11, False), (0x57, False), (0x57, True), (0x11, True)]


def test_extended_flag_for_arrows_and_media():
    assert w.key_input(NAMED_KEYS["left"], False).ki.dwFlags & w.KEYEVENTF_EXTENDEDKEY
    assert w.key_input(MEDIA_KEYS["play_pause"], False).ki.dwFlags & w.KEYEVENTF_EXTENDEDKEY
    assert not w.key_input(NAMED_KEYS["enter"], False).ki.dwFlags & w.KEYEVENTF_EXTENDEDKEY


def test_text_uses_unicode_and_surrogate_pairs():
    inputs = w.build_text("aé😀")
    downs = [i.ki.wScan for i in inputs if not i.ki.dwFlags & w.KEYEVENTF_KEYUP]
    assert downs == [ord("a"), ord("é"), 0xD83D, 0xDE00]
    assert all(i.ki.dwFlags & w.KEYEVENTF_UNICODE for i in inputs)


def test_text_newline_becomes_enter():
    inputs = w.build_text("a\r\n")
    assert [i.ki.wVk for i in inputs][-2:] == [NAMED_KEYS["enter"]] * 2


def test_scroll_direction_and_click():
    (vert,) = w.build_scroll(0, 120)  # content down -> negative wheel on Windows
    assert vert.mi.dwFlags == w.MOUSEEVENTF_WHEEL
    assert ctypes.c_int32(vert.mi.mouseData).value == -120
    assert len(w.build_scroll(30, -60)) == 2
    assert len(w.build_click("right", double=True)) == 4


def test_key_whitelist():
    assert is_valid_key("enter") and is_valid_key("f") and is_valid_key("5")
    for bad in ["win", "lwin", "F", "ctrl", "f4", "é", "", "ab"]:
        assert not is_valid_key(bad)
