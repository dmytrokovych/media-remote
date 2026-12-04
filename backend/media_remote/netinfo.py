"""Discover this PC's LAN addresses for the connection QR code."""

from __future__ import annotations

import contextlib
import ipaddress
import socket


def _primary_ip() -> str | None:
    # UDP "connect" sends no packets; it just asks the OS which interface has the default route.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.254.254.254", 1))
            return s.getsockname()[0]
        except OSError:
            return None


def lan_ips() -> list[str]:
    candidates: list[str] = []
    primary = _primary_ip()
    if primary:
        candidates.append(primary)
    with contextlib.suppress(OSError):
        candidates += socket.gethostbyname_ex(socket.gethostname())[2]
    result: list[str] = []
    for ip in candidates:
        addr = ipaddress.ip_address(ip)
        if addr.is_loopback or addr.is_link_local or not addr.is_private or ip in result:
            continue
        result.append(ip)
    return result or ["127.0.0.1"]
