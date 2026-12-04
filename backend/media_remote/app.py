"""FastAPI application: REST for discrete commands, WebSocket for touchpad/typing/state."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import mimetypes
import socket
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter, ValidationError
from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from . import __version__, dashboard
from . import models as m
from .config import Settings
from .controllers.base import Controller
from .netinfo import lan_ips
from .security import (
    InvalidURL,
    NetworkPolicy,
    PairingLocked,
    PairingManager,
    host_header_allowed,
    is_loopback,
    split_host_header,
    tokens_equal,
)
from .service import SHORTCUTS, Client, RemoteService
from .setup_page import pairing_url, qr_svg, render_setup_page
from .updater import UpdateError, UpdateManager

log = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"

# Windows reads MIME types from the registry, which is often wrong for .js (text/plain);
# browsers then refuse to run the frontend's module script. Pin the types we serve.
for _type, _ext in (
    ("text/javascript", ".js"),
    ("text/css", ".css"),
    ("image/svg+xml", ".svg"),
    ("application/manifest+json", ".webmanifest"),
):
    mimetypes.add_type(_type, _ext)
WS_AUTH_TIMEOUT = 10.0
CLOSE_UNAUTHORIZED = 4401

_ws_adapter: TypeAdapter = TypeAdapter(m.WsMessage)


class GuardMiddleware:
    """Rejects clients outside the allowed networks and foreign Host headers (DNS rebinding);
    adds security / cache headers to HTTP responses."""

    def __init__(self, app: ASGIApp, policy: NetworkPolicy, hostname: str) -> None:
        self.app = app
        self.policy = policy
        self.hostname = hostname

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        client = scope.get("client")
        host = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"host"), None)
        if not (client and self.policy.allows(client[0]) and host_header_allowed(host, self.hostname)):
            log.warning("Rejected %s from %s (Host: %s)", scope["type"], client and client[0], host)
            if scope["type"] == "http":
                await PlainTextResponse("Доступ заборонено", status_code=403)(scope, receive, send)
            else:
                await WebSocketClose(code=1008)(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await self.app(scope, receive, send)
            return

        path: str = scope["path"]
        if path.startswith("/assets/"):
            cache = "public, max-age=31536000, immutable"
        elif path.startswith("/api/dashboard/"):
            cache = "no-store"  # the QR code must never be served from a cache
        else:
            cache = "no-cache"

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers += [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"cache-control", cache.encode()),
                ]
            await send(message)

        await self.app(scope, receive, send_with_headers)


def create_app(
    settings: Settings,
    controller: Controller,
    pairing: PairingManager | None = None,
    hostname: str | None = None,
    poll_interval: float = 1.0,
    updater: UpdateManager | None = None,
) -> FastAPI:
    service = RemoteService(controller)
    pairing = pairing or PairingManager()
    hostname = hostname or socket.gethostname()
    updater = updater or UpdateManager(layout=None, auto_check=False)

    def start_install(version: str) -> None:
        """Runs an install in the background; the app exits for the helper if it succeeds."""

        async def run() -> None:
            try:
                must_exit = await asyncio.to_thread(updater.install, version)
            except UpdateError:
                return  # state/error already broadcast to phones
            if must_exit and app.state.server is not None:
                await asyncio.sleep(0.5)  # let the "installing" state reach the phones
                app.state.server.should_exit = True

        app.state.update_task = asyncio.create_task(run())

    updater.last_activity = lambda: service.last_activity

    async def update_loop() -> None:
        await asyncio.sleep(20)  # let the network come up after sign-in
        while True:
            await asyncio.to_thread(updater.check)
            version = updater.auto_install_version()
            if version:
                log.info("Installing update %s automatically", version)
                start_install(version)
            await asyncio.sleep(updater.next_check_delay())

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        loop = asyncio.get_running_loop()

        def notify() -> None:  # called from worker threads
            payload = {"t": "update", **updater.snapshot()}
            loop.call_soon_threadsafe(lambda: asyncio.ensure_future(service.broadcast(payload)))

        updater.on_change = notify
        tasks = [asyncio.create_task(service.poll_loop(poll_interval))]
        if updater.auto_check:
            tasks.append(asyncio.create_task(update_loop()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            service.close()

    app = FastAPI(title="Media Remote", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(GuardMiddleware, policy=NetworkPolicy(settings.allowed_networks), hostname=hostname)
    app.state.service = service
    app.state.pairing = pairing
    app.state.server = None  # set by __main__ to allow /api/shutdown
    app.state.updater = updater

    def require_token(request: Request) -> None:
        scheme, _, value = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not tokens_equal(value.strip(), settings.token):
            raise HTTPException(401, "Телефон не підключено")
        if request.method == "POST":
            service.touch()

    auth = [Depends(require_token)]

    def _ok(**extra) -> dict:
        return {"ok": True, **extra}

    @app.exception_handler(InvalidURL)
    async def _invalid_url(_request: Request, exc: InvalidURL) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=422)

    # -- public ----------------------------------------------------------------
    @app.get("/api/health")
    async def health() -> dict:
        return _ok(name=hostname, version=__version__)

    @app.post("/api/pair")
    async def pair(req: m.PairRequest) -> dict:
        try:
            if pairing.verify(req.pin):
                log.info("A device paired with the PIN")
                return {"token": settings.token, "name": hostname}
        except PairingLocked as exc:
            raise HTTPException(429, str(exc), headers={"Retry-After": str(exc.retry_after)}) from exc
        raise HTTPException(401, "Неправильний PIN")

    @app.get("/setup", response_class=HTMLResponse)
    async def setup(request: Request) -> str:
        if not (request.client and is_loopback(request.client.host)):
            raise HTTPException(403, "Ця сторінка доступна лише на цьому комп’ютері")
        return render_setup_page(
            lan_ips(),
            settings.port,
            settings.token,
            pairing.pin,
            len(service.clients),
            pairing.disabled,
            dashboard_url=dashboard.page_url() if dashboard.page_path().is_file() else None,
        )

    @app.get("/api/dashboard/qr.svg")
    async def dashboard_qr(request: Request) -> Response:
        """Pairing QR code for the local dashboard (file:// page, loaded as an <img>).

        Served only to this PC itself, like /setup. Web pages of other origins can display the image
        but cannot read its pixels, so the token cannot be extracted by them.
        """
        if not (request.client and is_loopback(request.client.host)):
            raise HTTPException(403, "Доступно лише на цьому комп’ютері")
        svg = qr_svg(pairing_url(lan_ips()[0], settings.port, settings.token), border=0)
        return Response(svg, media_type="image/svg+xml")

    # -- authenticated REST -------------------------------------------------------
    @app.get("/api/state", dependencies=auth)
    async def state() -> dict:
        vol = await service.volume_state()
        return {"name": hostname, "controller": controller.name, **vol.as_dict()}

    @app.post("/api/media/{action}", dependencies=auth)
    async def media(action: m.MediaAction, req: m.MediaRequest | None = None) -> dict:
        await service.media(action, (req or m.MediaRequest()).mode)
        return _ok()

    @app.post("/api/browser/{action}", dependencies=auth)
    async def browser(action: m.BrowserAction) -> dict:
        await service.browser(action)
        return _ok()

    @app.get("/api/volume", dependencies=auth)
    async def get_volume() -> dict:
        return (await service.volume_state()).as_dict()

    @app.post("/api/volume", dependencies=auth)
    async def set_volume(req: m.VolumeRequest) -> dict:
        return (await service.volume(req)).as_dict()

    @app.post("/api/open", dependencies=auth)
    async def open_url(req: m.OpenRequest) -> dict:
        return _ok(url=await service.open_url(req.url))

    @app.post("/api/open/{shortcut}", dependencies=auth)
    async def open_shortcut(shortcut: m.Shortcut) -> dict:
        return _ok(url=await service.open_url(SHORTCUTS[shortcut]))

    @app.post("/api/home", dependencies=auth)
    async def open_home(req: m.HomeRequest | None = None) -> dict:
        page = (req or m.HomeRequest()).page
        try:
            await service.open_dashboard(page)
        except FileNotFoundError as exc:
            raise HTTPException(503, "Домашній екран ще не встановлено на комп’ютері") from exc
        return _ok(page=page)

    @app.post("/api/keyboard/key", dependencies=auth)
    async def key(req: m.KeyFields) -> dict:
        await service.key(req)
        return _ok()

    @app.post("/api/keyboard/text", dependencies=auth)
    async def text(req: m.TextFields) -> dict:
        await service.text(req.text)
        return _ok()

    @app.post("/api/mouse/click", dependencies=auth)
    async def click(req: m.ClickRequest) -> dict:
        await service.click(req.button, req.double)
        return _ok()

    # -- updates (the phone can only check, or approve the version it was shown) -----------
    @app.get("/api/update", dependencies=auth)
    async def update_status() -> dict:
        return updater.snapshot()

    @app.post("/api/update/check", dependencies=auth)
    async def update_check() -> dict:
        return await asyncio.to_thread(updater.check, True)

    @app.post("/api/update/install", status_code=202, dependencies=auth)
    async def update_install(req: m.UpdateInstallRequest) -> dict:
        try:
            updater.validate_install(req.version)
        except UpdateError as exc:
            raise HTTPException(409, str(exc)) from exc

        start_install(req.version)
        return _ok()

    @app.post("/api/shutdown", dependencies=auth)
    async def shutdown(request: Request) -> dict:
        if not (request.client and is_loopback(request.client.host)):
            raise HTTPException(403, "Доступно лише на цьому комп’ютері")
        if app.state.server is not None:
            app.state.server.should_exit = True
        return _ok()

    # -- WebSocket ----------------------------------------------------------------
    @app.websocket("/ws")
    async def websocket(ws: WebSocket) -> None:
        origin = ws.headers.get("origin")
        if origin and split_host_header(origin.split("://", 1)[-1]) != split_host_header(ws.headers.get("host", "")):
            await ws.close(code=1008)
            return
        await ws.accept()
        try:
            first = m.WsAuth.model_validate_json(await asyncio.wait_for(ws.receive_text(), WS_AUTH_TIMEOUT))
            authed = tokens_equal(first.token, settings.token)
        except (TimeoutError, ValueError):  # ValidationError is a ValueError
            authed = False
        except WebSocketDisconnect:
            return
        if not authed:
            await ws.close(code=CLOSE_UNAUTHORIZED, reason="unauthorized")
            return

        client = Client(ws)
        service.clients.add(client)
        try:
            vol = await service.volume_state()
            await client.send(
                {
                    "t": "hello",
                    "name": hostname,
                    "controller": controller.name,
                    "version": __version__,
                    "update": updater.snapshot(),
                    **vol.as_dict(),
                }
            )
            while True:
                raw = await ws.receive_text()
                try:
                    msg = _ws_adapter.validate_json(raw)
                except ValidationError:
                    await client.send({"t": "error", "message": "Некоректна команда"})
                    continue
                try:
                    await service.handle_ws(msg, client)
                except Exception:
                    log.exception("Command failed")
                    await client.send({"t": "error", "message": "Не вдалося виконати команду"})
        except WebSocketDisconnect:
            pass
        finally:
            service.clients.discard(client)

    # -- frontend -----------------------------------------------------------------
    if (STATIC_DIR / "index.html").exists():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    else:

        @app.get("/", response_class=PlainTextResponse)
        async def no_frontend() -> str:
            return "Інтерфейс пульта не зібрано. Виконайте npm run build у теці frontend."

    return app
