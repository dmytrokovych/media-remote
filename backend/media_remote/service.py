"""Command dispatch: runs controller calls on one worker thread and pushes state to clients."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi import WebSocket

from . import models as m
from .controllers.base import Controller, VolumeState
from .security import validate_url

log = logging.getLogger(__name__)

# Same destinations as the services on «Домашній екран» (dashboard/content/home.json; a test keeps them equal).
SHORTCUTS = {
    "youtube": "https://www.youtube.com/",
    "netflix": "https://www.netflix.com/browse",
    "hbomax": "https://play.hbomax.com/",
    "kyivstar": "https://tv.kyivstar.ua/",
}

# Keyboard fallbacks understood by YouTube, Netflix and most HTML5 players.
MEDIA_KEYBOARD = {
    "seek_forward": ("right", ()),
    "seek_backward": ("left", ()),
    "fullscreen": ("f", ()),
}
BROWSER_KEYS = {
    "back": ("left", ("alt",)),
    "forward": ("right", ("alt",)),
    "refresh": ("f5", ()),
    "close_tab": ("w", ("ctrl",)),
    "prev_tab": ("tab", ("ctrl", "shift")),
    "next_tab": ("tab", ("ctrl",)),
    "fullscreen": ("f11", ()),
}


class Client:
    def __init__(self, ws: WebSocket) -> None:
        self.ws = ws
        self._lock = asyncio.Lock()

    async def send(self, payload: dict) -> None:
        async with self._lock:
            await self.ws.send_json(payload)


class RemoteService:
    def __init__(self, controller: Controller) -> None:
        self.controller = controller
        self._executor = ThreadPoolExecutor(1, thread_name_prefix="input", initializer=controller.thread_init)
        self.clients: set[Client] = set()
        self._last_state: VolumeState | None = None
        self.last_activity = 0.0  # time.monotonic() of the last command from a phone

    def touch(self) -> None:
        self.last_activity = time.monotonic()

    async def run(self, fn, *args, **kwargs) -> Any:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, functools.partial(fn, *args, **kwargs))

    def close(self, timeout: float = 5.0) -> None:
        """Runs the controller's per-thread cleanup in the worker thread, then stops it."""
        try:
            done = self._executor.submit(self.controller.thread_close)
        except RuntimeError:  # already closed
            return
        self._executor.shutdown(wait=False)
        try:
            done.result(timeout)
        except Exception:
            log.warning("Controller cleanup did not finish", exc_info=True)

    # -- state -------------------------------------------------------------
    async def volume_state(self) -> VolumeState:
        return await self.run(self.controller.get_volume)

    async def publish_state(self, force: bool = False) -> VolumeState:
        state = await self.volume_state()
        if force or state != self._last_state:
            self._last_state = state
            await self.broadcast({"t": "state", **state.as_dict()})
        return state

    async def broadcast(self, payload: dict) -> None:
        for client in list(self.clients):
            try:
                await client.send(payload)
            except Exception:
                self.clients.discard(client)

    async def poll_loop(self, interval: float = 1.0) -> None:
        """Keeps phones in sync when the volume is changed on the PC itself."""
        while True:
            await asyncio.sleep(interval)
            if self.clients:
                with contextlib.suppress(Exception):
                    await self.publish_state()

    # -- commands ------------------------------------------------------------
    async def media(self, action: m.MediaAction, mode: str = "media_key") -> None:
        if action == "play_pause" and mode == "keyboard":
            await self.run(self.controller.press_key, "space")
        elif action in MEDIA_KEYBOARD:
            key, mods = MEDIA_KEYBOARD[action]
            await self.run(self.controller.press_key, key, mods)
        else:
            await self.run(self.controller.media_key, action)

    async def browser(self, action: m.BrowserAction) -> None:
        key, mods = BROWSER_KEYS[action]
        await self.run(self.controller.press_key, key, mods)

    async def volume(self, req: m.VolumeRequest) -> VolumeState:
        state = await self.volume_state()
        if req.level is not None or req.delta is not None:
            if state.supported:
                level = req.level if req.level is not None else state.level + (req.delta or 0)
                await self.run(self.controller.set_volume, max(0, min(100, level)))
                if state.muted and req.muted is None:
                    await self.run(self.controller.set_mute, False)  # like the Windows slider
            else:
                await self.run(self.controller.volume_step, (req.delta or 0) >= 0)
        if req.muted is not None:
            await self.run(self.controller.set_mute, req.muted)
        return await self.publish_state(force=True)

    async def open_url(self, url: str) -> str:
        clean = validate_url(url)
        await self.run(self.controller.open_url, clean)
        return clean

    async def key(self, req: m.KeyFields) -> None:
        await self.run(self.controller.press_key, req.key, tuple(req.modifiers), req.repeat)

    async def text(self, text: str) -> None:
        await self.run(self.controller.type_text, text)

    async def click(self, button: str, double: bool = False) -> None:
        await self.run(self.controller.mouse_click, button, double)

    async def open_dashboard(self, page: m.DashboardPage) -> None:
        from .dashboard import page_path

        path = page_path(page)
        if not path.is_file():
            raise FileNotFoundError(path)
        await self.run(self.controller.open_dashboard, path)

    async def handle_ws(self, msg: Any, client: Client) -> None:
        c = self.controller
        if not isinstance(msg, m.WsPing):
            self.touch()
        match msg:
            case m.WsMove(dx=dx, dy=dy):
                await self.run(c.mouse_move, dx, dy)
            case m.WsScroll(dx=dx, dy=dy):
                await self.run(c.scroll, dx, dy)
            case m.WsClick(button=button, double=double):
                await self.click(button, double)
            case m.WsButton(button=button, down=down):
                await self.run(c.mouse_button, button, down)
            case m.WsKey():
                await self.key(msg)
            case m.WsText(text=text):
                await self.text(text)
            case m.WsVolume(level=level):
                await self.volume(m.VolumeRequest(level=level))
            case m.WsPing():
                await client.send({"t": "pong"})
