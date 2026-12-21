"""Folder aliases: short names that stand for long folders."""

import pytest

from picframe3 import uischema
from picframe3.config import Config


@pytest.fixture
def frame(tmp_path):
    from picframe3.app import PicFrame

    (tmp_path / "2024" / "20241102 - Maui").mkdir(parents=True)
    cfg = Config()
    cfg.library.picture_folders = [str(tmp_path)]
    cfg.library.database = str(tmp_path / "library.db3")
    return PicFrame(cfg)


def test_however_it_is_typed_the_folder_comes_out_one_way(frame, tmp_path):
    full = str(tmp_path / "2024" / "20241102 - Maui")
    frame.config.library.folder_aliases = {"short": "2024/20241102 - Maui/", "Full": full + "/"}
    assert frame.folder_aliases() == [
        {"name": "Full", "folder": "2024/20241102 - Maui", "path": full},
        {"name": "short", "folder": "2024/20241102 - Maui", "path": full},
    ]


def test_half_an_alias_is_not_offered(frame):
    frame.config.library.folder_aliases = {"": "2024", "nowhere": "", "none": None}
    assert frame.folder_aliases() == []


def test_they_survive_the_config_file(tmp_path):
    cfg = Config()
    cfg.library.folder_aliases = {"Maui": "2024/20241102 - Maui"}
    path = cfg.save(str(tmp_path / "config.yaml"))
    assert Config.load(path).library.folder_aliases == {"Maui": "2024/20241102 - Maui"}


def test_the_settings_page_gets_an_editor_and_no_restart():
    fields = {f["key"]: f for s in uischema.schema(Config())["sections"] for f in s["fields"]}
    field = fields["library.folder_aliases"]
    assert field["kind"] == "aliases"
    assert field["live"]


def test_use_only_folder_aliases_sits_next_to_them_and_needs_no_restart():
    fields = [f for s in uischema.schema(Config())["sections"] for f in s["fields"]]
    keys = [f["key"] for f in fields]
    at = keys.index("library.use_only_folder_aliases")
    assert keys[at + 1] == "library.folder_aliases"
    assert fields[at]["label"] == "Use only Folder Aliases"
    assert fields[at]["kind"] == "bool"
    assert fields[at]["value"] is False
    assert fields[at]["live"]


def test_the_menu_says_how_many_pictures_each_would_show(frame):
    pytest.importorskip("fastapi")
    from picframe3.control.http import HttpServer

    class Library:
        def folders(self):
            return [("/p/2024/20241102 - Maui/day 1", 3), ("/p/2023", 5)]

    frame.config.library.folder_aliases = {"Maui": "20241102 - Maui", "Gone": "1999"}
    frame.library = Library()
    server = HttpServer(frame, frame.config.http)
    assert {a["name"]: a["count"] for a in server._alias_options()} == {"Gone": 0, "Maui": 3}


def test_both_pages_are_told_and_picking_one_selects_the_folder(tmp_path, photo_dir):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from picframe3.app import PicFrame
    from picframe3.control.http import HttpServer
    from picframe3.library.db import Library
    from picframe3.library.playlist import Playlist
    from picframe3.library.scanner import Scanner

    cfg = Config()
    cfg.library.picture_folders = [str(photo_dir)]
    cfg.library.database = str(tmp_path / "library.db3")
    frame = PicFrame(cfg)
    frame.library = Library(cfg.library.database)
    Scanner(frame.library, [str(photo_dir)]).scan()
    frame.playlist = Playlist(frame.library, persist=False)
    frame._apply_setting("library.folder_aliases", {"Last year": str(photo_dir / "2024")})

    client = TestClient(HttpServer(frame, cfg.http).api)
    offered = client.get("/api/filters").json()["aliases"]          # the lite page
    assert [(a["name"], a["folder"]) for a in offered] == [("Last year", "2024")]
    assert offered[0]["count"] > 0
    assert client.get("/api/filters").json()["aliases_only"] is False
    frame._apply_setting("library.use_only_folder_aliases", True)
    answer = client.get("/api/filters").json()
    assert answer["aliases_only"] is True
    assert len(answer["folders"]) > 1                  # the lite page still lists them all
    options = client.get("/api/config/schema").json()["options"]    # the full page
    assert options["aliases"] == offered
    assert "2024" in [o["name"] for o in options["folder-names"]]

    frame.set_filters({"folder": offered[0]["folder"]})
    assert frame.config.library.subfolder == "2024"
    assert frame.playlist.size == offered[0]["count"]
    frame.library.close()
