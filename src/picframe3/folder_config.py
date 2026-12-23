"""A ``config.yaml`` inside the picture folders: settings for those pictures.

The file is laid out exactly like the main one.  For the picture on screen the
main configuration comes first, then the ``config.yaml`` of every folder from
the picture folder down to the picture's own; the deepest file that names a
setting wins, and leaving the folder undoes it.

Only what can differ from one picture to the next takes effect: how a picture
is paced, laid out, captioned and lit.  The broker, the web server, the library
or the order of the whole playlist have one value for the frame, so those are
left alone.  The order is the exception that has a folder of its own: the one
the folder filter selects, since the whole playlist then comes out of it.

Leaving the rest alone also makes it safe to start from a copy of the main file, and
keeps a file that arrived with a synced folder from reconfiguring the Pi.

The settings page can also write one of these files: the selected folder's, or
the selected folder alias's (:meth:`FolderConfig.save`).  Changes made there
are held per file until they are saved, and apply at once meanwhile.  Only the
settings the page offers a local value for are written (``uischema.LOCAL_KEYS``);
anything else in the file is kept as it was, though its comments are not.
"""

from __future__ import annotations

import copy
import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from typing import Any

from . import uischema
from .config import Config, _hints, setting_name
from .library.playlist import ORDER_MODES

_log = logging.getLogger(__name__)


class _Unset:
    """A local value taken away on the settings page: inherited again."""

    _instance: _Unset | None = None

    def __new__(cls) -> _Unset:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "UNSET"


#: An edit that takes a setting out of a folder's file.
UNSET = _Unset()

CONFIG_NAME = "config.yaml"

#: The sections a folder may change, and what in them belongs to the frame as
#: a whole: how the playlist is built, whether it is paused, the empty screen.
WHOLE_FRAME = {
    "slideshow.recent_days", "slideshow.reshuffle_after",
    "slideshow.shuffle", "slideshow.paused", "viewer.no_files_img",
}
_DISPLAY = {"display.brightness", "display.background"}
#: The order, and what belongs to it: these follow the selected folder rather
#: than the picture on screen.
ORDER_KEY = "slideshow.order"
ORDER_KEYS = (ORDER_KEY, "slideshow.1_of_N", "slideshow.1_of_N_repeat",
              "slideshow.1_of_N_then_stop")
FOLDER_SECTIONS = ("display", "slideshow", "viewer")
FOLDER_KEYS = frozenset(
    key for section in FOLDER_SECTIONS
    for key in (f"{section}.{setting_name(f.name)}" for f in fields(getattr(Config(), section)))
    if (key in _DISPLAY if section == "display" else key not in WHOLE_FRAME.union(ORDER_KEYS))
)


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

    def label(self, path: str) -> str:
        """A file's name as somebody knows it: from the picture folder down."""
        root, _ = _chain(self.config.library.picture_folders, os.path.dirname(path))
        return os.path.relpath(path, root) if root else path


class FolderConfig:
    """Reads the files, remembers them, and layers them over the main one."""

    def __init__(self) -> None:
        self._read: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}
        #: Changes made on the settings page to a folder's local values, not
        #: saved yet, by file.  ``UNSET`` takes a setting out of the file.
        #: They apply at once, also for a file that does not exist yet, and
        #: last until they are saved, the file changes on disk, the
        #: configuration is reloaded or the frame restarts.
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
        """What the file itself says, as saved: nothing of the edits."""
        return dict(self._settings(path, base) or {})

    def local(self, path: str, base: Config) -> dict[str, Any]:
        """The file's values with the edits not yet saved on top."""
        values = {**self.own(path, base), **self._edits.get(path, {})}
        return {key: value for key, value in values.items() if value is not UNSET}

    def pending(self, path: str) -> dict[str, Any]:
        """The edits to *path* not yet saved; ``UNSET`` for one taken away."""
        return dict(self._edits.get(path, {}))

    def save(self, path: str, base: Config, managed: Iterable[str]) -> bool:
        """Write the local values of *path*, as the settings page shows them.

        Of the settings in *managed*, the ones that have a local value are
        written and the others taken out of the file.  Everything else in it
        -- a setting the page offers no local value for, a section of the main
        file's -- stays as it was, though comments and layout do not survive.
        A file left with nothing in it is removed.  Returns True when there is
        a file afterwards.

        Raises ``ValueError`` for a file that cannot be read as a mapping:
        rewriting that would throw away whatever it held.
        """
        import yaml

        if _is_main_file(path, base):
            raise ValueError(f"{path} is the main configuration file")
        managed = set(managed)
        values = {key: value for key, value in self.local(path, base).items()
                  if key in managed}
        raw: dict[str, Any] = {}
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    data = yaml.safe_load(fh)
            except (ValueError, RecursionError, yaml.YAMLError) as exc:
                raise ValueError(
                    f"{path} cannot be read ({exc}); fix or delete it first") from exc
            if data is not None and not isinstance(data, dict):
                raise ValueError(f"{path} is not laid out like a config.yaml; "
                                 "fix or delete it first")
            raw = data or {}
        for key in managed:
            section, name = key.split(".", 1)
            if isinstance(raw.get(section), dict):
                raw[section].pop(name, None)
        for key, value in values.items():
            section, name = key.split(".", 1)
            if not isinstance(raw.get(section), dict):
                raw[section] = {}
            raw[section][name] = _plain(value)
        raw = {section: values for section, values in raw.items()
               if not (isinstance(values, dict) and not values)}
        self._read.pop(path, None)
        self._edits.pop(path, None)
        if not raw:
            if os.path.exists(path):
                os.remove(path)
                _log.info("folder settings: %s removed, nothing left in it", path)
            return False
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            yaml.safe_dump(raw, fh, sort_keys=False, allow_unicode=True,
                           default_flow_style=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        _log.info("folder settings written to %s: %s", path,
                  ", ".join(sorted(values)) or "none of the page's")
        return True

    def overrides_below(self, folder: str, base: Config,
                        folders: Iterable[str]) -> dict[str, list[tuple[str, Any]]]:
        """What the files in folders deeper than *folder* set, by setting.

        *folders* are the folders the library knows of; the ones under
        *folder*, and every folder between, are looked in.  Each setting maps
        to ``(the folder from *folder* down, its value)`` pairs, nearest first.
        """
        folder = os.path.abspath(folder)
        below: set[str] = set()
        for path in folders:
            path = os.path.abspath(path)
            while path.startswith(folder + "/"):
                below.add(path)
                path = os.path.dirname(path)
        out: dict[str, list[tuple[str, Any]]] = {}
        for path in sorted(below, key=lambda p: (p.count("/"), p)):
            for key, value in self.local(os.path.join(path, CONFIG_NAME), base).items():
                out.setdefault(key, []).append((os.path.relpath(path, folder), value))
        return out

    def drop_edits(self, keys: Iterable[str]) -> None:
        for edits in self._edits.values():
            for key in keys:
                edits.pop(key, None)

    def view(self, base: Config, directory: str | None,
             selected: str | None = None) -> FolderView:
        """The configuration for pictures in *directory*.

        *selected* is the folder the playlist is made from, and the one whose
        files decide the order.

        ``view().config`` is *base* itself when no folder has anything to say.
        Otherwise it has its own copy of the sections in FOLDER_SECTIONS and
        shares all the others, so the rest of the frame sees one set of those.
        """
        root, chain = _chain(base.library.picture_folders, directory)
        view = FolderView(base)
        if chain and chain[-1] != root:
            view.folder = os.path.relpath(chain[-1], root)
        values: dict[str, Any] = {}
        for path, settings in self._layers(base, chain):
            view.files.append(path)
            for key, value in settings.items():
                if key not in ORDER_KEYS:
                    values[key] = value
                    view.sources[key] = path
        for path, settings in self._layers(
                base, _chain(base.library.picture_folders, selected)[1]):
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
            if settings is None and not edits:
                continue
            merged = {**(settings or {}), **(edits or {})}
            out.append((path, {key: value for key, value in merged.items()
                               if value is not UNSET}))
        return out

    def _settings(self, path: str, base: Config) -> dict[str, Any] | None:
        """What one file sets, or None when there is no file."""
        try:
            stat = os.stat(path)
        except OSError:
            # Its edits stay: they may be for a file not written yet.
            self._read.pop(path, None)
            return None
        if not os.path.isfile(path) or _is_main_file(path, base):
            return None
        stamp = (stat.st_mtime_ns, stat.st_size)
        known = self._read.get(path)
        if known is None or known[0] != stamp:
            # Only when it changed, so a mistake is one warning in the log
            # rather than one for every picture in the folder.
            if known is not None:
                # Changed on disk since: what was changed on the page for the
                # old file is not a change to this one.  A file read for the
                # first time keeps them -- they were made before it was read.
                self._edits.pop(path, None)
            known = (stamp, _load(path, base))
            self._read[path] = known
        return known[1]


def _plain(value: Any) -> Any:
    """A value as YAML writes it plainly: lists, not tuples."""
    if isinstance(value, tuple):
        return [_plain(v) for v in value]
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    return value


def _is_main_file(path: str, base: Config) -> bool:
    main = base.source_path
    return bool(main) and os.path.realpath(main) == os.path.realpath(path)


def selected_folder(roots: list[str], subfolder: str) -> str | None:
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


def _chain(roots: list[str], directory: str | None) -> tuple[str, list[str]]:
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
                value = scratch.set(key, value)
                if key == ORDER_KEY and value not in ORDER_MODES:
                    raise ValueError(f"not one of {', '.join(ORDER_MODES)}")
                settings[key] = value
            except (TypeError, ValueError, OverflowError) as exc:
                _log.warning("%s: bad value for %s (%s); ignoring", path, key, exc)
    if ignored:
        _log.warning("%s: these have one value for the whole frame and can only be "
                     "set in the main config.yaml; ignoring %s",
                     path, ", ".join(ignored))
    _log.info("folder settings from %s: %s", path, ", ".join(settings) or "none")
    return settings
