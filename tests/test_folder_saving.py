"""Saving a folder's own config.yaml from the settings page's local column."""

import os

import pytest
import yaml
from conftest import needs_gl
from PIL import Image

from picframe3 import uischema
from picframe3.app import PicFrame
from picframe3.config import Config
from picframe3.events import Action, Command
from picframe3.folder_config import UNSET, FolderConfig


@pytest.fixture
def pics(tmp_path):
    root = tmp_path / "pics"
    for name in ("2019/Maui/one", "2019/Maui/Darrens phone/two", "2019/Maui/Darrens phone/edits/three",
                 "2024/four"):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (320, 200), (90, 120, 60)).save(root / f"{name}.jpg")
    return root


def _base(root) -> Config:
    cfg = Config()
    cfg.library.picture_folders = [str(root)]
    cfg.slideshow.interval = 100.0
    return cfg


def _read(path):
    return yaml.safe_load(path.read_text())


# -- the file ---------------------------------------------------------------

def test_saving_writes_the_set_values_and_keeps_what_the_page_cannot_show(pics):
    maui = pics / "2019" / "Maui"
    (maui / "config.yaml").write_text(
        "# a comment that does not survive\n"
        "slideshow:\n  interval: 30\n  transition_time: 4\n"
        "viewer:\n  mat_tolerance: -1\n  show_text: [title]\n"
        "mqtt:\n  host: elsewhere\n")
    base, folders = _base(pics), FolderConfig()
    path = str(maui / "config.yaml")
    folders.edit(path, "slideshow.interval", 45.0)
    folders.edit(path, "viewer.show_text", UNSET)
    folders.edit(path, "viewer.text_size", 60)
    assert folders.local(path, base)["slideshow.interval"] == 45.0
    assert folders.own(path, base)["slideshow.interval"] == 30.0

    assert folders.save(path, base, uischema.local_keys()) is True
    assert _read(maui / "config.yaml") == {
        "slideshow": {"interval": 45.0, "transition_time": 4.0},
        "viewer": {"mat_tolerance": -1, "text_size": 60},
        "mqtt": {"host": "elsewhere"},
    }, "set values written, the unset one gone, the rest kept"
    assert "comment" not in (maui / "config.yaml").read_text()
    assert folders.pending(path, base) == {}
    assert folders.view(base, str(maui)).config.slideshow.interval == 45.0


def test_a_file_left_empty_is_removed_and_a_new_one_is_made(pics):
    base, folders = _base(pics), FolderConfig()
    path = str(pics / "2024" / "config.yaml")
    folders.edit(path, "slideshow.interval", 12.0)
    assert folders.view(base, str(pics / "2024")).config.slideshow.interval == 12.0, \
        "an edit for a file not written yet already applies"
    assert folders.save(path, base, uischema.local_keys()) is True
    assert _read(pics / "2024" / "config.yaml") == {"slideshow": {"interval": 12.0}}
    folders.edit(path, "slideshow.interval", UNSET)
    assert folders.save(path, base, uischema.local_keys()) is False
    assert not os.path.exists(path)


def test_a_file_that_cannot_be_read_is_not_overwritten(pics):
    base, folders = _base(pics), FolderConfig()
    for text in ("slideshow: [unclosed\n", "- just\n- a list\n"):
        (pics / "2024" / "config.yaml").write_text(text)
        path = str(pics / "2024" / "config.yaml")
        folders.edit(path, "slideshow.interval", 12.0)
        with pytest.raises(ValueError, match="fix or delete it first"):
            folders.save(path, base, uischema.local_keys())
        assert (pics / "2024" / "config.yaml").read_text() == text


def test_the_main_file_is_never_written_as_a_folder_file(pics):
    base, folders = _base(pics), FolderConfig()
    base.source_path = str(pics / "config.yaml")
    base.save()
    before = (pics / "config.yaml").read_text()
    with pytest.raises(ValueError, match="main configuration"):
        folders.save(str(pics / "config.yaml"), base, uischema.local_keys())
    assert (pics / "config.yaml").read_text() == before


def test_an_edit_on_disk_throws_away_the_unsaved_ones(pics):
    base, folders = _base(pics), FolderConfig()
    maui = pics / "2019" / "Maui"
    (maui / "config.yaml").write_text("slideshow:\n  interval: 30\n")
    path = str(maui / "config.yaml")
    assert folders.local(path, base) == {"slideshow.interval": 30.0}
    folders.edit(path, "slideshow.interval", 45.0)
    (maui / "config.yaml").write_text("slideshow:\n  interval: 31\n  transition_time: 2\n")
    os.utime(path, ns=(1, 1))                   # a different time, whatever the clock
    assert folders.local(path, base) == {"slideshow.interval": 31.0,
                                         "slideshow.transition_time": 2.0}


def test_settings_set_deeper_down_are_found(pics):
    base, folders = _base(pics), FolderConfig()
    maui = pics / "2019" / "Maui"
    (maui / "Darrens phone" / "config.yaml").write_text("slideshow:\n  interval: 10\n")
    (maui / "Darrens phone" / "edits" / "config.yaml").write_text(
        "slideshow:\n  interval: 5\nviewer:\n  fit: blur\n")
    known = [str(maui), str(maui / "Darrens phone" / "edits"), str(pics / "2024")]
    below = folders.overrides_below(str(maui), base, known)
    assert below == {
        "slideshow.interval": [("Darrens phone", 10.0), ("Darrens phone/edits", 5.0)],
        "viewer.fit": [("Darrens phone/edits", "blur")],
    }, "the folder between them counts too, though no picture is in it"
    assert folders.overrides_below(str(pics / "2024"), base, known) == {}


def test_the_local_settings_are_the_cards_and_their_more_rows():
    from picframe3.folder_config import FOLDER_KEYS

    keys = uischema.local_keys()
    for key in ("slideshow.interval", "slideshow.order", "slideshow.1_of_N",
                "viewer.fit", "viewer.fit_choices", "viewer.mat_style", "viewer.show_text",
                "slideshow.video_mute", "display.brightness", "slideshow.transition_choices",
                "display.background", "viewer.folder_alias_subfolders",
                # the "More in ..." rows of Pacing and Framing
                "viewer.mat_tolerance", "viewer.blur_amount", "viewer.clock_position",
                "viewer.font", "slideshow.kenburns_zoom", "slideshow.portrait_pairs"):
        assert key in keys, key
    for key in ("viewer.max_decode_megapixels", "viewer.shrink_oversized",   # the Pi's memory
                "slideshow.recent_days", "slideshow.shuffle", "viewer.no_files_img",
                "display.rotate", "library.subfolder", "mqtt.host"):
        assert key not in keys, key
    assert {k for k in FOLDER_KEYS if k.split(".")[0] in ("slideshow", "viewer")} - keys == {
        "viewer.max_decode_megapixels", "viewer.shrink_oversized"}, "everything else of theirs"
    fields = {f["key"]: f for s in uischema.schema(Config())["sections"] for f in s["fields"]}
    assert fields["viewer.blur_amount"]["local_ok"]
    assert not fields["viewer.max_decode_megapixels"]["local_ok"]


# -- the frame --------------------------------------------------------------

@pytest.fixture
def frame(pics, tmp_path):
    cfg = _base(pics)
    cfg.display.backend = "headless"
    cfg.library.database = str(tmp_path / "library.db3")
    cfg.library.deleted_folder = str(tmp_path / "deleted")
    cfg.library.folder_aliases = {"2019 Maui": "2019/Maui"}
    cfg.source_path = str(tmp_path / "main.yaml")
    cfg.save()
    frame = PicFrame(cfg)
    frame.setup()
    frame.scanner.scan()
    frame.playlist.refresh()
    yield frame
    frame.shutdown()


@needs_gl
def test_where_local_values_go_in_folder_and_alias_mode(frame, pics):
    target = frame.local_target()
    assert target["available"] and target["name"] == "the top picture folder"
    assert target["file"] == "config.yaml"

    frame.set_filters({"subfolder": "2019/Maui/Darrens phone"})
    target = frame.local_target()
    assert (target["name"], target["file"]) == (
        "2019/Maui/Darrens phone", "2019/Maui/Darrens phone/config.yaml")

    frame.set_filters({"subfolder": "phone"})       # free text, not a folder
    assert not frame.local_target()["available"]
    assert "not one folder" in frame.local_target()["reason"]

    frame._apply_setting("library.use_only_folder_aliases", True)
    frame.set_filters({"subfolder": ""})
    assert not frame.local_target()["available"], "no alias picked"
    assert "folder alias" in frame.local_target()["reason"]
    frame.set_filters({"subfolder": "2019/Maui"})
    target = frame.local_target()
    assert (target["mode"], target["name"], target["file"]) == (
        "alias", "2019 Maui", "2019/Maui/config.yaml")


@needs_gl
def test_a_local_change_arrives_as_set_config_with_a_scope(frame, pics):
    import asyncio

    frame.set_filters({"subfolder": "2019/Maui"})
    frame._config_dirty = False             # the folder picked is the main file's

    async def main():
        await frame.handle(Command(Action.SET_CONFIG, {
            "key": "viewer.text_size", "value": 70, "scope": "folder"}))
        await frame.handle(Command(Action.SET_CONFIG, {
            "key": "viewer.max_decode_megapixels", "value": 400, "scope": "folder"}))
        await frame.handle(Command(Action.SET_CONFIG, {
            "key": "slideshow.interval", "value": "soon", "scope": "folder"}))
    asyncio.run(main())
    path = str(pics / "2019" / "Maui" / "config.yaml")
    assert frame.folders.pending(path, frame.base_config) == {"viewer.text_size": 70}, \
        "not a local setting, and not a number: both refused"
    assert frame.base_config.viewer.text_size != 70
    assert frame.state().unsaved_changes is False


@needs_gl
def test_the_page_is_told_what_deeper_folders_set(frame, pics):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from picframe3.control.http import HttpServer

    maui = pics / "2019" / "Maui"
    (maui / "config.yaml").write_text("slideshow:\n  interval: 30\n")
    (maui / "Darrens phone" / "config.yaml").write_text("slideshow:\n  interval: 10\n")
    frame.set_filters({"subfolder": "2019/Maui"})
    client = TestClient(HttpServer(frame, frame.config.http).api,
                        base_url="http://127.0.0.1:9000")
    local = client.get("/api/config/schema").json()["local"]
    assert local["values"] == {"slideshow.interval": 30}
    assert local["deeper"] == {"slideshow.interval": [{"folder": "Darrens phone", "value": 10}]}

    # As the page sends them; the test frame has no command loop running.
    import asyncio

    from picframe3.events import Command as Cmd
    for body in ({"action": "set_config", "key": "slideshow.interval", "value": None,
                  "scope": "folder"},
                 {"action": "set_config", "key": "viewer.fit", "value": "blur",
                  "scope": "folder"}):
        asyncio.run(frame.handle(Cmd.parse(body, source="http")))
    reply = client.post("/api/config/folder")
    assert reply.status_code == 200 and reply.json()["file"] == "2019/Maui/config.yaml"
    assert _read(maui / "config.yaml") == {"viewer": {"fit": "blur"}}

    frame.set_filters({"subfolder": "phone"})
    reply = client.post("/api/config/folder")
    assert reply.status_code == 409 and "not one folder" in reply.json()["detail"]


@needs_gl
def test_a_folder_that_cannot_be_written_says_so(frame, pics):
    pytest.importorskip("fastapi")
    if os.geteuid() == 0:
        pytest.skip("root can write anywhere")
    from fastapi.testclient import TestClient

    from picframe3.control.http import HttpServer

    folder = pics / "2024"
    frame.set_filters({"subfolder": "2024"})
    frame.set_folder_setting("slideshow.interval", 12)
    folder.chmod(0o555)
    try:
        client = TestClient(HttpServer(frame, frame.config.http).api,
                            base_url="http://127.0.0.1:9000")
        reply = client.post("/api/config/folder")
    finally:
        folder.chmod(0o755)
    assert reply.status_code == 500 and "cannot write" in reply.json()["detail"]
    path = str(folder / "config.yaml")
    assert frame.folders.pending(path, frame.base_config) == {"slideshow.interval": 12.0}, \
        "nothing was written, so nothing is lost"
    assert os.listdir(folder) == ["four.jpg"]


def test_edits_made_before_the_first_read_are_kept(pics):
    base, folders = _base(pics), FolderConfig()
    (pics / "2024" / "config.yaml").write_text("slideshow:\n  interval: 30\n")
    path = str(pics / "2024" / "config.yaml")
    folders.edit(path, "slideshow.interval", 45.0)
    assert folders.local(path, base) == {"slideshow.interval": 45.0}
    folders.edit(path, "slideshow.interval", 30.0)
    assert folders.pending(path, base) == {}, "back to what the file says"


def test_saving_nothing_leaves_the_file_and_its_comments_alone(pics):
    base, folders = _base(pics), FolderConfig()
    file = pics / "2024" / "config.yaml"
    file.write_text("# mine\nslideshow:\n  interval: 30\n")
    assert folders.save(str(file), base, uischema.local_keys()) is True
    folders.edit(str(file), "slideshow.interval", 30.0)
    assert folders.save(str(file), base, uischema.local_keys()) is True
    assert file.read_text().startswith("# mine")


def test_a_file_edited_meanwhile_is_not_written_over(pics):
    base, folders = _base(pics), FolderConfig()
    file = pics / "2024" / "config.yaml"
    file.write_text("slideshow:\n  interval: 30\n")
    folders.local(str(file), base)
    folders.edit(str(file), "slideshow.interval", 45.0)
    file.write_text("slideshow:\n  interval: 31\n")
    os.utime(file, ns=(1, 1))
    with pytest.raises(ValueError, match="in the meantime"):
        folders.save(str(file), base, uischema.local_keys())
    assert file.read_text() == "slideshow:\n  interval: 31\n"


@needs_gl
def test_a_global_change_leaves_the_folders_value_on_screen(frame, pics):
    import asyncio

    (pics / "config.yaml").write_text(
        "slideshow:\n  interval: 30\nviewer:\n  show_clock: true\ndisplay:\n  brightness: 0.5\n")

    async def main():
        await frame._jump({"path": str(pics / "2024" / "four.jpg")})
        assert frame.renderer.brightness == 0.5
        for action, payload in ((Action.SET_CONFIG, {"key": "slideshow.interval", "value": 77}),
                                (Action.SET_CONFIG, {"key": "display.brightness", "value": 0.9}),
                                (Action.CLOCK_TOGGLE, {})):
            await frame.handle(Command(action, payload))
        assert frame.base_config.display.brightness == 0.9
        await frame.handle(Command(Action.BRIGHTNESS, {"value": 0.8}))
        if frame.loader._pending is not None:
            await asyncio.wait([frame.loader._pending])
    asyncio.run(main())
    assert (frame.config.slideshow.interval, frame.config.viewer.show_clock,
            frame.config.display.brightness, frame.renderer.brightness) == (30, True, 0.5, 0.5)
    assert frame.state().unsaved_changes is True
    frame.save_config()
    saved = Config.from_file(frame.base_config.source_path)
    assert (saved.slideshow.interval, saved.viewer.show_clock,
            saved.display.brightness) == (77, True, 0.8)


@needs_gl
def test_a_local_brightness_is_on_screen_and_not_the_main_one(frame, pics):
    frame.set_folder_setting("display.brightness", 0.4)     # nothing selected: the top folder
    frame.use_settings_for([frame.library.by_path(str(pics / "2024" / "four.jpg"))])
    assert frame.renderer.brightness == 0.4
    assert frame.base_config.display.brightness == 1.0
    assert frame.state().folder_settings["local"]["pending"] == 1
    frame._reload_config()                                   # Undo all
    assert frame.state().folder_settings["local"]["pending"] == 0
    assert frame.config.display.brightness == 1.0


@needs_gl
def test_values_no_folder_can_use_are_refused(frame, pics):
    before = frame.state().folder_settings["serial"]
    for key, value in (("slideshow.order", "sideways"), ("slideshow.paused", True),
                       ("viewer.no_files_img", "/etc/passwd"), ("mqtt.host", "x"),
                       ("viewer.overlay_image", "/etc/passwd"), ("", 1)):
        frame.set_folder_setting(key, value)
    summary = frame.state().folder_settings
    assert summary["local"]["pending"] == 0
    assert summary["serial"] > before, "the page is told to read them again"


@needs_gl
def test_the_main_file_is_no_folders_file(frame, pics):
    frame.base_config.source_path = str(pics / "config.yaml")
    target = frame.local_target()
    assert not target["available"] and "main configuration" in target["reason"]
