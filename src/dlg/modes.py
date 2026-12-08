"""Mode files: the shared setup for one task (database, template, layout, inputs).

A *mode* bundles what a group of users needs for one kind of declared list,
so they do not each have to set it up by hand: the item database, its ID
column, the Word template, the table layout, the session library folders,
and for each input (``*``) column its options and default value.

A mode lives in the modes folder (``modes_dir`` in ``config.toml``, e.g. on
a network drive), in a **folder of its own**: ``<modes>/<Name>/mode.json``,
with its help images in ``<Name>/help/``; the **name is the folder name**.
Older modes are single files, ``<modes>/<Name>.json`` (name = file name);
they still work, and :func:`move_into_folder` turns one into a folder. If
both exist, the folder wins. New modes are always written as folders.
``active_mode`` in ``config.toml`` names the mode in use ('' = none).

* Relative paths in a mode file are resolved against the folder of the mode
  file (the mode's own folder, or the modes folder for a single file), so a
  mode folder can be moved or shared as a whole.
* An empty field falls back to the user's personal setting. Exception: a
  mode that names an item database but no layout file takes the layout from
  that database (a database and its layout belong together), not from the
  personal layout file.
* Without an active mode, DLG works with the personal settings only.
* ``layout`` (format version 2) is the Word table layout made in DLG's
  editor: the Word columns with their mapping and widths, and the header
  cells. It wins over any layout file or sheet (see :class:`LayoutSpec`).
  A mode without a layout is still written as version 1, so DLG 0.9.0 can
  read it.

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

import filecmp
import json
import os
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from dlg.config import Config, empty_input_text_problem, font_size_problem
from dlg.layout import COMBINE_SEPARATOR, EXCEL_DEFAULT_WIDTH, HeaderCell, LayoutColumn, TableLayout
from dlg.sessions import WINDOWS_RESERVED_NAMES

#: Value of ``kind`` that marks a JSON file as a mode file (sessions are JSON too).
MODE_KIND = "dlg-mode"

#: Current mode file format version (2 added ``layout``).
MODE_SCHEMA_VERSION = 2

#: Format version written for a mode without a layout, so older DLGs can still read it.
MODE_SCHEMA_VERSION_NO_LAYOUT = 1

#: Most header rows and Word columns a layout may have (only to catch mistakes).
MAX_HEADER_ROWS = 20
MAX_LAYOUT_COLUMNS = 100

#: File name extension of mode files.
MODE_SUFFIX = ".json"

#: File name of a mode in its own folder (``<modes>/<Name>/mode.json``).
MODE_FILE_NAME = "mode.json"

#: Sub-folder of a mode's folder for its help images.
HELP_FOLDER = "help"

#: Path fields of a mode, as named in :class:`dlg.config.Config`.
PATH_FIELDS = ("items_file", "template_file", "table_layout_file", "sessions_dir", "global_sessions_dir")

#: Text fields of a mode that override the setting of the same name.
TEXT_FIELDS = ("id_column", "table_layout_sheet")

#: Fields about how the Word table is written; None (or '' for the text) = the personal setting.
#: They are left out of the file when not set, and older DLGs ignore them.
FORMAT_FIELDS = ("table_font_size", "mark_empty_inputs", "empty_input_text")

#: Longest accepted option text and number of options per input column.
MAX_OPTION_LENGTH = 500
MAX_OPTIONS = 500

#: Longest help text of an input column, and most help images per column.
MAX_HELP_LENGTH = 5000
MAX_HELP_IMAGES = 20

#: Image types a help image may have (what browsers show in an ``<img>``).
HELP_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                    ".svg": "image/svg+xml", ".webp": "image/webp"}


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
        help: Help shown while the column is filled in, e.g. what its codes
            mean ('' = none; line breaks kept). Values are not checked against it.
        help_images: Image files shown with the help (paths as written;
            relative ones count from the modes folder).
    """

    model_config = ConfigDict(extra="ignore")  # older DLGs ignore help, newer fields are ignored here

    options: list[str] = Field(default_factory=list, max_length=MAX_OPTIONS)
    only_options: bool = False
    default: str = Field(default="", max_length=MAX_OPTION_LENGTH)
    help: str = Field(default="", max_length=MAX_HELP_LENGTH)
    help_images: list[str] = Field(default_factory=list, max_length=MAX_HELP_IMAGES)

    @field_validator("help")
    @classmethod
    def _strip_help(cls, value: str) -> str:
        """Trailing and leading blank space is a typing accident; inner line breaks stay."""
        return value.strip()

    @field_validator("help_images")
    @classmethod
    def _check_images(cls, images: list[str]) -> list[str]:
        """Stripped, no empties or repeats, and only image types a browser shows."""
        cleaned: list[str] = []
        for image in images:
            text = image.strip()
            if not text or text in cleaned:
                continue
            if Path(text).suffix.lower() not in HELP_IMAGE_TYPES:
                allowed = ", ".join(sorted(HELP_IMAGE_TYPES))
                raise ValueError(f"help image '{text}' is not an image file ({allowed})")
            cleaned.append(text)
        return cleaned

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


class LayoutColumnSpec(BaseModel):
    """One Word column of a mode's layout: where its values come from, and its width.

    Exactly one of ``source``, ``input`` and ``blank`` is set.

    Attributes:
        source: A database column, or a list of them: a **combined** cell,
            their values one per line (one name in a list counts as a plain column).
        input: An input column: typed in DLG per item (it need not exist in the database).
        blank: A Word column that stays empty.
        width: Width relative to the other columns (the table fills the page width).
        name: Readable name of a database or combined column ('' = none): DLG's
            heading for it and the default text of its Word header cell. Input
            columns are named by ``input``; blank columns have none (cleared).
    """

    model_config = ConfigDict(extra="ignore")

    source: str | list[str] | None = None
    input: str = ""
    blank: bool = False
    width: float = Field(default=EXCEL_DEFAULT_WIDTH, gt=0, le=1000)
    name: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def _one_kind(self) -> LayoutColumnSpec:
        """Exactly one source kind; names stripped; a one-name list is a plain column."""
        if isinstance(self.source, list):
            names = [n.strip() for n in self.source]
            if not names or not all(names):
                raise ValueError("a combined column needs column names")
            if len(set(names)) != len(names):
                raise ValueError(f"a combined column names a column twice: {', '.join(names)}")
            self.source = names[0] if len(names) == 1 else names
        elif isinstance(self.source, str):
            self.source = self.source.strip() or None
        self.input = self.input.strip().rstrip("*").rstrip()
        kinds = (self.source is not None) + bool(self.input) + self.blank
        if kinds != 1:
            raise ValueError("set exactly one of 'source', 'input' and 'blank'")
        # Only database and combined columns have a separate name (an input column's name is `input`).
        self.name = " ".join(self.name.split()) if self.source is not None else ""
        return self

    @property
    def label(self) -> str:
        """The column as a mapping name: ``A``, ``A + B``, the input name, or ''."""
        if isinstance(self.source, list):
            return " + ".join(self.source)
        return self.source or self.input

    @property
    def heading(self) -> str:
        """Default header text: the readable name if set, else :attr:`label`."""
        return self.name or self.label


class HeaderCellSpec(BaseModel):
    """One (possibly merged) header cell of a mode's layout.

    Attributes:
        row: Header row, from 0 (top).
        col: Word column, from 0 (left).
        row_span: Rows the cell covers (merged down).
        col_span: Columns the cell covers (merged across).
        text: Cell text; ``\n`` is a line break.
        align: ``left``, ``center``, ``right`` or ``justify``.
        valign: ``top``, ``center`` or ``bottom``.
        rotation: '' (horizontal), ``down`` (reads top to bottom) or ``up``.
    """

    model_config = ConfigDict(extra="ignore")

    row: int = Field(ge=0, lt=MAX_HEADER_ROWS)
    col: int = Field(ge=0, lt=MAX_LAYOUT_COLUMNS)
    row_span: int = Field(default=1, ge=1)
    col_span: int = Field(default=1, ge=1)
    text: str = Field(default="", max_length=1000)
    align: Literal["left", "center", "right", "justify"] = "left"
    valign: Literal["top", "center", "bottom"] = "bottom"
    rotation: Literal["", "up", "down"] = ""


class LayoutSpec(BaseModel):
    """A Word table layout made in DLG's editor (a mode's ``layout``).

    Attributes:
        columns: The Word columns, left to right.
        header: The header cells; together they cover every header row and
            column exactly once. Empty: one header row with the column names.
        row_heights: Minimum height (pt) per header row; None = automatic.
    """

    model_config = ConfigDict(extra="ignore")

    columns: list[LayoutColumnSpec] = Field(min_length=1, max_length=MAX_LAYOUT_COLUMNS)
    header: list[HeaderCellSpec] = Field(default_factory=list)
    row_heights: list[float | None] = Field(default_factory=list, max_length=MAX_HEADER_ROWS)

    @model_validator(mode="after")
    def _check_grid(self) -> LayoutSpec:
        """The header cells must cover the grid of header rows × columns exactly once."""
        width = len(self.columns)
        rows = max((c.row + c.row_span for c in self.header), default=1)
        if rows > MAX_HEADER_ROWS:
            raise ValueError(f"at most {MAX_HEADER_ROWS} header rows")
        owner: dict[tuple[int, int], int] = {}
        for i, cell in enumerate(self.header):
            if cell.col + cell.col_span > width:
                raise ValueError(f"header cell at row {cell.row + 1}, column {cell.col + 1} reaches past the "
                                 f"last column ({width})")
            for r in range(cell.row, cell.row + cell.row_span):
                for c in range(cell.col, cell.col + cell.col_span):
                    if (r, c) in owner:
                        raise ValueError(f"header cells overlap at row {r + 1}, column {c + 1}")
                    owner[(r, c)] = i
        if self.header:
            missing = [(r, c) for r in range(rows) for c in range(width) if (r, c) not in owner]
            if missing:
                r, c = missing[0]
                raise ValueError(f"no header cell covers row {r + 1}, column {c + 1}")
        if len(self.row_heights) > rows:
            raise ValueError(f"{len(self.row_heights)} row heights for {rows} header row(s)")
        if any(h is not None and not 0 < h <= 1000 for h in self.row_heights):
            raise ValueError("row heights must be between 0 and 1000 pt")
        return self


def layout_from_spec(spec: LayoutSpec, source: str) -> TableLayout:
    """Turn a mode's layout into DLG's internal table layout (as a layout sheet gives).

    Args:
        spec: The mode's layout (validated).
        source: Its name for messages and the GUI, e.g. ``mode 'Rig'``.

    Returns:
        The layout, before :func:`dlg.layout.apply_layout` matches it to the database.
    """
    columns: list[LayoutColumn] = []
    for i, col in enumerate(spec.columns):
        ref = f"column {i + 1}"
        if col.blank:
            columns.append(LayoutColumn(name="", blank=True, ref=ref))
        elif col.input:
            columns.append(LayoutColumn(name=col.input, user_input=True, ref=ref))
        elif isinstance(col.source, list):
            columns.append(LayoutColumn(name=col.label, ref=ref, parts=tuple(col.source), title=col.name))
        else:
            columns.append(LayoutColumn(name=col.source or "", ref=ref, title=col.name))
    if spec.header:
        cells = [HeaderCell(row=c.row, col=c.col, text=c.text, row_span=c.row_span, col_span=c.col_span,
                            rotation=c.rotation, align=c.align, valign=c.valign) for c in spec.header]
        cells.sort(key=lambda cell: (cell.row, cell.col))
    else:
        # Like a layout sheet with only its mapping row: the column (or readable) names are the header.
        cells = [HeaderCell(0, i, col.heading, valign="bottom") for i, col in enumerate(spec.columns)]
    rows = max((c.row + c.row_span for c in cells), default=1)
    heights = list(spec.row_heights) + [None] * (rows - len(spec.row_heights))
    return TableLayout(columns=columns, header_rows=rows, cells=cells, widths=[c.width for c in spec.columns],
                       source=source, row_heights=heights, from_excel=False)


def spec_from_layout(layout: TableLayout) -> LayoutSpec:
    """Turn a layout (e.g. from an Excel layout sheet) into a mode's layout: *Import from Excel*.

    Pass the layout **after** :func:`dlg.layout.apply_layout`, so names have
    the database's spelling and ``A + B`` cells are resolved into their
    parts. A column the database lacks keeps its name (it is blank with a
    warning again when used), so the editor still shows what was meant.

    Args:
        layout: The layout.

    Returns:
        The same columns, widths, header cells and row heights.
    """
    columns: list[dict[str, object]] = []
    for col, width in zip(layout.columns, layout.widths):
        if col.parts:
            columns.append({"source": list(col.parts), "width": width, "name": col.title})
        elif col.user_input:
            columns.append({"input": col.name, "width": width})
        elif col.name and col.blank and COMBINE_SEPARATOR.search(col.name):
            # A combination with a missing part: keep its parts as written in the sheet.
            columns.append({"source": [p.strip() for p in COMBINE_SEPARATOR.split(col.name)], "width": width})
        elif col.name:
            columns.append({"source": col.name, "width": width, "name": col.title})
        else:
            columns.append({"blank": True, "width": width})
    header = [{"row": c.row, "col": c.col, "row_span": c.row_span, "col_span": c.col_span, "text": c.text,
               "align": c.align, "valign": c.valign, "rotation": c.rotation} for c in layout.cells]
    heights = list(layout.row_heights)
    while heights and heights[-1] is None:
        heights.pop()  # trailing "automatic" heights say nothing
    return LayoutSpec.model_validate({"columns": columns, "header": header, "row_heights": heights})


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
        table_font_size: Word table font size in pt, 0 = the template's
            (None = personal setting).
        mark_empty_inputs: Write ``empty_input_text`` into empty input cells
            (None = personal setting).
        empty_input_text: Text for empty input cells ('' = personal setting).
        inputs: Options and defaults per input column name.
        layout: The Word table layout made in DLG's editor (None = from the
            layout file/sheet as without a mode).
        former_names: Names the mode had before it was renamed, so sessions
            and settings that name it the old way still find it (newest last).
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
    table_font_size: float | None = None
    mark_empty_inputs: bool | None = None
    empty_input_text: str = ""
    inputs: dict[str, InputSpec] = Field(default_factory=dict)
    layout: LayoutSpec | None = None
    former_names: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("former_names")
    @classmethod
    def _former_names(cls, names: list[str]) -> list[str]:
        """Stripped, without empty ones and repeats (first kept)."""
        cleaned: list[str] = []
        for name in (n.strip() for n in names):
            if name and name not in cleaned:
                cleaned.append(name)
        return cleaned

    @field_validator(*PATH_FIELDS, *TEXT_FIELDS, "description")
    @classmethod
    def _strip(cls, value: str) -> str:
        """Leading/trailing spaces are typing accidents (and make a field look set)."""
        return value.strip()

    @field_validator("table_font_size")
    @classmethod
    def _font_size(cls, value: float | None) -> float | None:
        """Same rule as the personal setting (0 = the template's font size)."""
        problem = None if value is None else font_size_problem(value)
        if problem:
            raise ValueError(problem)
        return value

    @field_validator("empty_input_text")
    @classmethod
    def _empty_input_text(cls, value: str) -> str:
        """Same rule as the personal setting, except that '' means "not set"."""
        value = value.strip()
        problem = empty_input_text_problem(value) if value else None
        if problem:
            raise ValueError(problem)
        return value

    def sets(self) -> list[str]:
        """Return the ``Config`` fields this mode replaces.

        Returns:
            Field names, in a fixed order; ``table_layout_file`` also when the
            mode's database or own layout brings the layout.
        """
        names = [n for n in (*TEXT_FIELDS, *PATH_FIELDS) if getattr(self, n)]
        if (self.items_file or self.layout is not None) and "table_layout_file" not in names:
            # The mode's database brings its own layout sheet; a mode layout replaces any.
            names.append("table_layout_file")
        names += [n for n in FORMAT_FIELDS if getattr(self, n) not in (None, "")]
        return names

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
        name: Mode name (its folder's name, or the file name without ``.json``).
        path: The file.
        description: Its description ('' if unreadable).
        error: Why it cannot be used ('' if it can).
        in_folder: True for a mode in its own folder, False for an old single file.
        former_names: Names it had before being renamed.
    """

    name: str
    path: Path
    description: str = ""
    error: str = ""
    in_folder: bool = True
    former_names: tuple[str, ...] = ()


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
        ``<folder>/<name>/mode.json``, or ``<folder>/<name>.json`` for an old
        single-file mode (only when there is no folder mode of that name). A
        mode that does not exist yet gets a folder.

    Raises:
        ModeError: If the name is not usable as a file or folder name.
    """
    problem = mode_name_problem(name)
    if problem:
        raise ModeError(problem)
    own = folder / name.strip() / MODE_FILE_NAME
    single = folder / f"{name.strip()}{MODE_SUFFIX}"
    return single if single.is_file() and not own.is_file() else own


def in_own_folder(path: Path, modes_folder: Path) -> bool:
    """Tell whether a mode file is in a folder of its own (not an old single file).

    Args:
        path: The mode file (from :func:`mode_path`).
        modes_folder: The modes folder.

    Returns:
        True for ``<modes>/<Name>/mode.json``.
    """
    return path.parent != modes_folder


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
    for spec in data["inputs"].values():
        for key in ("help", "help_images"):
            if not spec[key]:
                del spec[key]  # no help: the column is written as an older DLG wrote it
    for name in FORMAT_FIELDS:
        if data[name] in (None, ""):
            del data[name]  # not set: the file stays as an older DLG wrote it
    if not data["former_names"]:
        del data["former_names"]  # never renamed: written as an older DLG wrote it
    if mode.layout is None:
        del data["layout"]  # and version 1: DLG 0.9.0 can still use the mode
    else:
        for column in data["layout"]["columns"]:
            if not column["name"]:
                del column["name"]  # no readable name: the column is written as an older DLG wrote it
    version = MODE_SCHEMA_VERSION if mode.layout is not None else MODE_SCHEMA_VERSION_NO_LAYOUT
    data["kind"], data["schema_version"] = MODE_KIND, version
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
        One entry per sub-folder with a ``mode.json`` and per ``*.json`` file
        (a file whose name a folder also has is left out: the folder wins);
        unusable ones carry their ``error``.
    """
    if folder is None or not folder.is_dir():
        return []
    found: dict[str, Path] = {}
    try:
        children = list(folder.iterdir())
    except OSError:
        return []
    for child in children:
        if child.is_dir() and (child / MODE_FILE_NAME).is_file() and not mode_name_problem(child.name):
            found[child.name] = child / MODE_FILE_NAME
    for child in children:
        if child.suffix == MODE_SUFFIX and child.is_file() and not child.name.startswith("~"):
            found.setdefault(child.stem, child)  # "~…": a temporary file of an interrupted save
    entries: list[ModeEntry] = []
    for name in sorted(found, key=str.casefold):
        path = found[name]
        own = in_own_folder(path, folder)
        try:
            mode = load_mode(path)
        except ModeError as exc:
            entries.append(ModeEntry(name=name, path=path, error=str(exc), in_folder=own))
            continue
        entries.append(ModeEntry(name=name, path=path, description=mode.description, in_folder=own,
                                 former_names=tuple(mode.former_names)))
    return entries


def find_mode(folder: Path, name: str) -> tuple[str, Path]:
    """Find a mode by its name, or by a name it had before being renamed.

    Args:
        folder: The modes folder.
        name: The name (e.g. from a session or ``active_mode``).

    Returns:
        ``(current name, file)``; for a name no mode has or had, the name and
        the file it would have (which does not exist).

    Raises:
        ModeError: If the name is not usable as a file or folder name.
    """
    path = mode_path(folder, name)
    if path.is_file():
        return name.strip(), path
    for entry in list_modes(folder):
        if name.strip() in entry.former_names:
            return entry.name, entry.path
    return name.strip(), path


def rename_mode(modes_folder: Path, old: str, new: str) -> Path:
    """Rename a mode: its folder (or old single file), remembering the old name.

    The old name is added to ``former_names``, so sessions saved under it
    still find the mode.

    Args:
        modes_folder: The modes folder.
        old: Current name.
        new: New name.

    Returns:
        The mode file under its new name.

    Raises:
        ModeError: If a name is not allowed, the mode is missing or unreadable,
            the new name is taken, or the rename or the save fails.
    """
    problem = mode_name_problem(new)
    if problem:
        raise ModeError(problem)
    old, new = old.strip(), new.strip()
    path = mode_path(modes_folder, old)
    if not path.is_file():
        raise ModeError(f"Mode '{old}' not found in {modes_folder}.")
    if new == old:
        raise ModeError("The new name is the same as the old one.")
    mode = load_mode(path)  # refuse a broken file before moving anything
    own = in_own_folder(path, modes_folder)
    current = path.parent if own else path
    target = modes_folder / new if own else modes_folder / f"{new}{MODE_SUFFIX}"
    for taken in (modes_folder / new, modes_folder / f"{new}{MODE_SUFFIX}"):
        # A case-only change finds the mode itself on Windows (names ignore case there).
        if taken.exists() and not os.path.samefile(taken, current):
            raise ModeError(f"A mode or folder named '{new}' already exists in {modes_folder}.")
    try:
        os.rename(current, target)
    except OSError as exc:
        raise ModeError(f"Cannot rename {current} to {target}: {exc.strerror or exc}") from exc
    renamed = target / MODE_FILE_NAME if own else target
    former = [n for n in mode.former_names if n not in (old, new)] + [old]
    save_mode(mode.model_copy(update={"former_names": former}), renamed)
    return renamed


def resolve_path(text: str, folder: Path) -> Path:
    """Turn a path from a mode file into an absolute path.

    Args:
        text: The path as written (``~`` allowed).
        folder: The mode file's folder, for relative paths.

    Returns:
        The absolute path.
    """
    path = Path(text).expanduser()
    # normpath: "../x" must also work from a mode folder that is not created yet (Linux needs it to exist).
    return path if path.is_absolute() else Path(os.path.normpath(folder / path))


def path_text(target: Path, folder: Path) -> str:
    """Write a path for a mode file in ``folder``: relative (with ``/``) where possible.

    Args:
        target: An absolute path.
        folder: The mode file's folder.

    Returns:
        The relative path, or ``target`` itself when there is none (another drive on Windows).
    """
    try:
        return os.path.relpath(target, folder).replace(os.sep, "/")
    except ValueError:
        return str(target)


def _inside(path: Path, folder: Path) -> bool:
    """True if ``path`` lies inside ``folder`` (both normalised; case ignored where the OS does)."""
    a, b = os.path.normcase(os.path.normpath(path)), os.path.normcase(os.path.normpath(folder))
    return a.startswith(b.rstrip(os.sep) + os.sep)


def _help_destination(source: Path, help_dir: Path, taken: set[Path]) -> Path:
    """A file name in ``help_dir`` for a copy of ``source``: its own name, numbered if another file has it.

    A file of that name with the same content is reused (no second copy).
    """
    candidate, n = help_dir / source.name, 2
    while candidate in taken or (candidate.exists() and not filecmp.cmp(candidate, source, shallow=False)):
        candidate = help_dir / f"{source.stem} ({n}){source.suffix}"
        n += 1
    return candidate


def relocate_mode(mode: Mode, old_folder: Path, new_folder: Path) -> tuple[Mode, list[tuple[Path, Path]]]:
    """Prepare a mode for a new place (*Move into own folder*, *Save as…* under another name).

    Relative paths are rewritten so they still point to the same files.
    Help images inside ``old_folder`` are to be **copied** into
    ``new_folder/help/`` (the new mode then has its own); the others keep
    pointing where they did. Absolute paths stay as they are.

    Args:
        mode: The mode, paths as written for ``old_folder``.
        old_folder: Folder its relative paths count from now.
        new_folder: Folder of the new mode file.

    Returns:
        The rewritten mode, and the ``(source, target)`` image copies to make
        (see :func:`copy_files`); a target that already holds the same file is not listed.
    """
    changes: dict[str, object] = {}
    for name in PATH_FIELDS:
        text = getattr(mode, name)
        if text and not Path(text).expanduser().is_absolute():
            changes[name] = path_text(resolve_path(text, old_folder), new_folder)
    copies: list[tuple[Path, Path]] = []
    targets: dict[Path, Path] = {}  # source -> its copy: an image several columns use is copied once
    inputs: dict[str, InputSpec] = {}
    for column, spec in mode.inputs.items():
        images: list[str] = []
        for text in spec.help_images:
            if Path(text).expanduser().is_absolute():
                images.append(text)
                continue
            source = resolve_path(text, old_folder)
            if source.is_file() and _inside(source, old_folder):
                target = targets.get(source)
                if target is None:
                    target = _help_destination(source, new_folder / HELP_FOLDER, set(targets.values()))
                    targets[source] = target
                    if not target.exists():
                        copies.append((source, target))
                images.append(f"{HELP_FOLDER}/{target.name}")
            else:
                images.append(path_text(source, new_folder))  # missing or elsewhere: still the same file
        inputs[column] = spec.model_copy(update={"help_images": images})
    changes["inputs"] = inputs
    return mode.model_copy(update=changes), copies


def copy_files(copies: list[tuple[Path, Path]]) -> None:
    """Make the copies :func:`relocate_mode` asks for (creating folders).

    Raises:
        ModeError: If a file cannot be copied.
    """
    for source, target in copies:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        except OSError as exc:
            raise ModeError(f"Cannot copy {source} to {target}: {exc.strerror or exc}") from exc


def copy_help_image(source: Path, mode_folder: Path) -> str:
    """Take a help image into a mode: *Add image…* in the editor.

    An image inside the mode's folder is used where it is; one from elsewhere
    is copied into the mode's ``help/`` folder (a same-named different file
    gets a number), so the mode folder holds everything it needs.

    Args:
        source: The chosen image (absolute).
        mode_folder: The mode's folder.

    Returns:
        The path to write in the mode, relative to ``mode_folder``.

    Raises:
        ModeError: If the file is not an image type a help image may have, is
            missing, or cannot be copied.
    """
    if source.suffix.lower() not in HELP_IMAGE_TYPES:
        raise ModeError(f"Not a help image type ({', '.join(HELP_IMAGE_TYPES)}): {source.name}")
    if not source.is_file():
        raise ModeError(f"Image not found: {source}")
    if _inside(source, mode_folder):
        return path_text(source, mode_folder)
    target = _help_destination(source, mode_folder / HELP_FOLDER, set())
    if not target.exists():
        copy_files([(source, target)])
    return f"{HELP_FOLDER}/{target.name}"


def move_into_folder(modes_folder: Path, name: str) -> Path:
    """Turn an old single-file mode into a mode with its own folder.

    ``<modes>/<Name>.json`` becomes ``<modes>/<Name>/mode.json``; the help
    images it names from the modes folder are copied into ``<Name>/help/``
    (other modes may use them too, so they are not moved), and relative paths
    are rewritten so they still point to the same files.

    Args:
        modes_folder: The modes folder.
        name: The mode.

    Returns:
        The new mode file.

    Raises:
        ModeError: If the name is not allowed, the mode is not a single file,
            the folder already holds a mode, or a file cannot be read, copied or written.
    """
    problem = mode_name_problem(name)
    if problem:
        raise ModeError(problem)
    old = modes_folder / f"{name.strip()}{MODE_SUFFIX}"
    new = modes_folder / name.strip() / MODE_FILE_NAME
    if new.exists():
        raise ModeError(f"Mode '{name.strip()}' already has its own folder: {new.parent}")
    if not old.is_file():
        raise ModeError(f"Mode file not found: {old}")
    mode, copies = relocate_mode(load_mode(old), modes_folder, new.parent)
    copy_files(copies)
    save_mode(mode, new)
    try:
        old.unlink()
    except OSError as exc:
        # Both now exist and the folder wins, so the mode works; only the old file is left over.
        raise ModeError(f"Moved, but the old file could not be removed: {old} ({exc.strerror or exc})") from exc
    return new


def help_image_path(mode: Mode, folder: Path, column: str, index: int) -> Path:
    """Return the file of one help image of a mode's input column.

    Only images the mode names can be reached this way, so the server never
    hands out other files.

    Args:
        mode: The mode.
        folder: The mode file's folder (for relative paths).
        column: The input column's name.
        index: Position in the column's ``help_images``.

    Returns:
        The absolute path (not checked for existence).

    Raises:
        ModeError: If the column has no such image.
    """
    spec = mode.inputs.get(column)
    if spec is None or not 0 <= index < len(spec.help_images):
        raise ModeError(f"Input column '{column}' has no help image {index + 1}.")
    return resolve_path(spec.help_images[index], folder)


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
    for name in FORMAT_FIELDS:
        if getattr(mode, name) not in (None, ""):
            changes[name] = getattr(mode, name)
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
        # A renamed mode is still found under the name these settings were saved with.
        name, path = find_mode(personal.modes_dir, name)
        mode = load_mode(path)
    except ModeError as exc:
        return EffectiveSettings(config=personal, warning=f"Mode '{name}' cannot be used: {exc} "
                                                          "Your own settings are used.")
    return EffectiveSettings(config=apply_mode(personal, mode, path.parent), mode_name=name, mode=mode)
