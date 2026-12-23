"""A config.yaml in the picture folders: settings for the pictures in them."""

import asyncio
import os

import pytest
from conftest import needs_gl
from PIL import Image

from picframe3.app import PicFrame
from picframe3.config import Config
from picframe3.folder_config import FOLDER_KEYS, FolderConfig, selected_folder


@pytest.fixture
def pics(tmp_path):
    root = tmp_path / "pics"
    for folder in ("a/deep", "b"):
        (root / folder).mkdir(parents=True)
    for name in ("a/deep/one", "a/two", "b/three"):
        Image.new("RGB", (320, 200), (90, 120, 60)).save(root / f"{name}.jpg")
    return root


def _base(root) -> Config:
    cfg = Config()
    cfg.library.picture_folders = [str(root)]
    cfg.slideshow.interval = 100.0
    return cfg


def _write(folder, text):
    (folder / "config.yaml").write_text(text)


def test_the_deepest_file_wins_and_the_main_one_fills_in_the_rest(pics):
    _write(pics, "slideshow:\n  interval: 50\n  transition_time: 1\nviewer:\n  text_size: 20\n")
    _write(pics / "a", "slideshow:\n  interval: 30\n")
    _write(pics / "a/deep", "slideshow:\n  interval: 10\n")
    base, folders = _base(pics), FolderConfig()

    deep = folders.view(base, str(pics / "a/deep"))
    assert deep.config.slideshow.interval == 10
    assert deep.config.slideshow.transition_time == 1
    assert deep.config.viewer.text_size == 20
    assert deep.config.viewer.text_margin_x == base.viewer.text_margin_x
    assert [deep.label(p) for p in deep.files] == [
        "config.yaml", "a/config.yaml", "a/deep/config.yaml"]
    assert deep.label(deep.sources["slideshow.interval"]) == "a/deep/config.yaml"
    assert folders.view(base, str(pics / "a")).config.slideshow.interval == 30
    assert folders.view(base, str(pics / "b")).config.slideshow.interval == 50
    assert base.slideshow.interval == 100
    assert folders.view(base, "/elsewhere").config is base
    assert folders.view(base, None).config is base


def test_a_folder_with_a_similar_name_is_not_inside(pics):
    _write(pics, "slideshow:\n  interval: 50\n")
    assert FolderConfig().view(_base(pics), str(pics) + "-old").config.slideshow.interval == 100


def test_an_edited_or_removed_file_is_noticed(pics):
    base, folders = _base(pics), FolderConfig()
    _write(pics / "b", "slideshow:\n  interval: 5\n")
    assert folders.view(base, str(pics / "b")).config.slideshow.interval == 5
    _write(pics / "b", "slideshow:\n  interval: 55\n")
    assert folders.view(base, str(pics / "b")).config.slideshow.interval == 55
    os.remove(pics / "b/config.yaml")
    assert folders.view(base, str(pics / "b")).config is base


def test_a_copy_of_the_whole_main_file_is_fine(pics, caplog):
    base = _base(pics)
    base.save(str(pics / "b/config.yaml"))
    base.source_path = None
    view = FolderConfig().view(base, str(pics / "b"))
    assert set(view.sources) == FOLDER_KEYS
    assert view.config.as_dict() == base.as_dict()
    assert not [r for r in caplog.records if r.levelname == "WARNING"]


def test_what_belongs_to_the_whole_frame_is_left_alone(pics, caplog):
    _write(pics / "b", "http:\n  port: 1\nmqtt:\n  password: hunter2\n"
                       "slideshow:\n  recent_days: 1\n  interval: 5\n")
    base = _base(pics)
    view = FolderConfig().view(base, str(pics / "b"))
    assert view.config.http is base.http and base.http.port == 9000
    assert view.config.slideshow.recent_days == 7
    assert view.config.slideshow.interval == 5
    assert "http.port" in caplog.text and "slideshow.recent_days" in caplog.text
    assert "hunter2" not in caplog.text


@pytest.mark.parametrize("text", [
    "", "[1, 2]", "a: [", "\x00", "viewer: 3", "viewer:", "nonsense:\n  x: 1",
    "slideshow:\n  interval: soon", "slideshow:\n  interval:", "viewer:\n  fit: sideways",
    "viewer:\n  nothing: 1", "viewer:\n  overlay_image: /etc/passwd", "1: 2", "slideshow:\n  order: sideways", "slideshow:\n  order: [name]", "viewer:\n  2: 3",
])
def test_a_mistake_in_the_file_changes_nothing(pics, text):
    _write(pics / "b", text)
    base = _base(pics)
    assert FolderConfig().view(base, str(pics / "b")).config.as_dict() == base.as_dict()


# -- the running frame -----------------------------------------------------

@pytest.fixture
def frame(pics, tmp_path):
    cfg = _base(pics)
    cfg.display.backend = "headless"
    cfg.library.database = str(tmp_path / "library.db3")
    cfg.library.deleted_folder = str(tmp_path / "deleted")
    cfg.source_path = str(tmp_path / "main.yaml")
    cfg.save()
    frame = PicFrame(cfg)
    frame.setup()
    frame.scanner.scan()
    frame.playlist.refresh()
    yield frame
    frame.shutdown()


async def _settle(frame):
    """Let the look-ahead finish before this test's event loop goes away."""
    if frame.loader._pending is not None:
        await asyncio.wait([frame.loader._pending])


def _show(frame, path):
    async def main():
        await frame._jump({"path": str(path)})
        await _settle(frame)
    asyncio.run(main())
    assert frame.current[0].path == str(path)


@needs_gl
def test_settings_follow_the_picture_on_screen(frame, pics):
    _write(pics / "a", "slideshow:\n  interval: 30\n  transition: fade\n"
                       "viewer:\n  show_clock: true\n  fit: contain\ndisplay:\n  brightness: 0.5\n")
    _write(pics / "a/deep", "slideshow:\n  interval: 10\n")

    _show(frame, pics / "a/deep/one.jpg")
    state = frame.state()
    assert (state.interval, state.slide_length, state.show_clock) == (10, 10, True)
    assert state.current["shown_as"] == "contain"
    assert frame.renderer.brightness == 0.5
    assert state.folder_settings["files"] == ["a/config.yaml", "a/deep/config.yaml"]
    assert state.unsaved_changes is False

    _show(frame, pics / "a/two.jpg")
    assert frame.state().interval == 30

    _show(frame, pics / "b/three.jpg")
    after = frame.state()
    assert (after.interval, after.show_clock, after.brightness) == (100, False, 1.0)
    assert after.folder_settings["files"] == []
    assert after.folder_settings["serial"] > state.folder_settings["serial"]
    assert frame.config is frame.base_config


@needs_gl
def test_global_changes_go_to_the_main_file_and_local_ones_to_the_folder(frame, pics):
    _write(pics / "a", "slideshow:\n  interval: 30\n")
    _show(frame, pics / "a/two.jpg")

    frame._apply_setting("slideshow.interval", 20)       # the global column, HA, MQTT
    assert frame.config.slideshow.interval == 30, "the folder's still decides on screen"
    assert frame.base_config.slideshow.interval == 20
    assert frame.state().unsaved_changes is True

    frame.set_filters({"subfolder": "a"})
    frame.set_folder_setting("slideshow.interval", 25)   # the local column
    assert frame.config.slideshow.interval == 25, "at once"
    assert frame.state().folder_settings["local"]["pending"] == 1
    assert (pics / "a/config.yaml").read_text() == "slideshow:\n  interval: 30\n"
    assert frame.save_folder_settings() == "a/config.yaml"
    assert (pics / "a/config.yaml").read_text() == "slideshow:\n  interval: 25.0\n"
    assert frame.state().folder_settings["local"]["pending"] == 0
    frame.save_config()

    _show(frame, pics / "b/three.jpg")
    assert frame.config.slideshow.interval == 20
    _show(frame, pics / "a/two.jpg")
    assert frame.config.slideshow.interval == 25
    assert Config.from_file(frame.base_config.source_path).slideshow.interval == 20

    frame.set_folder_setting("slideshow.interval", 5)
    frame._reload_config()                               # back to what the files say
    assert frame.config.slideshow.interval == 25


@needs_gl
def test_a_picture_prepared_before_its_file_changed_is_prepared_again(frame, pics):
    async def main():
        await frame._jump({"path": str(pics / "b/three.jpg")})
        upcoming = frame.playlist.peek()
        assert frame.loader.prefetched_for([r.as_meta() for r in upcoming])
        _write(pics, "viewer:\n  fit: blur\n")
        await frame._advance()
        assert [r.id for r in frame.current] == [r.id for r in upcoming]
        assert frame.state().current["shown_as"] == "blur"
        await _settle(frame)
    asyncio.run(main())


@needs_gl
def test_the_settings_page_shows_the_folders_values(frame, pics):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from picframe3.control.http import HttpServer

    _write(pics / "a", "slideshow:\n  interval: 30\n")
    _show(frame, pics / "a/two.jpg")
    client = TestClient(HttpServer(frame, frame.config.http).api,
                        base_url="http://127.0.0.1:9000")
    page = client.get("/api/config/schema").json()
    by_key = {f["key"]: f for s in page["sections"] for f in s["fields"]}
    assert by_key["slideshow.interval"]["value"] == 100, "the global column: the main one"
    assert by_key["slideshow.interval"]["folder_file"] == "a/config.yaml"
    assert by_key["viewer.fit"]["folder_file"] is None
    pacing = next(j for j in page["jobs"] if "slideshow.interval" in j["fields"])
    assert "100" in pacing["state"]
    assert page["local"]["available"] and page["local"]["file"] == "config.yaml", \
        "no folder selected: the top picture folder"
    assert page["local"]["values"] == {}

    frame.set_filters({"subfolder": "a"})
    page = client.get("/api/config/schema").json()
    assert page["local"]["file"] == "a/config.yaml" and page["local"]["name"] == "a"
    assert page["local"]["values"] == page["local"]["saved"] == {"slideshow.interval": 30}


@needs_gl
def test_portrait_pairs_can_be_switched_on_for_one_folder(tmp_path):
    root = tmp_path / "up"
    for name in ("a/1", "a/2", "b/3", "b/4"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (200, 320)).save(root / f"{name}.jpg")
    _write(root / "a", "slideshow:\n  portrait_pairs: true\n")
    cfg = _base(root)
    cfg.display.backend = "headless"
    cfg.slideshow.order = "name"
    cfg.library.database = str(tmp_path / "library.db3")
    cfg.library.deleted_folder = str(tmp_path / "deleted")
    frame = PicFrame(cfg)
    frame.setup()
    try:
        frame.scanner.scan()
        frame.playlist.refresh()
        groups = [[os.path.relpath(r.path, root) for r in frame.playlist.next()]
                  for _ in range(3)]
    finally:
        frame.shutdown()
    assert groups == [["a/1.jpg", "a/2.jpg"], ["b/3.jpg"], ["b/4.jpg"]]


# -- the order follows the selected folder ---------------------------------

@needs_gl
def test_the_order_follows_the_selected_folder(frame, pics):
    _write(pics / "a", "slideshow:\n  order: date_desc\n")
    frame._apply_setting("slideshow.order", "least_played")      # the main one
    _show(frame, pics / "a/two.jpg")
    assert frame.playlist.order == "least_played", "a picture in it is not enough"

    frame.set_filters({"subfolder": "a"})
    assert frame.playlist.order == frame.config.slideshow.order == "date_desc"
    assert frame.setting_sources()["slideshow.order"] == "a/config.yaml"
    frame.set_filters({"subfolder": "a/deep"})                   # from the one above
    assert frame.playlist.order == "date_desc"
    frame.set_filters({"subfolder": str(pics / "a")})            # the settings page's way
    assert frame.playlist.order == "date_desc"

    # Neither Save nor the remembered order takes the folder's for the main one.
    frame.save_config()
    assert Config.from_file(frame.base_config.source_path).slideshow.order == "least_played"
    assert frame.library.get_state("playlist_order")["order"] == "least_played"
    frame._reload_config()
    assert frame.playlist.order == "date_desc"

    frame.set_filters({"subfolder": "b"})
    assert frame.playlist.order == frame.config.slideshow.order == "least_played"
    frame._apply_setting("library.subfolder", "a")
    assert frame.playlist.order == "date_desc"
    frame.set_filters({"reset": True})
    assert frame.playlist.order == "least_played"


@needs_gl
def test_an_order_picked_while_a_folder_decides_is_the_main_one(frame, pics):
    _write(pics / "a", "slideshow:\n  order: name\n")
    frame.set_filters({"subfolder": "a"})
    frame._apply_setting("slideshow.order", "date_asc")     # Home Assistant, say
    assert frame.playlist.order == "name", "the folder's file still decides"
    frame.set_filters({"subfolder": ""})
    assert frame.playlist.order == "date_asc"
    assert frame.library.get_state("playlist_order")["order"] == "date_asc"
    frame.set_filters({"subfolder": "a"})
    assert frame.playlist.order == "name"
    frame.set_folder_setting("slideshow.order", "date_desc")  # the local column
    assert frame.playlist.order == "date_desc"


@needs_gl
def test_an_order_edited_in_the_file_is_used_from_the_next_picture(frame, pics):
    frame.set_filters({"subfolder": "a"})
    assert frame.playlist.order == "shuffle"
    _write(pics / "a", "slideshow:\n  order: name\n")
    _show(frame, pics / "a/two.jpg")
    assert frame.playlist.order == "name"


@needs_gl
def test_a_restart_with_a_folder_selected_starts_in_its_order(frame, pics):
    _write(pics / "b", "slideshow:\n  order: name\n")
    frame.set_filters({"subfolder": "b"})
    again = PicFrame(Config.from_file(frame.base_config.source_path))
    again.setup()
    try:
        assert again.playlist.order == "name"
        again.set_filters({"subfolder": ""})
        assert again.playlist.order == "shuffle"
    finally:
        again.shutdown()


def test_which_folder_is_selected(pics, tmp_path):
    root = str(pics)
    assert selected_folder([root], "") == root
    assert selected_folder([root], "a/deep/") == f"{root}/a/deep"
    assert selected_folder([root], "eep") == root               # text, not a folder
    assert selected_folder([root], "../") == root
    assert selected_folder([root, str(tmp_path / "other")], "") is None
    assert selected_folder([str(tmp_path / "other"), root], "b") == f"{root}/b"


# -- the selected folder, on the settings page -----------------------------

def _restart(frame):
    again = PicFrame(Config.from_file(frame.base_config.source_path))
    again.setup()
    try:
        assert again.config.library.subfolder == again.playlist.filters.subfolder
        return again.config.library.subfolder
    finally:
        again.shutdown()


@needs_gl
def test_the_setting_names_the_folder_still_selected_after_a_restart(frame):
    frame.set_filters({"subfolder": "a"})
    assert _restart(frame) == "a"
    frame._apply_setting("library.subfolder", "b")        # from the card
    assert _restart(frame) == "b"
    frame._apply_setting("library.subfolder", "")
    assert _restart(frame) == ""


@needs_gl
def test_clearing_a_folder_that_was_saved_lasts_through_a_restart(frame):
    frame.set_filters({"subfolder": "a"})
    frame.save_config()
    frame.set_filters({"reset": True})
    assert _restart(frame) == ""


@needs_gl
def test_a_folder_edited_into_the_file_wins(frame):
    frame.set_filters({"subfolder": "a"})
    path = frame.base_config.source_path
    edited = Config.from_file(path)
    edited.library.subfolder = "b"
    edited.save(path)
    assert _restart(frame) == "b"


@needs_gl
def test_a_reload_keeps_the_selected_folder_unless_the_file_changed(frame):
    frame.set_filters({"subfolder": "a"})
    frame._reload_config()
    assert frame.playlist.filters.subfolder == frame.config.library.subfolder == "a"
    path = frame.base_config.source_path
    edited = Config.from_file(path)
    edited.library.subfolder = "b"
    edited.save(path)
    frame._reload_config()
    assert frame.playlist.filters.subfolder == frame.config.library.subfolder == "b"
