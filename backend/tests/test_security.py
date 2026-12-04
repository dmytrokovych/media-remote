import pytest

from media_remote.security import (
    InvalidURL,
    NetworkPolicy,
    PairingLocked,
    PairingManager,
    host_header_allowed,
    validate_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42",
        "http://example.com",
        "HTTPS://Example.com/path#frag",
        "https://192.168.1.10:8080/a?b=c",
        "https://xn--nxasmq6b.example/%20encoded",
    ],
)
def test_valid_urls(url):
    assert validate_url(url).lower().startswith(("http://", "https://"))


@pytest.mark.parametrize(
    "url",
    [
        "",
        "javascript:alert(1)",
        "file:///C:/Windows/System32/cmd.exe",
        "ms-settings:privacy",
        "ftp://example.com",
        "https://",
        "https://exa mple.com",
        "https://example.com/\nnext",
        'https://example.com/"&calc',
        "https://user:pass@example.com",
        "https://example.com:99999/",
        "//example.com",
        "example.com",
        "https://example.com/" + "a" * 3000,
    ],
)
def test_invalid_urls(url):
    with pytest.raises(InvalidURL):
        validate_url(url)


def test_scheme_is_normalised():
    assert validate_url("HTTPS://example.com/X") == "https://example.com/X"


@pytest.mark.parametrize(
    ("ip", "allowed"),
    [
        ("127.0.0.1", True),
        ("::1", True),
        ("192.168.0.42", True),
        ("10.1.2.3", True),
        ("172.20.0.5", True),
        ("::ffff:192.168.1.5", True),
        ("fe80::1%12", True),
        ("8.8.8.8", False),
        ("172.32.0.1", False),
        ("100.64.0.1", False),
        ("2001:4860:4860::8888", False),
        ("testclient", False),
        (None, False),
    ],
)
def test_default_network_policy(ip, allowed):
    assert NetworkPolicy().allows(ip) is allowed


def test_custom_network_policy_keeps_loopback():
    policy = NetworkPolicy(["192.168.1.0/24"])
    assert policy.allows("192.168.1.9")
    assert not policy.allows("192.168.2.9")
    assert policy.allows("127.0.0.1")


@pytest.mark.parametrize(
    ("host", "allowed"),
    [
        ("192.168.1.5:8765", True),
        ("[::1]:8765", True),
        ("localhost:8765", True),
        ("MEDIA-PC:8765", True),
        ("media-pc.local", True),
        ("evil.example.com:8765", False),
        ("", False),
        (None, False),
    ],
)
def test_host_header(host, allowed):
    assert host_header_allowed(host, "media-pc") is allowed


def test_pairing_lockout_and_disable():
    now = [0.0]
    pm = PairingManager(pin="111111", clock=lambda: now[0])
    for _ in range(PairingManager.MAX_FAILURES):
        assert pm.verify("000000") is False
    with pytest.raises(PairingLocked):
        pm.verify("111111")  # even the right PIN is refused while locked
    now[0] += PairingManager.LOCK_SECONDS + 1
    assert pm.verify("111111") is True
    for _ in range(PairingManager.DISABLE_AFTER):
        try:
            pm.verify("000000")
        except PairingLocked:
            now[0] += PairingManager.LOCK_SECONDS + 1
    assert pm.disabled
    with pytest.raises(PairingLocked):
        pm.verify("111111")


def test_random_pin_format():
    assert PairingManager().pin.isdigit() and len(PairingManager().pin) == 6
