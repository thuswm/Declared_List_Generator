"""Read the items table back from a declared list document exported by DLG.

The table is found by DLG's caption (0.7.0 and later), else as the first
table whose header names the ID column, by its name or by its header text in
the current layout (older exports, or after LibreOffice dropped the caption). Its columns are mapped to item value keys:

1. by the ``DLG.columns`` property the export recorded, when it fits the table;
2. by position, when the header still equals the current Word table header;
3. by header text (the bottom-most header cell of each column), compared with
   the current Word header and the column names, ignoring case and spaces.

Columns that cannot be mapped, or whose column the database no longer has,
are ignored with a warning, so a document stays readable after the layout or
the database changed. If none of this finds the ID column (e.g. its header was
renamed in a layout that has changed since the export), it is recognised by
its contents: the column whose cells are mostly known item IDs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from docx.document import Document as DocumentType
from docx.oxml.ns import qn
from docx.table import Table

from dlg.docmeta import DocumentInfo, is_dlg_table, read_info
from dlg.layout import TableLayout
from dlg.models import ItemTable

if TYPE_CHECKING:
    from dlg.docsource import DocumentSource


class DocReadError(Exception):
    """Raised when a document cannot be read as a declared list."""


@dataclass
class DocColumn:
    """One column of the document's table.

    Attributes:
        header: Its bottom-most header text, as in the document.
        key: Item value key it maps to; None if ignored (blank, unknown or unmatched).
    """

    header: str
    key: str | None


@dataclass
class DocRow:
    """One item row of the document's table.

    Attributes:
        number: Row number in the table, counting from 1 at the first item
            row (for messages: "row 3").
        id: Text of the ID cell (stripped).
        values: Cell text per mapped item key (stripped; line breaks kept).
    """

    number: int
    id: str
    values: dict[str, str]


@dataclass
class DeclaredListDocument:
    """A declared list read from a Word document.

    Attributes:
        name: Short name of the document (e.g. its file name).
        location: Its full path or URL.
        info: DLG information from the document's properties; None for
            exports older than 0.7.0.
        columns: The table's columns, in order.
        rows: Item rows with an ID, in document order (duplicates included).
        warnings: Problems that did not stop the reading.
    """

    name: str
    location: str
    info: DocumentInfo | None
    columns: list[DocColumn]
    rows: list[DocRow]
    warnings: list[str] = field(default_factory=list)

    @property
    def ids(self) -> list[str]:
        """Item IDs in document order, each once."""
        return list(dict.fromkeys(row.id for row in self.rows))

    @property
    def duplicate_ids(self) -> list[str]:
        """IDs that appear in more than one row, in document order."""
        seen: set[str] = set()
        return list(dict.fromkeys(r.id for r in self.rows if r.id in seen or seen.add(r.id)))


def read_document(
    source: DocumentSource | str | Path, table: ItemTable, layout: TableLayout | None
) -> DeclaredListDocument:
    """Read the declared list table of a Word document.

    Args:
        source: Where the document comes from (see :mod:`dlg.docsource`); a
            path is read as a file.
        table: The current item database (columns and ID column).
        layout: The current Word table layout; None for the automatic table.

    Returns:
        The table's columns and rows, mapped to the current item keys.

    Raises:
        DocReadError: If the document cannot be read, has no declared list
            table, or the table has no column for the item IDs.
    """
    if isinstance(source, (str, Path)):
        # Imported here: docsource builds on docgen, which builds on this module.
        from dlg.docsource import FileSource

        source = FileSource(Path(source))
    doc = source.open()
    name = source.name

    info = read_info(doc)
    id_column = table.id_column
    word_table = find_items_table(doc, table, layout, name)
    header_rows = _header_row_count(word_table)
    warnings: list[str] = []
    if header_rows == 0:
        # Header marks lost (e.g. edited in another program): assume DLG's one-row minimum.
        header_rows = 1
        warnings.append(f"{name}: no header rows are marked in the table; the first row is taken as the header.")
    grid = [[cell.text for cell in row.cells] for row in word_table.rows]
    headers = [text.strip() for text in grid[header_rows - 1]]

    known = {c.name for c in table.columns}
    if layout is not None:
        # Combined columns (A + B) have item values but no database column of their own.
        known.update(c.name for c in layout.columns if c.parts)
    keys = _map_columns(headers, info, table, layout, warnings)
    columns: list[DocColumn] = []
    for header, key in zip(headers, keys):
        if key is not None and key not in known:
            warnings.append(f"Column '{header or key}' of the document is no longer in the item database; it is ignored.")
            key = None
        columns.append(DocColumn(header=header, key=key))
    body = grid[header_rows:]
    if id_column not in [c.key for c in columns]:
        index = _id_column_by_contents(body, {item.id for item in table.items})
        if index is None:
            found = ", ".join(f"'{c.header}'" for c in columns if c.header) or "(none)"
            raise DocReadError(
                f"The table in {name} has no '{id_column}' column, so its items cannot be identified. "
                f"Its column headers: {found}. No column holds known {id_column} values either."
            )
        column = columns[index]
        warnings.append(
            f"Column '{column.header}' was taken as the {id_column} column because it holds known "
            f"{id_column} values (its header matches neither the table layout nor the database)."
        )
        columns[index] = DocColumn(header=column.header, key=id_column)

    rows: list[DocRow] = []
    no_id = 0
    for number, cells in enumerate(body, start=1):
        values = {col.key: text.strip() for col, text in zip(columns, cells) if col.key is not None}
        item_id = values.get(id_column, "")
        if not item_id:
            no_id += 1
            continue
        rows.append(DocRow(number=number, id=item_id, values=values))
    if no_id:
        warnings.append(f"{no_id} row(s) of the table have no {id_column} and were skipped.")
    result = DeclaredListDocument(name=name, location=source.location, info=info, columns=columns, rows=rows, warnings=warnings)
    if result.duplicate_ids:
        warnings.append(f"IDs listed more than once in the document: {', '.join(result.duplicate_ids)}.")
    return result


def _id_column_by_contents(body: list[list[str]], known_ids: set[str]) -> int | None:
    """Find the column that holds the item IDs by its cell values.

    Last resort when no header maps to the ID column. A column qualifies when
    at least half of its non-empty cells are known IDs; the one with the most
    matches wins, ties go to the leftmost column.

    Args:
        body: Cell texts of the table's data rows (one list per row, one entry
            per grid column).
        known_ids: The item IDs of the database.

    Returns:
        The column index, or None if no column qualifies.
    """
    best: int | None = None
    best_hits = 0
    width = max((len(row) for row in body), default=0)
    for index in range(width):
        values = [row[index].strip() for row in body if index < len(row) and row[index].strip()]
        hits = sum(value in known_ids for value in values)
        # Half, not all: rows of items deleted from the database since the export stay unknown.
        if hits and hits * 2 >= len(values) and hits > best_hits:
            best, best_hits = index, hits
    return best


def find_items_table(doc: DocumentType, table: ItemTable, layout: TableLayout | None, name: str) -> Table:
    """Find the declared list table of an opened document.

    Args:
        doc: The opened document.
        table: The current item database (for the ID column).
        layout: The current Word table layout; None for the automatic table.
        name: File name for messages.

    Returns:
        The table.

    Raises:
        DocReadError: If the document has no declared list table.
    """
    keys, current = _current_headers(table, layout)
    # The ID column may be titled differently in the layout (e.g. "No."), so both names find the table.
    id_labels = {table.id_column} | {h for k, h in zip(keys, current) if k == table.id_column and h}
    return _find_table(doc, id_labels, table.id_column, name)


def _find_table(doc: DocumentType, id_labels: set[str], id_column: str, name: str) -> Table:
    """Find the declared list table: DLG's caption first, else a header naming the ID column.

    Args:
        doc: The opened document.
        id_labels: Header texts that name the ID column (its name, its layout header).
        id_column: Header of the ID column (for messages).
        name: File name for messages.

    Returns:
        The table.

    Raises:
        DocReadError: If no table qualifies.
    """
    tables = doc.tables
    for table in tables:
        if is_dlg_table(table):
            return table
    wanted = {_norm(label) for label in id_labels}
    for table in tables:
        header_rows = max(_header_row_count(table), 1)
        for row in table.rows[:header_rows]:
            if any(_norm(cell.text) in wanted for cell in row.cells):
                return table
    raise DocReadError(
        f"{name} has no declared list table (none is marked by DLG or has a '{id_column}' column in its header)."
    )


def _header_row_count(table: Table) -> int:
    """Count the leading rows marked to repeat as header (``w:tblHeader``), as DLG exports them.

    Args:
        table: The table.

    Returns:
        Number of header rows (0 if none is marked).
    """
    count = 0
    for row in table.rows:
        tr_pr = row._tr.trPr
        if tr_pr is None or tr_pr.find(qn("w:tblHeader")) is None:
            break
        count += 1
    return count


def _norm(text: str) -> str:
    """Normalise header text for comparison: case and all whitespace (incl. line breaks) ignored.

    Args:
        text: Header text.

    Returns:
        Comparable form.
    """
    return " ".join(text.split()).casefold()


def _current_headers(table: ItemTable, layout: TableLayout | None) -> tuple[list[str | None], list[str]]:
    """Return the current Word columns' item keys and bottom-most header texts.

    Args:
        table: The item database.
        layout: The Word table layout; None for the automatic table.

    Returns:
        ``(keys, headers)``, one entry per current Word column.
    """
    if layout is None:
        return list(table.column_names), list(table.column_names)
    headers = [""] * len(layout.columns)
    last = layout.header_rows - 1
    for cell in layout.cells:
        if cell.row <= last < cell.row + cell.row_span:
            for c in range(cell.col, cell.col + cell.col_span):
                headers[c] = cell.text
    return layout.column_keys, headers


def _map_columns(
    headers: list[str],
    info: DocumentInfo | None,
    table: ItemTable,
    layout: TableLayout | None,
    warnings: list[str],
) -> list[str | None]:
    """Map each document column to an item key (see the module docstring for the order).

    Args:
        headers: Bottom-most header text of each document column.
        info: DLG information from the document, if any.
        table: The item database.
        layout: The current Word table layout.
        warnings: Collects columns that cannot be mapped.

    Returns:
        One item key (or None) per document column.
    """
    if info is not None and info.columns is not None and len(info.columns) == len(headers):
        return list(info.columns)
    keys, current = _current_headers(table, layout)
    if [_norm(h) for h in headers] == [_norm(h) for h in current]:
        return list(keys)

    # By header text: the current Word header first, then the bare column names.
    by_text: dict[str, str] = {}
    for key, header in zip(keys, current):
        if key is not None:
            by_text.setdefault(_norm(header), key)
    for name in table.column_names:
        by_text.setdefault(_norm(name), name)
    mapped: list[str | None] = []
    used: set[str] = set()
    for header in headers:
        key = by_text.get(_norm(header))
        if key is None:
            if header:
                warnings.append(f"Column '{header}' of the document matches no column of the item database; it is ignored.")
        elif key in used:
            warnings.append(f"Column '{header}' of the document matches '{key}' a second time; it is ignored.")
            key = None
        else:
            used.add(key)
        mapped.append(key)
    return mapped
