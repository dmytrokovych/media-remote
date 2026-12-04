"""Whitelisted keys and their Windows virtual-key codes."""

from __future__ import annotations

NAMED_KEYS: dict[str, int] = {
    "enter": 0x0D,
    "backspace": 0x08,
    "tab": 0x09,
    "escape": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "delete": 0x2E,
    "f5": 0x74,
    "f11": 0x7A,
}

MODIFIER_KEYS: dict[str, int] = {"shift": 0x10, "ctrl": 0x11, "alt": 0x12}

MEDIA_KEYS: dict[str, int] = {
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "next": 0xB0,
    "previous": 0xB1,
    "stop": 0xB2,
    "play_pause": 0xB3,
}

# Keys that need KEYEVENTF_EXTENDEDKEY so they are not confused with the numpad.
EXTENDED_VKS = frozenset([0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2E, *MEDIA_KEYS.values()])


def is_valid_key(key: str) -> bool:
    return key in NAMED_KEYS or (len(key) == 1 and key.isascii() and key.isalnum() and key == key.lower())


def key_to_vk(key: str) -> int:
    if key in NAMED_KEYS:
        return NAMED_KEYS[key]
    if is_valid_key(key):
        return ord(key.upper())  # VK codes for A-Z / 0-9 equal their uppercase ASCII codes
    raise ValueError(f"Key not allowed: {key!r}")
