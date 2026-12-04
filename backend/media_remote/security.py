"""Network restriction, Host-header checks, URL validation and PIN pairing."""

from __future__ import annotations

import hmac
import ipaddress
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

DEFAULT_NETWORKS = (
    "127.0.0.0/8",
    "::1/128",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "169.254.0.0/16",
    "fc00::/7",
    "fe80::/10",
)

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


def _parse_ip(value: str | None) -> IPAddress | None:
    if not value:
        return None
    try:
        ip = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


class NetworkPolicy:
    """Decides whether a client IP may talk to the server at all."""

    def __init__(self, networks: list[str] | tuple[str, ...] | None = None) -> None:
        nets = list(networks) if networks else list(DEFAULT_NETWORKS)
        # Loopback is always allowed so the local setup page keeps working.
        nets += ["127.0.0.0/8", "::1/128"]
        self.networks: list[IPNetwork] = [ipaddress.ip_network(n, strict=False) for n in nets]

    def allows(self, client_ip: str | None) -> bool:
        ip = _parse_ip(client_ip)
        if ip is None:
            return False
        return any(ip.version == net.version and ip in net for net in self.networks)


def is_loopback(client_ip: str | None) -> bool:
    ip = _parse_ip(client_ip)
    return bool(ip and ip.is_loopback)


def split_host_header(host_header: str) -> str:
    """Return the host part of a Host header (without port / IPv6 brackets)."""
    host = host_header.strip().lower()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    if host.count(":") == 1:
        host = host.split(":", 1)[0]
    return host


def host_header_allowed(host_header: str | None, hostname: str) -> bool:
    """Blocks DNS-rebinding: only IP literals, localhost and this machine's name."""
    if not host_header:
        return False
    host = split_host_header(host_header)
    if _parse_ip(host) is not None:
        return True
    name = hostname.lower()
    return host in {"localhost", name, f"{name}.local", f"{name}.lan", f"{name}.home"}


def tokens_equal(given: str | None, expected: str) -> bool:
    if not given:
        return False
    return hmac.compare_digest(given.encode(), expected.encode())


# --- URL validation -----------------------------------------------------------

MAX_URL_LENGTH = 2048
_FORBIDDEN_CHARS = re.compile(r"[\x00-\x20\x7f\"<>\\^`{|}]")


class InvalidURL(ValueError):
    pass


def validate_url(raw: str) -> str:
    """Accept only well-formed absolute http(s) URLs. Returns the normalised URL."""
    url = (raw or "").strip()
    if not url:
        raise InvalidURL("Адреса порожня")
    if len(url) > MAX_URL_LENGTH:
        raise InvalidURL("Адреса задовга")
    if _FORBIDDEN_CHARS.search(url):
        raise InvalidURL("Адреса містить недопустимі символи")
    try:
        parts = urlsplit(url)
        port = parts.port  # raises ValueError for a malformed port
    except ValueError as exc:
        raise InvalidURL("Некоректна адреса") from exc
    if parts.scheme.lower() not in {"http", "https"}:
        raise InvalidURL("Дозволено лише адреси http і https")
    if not parts.hostname:
        raise InvalidURL("В адресі немає сайту")
    if parts.username is not None or parts.password is not None:
        raise InvalidURL("Адреси з логіном і паролем не дозволені")
    if port == 0:
        raise InvalidURL("Некоректна адреса")
    return parts._replace(scheme=parts.scheme.lower()).geturl()


# --- PIN pairing --------------------------------------------------------------


class PairingLocked(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Забагато спроб. Спробуйте через {retry_after} с")
        self.retry_after = retry_after


class PairingManager:
    """Short PIN shown on the PC that can be exchanged for the access token.

    After MAX_FAILURES wrong guesses pairing is locked for LOCK_SECONDS; after
    DISABLE_AFTER total failures PIN pairing is disabled until restart (QR still works).
    """

    MAX_FAILURES = 5
    LOCK_SECONDS = 60
    DISABLE_AFTER = 25

    def __init__(self, pin: str | None = None, clock=time.monotonic) -> None:
        self.pin = pin or f"{secrets.randbelow(10**6):06d}"
        self._clock = clock
        self._failures = 0
        self._total_failures = 0
        self._locked_until = 0.0
        self._lock = threading.Lock()

    @property
    def disabled(self) -> bool:
        return self._total_failures >= self.DISABLE_AFTER

    def verify(self, pin: str) -> bool:
        with self._lock:
            now = self._clock()
            if self.disabled:
                raise PairingLocked(retry_after=24 * 3600)
            if now < self._locked_until:
                raise PairingLocked(retry_after=int(self._locked_until - now) + 1)
            if hmac.compare_digest(pin.strip().encode(), self.pin.encode()):
                self._failures = 0
                return True
            self._failures += 1
            self._total_failures += 1
            if self._failures >= self.MAX_FAILURES:
                self._failures = 0
                self._locked_until = now + self.LOCK_SECONDS
            return False
