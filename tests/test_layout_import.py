"""Tests for *Import from Excel*: a layout sheet turned into a mode's layout."""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient
from lxml import etree

from dlg.app import create_app
from dlg.config import Config
from dlg.docgen import build_document
from dlg.layout import apply_layout, load_layout
from dlg.modes import MODE_KIND, layout_from_spec, spec_from_layout
from dlg.sources.excel import ExcelItemSource

from test_layout import make_workbook

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
ITEMS = ROOT / "data" / "items.xlsx"
EXAMPLE_LAYOUT = ROOT / "data" / "layout_example.xlsx"
LOCAL = ("127.0.0.1", 50000)


def _applied(workbook: Path, items: Path, sheet: str = "Word layout"):
    """The item table and the sheet's layout, matched to the database."""
    return apply_layout(ExcelItemSource(items).load(), load_layout(workbook, sheet, required=True))


def _word_table(table, layout) -> bytes:
    """The Word table XML DLG exports for two items with this layout."""
    items = [i for i in table.items][:2]
    doc = build_document(TEMPLATE, table.column_names, items, "Rig 7", layout)
    return etree.tostring(doc.tables[-1]._tbl)


def test_imported_example_layout_exports_the_same_word_table() -> None:
    """Sheet → mode layout → Word gives exactly the Word table the sheet gives."""
    table, from_sheet = _applied(EXAMPLE_LAYOUT, ITEMS)
    spec = spec_from_layout(from_sheet)
    table2, from_mode = apply_layout(ExcelItemSource(ITEMS).load(), layout_from_spec(spec, "mode 'Example'"))
    assert from_mode.column_keys == from_sheet.column_keys
    assert from_mode.widths == from_sheet.widths
    assert from_mode.header_rows == from_sheet.header_rows
    assert from_mode.cells == from_sheet.cells
    assert _word_table(table2, from_mode) == _word_table(table, from_sheet)


def test_import_resolves_names_combinations_inputs_and_blanks(tmp_path: Path) -> None:
    """Database spelling, A + B as a list, '*' as input, \\blank as blank, a missing name kept."""
    db = make_workbook(tmp_path / "db.xlsx", [
        ["Item", None, None, None, None, None],
        ["id", "Name + volt", "Lot*", "\\blank", "Colour", "Amp + Shade"],
    ], ("A1:F1",), {"A": 5, "B": 30})
    _, layout = _applied(db, db)
    spec = spec_from_layout(layout)
    assert [c.model_dump(exclude={"width", "name"}) for c in spec.columns] == [
        {"source": "ID", "input": "", "blank": False},
        {"source": ["Name", "Volt"], "input": "", "blank": False},
        {"source": None, "input": "Lot", "blank": False},
        {"source": None, "input": "", "blank": True},
        {"source": "Colour", "input": "", "blank": False},          # missing: kept, blank again when used
        {"source": ["Amp", "Shade"], "input": "", "blank": False},  # missing part: kept as written
    ]
    assert [c.width for c in spec.columns][:2] == [5, 30]
    assert spec.header[0].col_span == 6 and spec.header[0].text == "Item"
    assert spec.row_heights == []  # no stored heights: nothing to say
    # Used again, the missing ones give the same warnings as the sheet did.
    _, again = apply_layout(ExcelItemSource(db).load(), layout_from_spec(spec, "mode 'M'"))
    assert again.column_keys == layout.column_keys
    assert len(again.warnings) == len([w for w in layout.warnings if "not in the item database" in w])


def _client(tmp_path: Path) -> TestClient:
    """A modes folder with mode 'Rig' (with a layout of its own) and the example files."""
    modes = tmp_path / "modes"
    modes.mkdir()
    cfg = Config(items_file=ITEMS, template_file=TEMPLATE, sessions_dir=tmp_path / "s",
                 output_dir=tmp_path / "out", max_database_age_days=0, modes_dir=modes)
    return TestClient(create_app(cfg), client=LOCAL)


def test_api_import_from_the_modes_layout_file(tmp_path: Path) -> None:
    """Defaults: the mode's layout file and sheet; the mode's own layout does not hide the sheet."""
    client = _client(tmp_path)
    mode = {"table_layout_file": str(EXAMPLE_LAYOUT), "layout": {"columns": [{"source": "ID"}]}}
    r = client.post("/api/modes/import-layout", json={"mode": mode})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"] == "layout_example.xlsx › Word layout"
    assert len(body["layout"]["columns"]) == 6 and body["warnings"] == []
    # The result is a valid layout for the mode file.
    saved = client.put("/api/modes/file", json={"name": "Rig", "mode": {**mode, "layout": body["layout"]}})
    assert saved.status_code == 200, saved.text
    assert json.loads((tmp_path / "modes" / "Rig" / "mode.json").read_text(encoding="utf-8"))["schema_version"] == 2


def test_api_import_from_a_chosen_file_and_sheet(tmp_path: Path) -> None:
    """Another workbook and sheet name; names are matched to the mode's database."""
    db = make_workbook(tmp_path / "other.xlsx", [["Name", "Volt"]], sheet="My layout")
    client = _client(tmp_path)
    r = client.post("/api/modes/import-layout",
                    json={"mode": {"items_file": str(db)}, "file": str(db), "sheet": "my layout"})
    assert r.status_code == 200, r.text
    assert [c["source"] for c in r.json()["layout"]["columns"]] == ["Name", "Volt"]
    assert r.json()["source"] == "other.xlsx › My layout"


def test_api_import_errors(tmp_path: Path) -> None:
    """A missing sheet, a wrong file type or a broken sheet: 400 with the reason."""
    client = _client(tmp_path)
    r = client.post("/api/modes/import-layout", json={"mode": {}})  # items.xlsx has no layout sheet
    assert r.status_code == 400 and "Sheet 'Word layout' not found in items.xlsx" in r.json()["detail"]
    r = client.post("/api/modes/import-layout", json={"mode": {}, "file": str(TEMPLATE)})
    assert r.status_code == 400 and ".xlsx" in r.json()["detail"]
    broken = make_workbook(tmp_path / "broken.xlsx", [["ID", "Name", "name"]])
    r = client.post("/api/modes/import-layout", json={"mode": {"items_file": str(broken)}})
    assert r.status_code == 400 and "both map the column 'Name'" in r.json()["detail"]
