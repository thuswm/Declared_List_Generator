"""FastAPI application: JSON API plus the static browser GUI.

Normally started through ``python -m dlg`` (see README). File locations come from
the per-user :class:`dlg.config.Config` (see ``dlg/config.py``).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from dlg import get_version
from dlg.config import (
    Config, ConfigError, database_age_problem, empty_input_text_problem, font_size_problem, save_config,
)
from dlg.docgen import (
    DocgenError, OutputLockedError, check_template, column_weights, fill_empty_inputs, generate_declared_list,
    replace_items_table, save_document, table_page,
)
from dlg.docmeta import DocumentInfo
from dlg.docread import DocReadError, read_document
from dlg.docsource import DocumentSource, FileSource
from dlg.filebrowser import BrowseError, Listing, list_folder
from dlg.freshness import DATE_FORMAT, file_modified, stale_warning
from dlg.layout import (
    HeaderCell, LayoutError, TableLayout, apply_layout, columns_in_layout_order, load_layout, titled_columns,
)
from dlg.models import Column, Item, ItemTable, Session
from dlg.modes import (
    HELP_IMAGE_TYPES, InputSpec, LayoutSpec, Mode, ModeError, apply_mode, copy_files, copy_help_image,
    effective_settings, help_image_path, in_own_folder, layout_from_spec, list_modes, load_mode, mode_path,
    move_into_folder, parse_mode, relocate_mode, rename_mode, save_mode, spec_from_layout,
)
from dlg.opener import OpenError, Opener, open_path
from dlg.review import DIFFERENT, OK, UNKNOWN, review_document
from dlg.sessions import WINDOWS_RESERVED_NAMES, SessionError, SessionNotFoundError, SessionStore
from dlg.sources.excel import ExcelItemSource, ItemSourceError
from dlg import wordsource
from dlg.wordsource import WordSource, WordUnavailableError

STATIC_DIR = Path(__file__).resolve().parent / "static"
#: Characters Windows does not allow in file names (checked on every platform so a
#: name that works on Linux also works on Windows).
_BAD_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

#: File types the browse dialog can list (item database, Word template).
BROWSE_EXTENSIONS = frozenset({".xlsx", ".docx"})

#: Client addresses treated as "this computer" for the local-only endpoints.
LOCAL_CLIENTS = frozenset({"127.0.0.1", "::1", "localhost"})


def require_local(request: Request) -> None:
    """Refuse requests that do not come from this computer.

    The folder browser and settings reveal and change local paths, so they
    stay local even if the server is started with ``--host`` on a network.

    Args:
        request: The incoming request.

    Raises:
        HTTPException: 403 for any other client.
    """
    host = request.client.host if request.client else ""
    if host not in LOCAL_CLIENTS:
        raise HTTPException(status_code=403, detail="Only available on the computer running the tool.")


class HeadersResponse(BaseModel):
    """Headers of an item database that can be chosen as the ID column.

    Attributes:
        headers: Header texts in sheet order (no ``#`` or ``*`` columns).
        modified: The file's last-modified time, ``YYYY-MM-DD HH:MM`` (local).
    """

    headers: list[str]
    modified: str = ""


class SettingsResponse(BaseModel):
    """Settings editable in the GUI (``GET``/``PUT /api/settings``).

    Attributes:
        items_file: Excel item database.
        id_column: Header of the database column holding the unique item IDs.
        template_file: Word template with the ``{{DECLARED_LIST}}`` placeholder.
        output_dir: Folder for generated Word documents.
        sessions_dir: The user's session library folder.
        global_sessions_dir: Shared session library folder ('' if not set).
        table_layout_file: Workbook with the Word layout sheet ('' = the item database).
        table_layout_sheet: Name of the Word layout sheet.
        table_font_size: Word table font size in pt (0 = template font).
        mark_empty_inputs: Write ``empty_input_text`` into empty input cells in Word.
        empty_input_text: Text for empty input cells (e.g. ``TBD``).
        max_database_age_days: Warn when the item database is older than
            this many days (0 = off).
        modes_dir: Folder holding the mode files ('' if not set).
        config_file: Configuration file the settings are saved to ('' if none).
    """

    items_file: str
    id_column: str
    template_file: str
    output_dir: str
    sessions_dir: str
    global_sessions_dir: str
    table_layout_file: str
    table_layout_sheet: str
    table_font_size: float
    mark_empty_inputs: bool
    empty_input_text: str
    max_database_age_days: int
    modes_dir: str = ""
    config_file: str


class SettingsUpdate(BaseModel):
    """Body of ``PUT /api/settings``; absent fields are left unchanged.

    Attributes:
        items_file: New Excel item database (absolute path to an existing .xlsx).
        id_column: New ID column header (non-empty).
        template_file: New Word template (absolute path to an existing .docx
            containing the placeholder).
        output_dir: New output folder (absolute path to an existing folder).
        sessions_dir: New user session library (absolute path to an existing folder).
        global_sessions_dir: New shared session library (existing folder, or
            '' to unset it).
        table_layout_file: New layout workbook (existing .xlsx, or '' for the
            item database).
        table_layout_sheet: New layout sheet name (non-empty).
        table_font_size: New Word table font size in pt (0 = template font,
            else 4–72 in steps of 0.5).
        mark_empty_inputs: Write ``empty_input_text`` into empty input cells.
        empty_input_text: New text for empty input cells (non-empty).
        max_database_age_days: New database age limit in days (0 = off).
        modes_dir: New modes folder (existing folder, or '' to unset it).
    """

    items_file: str | None = None
    id_column: str | None = Field(default=None, max_length=200)
    template_file: str | None = None
    output_dir: str | None = None
    sessions_dir: str | None = None
    global_sessions_dir: str | None = None
    table_layout_file: str | None = None
    table_layout_sheet: str | None = Field(default=None, max_length=100)
    table_font_size: float | None = None
    mark_empty_inputs: bool | None = None
    empty_input_text: str | None = None
    max_database_age_days: int | None = None
    modes_dir: str | None = None


class ModeInfo(BaseModel):
    """A mode file in the modes folder.

    Attributes:
        name: Mode name (its folder's name, or the file name without ``.json``).
        description: Its description.
        error: Why it cannot be used ('' if it can).
        in_folder: True for a mode in its own folder, False for an old single file.
        former_names: Names it had before being renamed (sessions may still use them).
    """

    name: str
    description: str = ""
    error: str = ""
    in_folder: bool = True
    former_names: list[str] = Field(default_factory=list)


class InUse(BaseModel):
    """The document setup in use: the personal settings with the active mode on top.

    Attributes:
        items_file: Item database.
        id_column: ID column header.
        template_file: Word template.
        table_layout_file: Workbook with the layout sheet ('' = the item database).
        table_layout_sheet: Layout sheet name.
        table_font_size: Word table font size in pt (0 = template font).
        mark_empty_inputs: Write ``empty_input_text`` into empty input cells.
        empty_input_text: Text for empty input cells.
    """

    items_file: str
    id_column: str
    template_file: str
    table_layout_file: str
    table_layout_sheet: str
    table_font_size: float
    mark_empty_inputs: bool
    empty_input_text: str


class ModesResponse(BaseModel):
    """Response of ``GET /api/modes`` and ``PUT /api/modes/active``.

    Attributes:
        modes_dir: The modes folder ('' if not set: modes are not used).
        selected: Mode selected in the settings ('' = none).
        active: Mode in use ('' if none, or the selected one cannot be used).
        warning: Why the selected mode is not used ('' if it is).
        modes: The mode files, by name.
        overrides: Settings the active mode replaces (``Config`` field names).
        sessions_dir: "My sessions" folder in use (the mode's or the personal one).
        global_sessions_dir: Shared library folder in use ('' if none).
        in_use: The document setup in use (what the Mode tab summarises).
    """

    modes_dir: str
    selected: str
    active: str
    warning: str = ""
    modes: list[ModeInfo]
    overrides: list[str] = Field(default_factory=list)
    sessions_dir: str
    global_sessions_dir: str = ""
    in_use: InUse | None = None


class ActiveModeRequest(BaseModel):
    """Body of ``PUT /api/modes/active``.

    Attributes:
        name: Mode to use ('' = no mode: the personal settings alone).
    """

    name: str = Field(default="", max_length=200)


class ModeFile(BaseModel):
    """A mode's contents for the editor (``GET``/``PUT /api/modes/file``).

    Attributes:
        name: Mode name (its folder's name, or the file name without ``.json``).
        mode: The fields as in the file (see :class:`dlg.modes.Mode`); paths as written.
        overwrite: On ``PUT``: replace an existing mode of that name (otherwise 409).
        from_name: On ``PUT``: the mode the editor's relative paths count from
            ('' = a new mode). Saving under another name rewrites them for the
            new folder and copies help images along (*Save as…*).
        path: The file (responses only).
        folder: Folder its relative paths count from (responses only).
        in_folder: True if the mode has its own folder (responses only).
    """

    name: str = Field(max_length=200)
    mode: dict[str, Any]
    overwrite: bool = False
    from_name: str = Field(default="", max_length=200)
    path: str = ""
    folder: str = ""
    in_folder: bool = True


class ModeColumnsRequest(BaseModel):
    """Body of ``POST /api/modes/columns``.

    Attributes:
        mode: The mode as edited (not saved yet).
        name: The mode's name, whose folder its relative paths count from
            ('' = a new mode: the modes folder).
    """

    mode: dict[str, Any]
    name: str = Field(default="", max_length=200)


class ModeNameRequest(BaseModel):
    """Body of ``POST /api/modes/move-to-folder``.

    Attributes:
        name: The mode.
    """

    name: str = Field(max_length=200)


class ModeRenameRequest(BaseModel):
    """Body of ``POST /api/modes/rename``.

    Attributes:
        name: The mode's current name.
        new_name: Its new name.
    """

    name: str = Field(max_length=200)
    new_name: str = Field(max_length=200)


class HelpImageCopyRequest(BaseModel):
    """Body of ``POST /api/modes/help-image/copy``.

    Attributes:
        name: The (saved) mode the image is for.
        path: The chosen image.
    """

    name: str = Field(max_length=200)
    path: str = Field(max_length=1000)


class HelpImageCopyResponse(BaseModel):
    """Answer of ``POST /api/modes/help-image/copy``.

    Attributes:
        image: The path to write in the mode (relative to its folder).
    """

    image: str


class LayoutImportRequest(BaseModel):
    """Body of ``POST /api/modes/import-layout``.

    Attributes:
        mode: The mode as edited (its database, layout file and sheet are the defaults).
        file: Workbook to import from ('' = the mode's layout file, else its item database).
        sheet: Layout sheet name ('' = the mode's layout sheet setting).
        name: The mode's name ('' = a new mode), see :class:`ModeColumnsRequest`.
    """

    mode: dict[str, Any]
    name: str = Field(default="", max_length=200)
    file: str = Field(default="", max_length=1000)
    sheet: str = Field(default="", max_length=100)


class LayoutImportResponse(BaseModel):
    """An Excel layout sheet turned into a mode's layout (``POST /api/modes/import-layout``).

    Attributes:
        layout: The layout, in the mode file's format (:class:`dlg.modes.LayoutSpec`).
        source: The sheet it came from, e.g. ``layout.xlsx › Word layout``.
        warnings: Problems found on the way (as for the sheet itself).
    """

    layout: dict[str, Any]
    source: str
    warnings: list[str] = Field(default_factory=list)


class LayoutPreviewResponse(BaseModel):
    """The layout editor's preview (``POST /api/modes/layout-preview``).

    Attributes:
        layout: The Word table as the mode's layout gives it (as for *Check Word table…*).
        database_columns: The columns of the mode's item database (for the pick lists).
        id_column: The ID column.
    """

    layout: LayoutResponse
    database_columns: list[Column]
    id_column: str


class ModeColumnsResponse(BaseModel):
    """The input columns a mode's database and layout give (``POST /api/modes/columns``).

    Attributes:
        input_columns: Names of the input (``*``) columns, Word table order first.
        source: Item database and layout they come from, for the editor.
    """

    input_columns: list[str]
    source: str


class InfoResponse(BaseModel):
    """Response of ``GET /api/info``.

    Attributes:
        version: Application version from ``pyproject.toml``.
        word: Documents open in MS Word can be used (Windows with pywin32);
            the GUI then offers *Open from Word…*.
    """

    version: str
    word: bool = False


class ItemsResponse(BaseModel):
    """Response of ``GET /api/items``.

    Attributes:
        source: Name of the item database.
        id_column: Name of the column holding the unique item IDs.
        columns: Shown columns, in database order (then input columns that
            only the layout sheet adds).
        items: All selectable items.
        layout: Where the Word table layout comes from (e.g.
            ``items.xlsx › Word layout``); '' for the automatic table.
        word_columns: Columns of the Word table, in order (blank columns
            marked ``(blank)``).
        warnings: Word table layout problems that do not stop the export.
        database_modified: Last-modified time of the item database file,
            ``YYYY-MM-DD HH:MM`` (local).
        database_warning: Warning when the database is older than the limit ('' if not).
        mode: Name of the mode in use ('' = personal settings only).
        mode_warning: Why the selected mode is not used ('' if it is, or none is selected).
        input_options: The mode's options and default per input column (only
            columns the table has as input columns; empty without a mode).
    """

    source: str
    id_column: str
    columns: list[Column]
    items: list[Item]
    layout: str = ""
    word_columns: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    database_modified: str = ""
    database_warning: str = ""
    mode: str = ""
    mode_warning: str = ""
    input_options: dict[str, InputSpec] = Field(default_factory=dict)


class LayoutColumnInfo(BaseModel):
    """One Word table column in ``GET /api/layout``.

    Attributes:
        label: Display text (blank columns marked ``(blank)``).
        user_input: True for an input (``*``) column.
        blank: True if the column is exported empty.
    """

    label: str
    user_input: bool = False
    blank: bool = False


class HeaderCellInfo(BaseModel):
    """One (possibly merged) Word header cell in ``GET /api/layout``.

    Attributes:
        row: Zero-based header row.
        col: Zero-based column.
        text: Cell text (may contain line breaks).
        row_span: Header rows covered.
        col_span: Columns covered.
        rotation: '' (horizontal), ``down`` or ``up``.
        align: Horizontal alignment as in Excel (``left``/``center``/``right``/``justify``).
        valign: Vertical alignment as in Excel (``top``/``center``/``bottom``).
    """

    row: int
    col: int
    text: str
    row_span: int = 1
    col_span: int = 1
    rotation: str = ""
    align: str = "left"
    valign: str = "center"


class LayoutResponse(BaseModel):
    """Response of ``GET /api/layout``: the Word table as it will be exported.

    Attributes:
        source: Origin of the layout ('' for the automatic table).
        header_rows: Number of header rows.
        columns: Word table columns, in order.
        cells: Header cells covering the ``header_rows`` x ``len(columns)`` grid.
        widths: Relative column widths as fractions of the table width (sum 1).
        warnings: Layout problems that do not stop the export (plus, in
            this response only, a hint when the font sizes differ).
        excel_width_cm: Approximate table width in the layout sheet (None
            for the automatic table).
        word_width_cm: Table width in Word (None if the template cannot be read).
        excel_font_size: Header font size in the layout sheet, pt.
        word_font_size: Font size of the Word table, pt.
    """

    source: str
    header_rows: int
    columns: list[LayoutColumnInfo]
    cells: list[HeaderCellInfo]
    widths: list[float]
    warnings: list[str] = Field(default_factory=list)
    excel_width_cm: float | None = None
    word_width_cm: float | None = None
    excel_font_size: float | None = None
    word_font_size: float | None = None


class SessionSummary(BaseModel):
    """Short description of a saved session for listings.

    Attributes:
        name: Session name.
        configuration_name: Configuration the selection belongs to.
        modified: Last modification time.
        source: Item database the selection was made from.
        count: Number of selected items.
    """

    name: str
    configuration_name: str
    modified: datetime
    source: str
    count: int


class LibraryEntry(SessionSummary):
    """A session file in a library folder (``GET /api/library``).

    Attributes:
        file: File name, e.g. ``Project A.json``.
        path: Full path, used to load or delete exactly this file.
    """

    file: str
    path: str


class SkippedFile(BaseModel):
    """A ``.json`` file in a library folder that is not a readable session.

    Attributes:
        file: File name.
        error: Why it was skipped.
    """

    file: str
    error: str


class LibraryResponse(BaseModel):
    """Response of ``GET /api/library``.

    Attributes:
        folder: The folder that was listed.
        sessions: Readable sessions, most recently modified first.
        skipped: Files that could not be read as sessions.
    """

    folder: str
    sessions: list[LibraryEntry]
    skipped: list[SkippedFile]


class DocumentOpenRequest(BaseModel):
    """Body of ``POST /api/document/open`` and ``POST /api/review``.

    Attributes:
        path: Full path of a declared list document (.docx) on this computer,
            or with ``word`` the location (path or URL) of a document open in Word.
        word: Read the document from MS Word instead of a file.
    """

    path: str = Field(min_length=1, max_length=2000)
    word: bool = False


class WordDocumentInfo(BaseModel):
    """A document open in MS Word (``GET /api/word/documents``).

    Attributes:
        name: Word's name for it.
        location: Full path or URL; pass it as ``path`` with ``word`` set.
        read_only: Open read-only (e.g. not checked out): it can be read and
            reviewed, but not updated.
    """

    name: str
    location: str
    read_only: bool


class WordDocumentsResponse(BaseModel):
    """Response of ``GET /api/word/documents``.

    Attributes:
        documents: The documents open in Word, in Word's order.
    """

    documents: list[WordDocumentInfo]


class DocumentOpenResponse(BaseModel):
    """A declared list document read back into a selection (``POST /api/document/open``).

    Attributes:
        path: The document's full path (in Word: its path or URL).
        file_name: Its file name.
        word: The document is open in MS Word (read from there, updated there).
        selected_ids: IDs in the document's table that the database has, in document order.
        unknown_ids: IDs in the table that the database no longer has.
        user_values: Values of input (``*``) columns per item ID; cells holding
            the *empty input* text (e.g. ``TBD``) count as empty and are left out.
        configuration_name: Configuration name recorded at export ('' if unknown).
        session_name: Session name recorded at export ('' if unknown).
        exported: Export time recorded in the document, ``YYYY-MM-DD HH:MM`` local ('' if unknown).
        version: DLG version that exported it ('' if unknown, e.g. before 0.7.0).
        warnings: Problems met while reading the table.
    """

    path: str
    file_name: str
    word: bool = False
    selected_ids: list[str]
    unknown_ids: list[str]
    user_values: dict[str, dict[str, str]]
    configuration_name: str = ""
    session_name: str = ""
    exported: str = ""
    version: str = ""
    warnings: list[str] = Field(default_factory=list)


class ReviewColumnInfo(BaseModel):
    """A compared column in ``POST /api/review``.

    Attributes:
        key: Database column name (key into the row values).
        header: Header text in the document.
    """

    key: str
    header: str


class ReviewRowInfo(BaseModel):
    """One reviewed document row.

    Attributes:
        number: Row number in the table (1 = first item row).
        id: Item ID.
        status: ``ok``, ``different`` or ``unknown`` (ID not in the database).
        duplicate: The ID appears in more than one row.
        values: Document value per compared column.
        database: Database value of each differing column.
    """

    number: int
    id: str
    status: str
    duplicate: bool = False
    values: dict[str, str]
    database: dict[str, str] = Field(default_factory=dict)


class ReviewResponse(BaseModel):
    """Response of ``POST /api/review``: a document's table compared with the database.

    Attributes:
        path: The document's full path.
        file_name: Its file name.
        columns: Compared columns, in document order.
        skipped: Headers of columns not compared (input, blank, unmatched).
        rows: Reviewed rows, in document order.
        counts: Rows per status (``ok``, ``different``, ``unknown``) plus ``duplicate``.
        warnings: Problems met while reading the table.
    """

    path: str
    file_name: str
    columns: list[ReviewColumnInfo]
    skipped: list[str]
    rows: list[ReviewRowInfo]
    counts: dict[str, int]
    warnings: list[str] = Field(default_factory=list)


class OpenRequest(BaseModel):
    """Body of ``POST /api/open``.

    Attributes:
        file_name: Name of an exported document in the output folder (as
            returned by the export); not a path.
        path: Instead of ``file_name``: full path of a document opened or
            written by this run of the tool (e.g. one updated in place).
        folder: True to show the output folder (with the file selected where
            the system supports it) instead of opening the document.
    """

    file_name: str = Field(default="", max_length=260)
    path: str = Field(default="", max_length=1000)
    folder: bool = False


class OpenSettingRequest(BaseModel):
    """Body of ``POST /api/open-setting``.

    Attributes:
        setting: Which saved setting to open: the item database, the Word
            template, the table layout workbook or the output folder.
    """

    setting: Literal["items_file", "template_file", "table_layout_file", "output_dir"]


class SaveSessionRequest(BaseModel):
    """Body of ``POST /api/sessions``.

    Attributes:
        name: Session name (an existing session of that name is overwritten).
        configuration_name: Configuration the selection belongs to.
        selected_ids: IDs of the selected items.
        user_values: Values typed by the user, per item ID and column name.
        folder: Folder to save into ("Save to…"); empty for the user's library.
    """

    name: str = Field(min_length=1, max_length=200)
    configuration_name: str = Field(default="", max_length=500)
    selected_ids: list[str]
    user_values: dict[str, dict[str, str]] = Field(default_factory=dict)
    folder: str = ""


class SavedSession(Session):
    """Response of ``POST /api/sessions``: the stored session and where it was written.

    Attributes:
        path: The session file.
    """

    path: str


class ExportRequest(BaseModel):
    """Body of ``POST /api/export``.

    Attributes:
        selected_ids: IDs of the items to put in the declared list.
        user_values: Values typed by the user for the user-input columns,
            per item ID and column name.
        file_name: Name of the Word file in the output folder (``.docx`` optional).
        configuration_name: Text for ``{{CONFIGURATION_NAME}}`` in the template.
        session_name: Session name, recorded in the document's properties.
        overwrite: Replace an existing file of that name (otherwise 409).
        document_path: Declared list document to update instead of starting
            from the template ('' = template). Local requests only.
        document_in_word: ``document_path`` is the location of a document
            open in MS Word; it is read from Word, and ``in_place`` updates it
            in Word (unsaved, one Undo step) instead of writing a file.
        in_place: Write the update back into ``document_path`` (after a
            backup) instead of to ``file_name`` in the output folder.
    """

    selected_ids: list[str]
    user_values: dict[str, dict[str, str]] = Field(default_factory=dict)
    file_name: str = Field(default="declared_list", max_length=200)
    configuration_name: str = Field(default="", max_length=500)
    session_name: str = Field(default="", max_length=200)
    overwrite: bool = False
    document_path: str = Field(default="", max_length=2000)
    document_in_word: bool = False
    in_place: bool = False


class ExportResponse(BaseModel):
    """Result of ``POST /api/export``.

    Attributes:
        path: Full path of the written file.
        file_name: Its file name.
        count: Number of items in the declared list.
        warnings: Word table layout problems (the document was still written).
        empty_inputs: Number of empty cells per input column of the Word
            table, only columns with at least one, in table order.
        empty_input_text: Text written into those cells; '' when they were
            left empty (setting off).
        database_warning: Warning when the item database is older than the
            limit ('' if not); the document was still written.
        backup: Backup copy made before updating a document in place ('' if none).
        in_word: The document was updated in MS Word and is not saved yet.
        notes: Other things to know about the written document.
    """

    path: str
    file_name: str
    count: int
    warnings: list[str] = Field(default_factory=list)
    empty_inputs: dict[str, int] = Field(default_factory=dict)
    empty_input_text: str = ""
    database_warning: str = ""
    backup: str = ""
    in_word: bool = False
    notes: list[str] = Field(default_factory=list)


def output_file_name(name: str) -> str:
    """Validate a user-given output file name and add ``.docx``.

    Invalid names are rejected rather than silently changed, so the user
    gets exactly the file name they see confirmed.

    Args:
        name: File name as typed (with or without ``.docx``).

    Returns:
        The file name ending in ``.docx``.

    Raises:
        HTTPException: 400 if the name is empty, contains characters not
            allowed on Windows, or is a reserved Windows device name.
    """
    stem = name.strip()
    if stem.lower().endswith(".docx"):
        stem = stem[: -len(".docx")]
    stem = stem.rstrip(" .")  # Windows silently drops trailing dots/spaces
    if not stem:
        raise HTTPException(status_code=400, detail="Enter a file name for the Word document.")
    if _BAD_FILENAME_CHARS.search(stem):
        raise HTTPException(
            status_code=400, detail='A file name cannot contain any of these characters: < > : " / \\ | ? *'
        )
    if stem.split(".")[0].upper() in WINDOWS_RESERVED_NAMES:
        raise HTTPException(status_code=400, detail=f"'{stem}' is reserved by Windows; choose another file name.")
    return f"{stem}.docx"


def _checked_path(value: str, label: str) -> Path:
    """Turn a user-supplied path into an absolute Path.

    Args:
        value: Path text from the GUI.
        label: What the path is for (used in error messages).

    Returns:
        The path.

    Raises:
        HTTPException: 400 if the path is empty or relative (it would be
            resolved against the server's working folder, which is surprising).
    """
    path = Path(value.strip()).expanduser()
    if not value.strip() or not path.is_absolute():
        raise HTTPException(status_code=400, detail=f"{label}: enter a full path, e.g. chosen with Browse.")
    return path


def create_app(
    settings: Config | None = None,
    config_path: Path | None = None,
    on_shutdown: Callable[[], None] | None = None,
    opener: Opener = open_path,
    word_connect: wordsource.Connect | None = None,
) -> FastAPI:
    """Build the FastAPI application.

    Args:
        settings: Configuration; defaults to the built-in :class:`Config`
            defaults (the per-user file is loaded by the launcher).
        config_path: File that settings changed in the GUI are saved to;
            None keeps changes in memory only (used by tests).
        on_shutdown: Called to stop the server when the user clicks Exit;
            None disables the Exit endpoint (no server to stop).
        opener: Opens a document or its folder on the desktop (injectable so
            tests do not start real programs).
        word_connect: Returns the MS Word application object; None for the
            running Word, when pywin32 is available. Given (tests), documents
            open in "Word" are always offered.

    Returns:
        The configured application.
    """
    cfg = settings or Config()
    # Documents opened or written by this run: the only full paths /api/open accepts.
    documents: set[Path] = set()
    app = FastAPI(title="Declared List Generator", version=get_version())
    word_available = word_connect is not None or wordsource.available()

    @app.middleware("http")
    async def no_cache(request: Request, call_next: Callable) -> Response:
        """Make the browser revalidate every response before using a cached copy.

        Without a ``Cache-Control`` header browsers cache the GUI files
        heuristically, so after an update the old ``app.js`` kept running until
        the user pressed F5 (seen on Windows). ``no-cache`` still allows the
        cache, but only after a cheap conditional request (304 when unchanged,
        thanks to the ETag/Last-Modified that ``StaticFiles`` sends).
        """
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-cache")
        return response

    def current() -> Config:
        """Return the settings in use: the personal ones with the active mode's on top.

        Read afresh on every call: the settings can change at runtime, and a
        shared mode file may be edited by someone else. ``cfg`` itself stays
        the personal settings (what Settings and *Your own setup…* show and save).
        """
        return effective_settings(cfg).config

    def source(now: Config | None = None) -> ExcelItemSource:
        """Return the item source for the *current* settings (they can change at runtime).

        Args:
            now: Settings to use instead (e.g. a mode being edited).
        """
        now = now or current()
        # The layout sheet never holds the data when it lives in the database workbook.
        skip = now.table_layout_sheet if now.table_layout_file is None else None
        return ExcelItemSource(now.items_file, id_column=now.id_column, skip_sheet=skip)

    def load_data(
        now: Config | None = None, mode_layout: tuple[LayoutSpec, str] | None = None
    ) -> tuple[ItemTable, TableLayout | None]:
        """Read the item database and the Word table layout (fresh each call).

        The layout comes from the active mode's ``layout`` if it has one,
        else from the layout file or sheet (or none: the automatic table).

        Args:
            now: Settings to use instead of the current ones (e.g. a mode being edited).
            mode_layout: With ``now``: that mode's layout and its name for messages.

        Returns:
            The table (with the layout's columns merged in) and the layout,
            or None when there is no layout sheet.

        Raises:
            HTTPException: 500 if the database or the layout sheet cannot be used.
        """
        if now is None:
            settings = effective_settings(cfg)
            now = settings.config
            if settings.mode is not None and settings.mode.layout is not None:
                mode_layout = (settings.mode.layout, f"mode '{settings.mode_name}'")
        try:
            table = source(now).load()
            if mode_layout is not None:
                layout = layout_from_spec(*mode_layout)
            elif now.table_layout_file is None:
                layout = load_layout(now.items_file, now.table_layout_sheet, required=False)
            else:
                layout = load_layout(now.table_layout_file, now.table_layout_sheet, required=True)
            return apply_layout(table, layout) if layout else (table, None)
        except ItemSourceError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except LayoutError as exc:
            raise HTTPException(status_code=500, detail=f"Word table layout: {exc}") from exc

    def store() -> SessionStore:
        """Return the session store for the *current* user library (it can change at runtime)."""
        return SessionStore(current().sessions_dir)

    def load_table() -> ItemTable:
        """Read the item database with the layout's columns (fresh each call so file edits show up).

        Returns:
            Columns and items.

        Raises:
            HTTPException: 500 if the database or the layout sheet cannot be used.
        """
        return load_data()[0]

    def database_age() -> tuple[str, str]:
        """Return the item database's date and the age warning for the current settings.

        Returns:
            ``(YYYY-MM-DD HH:MM or '', warning or '')``.
        """
        modified = file_modified(current().items_file)
        date = modified.strftime(DATE_FORMAT) if modified else ""
        return date, stale_warning(modified, cfg.max_database_age_days)

    @app.get("/api/info", response_model=InfoResponse)
    def get_info() -> InfoResponse:
        """Return facts about the running application (shown in the GUI header)."""
        return InfoResponse(version=app.version, word=word_available)

    @app.get("/api/items", response_model=ItemsResponse)
    def get_items() -> ItemsResponse:
        """Return all selectable items."""
        table, layout = load_data()
        database_modified, database_warning = database_age()
        settings = effective_settings(cfg)
        return ItemsResponse(
            source=source().name, id_column=table.id_column,
            # Same order as the Word table, so the selection reads like the document.
            columns=titled_columns(columns_in_layout_order(table.columns, layout, table.id_column), layout),
            items=table.items,
            layout=layout.source if layout else "",
            word_columns=layout.column_labels if layout else table.column_names,
            warnings=layout.warnings if layout else [],
            database_modified=database_modified, database_warning=database_warning,
            mode=settings.mode_name, mode_warning=settings.warning,
            input_options={name: spec for name, spec in (settings.mode.inputs if settings.mode else {}).items()
                           if name in {c.name for c in table.columns if c.user_input}},
        )

    @app.get("/api/layout", response_model=LayoutResponse)
    def get_layout() -> LayoutResponse:
        """Return the Word table header and columns, for checking the layout before exporting.

        Without a layout sheet this describes the automatic table; its widths
        are estimated from all items (the export uses the selected ones).
        """
        table, layout = load_data()
        return describe_layout(table, layout, current())

    def describe_layout(table: ItemTable, layout: TableLayout | None, now: Config) -> LayoutResponse:
        """Describe the Word table for *Check Word table…* and the layout editor's preview.

        Args:
            table: The item table (with the layout applied).
            layout: The applied layout; None for the automatic table.
            now: The settings in use (for the template's page width and font size).

        Returns:
            Header cells, columns, width shares, warnings and sizes.
        """
        if layout is None:
            columns = [LayoutColumnInfo(label=c.name, user_input=c.user_input) for c in table.columns]
            cells = [HeaderCell(0, i, c.name) for i, c in enumerate(table.columns)]
            weights = column_weights(table.column_names, table.items)
            header_rows, source, warnings = 1, "", []
        else:
            columns = [LayoutColumnInfo(label=c.label, user_input=c.user_input, blank=c.blank)
                       for c in layout.columns]
            cells, weights = layout.cells, layout.widths
            header_rows, source, warnings = layout.header_rows, layout.source, list(layout.warnings)
        try:
            word_width, word_font = table_page(now.template_file, now.table_font_size)
        except DocgenError:
            word_width = word_font = None  # the export reports template problems itself
        excel_font = layout.header_font_size if layout else None
        if excel_font and word_font and abs(excel_font - word_font) >= 0.5:
            # Only a hint for this dialog, so it is not added to the layout's own warnings.
            warnings.append(
                f"Header text in the layout sheet is {excel_font:g} pt, but the Word table uses "
                f"{word_font:g} pt, so text that fits in Excel may wrap differently in Word. "
                f"Set the layout's header font to {word_font:g} pt to judge the proportions."
            )
        total = sum(weights) or 1.0
        return LayoutResponse(
            source=source, header_rows=header_rows, columns=columns,
            cells=[HeaderCellInfo(row=c.row, col=c.col, text=c.text, row_span=c.row_span, col_span=c.col_span,
                                  rotation=c.rotation, align=c.align, valign=c.valign)
                   for c in cells],
            widths=[round(w / total, 4) for w in weights], warnings=warnings,
            excel_width_cm=round(layout.excel_width_cm, 1) if layout and layout.from_excel else None,
            word_width_cm=None if word_width is None else round(word_width, 1),
            excel_font_size=excel_font, word_font_size=word_font,
        )

    @app.get("/api/sessions", response_model=list[SessionSummary])
    def list_sessions() -> list[SessionSummary]:
        """List saved sessions, newest first."""
        return [
            SessionSummary(
                name=s.name,
                configuration_name=s.configuration_name,
                modified=s.modified,
                source=s.source,
                count=len(s.selected_ids),
            )
            for s in store().list()
        ]

    # ":path" so names containing "/" (sent URL-encoded as %2F) still match the route.
    @app.get("/api/sessions/{name:path}", response_model=Session)
    def get_session(name: str) -> Session:
        """Return one saved session."""
        try:
            return store().load(name)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except SessionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/sessions", response_model=SavedSession)
    def save_session(req: SaveSessionRequest, request: Request) -> SavedSession:
        """Create or overwrite a session in the user's library or a chosen folder.

        IDs are stored as given (not checked against the database) so a session
        can be saved even if the database is temporarily unavailable; they are
        validated when exporting.
        """
        if req.folder.strip():
            require_local(request)  # writing to a chosen path: like the other path endpoints
            folder = _checked_path(req.folder, "Session folder")
            if not folder.is_dir():
                raise HTTPException(status_code=400, detail=f"Session folder not found: {folder}")
            target = SessionStore(folder)
        else:
            target = store()
        session = Session(
            name=req.name,
            configuration_name=req.configuration_name.strip(),
            source=source().name,
            selected_ids=req.selected_ids,
            user_values=req.user_values,
            mode=effective_settings(cfg).mode_name,
        )
        try:
            path = target.save(session)
            # Read back: reflects de-duplication and timestamps.
            return SavedSession(**SessionStore.read_file(path).model_dump(), path=str(path))
        except SessionNotFoundError as exc:  # pragma: no cover - just written
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/sessions/{name:path}", status_code=204)
    def delete_session(name: str) -> Response:
        """Delete a saved session."""
        try:
            store().delete(name)
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(status_code=204)

    @app.get("/api/library", response_model=LibraryResponse, dependencies=[Depends(require_local)])
    def library(folder: str = "") -> LibraryResponse:
        """List the session files in a library folder.

        Args:
            folder: Folder to list; empty for the user's library (``sessions_dir``),
                which may not exist yet (it is created on the first save).
        """
        if folder.strip():
            path = _checked_path(folder, "Session folder")
            if not path.is_dir():
                raise HTTPException(status_code=404, detail=f"Session folder not found: {path}")
        else:
            path = current().sessions_dir
        result = SessionStore(path).scan()
        return LibraryResponse(
            folder=str(path),
            sessions=[
                LibraryEntry(
                    name=s.name, configuration_name=s.configuration_name, modified=s.modified,
                    source=s.source, count=len(s.selected_ids), file=p.name, path=str(p),
                )
                for p, s in result.sessions
            ],
            skipped=[SkippedFile(file=p.name, error=e) for p, e in result.skipped],
        )

    @app.get("/api/library/session", response_model=Session, dependencies=[Depends(require_local)])
    def library_session(path: str) -> Session:
        """Return the session stored in one file (from any folder)."""
        try:
            return SessionStore.read_file(_checked_path(path, "Session file"))
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except SessionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/library/session", status_code=204, dependencies=[Depends(require_local)])
    def delete_library_session(path: str) -> Response:
        """Delete one session file (from any folder)."""
        try:
            SessionStore.delete_file(_checked_path(path, "Session file"))
        except SessionNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except SessionError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(status_code=204)

    def word_source(location: str) -> WordSource:
        """Return the source for a document open in Word (404 when Word cannot be used here)."""
        if not word_available:
            raise HTTPException(status_code=404, detail="Documents open in Word need Windows with pywin32.")
        return WordSource(location.strip(), word_connect)

    def document_source(path: str, word: bool) -> DocumentSource:
        """Return the source for a document named by the GUI: a file, or a document open in Word."""
        if word:
            return word_source(path)
        return FileSource(_checked_path(path, "Document"))

    @app.get("/api/word/documents", response_model=WordDocumentsResponse, dependencies=[Depends(require_local)])
    def word_documents() -> WordDocumentsResponse:
        """List the documents open in MS Word (local only: it is this computer's Word).

        503 when Word is not running.
        """
        if not word_available:
            raise HTTPException(status_code=404, detail="Documents open in Word need Windows with pywin32.")
        try:
            docs = wordsource.list_documents(word_connect)
        except WordUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return WordDocumentsResponse(documents=[
            WordDocumentInfo(name=d.name, location=d.location, read_only=d.read_only) for d in docs])

    @app.post("/api/export", response_model=ExportResponse)
    def export(req: ExportRequest, request: Request) -> ExportResponse:
        """Write the declared list .docx for the selected items.

        From the template to the output folder, or, with ``document_path``,
        into an opened declared list document: back into that file
        (``in_place``, after a backup in ``<output folder>/backups``), into
        the document in Word (``document_in_word`` + ``in_place``: unsaved,
        no backup, Word's Undo reverts it) or as a new file in the output folder. Rows follow database order (not click
        order) so the output is stable. A file in the output folder is only
        replaced when ``overwrite`` is set (409 otherwise), so the GUI can ask first.
        """
        if not req.selected_ids:
            raise HTTPException(status_code=400, detail="No items selected.")
        source: DocumentSource | None = None
        if req.document_path.strip():
            require_local(request)  # the path names a file (or the Word) of this computer
            if req.document_in_word:
                source = word_source(req.document_path)
            else:
                path = _checked_path(req.document_path, "Document")
                if not path.is_file():
                    raise HTTPException(status_code=404, detail=f"Document not found: {path}")
                source = FileSource(path, backup_dir=cfg.output_dir / "backups")
        in_place = source is not None and req.in_place
        in_word = in_place and source.kind == "word"
        # Updating in place writes back to the source; everything else goes to the output folder.
        name = source.name if in_place else output_file_name(req.file_name)
        target = None if in_place else cfg.output_dir / name
        table, layout = load_data()
        wanted = set(req.selected_ids)
        unknown = sorted(wanted - {i.id for i in table.items})
        if unknown:
            raise HTTPException(status_code=422, detail=f"Unknown item IDs: {', '.join(unknown)}")
        if target is not None and target.exists() and not req.overwrite:
            raise HTTPException(status_code=409, detail=f"{name} already exists in {cfg.output_dir}.")
        items = [i for i in table.with_user_values(req.user_values) if i.id in wanted]
        # Counted even with the setting off, so the user hears about missing input either way.
        word_keys = layout.column_keys if layout else table.column_names
        input_names = {c.name for c in table.columns if c.user_input}
        inputs = [k for k in word_keys if k is not None and k in input_names]
        now = current()  # a mode may set the font size and the empty-cell text
        filled, counts = fill_empty_inputs(items, inputs, now.empty_input_text)
        if now.mark_empty_inputs:
            items = filled
        info = DocumentInfo(
            version=app.version, session_name=req.session_name.strip(),
            configuration_name=req.configuration_name.strip(), database=current().items_file.name,
            id_column=table.id_column, layout=layout.source if layout else "",
        )
        backup, previous = "", None
        try:
            if source is None:
                generate_declared_list(
                    current().template_file, table.column_names, items, target, req.configuration_name.strip(), layout,
                    now.table_font_size, info,
                )
            else:
                doc = source.open()
                previous = replace_items_table(doc, table, items, layout, now.table_font_size, info, source.name)
                if in_place:
                    backup = source.write(doc)
                else:
                    save_document(doc, target)
        except DocReadError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except OutputLockedError as exc:
            raise HTTPException(status_code=423, detail=str(exc)) from exc
        except DocgenError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        written = source.location if in_place else str(target)
        if not in_word:  # a Word location may be a URL; Word itself shows the document
            documents.add(Path(written).resolve())
        notes: list[str] = []
        new_name = req.configuration_name.strip()
        if previous is not None and previous.configuration_name != new_name:
            # The body text got the name at the first export; replacing text there could hit other words.
            notes.append(
                f"The configuration name in the document text was not changed "
                f"(it still says '{previous.configuration_name}'); edit it in Word if needed."
            )
        return ExportResponse(
            path=written, file_name=name, count=len(items), warnings=layout.warnings if layout else [],
            empty_inputs={k: n for k, n in counts.items() if n},
            empty_input_text=now.empty_input_text if now.mark_empty_inputs else "",
            database_warning=database_age()[1],
            backup=backup, in_word=in_word, notes=notes,
        )

    @app.post("/api/document/open", response_model=DocumentOpenResponse, dependencies=[Depends(require_local)])
    def open_declared_list(req: DocumentOpenRequest) -> DocumentOpenResponse:
        """Read a declared list document back into a selection, typed values and configuration name.

        Local only: the path names any file on this computer (or a document in its Word).
        """
        source = document_source(req.path, req.word)
        table, layout = load_data()
        try:
            doc = read_document(source, table, layout)
        except DocReadError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        known = {item.id for item in table.items}
        inputs = [c.name for c in table.columns if c.user_input]
        # The empty-input text was written by DLG, not typed, so it must not come back as a value.
        placeholder = current().empty_input_text.strip()
        user_values: dict[str, dict[str, str]] = {}
        for row in doc.rows:
            if row.id not in known or row.id in user_values:
                continue  # unknown IDs cannot be selected; for duplicates the first row counts
            values = {k: row.values[k] for k in inputs if row.values.get(k, "") not in ("", placeholder)}
            if values:
                user_values[row.id] = values
        if isinstance(source, FileSource):
            documents.add(source.path.resolve())
        info = doc.info
        exported = ""
        if info is not None and info.exported is not None:
            exported = info.exported.astimezone().strftime(DATE_FORMAT)
        return DocumentOpenResponse(
            path=source.location, file_name=source.name, word=req.word,
            selected_ids=[i for i in doc.ids if i in known], unknown_ids=[i for i in doc.ids if i not in known],
            user_values=user_values,
            configuration_name=info.configuration_name if info else "",
            session_name=info.session_name if info else "",
            exported=exported, version=info.version if info else "", warnings=doc.warnings,
        )

    @app.post("/api/review", response_model=ReviewResponse, dependencies=[Depends(require_local)])
    def review(req: DocumentOpenRequest) -> ReviewResponse:
        """Compare a declared list document's table with the item database.

        Local only: it reads a local file, or a document open in this computer's Word.
        """
        source = document_source(req.path, req.word)
        table, layout = load_data()
        try:
            doc = read_document(source, table, layout)
        except DocReadError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if isinstance(source, FileSource):
            documents.add(source.path.resolve())
        result = review_document(doc, table)
        return ReviewResponse(
            path=source.location, file_name=source.name,
            columns=[ReviewColumnInfo(key=c.key, header=c.header) for c in result.columns],
            skipped=result.skipped,
            rows=[ReviewRowInfo(number=r.number, id=r.id, status=r.status, duplicate=r.duplicate,
                                values=r.values, database=r.database) for r in result.rows],
            counts={OK: result.count(OK), DIFFERENT: result.count(DIFFERENT), UNKNOWN: result.count(UNKNOWN),
                    "duplicate": result.duplicates},
            warnings=doc.warnings,
        )

    @app.post("/api/open", status_code=204, dependencies=[Depends(require_local)])
    def open_document(req: OpenRequest) -> Response:
        """Open an exported document in Word, or show it in its folder.

        Only a plain file name of an existing ``.docx`` in the output folder,
        or the full path of a document this run opened or wrote, is accepted,
        so the browser can never make the server open some other file or program.
        """
        if req.path:
            path = Path(req.path)
            if not path.is_absolute() or path.resolve() not in documents:
                raise HTTPException(status_code=400, detail=f"Not a document of this session: {req.path}")
            if not path.is_file():
                raise HTTPException(status_code=404, detail=f"{path.name} no longer exists in {path.parent}.")
        else:
            name = req.file_name
            if not name or name != Path(name).name or "/" in name or "\\" in name or not name.lower().endswith(".docx"):
                raise HTTPException(status_code=400, detail=f"Not a document name: {name}")
            path = cfg.output_dir / name
            if not path.is_file():
                raise HTTPException(status_code=404, detail=f"{name} is no longer in {cfg.output_dir}.")
        try:
            opener(path, req.folder)
        except OpenError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return Response(status_code=204)

    @app.post("/api/open-setting", status_code=204, dependencies=[Depends(require_local)])
    def open_setting(req: OpenSettingRequest) -> Response:
        """Open a file or folder named in the settings in its program (Excel, Word, Explorer).

        Helps while adjusting the layout or template: edit, save, then check
        or export again (both read the files afresh). Only the *saved* path of
        one of four settings can be opened, so the browser can never make the
        server open some other file or program.
        """
        path: Path
        if req.setting == "table_layout_file":
            # Without a separate layout file the layout sheet lives in the item database.
            path = cfg.table_layout_file or cfg.items_file
        else:
            path = getattr(cfg, req.setting)
        exists = path.is_dir() if req.setting == "output_dir" else path.is_file()
        if not exists:
            raise HTTPException(status_code=404, detail=f"Not found: {path}")
        try:
            # folder=False on a directory opens the directory itself on every platform.
            opener(path, False)
        except OpenError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return Response(status_code=204)

    def current_settings() -> SettingsResponse:
        """Return the GUI-editable settings."""
        return SettingsResponse(
            items_file=str(cfg.items_file),
            id_column=cfg.id_column,
            template_file=str(cfg.template_file),
            output_dir=str(cfg.output_dir),
            sessions_dir=str(cfg.sessions_dir),
            global_sessions_dir=str(cfg.global_sessions_dir) if cfg.global_sessions_dir else "",
            table_layout_file=str(cfg.table_layout_file) if cfg.table_layout_file else "",
            table_layout_sheet=cfg.table_layout_sheet,
            table_font_size=cfg.table_font_size,
            mark_empty_inputs=cfg.mark_empty_inputs,
            empty_input_text=cfg.empty_input_text,
            max_database_age_days=cfg.max_database_age_days,
            modes_dir=str(cfg.modes_dir) if cfg.modes_dir else "",
            config_file=str(config_path) if config_path else "",
        )

    @app.get("/api/settings", response_model=SettingsResponse, dependencies=[Depends(require_local)])
    def get_settings() -> SettingsResponse:
        """Return the GUI-editable settings."""
        return current_settings()

    @app.put("/api/settings", response_model=SettingsResponse, dependencies=[Depends(require_local)])
    def put_settings(req: SettingsUpdate) -> SettingsResponse:
        """Change the GUI-editable settings and save them to the config file.

        Everything is validated before anything changes, so a bad value never
        leaves the settings half-updated.
        """
        items_file, id_column, output_dir = cfg.items_file, cfg.id_column, cfg.output_dir
        template_file = cfg.template_file
        sessions_dir, global_sessions_dir = cfg.sessions_dir, cfg.global_sessions_dir
        table_layout_file, table_layout_sheet = cfg.table_layout_file, cfg.table_layout_sheet
        table_font_size = cfg.table_font_size
        if req.table_font_size is not None:
            problem = font_size_problem(req.table_font_size)
            if problem:
                raise HTTPException(status_code=400, detail=problem)
            table_font_size = float(req.table_font_size)
        mark_empty_inputs, empty_input_text = cfg.mark_empty_inputs, cfg.empty_input_text
        if req.mark_empty_inputs is not None:
            mark_empty_inputs = req.mark_empty_inputs
        if req.empty_input_text is not None:
            empty_input_text = req.empty_input_text.strip()
            problem = empty_input_text_problem(empty_input_text)
            if problem:
                raise HTTPException(status_code=400, detail=problem)
        max_database_age_days = cfg.max_database_age_days
        if req.max_database_age_days is not None:
            problem = database_age_problem(req.max_database_age_days)
            if problem:
                raise HTTPException(status_code=400, detail=problem)
            max_database_age_days = req.max_database_age_days
        if req.items_file is not None:
            items_file = _checked_path(req.items_file, "Item database")
            if items_file.suffix.lower() != ".xlsx":
                raise HTTPException(status_code=400, detail=f"Item database must be an .xlsx file: {items_file}")
            if not items_file.is_file():
                raise HTTPException(status_code=400, detail=f"Item database not found: {items_file}")
        if req.id_column is not None:
            id_column = req.id_column.strip()
            if not id_column:
                raise HTTPException(status_code=400, detail="ID column: enter the header of the column with the item IDs.")
        # Only a *changed* template is checked, so an unchanged (e.g. since deleted) one
        # does not block saving the other settings; export reports it then.
        if req.template_file is not None and req.template_file.strip() != str(cfg.template_file):
            template_file = _checked_path(req.template_file, "Word template")
            if template_file.suffix.lower() != ".docx":
                raise HTTPException(status_code=400, detail=f"Word template must be a .docx file: {template_file}")
            try:
                check_template(template_file)
            except DocgenError as exc:
                raise HTTPException(status_code=400, detail=f"Word template: {exc}") from exc
        # Only a *changed* folder must exist: the default output folder is created on first export,
        # and re-sending an unchanged value must not block saving the other settings.
        if req.output_dir is not None and req.output_dir.strip() != str(cfg.output_dir):
            output_dir = _checked_path(req.output_dir, "Output folder")
            if not output_dir.is_dir():
                raise HTTPException(status_code=400, detail=f"Output folder not found: {output_dir}")
        if req.sessions_dir is not None and req.sessions_dir.strip() != str(cfg.sessions_dir):
            sessions_dir = _checked_path(req.sessions_dir, "My sessions folder")
            if not sessions_dir.is_dir():
                raise HTTPException(status_code=400, detail=f"My sessions folder not found: {sessions_dir}")
        current_global = str(cfg.global_sessions_dir) if cfg.global_sessions_dir else ""
        if req.global_sessions_dir is not None and req.global_sessions_dir.strip() != current_global:
            if not req.global_sessions_dir.strip():
                global_sessions_dir = None  # unset
            else:
                global_sessions_dir = _checked_path(req.global_sessions_dir, "Shared library folder")
                if not global_sessions_dir.is_dir():
                    raise HTTPException(
                        status_code=400, detail=f"Shared library folder not found: {global_sessions_dir}")
        current_layout = str(cfg.table_layout_file) if cfg.table_layout_file else ""
        if req.table_layout_file is not None and req.table_layout_file.strip() != current_layout:
            if not req.table_layout_file.strip():
                table_layout_file = None  # back to the sheet inside the item database
            else:
                table_layout_file = _checked_path(req.table_layout_file, "Table layout file")
                if table_layout_file.suffix.lower() != ".xlsx":
                    raise HTTPException(
                        status_code=400, detail=f"Table layout file must be an .xlsx file: {table_layout_file}")
                if not table_layout_file.is_file():
                    raise HTTPException(status_code=400, detail=f"Table layout file not found: {table_layout_file}")
        if req.table_layout_sheet is not None:
            table_layout_sheet = req.table_layout_sheet.strip()
            if not table_layout_sheet:
                raise HTTPException(status_code=400, detail="Layout sheet: enter the name of the sheet.")
        modes_dir = cfg.modes_dir
        if req.modes_dir is not None and req.modes_dir.strip() != (str(cfg.modes_dir) if cfg.modes_dir else ""):
            if not req.modes_dir.strip():
                modes_dir = None  # no modes: the selected one (if any) then gives a warning
            else:
                modes_dir = _checked_path(req.modes_dir, "Modes folder")
                if not modes_dir.is_dir():
                    raise HTTPException(status_code=400, detail=f"Modes folder not found: {modes_dir}")
        names = ("items_file", "id_column", "template_file", "output_dir", "sessions_dir", "global_sessions_dir",
                 "table_layout_file", "table_layout_sheet", "table_font_size", "mark_empty_inputs",
                 "empty_input_text", "max_database_age_days", "modes_dir")
        old = {n: getattr(cfg, n) for n in names}
        new = (items_file, id_column, template_file, output_dir, sessions_dir, global_sessions_dir,
               table_layout_file, table_layout_sheet, table_font_size, mark_empty_inputs, empty_input_text,
               max_database_age_days, modes_dir)
        for n, value in zip(names, new):
            setattr(cfg, n, value)
        if config_path is not None:
            try:
                save_config(cfg, config_path)
            except ConfigError as exc:
                for n, value in old.items():  # keep memory and file in step
                    setattr(cfg, n, value)
                raise HTTPException(status_code=500, detail=str(exc)) from exc
        return current_settings()

    def save_active_mode(name: str) -> None:
        """Set ``active_mode`` and save the settings (memory and file stay in step; 500 if it cannot be saved)."""
        old = cfg.active_mode
        cfg.active_mode = name
        if config_path is not None:
            try:
                save_config(cfg, config_path)
            except ConfigError as exc:
                cfg.active_mode = old
                raise HTTPException(status_code=500, detail=str(exc)) from exc

    def modes_state() -> ModesResponse:
        """Describe the modes folder, the selected and the active mode, and what the mode replaces."""
        settings = effective_settings(cfg)
        if settings.mode_name and settings.mode_name != cfg.active_mode.strip():
            # The selected mode was renamed (here or by someone sharing the folder): follow it.
            try:
                save_active_mode(settings.mode_name)
            except HTTPException:
                pass  # still found by its former name next time
        now, mode = settings.config, settings.mode
        overrides = mode.sets() if mode is not None else []
        return ModesResponse(
            modes_dir=str(cfg.modes_dir) if cfg.modes_dir else "", selected=cfg.active_mode,
            active=settings.mode_name, warning=settings.warning,
            modes=[ModeInfo(name=e.name, description=e.description, error=e.error, in_folder=e.in_folder,
                            former_names=list(e.former_names))
                   for e in list_modes(cfg.modes_dir)],
            overrides=overrides, sessions_dir=str(now.sessions_dir),
            global_sessions_dir=str(now.global_sessions_dir) if now.global_sessions_dir else "",
            in_use=InUse(
                items_file=str(now.items_file), id_column=now.id_column, template_file=str(now.template_file),
                table_layout_file=str(now.table_layout_file) if now.table_layout_file else "",
                table_layout_sheet=now.table_layout_sheet, table_font_size=now.table_font_size,
                mark_empty_inputs=now.mark_empty_inputs, empty_input_text=now.empty_input_text,
            ),
        )

    def modes_folder() -> Path:
        """Return the modes folder (400 if none is set)."""
        if cfg.modes_dir is None:
            raise HTTPException(status_code=400, detail="Set the modes folder in Settings first.")
        return cfg.modes_dir

    def mode_file(name: str) -> Path:
        """Return a mode's file in the modes folder (400 for a name that cannot be a file name)."""
        try:
            return mode_path(modes_folder(), name)
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    def edited_folder(name: str) -> Path:
        """Folder the relative paths of a mode being edited count from ('' = new mode: the modes folder)."""
        return mode_file(name).parent if name.strip() else modes_folder()

    def mode_file_response(path: Path, mode: Mode) -> ModeFile:
        """Describe a mode file for the editor."""
        folder = modes_folder()
        own = in_own_folder(path, folder)
        return ModeFile(name=path.parent.name if own else path.stem,
                        mode=mode.model_dump(exclude={"kind", "schema_version"}), path=str(path),
                        folder=str(path.parent), in_folder=own)

    @app.get("/api/modes", response_model=ModesResponse, dependencies=[Depends(require_local)])
    def get_modes() -> ModesResponse:
        """List the modes and tell which one is in use (local only, like the settings)."""
        return modes_state()

    @app.put("/api/modes/active", response_model=ModesResponse, dependencies=[Depends(require_local)])
    def set_active_mode(req: ActiveModeRequest) -> ModesResponse:
        """Switch to another mode, or to none; saved in the settings.

        A mode that cannot be read is refused (400), so switching never ends
        in a mode that silently falls back to the personal settings.
        """
        name = req.name.strip()
        if name:
            try:
                load_mode(mode_file(name))
            except ModeError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        save_active_mode(name)
        return modes_state()

    @app.get("/api/modes/help-image", dependencies=[Depends(require_local)])
    def get_help_image(column: str, index: int) -> FileResponse:
        """Serve one help image of an input column of the **active** mode.

        The image is chosen by column and position, never by a path, so only
        files the active mode names can be read (local only, like the modes).
        """
        settings = effective_settings(cfg)
        if settings.mode is None or cfg.modes_dir is None:
            raise HTTPException(status_code=404, detail="No mode is in use.")
        try:
            path = help_image_path(settings.mode, mode_file(settings.mode_name).parent, column, index)
        except ModeError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if not path.is_file():
            raise HTTPException(status_code=404, detail=f"Help image not found: {path}")
        # The type comes from the (validated) extension. The policy keeps an SVG from running scripts
        # on DLG's address if it is opened on its own (in an <img> browsers never run them anyway).
        return FileResponse(path, media_type=HELP_IMAGE_TYPES[path.suffix.lower()],
                            headers={"X-Content-Type-Options": "nosniff",
                                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})

    @app.get("/api/modes/file", response_model=ModeFile, dependencies=[Depends(require_local)])
    def get_mode_file(name: str) -> ModeFile:
        """Return a mode's contents for the editor (paths as written in the file)."""
        path = mode_file(name)
        if not path.is_file():
            raise HTTPException(status_code=404, detail=f"Mode '{name.strip()}' not found in {path.parent}.")
        try:
            mode = load_mode(path)
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return mode_file_response(path, mode)

    @app.put("/api/modes/file", response_model=ModeFile, dependencies=[Depends(require_local)])
    def put_mode_file(req: ModeFile) -> ModeFile:
        """Save a mode from the editor (409 if the name exists and ``overwrite`` is not set)."""
        path = mode_file(req.name)
        try:
            mode = parse_mode(req.mode, f"Mode '{req.name.strip()}'")
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if path.exists() and not req.overwrite:
            raise HTTPException(status_code=409, detail=f"A mode named '{req.name.strip()}' already exists.")
        if req.from_name.strip() == req.name.strip() and path.is_file() and "former_names" not in req.mode:
            # The editor does not show the former names: saving the mode keeps them (Save as… starts fresh).
            try:
                mode = mode.model_copy(update={"former_names": load_mode(path).former_names})
            except ModeError:
                pass  # the file being replaced is broken: nothing to keep
        copies: list[tuple[Path, Path]] = []
        if req.from_name.strip() and req.from_name.strip() != req.name.strip():
            # Save as: the paths were written for the other mode's folder.
            old_folder = mode_file(req.from_name).parent
            if old_folder != path.parent:
                mode, copies = relocate_mode(mode, old_folder, path.parent)
        try:
            copy_files(copies)
            save_mode(mode, path)
        except ModeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return mode_file_response(path, mode)

    @app.post("/api/modes/move-to-folder", response_model=ModeFile, dependencies=[Depends(require_local)])
    def post_move_to_folder(req: ModeNameRequest) -> ModeFile:
        """Move an old single-file mode into its own folder (*Move into own folder* in the editor)."""
        try:
            path = move_into_folder(modes_folder(), req.name)
            mode = load_mode(path)
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return mode_file_response(path, mode)

    @app.post("/api/modes/rename", response_model=ModeFile, dependencies=[Depends(require_local)])
    def post_rename_mode(req: ModeRenameRequest) -> ModeFile:
        """Rename a mode (folder or old single file); DLG stays in it if it is the active mode."""
        try:
            path = rename_mode(modes_folder(), req.name, req.new_name)
            mode = load_mode(path)
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if cfg.active_mode.strip() == req.name.strip():
            save_active_mode(req.new_name.strip())
        return mode_file_response(path, mode)

    @app.post("/api/modes/help-image/copy", response_model=HelpImageCopyResponse,
              dependencies=[Depends(require_local)])
    def post_help_image_copy(req: HelpImageCopyRequest) -> HelpImageCopyResponse:
        """Copy a chosen help image into a saved mode's ``help/`` folder (unless it is in its folder already)."""
        path = mode_file(req.name)
        if not path.is_file():
            raise HTTPException(status_code=404, detail=f"Mode '{req.name.strip()}' is not saved yet.")
        try:
            image = copy_help_image(_checked_path(req.path, "Help image"), path.parent)
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return HelpImageCopyResponse(image=image)

    @app.post("/api/modes/columns", response_model=ModeColumnsResponse, dependencies=[Depends(require_local)])
    def mode_columns(req: ModeColumnsRequest) -> ModeColumnsResponse:
        """List the input columns of the database and layout a mode (as edited) would use.

        Relative paths are resolved against the mode's folder, as for a saved mode.
        """
        try:
            mode = parse_mode(req.mode, "The mode")
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        now = apply_mode(cfg, mode, edited_folder(req.name))
        table, layout = load_data(now, (mode.layout, "the mode") if mode.layout is not None else None)
        inputs = [c.name for c in table.columns if c.user_input]
        if layout is not None:
            # Word table order first: the editor lists them as the document shows them.
            order = [k for k in layout.column_keys if k in inputs]
            inputs = order + [name for name in inputs if name not in order]
        where = now.items_file.name + (f" · {layout.source}" if layout else " · automatic table")
        return ModeColumnsResponse(input_columns=inputs, source=where)

    @app.post("/api/modes/import-layout", response_model=LayoutImportResponse, dependencies=[Depends(require_local)])
    def import_layout(req: LayoutImportRequest) -> LayoutImportResponse:
        """Turn an Excel layout sheet into a mode's layout (*Import from Excel* in the editor).

        Nothing is saved: the editor shows the result, and the mode is saved
        from there. The sheet is matched to the mode's database first, so the
        names get the database's spelling and ``A + B`` cells become combined columns.
        """
        try:
            # The mode's own layout is what is being replaced, so it must not hide the sheet.
            mode = parse_mode({**req.mode, "layout": None}, "The mode")
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        now = apply_mode(cfg, mode, edited_folder(req.name))
        if req.file.strip():
            path = _checked_path(req.file, "Layout file")
            if path.suffix.lower() != ".xlsx":
                raise HTTPException(status_code=400, detail=f"Layout file must be an .xlsx file: {path}")
            now = replace(now, table_layout_file=path)
        if req.sheet.strip():
            now = replace(now, table_layout_sheet=req.sheet.strip())
        file = now.table_layout_file or now.items_file
        try:
            table = source(now).load()
            layout = load_layout(file, now.table_layout_sheet, required=True)
            _, applied = apply_layout(table, layout)
            spec = spec_from_layout(applied)
        except ItemSourceError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except LayoutError as exc:
            raise HTTPException(status_code=400, detail=f"Word table layout: {exc}") from exc
        return LayoutImportResponse(layout=spec.model_dump(), source=applied.source, warnings=applied.warnings)

    @app.post("/api/modes/layout-preview", response_model=LayoutPreviewResponse,
              dependencies=[Depends(require_local)])
    def layout_preview(req: ModeColumnsRequest) -> LayoutPreviewResponse:
        """Preview the Word table of a mode as edited (its layout matched to its database).

        400 with the reason when the mode or its layout is invalid, or the
        layout cannot be matched (e.g. a column mapped twice).
        """
        try:
            mode = parse_mode(req.mode, "The mode")
        except ModeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        now = apply_mode(cfg, mode, edited_folder(req.name))
        try:
            # The database's own columns: before the layout adds or marks input columns.
            database = source(now).load()
        except ItemSourceError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        try:
            if mode.layout is not None:
                table, layout = apply_layout(database, layout_from_spec(mode.layout, "the mode"))
            else:
                table, layout = load_data(now)
        except LayoutError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return LayoutPreviewResponse(layout=describe_layout(table, layout, now),
                                     database_columns=database.columns, id_column=database.id_column)

    @app.get("/api/headers", response_model=HeadersResponse, dependencies=[Depends(require_local)])
    def headers(items_file: str, layout_file: str = "", layout_sheet: str = "") -> HeadersResponse:
        """List the headers of an item database, for the ID column pick list.

        Reads the file named in the Settings field, which may not be saved
        yet, so the list follows the database the user is choosing.

        Args:
            items_file: Path of the item database (.xlsx).
            layout_file: Table layout file field; when set, the layout is not
                in the database, so no sheet is skipped.
            layout_sheet: Layout sheet field (empty: the saved setting); this
                sheet of the database is skipped when finding the data sheet.
        """
        path = Path(items_file.strip()).expanduser()
        if path.suffix.lower() != ".xlsx":
            raise HTTPException(status_code=400, detail="The item database must be an .xlsx file.")
        # Same rule as source(): the layout sheet never holds the data when it is in the database.
        skip = None if layout_file.strip() else (layout_sheet.strip() or cfg.table_layout_sheet)
        source = ExcelItemSource(path, skip_sheet=skip)
        try:
            headers = source.headers()
        except ItemSourceError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        modified = file_modified(path)
        return HeadersResponse(headers=headers, modified=modified.strftime(DATE_FORMAT) if modified else "")

    @app.get("/api/fs", dependencies=[Depends(require_local)])
    def browse(path: str = "", files: bool = True, ext: str = ".xlsx") -> Listing:
        """List a folder for the browse dialog.

        Args:
            path: Folder (or a file inside it); empty for the home folder.
            files: Include files (False when choosing a folder).
            ext: Extension of the files to list (one of ``BROWSE_EXTENSIONS``), or
                ``image`` for the image types a help image may have.
        """
        ext = ext.lower()
        if ext == "image":
            extensions = tuple(HELP_IMAGE_TYPES)
        elif ext in BROWSE_EXTENSIONS:
            extensions = (ext,)
        else:
            raise HTTPException(status_code=400, detail=f"Cannot browse for {ext} files.")
        try:
            return list_folder(path or None, extensions if files else ())
        except BrowseError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/api/shutdown", status_code=202, dependencies=[Depends(require_local)])
    def shutdown(background: BackgroundTasks) -> dict[str, str]:
        """Stop the server (the GUI's Exit button).

        The stop is requested in a background task, which runs after the
        response has been sent, so the browser still gets its answer.
        """
        if on_shutdown is None:
            raise HTTPException(status_code=503, detail="Exit is not available here; stop the server with Ctrl+C.")
        background.add_task(on_shutdown)
        return {"status": "stopping"}

    # Mounted last so it never shadows the /api routes.
    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app

