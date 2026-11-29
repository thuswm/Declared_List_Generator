"""Tests for reviewing a declared list document against the item database."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from dlg.app import create_app
from dlg.config import Config
from dlg.docgen import generate_declared_list
from dlg.docmeta import DocumentInfo
from dlg.docread import read_document
from dlg.models import Column, Item, ItemTable
from dlg.review import DIFFERENT, OK, UNKNOWN, comparable, review_document

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
LOCAL = ("127.0.0.1", 50000)

TABLE = ItemTable(
    id_column="ID",
    columns=[Column(name="ID"), Column(name="Name"), Column(name="Note"), Column(name="Serial", user_input=True)],
    items=[
        Item(id="A", values={"ID": "A", "Name": "Pump", "Note": "line 1\r\nline 2", "Serial": ""}),
        Item(id="B", values={"ID": "B", "Name": "Valve", "Note": "  spaced  ", "Serial": ""}),
        Item(id="C", values={"ID": "C", "Name": "Hose\x07", "Note": "", "Serial": ""}),
    ],
)


def _export(tmp_path: Path, ids: list[str], serials: dict[str, str] | None = None) -> Path:
    """Export items of TABLE (with typed serial numbers) and return the document path."""
    items = [i for i in TABLE.with_user_values({k: {"Serial": v} for k, v in (serials or {}).items()})
             if i.id in ids]
    return generate_declared_list(TEMPLATE, TABLE.column_names, items, tmp_path / "dl.docx",
                                  info=DocumentInfo(version="0.7.0"))


def _set_cell(path: Path, row: int, col: int, text: str) -> None:
    """Change a cell of DLG's table (row 0 = header)."""
    doc = Document(str(path))
    doc.tables[0].cell(row, col).text = text
    doc.save(str(path))


def _review(path: Path, table: ItemTable = TABLE):
    return review_document(read_document(path, table, None), table)


def test_unchanged_document_is_all_ok(tmp_path: Path) -> None:
    """Line endings, outer spaces and control characters do not count as differences."""
    result = _review(_export(tmp_path, ["A", "B", "C"]))
    assert [r.status for r in result.rows] == [OK, OK, OK]
    assert [c.key for c in result.columns] == ["Name", "Note"]  # not the ID, not the input column
    assert result.skipped == ["Serial"]


def test_edited_cell_and_changed_database_are_different(tmp_path: Path) -> None:
    """A cell edited in Word, or a value changed in the database, shows both values."""
    path = _export(tmp_path, ["A", "B"])
    _set_cell(path, 1, 1, "Pump XL")  # edited in the document
    changed = TABLE.model_copy(deep=True)
    changed.items[1].values["Note"] = "new note"  # changed in the database
    result = _review(path, changed)
    a, b = result.rows
    assert (a.status, a.database) == (DIFFERENT, {"Name": "Pump"})
    assert a.values["Name"] == "Pump XL"
    assert (b.status, b.database) == (DIFFERENT, {"Note": "new note"})
    assert result.count(DIFFERENT) == 2 and result.count(OK) == 0


def test_input_columns_are_not_compared(tmp_path: Path) -> None:
    """Typed values (and TBD) may differ from the database: input columns are skipped."""
    path = _export(tmp_path, ["A"], {"A": "SN-1"})
    _set_cell(path, 1, 3, "TBD")
    assert _review(path).rows[0].status == OK


def test_unknown_and_duplicate_ids(tmp_path: Path) -> None:
    """An ID the database lacks is 'unknown'; a repeated ID is flagged on every row."""
    path = _export(tmp_path, ["A", "B", "C"])
    _set_cell(path, 2, 0, "GONE")
    _set_cell(path, 3, 0, "A")
    _set_cell(path, 3, 1, "Pump")  # make the copy of A match A
    _set_cell(path, 3, 2, "line 1\nline 2")
    result = _review(path)
    statuses = [(r.id, r.status, r.duplicate) for r in result.rows]
    assert statuses == [("A", OK, True), ("GONE", UNKNOWN, False), ("A", OK, True)]
    assert result.duplicates == 2 and result.count(UNKNOWN) == 1


def test_comparable() -> None:
    """The comparison form: control characters gone, line endings unified, outer spaces stripped."""
    assert comparable(" a\r\nb\rc\x07 ") == "a\nb\nc"


@pytest.fixture()
def db_copy(tmp_path: Path) -> Path:
    """A copy of the example database that a test may change."""
    path = tmp_path / "items.xlsx"
    shutil.copy(ROOT / "data" / "items.xlsx", path)
    return path


def test_review_endpoint(tmp_path: Path, db_copy: Path) -> None:
    """POST /api/review reports counts, compared and skipped columns and the differing values."""
    cfg = Config(items_file=db_copy, template_file=TEMPLATE, sessions_dir=tmp_path / "s",
                 output_dir=tmp_path / "out", table_layout_file=ROOT / "data" / "layout_example.xlsx",
                 max_database_age_days=0)
    client = TestClient(create_app(cfg), client=LOCAL)
    r = client.post("/api/export", json={"selected_ids": ["DL-001", "DL-002"], "file_name": "dl"})
    path = r.json()["path"]

    # The database changes after the export: DL-002 gets another supplier.
    wb = load_workbook(db_copy)
    ws = wb.worksheets[0]
    header = [c.value for c in ws[1]]
    for row in ws.iter_rows(min_row=2):
        if row[header.index("ID")].value == "DL-002":
            old_supplier = row[header.index("Supplier")].value
            row[header.index("Supplier")].value = "New Supplier Ltd"
    wb.save(db_copy)

    body = client.post("/api/review", json={"path": path}).json()
    assert body["counts"] == {"ok": 1, "different": 1, "unknown": 0, "duplicate": 0}
    assert [c["key"] for c in body["columns"]] == ["Name", "Supplier", "Category"]
    assert body["skipped"] == ["Serial number", "Checked\nby"]
    row = body["rows"][1]
    assert row["database"] == {"Supplier": "New Supplier Ltd"}
    assert row["values"]["Supplier"] == old_supplier

    remote = TestClient(client.app, client=("192.168.1.20", 50000))
    assert remote.post("/api/review", json={"path": path}).status_code == 403
    assert client.post("/api/review", json={"path": str(TEMPLATE)}).status_code == 400
