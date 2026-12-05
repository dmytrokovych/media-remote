"""Build the standalone desktop dashboard («Домашній екран») from dashboard/.

Input (source-controlled):
  dashboard/content/{home,music,ambience}.json   tiles: names, links, artwork, order
  dashboard/images/, dashboard/fonts/            local artwork, logos and fonts
  dashboard/src/dashboard.css, remote-panel.js, tab-guard.js

Output: backend/media_remote/home/ (shipped in the release ZIP; copied by the app to a stable folder,
%APPDATA%\\MediaRemote\\home, which Chrome opens via file://):
  index.html, music.html, ambience.html   static pages, the content is rendered into the HTML
                                          (file:// pages cannot fetch JSON)
  assets/<name>.<hash>.<ext>              content-addressed assets (never change once written)

Usage: python scripts/build_dashboard.py [--out DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "dashboard"
DEFAULT_OUT = ROOT / "backend" / "media_remote" / "home"
TITLE = "Домашній екран"
PAGES = {"home": "index.html", "music": "music.html", "ambience": "ambience.html"}
NAV = [
    ("home", "Головна", "index.html"),
    ("music", "Музика", "music.html"),
    ("ambience", "Атмосфера", "ambience.html"),
]
ALLOWED_LINK_HOSTS = {
    "www.youtube.com",
    "youtube.com",
    "music.youtube.com",
    "www.netflix.com",
    "play.hbomax.com",
    "www.hbomax.com",
    "hbomax.com",
    "tv.kyivstar.ua",
}
MAX_TILES = {"music": 8, "ambience": 9}  # music: 4 x 2 square tiles, ambience: 3 per row
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".svg"}


class ContentError(ValueError):
    pass


ICONS = {
    "home": '<path d="M3.5 10.6 12 3.8l8.5 6.8V20a1 1 0 0 1-1 1h-5v-6.2h-5V21h-5a1 1 0 0 1-1-1z"/>',
    "music": '<path d="M9 18.2V5.6l11-2.1v12.3"/><circle cx="6.4" cy="18.2" r="2.6"/><circle cx="17.4" cy="15.8" r="2.6"/>',
    "ambience": (
        '<path d="M12 21.5c-4.1 0-7-2.8-7-6.6 0-3.1 1.9-5.1 3.6-6.9.6 1.8 1.6 2.9 2.7 3.4-.4-3.6 1.1-6.6'
        ' 3.7-8.9.4 2.7 1.8 4.4 3.1 5.9 1.4 1.6 2.9 3.3 2.9 6.2 0 4.1-3 6.9-9 6.9z"/>'
        '<path d="M12 21.5c-1.9 0-3.2-1.3-3.2-3.1 0-1.7 1.1-2.8 2.2-3.8.2 1 .8 1.6 1.4 1.9.1-1.5.7-2.6'
        ' 1.7-3.4.4 1.5 2.1 2.6 2.1 4.8 0 2.1-1.6 3.6-4.2 3.6z"/>'
    ),
    "offline": (
        '<path d="M2 2l20 20"/><path d="M8.5 16.4a5 5 0 0 1 7 0"/><path d="M5 12.9a10 10 0 0 1 4.2-2.5"/>'
        '<path d="M14.8 10.4A10 10 0 0 1 19 12.9"/><path d="M1.6 9.4a15 15 0 0 1 4.3-2.8"/>'
        '<path d="M10.7 5.1a15 15 0 0 1 11.7 4.3"/><circle cx="12" cy="20" r="1" fill="currentColor"/>'
    ),
}


def icon(name: str, cls: str = "") -> str:
    extra = f' class="{cls}"' if cls else ""
    return (
        f'<svg{extra} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS[name]}</svg>'
    )


# Decorative tile backgrounds (static vector shapes, cheap to render).
SERVICE_BG = {
    "youtube": (
        '<path d="M0 300 C 260 280 470 200 800 30 L800 300Z" fill="#c4161f" opacity=".55"/>'
        '<path d="M330 300 C 520 250 650 170 800 120 L800 300Z" fill="#ff3b3b" opacity=".35"/>'
        '<path d="M0 230 C 300 220 560 140 800 0" stroke="#ff6a5f" stroke-opacity=".35" fill="none" stroke-width="2"/>'
    ),
    "netflix": (
        '<defs><linearGradient id="nf-fade" x1="0" x2="1"><stop offset=".3" stop-color="#070707"/>'
        '<stop offset=".75" stop-color="#070707" stop-opacity="0"/></linearGradient>'
        '<pattern id="nf-curtain" width="44" height="300" patternUnits="userSpaceOnUse">'
        '<rect width="44" height="300" fill="#4a060a"/><rect x="6" width="16" height="300" fill="#760c12"/>'
        '<rect x="26" width="8" height="300" fill="#3d0407"/></pattern></defs>'
        '<rect x="380" width="420" height="300" fill="url(#nf-curtain)"/>'
        '<rect width="800" height="300" fill="url(#nf-fade)"/>'
        '<linearGradient id="nf-shade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".45"/>'
        '<stop offset=".45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".6"/></linearGradient>'
        '<rect x="380" width="420" height="300" fill="url(#nf-shade)"/>'
    ),
    "hbomax": (
        '<path d="M0 300 C 280 290 520 220 800 60 L800 300Z" fill="#7b39e6" opacity=".45"/>'
        '<path d="M380 300 C 560 250 680 200 800 170 L800 300Z" fill="#b25cff" opacity=".35"/>'
        '<path d="M0 250 C 320 240 600 150 800 10" stroke="#d59bff" stroke-opacity=".35" fill="none" stroke-width="2"/>'
    ),
    "kyivstar": (
        '<path d="M0 300 C 300 290 560 240 800 140 L800 300Z" fill="#1561c4" opacity=".45"/>'
        '<path d="M420 300 C 600 270 700 240 800 220 L800 300Z" fill="#2396fd" opacity=".35"/>'
        '<path d="M0 270 C 340 260 600 200 800 110" stroke="#5fb4ff" stroke-opacity=".35" fill="none" stroke-width="2"/>'
    ),
}

GLOW_LINES = (
    '<svg class="glow-lines" viewBox="0 0 1600 200" preserveAspectRatio="none" aria-hidden="true">'
    '<defs><linearGradient id="glow" x1="0" x2="1"><stop offset="0" stop-color="#f2a65a" stop-opacity="0"/>'
    '<stop offset=".55" stop-color="#f2a65a" stop-opacity=".22"/><stop offset=".85" stop-color="#ffc58a" '
    'stop-opacity=".65"/><stop offset="1" stop-color="#f2a65a" stop-opacity=".2"/></linearGradient></defs>'
    '<path d="M0 190 C 420 175 900 150 1600 60" stroke="url(#glow)" stroke-width="1.6" fill="none"/>'
    '<path d="M0 200 C 500 190 1000 175 1600 110" stroke="url(#glow)" stroke-width="1" fill="none" opacity=".6"/>'
    "</svg>"
)


# --- content --------------------------------------------------------------------


def _load(name: str, src: Path) -> dict:
    path = src / "content" / f"{name}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ContentError(f"{path}: {exc}") from exc


def _check_tile(tile: object, where: str, src: Path, image_key: str = "image") -> dict:
    if not isinstance(tile, dict):
        raise ContentError(f"{where}: expected an object")
    for key in ("id", "name", "url", image_key):
        if not isinstance(tile.get(key), str) or not tile[key].strip():
            raise ContentError(f"{where}: missing '{key}'")
    if not re.fullmatch(r"[a-z0-9-]+", tile["id"]):
        raise ContentError(f"{where}: id must be lowercase letters, digits and dashes")
    parts = urlsplit(tile["url"])
    if parts.scheme != "https" or parts.hostname not in ALLOWED_LINK_HOSTS or parts.username or parts.password:
        raise ContentError(f"{where}: link must be https on an allowed host, got {tile['url']!r}")
    image = src / "images" / tile[image_key]
    if not image.is_file() or image.suffix.lower() not in IMAGE_SUFFIXES or ".." in Path(tile[image_key]).parts:
        raise ContentError(f"{where}: image not found: {tile[image_key]}")
    return tile


def load_content(src: Path = SRC) -> dict:
    home = _load("home", src)
    music = _load("music", src)
    ambience = _load("ambience", src)
    services = home.get("services")
    if not isinstance(services, list) or len(services) != 4:
        raise ContentError("home.json: 'services' must list exactly 4 services")
    for i, s in enumerate(services):
        _check_tile(s, f"home.json services[{i}]", src, "logo")
        if s.get("theme") not in SERVICE_BG:
            raise ContentError(f"home.json services[{i}]: theme must be one of {sorted(SERVICE_BG)}")
    kids = home.get("kids")
    if not isinstance(kids, list) or not 1 <= len(kids) <= 6:
        raise ContentError("home.json: 'kids' must list 1 to 6 tiles")
    for i, k in enumerate(kids):
        _check_tile(k, f"home.json kids[{i}]", src)
    out = {"services": services, "kids": kids}
    for name, data in (("music", music), ("ambience", ambience)):
        tiles = data.get("tiles")
        most = MAX_TILES[name]
        if not isinstance(tiles, list) or not 1 <= len(tiles) <= most:
            raise ContentError(f"{name}.json: 'tiles' must list 1 to {most} tiles")
        for i, t in enumerate(tiles):
            _check_tile(t, f"{name}.json tiles[{i}]", src)
        out[name] = tiles
    ids = [t["id"] for group in out.values() for t in group]
    if len(ids) != len(set(ids)):
        raise ContentError("tile ids must be unique")
    return out


# --- assets ---------------------------------------------------------------------


class Assets:
    """Copies files into assets/ under content-hashed names (safe to cache and to update in place)."""

    def __init__(self, out: Path) -> None:
        self.dir = out / "assets"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.names: dict[Path, str] = {}

    def add_bytes(self, stem: str, suffix: str, data: bytes) -> str:
        name = f"{stem}.{hashlib.sha256(data).hexdigest()[:10]}{suffix}"
        (self.dir / name).write_bytes(data)
        return f"assets/{name}"

    def add(self, path: Path) -> str:
        if path not in self.names:
            stem = re.sub(r"[^a-z0-9-]+", "-", f"{path.parent.name}-{path.stem}".lower()).strip("-")
            self.names[path] = self.add_bytes(stem, path.suffix.lower(), path.read_bytes())
        return self.names[path]


def build_css(src: Path, assets: Assets) -> str:
    css = (src / "src" / "dashboard.css").read_text(encoding="utf-8")

    def repl(m: re.Match) -> str:
        target = src / m[1]
        if not target.is_file():
            raise ContentError(f"dashboard.css references a missing file: {m[1]}")
        # The CSS file itself lives in assets/, next to the files it references.
        return f"url('{assets.add(target).removeprefix('assets/')}')"

    css = re.sub(r"url\('([^')]+)'\)", repl, css)
    return assets.add_bytes("dashboard", ".css", css.encode("utf-8"))


# --- HTML -----------------------------------------------------------------------

e = html.escape


def _nav(active: str) -> str:
    items = []
    for key, label, href in NAV:
        current = ' aria-current="page"' if key == active else ""
        items.append(
            f'<a href="{href}" data-nav title="{e(label)}" aria-label="{e(label)}"{current}>{icon(key)}</a>'
        )
    return f'<nav class="nav" aria-label="Розділи">{"".join(items)}</nav>'


def _link(tile: dict, cls: str, inner: str) -> str:
    # Regular new tab; the dashboard keeps its own tab. noopener: the opened site gets no handle to it.
    return (
        f'<a class="tile {cls}" href="{e(tile["url"])}" target="_blank" rel="noopener noreferrer" '
        f'aria-label="{e(tile["name"])}" title="{e(tile["name"])}">{inner}</a>'
    )


def _art(tile: dict, assets: Assets, src: Path, eager: bool = True) -> str:
    url = assets.add(src / "images" / tile["image"])
    loading = "eager" if eager else "lazy"
    return _link(tile, "art-tile", f'<img class="art" src="{url}" alt="" decoding="async" loading="{loading}">')


def _service(tile: dict, assets: Assets, src: Path) -> str:
    logo = assets.add(src / "images" / tile["logo"])
    badge = f'<span class="badge">{e(tile["badge"])}</span>' if tile.get("badge") else ""
    bg = (
        f'<svg class="bg" viewBox="0 0 800 300" preserveAspectRatio="none" aria-hidden="true">'
        f"{SERVICE_BG[tile['theme']]}</svg>"
    )
    inner = f'{bg}<span class="logo"><img src="{logo}" alt="">{badge}</span>'
    return _link(tile, f"service {tile['theme']}", inner)


def _remote_panel() -> str:
    return (
        '<aside id="remote-panel" class="remote-panel state-loading" aria-live="polite">'
        "<h2>Пульт керування</h2>"
        f'<div id="qr-box" class="qr-box"><span id="offline-icon" class="offline-icon" hidden>{icon("offline")}</span></div>'
        '<p id="qr-hint">Відскануйте камерою телефона</p>'
        '<div id="offline-text" hidden><p class="offline-title">Пульт недоступний</p>'
        "<p>Служба пульта на комп’ютері зараз не відповідає. QR-код з’явиться сам, щойно вона запуститься.</p>"
        "</div></aside>"
    )


def render_page(
    page: str, content: dict, css: str, js: str | None, favicon: str, assets: Assets, src: Path, guard: str | None = None
) -> str:
    if page == "home":
        services = content["services"]
        rows = "".join(
            f'<div class="services-row">{"".join(_service(s, assets, src) for s in services[i : i + 2])}</div>'
            for i in (0, 2)
        )
        kids = "".join(_art(k, assets, src) for k in content["kids"])
        main = (
            '<main class="home"><div class="left">'
            f'<div class="services" role="group" aria-label="Сервіси">{rows}</div>'
            '<div class="h-divider" role="presentation"></div>'
            f'<div class="kids" role="group" aria-label="Мультфільми">{kids}</div>'
            '</div><div class="v-divider" role="presentation"></div>'
            f"{_remote_panel()}</main>"
        )
    else:
        tiles = "".join(_art(t, assets, src) for t in content[page])
        label = "Музика" if page == "music" else "Атмосфера"
        main = f'<main class="grid {page}" aria-label="{label}">{tiles}</main>'
    scripts = f'<script src="{guard}"></script>' if guard else ""
    if page == "home" and js:
        scripts += '<script src="local-config.js"></script>' + f'<script src="{js}"></script>'

    return (
        "<!doctype html>\n"
        '<html lang="uk"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="dark"><meta name="referrer" content="no-referrer">'
        f"<title>{TITLE}</title>"
        f'<link rel="icon" href="{favicon}" type="image/svg+xml">'
        f'<link rel="stylesheet" href="{css}"></head>'
        f'<body>{GLOW_LINES}<div class="page">'
        f'<header class="header"><h1 class="title">{TITLE}</h1>{_nav(page)}</header>'
        f"{main}</div>{scripts}</body></html>\n"
    )


FAVICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" '
    'fill="#1b1714"/><path d="M14 30 32 16l18 14v18a2 2 0 0 1-2 2H38V37H26v13H16a2 2 0 0 1-2-2z" fill="none" '
    'stroke="#f2a65a" stroke-width="4" stroke-linejoin="round"/></svg>'
)


def build(out: Path = DEFAULT_OUT, src: Path = SRC) -> list[Path]:
    content = load_content(src)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    assets = Assets(out)
    css = build_css(src, assets)
    js = assets.add_bytes("remote-panel", ".js", (src / "src" / "remote-panel.js").read_bytes())
    guard = assets.add_bytes("tab-guard", ".js", (src / "src" / "tab-guard.js").read_bytes())
    favicon = assets.add_bytes("icon", ".svg", FAVICON.encode())
    assets.add(src / "fonts" / "OFL-Montserrat.txt")  # the font licence travels with the font
    written = []
    for page, filename in PAGES.items():
        path = out / filename
        path.write_text(render_page(page, content, css, js, favicon, assets, src, guard), encoding="utf-8")
        written.append(path)
    # Default port; the app rewrites this file with the configured port when it installs the dashboard.
    (out / "local-config.js").write_text("window.MEDIA_REMOTE_LOCAL = {\"port\": 8765};\n", encoding="utf-8")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        pages = build(args.out)
    except ContentError as exc:
        print(f"Dashboard content error: {exc}", file=sys.stderr)
        return 1
    files = sum(1 for p in args.out.rglob("*") if p.is_file())
    size = sum(p.stat().st_size for p in args.out.rglob("*") if p.is_file())
    print(f"Built dashboard: {len(pages)} pages, {files} files, {size // 1024} KB -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
