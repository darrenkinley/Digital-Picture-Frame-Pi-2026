"""The order "1 of N": sorted, then one picture at random from every N in a row."""

import asyncio
import time

import pytest
from conftest import needs_gl
from PIL import Image

from picframe3 import uischema
from picframe3.app import PicFrame
from picframe3.config import Config
from picframe3.events import Action, Command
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
    assert names[at:at + 4] == ["order", "1_of_N", "1_of_N_repeat", "1_of_N_then_stop"]
    assert (cfg.get("slideshow.1_of_N"), cfg.get("slideshow.1_of_N_repeat")) == (1, False)
    cfg.set("slideshow.1_of_N", "7")
    cfg.set("slideshow.1_of_N_repeat", "yes")
    cfg.set("slideshow.1_of_N_then_stop", "on")
    assert cfg.set("slideshow.order", "1 of n") == "1_of_N"
    path = cfg.save(str(tmp_path / "c.yaml"))
    back = Config.from_file(path).slideshow
    assert (back.order, back.one_of_n, back.one_of_n_repeat) == ("1_of_N", 7, True)
    assert back.one_of_n_then_stop is True
    assert cfg.set("slideshow.1_of_N", 0) == 1
    with pytest.raises(KeyError):
        cfg.set("slideshow.one_of_n", 3)


def test_an_empty_value_in_the_file_is_one(library):
    cfg = Config.from_dict({"slideshow": {"1_of_N": None}})
    playlist = _playlist(library, n=cfg.slideshow.one_of_n)
    assert _take(playlist, 2) == [0, 1]


def test_the_card_says_what_the_list_does():
    cfg = Config()
    cfg.slideshow.order, cfg.slideshow.one_of_n = "1_of_N", 5

    def says():
        built = uischema.schema(cfg)
        return next(j for j in built["jobs"] if j["name"] == "pacing")["state"]

    assert says().endswith("1 of every 5, once")
    cfg.slideshow.one_of_n_repeat = True
    assert says().endswith("1 of every 5, repeating")
    cfg.slideshow.one_of_n_then_stop = True
    assert says().endswith("1 of every 5, then stop")


def test_the_card_has_them_below_the_order():
    built = uischema.schema(Config())
    card = next(j for j in built["jobs"] if j["name"] == "pacing")
    assert card["fields"][-4:] == [
        "slideshow.order", "slideshow.1_of_N", "slideshow.1_of_N_repeat",
        "slideshow.1_of_N_then_stop"]
    fields = {f["key"]: f for s in built["sections"] for f in s["fields"]}
    for key, label in (("slideshow.1_of_N", "1 of N"),
                       ("slideshow.1_of_N_repeat", "Repeat 1 of N"),
                       ("slideshow.1_of_N_then_stop", "1 of N then stop")):
        assert fields[key]["label"] == label
        assert list(fields[key]["only_with"]) == ["slideshow.order", "1_of_N"]
    assert fields["slideshow.1_of_N_then_stop"]["instead_of"] == "slideshow.1_of_N_repeat"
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
    frame._apply_setting("slideshow.1_of_N", 4)         # on the page, for this folder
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


# -- 1 of N, then stop -------------------------------------------------------

@pytest.mark.parametrize("repeat", [False, True])
def test_then_stop_ends_the_list_and_wins_over_repeat(library, root, repeat):
    playlist = _playlist(library, repeat=repeat, one_of_n_then_stop=True)
    assert [i // 3 for i in _take(playlist, 4)] == [0, 1, 2, 3]
    assert playlist.peek() == [] and not playlist.stopped
    assert playlist.next() == [] and playlist.stopped
    Image.new("RGB", (32, 20)).save(root / "zq1" / "999.jpg")
    Scanner(library, [str(root)]).scan()
    playlist.refresh()
    assert playlist.peek() == playlist.next() == [], "a new picture does not end the stop"
    again = _playlist(library, repeat=repeat, one_of_n_then_stop=True)
    assert again.next() == [] and again.stopped, "nor does a restart"


def test_what_ends_the_stop(library):
    def stopped():
        playlist = _playlist(library, one_of_n_then_stop=True)
        playlist.start_again()
        while playlist.next():
            pass
        assert playlist.stopped
        return playlist

    playlist = stopped()
    playlist.start_again()
    assert _take(playlist, 1)[0] < 3
    playlist.start_again()                      # under way: changes nothing
    assert _take(playlist, 1)[0] // 3 == 1
    playlist = stopped()
    playlist.set_filters(Filters(subfolder="/zq2"))
    assert _take(playlist, 1)[0] < 3
    playlist = stopped()
    playlist.set_order("name")
    assert playlist.next()
    playlist = stopped()
    playlist.set_one_of_n(5, True, True)
    assert _take(playlist, 1)[0] < 5
    playlist = stopped()
    playlist.set_one_of_n(3, True, False)
    assert _take(playlist, 1)[0] < 3


def test_looking_at_one_picture_while_stopped(library):
    playlist = _playlist(library, one_of_n_then_stop=True)
    last = [playlist.next() for _ in range(4)][-1][0].id
    assert playlist.next() == []
    assert playlist.previous()[0].id == last
    assert playlist.next() == []
    assert playlist.jump_to(last)[0].id == last
    assert playlist.next() == [] and playlist.stopped


@needs_gl
def test_the_frame_stops_and_comes_back(frame):
    _choose(frame, 9, True)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)

    async def main():
        await frame._advance()
        await frame._advance()
        assert frame.current and not frame.state().stopped
        await frame._advance()
        assert frame.current == [] and frame.state().stopped
        assert not frame.slideshow.placeholder_shown
        assert not frame.renderer.has_overlay("info")
        await frame._advance()
        assert frame.state().stopped and frame.state().running
        assert _settings(frame) == ("1_of_N", 9, True, "zq1"), "the selection stays"
        # The same folder once more, then Next, then another order.
        await frame.handle(Command(Action.SET_FILTERS, {"subfolder": "zq1"}))
        assert int(frame.current[0].basename[:3]) < 9 and not frame.state().stopped
        await frame._advance()
        await frame._advance()
        assert frame.state().stopped
        await frame.handle(Command(Action.NEXT))
        assert frame.current and not frame.state().stopped
        await frame._advance()
        await frame._advance()
        assert frame.state().stopped
        frame._next_change_at = float("inf")
        await frame.handle(Command(Action.SET_CONFIG,
                                   {"key": "slideshow.order", "value": "name"}))
        assert frame._next_change_at < float("inf"), "at once"
        await frame._advance()
        assert frame.current
        if frame.loader._pending is not None:
            await asyncio.wait([frame.loader._pending])

    asyncio.run(main())


@needs_gl
def test_the_finished_screen_says_so(frame):
    _choose(frame, 10, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)

    async def main():
        await frame._advance(initial=True)
        await frame._advance()
        assert frame.state().stopped
        frame.renderer.transition_time = 0
        deadline = time.monotonic() + 10
        while frame.renderer.in_transition and time.monotonic() < deadline:
            frame.renderer.draw()
        frame.renderer.draw()
        return frame.backend.capture()

    pixels = asyncio.run(main())[..., :3]
    assert pixels.max() > 200, "the message is drawn in near-white letters"


@needs_gl
def test_the_screen_goes_off_after_the_message_and_on_again(frame):
    _choose(frame, 10, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)

    async def finish():
        await frame._advance()
        assert frame.state().stopped and frame.display_on
        assert frame.slideshow.screen_off_at is not None, "one interval of message"
        await frame._advance()
        assert frame.display_on, "not before the interval is up"
        frame.slideshow.screen_off_at = 0.0
        await frame._advance()
        assert not frame.display_on and frame.state().stopped

    async def main():
        await frame._advance(initial=True)
        await finish()
        # Next shows the list again, on a lit screen.
        await frame.handle(Command(Action.NEXT))
        assert frame.display_on and frame.current
        await finish()
        # So does picking the folder again ...
        await frame.handle(Command(Action.SET_FILTERS, {"subfolder": "zq1"}))
        assert frame.display_on and frame.current
        await finish()
        # ... and a new order, which only reschedules: the loop needs the
        # screen on to advance at all.
        await frame.handle(Command(Action.SET_CONFIG,
                                   {"key": "slideshow.order", "value": "name"}))
        assert frame.display_on
        await frame._advance()
        assert frame.current and not frame.state().stopped
        if frame.loader._pending is not None:
            await asyncio.wait([frame.loader._pending])

    asyncio.run(main())


@needs_gl
def test_a_screen_switched_on_by_hand_shows_the_message_then_goes_off(frame):
    _choose(frame, 10, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)

    async def main():
        await frame._advance(initial=True)
        await frame._advance()
        frame.slideshow.screen_off_at = 0.0
        await frame._advance()
        assert not frame.display_on
        frame.set_display(True)                     # Screen on, or the sensor
        await frame._advance()
        assert frame.display_on and frame.slideshow.screen_off_at is not None
        frame.slideshow.screen_off_at = 0.0
        await frame._advance()
        assert not frame.display_on

    asyncio.run(main())


@needs_gl
def test_a_screen_switched_off_by_somebody_else_stays_off(frame):
    _choose(frame, 10, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)

    async def main():
        await frame._advance(initial=True)
        await frame._advance()
        assert frame.state().stopped
        frame.set_display(False)                    # by hand, before the timer
        await frame.handle(Command(Action.NEXT))
        assert not frame.display_on, "only a screen the finish darkened comes on"
        if frame.loader._pending is not None:
            await asyncio.wait([frame.loader._pending])

    asyncio.run(main())


@needs_gl
def test_a_folder_can_ask_to_stop(frame, root):
    (root / "zq1" / "config.yaml").write_text(
        "slideshow:\n  order: 1 of N\n  1_of_N: 10\n"
        "  1_of_N_repeat: true\n  1_of_N_then_stop: true\n")
    frame.set_filters({"subfolder": "zq1"})
    _take(frame.playlist, 1)
    assert frame.playlist.next() == [] and frame.playlist.stopped
    frame.set_filters({"subfolder": "zq2"})
    assert frame.playlist.next() and frame.playlist.order == "name"


@needs_gl
def test_the_stop_survives_a_restart_of_the_frame(frame, root, tmp_path):
    _choose(frame, 10, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)
    _take(frame.playlist, 1)
    assert frame.playlist.next() == []
    frame.shutdown()
    again = _start(root, tmp_path)
    try:
        assert again.config.slideshow.one_of_n_then_stop
        assert again.playlist.next() == [] and again.playlist.stopped
    finally:
        again.shutdown()


# -- what ends the stop on a dark screen, and what does not -----------------

async def _finish(frame):
    """To the end of the list, and past the message: the screen is off."""
    frame.playlist.start_again()
    while not frame.state().stopped:
        await frame._advance()
    if frame.slideshow.screen_off_at is None:
        await frame._advance()
    frame.slideshow.screen_off_at = 0.0
    await frame._advance()
    assert not frame.display_on


async def _settle(frame):
    if frame.loader._pending is not None:
        await asyncio.wait([frame.loader._pending])


def _stopping(frame, n=10):
    _choose(frame, n, False)
    frame._apply_setting("slideshow.1_of_N_then_stop", True)


@needs_gl
def test_the_same_folder_from_home_assistant_ends_it_too(frame):
    _stopping(frame)

    async def main():
        await _finish(frame)
        await frame.handle(Command(Action.SET_CONFIG,
                                   {"key": "library.subfolder", "value": "zq1"}))
        assert frame.display_on and frame._next_change_at <= time.monotonic()
        await frame._advance()
        assert frame.current and not frame.state().stopped
        await _settle(frame)

    asyncio.run(main())


@needs_gl
def test_a_setting_that_selects_nothing_leaves_the_screen_off(frame):
    _stopping(frame)

    async def main():
        await _finish(frame)
        await frame.handle(Command(Action.SET_CONFIG,
                                   {"key": "slideshow.interval", "value": 20}))
        assert not frame.display_on and frame.playlist.stopped

    asyncio.run(main())


@needs_gl
def test_the_message_gets_one_interval_not_two(frame):
    _stopping(frame)

    async def main():
        await _finish(frame)
        frame.set_display(True)
        assert frame._next_change_at <= time.monotonic(), "its time starts at once"
        await frame._advance()
        left = frame.slideshow.screen_off_at - time.monotonic()
        assert 0 < left <= frame.config.slideshow.interval

    asyncio.run(main())


@needs_gl
def test_the_message_stays_for_a_slide_of_that_folder(frame, root):
    (root / "zq1" / "config.yaml").write_text(
        "slideshow:\n  interval: 15\n  order: 1 of N\n  1_of_N: 10\n"
        "  1_of_N_then_stop: true\n")
    frame.set_filters({"subfolder": "zq1"})
    assert frame.config.slideshow.interval == 180 and frame.finished_seconds() == 15


@needs_gl
def test_in_the_night_the_screen_stays_off(frame, monkeypatch):
    _stopping(frame)

    async def main():
        await _finish(frame)
        monkeypatch.setattr(frame, "_schedule_allows_screen", lambda: False)
        await frame.handle(Command(Action.NEXT))
        assert frame.current and not frame.display_on
        await _settle(frame)

    asyncio.run(main())


@needs_gl
def test_switched_off_by_hand_after_the_finish_it_stays_off(frame):
    _stopping(frame)

    async def main():
        await _finish(frame)
        await frame.handle(Command(Action.DISPLAY_OFF))
        await frame.handle(Command(Action.NEXT))
        assert not frame.display_on
        await _settle(frame)

    asyncio.run(main())


@needs_gl
def test_one_picture_from_the_library_then_the_message_again(frame):
    _stopping(frame)

    async def main():
        await _finish(frame)
        wanted = frame.playlist._sorted[3]
        await frame.handle(Command(Action.JUMP, {"id": wanted}))
        assert frame.display_on and frame.current[0].id == wanted
        await frame._advance()
        assert frame.state().stopped and frame.current == []
        await frame.handle(Command(Action.PREVIOUS))
        assert frame.current[0].id == wanted
        await _settle(frame)

    asyncio.run(main())


@needs_gl
def test_back_to_the_file_is_nothing_waiting_to_be_saved(frame):
    _choose(frame, 10, False)
    _take(frame.playlist, 2)
    built = uischema.schema(frame.config, file_values=frame.file_values())
    fields = {f["key"]: f for s in built["sections"] for f in s["fields"]}
    for key in ("slideshow.order", "slideshow.1_of_N", "library.subfolder"):
        assert fields[key]["value"] == fields[key]["file_value"]
    assert "file_value" not in fields["slideshow.interval"]


def test_a_usb_stick_is_another_list(library, root):
    here, stick = str(root / "zq1"), str(root / "zq2")

    def start():
        playlist = _playlist(library, folder="", one_of_n_then_stop=True)
        playlist.set_scope("", (stick,))
        return playlist

    playlist = start()
    assert playlist.size == 10
    while playlist.next():
        pass
    assert playlist.set_scope(stick) and not playlist.stopped
    first = playlist.next()[0].path
    assert first.startswith(stick)
    # A restart with the stick still in carries on; taking it out does not.
    again = _playlist(library, folder="", one_of_n_then_stop=True)
    again.set_scope(stick)
    assert again.next()[0].basename == "003.jpg" and again.next() == []
    again.set_scope("", (stick,))
    assert again.next()[0].path.startswith(here)


@needs_gl
def test_a_stick_pulled_out_after_the_finish_lights_the_screen(frame, root):
    _stopping(frame)

    async def main():
        await _finish(frame)
        frame.base_config.library.usb_stick = True
        frame.usb_mount, frame._is_mounted = str(root / "zq2"), lambda _path: True
        frame.set_filters({"reset": True})
        assert frame.playlist.only_under == ""
        frame.playlist.stopped = True
        assert frame._apply_usb_scope()
        assert frame.display_on and not frame.playlist.stopped

    asyncio.run(main())


def test_a_filter_that_fails_does_not_restart_the_list(library, monkeypatch):
    playlist = _playlist(library)
    _take(playlist, 2)
    where, calls = playlist._where, []

    def broken(*args):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("no such filter")
        return where(*args)

    monkeypatch.setattr(playlist, "_where", broken)
    with pytest.raises(RuntimeError):
        playlist.set_filters(Filters(subfolder="/zq2"))
    assert _take(playlist, 1)[0] // 3 == 2


@needs_gl
def test_a_guests_photo_comes_up_after_the_list_has_stopped(frame, root):
    """Upstream's guest page jumps to a file outside the folder that is playing.
    It is seen on a lit screen, and then the finished message is back."""
    _stopping(frame)
    _pictures(root, "Upload", 1)
    frame.scanner.scan()
    photo = next(str(p) for p in sorted((root / "Upload").iterdir()))

    async def main():
        await _finish(frame)
        assert not frame.display_on
        record = frame.library.by_path(photo)
        await frame.handle(Command(Action.JUMP, {"id": record.id}, source="guest"))
        assert frame.display_on and frame.current[0].path == photo
        await frame.handle(Command(Action.PAUSE, {"seconds": 600}, source="guest"))
        assert frame.paused and 0 < frame.pause_left <= 600
        await frame.handle(Command(Action.RESUME, source="timer"))
        assert not frame.paused and frame.pause_left is None
        await frame._advance()
        assert frame.state().stopped and frame.current == []
        await _settle(frame)

    asyncio.run(main())
