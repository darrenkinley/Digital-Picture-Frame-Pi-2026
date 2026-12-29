"""The lite interface: who is sent to it, and where its files come from."""

import re
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from picframe3 import uischema  # noqa: E402
from picframe3.config import Config  # noqa: E402
from picframe3.control import http  # noqa: E402
from picframe3.events import Action, State  # noqa: E402
from picframe3.library.playlist import Filters  # noqa: E402

IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1")
ANDROID = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/140.0.0.0 Mobile Safari/537.36")
ANDROID_TABLET = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
OLD_IPAD = ("Mozilla/5.0 (iPad; CPU OS 12_5 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/12.1 Mobile/15E148 Safari/604.1")
FIREFOX_PHONE = "Mozilla/5.0 (Android 15; Mobile; rv:145.0) Gecko/145.0 Firefox/145.0"
COMPUTER = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/18.5 Safari/605.1.15")


class _App:
    version = "test"

    def __init__(self):
        self.config = Config()


@pytest.fixture
def lite(tmp_path, monkeypatch):
    folder = tmp_path / "lite"
    monkeypatch.setattr(http, "LITE_ROOT", str(folder))
    return folder


@pytest.fixture
def client(lite):
    app = _App()
    return TestClient(http.HttpServer(app, app.config.http).api,
                      follow_redirects=False, raise_server_exceptions=False)


def _get(client, path, agent):
    return client.get(path, headers={"User-Agent": agent})


@pytest.mark.parametrize("agent", [IPHONE, ANDROID, FIREFOX_PHONE])
def test_a_phone_is_sent_to_the_lite_page(client, lite, agent):
    lite.mkdir()
    (lite / "index.html").write_text("lite")
    reply = _get(client, "/", agent)
    assert reply.status_code == 302
    assert reply.headers["location"] == "/lite/"
    assert reply.headers["cache-control"] == "no-store"
    assert _get(client, "/lite/", agent).text == "lite"


@pytest.mark.parametrize("agent", [COMPUTER, ANDROID_TABLET, OLD_IPAD])
def test_everything_else_gets_the_full_page(client, lite, agent):
    lite.mkdir()
    (lite / "index.html").write_text("lite")
    reply = _get(client, "/", agent)
    assert reply.status_code == 200
    assert 'id="view-settings"' in reply.text


def test_either_page_can_be_asked_for_by_name(client, lite):
    lite.mkdir()
    (lite / "index.html").write_text("lite")
    assert _get(client, "/lite/", COMPUTER).text == "lite"
    assert 'id="view-settings"' in _get(client, "/index.html", IPHONE).text


@pytest.mark.parametrize("agent", [IPHONE, COMPUTER])
def test_the_address_without_its_slash_is_sent_on(client, agent):
    reply = _get(client, "/lite", agent)
    assert reply.status_code == 302
    assert reply.headers["location"] == "/lite/"


def test_without_a_lite_page_a_phone_gets_the_full_one(client):
    assert 'id="view-settings"' in _get(client, "/", IPHONE).text
    assert _get(client, "/lite/", IPHONE).status_code == 404


def test_an_edit_shows_on_the_next_load(client, lite):
    """No restart: the folder did not even exist when the server was built."""
    lite.mkdir()
    (lite / "index.html").write_text("first")
    reply = _get(client, "/lite/", IPHONE)
    assert reply.text == "first"
    assert reply.headers["cache-control"] == "no-cache"
    (lite / "index.html").write_text("second version")
    assert _get(client, "/lite/", IPHONE).text == "second version"


@pytest.mark.parametrize("path", [
    "/lite/%2e%2e/config.yaml", "/lite/..%2fconfig.yaml", "/lite/%2e%2e%2fconfig.yaml",
    "/lite/x/../../config.yaml", "/lite//config.yaml", "/lite/missing.js",
])
def test_the_lite_folder_does_not_lead_out_of_itself(client, lite, path):
    lite.mkdir()
    (lite.parent / "config.yaml").write_text("auth_password: secret")
    reply = _get(client, path, IPHONE)
    assert reply.status_code == 404
    assert "secret" not in reply.text


def test_a_link_in_the_lite_folder_does_not_lead_out_either(client, lite):
    lite.mkdir()
    (lite.parent / "config.yaml").write_text("auth_password: secret")
    (lite / "link.yaml").symlink_to(lite.parent / "config.yaml")
    assert _get(client, "/lite/link.yaml", IPHONE).status_code == 404


def test_the_page_may_go_away_again(client, lite):
    lite.mkdir()
    (lite / "index.html").write_text("lite")
    assert _get(client, "/", IPHONE).status_code == 302
    (lite / "index.html").unlink()
    assert 'id="view-settings"' in _get(client, "/", IPHONE).text
    lite.rmdir()
    assert _get(client, "/lite/", IPHONE).status_code == 404


# -- the copy in the package: does it still fit the frame? ------------------
PACKAGED = Path(http.__file__).resolve().parents[1] / "lite"


def _packaged(name):
    return (PACKAGED / name).read_text(encoding="utf-8")


def _routes(client):
    for route in client.app.routes:
        for method in getattr(route, "methods", None) or ():
            if route.path != "/api/{action}":       # it would match anything
                yield method, re.compile(re.sub(r"\{[^}]+\}", "[^/]+", route.path) + "$")


def test_the_packaged_page_asks_only_for_what_the_frame_answers(client):
    script = _packaged("app.js")
    routes = list(_routes(client))
    asked = {re.sub(r"\$\{[^}]+\}", "1", path).split("?")[0]
             for path in re.findall(r"""["`](/api/[^"`]*)["`]""", script)}
    assert {"/api/events", "/api/command", "/api/filters", "/api/config/schema",
            "/api/restart", "/api/shutdown", "/api/health",
            "/api/library/photo/1/thumb"} <= asked
    for path in asked:
        assert any(route.match(path) for _, route in routes), path
    for path in ("/api/command", "/api/filters", "/api/restart", "/api/shutdown"):
        assert any(m == "POST" and route.match(path) for m, route in routes), path


def test_the_packaged_page_uses_only_actions_the_frame_knows():
    page, script = _packaged("index.html"), _packaged("app.js")
    used = set(re.findall(r'data-action="([^"]+)"', page))
    used |= set(re.findall(r'action: "([^"]+)"', script))
    used |= {"info_show", "info_hide"}              # set by the caption button
    assert "info_hide" in script
    assert {"previous", "toggle_pause", "next", "brightness", "set_config",
            "display_toggle", "delete"} <= used
    assert used <= {action.value for action in Action}


def test_the_packaged_page_reads_only_state_the_frame_sends():
    used = set(re.findall(r"\bstate\.([a-z_]+)", _packaged("app.js")))
    assert used <= set(State().as_dict())
    assert Filters().merged({"subfolder": "Maui"}).subfolder == "Maui"


def test_the_packaged_page_shows_a_card_the_settings_have():
    jobs = {job["name"]: job for job in uischema.schema(Config())["jobs"]}
    cards = re.findall(r'data-job="([^"]+)"', _packaged("index.html"))
    assert cards
    for name in cards:
        assert {"kicker", "title", "state", "fields"} <= set(jobs[name])
    assert {"slideshow.interval", "slideshow.transition", "slideshow.order"} <= set(
        jobs["pacing"]["fields"])


def test_the_files_the_packaged_page_borrows_are_there(client, lite):
    lite.symlink_to(PACKAGED)
    links = re.findall(r'(?:href|src)="([^"]+)"', _packaged("index.html"))
    links += re.findall(r'url\("([^"]+)"\)', _packaged("style.css"))
    for link in links:
        if link.startswith("data:"):
            continue
        path = link if link.startswith("/") else f"/lite/{link}"
        assert _get(client, path, IPHONE).status_code == 200, path
    assert "/index.html" in links


def test_every_element_the_script_looks_for_is_on_the_page():
    ids = set(re.findall(r'id="([^"]+)"', _packaged("index.html")))
    assert set(re.findall(r'\$\("([^"]+)"\)', _packaged("app.js"))) <= ids


def test_both_folder_menus_can_be_searched():
    page, script = _packaged("index.html"), _packaged("app.js")
    for name in ("alias", "folder"):
        assert re.search(rf'<select id="{name}" hidden>', page), name
        assert re.search(rf'<label for="{name}-find">', page), name
        assert re.search(rf'<input id="{name}-find"[^>]*role="combobox"', page), name
        assert f'<div id="{name}-list" class="combo-list" role="listbox"' in page, name
        assert f'searchMenu("{name}")' in script


# -- the installer -----------------------------------------------------------
def _install_lite(home):
    """Run just that step of install.sh, with a stand-in for the venv."""
    import sys

    script = (Path(__file__).resolve().parents[1] / "packaging/install.sh").read_text()
    step = script[script.index('LITE="$HOME'):script.index("# ----------------------------------------------------------------- 5. restart")]
    venv = home / "venv"
    (venv / "bin").mkdir(parents=True, exist_ok=True)
    python = venv / "bin" / "python"
    python.write_text(f'#!/bin/sh\nPYTHONPATH="{PACKAGED.parents[1]}" exec "{sys.executable}" "$@"\n')
    python.chmod(0o755)
    return subprocess.run(
        ["bash", "-euc", f'VENV="{venv}"; ok() {{ echo "ok $*"; }}; warn() {{ echo "warn $*"; }}\n{step}'],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, check=True).stdout


def test_the_installer_puts_the_page_there_once(tmp_path):
    home = tmp_path / "my home"
    home.mkdir()
    folder = home / ".config/picframe3/lite"
    assert _install_lite(home).startswith("ok")
    assert {p.name for p in folder.iterdir()} == {"index.html", "app.js", "style.css"}
    (folder / "index.html").write_text("mine")
    (folder / "app.js").unlink()
    assert "left as it is" in _install_lite(home)
    assert (folder / "index.html").read_text() == "mine"
    assert not (folder / "app.js").exists()
