"""Review a declared list document against the item database.

Each row of the document's table is compared with the database item of the
same ID, column by column. Only columns whose values come from the database
are compared: input (``*``) columns hold values typed per document, and blank
or unmatched columns hold nothing to check. Values are compared as the export
would write them (control characters removed, line endings unified, leading
and trailing spaces ignored), so an unchanged item never shows up as different.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from dlg.docgen import clean_text
from dlg.docread import DeclaredListDocument
from dlg.models import ItemTable

#: Row statuses: every compared cell matches / some differ / the ID is not in the database.
OK, DIFFERENT, UNKNOWN = "ok", "different", "unknown"


@dataclass
class ReviewColumn:
    """A compared column.

    Attributes:
        key: Item value key (database column name).
        header: Its header text in the document.
    """

    key: str
    header: str


@dataclass
class ReviewRow:
    """The review of one document row.

    Attributes:
        number: Row number in the table (1 = first item row).
        id: Item ID.
        status: :data:`OK`, :data:`DIFFERENT` or :data:`UNKNOWN`.
        duplicate: True if the ID appears in more than one row.
        values: Document value per compared column.
        database: Database value of each column that differs (empty unless
            ``status`` is :data:`DIFFERENT`).
    """

    number: int
    id: str
    status: str
    duplicate: bool
    values: dict[str, str]
    database: dict[str, str] = field(default_factory=dict)


@dataclass
class Review:
    """Result of reviewing a document.

    Attributes:
        columns: Compared columns, in document order.
        skipped: Header texts of document columns not compared (input, blank, unmatched).
        rows: One entry per document row with an ID, in document order.
    """

    columns: list[ReviewColumn]
    skipped: list[str]
    rows: list[ReviewRow]

    def count(self, status: str) -> int:
        """Number of rows with a status.

        Args:
            status: :data:`OK`, :data:`DIFFERENT` or :data:`UNKNOWN`.

        Returns:
            The count.
        """
        return sum(1 for row in self.rows if row.status == status)

    @property
    def duplicates(self) -> int:
        """Number of rows whose ID appears more than once."""
        return sum(1 for row in self.rows if row.duplicate)


def comparable(text: str) -> str:
    """Return text in the form compared by the review.

    Args:
        text: A database value or document cell text.

    Returns:
        The text as Word stores it: control characters removed, ``\\r\\n`` and
        ``\\r`` as ``\\n`` (both become a line break), outer spaces stripped.
    """
    return clean_text(text).strip()


def review_document(doc: DeclaredListDocument, table: ItemTable) -> Review:
    """Compare a document's table with the item database.

    Args:
        doc: The document as read by :func:`dlg.docread.read_document`.
        table: The current item database (with the layout applied).

    Returns:
        The review.
    """
    inputs = {c.name for c in table.columns if c.user_input}
    columns: list[ReviewColumn] = []
    skipped: list[str] = []
    for col in doc.columns:
        # The ID matched by definition; input and unmatched columns hold nothing from the database.
        if col.key is None or col.key in inputs:
            if col.header:
                skipped.append(col.header)
        elif col.key != table.id_column:
            columns.append(ReviewColumn(key=col.key, header=col.header or col.key))

    items = {item.id: item for item in table.items}
    duplicates = set(doc.duplicate_ids)
    rows: list[ReviewRow] = []
    for row in doc.rows:
        values = {c.key: row.values.get(c.key, "") for c in columns}
        item = items.get(row.id)
        if item is None:
            rows.append(ReviewRow(row.number, row.id, UNKNOWN, row.id in duplicates, values))
            continue
        database = {
            c.key: item.values.get(c.key, "")
            for c in columns
            if comparable(values[c.key]) != comparable(item.values.get(c.key, ""))
        }
        rows.append(ReviewRow(row.number, row.id, DIFFERENT if database else OK, row.id in duplicates,
                              values, database))
    return Review(columns=columns, skipped=skipped, rows=rows)
