"""Command-line entry point: `python -m media_remote`."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from . import __version__
from .config import Settings, config_dir, new_token

log = logging.getLogger("media_remote")


def _request(url: str, token: str | None = None, method: str = "GET", timeout: float = 1.0) -> dict | None:
    req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read() or b"{}")
    except (urllib.error.URLError, OSError, ValueError):
        return None


def _redirect_output_to_log() -> None:
    path = config_dir() / "media-remote.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "w" if path.exists() and path.stat().st_size > 1_000_000 else "a"
    stream = open(path, mode, encoding="utf-8", buffering=1)  # noqa: SIM115 - lives for the process
    sys.stdout = sys.stderr = stream


def _print_banner(urls: list[str], pin: str, setup_url: str, qr_data: str) -> None:
    print(f"\n  Media Remote {__version__} is running.\n")
    print(f"  Phone address : {urls[0]}")
    for extra in urls[1:]:
        print(f"                  {extra}")
    print(f"  Pairing PIN   : {pin}")
    print(f"  QR code page  : {setup_url}  (opened in your browser)\n")
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(qr_data)
        qr.print_ascii(invert=True)
    except Exception:  # console without Unicode support: the setup page has the QR code
        pass
    print("\n  Close this window or press Ctrl+C to stop.\n", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="media_remote", description="Phone remote control for a Windows media PC.")
    parser.add_argument("--port", type=int, help="port to listen on (default from config, 8765)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the QR code page on start")
    parser.add_argument("--background", action="store_true", help="run silently, logging to a file")
    parser.add_argument("--dummy", action="store_true", help="log commands instead of controlling the PC")
    parser.add_argument("--reset-token", action="store_true", help="unpair all phones (new access token)")
    parser.add_argument("--enable-autostart", action="store_true", help="start with Windows (current user)")
    parser.add_argument("--disable-autostart", action="store_true", help="do not start with Windows")
    parser.add_argument("--stop", action="store_true", help="stop a running instance")
    args = parser.parse_args(argv)

    if args.background:
        _redirect_output_to_log()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    settings = Settings.load()
    if args.port:
        settings.port = args.port
    local = f"http://127.0.0.1:{settings.port}"

    if args.reset_token:
        settings.token = new_token()
        settings.save()
        print("Access token reset. All phones must pair again (scan the new QR code).")
        return 0
    if args.enable_autostart or args.disable_autostart:
        from .autostart import set_autostart

        print(set_autostart(args.enable_autostart))
        return 0
    if args.stop:
        ok = _request(f"{local}/api/shutdown", settings.token, "POST", timeout=3)
        print("Stopped." if ok else "Media Remote is not running.")
        return 0
    if _request(f"{local}/api/health"):
        print(f"Media Remote is already running. Setup page: {local}/setup")
        if not (args.background or args.no_browser):
            webbrowser.open(f"{local}/setup")
        return 0

    import uvicorn

    from .app import create_app
    from .controllers import create_controller
    from .netinfo import lan_ips
    from .security import NetworkPolicy, PairingManager
    from .setup_page import pairing_url
    from .updater import UpdateManager, detect_layout

    layout, blocked = detect_layout()
    updater = UpdateManager(
        layout=layout,
        blocked_reason=blocked,
        port=settings.port,
        # The updater restarts the app windowless, keeping the options it was started with.
        restart_args=[
            "--background",
            *(["--port", str(args.port)] if args.port else []),
            *(["--dummy"] if args.dummy else []),
        ],
        result_path=config_dir() / "update-result.json",
    )
    pairing = PairingManager()
    app = create_app(settings, create_controller(args.dummy), pairing, updater=updater)
    config = uvicorn.Config(
        app,
        host=settings.bind,
        port=settings.port,
        log_level="warning",
        access_log=False,
        timeout_graceful_shutdown=5,
        ws_max_size=64 * 1024,
        log_config=None if args.background else uvicorn.config.LOGGING_CONFIG,
    )
    server = uvicorn.Server(config)
    app.state.server = server

    ips = lan_ips()
    if not NetworkPolicy(settings.allowed_networks).allows(ips[0]):
        log.warning(
            "This PC's address %s is outside the allowed networks, so phones on this network will be "
            'refused. Add its range (e.g. "%s/24") to allowed_networks in %s',
            ips[0],
            ips[0],
            config_dir() / "config.json",
        )
    if not args.background:
        _print_banner(
            [f"http://{ip}:{settings.port}" for ip in ips],
            pairing.pin,
            f"{local}/setup",
            pairing_url(ips[0], settings.port, settings.token),
        )

        def open_setup_when_ready() -> None:
            for _ in range(100):
                if server.started:
                    if not args.no_browser:
                        webbrowser.open(f"{local}/setup")
                    return
                time.sleep(0.1)

        threading.Thread(target=open_setup_when_ready, daemon=True).start()
    else:
        log.info("Started in background on port %s (%s)", settings.port, ", ".join(ips))

    server.run()
    return 0 if server.started else 1


if __name__ == "__main__":
    sys.exit(main())
