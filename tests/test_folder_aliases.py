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


def test_a_key_left_empty_in_the_file_means_no_aliases(tmp_path):
    from picframe3.app import PicFrame

    path = tmp_path / "config.yaml"
    path.write_text("library:\n  folder_aliases:\n")
    frame = PicFrame(Config.load(str(path)))
    assert frame.folder_aliases() == []
    assert frame.alias_for("/p/a.jpg") is None


def test_a_number_can_be_a_name(frame):
    frame.config.library.folder_aliases = {2024: "2024"}
    assert [a["name"] for a in frame.folder_aliases()] == ["2024"]


def test_a_folder_under_home_can_be_written_with_a_tilde(tmp_path, monkeypatch):
    from picframe3.app import PicFrame

    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "Pics" / "Maui").mkdir(parents=True)
    cfg = Config()
    cfg.library.picture_folders = ["~/Pics"]
    cfg.library.folder_aliases = {"Maui": "~/Pics/Maui/"}
    assert PicFrame(cfg).folder_aliases() == [
        {"name": "Maui", "folder": "Maui", "path": str(tmp_path / "Pics" / "Maui")}]


def test_the_caption_on_screen_follows_a_changed_alias(frame, monkeypatch):
    """Without waiting for the next picture."""
    drawn = []
    frame.renderer, frame.current = object(), [object()]
    monkeypatch.setattr(frame, "_build_info_overlay", drawn.append)
    frame._apply_setting("library.folder_aliases", {"Maui": "2024/20241102 - Maui"})
    assert drawn == [frame.current]


def test_the_count_is_by_whole_folder_names_like_the_filter(frame):
    pytest.importorskip("fastapi")
    from picframe3.control.http import HttpServer

    class Library:
        def folders(self):
            return [("/p/2024/Maui", 3), ("/p/2024/Maui 2", 5), ("/p/2024/maui/x", 7)]

    frame.config.library.folder_aliases = {"M": "2024/Maui"}
    frame.library = Library()
    assert HttpServer(frame, frame.config.http)._alias_options()[0]["count"] == 10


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


def test_the_caption_names_the_alias_holding_the_picture(frame, tmp_path):
    (tmp_path / "2024" / "20241102 - Maui" / "phone").mkdir()
    (tmp_path / "2024 - other").mkdir()
    frame.config.library.folder_aliases = {
        "2024": "2024", "Maui": "2024/20241102 - Maui"}
    maui = tmp_path / "2024" / "20241102 - Maui"
    assert frame.alias_for(str(maui / "a.jpg")) == "Maui"
    assert frame.alias_for(str(maui / "phone" / "b.jpg")) == "Maui", "the innermost"
    assert frame.alias_for(str(tmp_path / "2024" / "c.jpg")) == "2024"
    assert frame.alias_for(str(tmp_path / "2024 - other" / "d.jpg")) is None, \
        "a folder whose name only starts the same is not inside it"
    assert frame.alias_for(str(tmp_path / "e.jpg")) is None


def test_sub_folder_paths_can_follow_the_alias(frame, tmp_path):
    maui = tmp_path / "2024" / "20241102 - Maui"
    (maui / "Darrens phone" / "edits").mkdir(parents=True)
    frame.config.library.folder_aliases = {"2019 Maui": "2024/20241102 - Maui"}

    def caption(path):
        return frame.alias_for(str(path), with_subfolders=True)

    assert caption(maui / "a.jpg") == "2019 Maui", "directly in it: the alias alone"
    assert caption(maui / "Darrens phone" / "b.jpg") == "2019 Maui / Darrens phone"
    assert caption(maui / "Darrens phone" / "edits" / "c.jpg") == \
        "2019 Maui / Darrens phone / edits"
    assert frame.alias_for(str(maui / "Darrens phone" / "b.jpg")) == "2019 Maui"
    assert caption(tmp_path / "e.jpg") is None


def test_the_frame_hands_the_caption_the_alias_and_its_sub_folders(frame, tmp_path,
                                                                   monkeypatch):
    from picframe3 import app as app_module

    phone = tmp_path / "2024" / "20241102 - Maui" / "Darrens phone"
    phone.mkdir()
    frame.config.library.folder_aliases = {"2019 Maui": "2024/20241102 - Maui"}
    frame.config.viewer.show_text = ["folder_alias"]
    frame.show_info = True
    seen = []
    monkeypatch.setattr(app_module.overlay_builders, "format_info_lines",
                        lambda meta, fields, **kw: seen.append(kw["folder_alias"]) or [])
    monkeypatch.setattr(app_module.overlay_builders, "info_bar", lambda *a, **kw: None)

    class _Renderer:
        size = (1920, 1080)

        def set_overlay(self, *a, **kw):
            pass

    class _Record:
        path = str(phone / "20191027_165842.jpg")
        location = None

        def as_meta(self):
            return None

    frame.renderer = _Renderer()
    frame._build_info_overlay([_Record()])
    frame.config.viewer.folder_alias_subfolders = True
    frame._build_info_overlay([_Record()])
    assert seen == ["2019 Maui", "2019 Maui / Darrens phone"]


def test_attach_sub_folder_paths_is_drawn_under_folder_alias():
    fields = {f["key"]: f for s in uischema.schema(Config())["sections"] for f in s["fields"]}
    field = fields["viewer.folder_alias_subfolders"]
    assert field["label"] == "Attach sub-folder paths"
    assert field["kind"] == "bool" and field["value"] is False and field["live"]
    assert field["nested_in"] == ["viewer.show_text", "folder_alias"]
    assert fields["viewer.show_text"]["nested_in"] is None
    jobs = uischema.schema(Config())["jobs"]
    assert not any("viewer.folder_alias_subfolders" in j["fields"] for j in jobs), \
        "not a row of its own on any card"
    cfg = Config()
    cfg.viewer.show_text = ["title", "folder_alias"]
    cfg.viewer.folder_alias_subfolders = True
    assert uischema._state_captions(cfg).startswith("Title, Folder alias / sub-folders ")
    cfg.viewer.show_text = ["title"]
    assert "sub-folders" not in uischema._state_captions(cfg)


def test_folder_alias_is_a_caption_element_that_writes_nothing_without_one():
    from picframe3.gfx import overlays
    from picframe3.media.metadata import PhotoMeta

    assert ("folder_alias", "Folder alias") in overlays.CAPTION_FIELDS
    names = [name for name, _ in overlays.CAPTION_FIELDS]
    assert names.index("folder_alias") == names.index("folder") + 1
    meta = PhotoMeta(path="/p/2019/Darrens phone/x.jpg", title="Beach")
    fields = ["title", "folder_alias", "folder"]
    assert overlays.format_info_lines(meta, fields, folder_alias="2019 Maui") == [
        "Beach", "2019 Maui", "Darrens phone"]
    assert overlays.format_info_lines(meta, fields) == ["Beach", "Darrens phone"]
    cfg = Config()
    cfg.viewer.show_text = ["folder_alias"]
    assert uischema._state_captions(cfg).startswith("Folder alias ")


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


def test_the_state_says_at_once_whether_aliases_are_in_use_and_which(tmp_path, photo_dir):
    """A page shows the right menu, and the alias chosen, as soon as it connects,
    without waiting for the folder lists."""
    from picframe3.app import PicFrame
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
    filters = lambda: frame.state().as_dict()["filters"]          # noqa: E731
    assert (filters()["aliases_only"], filters()["alias"]) == (False, "")

    frame._apply_setting("library.folder_aliases", {"Last year": str(photo_dir / "2024")})
    frame._apply_setting("library.use_only_folder_aliases", True)
    frame.set_filters({"folder": "2024"})
    assert (filters()["aliases_only"], filters()["alias"]) == (True, "Last year")
    frame._apply_setting("library.folder_aliases", {"2024 again": "2024"})
    assert filters()["alias"] == "2024 again"                     # follows a renamed alias
    frame.set_filters({"folder": ""})
    assert filters()["alias"] == ""
    frame.library.close()


def test_folder_counts_match_whole_folder_names_however_deep(frame):
    """The folder menu's counts, worked out per folder: the same answer as
    trying every name with folder_matches, which took the Pi 11 seconds."""
    pytest.importorskip("fastapi")
    from picframe3.control.http import HttpServer
    from picframe3.library.db import folder_matches

    folders = [("/p/2024/20241102 - Maui/day 1", 3), ("/p/2024/Maui", 2), ("/p/2023", 5),
               ("/p/Other/2024/x", 7), ("/p/2024x", 11), ("/p/A/a", 13)]
    names = ["2024", "2024/20241102 - Maui", "Maui", "day 1", "2024x", "/2023/", "maui",
             "A/a", "a", "p/2024", "Nowhere", "", "2024/Maui/"]

    class Library:
        def folders(self):
            return folders

    frame.library = Library()
    frame.folder_choices = lambda: names
    counts = dict(HttpServer(frame, frame.config.http)._folder_counts())
    slow = {name: sum(n for path, n in folders if folder_matches(name, path)) for name in names}
    assert counts == {name: n for name, n in slow.items() if n}
    assert counts["2024"] == 3 + 2 + 7 and counts["Maui"] == 2 and counts["a"] == 13
