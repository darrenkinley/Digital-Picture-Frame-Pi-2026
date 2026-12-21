"""The lite interface: who is sent to it, and where its files come from."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from picframe3.config import Config  # noqa: E402
from picframe3.control import http  # noqa: E402

IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 "
          "(KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1")
ANDROID = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/140.0.0.0 Mobile Safari/537.36")
ANDROID_TABLET = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
OLD_IPAD = ("Mozilla/5.0 (iPad; CPU OS 12_5 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/12.1 Mobile/15E148 Safari/604.1")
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


@pytest.mark.parametrize("agent", [IPHONE, ANDROID])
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


def test_the_lite_folder_does_not_lead_out_of_itself(client, lite):
    lite.mkdir()
    (lite.parent / "config.yaml").write_text("auth_password: secret")
    assert _get(client, "/lite/%2e%2e/config.yaml", IPHONE).status_code == 404
