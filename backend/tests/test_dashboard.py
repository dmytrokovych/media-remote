"""The standalone dashboard: build, update-safe install, local-only QR code and the «home» command."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
from conftest import TOKEN, make_client

from media_remote import dashboard

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ("127.0.0.1", 1234)


def load_build_module():
    spec = importlib.util.spec_from_file_location("build_dashboard", ROOT / "scripts" / "build_dashboard.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_dashboard"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("home")
    load_build_module().build(out)
    return out


def test_build_produces_three_static_pages(built):
    for name in ("index.html", "music.html", "ambience.html"):
        page = (built / name).read_text(encoding="utf-8")
        assert '<html lang="uk">' in page
        assert "<title>Домашній екран</title>" in page
        assert "Media Home" not in page
        # file:// compatible: no module scripts, no remote resources
        assert 'type="module"' not in page
        assert not re.search(r'(src|href)="(https?:)?//(?!www\.youtube|www\.netflix|play\.hbomax|tv\.kyivstar)', page)
        for ref in re.findall(r'(?:src|href)="(assets/[^"]+)"', page):
            assert (built / ref).is_file(), ref


def test_home_page_structure(built):
    page = (built / "index.html").read_text(encoding="utf-8")
    order = [page.index(f'aria-label="{name}"') for name in ("YouTube", "Netflix", "HBO Max", "Kyivstar TV")]
    assert order == sorted(order)
    assert page.count('target="_blank"') == 8  # 4 services + 4 cartoons
    assert "Пульт керування" in page and "Відскануйте камерою телефона" in page
    assert "Пульт недоступний" in page
    assert 'src="local-config.js"' in page
    assert TOKEN not in page  # the QR code is only ever loaded from the running server


def test_music_and_ambience_pages_have_six_tiles_and_no_qr(built):
    for name in ("music.html", "ambience.html"):
        page = (built / name).read_text(encoding="utf-8")
        assert page.count('class="tile') == 6
        assert "qr-box" not in page and "<h2" not in page


def test_content_rejects_unknown_hosts(tmp_path):
    build = load_build_module()
    src = tmp_path / "dashboard"
    import shutil

    shutil.copytree(ROOT / "dashboard", src)
    home = json.loads((src / "content/home.json").read_text(encoding="utf-8"))
    home["kids"][0]["url"] = "https://evil.example/video"
    (src / "content/home.json").write_text(json.dumps(home), encoding="utf-8")
    with pytest.raises(build.ContentError, match=r"evil\.example"):
        build.load_content(src)


def fake_source(tmp_path: Path, version: str) -> Path:
    src = tmp_path / f"src-{version}"
    (src / "assets").mkdir(parents=True)
    (src / "assets" / f"style.{version}.css").write_text(version)
    for name in dashboard.PAGES.values():
        (src / name).write_text(f'<link href="assets/style.{version}.css">{version}', encoding="utf-8")
    return src


def test_install_dashboard_is_stable_and_keeps_previous_assets(tmp_path):
    dest = tmp_path / "home"
    page = dashboard.install_dashboard(8765, fake_source(tmp_path, "a"), dest)
    assert page == dest / "index.html"
    assert (dest / "local-config.js").read_text() == 'window.MEDIA_REMOTE_LOCAL = {"port": 8765};\n'

    dashboard.install_dashboard(9000, fake_source(tmp_path, "b"), dest)
    assert "b" in (dest / "index.html").read_text()
    # an already open page of the previous version still finds its assets
    assert (dest / "assets/style.a.css").exists() and (dest / "assets/style.b.css").exists()
    assert '"port": 9000' in (dest / "local-config.js").read_text()

    dashboard.install_dashboard(9000, fake_source(tmp_path, "c"), dest)
    assert not (dest / "assets/style.a.css").exists()
    assert (dest / "assets/style.b.css").exists() and (dest / "assets/style.c.css").exists()
    assert not list(dest.glob(".*.tmp"))


def test_install_dashboard_without_build_is_a_no_op(tmp_path):
    assert dashboard.install_dashboard(8765, tmp_path / "missing", tmp_path / "home") is None


def test_dashboard_lives_in_the_profile_not_the_install_folder(tmp_path):
    assert dashboard.page_path("home") == tmp_path / "home" / "index.html"  # MEDIA_REMOTE_HOME = tmp_path


# --- QR code for the dashboard ----------------------------------------------------------------


def test_dashboard_qr_only_for_this_pc(app):
    with make_client(app, auth=False) as lan:
        r = lan.get("/api/dashboard/qr.svg")
        assert r.status_code == 403 and TOKEN not in r.text
    with make_client(app, client=LOCAL, auth=False) as local:
        r = local.get("/api/dashboard/qr.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert r.headers["cache-control"] == "no-store"
    assert "access-control-allow-origin" not in r.headers
    assert "<svg" in r.text


def test_dashboard_qr_rejects_foreign_host_header(app):
    with make_client(app, client=LOCAL, base_url="http://attacker.example:8765", auth=False) as c:
        assert c.get("/api/dashboard/qr.svg").status_code == 403


def test_dashboard_qr_is_never_offered_cross_origin(app):
    with make_client(app, client=LOCAL, auth=False) as c:
        r = c.options(
            "/api/dashboard/qr.svg",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
    assert "access-control-allow-origin" not in r.headers


# --- «На домашній екран» command ------------------------------------------------------------


@pytest.fixture
def installed(tmp_path):
    dashboard.install_dashboard(8765, fake_source(tmp_path, "x"), dashboard.dashboard_dir())


def test_home_command_requires_auth(app, anon, controller, installed):
    assert anon.post("/api/home").status_code == 401
    assert controller.actions == []


@pytest.mark.parametrize(
    ("page", "file"), [("home", "index.html"), ("music", "music.html"), ("ambience", "ambience.html")]
)
def test_home_command_opens_fixed_pages(client, controller, installed, page, file):
    r = client.post("/api/home", json={"page": page})
    assert r.status_code == 200 and r.json()["ok"]
    assert controller.actions[-1] == ("dashboard", file)


def test_home_command_without_body_opens_home(client, controller, installed):
    assert client.post("/api/home").status_code == 200
    assert controller.actions[-1] == ("dashboard", "index.html")


@pytest.mark.parametrize(
    "page", ["../../Windows/System32/calc.exe", "C:/evil.html", "file:///C:/evil.html", "index.html", ""]
)
def test_home_command_rejects_anything_but_known_pages(client, controller, installed, page):
    assert client.post("/api/home", json={"page": page}).status_code == 422
    assert controller.actions == []


def test_home_command_rejects_extra_fields(client, controller, installed):
    r = client.post("/api/home", json={"page": "home", "path": "C:/evil.html"})
    assert r.status_code == 422 and controller.actions == []


def test_home_command_when_dashboard_missing(client, controller):
    r = client.post("/api/home")
    assert r.status_code == 503 and "Домашній екран" in r.json()["detail"]
    assert controller.actions == []
