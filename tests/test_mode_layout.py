"""Tests for a mode's table layout (``layout`` in the mode file, made in DLG's editor)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config
from dlg.layout import LayoutError, apply_layout
from dlg.modes import MODE_KIND, LayoutSpec, Mode, ModeError, layout_from_spec, load_mode, parse_mode, save_mode
from dlg.models import Column, Item, ItemTable

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ("127.0.0.1", 50000)

#: Two header rows: "Item" over ID and Name, "Rating" (rotated) merged down, "Check" over the input column.
LAYOUT = {
    "columns": [
        {"source": "ID", "width": 6},
        {"source": "Name", "width": 20},
        {"source": ["Supplier", "Category"], "width": 14},
        {"input": "Checked by*", "width": 8},
        {"blank": True, "width": 4},
    ],
    "header": [
        {"row": 0, "col": 0, "col_span": 2, "text": "Item", "align": "center"},
        {"row": 0, "col": 2, "row_span": 2, "text": "Source", "rotation": "up"},
        {"row": 0, "col": 3, "col_span": 2, "text": "Check"},
        {"row": 1, "col": 0, "text": "No."},
        {"row": 1, "col": 1, "text": "Designation"},
        {"row": 1, "col": 3, "text": "By", "valign": "center"},
        {"row": 1, "col": 4, "text": ""},
    ],
    "row_heights": [None, 40],
}


def _spec(**changes: object) -> LayoutSpec:
    return LayoutSpec.model_validate({**LAYOUT, **changes})


def _table() -> ItemTable:
    names = ("ID", "Name", "Supplier", "Category")
    return ItemTable(id_column="ID", columns=[Column(name=n) for n in names],
                     items=[Item(id="P-1", values={"ID": "P-1", "Name": "Pump", "Supplier": "Acme", "Category": ""})])


# ---- the format -------------------------------------------------------------

def test_layout_becomes_the_internal_layout() -> None:
    """Columns, keys, header cells, widths and row heights as a layout sheet would give them."""
    layout = layout_from_spec(_spec(), "mode 'Rig'")
    assert [(c.name, c.user_input, c.blank, c.parts, c.ref) for c in layout.columns] == [
        ("ID", False, False, (), "column 1"), ("Name", False, False, (), "column 2"),
        ("Supplier + Category", False, False, ("Supplier", "Category"), "column 3"),
        ("Checked by", True, False, (), "column 4"), ("", False, True, (), "column 5")]
    assert layout.header_rows == 2
    assert layout.widths == [6, 20, 14, 8, 4]
    assert layout.row_heights == [None, 40]
    assert not layout.from_excel and layout.title == "Table layout of mode 'Rig'"
    source = next(c for c in layout.cells if c.text == "Source")
    assert (source.row, source.col, source.row_span, source.rotation, source.valign) == (0, 2, 2, "up", "bottom")
    assert [(c.row, c.col) for c in layout.cells] == sorted((c.row, c.col) for c in layout.cells)


def test_apply_layout_with_a_mode_layout() -> None:
    """Combined parts come from the list, the input column is added, the blank stays blank."""
    table, layout = apply_layout(_table(), layout_from_spec(_spec(), "mode 'Rig'"))
    assert layout.column_keys == ["ID", "Name", "Supplier + Category", "Checked by", None]
    assert table.items[0].values["Supplier + Category"] == "Acme"  # empty Category: no empty line
    assert [c.name for c in table.columns if c.user_input] == ["Checked by"]
    assert layout.warnings == []


def test_listed_parts_are_combined_even_if_a_column_has_the_joined_name() -> None:
    """In a mode layout a list always means "combine"; a plain name is always one column."""
    table = _table()
    table.columns.append(Column(name="Supplier + Category"))
    table.items[0].values["Supplier + Category"] = "own"
    spec = LayoutSpec(columns=[{"source": "ID"}, {"source": "Supplier + Category"}])
    _, layout = apply_layout(table, layout_from_spec(spec, "m"))
    assert layout.columns[1].parts == ()
    spec = LayoutSpec(columns=[{"source": "ID"}, {"source": ["Supplier", "Category"]}])
    with pytest.raises(LayoutError, match="also a database column"):
        apply_layout(table, layout_from_spec(spec, "m"))


def test_no_header_gives_one_row_with_the_column_names() -> None:
    """Like a layout sheet with only its mapping row."""
    layout = layout_from_spec(_spec(header=[], row_heights=[]), "m")
    assert layout.header_rows == 1
    assert [c.text for c in layout.cells] == ["ID", "Name", "Supplier + Category", "Checked by", ""]


def test_missing_column_is_blank_with_a_warning_naming_the_column_number() -> None:
    """As for a layout sheet; the message names the column, not an Excel cell."""
    spec = LayoutSpec(columns=[{"source": "ID"}, {"source": "Colour"}])
    _, layout = apply_layout(_table(), layout_from_spec(spec, "mode 'Rig'"))
    assert layout.column_keys == ["ID", None]
    assert "'Colour' (column 2) is not in the item database" in layout.warnings[0]


def test_mapping_errors_name_the_mode_layout() -> None:
    """Errors read naturally for a mode layout."""
    spec = LayoutSpec(columns=[{"source": "Name"}, {"source": "name"}])
    with pytest.raises(LayoutError, match=r"Table layout of mode 'Rig': column 1 and column 2 both map the column 'Name'"):
        apply_layout(_table(), layout_from_spec(spec, "mode 'Rig'"))
    spec = LayoutSpec(columns=[{"source": ["ID", "Name"]}])
    with pytest.raises(LayoutError, match=r"Table layout of mode 'Rig': column 1: the ID column 'ID' cannot be combined"):
        apply_layout(_table(), layout_from_spec(spec, "mode 'Rig'"))


@pytest.mark.parametrize("changes, fragment", [
    ({"columns": []}, "at least 1"),
    ({"columns": [{"source": "A", "blank": True}]}, "exactly one of"),
    ({"columns": [{}]}, "exactly one of"),
    ({"columns": [{"source": []}]}, "needs column names"),
    ({"columns": [{"source": ["A", " "]}]}, "needs column names"),
    ({"columns": [{"source": ["A", "A"]}]}, "names a column twice"),
    ({"columns": [{"source": "A", "width": 0}]}, "greater than 0"),
    ({"header": LAYOUT["header"][:-1]}, "no header cell covers row 2, column 5"),
    ({"header": [*LAYOUT["header"], {"row": 1, "col": 0}]}, "overlap at row 2, column 1"),
    ({"header": [{"row": 0, "col": 4, "col_span": 2}]}, "reaches past the last column"),
    ({"row_heights": [None, 40, 10]}, "3 row heights for 2 header row"),
    ({"row_heights": [-1, 40]}, "between 0 and 1000"),
    ({"header": [{**LAYOUT["header"][0], "rotation": "sideways"}, *LAYOUT["header"][1:]]}, "rotation"),
])
def test_invalid_layouts(changes: dict, fragment: str) -> None:
    """Each problem is reported, with the field in the mode's message."""
    with pytest.raises(ModeError, match=fragment):
        parse_mode({"kind": MODE_KIND, "schema_version": 2, "layout": {**LAYOUT, **changes}}, "Mode 'X'")


def test_single_name_list_is_a_plain_column_and_input_star_is_dropped() -> None:
    """["Name"] is just Name; an input name written with '*' as in the layout sheet loses it."""
    spec = LayoutSpec(columns=[{"source": ["Name"]}, {"input": " Lot * "}])
    assert spec.columns[0].source == "Name" and spec.columns[1].input == "Lot"


def test_mode_file_versions(tmp_path: Path) -> None:
    """A layout is written as version 2; reading it back gives the same layout."""
    path = tmp_path / "Rig.json"
    save_mode(Mode(layout=_spec()), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema_version"] == 2 and data["layout"]["columns"][2]["source"] == ["Supplier", "Category"]
    assert load_mode(path).layout == _spec()


def test_readable_names() -> None:
    """A name is kept (spaces tidied) for database and combined columns only; it is the default header."""
    spec = LayoutSpec(columns=[{"source": "ID", "name": "  Item   no. "}, {"source": ["Supplier", "Category"], "name": "Origin"},
                               {"input": "Lot", "name": "ignored"}, {"blank": True, "name": "ignored"},
                               {"source": "Name"}])
    assert [c.name for c in spec.columns] == ["Item no.", "Origin", "", "", ""]
    layout = layout_from_spec(spec, "mode 'Rig'")
    assert [c.text for c in layout.cells] == ["Item no.", "Origin", "Lot", "", "Name"]
    assert [c.title for c in layout.columns] == ["Item no.", "Origin", "", "", ""]
    assert [c.name for c in layout.columns][:2] == ["ID", "Supplier + Category"]  # the value keys stay
    with pytest.raises(ValueError):
        LayoutSpec(columns=[{"source": "ID", "name": "x" * 201}])


def test_names_are_left_out_of_the_file_when_empty(tmp_path: Path) -> None:
    """Older DLGs read the file unchanged: an empty name is not written; a set one is."""
    path = tmp_path / "Rig.json"
    save_mode(Mode(layout=_spec()), path)
    assert all("name" not in c for c in json.loads(path.read_text(encoding="utf-8"))["layout"]["columns"])
    columns = [dict(LAYOUT["columns"][0], name="Item no."), *LAYOUT["columns"][1:]]
    save_mode(Mode(layout=_spec(columns=columns)), path)
    written = json.loads(path.read_text(encoding="utf-8"))["layout"]["columns"]
    assert written[0]["name"] == "Item no." and "name" not in written[1]
    assert load_mode(path).layout.columns[0].name == "Item no."


# ---- the API uses it -----------------------------------------------------------

def _client(tmp_path: Path, layout: dict) -> TestClient:
    """The example database; a mode 'Rig' with the given layout; a personal layout file that must lose."""
    modes = tmp_path / "modes"
    modes.mkdir()
    (modes / "Rig.json").write_text(json.dumps({"kind": MODE_KIND, "schema_version": 2, "layout": layout}),
                                    encoding="utf-8")
    cfg = Config(items_file=ROOT / "data" / "items.xlsx", template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "s", output_dir=tmp_path / "out", max_database_age_days=0,
                 table_layout_file=ROOT / "data" / "layout_example.xlsx", modes_dir=modes, active_mode="Rig")
    return TestClient(create_app(cfg), client=LOCAL)


def test_api_uses_the_mode_layout_and_exports_it(tmp_path: Path) -> None:
    """The mode layout wins over the layout file; Word gets its header, merges and combined cells."""
    client = _client(tmp_path, LAYOUT)
    body = client.get("/api/items").json()
    assert body["layout"] == "mode 'Rig'"
    assert body["word_columns"] == ["ID", "Name", "Supplier + Category", "Checked by", "(blank)"]
    assert client.get("/api/modes").json()["overrides"] == ["table_layout_file"]
    r = client.post("/api/export", json={"selected_ids": ["DL-001"], "file_name": "x",
                                         "user_values": {"DL-001": {"Checked by": "Ann"}}})
    assert r.status_code == 200, r.text
    table = Document(r.json()["path"]).tables[-1]
    rows = [[cell.text for cell in row.cells] for row in table.rows]
    assert rows[0] == ["Item", "Item", "Source", "Check", "Check"]
    assert rows[1] == ["No.", "Designation", "Source", "By", ""]
    assert rows[2][0] == "DL-001" and rows[2][3] == "Ann" and "\n" in rows[2][2]
    rotated = table.rows[0].cells[2]._tc.tcPr.find(qn("w:textDirection"))
    assert rotated is not None and rotated.get(qn("w:val")) == "btLr"


def test_api_items_are_headed_by_the_readable_names(tmp_path: Path) -> None:
    """DLG's headings: the name for a plain column, "Name (part)" for the parts of a combined one."""
    columns = [{"source": "ID", "width": 6}, {"source": "Name", "name": "Designation"},
               {"source": ["Supplier", "Category"], "name": "Origin"}, {"input": "Checked by"}]
    body = _client(tmp_path, {"columns": columns}).get("/api/items").json()
    titles = {c["name"]: c["title"] for c in body["columns"]}
    assert titles["ID"] == "" and titles["Name"] == "Designation" and titles["Checked by"] == ""
    assert titles["Supplier"] == "Origin (Supplier)" and titles["Category"] == "Origin (Category)"
    assert body["word_columns"][1] == "Name"  # the mapping stays the database's


def test_api_check_word_table_for_a_mode_layout(tmp_path: Path) -> None:
    """No Excel width for a layout made in DLG; widths as shares."""
    body = _client(tmp_path, LAYOUT).get("/api/layout").json()
    assert body["excel_width_cm"] is None and body["source"] == "mode 'Rig'"
    assert body["widths"] == [round(w / 52, 4) for w in (6, 20, 14, 8, 4)]


def test_api_editor_keeps_and_checks_the_layout(tmp_path: Path) -> None:
    """Saving through the editor keeps the layout; the input columns come from it; a bad layout is refused."""
    client = _client(tmp_path, LAYOUT)
    got = client.get("/api/modes/file", params={"name": "Rig"}).json()["mode"]
    assert got["layout"]["columns"][3]["input"] == "Checked by"
    assert client.put("/api/modes/file", json={"name": "Rig", "mode": got, "overwrite": True}).status_code == 200
    assert client.post("/api/modes/columns", json={"mode": got}).json()["input_columns"] == ["Checked by", "Serial number"]
    bad = {**got, "layout": {**LAYOUT, "header": LAYOUT["header"][:-1]}}
    r = client.put("/api/modes/file", json={"name": "Rig", "mode": bad, "overwrite": True})
    assert r.status_code == 400 and "layout: Value error" not in r.json()["detail"]
    assert "no header cell covers row 2, column 5" in r.json()["detail"]


def test_api_invalid_layout_in_the_file_falls_back(tmp_path: Path) -> None:
    """A broken layout makes the mode unusable: own settings plus a warning (as for any broken mode)."""
    body = _client(tmp_path, {**LAYOUT, "header": LAYOUT["header"][:-1]}).get("/api/items").json()
    assert body["mode"] == "" and "no header cell covers" in body["mode_warning"]
    assert body["layout"] == "layout_example.xlsx › Word layout"


# ---- step 3: the editor's preview ------------------------------------------------

def test_api_layout_preview(tmp_path: Path) -> None:
    """The edited (unsaved) layout as Word gets it, plus the database's columns for the pick lists."""
    client = _client(tmp_path, LAYOUT)
    r = client.post("/api/modes/layout-preview", json={"mode": {"layout": LAYOUT}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [c["label"] for c in body["layout"]["columns"]] == ["ID", "Name", "Supplier + Category", "Checked by", "(blank)"]
    assert body["layout"]["header_rows"] == 2 and body["layout"]["source"] == "the mode"
    assert body["id_column"] == "ID"
    names = [c["name"] for c in body["database_columns"]]
    assert names == ["ID", "Name", "Description", "Category", "Supplier", "Serial number"]  # not "Checked by": the layout adds it
    assert body["layout"]["word_width_cm"] > 20


def test_api_layout_preview_without_a_layout_shows_what_the_mode_uses(tmp_path: Path) -> None:
    """No layout of its own: the preview shows the layout sheet (or automatic table) the mode would use."""
    client = _client(tmp_path, LAYOUT)
    body = client.post("/api/modes/layout-preview",
                       json={"mode": {"table_layout_file": str(ROOT / "data" / "layout_example.xlsx")}}).json()
    assert body["layout"]["source"] == "layout_example.xlsx › Word layout"
    body = client.post("/api/modes/layout-preview", json={"mode": {"items_file": str(ROOT / "data" / "items.xlsx")}}).json()
    assert body["layout"]["source"] == ""  # items.xlsx has no layout sheet: automatic table


def test_api_layout_preview_reports_problems(tmp_path: Path) -> None:
    """An invalid layout or a mapping error: 400 with a readable reason; a missing column only warns."""
    client = _client(tmp_path, LAYOUT)
    r = client.post("/api/modes/layout-preview", json={"mode": {"layout": {"columns": [{"source": ["Name", ""]}]}}})
    assert r.status_code == 400 and "needs column names" in r.json()["detail"]
    r = client.post("/api/modes/layout-preview",
                    json={"mode": {"layout": {"columns": [{"source": "Name"}, {"source": "Name"}]}}})
    assert r.status_code == 400 and "column 1 and column 2 both map the column 'Name'" in r.json()["detail"]
    r = client.post("/api/modes/layout-preview", json={"mode": {"layout": {"columns": [{"source": "Colour"}]}}})
    assert r.status_code == 200 and "'Colour' (column 1) is not in the item database" in r.json()["layout"]["warnings"][0]
