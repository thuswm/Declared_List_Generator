"""Word table layout drawn in an Excel sheet (multi-level header with merged cells).

Layout sheet conventions (default: a sheet called "Word layout" in the item
database workbook):

* The **last row in use is the mapping row**. Each of its cells names a column
  of the data sheet; the data rows go beneath the header in that order. The
  mapping row itself is not printed.
* The table spans the columns from the first to the last filled cell of the
  mapping row. ``\\blank`` there (any case) is a blank Word column on purpose
  (it may also sit at the table edge). The 0.4.0 marker ``-`` and dash
  look-alikes such as ``–`` still work. An empty cell in between, or a name the database
  lacks, also gives a blank column, but with a warning.
* The rows above the mapping row (from the first row with text) are the Word
  header. They hold free text, and merged cells (across and down) become merged
  cells in Word. With no rows above, the mapping names form a one-row header.
* A mapping name ending in ``*`` is a user-input column. It does not have to
  exist in the database: the tool then adds it as an input column.
* Names match database columns exactly, else ignoring case and repeated,
  leading or trailing spaces (with a warning).
* Blank columns are Word-only: exported empty and not shown in the browser.
* The Excel column widths set the relative Word column widths.
* Header text rotated 90° in Excel (Format Cells → Alignment → Orientation) is
  rotated in Word too: turned down (−90°, reads top to bottom) or up (+90°).
  Its row gets the Excel row height if one is stored, else an estimated one.
* Header text is aligned in Word as in Excel (Format Cells → Alignment →
  Horizontal / Vertical); merged cells use their top-left cell.
* ``Name + Description`` (spaces around the ``+``) in a mapping cell is a
  **combined column**: one Word cell holds the values of several database
  columns, one per line; empty values are skipped. Only plain database
  columns can be combined (not the ID column, not input columns). A database
  column whose exact name contains `` + `` wins over the combination.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from dlg.models import Column, Item, ItemTable
from dlg.sources.excel import INPUT_MARKER, cell_text

#: Default name of the layout sheet inside the item database workbook.
DEFAULT_LAYOUT_SHEET = "Word layout"

#: Mapping-cell text for a Word column that is blank on purpose (matched ignoring case).
BLANK_MARKER = "\\blank"

#: Older blank markers, still accepted: the 0.4.0 ``-`` and the dashes that
#: autocorrect or keyboards often put in its place (en/em dash, minus, hyphen).
LEGACY_BLANK_MARKERS = frozenset({"-", "\u2013", "\u2014", "\u2212", "\u2010", "\u2011", "\u2012"})

#: Separates the parts of a combined column in a mapping cell: a ``+`` with spaces
#: around it, so a name such as ``C++ level`` is not split.
COMBINE_SEPARATOR = re.compile(r"\s+\+\s+")

#: Joins the parts' names into the combined column's key (and its values: a line break).
COMBINE_JOIN = " + "

#: Excel's default column width (characters) for columns without a set width.
EXCEL_DEFAULT_WIDTH = 8.43

#: Pixels per Excel width unit (the maximum digit width of Excel's default
#: Calibri 11 font at 96 dpi), to turn column widths into centimetres.
EXCEL_PX_PER_UNIT = 7.0

#: Font size Excel uses for cells without an explicit size.
EXCEL_DEFAULT_FONT_SIZE = 11.0

#: Header text directions, by Excel ``textRotation``. Excel stores +90° (text
#: reads bottom to top) as 90 and −90° (top to bottom) as 180.
ROTATIONS = {90: "up", 180: "down"}

#: Excel horizontal alignment → header ``align``. Excel's *General* (None) shows
#: text left-aligned, and header cells hold text, so it becomes ``left``.
HORIZONTAL = {
    None: "left", "general": "left", "left": "left", "fill": "left",
    "center": "center", "centerContinuous": "center",
    "right": "right", "justify": "justify", "distributed": "justify",
}

#: Excel vertical alignment → header ``valign``. Excel's default (None) is bottom;
#: Word cells have no "justify" vertically, so the spread variants are centred.
VERTICAL = {
    None: "bottom", "bottom": "bottom", "top": "top",
    "center": "center", "justify": "center", "distributed": "center",
}


class LayoutError(Exception):
    """Raised when the layout sheet cannot be used."""


@dataclass
class HeaderCell:
    """One (possibly merged) cell of the Word header.

    Attributes:
        row: Zero-based header row.
        col: Zero-based table column.
        text: Cell text (may contain line breaks).
        row_span: Number of header rows the cell covers.
        col_span: Number of columns the cell covers.
        rotation: '' for horizontal text, ``down`` (reads top to bottom) or
            ``up`` (bottom to top).
        align: Horizontal alignment as seen in Excel: ``left``, ``center``,
            ``right`` or ``justify``. For rotated text this is still the
            position across the cell as the sheet shows it.
        valign: Vertical alignment as seen in Excel: ``top``, ``center`` or
            ``bottom``. The defaults (left, centre) are the automatic table's look.
    """

    row: int
    col: int
    text: str
    row_span: int = 1
    col_span: int = 1
    rotation: str = ""
    align: str = "left"
    valign: str = "center"

    @property
    def merged(self) -> bool:
        """True if the cell covers more than one grid cell."""
        return self.row_span > 1 or self.col_span > 1


@dataclass
class LayoutColumn:
    """One column of the Word table, as named in the mapping row.

    Attributes:
        name: Mapping text without the ``*`` ('' for an empty cell or ``\\blank``).
        user_input: True if the name ended in ``*``.
        blank: True if the column is exported empty (``\\blank``, an empty cell, or
            a name the database lacks).
        ref: Where the column is defined, for messages: ``cell C5`` (the
            mapping cell of a layout sheet) or ``column 3`` (a mode's layout).
        parts: For a combined column (``A + B``): the database columns whose
            values it joins, in order; ``name`` is then ``"A + B"`` with the
            database's spelling and is the items' value key. Empty otherwise.
        title: Readable name given in a mode's layout ('' = none): DLG shows it
            as the column's heading instead of the database name.
    """

    name: str
    user_input: bool = False
    blank: bool = False
    ref: str = ""
    parts: tuple[str, ...] = ()
    title: str = ""

    @property
    def label(self) -> str:
        """Display text: the name, with blank columns marked."""
        if not self.blank:
            return self.name
        return f"{self.name} (blank)" if self.name else "(blank)"


@dataclass
class TableLayout:
    """A Word table layout read from a layout sheet.

    Attributes:
        columns: Word columns, in table order (``user_input`` from a ``*``).
        header_rows: Number of header rows (at least 1).
        cells: Header cells covering the ``header_rows`` x ``len(columns)`` grid.
        widths: Relative column widths (Excel character units), one per column.
        source: Human-readable origin, e.g. ``items.xlsx › Word layout``.
        warnings: Problems that do not stop the export (blank columns that
            were probably not meant to be blank, unsupported text angles).
        row_heights: Excel row height in points per header row, None where
            the sheet stores none (empty list: none known).
        header_font_size: Most common font size (pt) of the header text in
            the sheet; None when not known.
        from_excel: True for a layout sheet; False for a mode's layout (made
            in DLG's editor), which has no Excel widths or font sizes.
    """

    columns: list[LayoutColumn]
    header_rows: int
    cells: list[HeaderCell]
    widths: list[float]
    source: str = ""
    warnings: list[str] = field(default_factory=list)
    row_heights: list[float | None] = field(default_factory=list)
    header_font_size: float | None = None
    from_excel: bool = True

    @property
    def title(self) -> str:
        """Name of the layout for messages, e.g. ``Layout sheet items.xlsx › Word layout``."""
        return f"Layout sheet {self.source}" if self.from_excel else f"Table layout of {self.source}"

    @property
    def excel_width_cm(self) -> float:
        """Approximate width of the table in the layout sheet, in cm (Calibri 11 assumed)."""
        return excel_width_cm(sum(self.widths))

    @property
    def column_names(self) -> list[str]:
        """Mapping names of the Word columns, in table order ('' for unnamed blanks)."""
        return [c.name for c in self.columns]

    @property
    def column_keys(self) -> list[str | None]:
        """Item value keys per Word column; None for a blank column."""
        return [None if c.blank else c.name for c in self.columns]

    @property
    def column_labels(self) -> list[str]:
        """Display texts of the Word columns, blank columns marked."""
        return [c.label for c in self.columns]


def load_layout(path: str | Path, sheet: str, required: bool) -> TableLayout | None:
    """Read the table layout from a workbook.

    Args:
        path: Workbook holding the layout sheet.
        sheet: Name of the layout sheet (matched ignoring case).
        required: True if the sheet must exist (a separate layout file was
            set). False for the default sheet inside the item database, where
            a missing sheet means "use the automatic table".

    Returns:
        The layout, or None if the sheet is absent and not required.

    Raises:
        LayoutError: If the file cannot be read, a required sheet is missing,
            or the sheet breaks one of the layout rules.
    """
    path = Path(path)
    if not path.is_file():
        raise LayoutError(f"Table layout file not found: {path}")
    try:
        # Not read-only: merged cells and column widths are only available in full mode.
        wb = load_workbook(path, data_only=True)
    except Exception as exc:  # openpyxl raises various types on bad files
        raise LayoutError(f"Cannot read table layout file {path}: {exc}") from exc
    try:
        ws = find_sheet(wb.sheetnames, sheet)
        if ws is None:
            if required:
                raise LayoutError(
                    f"Sheet '{sheet}' not found in {path.name}. Sheets: {', '.join(wb.sheetnames)}."
                )
            return None
        return parse_layout(wb[ws], f"{path.name} › {ws}")
    finally:
        wb.close()


def is_blank_marker(text: str) -> bool:
    """Tell whether a mapping cell marks a blank Word column on purpose.

    Args:
        text: Stripped mapping-cell text.

    Returns:
        True for ``\\blank`` (any case) or one of the older dash markers.
    """
    return text.casefold() == BLANK_MARKER or text in LEGACY_BLANK_MARKERS


def find_sheet(names: list[str], wanted: str) -> str | None:
    """Find a sheet by name: exact match first, then ignoring case.

    Args:
        names: Sheet names of the workbook.
        wanted: Name to look for.

    Returns:
        The actual sheet name, or None.
    """
    if wanted in names:
        return wanted
    folded = wanted.strip().casefold()
    return next((n for n in names if n.strip().casefold() == folded), None)


def parse_layout(ws: Worksheet, source: str) -> TableLayout:
    """Turn a layout worksheet into a :class:`TableLayout`.

    Args:
        ws: The layout sheet (loaded in full, not read-only, mode).
        source: Origin for messages, e.g. ``items.xlsx › Word layout``.

    Returns:
        The layout; an empty mapping cell inside the table becomes a blank
        column with a warning.

    Raises:
        LayoutError: If the sheet is empty, the mapping row has duplicates or
            a bare ``*``, or merged cells cross the mapping row or the table edge.
    """
    text = {
        (cell.row, cell.column): cell_text(cell.value)
        for row in ws.iter_rows()
        for cell in row
        if cell_text(cell.value)
    }
    if not text:
        raise LayoutError(f"Layout sheet {source} is empty: the last used row must name the columns.")
    map_row = max(r for r, _ in text)
    map_cols = sorted(c for r, c in text if r == map_row)
    first_col, last_col = map_cols[0], map_cols[-1]

    columns: list[LayoutColumn] = []
    warnings: list[str] = []
    for c in range(first_col, last_col + 1):
        ref = f"{get_column_letter(c)}{map_row}"
        name = text.get((map_row, c), "")
        if is_blank_marker(name):
            columns.append(LayoutColumn(name="", blank=True, ref=f"cell {ref}"))
            continue
        if not name:
            # A gap is most likely a forgotten name, so it is exported blank but reported.
            warnings.append(
                f"Cell {ref} in the mapping row is empty: that Word column stays blank. "
                f"Type '{BLANK_MARKER}' there if it is meant to be blank."
            )
            columns.append(LayoutColumn(name="", blank=True, ref=f"cell {ref}"))
            continue
        user_input = name.endswith(INPUT_MARKER)
        if user_input:
            name = name.rstrip(INPUT_MARKER).rstrip()
        if not name:
            raise LayoutError(f"Layout sheet {source}: cell {ref} has no column name before the '*'.")
        if is_blank_marker(name):
            raise LayoutError(
                f"Layout sheet {source}: cell {ref}: '{name}' marks a blank column "
                "and cannot be an input column."
            )
        if name in [col.name for col in columns]:
            raise LayoutError(
                f"Layout sheet {source}: column '{name}' is mapped twice (cell {ref}). "
                f"For several blank columns write '{BLANK_MARKER}' in each."
            )
        columns.append(LayoutColumn(name=name, user_input=user_input, ref=f"cell {ref}"))

    in_table = [r for r, c in text if r < map_row and first_col <= c <= last_col]
    first_row = min(in_table, default=map_row)
    cells = _header_cells(ws, source, text, first_row, map_row, first_col, last_col)
    header_first = first_row
    if not cells:
        # No header rows above the mapping row: the column names are the header.
        cells = [HeaderCell(0, i, col.name) for i, col in enumerate(columns)]
        header_first = map_row
    warnings.extend(_read_rotations(ws, cells, header_first, first_col))
    _read_alignments(ws, cells, header_first, first_col)
    header_rows = max(map_row - first_row, 1)
    return TableLayout(
        columns=columns,
        header_rows=header_rows,
        cells=cells,
        widths=_column_widths(ws, first_col, last_col),
        source=source,
        warnings=warnings,
        row_heights=[_row_height(ws, header_first + r) for r in range(header_rows)],
        header_font_size=_header_font_size(ws, cells, header_first, first_col),
    )


def excel_width_cm(width: float) -> float:
    """Convert an Excel column width to centimetres on screen.

    Excel measures widths in digits of the workbook's default font; for its
    standard Calibri 11 one unit is 7 pixels at 96 dpi. Other default fonts
    make the result less exact, so it is only shown as an approximation.

    Args:
        width: Width in Excel units (e.g. the sum of several columns).

    Returns:
        The width in cm.
    """
    return width * EXCEL_PX_PER_UNIT / 96 * 2.54


def _header_font_size(ws: Worksheet, cells: list[HeaderCell], first_row: int, first_col: int) -> float | None:
    """Return the font size most header cells with text use in the sheet.

    Args:
        ws: The layout sheet (full mode, so cell formats are loaded).
        cells: Header cells.
        first_row: Sheet row (1-based) of header row 0.
        first_col: Sheet column (1-based) of table column 0.

    Returns:
        The size in points, or None if no header cell has text.
    """
    sizes = [float(ws.cell(first_row + c.row, first_col + c.col).font.sz or EXCEL_DEFAULT_FONT_SIZE)
             for c in cells if c.text]
    # The most common size, so one small footnote-like cell does not decide it.
    return max(sorted(set(sizes)), key=sizes.count) if sizes else None


def _read_rotations(ws: Worksheet, cells: list[HeaderCell], first_row: int, first_col: int) -> list[str]:
    """Copy the Excel text rotation of each header cell (its top-left cell) into ``rotation``.

    Args:
        ws: The layout sheet (full mode, so cell formats are loaded).
        cells: Header cells, updated in place.
        first_row: Sheet row (1-based) of header row 0.
        first_col: Sheet column (1-based) of table column 0.

    Returns:
        Warnings for angles Word cannot show (shown horizontal instead).
    """
    warnings: list[str] = []
    for cell in cells:
        r, c = first_row + cell.row, first_col + cell.col
        angle = int(ws.cell(r, c).alignment.textRotation or 0)
        if not angle:
            continue
        if angle in ROTATIONS:
            cell.rotation = ROTATIONS[angle]
        elif cell.text:
            # Word table cells only turn text by a quarter turn; 255 is Excel's stacked "vertical text".
            what = "stacked vertical text" if angle == 255 else f"text at {angle if angle <= 90 else 90 - angle}°"
            warnings.append(
                f"Cell {get_column_letter(c)}{r} has {what}; Word shows it horizontal. "
                "Use +90° or −90° (Format Cells → Alignment → Orientation) to rotate it."
            )
    return warnings


def _read_alignments(ws: Worksheet, cells: list[HeaderCell], first_row: int, first_col: int) -> None:
    """Copy the Excel alignment of each header cell (its top-left cell) into ``align``/``valign``.

    Args:
        ws: The layout sheet (full mode, so cell formats are loaded).
        cells: Header cells, updated in place.
        first_row: Sheet row (1-based) of header row 0.
        first_col: Sheet column (1-based) of table column 0.
    """
    for cell in cells:
        alignment = ws.cell(first_row + cell.row, first_col + cell.col).alignment
        # Unknown values (none exist in Excel today) fall back to Excel's own defaults.
        cell.align = HORIZONTAL.get(alignment.horizontal, "left")
        cell.valign = VERTICAL.get(alignment.vertical, "bottom")


def _row_height(ws: Worksheet, row: int) -> float | None:
    """Return the row height stored in the sheet, in points.

    Excel stores a height for rows set by hand and for rows it grew itself
    (e.g. to fit rotated text); other rows have none.

    Args:
        ws: The layout sheet.
        row: Sheet row (1-based).

    Returns:
        The height, or None if the sheet stores none.
    """
    dim = ws.row_dimensions.get(row)
    return float(dim.height) if dim is not None and dim.height else None


def _header_cells(
    ws: Worksheet,
    source: str,
    text: dict[tuple[int, int], str],
    first_row: int,
    map_row: int,
    first_col: int,
    last_col: int,
) -> list[HeaderCell]:
    """Build the header grid from the rows above the mapping row.

    Args:
        ws: The layout sheet.
        source: Origin for messages.
        text: Non-empty cell texts by (row, column), 1-based.
        first_row: First header row (1-based).
        map_row: The mapping row (1-based); header rows end above it.
        first_col: First table column (1-based).
        last_col: Last table column (1-based).

    Returns:
        Header cells with zero-based positions; empty when there are no header rows.

    Raises:
        LayoutError: If a merged range includes the mapping row or sticks out
            of the table's columns.
    """
    cells: list[HeaderCell] = []
    covered: set[tuple[int, int]] = set()
    for rng in ws.merged_cells.ranges:
        if rng.min_row > map_row:
            continue  # empty merged cells below the table
        # Checked before the column test: merging clears every cell but the top-left one,
        # so a header merged down into the mapping row erases that column's name and the
        # table would silently start or end one column early.
        if rng.max_row >= map_row:
            raise LayoutError(
                f"Layout sheet {source}: merged cells {rng.coord} include the mapping row "
                f"(row {map_row}); each mapping cell must name exactly one column and not be merged."
            )
        if rng.max_col < first_col or rng.min_col > last_col or rng.max_row < first_row:
            continue  # unrelated merge elsewhere on the sheet (e.g. a note)
        if rng.min_col < first_col or rng.max_col > last_col or rng.min_row < first_row:
            raise LayoutError(
                f"Layout sheet {source}: merged cells {rng.coord} reach outside the table "
                f"(columns {get_column_letter(first_col)}–{get_column_letter(last_col)})."
            )
        cells.append(HeaderCell(
            row=rng.min_row - first_row,
            col=rng.min_col - first_col,
            text=text.get((rng.min_row, rng.min_col), ""),
            row_span=rng.max_row - rng.min_row + 1,
            col_span=rng.max_col - rng.min_col + 1,
        ))
        covered.update((r, c) for r in range(rng.min_row, rng.max_row + 1)
                       for c in range(rng.min_col, rng.max_col + 1))
    for r in range(first_row, map_row):
        for c in range(first_col, last_col + 1):
            if (r, c) not in covered:
                cells.append(HeaderCell(r - first_row, c - first_col, text.get((r, c), "")))
    cells.sort(key=lambda cell: (cell.row, cell.col))
    return cells


def _column_widths(ws: Worksheet, first_col: int, last_col: int) -> list[float]:
    """Read the Excel column widths of the table columns.

    openpyxl stores one dimension entry per *group* of equal columns (``min``
    to ``max``), and reports a made-up width for columns without one, so only
    entries with a custom width are used; the rest get Excel's default.

    Args:
        ws: The layout sheet.
        first_col: First table column (1-based).
        last_col: Last table column (1-based).

    Returns:
        One positive width per column.
    """
    default = ws.sheet_format.defaultColWidth or EXCEL_DEFAULT_WIDTH
    widths = {c: float(default) for c in range(first_col, last_col + 1)}
    for dim in list(ws.column_dimensions.values()):
        if not dim.customWidth or not dim.width or dim.min is None:
            continue
        for c in range(dim.min, (dim.max or dim.min) + 1):
            if c in widths:
                widths[c] = float(dim.width)
    return [widths[c] for c in range(first_col, last_col + 1)]


def columns_in_layout_order(columns: list[Column], layout: TableLayout | None, id_column: str) -> list[Column]:
    """Order columns for the GUI like the Word table.

    The columns of the Word table come first, in the layout's order; the
    database columns that the Word table does not show follow in database
    order. The ID column stays first if the Word table does not show it: it
    names the rows. Without a layout the order is unchanged.

    Args:
        columns: The item table's columns (database order).
        layout: The Word table layout (after :func:`apply_layout`), or None.
        id_column: Name of the ID column.

    Returns:
        The same columns, reordered.
    """
    if layout is None:
        return list(columns)
    # A combined column shows its parts side by side at its place in the Word table.
    order = [name for c in layout.columns if not c.blank for name in (c.parts or (c.name,))]
    rank: dict[str, int] = {}
    for name in order:
        rank.setdefault(name, len(rank))
    rank.setdefault(id_column, -1)
    # sorted() is stable, so columns missing from the layout keep their database order.
    return sorted(columns, key=lambda c: rank.get(c.name, len(rank)))


def titled_columns(columns: list[Column], layout: TableLayout | None) -> list[Column]:
    """Give columns the readable names (titles) of a mode's layout, as GUI headings.

    A plain Word column's title becomes its database column's heading. The
    GUI shows a combined column as its parts, so each part is headed
    ``Title (part)``. A column that is also a plain Word column keeps that title.

    Args:
        columns: The item table's columns.
        layout: The applied layout, or None (no titles).

    Returns:
        Copies of the columns with ``title`` set where the layout names them.
    """
    titles: dict[str, str] = {}
    for word in layout.columns if layout else []:
        if word.title and not word.blank and not word.parts:
            titles[word.name] = word.title
    for word in layout.columns if layout else []:
        if word.title and not word.blank:
            for part in word.parts:
                titles.setdefault(part, f"{word.title} ({part})")
    return [c.model_copy(update={"title": titles[c.name]}) if c.name in titles else c for c in columns]


def apply_layout(table: ItemTable, layout: TableLayout) -> tuple[ItemTable, TableLayout]:
    """Merge the layout's columns into the item table shown in the browser.

    * A mapped column marked ``*`` becomes an input column even if the data
      sheet has it as a normal column (its sheet values are then ignored).
    * A mapped input column the database lacks is added (at the end) as an
      input column.
    * Any other mapped column the database lacks becomes a blank Word column,
      with a warning.
    * Names match exactly first, else ignoring case and repeated, leading or
      trailing spaces (with a warning naming the database column used).
    * A combined column (``A + B``) gets its joined value in every item
      under its key (see :class:`LayoutColumn`); the GUI shows its parts.
      A part the database lacks makes it a blank column, with a warning.

    Args:
        table: Columns and items from the data sheet.
        layout: The layout.

    Returns:
        A new table and a new layout with unknown columns marked blank and
        their warnings added (the inputs are not modified).

    Raises:
        LayoutError: If the ID column is marked as user input, a name matches
            several database columns loosely, two mapping names end up on
            the same column, or a combined column names the ID column, an
            input column or the same column twice.
    """
    columns = [c.model_copy() for c in table.columns]
    by_name = {c.name: c for c in columns}
    word_columns: list[LayoutColumn] = []
    warnings = list(layout.warnings)
    used: dict[str, str] = {}  # database column -> mapping cell that took it
    for mapped in layout.columns:
        if mapped.blank:
            word_columns.append(mapped)
            continue
        # A mode's layout names the parts itself; a layout sheet writes "A + B" in one cell.
        existing = None if mapped.parts else _match_column(mapped, by_name, layout.title)
        if mapped.parts or (existing is None and COMBINE_SEPARATOR.search(mapped.name)):
            combined = _combine(mapped, by_name, table.id_column, layout.title, warnings)
            if combined.name in used:
                raise LayoutError(
                    f"{layout.title}: {used[combined.name]} and {mapped.ref} both map '{combined.name}'."
                )
            used[combined.name] = mapped.ref
            word_columns.append(combined)
            continue
        if existing is not None and existing.name != mapped.name:
            warnings.append(
                f"Column '{mapped.name}' ({mapped.ref}) matched the database column '{existing.name}' "
                "(case or spaces differ)."
            )
            mapped = replace(mapped, name=existing.name)
        if existing is not None:
            if existing.name in used:
                raise LayoutError(
                    f"{layout.title}: {used[existing.name]} and {mapped.ref} both map the column '{existing.name}'."
                )
            used[existing.name] = mapped.ref
        word_columns.append(mapped)
        if existing is None:
            if not mapped.user_input:
                available = ", ".join(c.name for c in table.columns) or "(none)"
                warnings.append(
                    f"Column '{mapped.name}' ({mapped.ref}) is not in the item database: that Word column "
                    f"stays blank. Available columns: {available}. (Add '*' to type it in the tool, "
                    f"or write '{BLANK_MARKER}' for a blank column.)"
                    + (" To combine columns, write spaces around the '+': 'A + B'." if "+" in mapped.name else "")
                )
                word_columns[-1] = replace(mapped, blank=True)
                continue
            new = Column(name=mapped.name, user_input=True)
            columns.append(new)
            by_name[new.name] = new
            used[new.name] = mapped.ref
        elif mapped.user_input and not existing.user_input:
            if existing.name == table.id_column:
                raise LayoutError(
                    f"{layout.title}: the ID column '{existing.name}' cannot be an input column."
                )
            existing.user_input = True
    inputs = {c.name for c in columns if c.user_input}
    combined = [c for c in word_columns if c.parts]
    for column in combined:
        # Checked here: a later mapping cell with '*' can turn a part into an input column.
        typed = [p for p in column.parts if p in inputs]
        if typed:
            raise LayoutError(
                f"{layout.title}: {column.ref} combines the input column '{typed[0]}'; "
                "only database columns can be combined."
            )
    items = []
    for i in table.items:
        values = {c.name: "" if c.name in inputs else i.values.get(c.name, "") for c in columns}
        for column in combined:
            values[column.name] = combine_values(values.get(p, "") for p in column.parts)
        items.append(Item(id=i.id, values=values))
    return (
        ItemTable(id_column=table.id_column, columns=columns, items=items),
        replace(layout, columns=word_columns, warnings=warnings),
    )


def combine_values(values: Iterable[str]) -> str:
    """Join the values of a combined column's parts: one per line, empty ones skipped.

    Args:
        values: The parts' values, in order.

    Returns:
        The cell text.
    """
    return "\n".join(v.strip() for v in values if v.strip())


def _combine(
    mapped: LayoutColumn, by_name: dict[str, Column], id_column: str, source: str, warnings: list[str]
) -> LayoutColumn:
    """Resolve a combined mapping cell (``A + B``) to database columns.

    Args:
        mapped: The mapping-row column; its name holds the parts.
        by_name: Database columns by exact name.
        id_column: Name of the ID column (cannot be combined).
        source: Layout title, for messages (see :attr:`TableLayout.title`).
        warnings: Collects loose matches and missing parts.

    Returns:
        The combined column (``parts`` set, ``name`` = parts joined), or a
        blank column if a part is not in the database. The parts come from
        ``mapped.parts`` if set (a mode's layout), else from splitting the name.

    Raises:
        LayoutError: If the cell is an input column, a part is empty, marked
            ``*``, the ID column, or named twice.
    """
    where = f"{source}: {mapped.ref}"
    if mapped.user_input:
        raise LayoutError(f"{where}: a combined column cannot be an input column ('*').")
    parts: list[str] = []
    missing: list[str] = []
    for text in mapped.parts or COMBINE_SEPARATOR.split(mapped.name):
        text = text.strip()
        if not text or text.endswith(INPUT_MARKER):
            raise LayoutError(f"{where}: '{text or '(empty)'}' cannot be combined; name database columns only.")
        column = _match_column(LayoutColumn(name=text, ref=mapped.ref), by_name, source)
        if column is None:
            missing.append(text)
            continue
        if column.name != text:
            warnings.append(
                f"Column '{text}' ({mapped.ref}) matched the database column '{column.name}' "
                "(case or spaces differ)."
            )
        if column.name == id_column:
            raise LayoutError(f"{where}: the ID column '{column.name}' cannot be combined.")
        if column.user_input:
            raise LayoutError(f"{where}: '{column.name}' is an input column; only database columns can be combined.")
        if column.name in parts:
            raise LayoutError(f"{where}: '{column.name}' is combined twice.")
        parts.append(column.name)
    if missing:
        names = ", ".join(f"'{m}'" for m in missing)
        warnings.append(
            f"Combined column '{mapped.name}' ({mapped.ref}): {names} not in the item database; "
            "that Word column stays blank."
        )
        return replace(mapped, blank=True)
    name = COMBINE_JOIN.join(parts)
    if name in by_name:
        # Only reachable through loose matching; the value key would clash with that column's own.
        raise LayoutError(f"{where}: '{name}' is also a database column; write that name exactly to use it.")
    return replace(mapped, name=name, parts=tuple(parts))


def _normalised(name: str) -> str:
    """Fold a column name for lenient matching (case, repeated and outer spaces ignored).

    Args:
        name: Column name.

    Returns:
        The folded name.
    """
    return " ".join(name.split()).casefold()


def _match_column(mapped: LayoutColumn, by_name: dict[str, Column], source: str) -> Column | None:
    """Find the database column a mapping name refers to.

    Hand-typed layout names often differ from database headers only in case
    or spacing, so a loose match is accepted when it is unambiguous.

    Args:
        mapped: The mapping-row column.
        by_name: Known columns by exact name.
        source: Layout origin, for messages.

    Returns:
        The exact match, else the single loose match, else None.

    Raises:
        LayoutError: If several columns match loosely.
    """
    if mapped.name in by_name:
        return by_name[mapped.name]
    wanted = _normalised(mapped.name)
    loose = [c for name, c in by_name.items() if _normalised(name) == wanted]
    if len(loose) > 1:
        names = ", ".join(f"'{c.name}'" for c in loose)
        raise LayoutError(
            f"{source}: column '{mapped.name}' ({mapped.ref}) matches several "
            f"database columns ({names}); write the name exactly as in the database."
        )
    return loose[0] if loose else None
