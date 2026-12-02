"""Mode files: the shared setup for one task (database, template, layout, inputs).

A *mode* bundles what a group of users needs for one kind of declared list,
so they do not each have to set it up by hand: the item database, its ID
column, the Word template, the table layout, the session library folders,
and for each input (``*``) column its options and default value.

A mode is a JSON file in the modes folder (``modes_dir`` in ``config.toml``,
e.g. on a network drive); its **name is the file name** without ``.json``.
``active_mode`` in ``config.toml`` names the mode in use ('' = none).

* Relative paths in a mode file are resolved against the folder of the mode
  file, so a mode folder can be moved or shared as a whole.
* An empty field falls back to the user's personal setting. Exception: a
  mode that names an item database but no layout file takes the layout from
  that database (a database and its layout belong together), not from the
  personal layout file.
* Without an active mode, DLG works with the personal settings only.

Example::

    {
      "kind": "dlg-mode",
      "schema_version": 1,
      "description": "Rig declared lists",
      "items_file": "rig items.xlsx",
      "id_column": "TC ID",
      "inputs": {
        "Checked by": {"options": ["Ann", "Bob"], "only_options": true, "default": "Ann"}
      }
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from dlg.config import Config
from dlg.sessions import WINDOWS_RESERVED_NAMES

#: Value of ``kind`` that marks a JSON file as a mode file (sessions are JSON too).
MODE_KIND = "dlg-mode"

#: Current mode file format version.
MODE_SCHEMA_VERSION = 1

#: File name extension of mode files.
MODE_SUFFIX = ".json"

#: Path fields of a mode, as named in :class:`dlg.config.Config`.
PATH_FIELDS = ("items_file", "template_file", "table_layout_file", "sessions_dir", "global_sessions_dir")

#: Text fields of a mode that override the setting of the same name.
TEXT_FIELDS = ("id_column", "table_layout_sheet")

#: Longest accepted option text and number of options per input column.
MAX_OPTION_LENGTH = 500
MAX_OPTIONS = 500


class ModeError(Exception):
    """Raised when a mode file cannot be read, is invalid or cannot be written."""


class InputSpec(BaseModel):
    """What a mode says about one input (``*``) column.

    Attributes:
        options: Values offered for the column, in order (stripped, no
            empties, no duplicates).
        only_options: True: only these values (a drop-down). False: the
            options are suggestions and any text may be typed.
        default: Value filled in when an item is selected ('' = none). With
            ``only_options`` it must be one of the options.
    """

    model_config = ConfigDict(extra="ignore")

    options: list[str] = Field(default_factory=list, max_length=MAX_OPTIONS)
    only_options: bool = False
    default: str = Field(default="", max_length=MAX_OPTION_LENGTH)

    @field_validator("options")
    @classmethod
    def _clean_options(cls, options: list[str]) -> list[str]:
        """Strip the options and drop empty and repeated ones (first one kept)."""
        cleaned: list[str] = []
        for option in options:
            text = option.strip()
            if len(text) > MAX_OPTION_LENGTH:
                raise ValueError(f"an option is longer than {MAX_OPTION_LENGTH} characters")
            if text and text not in cleaned:
                cleaned.append(text)
        return cleaned

    @model_validator(mode="after")
    def _check_default(self) -> InputSpec:
        """A strict list's default must be one of its options."""
        self.default = self.default.strip()
        if self.only_options and not self.options:
            raise ValueError("'Only these' (only_options) needs at least one option")
        if self.only_options and self.default and self.default not in self.options:
            raise ValueError(f"the default '{self.default}' is not one of the options")
        return self


class Mode(BaseModel):
    """The contents of a mode file (paths as written, see :func:`apply_mode`).

    Attributes:
        kind: Always :data:`MODE_KIND`.
        schema_version: Mode file format version.
        description: Free text shown when choosing a mode.
        items_file: Item database ('' = personal setting).
        id_column: ID column header ('' = personal setting).
        template_file: Word template ('' = personal setting).
        table_layout_file: Workbook with the layout sheet ('' = see the
            module docstring).
        table_layout_sheet: Layout sheet name ('' = personal setting).
        sessions_dir: "My sessions" folder ('' = personal setting).
        global_sessions_dir: Shared session library ('' = personal setting).
        inputs: Options and defaults per input column name.
    """

    model_config = ConfigDict(extra="ignore")  # fields of newer versions do not block older DLGs

    kind: str = MODE_KIND
    schema_version: int = MODE_SCHEMA_VERSION
    description: str = Field(default="", max_length=1000)
    items_file: str = ""
    id_column: str = ""
    template_file: str = ""
    table_layout_file: str = ""
    table_layout_sheet: str = ""
    sessions_dir: str = ""
    global_sessions_dir: str = ""
    inputs: dict[str, InputSpec] = Field(default_factory=dict)

    @field_validator(*PATH_FIELDS, *TEXT_FIELDS, "description")
    @classmethod
    def _strip(cls, value: str) -> str:
        """Leading/trailing spaces are typing accidents (and make a field look set)."""
        return value.strip()

    @field_validator("inputs")
    @classmethod
    def _input_names(cls, inputs: dict[str, InputSpec]) -> dict[str, InputSpec]:
        """Input column names are stripped, without the ``*`` the layout uses, and not empty."""
        cleaned: dict[str, InputSpec] = {}
        for name, spec in inputs.items():
            key = name.strip().rstrip("*").rstrip()
            if not key:
                raise ValueError("an input column has no name")
            if key in cleaned:
                raise ValueError(f"input column '{key}' is listed twice")
            cleaned[key] = spec
        return cleaned


@dataclass(frozen=True)
class ModeEntry:
    """A mode file in the modes folder, for choosing one.

    Attributes:
        name: Mode name (file name without ``.json``).
        path: The file.
        description: Its description ('' if unreadable).
        error: Why it cannot be used ('' if it can).
    """

    name: str
    path: Path
    description: str = ""
    error: str = ""


@dataclass(frozen=True)
class EffectiveSettings:
    """The settings in use: personal ones with the active mode on top.

    Attributes:
        config: The resulting settings.
        mode_name: Name of the active mode ('' if none is used).
        mode: The active mode (None if none, or it could not be loaded).
        warning: Why the active mode is not used ('' if it is, or none is set).
    """

    config: Config
    mode_name: str = ""
    mode: Mode | None = None
    warning: str = ""


def mode_path(folder: Path, name: str) -> Path:
    """Return the file of a mode.

    Args:
        folder: The modes folder.
        name: The mode name.

    Returns:
        ``<folder>/<name>.json``.

    Raises:
        ModeError: If the name is not usable as a file name.
    """
    problem = mode_name_problem(name)
    if problem:
        raise ModeError(problem)
    return folder / f"{name.strip()}{MODE_SUFFIX}"


def mode_name_problem(name: str) -> str | None:
    """Check a mode name (it becomes the file name).

    Args:
        name: The name.

    Returns:
        A message, or None if the name is fine.
    """
    text = name.strip()
    if not text:
        return "Enter a mode name."
    if len(text) > 100:
        return "Mode name: at most 100 characters."
    if any(ch in text for ch in '<>:"/\\|?*') or any(ord(ch) < 32 for ch in text):
        return 'Mode name: these characters are not allowed: < > : " / \\ | ? *'
    if text.endswith(".") or text.split(".")[0].upper() in WINDOWS_RESERVED_NAMES:
        return f"Mode name: '{text}' cannot be a file name on Windows."
    return None


def load_mode(path: Path) -> Mode:
    """Read a mode file.

    Args:
        path: The file.

    Returns:
        The mode, paths as written in the file.

    Raises:
        ModeError: If the file is missing, not JSON, not a mode file, from a
            newer DLG, or invalid.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ModeError(f"Mode file not found: {path}") from exc
    except OSError as exc:
        raise ModeError(f"Cannot read mode file {path}: {exc.strerror or exc}") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ModeError(f"Mode file {path.name} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("kind") != MODE_KIND:
        raise ModeError(f"{path.name} is not a DLG mode file (no \"kind\": \"{MODE_KIND}\").")
    version = data.get("schema_version", MODE_SCHEMA_VERSION)
    if isinstance(version, int) and version > MODE_SCHEMA_VERSION:
        raise ModeError(f"Mode file {path.name} was made by a newer DLG (format {version}); update DLG.")
    return parse_mode(data, f"Mode file {path.name}")


def parse_mode(data: object, label: str) -> Mode:
    """Validate a mode's contents (from a file or the GUI's editor).

    Args:
        data: The parsed JSON object.
        label: What it is, for the message (e.g. ``Mode file Rig.json``).

    Returns:
        The mode.

    Raises:
        ModeError: Naming every invalid field.
    """
    try:
        return Mode.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            # Pydantic prefixes model-level errors with "Value error, "; the rest of its text is plain.
            f"{'.'.join(str(p) for p in e['loc']) or 'mode'}: {e['msg'].removeprefix('Value error, ')}"
            for e in exc.errors())
        raise ModeError(f"{label} is invalid: {problems}") from exc


def save_mode(mode: Mode, path: Path) -> None:
    """Write a mode file (atomically, creating the folder).

    Args:
        mode: The mode.
        path: Target file.

    Raises:
        ModeError: If the file cannot be written.
    """
    data = mode.model_dump()
    data["kind"], data["schema_version"] = MODE_KIND, MODE_SCHEMA_VERSION
    tmp = path.with_name(f"~{path.stem}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise ModeError(f"Cannot write mode file {path}: {exc.strerror or exc}") from exc


def list_modes(folder: Path | None) -> list[ModeEntry]:
    """List the mode files of the modes folder, by name.

    Args:
        folder: The modes folder (None or missing: no modes).

    Returns:
        One entry per ``*.json`` file; unusable ones carry their ``error``.
    """
    if folder is None or not folder.is_dir():
        return []
    entries: list[ModeEntry] = []
    for path in sorted(folder.glob(f"*{MODE_SUFFIX}"), key=lambda p: p.stem.casefold()):
        if not path.is_file() or path.name.startswith("~"):
            continue  # a temporary file of an interrupted save
        try:
            mode = load_mode(path)
        except ModeError as exc:
            entries.append(ModeEntry(name=path.stem, path=path, error=str(exc)))
            continue
        entries.append(ModeEntry(name=path.stem, path=path, description=mode.description))
    return entries


def resolve_path(text: str, folder: Path) -> Path:
    """Turn a path from a mode file into an absolute path.

    Args:
        text: The path as written (``~`` allowed).
        folder: The mode file's folder, for relative paths.

    Returns:
        The absolute path.
    """
    path = Path(text).expanduser()
    return path if path.is_absolute() else folder / path


def apply_mode(personal: Config, mode: Mode, folder: Path) -> Config:
    """Put a mode's settings on top of the personal ones.

    Args:
        personal: The personal settings (not changed).
        mode: The mode.
        folder: The mode file's folder (for relative paths).

    Returns:
        New settings: every non-empty mode field replaces the personal one.
    """
    changes: dict[str, object] = {name: getattr(mode, name) for name in TEXT_FIELDS if getattr(mode, name)}
    for name in PATH_FIELDS:
        if getattr(mode, name):
            changes[name] = resolve_path(getattr(mode, name), folder)
    if mode.items_file and not mode.table_layout_file:
        # The personal layout file was made for the personal database, not for the mode's.
        changes["table_layout_file"] = None
    return replace(personal, **changes)


def effective_settings(personal: Config) -> EffectiveSettings:
    """Return the settings in use, read afresh (a shared mode file may change any time).

    Args:
        personal: The personal settings, with ``modes_dir`` and ``active_mode``.

    Returns:
        The personal settings with the active mode on top; with a warning
        and the personal settings alone if the mode cannot be used.
    """
    name = personal.active_mode.strip()
    if not name:
        return EffectiveSettings(config=personal)
    if personal.modes_dir is None:
        return EffectiveSettings(config=personal,
                                 warning=f"Mode '{name}' is selected, but no modes folder is set; "
                                         "your own settings are used.")
    try:
        path = mode_path(personal.modes_dir, name)
        mode = load_mode(path)
    except ModeError as exc:
        return EffectiveSettings(config=personal, warning=f"Mode '{name}' cannot be used: {exc} "
                                                          "Your own settings are used.")
    return EffectiveSettings(config=apply_mode(personal, mode, path.parent), mode_name=name, mode=mode)
