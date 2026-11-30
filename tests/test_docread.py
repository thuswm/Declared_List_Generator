"""Tests for reading the declared list table back from a Word document."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from openpyxl import Workbook

from dlg.docgen import generate_declared_list
from dlg.docmeta import DocumentInfo
from dlg.docread import DocReadError, read_document
from dlg.layout import apply_layout, load_layout
from dlg.models import ItemTable
from dlg.sources.excel import ExcelItemSource

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
ITEMS_XLSX = ROOT / "data" / "items.xlsx"
LAYOUT_XLSX = ROOT / "data" / "layout_example.xlsx"


def _db(layout_path: Path | None = LAYOUT_XLSX):
    """The example database with a layout applied (as the app loads it)."""
    table = ExcelItemSource(ITEMS_XLSX).load()
    if layout_path is None:
        return table, None
    return apply_layout(table, load_layout(layout_path, "Word layout", required=True))


def _export(tmp_path: Path, table: ItemTable, layout, ids: list[str], values=None, info: bool = True,
            name: str = "a.docx") -> Path:
    """Export the given items like the app does (optionally without DLG info)."""
    items = [i for i in table.with_user_values(values or {}) if i.id in ids]
    meta = DocumentInfo(version="0.7.0", id_column=table.id_column) if info else None
    return generate_declared_list(TEMPLATE, table.column_names, items, tmp_path / name, "Rig 7", layout,
                                  info=meta)


def _strip_dlg_marks(path: Path) -> None:
    """Make a document look like a 0.6.0 export: no caption (custom properties are not written without info)."""
    doc = Document(str(path))
    for caption in doc.element.body.iter(qn("w:tblCaption")):
        caption.getparent().remove(caption)
    doc.save(str(path))


def _layout_file(tmp_path: Path, rows: list[list[str | None]], merges=()) -> Path:
    """Write a layout workbook."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Word layout"
    for row in rows:
        ws.append(row)
    for rng in merges:
        ws.merge_cells(rng)
    path = tmp_path / "layout.xlsx"
    wb.save(path)
    return path


def test_round_trip_with_layout(tmp_path: Path) -> None:
    """IDs, database values and typed input values come back, mapped to item keys."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001", "DL-003"],
                   {"DL-001": {"Serial number": "SN-1", "Checked by": "Ann\nB."}})
    doc = read_document(path, table, layout)
    assert doc.ids == ["DL-001", "DL-003"]
    assert [c.key for c in doc.columns] == ["ID", "Name", "Supplier", "Category", "Serial number", "Checked by"]
    first = doc.rows[0]
    assert first.number == 1
    assert first.values["Serial number"] == "SN-1"
    assert first.values["Checked by"] == "Ann\nB."  # line breaks survive
    assert first.values["Name"] == next(i for i in table.items if i.id == "DL-001").values["Name"]
    assert doc.info is not None and doc.info.version == "0.7.0"
    assert doc.warnings == []


def test_old_export_found_by_id_column_and_mapped_by_position(tmp_path: Path) -> None:
    """A 0.6.0 export (no caption, no info) of the automatic table is still read."""
    table, _ = _db(None)
    path = _export(tmp_path, table, None, ["DL-002"], info=False)
    _strip_dlg_marks(path)
    doc = read_document(path, table, None)
    assert doc.info is None
    assert doc.ids == ["DL-002"]
    assert [c.key for c in doc.columns] == table.column_names


def test_recorded_columns_win_after_the_layout_changed(tmp_path: Path) -> None:
    """With DLG info, a reordered and retitled layout does not matter."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001"], {"DL-001": {"Serial number": "SN-1"}})
    new_layout = _layout_file(tmp_path, [["Serial", "Part", "Title"], ["Serial number*", "ID", "Name"]])
    table2, layout2 = _db(new_layout)
    doc = read_document(path, table2, layout2)
    assert doc.rows[0].values["Serial number"] == "SN-1"
    assert doc.rows[0].values["ID"] == "DL-001"


def test_header_text_used_when_layout_changed_and_no_info(tmp_path: Path) -> None:
    """Without info and with a different layout, columns are matched by header text; others are ignored."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001"], {"DL-001": {"Serial number": "SN-1"}}, info=False)
    _strip_dlg_marks(path)
    # The new layout reorders the columns, keeps "No." for the ID, retitles the serial number
    # and drops "Checked by" (an input column that only the old layout had).
    new_layout = _layout_file(tmp_path, [["Serial", "No.", "Designation"], ["Serial number*", "ID", "Name"]])
    table2, layout2 = _db(new_layout)
    doc = read_document(path, table2, layout2)
    by_header = {c.header: c.key for c in doc.columns}
    assert by_header["No."] == "ID"  # the table is found by the ID column's layout header
    assert by_header["Designation"] == "Name"  # current header text
    assert by_header["Serial number"] == "Serial number"  # column name
    assert by_header["Supplier"] == "Supplier" and by_header["Category"] == "Category"
    assert by_header["Checked\nby"] is None
    assert any("Checked" in w and "matches no column" in w for w in doc.warnings)
    assert doc.rows[0].values["Serial number"] == "SN-1"


def test_no_id_column_is_an_error(tmp_path: Path) -> None:
    """If the ID column cannot be mapped, the items cannot be identified."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001"], info=False)
    _strip_dlg_marks(path)  # the old layout titles the ID column "No.", so no header names "ID"
    with pytest.raises(DocReadError, match="no declared list table"):
        read_document(path, table, None)


def test_id_column_found_by_contents_after_layout_renamed_it(tmp_path: Path) -> None:
    """User's 0.7.0 report: the ID header was renamed and nothing else maps it, so its values identify it."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001", "DL-003"], info=False)  # DLG's caption, no DLG.columns
    # The current layout titles the ID column "Ref." instead of "No.", and "Designation" is gone too.
    new_layout = _layout_file(tmp_path, [["Ref.", "Title"], ["ID", "Name"]])
    table2, layout2 = _db(new_layout)
    doc = read_document(path, table2, layout2)
    assert doc.ids == ["DL-001", "DL-003"]
    assert next(c for c in doc.columns if c.header == "No.").key == "ID"
    assert any("'No.' was taken as the ID column" in w for w in doc.warnings)


def test_no_column_with_ids_lists_the_headers(tmp_path: Path) -> None:
    """When even the contents give no ID column, the error names the headers found."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001"], info=False)
    new_layout = _layout_file(tmp_path, [["Ref.", "Title"], ["ID", "Name"]])
    table2, layout2 = _db(new_layout)
    doc = Document(str(path))
    doc.tables[0].rows[-1].cells[0].text = "XX-999"  # the only ID cell no longer holds a known ID
    doc.save(str(path))
    with pytest.raises(DocReadError, match=r"has no 'ID' column.*headers: 'No\.', 'Designation'"):
        read_document(path, table2, layout2)


def test_column_gone_from_database_is_ignored(tmp_path: Path) -> None:
    """A recorded column that the database no longer has is ignored with a warning."""
    table, layout = _db()
    path = _export(tmp_path, table, layout, ["DL-001"])
    table_without_supplier = ItemTable(id_column=table.id_column,
                                       columns=[c for c in table.columns if c.name != "Supplier"],
                                       items=table.items)
    doc = read_document(path, table_without_supplier, layout)
    assert "Supplier" not in doc.rows[0].values
    assert any("Supplier" in w and "no longer" in w for w in doc.warnings)


def test_rows_without_id_and_duplicates(tmp_path: Path) -> None:
    """Rows without an ID are skipped; duplicate IDs are kept and reported."""
    table, _ = _db(None)
    path = _export(tmp_path, table, None, ["DL-001", "DL-002"])
    doc = Document(str(path))
    word_table = doc.tables[0]
    word_table.rows[2].cells[0].text = "DL-001"  # second item row now repeats DL-001
    extra = word_table.add_row()
    extra.cells[1].text = "note without ID"
    doc.save(str(path))
    result = read_document(path, table, None)
    assert [r.id for r in result.rows] == ["DL-001", "DL-001"]
    assert result.ids == ["DL-001"] and result.duplicate_ids == ["DL-001"]
    assert any("1 row(s)" in w for w in result.warnings)
    assert any("more than once" in w for w in result.warnings)


def test_dlg_table_found_after_another_table(tmp_path: Path) -> None:
    """The caption picks DLG's table even when another table with an ID header comes first."""
    table, _ = _db(None)
    path = _export(tmp_path, table, None, ["DL-004"])
    doc = Document(str(path))
    other = doc.add_table(rows=2, cols=1)
    other.cell(0, 0).text = "ID"
    other.cell(1, 0).text = "REV-1"
    doc.element.body.insert(0, other._tbl)  # move it to the top of the document
    doc.save(str(path))
    assert read_document(path, table, None).ids == ["DL-004"]


def test_missing_header_marks_warn(tmp_path: Path) -> None:
    """Without repeat-header marks the first row is taken as the header, with a warning."""
    table, _ = _db(None)
    path = _export(tmp_path, table, None, ["DL-001"])
    doc = Document(str(path))
    for mark in list(doc.element.body.iter(qn("w:tblHeader"))):
        mark.getparent().remove(mark)
    doc.save(str(path))
    result = read_document(path, table, None)
    assert result.ids == ["DL-001"]
    assert any("no header rows are marked" in w for w in result.warnings)


@pytest.mark.parametrize("name, content, message", [
    ("a.txt", b"x", "Not a Word document"),
    ("missing.docx", None, "not found"),
    ("broken.docx", b"not a zip", "Cannot read"),
])
def test_unreadable_files(tmp_path: Path, name: str, content: bytes | None, message: str) -> None:
    """Wrong type, missing and damaged files give clear errors."""
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)
    table, _ = _db(None)
    with pytest.raises(DocReadError, match=message):
        read_document(path, table, None)


def test_document_without_any_table(tmp_path: Path) -> None:
    """The template itself has no table: a clear error."""
    table, _ = _db(None)
    with pytest.raises(DocReadError, match="no declared list table"):
        read_document(TEMPLATE, table, None)
