"""A config.yaml in the picture folders: settings for the pictures in them."""

import asyncio
import json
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
    "viewer:\n  nothing: 1", "viewer:\n  overlay_image: /etc/passwd", "1: 2",
    "slideshow:\n  order: sideways", "slideshow:\n  order: [name]", "viewer:\n  2: 3",
    "display:\n  background: [0, 0]", "display:\n  background: [.nan, 0, 0, 1]",
    "viewer:\n  mat_outer_color: [1]",
])
def test_a_mistake_in_the_file_changes_nothing(pics, text):
    _write(pics / "b", text)
    base = _base(pics)
    assert FolderConfig().view(base, str(pics / "b")).config.as_dict() == base.as_dict()


def test_a_mistake_is_one_warning_not_one_per_picture(pics, caplog):
    _write(pics / "b", "viewer:\n  nothing: 1\n")
    base, folders = _base(pics), FolderConfig()
    for _ in range(3):
        folders.view(base, str(pics / "b"))
    assert caplog.text.count("viewer.nothing") == 1


def test_the_main_file_inside_a_picture_folder_is_not_read_twice(pics):
    base = _base(pics)
    base.save(str(pics / "config.yaml"))
    base.slideshow.interval = 7.0                 # changed since, not saved
    view = FolderConfig().view(base, str(pics / "a"))
    assert view.config is base and view.files == []


def test_leaving_a_folder_puts_the_language_of_dates_back(monkeypatch):
    import locale

    from picframe3 import config
    from picframe3.gfx import textstyle

    now = ["C"]

    def setlocale(_category, name=None):
        if name == "xx_XX":
            raise locale.Error
        now[0] = name or now[0]
        return now[0]

    monkeypatch.setattr(locale, "setlocale", setlocale)
    monkeypatch.setattr(config, "_original_time_locale", None)
    before = textstyle._han_region
    try:
        config.set_time_locale("zh_TW")
        assert now == ["zh_TW"] and textstyle._han_region != before
        config.set_time_locale("de_DE")
        config.set_time_locale("")
        assert now == ["C"] and textstyle._han_region == before
    finally:
        textstyle.set_han_region("")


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

    frame.set_filters({"subfolder": "a"})
    frame._config_dirty = False
    frame.set_folder_setting("slideshow.interval", 20)   # the page's local column
    assert frame.config.slideshow.interval == 20
    assert frame.state().unsaved_changes is False
    frame._apply_setting("viewer.text_size", 50)         # the main file's
    assert frame.state().unsaved_changes is True
    frame.save_config()

    _show(frame, pics / "b/three.jpg")
    assert (frame.config.slideshow.interval, frame.config.viewer.text_size) == (100, 50)
    _show(frame, pics / "a/two.jpg")
    assert (frame.config.slideshow.interval, frame.config.viewer.text_size) == (20, 50)

    saved = Config.from_file(frame.base_config.source_path)
    assert (saved.slideshow.interval, saved.viewer.text_size) == (100, 50)
    assert (pics / "a/config.yaml").read_text() == "slideshow:\n  interval: 30\n"

    frame._reload_config()                               # back to what the files say
    assert frame.config.slideshow.interval == 30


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
    assert by_key["slideshow.interval"]["value"] == 100, "the main file's"
    assert by_key["slideshow.interval"]["folder_file"] == "a/config.yaml"
    assert by_key["viewer.fit"]["folder_file"] is None
    pacing = next(j for j in page["jobs"] if "slideshow.interval" in j["fields"])
    assert "30" not in pacing["state"]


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
    frame._apply_setting("slideshow.order", "date_asc")
    assert frame.playlist.order == "name"
    frame.set_filters({"subfolder": ""})
    assert frame.playlist.order == "date_asc"
    assert frame.library.get_state("playlist_order")["order"] == "date_asc"
    frame.set_filters({"subfolder": "a"})
    assert frame.playlist.order == "name"
    frame.set_folder_setting("slideshow.order", "date_desc")
    assert frame.playlist.order == "date_desc"
    frame.set_filters({"subfolder": ""})
    assert frame.playlist.order == "date_asc"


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


# -- fitting in with the rest of the frame ---------------------------------

@needs_gl
def test_a_restart_in_a_folder_carries_on_where_it_stopped(tmp_path):
    root = tmp_path / "many"
    (root / "a").mkdir(parents=True)
    for i in range(6):
        Image.new("RGB", (320, 200)).save(root / f"a/{i}.jpg")
    _write(root / "a", "slideshow:\n  order: name\n")
    cfg = _base(root)
    cfg.display.backend = "headless"
    cfg.library.database = str(tmp_path / "library.db3")
    cfg.library.deleted_folder = str(tmp_path / "deleted")
    cfg.source_path = str(tmp_path / "main.yaml")
    cfg.save()
    frame = PicFrame(cfg)
    frame.setup()
    frame.scanner.scan()
    frame.set_filters({"subfolder": "a"})
    for _ in range(4):
        shown = frame.playlist.next()
    frame.shutdown()
    assert os.path.basename(shown[0].path) == "3.jpg"

    again = PicFrame(Config.from_file(cfg.source_path))
    again.setup()
    try:                                    # the picture that was up comes first
        assert os.path.basename(again.playlist.next()[0].path) == "3.jpg"
    finally:
        again.shutdown()


@needs_gl
def test_keys_and_buttons_change_the_main_settings(frame, pics):
    from picframe3.events import Action, Command

    _write(pics / "a", "viewer:\n  show_clock: true\ndisplay:\n  brightness: 0.5\n")
    _show(frame, pics / "a/two.jpg")
    asyncio.run(frame.handle(Command(Action.CLOCK_TOGGLE)))
    asyncio.run(frame.handle(Command(Action.BRIGHTNESS, {"value": 0.25})))
    assert frame.state().unsaved_changes is True
    assert (frame.renderer.brightness, frame.config.viewer.show_clock) == (0.5, True)
    _show(frame, pics / "b/three.jpg")
    assert (frame.renderer.brightness, frame.config.viewer.show_clock) == (0.25, True)
    _show(frame, pics / "a/two.jpg")
    assert (frame.renderer.brightness, frame.config.viewer.show_clock) == (0.5, True)


@needs_gl
def test_a_dark_screen_stays_dark_in_a_folder_with_a_brightness(frame, pics):
    _write(pics / "a", "display:\n  brightness: 0.5\n")
    _show(frame, pics / "b/three.jpg")
    frame.set_display(False)
    dark = frame.renderer.brightness
    _show(frame, pics / "a/two.jpg")
    assert frame.renderer.brightness == dark


@needs_gl
def test_two_folders_pair_only_when_both_allow_it(frame, pics):
    from types import SimpleNamespace

    _write(pics / "a", "slideshow:\n  portrait_pairs: true\n")
    a, b = str(pics / "a"), str(pics / "b")
    frame.playlist._ids = [1, 2]
    frame.playlist._pairable = {1: a, 2: b}
    frame.playlist.library = SimpleNamespace(get=lambda _id: None)
    try:
        assert frame.playlist._partner_index(0) is None
        _write(pics / "b", "slideshow:\n  portrait_pairs: true\n")
        assert frame.playlist._partner_index(0) == 1
        _write(pics / "b", "slideshow:\n  portrait_pairs: true\n"
                           "  portrait_pairs_same_folder: true\n")
        assert frame.playlist._partner_index(0) is None
    finally:
        frame.playlist.library = frame.library


@needs_gl
def test_a_usb_stick_can_bring_its_own_settings(frame, pics, tmp_path):
    stick = tmp_path / "usb"
    (stick / "trip").mkdir(parents=True)
    Image.new("RGB", (320, 200)).save(stick / "trip/one.jpg")
    _write(stick, "slideshow:\n  order: name\n  interval: 7\n")
    frame.base_config.library.usb_stick = True
    frame.usb_mount, frame._is_mounted = str(stick), lambda _path: True
    frame.scanner.roots = frame.picture_roots()
    frame.scanner.scan()
    assert frame._apply_usb_scope()
    assert frame.playlist.order == "name"
    _show(frame, stick / "trip/one.jpg")
    assert frame.config.slideshow.interval == 7
    assert frame.state().folder_settings["files"] == ["config.yaml"]

    frame._is_mounted = lambda _path: False
    assert frame._apply_usb_scope()
    assert frame.playlist.order == "shuffle"


@needs_gl
def test_an_assistant_is_told_a_folder_keeps_its_own_value(frame, pics, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from picframe3.control.http import HttpServer

    frame.config.mcp.enabled = True
    _write(pics / "a", "slideshow:\n  interval: 30\n")
    _show(frame, pics / "a/two.jpg")

    def submit(command):
        frame._apply_setting(command.payload["key"], command.payload["value"])
        return True

    monkeypatch.setattr(frame.bus, "submit", submit)
    client = TestClient(HttpServer(frame, frame.config.http).api,
                        base_url="http://127.0.0.1:9000")
    reply = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "change_setting", "arguments": {
            "key": "slideshow.interval", "value": 12, "save": True}}}).json()
    answer = json.loads(reply["result"]["content"][0]["text"])
    assert answer["saved"] is True and answer["value"] == 12
    assert "a/config.yaml" in answer["note"]
    assert Config.from_file(frame.base_config.source_path).slideshow.interval == 12
    assert frame.config.slideshow.interval == 30


# -- settings upstream added in 3.42 to 3.46 -------------------------------------

@needs_gl
def test_the_boxes_behind_the_text_and_spread_pairs_follow_the_folder(frame, pics, monkeypatch):
    from picframe3.gfx import overlays

    _write(pics / "b", "viewer:\n  text_background: box\n  clock_background: box\n"
                       "  text_scrim: 0.8\n  mat_spread_pairs: true\n  show_clock: true\n")
    drawn = {}
    for name in ("info_bar", "clock"):
        real = getattr(overlays, name)

        def spy(*args, _real=real, _name=name, **kw):
            drawn[_name] = kw
            return _real(*args, **kw)
        monkeypatch.setattr(overlays, name, spy)

    _show(frame, pics / "b/three.jpg")
    frame._build_info_overlay(frame.current)
    assert drawn["info_bar"]["background"] == "box"
    assert drawn["info_bar"]["scrim_opacity"] == 0.8
    assert frame._prepare_options().mat_style.spread_pairs is True
    _show(frame, pics / "a/two.jpg")
    frame._build_info_overlay(frame.current)
    assert drawn["info_bar"]["background"] == "gradient"
    assert frame._prepare_options().mat_style.spread_pairs is False


def test_a_backup_holds_the_main_settings_and_the_folders_files(pics, tmp_path):
    """The picture folder's copy brings each config.yaml; the zip has the main one."""
    from picframe3 import backup

    _write(pics / "b", "slideshow:\n  interval: 5\n")
    base = _base(pics)
    base.save(str(tmp_path / "main.yaml"))
    view = FolderConfig().view(base, str(pics / "b"))
    assert view.config.slideshow.interval == 5
    assert "interval: 100" in backup._config_text(view.config)
    walked = {path for path, _ in backup._walk(str(pics), follow=False, skip=set())}
    assert "b/config.yaml" in walked
