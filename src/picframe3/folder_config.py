"""A ``config.yaml`` inside the picture folders: settings for those pictures.

The file is laid out exactly like the main one.  For the picture on screen the
main configuration comes first, then the ``config.yaml`` of every folder from
the picture folder down to the picture's own; the deepest file that names a
setting wins, and leaving the folder undoes it.

Only what can differ from one picture to the next takes effect: how a picture
is paced, laid out, captioned and lit.  The broker, the web server and the
library have one value for the frame, so those are left alone.  That makes it
safe to start from a copy of the main file, and keeps a file that arrived with
a synced folder from reconfiguring the Pi.

The order of the playlist, and the ``1_of_N`` settings that go with it, are the
exception.  They cannot change from picture to picture, so they follow the folder the filter selects (``library.subfolder``).

The settings page can write one of these files too, the selected folder's own
(:meth:`FolderConfig.save`).  Changes made there apply at once and are held per
file until then.  Only the settings the page offers a local value for are
written (``uischema.local_keys``); the rest of the file stays as it was, though
its comments and layout do not.
"""

from __future__ import annotations

import contextlib
import copy
import logging
import math
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, fields
from typing import Any

from . import uischema
from .config import Config, _hints, setting_name
from .library.playlist import ORDER_MODES

_log = logging.getLogger(__name__)

CONFIG_NAME = "config.yaml"


class _Unset:
    def __repr__(self) -> str:
        return "UNSET"


#: The edit that takes a setting out of a folder's file: inherited again.
UNSET = _Unset()

#: In the sections a folder may change, what belongs to the frame as a whole:
#: how the playlist is built, whether it is paused, the empty screen.
WHOLE_FRAME = frozenset({
    "slideshow.recent_days", "slideshow.reshuffle_after",
    "slideshow.shuffle", "slideshow.paused", "viewer.no_files_img",
})
_DISPLAY = {"display.brightness", "display.background"}
#: The order, and what belongs to it: these follow the selected folder rather
#: than the picture on screen.
ORDER_KEY = "slideshow.order"
ORDER_KEYS = (ORDER_KEY, "slideshow.1_of_N", "slideshow.1_of_N_repeat",
              "slideshow.1_of_N_then_stop")
FOLDER_SECTIONS = ("display", "slideshow", "viewer")
#: What follows the picture on screen.
FOLDER_KEYS = frozenset(
    key for section in FOLDER_SECTIONS
    for key in (f"{section}.{setting_name(f.name)}"
                for f in fields(getattr(Config(), section)))
    if (key in _DISPLAY if section == "display"
        else key not in WHOLE_FRAME and key not in ORDER_KEYS)
)
#: Lists that are drawn with, and so need the right number of values.
_LENGTHS = {
    "display.background": (3, 4), "viewer.clock_offset_pct": (2,),
    "viewer.mat_outer_color": (3,), "viewer.mat_inner_color": (3,),
}


@dataclass
class FolderView:
    """The configuration in force for one folder, and where it came from."""

    config: Config
    #: Relative to the picture folder; "" for that folder itself.
    folder: str = ""
    #: The ``config.yaml`` files used, top first, as full paths.
    files: list[str] = field(default_factory=list)
    #: Which file decided each setting that a folder sets.
    sources: dict[str, str] = field(default_factory=dict)
    roots: Sequence[str] = ()

    def label(self, path: str) -> str:
        """A file's name as somebody knows it: from the picture folder down."""
        root, _ = _chain(self.roots, os.path.dirname(path))
        return os.path.relpath(path, root) if root else path


class FolderConfig:
    """Reads the files, remembers them, and layers them over the main one."""

    def __init__(self) -> None:
        self._read: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}
        #: Local values changed on the settings page and not saved yet, by
        #: file, also for a file that does not exist yet.  They last until
        #: they are saved, the file changes on disk, the configuration is
        #: reloaded or the frame restarts.
        self._edits: dict[str, dict[str, Any]] = {}

    def forget(self) -> None:
        """Read every file again, and drop changes made since."""
        self._read.clear()
        self._edits.clear()

    def edit(self, path: str, key: str, value: Any) -> None:
        """Change one local value of *path*, or take it away with ``UNSET``."""
        self._edits.setdefault(path, {})[key] = (
            value if value is UNSET else copy.deepcopy(value))

    def own(self, path: str, base: Config) -> dict[str, Any]:
        """What the file says, as saved: none of the edits."""
        return dict(self._settings(path, base) or {})

    def local(self, path: str, base: Config) -> dict[str, Any]:
        """The file's values with the edits not saved yet on top."""
        return _merged(self.own(path, base), self._edits.get(path))

    def pending(self, path: str, base: Config) -> dict[str, Any]:
        """The edits that make a difference to the file as it is saved."""
        own = self.own(path, base)          # first: it drops edits that are void
        return {key: value for key, value in self._edits.get(path, {}).items()
                if own.get(key, UNSET) != value}

    def save(self, path: str, base: Config, managed: Iterable[str]) -> bool:
        """Write the local values into *path*; False when no file is left.

        Of the settings in *managed*, those with a local value are written and
        the others taken out.  Everything else in the file is kept.  With no
        edits to write, the file is not touched, comments and all.

        ``ValueError`` for a file that is not a mapping, whose contents a
        rewrite would throw away, and for one edited on disk since the changes
        were made.  On any error the edits stay, except in that last case.
        """
        import yaml

        if _is_main_file(path, base):
            raise ValueError(f"{path} is the main configuration file")
        raw: dict[str, Any] = {}
        if os.path.lexists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    raw = yaml.safe_load(fh) or {}
            except (ValueError, RecursionError, yaml.YAMLError) as exc:
                raise ValueError(
                    f"{path} cannot be read ({exc}); fix or delete it first") from exc
            if not isinstance(raw, dict):
                raise ValueError(f"{path} is not laid out like a config.yaml; "
                                 "fix or delete it first")
        had_edits = bool(self._edits.get(path))
        values = self.local(path, base)
        if had_edits and path not in self._edits:
            raise ValueError(f"{path} was edited in the meantime, so the changes "
                             "made here were dropped")
        if not self.pending(path, base):
            self._edits.pop(path, None)
            return os.path.exists(path)

        for key in managed:
            section, name = key.split(".", 1)
            if isinstance(raw.get(section), dict):
                raw[section].pop(name, None)
            if key in values:
                if not isinstance(raw.get(section), dict):
                    raw[section] = {}
                raw[section][name] = _plain(values[key])
        raw = {section: content for section, content in raw.items()
               if content not in (None, {})}
        if raw:
            _write(path, yaml.safe_dump(raw, sort_keys=False, allow_unicode=True,
                                        default_flow_style=False))
            _log.info("folder settings written to %s", path)
        elif os.path.lexists(path):
            os.remove(path)
            _log.info("folder settings: removed %s, nothing left in it", path)
        self._read.pop(path, None)
        self._edits.pop(path, None)
        return bool(raw)

    def overrides_below(self, folder: str, base: Config,
                        known: Iterable[str]) -> dict[str, list[tuple[str, Any]]]:
        """What files in folders deeper than *folder* set, by setting.

        *known* are the folders with pictures; every folder between them and
        *folder* is looked in as well.  Each setting maps to pairs of the
        folder, from *folder* down, and its value, the nearest first.
        """
        folder = os.path.abspath(folder)
        below: set[str] = set()
        for path in known:
            path = os.path.abspath(path)
            while path.startswith(folder.rstrip("/") + "/") and path not in below:
                below.add(path)
                path = os.path.dirname(path)
        out: dict[str, list[tuple[str, Any]]] = {}
        for path in sorted(below, key=lambda p: (p.count("/"), p)):
            for key, value in self.local(os.path.join(path, CONFIG_NAME), base).items():
                out.setdefault(key, []).append((os.path.relpath(path, folder), value))
        return out

    def drop_edits(self, keys: Iterable[str]) -> None:
        keys = tuple(keys)
        for edits in self._edits.values():
            for key in keys:
                edits.pop(key, None)

    def view(self, base: Config, directory: str | None, selected: str | None = None,
             roots: Sequence[str] | None = None) -> FolderView:
        """The configuration for pictures in *directory*.

        *selected* is the folder the playlist is made from, whose files decide
        the order.  *roots* are the picture folders, when there are others than
        the configured ones (a USB stick).

        ``view().config`` is *base* itself when no folder has anything to say.
        Otherwise it has its own copy of the sections in FOLDER_SECTIONS and
        shares all the others, so the rest of the frame sees one set of those.
        """
        roots = base.library.picture_folders if roots is None else roots
        root, chain = _chain(roots, directory)
        view = FolderView(base, roots=tuple(roots or ()))
        if chain and chain[-1] != root:
            view.folder = os.path.relpath(chain[-1], root)
        values: dict[str, Any] = {}
        for path, settings in self._layers(base, chain):
            view.files.append(path)
            for key, value in settings.items():
                if key not in ORDER_KEYS:
                    values[key] = value
                    view.sources[key] = path
        for path, settings in self._layers(base, _chain(roots, selected)[1]):
            for key in ORDER_KEYS:
                if key in settings:
                    values[key] = settings[key]
                    view.sources[key] = path
        if values:
            view.config = copy.copy(base)
            for section in FOLDER_SECTIONS:
                setattr(view.config, section, copy.deepcopy(getattr(base, section)))
            for key, value in values.items():
                view.config.set(key, copy.deepcopy(value))
        return view

    def _layers(self, base: Config, chain: list[str]) -> list[tuple[str, dict[str, Any]]]:
        out = []
        for folder in chain:
            path = os.path.join(folder, CONFIG_NAME)
            settings = self._settings(path, base)
            edits = self._edits.get(path)
            if settings is not None or edits:
                out.append((path, _merged(settings or {}, edits)))
        return out

    def _settings(self, path: str, base: Config) -> dict[str, Any] | None:
        """What one file sets, or None when there is no file."""
        try:
            stat = os.stat(path)
        except OSError:
            # Edits may be for a file not written yet; one that was there and
            # is gone has changed on disk.
            if self._read.pop(path, None) is not None:
                self._edits.pop(path, None)
            return None
        if not os.path.isfile(path) or _is_main_file(path, base):
            return None
        stamp = (stat.st_mtime_ns, stat.st_size)
        known = self._read.get(path)
        if known is None or known[0] != stamp:
            # Only when it changed, so a mistake is one warning in the log
            # rather than one for every picture in the folder.
            if known is not None:           # else they are from before it was read
                self._edits.pop(path, None)
            known = (stamp, _load(path, base))
            self._read[path] = known
        return known[1]


def _merged(settings: dict[str, Any], edits: dict[str, Any] | None) -> dict[str, Any]:
    return {key: value for key, value in {**settings, **(edits or {})}.items()
            if value is not UNSET}


def _plain(value: Any) -> Any:
    """A value as YAML can write it: lists, not tuples."""
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    return value


def _write(path: str, text: str) -> None:
    """All of it or nothing, also if the power goes: as Config.save does it."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise
    with contextlib.suppress(OSError):
        folder = os.open(os.path.dirname(path) or ".", os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)


def _is_main_file(path: str, base: Config) -> bool:
    main = base.source_path
    return bool(main) and (os.path.realpath(os.path.expanduser(main))
                           == os.path.realpath(path))


def selected_folder(roots: Sequence[str], subfolder: str) -> str | None:
    """The folder the whole playlist comes from, given the folder filter.

    The filter is text matched anywhere in a path.  When it is a folder's own
    path, from the picture folder down or in full, that is the folder.  When it
    is not, or is empty, the pictures still all come from the picture folder --
    if there is only one.
    """
    tops = [os.path.abspath(os.path.expanduser(root)) for root in roots or []]
    if subfolder.strip("/ "):
        for top in tops:
            for path in (os.path.join(top, subfolder.strip("/")),
                         os.path.expanduser(subfolder)):
                path = os.path.abspath(path)
                if _chain(tops, path)[1] and os.path.isdir(path):
                    return path
    return tops[0] if len(tops) == 1 else None


def _chain(roots: Sequence[str], directory: str | None) -> tuple[str, list[str]]:
    """The picture folder *directory* is in, and the folders from there to it."""
    if not directory:
        return "", []
    directory = os.path.abspath(directory)
    inside = []
    for root in roots or []:
        root = os.path.abspath(os.path.expanduser(root))
        if directory == root or directory.startswith(root.rstrip("/") + "/"):
            inside.append(root)
    if not inside:
        return "", []
    root = min(inside, key=len)
    chain = [root]
    rest = os.path.relpath(directory, root)
    if rest != ".":
        for part in rest.split(os.sep):
            chain.append(os.path.join(chain[-1], part))
    return root, chain


def _load(path: str, base: Config) -> dict[str, Any]:
    import yaml

    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
    except (OSError, ValueError, RecursionError, yaml.YAMLError) as exc:
        _log.warning("ignoring %s: %s", path, exc)
        return {}
    if data is None:
        return {}
    if not isinstance(data, dict):
        _log.warning("ignoring %s: the top level must be a mapping, as in the "
                     "main config.yaml", path)
        return {}

    settings: dict[str, Any] = {}
    ignored: list[str] = []
    scratch = Config()                      # converts and checks each value
    sections = {f.name for f in fields(Config)} - {"source_path"}
    for section, values in data.items():
        if section not in sections:
            _log.warning("%s: ignoring unknown config section %r", path, section)
            continue
        if values is None:
            continue
        if not isinstance(values, dict):
            _log.warning("%s: config section %r should be a mapping; ignoring",
                         path, section)
            continue
        hints = _hints(type(getattr(scratch, section)))
        for name, value in values.items():
            key = f"{section}.{name}"
            if name not in hints:
                _log.warning("%s: ignoring unknown config key %s", path, key)
                continue
            if key not in FOLDER_KEYS and key not in ORDER_KEYS:
                # A copy of the main file is full of these at the value they
                # already have, which is nothing to warn about.
                if value != base.get(key):
                    ignored.append(key)
                continue
            if value is None and not uischema._type_of(hints[name])[1]:
                _log.warning("%s: %s has no value; ignoring", path, key)
                continue
            problem = uischema.check_path_setting(key, value, base)
            if problem:
                _log.warning("%s: ignoring %s: %s", path, key, problem)
                continue
            try:
                settings[key] = checked(key, scratch.set(key, value))
            except (TypeError, ValueError, OverflowError) as exc:
                _log.warning("%s: bad value for %s (%s); ignoring", path, key, exc)
    if ignored:
        _log.warning("%s: these have one value for the whole frame and can only be "
                     "set in the main config.yaml; ignoring %s",
                     path, ", ".join(ignored))
    _log.info("folder settings from %s: %s", path, ", ".join(settings) or "none")
    return settings


def checked(key: str, value: Any) -> Any:
    """Refuse what has the right type but could not be drawn or played."""
    if key == ORDER_KEY and value not in ORDER_MODES:
        raise ValueError(f"not one of {', '.join(ORDER_MODES)}")
    numbers = value if isinstance(value, list) else [value]
    if any(isinstance(n, float) and not math.isfinite(n) for n in numbers):
        raise ValueError("not a number that can be used")
    if key in _LENGTHS and value is not None and len(value) not in _LENGTHS[key]:
        raise ValueError(f"needs {' or '.join(map(str, _LENGTHS[key]))} values")
    return value
