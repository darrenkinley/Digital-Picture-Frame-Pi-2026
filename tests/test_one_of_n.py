"""The order "1 of N": sorted, then one picture at random from every N in a row."""

import asyncio

import pytest
from conftest import needs_gl
from PIL import Image

from picframe3 import uischema
from picframe3.app import PicFrame
from picframe3.config import Config
from picframe3.library.db import Library
from picframe3.library.playlist import Filters, Playlist
from picframe3.library.scanner import Scanner


def _pictures(root, folder, count, size=(32, 20)):
    (root / folder).mkdir(parents=True, exist_ok=True)
    for i in range(count):
        Image.new("RGB", size, (i * 9 % 255, 80, 90)).save(root / folder / f"{i:03}.jpg")


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "pics"
    _pictures(root, "zq1", 10)
    _pictures(root, "zq2", 4)
    return root


@pytest.fixture
def library(root, tmp_path):
    lib = Library(str(tmp_path / "library.db3"))
    Scanner(lib, [str(root)]).scan()
    yield lib
    lib.close()


def _playlist(library, n=3, repeat=True, folder="/zq1", **more):
    return Playlist(library, order="1_of_N", one_of_n=n, one_of_n_repeat=repeat,
                    filters=Filters(subfolder=folder), **more)


def _take(playlist, count):
    return [int(playlist.next()[0].basename[:3]) for _ in range(count)]


def test_one_from_every_n_in_order(library):
    playlist = _playlist(library)
    seen = set()
    for _ in range(60):                         # 10 pictures: 3, 3, 3 and 1
        taken = _take(playlist, 4)
        assert [i // 3 for i in taken] == [0, 1, 2, 3]
        seen.update(taken)
    assert seen == set(range(10)), "every picture has a chance"
    assert playlist.size == 10


def test_one_of_one_is_everything_in_order(library):
    playlist = _playlist(library, n=1, folder="")
    assert _take(playlist, 14) == [*range(10), *range(4)]
    assert _take(playlist, 1) == [0]
    assert len(_take(_playlist(library, n=500), 3)) == 3


def test_peek_is_what_comes_next(library):
    playlist = _playlist(library)
    for _ in range(2):
        _take(playlist, 1)
        ahead = playlist.peek()
        playlist.refresh()                      # a scan finding nothing new
        assert playlist.next()[0].id == ahead[0].id
        playlist.previous()
        assert playlist.next()[0].id == ahead[0].id
    assert playlist.peek() == []


def test_a_changed_library_does_not_bring_back_what_was_dealt_with(library, root):
    playlist = _playlist(library)
    _take(playlist, 2)                          # 0-5 are dealt with
    Image.new("RGB", (32, 20)).save(root / "zq1" / "0000.jpg")
    (root / "zq1" / "005.jpg").unlink()
    Scanner(library, [str(root)], prune_max_fraction=1.0).scan()
    playlist.refresh()
    assert [i // 3 for i in _take(playlist, 2)] == [2, 3]


def test_a_picture_chosen_by_hand_is_an_extra(library):
    playlist = _playlist(library)
    _take(playlist, 1)
    last = library.by_path(library.get(playlist._sorted[9]).path)
    assert playlist.jump_to(last.id)[0].id == last.id
    playlist.refresh()
    assert [i // 3 for i in _take(playlist, 3)] == [1, 2, 3]


def test_it_carries_on_after_a_restart(library):
    _take(_playlist(library), 2)
    assert [i // 3 for i in _take(_playlist(library), 2)] == [2, 3]
    assert _take(_playlist(library), 1)[0] // 3 == 0, "stopped at the very end"
    assert _take(_playlist(library, n=2), 1)[0] < 2, "another N is another pass"
    _take(_playlist(library), 1)
    assert _take(_playlist(library, folder="/zq2"), 1)[0] < 3, "and so is another folder"


def test_changing_n_or_the_folder_starts_at_the_top(library):
    playlist = _playlist(library)
    _take(playlist, 2)
    playlist.set_one_of_n(3, False)             # the switch alone changes nothing
    assert _take(playlist, 1)[0] // 3 == 2
    playlist.set_one_of_n(5, True)
    assert [i // 5 for i in _take(playlist, 2)] == [0, 1]
    playlist.set_filters(Filters(subfolder="/zq2"))
    assert _take(playlist, 1)[0] < 4


@pytest.mark.parametrize("same_folder", [False, True])
def test_portrait_pairs_stay_in_order(root, library, same_folder):
    _pictures(root, "tall", 12, size=(20, 32))
    Scanner(library, [str(root)]).scan()
    playlist = _playlist(library, folder="/tall", portrait_pairs=True,
                         pairs_same_folder=same_folder)
    shown = [[int(r.basename[:3]) // 3 for r in playlist.next()] for _ in range(2)]
    assert shown == [[0, 1], [2, 3]]


def test_the_names_in_the_file(tmp_path):
    cfg = Config()
    names = list(cfg.as_dict()["slideshow"])
    at = names.index("order")
    assert names[at:at + 3] == ["order", "1_of_N", "1_of_N_repeat"]
    assert (cfg.get("slideshow.1_of_N"), cfg.get("slideshow.1_of_N_repeat")) == (1, False)
    cfg.set("slideshow.1_of_N", "7")
    cfg.set("slideshow.1_of_N_repeat", "yes")
    cfg.set("slideshow.order", "1 of N")
    path = cfg.save(str(tmp_path / "c.yaml"))
    back = Config.from_file(path).slideshow
    assert (back.order, back.one_of_n, back.one_of_n_repeat) == ("1_of_N", 7, True)
    assert cfg.set("slideshow.1_of_N", 0) == 1


def test_the_card_has_both_below_the_order():
    built = uischema.schema(Config())
    card = next(j for j in built["jobs"] if j["name"] == "pacing")
    assert card["fields"][-3:] == [
        "slideshow.order", "slideshow.1_of_N", "slideshow.1_of_N_repeat"]
    fields = {f["key"]: f for s in built["sections"] for f in s["fields"]}
    for key, label in (("slideshow.1_of_N", "1 of N"),
                       ("slideshow.1_of_N_repeat", "Repeat 1 of N")):
        assert fields[key]["label"] == label
        assert list(fields[key]["only_with"]) == ["slideshow.order", "1_of_N"]
    assert {"name": "1_of_N", "label": "1 of N"} in built["options"]["order"]


# -- the running frame -----------------------------------------------------

def _start(root, tmp_path):
    cfg = Config()
    cfg.library.picture_folders = [str(root)]
    cfg.display.backend = "headless"
    cfg.library.database = str(tmp_path / "frame.db3")
    cfg.library.deleted_folder = str(tmp_path / "deleted")
    cfg.slideshow.order = "name"
    path = tmp_path / "main.yaml"
    if path.exists():
        cfg = Config.from_file(str(path))
    else:
        cfg.save(str(path))
    frame = PicFrame(cfg)
    frame.setup()
    frame.scanner.scan()
    frame.playlist.refresh()
    return frame


@pytest.fixture
def frame(root, tmp_path):
    frame = _start(root, tmp_path)
    yield frame
    frame.shutdown()


def _settings(frame):
    s = frame.config.slideshow
    return s.order, s.one_of_n, s.one_of_n_repeat, frame.config.library.subfolder


def _choose(frame, n, repeat, folder="zq1"):
    frame.set_filters({"subfolder": folder})
    frame._apply_setting("slideshow.order", "1_of_N")
    frame._apply_setting("slideshow.1_of_N", n)
    frame._apply_setting("slideshow.1_of_N_repeat", repeat)


@needs_gl
def test_without_repeat_the_main_configuration_comes_back(frame):
    _choose(frame, 5, False)
    assert _settings(frame) == ("1_of_N", 5, False, "zq1")
    assert [i // 5 for i in _take(frame.playlist, 2)] == [0, 1]
    serial = frame._settings_serial
    following = frame.playlist.next()[0]
    assert following.basename == "000.jpg", "the default order, from its start"
    assert _settings(frame) == ("name", 1, False, "")
    assert frame.playlist.order == "name" and frame.playlist.size == 14
    assert frame.playlist.filters.subfolder == ""
    assert frame._settings_serial > serial
    assert frame.library.get_state("playlist_order")["order"] == "name"
    assert frame.library.get_state("playlist_filters")["subfolder"] == ""


@needs_gl
def test_with_repeat_it_goes_round_again(frame):
    _choose(frame, 5, True)
    assert [i // 5 for i in _take(frame.playlist, 6)] == [0, 1] * 3
    assert _settings(frame) == ("1_of_N", 5, True, "zq1")


@needs_gl
def test_when_the_main_file_itself_says_so_it_starts_again(frame):
    _choose(frame, 5, False)
    frame.save_config()
    assert [i // 5 for i in _take(frame.playlist, 5)] == [0, 1, 0, 1, 0]
    assert _settings(frame) == ("1_of_N", 5, False, "zq1")


@needs_gl
def test_a_folder_can_ask_for_it(frame, root):
    (root / "zq1" / "config.yaml").write_text(
        "slideshow:\n  order: 1 of N\n  1_of_N: 5\n  1_of_N_repeat: false\n")
    frame.set_filters({"subfolder": "zq1"})
    assert frame.playlist.order == "1_of_N" and frame.playlist.one_of_n == 5
    assert frame.setting_sources()["slideshow.1_of_N"] == "zq1/config.yaml"
    frame._apply_setting("slideshow.1_of_N", 4)         # on the card
    assert [i // 4 for i in _take(frame.playlist, 3)] == [0, 1, 2]
    _take(frame.playlist, 1)
    assert _settings(frame) == ("name", 1, False, "")
    frame.set_filters({"subfolder": "zq1"})
    assert _settings(frame) == ("1_of_N", 5, False, "zq1"), "the change was for that pass"


@needs_gl
def test_a_restart_and_a_reload_keep_it(frame, root, tmp_path):
    _choose(frame, 5, True)
    _take(frame.playlist, 1)
    frame._reload_config()
    assert _settings(frame) == ("1_of_N", 5, True, "zq1")
    frame.shutdown()
    again = _start(root, tmp_path)
    try:
        assert _settings(again) == ("1_of_N", 5, True, "zq1")
        assert _take(again.playlist, 1)[0] // 5 == 1
    finally:
        again.shutdown()


@needs_gl
def test_the_slideshow_goes_through_the_end(frame):
    _choose(frame, 9, False)

    async def main():
        shown = []
        for _ in range(4):
            await frame._advance()
            shown.append(frame.current[0].basename)
        if frame.loader._pending is not None:
            await asyncio.wait([frame.loader._pending])
        return shown

    shown = asyncio.run(main())
    assert shown[1:] == ["009.jpg", "000.jpg", "000.jpg"], "then everything by name"
