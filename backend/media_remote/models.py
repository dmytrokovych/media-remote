"""Validated request / WebSocket message schemas."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .controllers.keys import is_valid_key

MediaAction = Literal["play_pause", "next", "previous", "stop", "seek_forward", "seek_backward", "fullscreen"]
BrowserAction = Literal["back", "forward", "refresh", "close_tab", "prev_tab", "next_tab", "fullscreen"]
Shortcut = Literal["youtube", "netflix", "hbomax", "kyivstar"]
DashboardPage = Literal["home", "music", "ambience"]
Button = Literal["left", "right", "middle"]
Modifier = Literal["ctrl", "shift", "alt"]

MAX_TEXT = 1000


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PairRequest(_Model):
    pin: str = Field(min_length=1, max_length=12)


class UpdateInstallRequest(_Model):
    version: str = Field(pattern=r"^\d{1,4}\.\d{1,4}\.\d{1,4}$")


class HomeRequest(_Model):
    # Only the dashboard's own fixed pages can be opened; never an arbitrary path.
    page: DashboardPage = "home"


class MediaRequest(_Model):
    # "media_key" uses the Windows media session (works with most browsers/players);
    # "keyboard" presses Space in the focused window instead.
    mode: Literal["media_key", "keyboard"] = "media_key"


class VolumeRequest(_Model):
    level: int | None = Field(default=None, ge=0, le=100)
    delta: int | None = Field(default=None, ge=-100, le=100)
    muted: bool | None = None


class OpenRequest(_Model):
    url: str = Field(min_length=1, max_length=4096)


class KeyFields(_Model):
    key: str = Field(min_length=1, max_length=12)
    modifiers: list[Modifier] = Field(default_factory=list, max_length=3)
    repeat: int = Field(default=1, ge=1, le=50)

    @field_validator("key")
    @classmethod
    def _key_allowed(cls, value: str) -> str:
        if not is_valid_key(value):
            raise ValueError("key not allowed")
        return value

    @field_validator("modifiers")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class TextFields(_Model):
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class ClickRequest(_Model):
    button: Button = "left"
    double: bool = False


# --- WebSocket messages (discriminated on "t") ----------------------------------


class WsAuth(_Model):
    t: Literal["auth"]
    token: str = Field(max_length=256)


class WsMove(_Model):
    t: Literal["move"]
    dx: int = Field(ge=-2000, le=2000)
    dy: int = Field(ge=-2000, le=2000)


class WsScroll(_Model):
    t: Literal["scroll"]
    dx: int = Field(default=0, ge=-2400, le=2400)
    dy: int = Field(default=0, ge=-2400, le=2400)


class WsClick(ClickRequest):
    t: Literal["click"]


class WsButton(_Model):
    t: Literal["button"]
    button: Button = "left"
    down: bool


class WsKey(KeyFields):
    t: Literal["key"]


class WsText(TextFields):
    t: Literal["text"]


class WsVolume(_Model):
    t: Literal["volume"]
    level: int = Field(ge=0, le=100)


class WsPing(_Model):
    t: Literal["ping"]


WsMessage = Annotated[
    WsMove | WsScroll | WsClick | WsButton | WsKey | WsText | WsVolume | WsPing,
    Field(discriminator="t"),
]
