"""Tests for combined columns: ``A + B`` in a mapping cell puts several database values into one Word cell."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from dlg.docread import read_document
from dlg.layout import LayoutError, apply_layout, columns_in_layout_order, combine_values, load_layout
from dlg.models import Column, Item, ItemTable
from dlg.review import DIFFERENT, OK, review_document
from dlg.sources.excel import ExcelItemSource

from test_layout import _client, make_workbook

def _table(*extra: Column) -> ItemTable:
    """ID, Name, Volt, Amp (+ extra columns); P-2 has no Amp."""
    return ItemTable(
        id_column="ID",
        columns=[Column(name=n) for n in ("ID", "Name", "Volt", "Amp")] + list(extra),
        items=[Item(id="P-1", values={"ID": "P-1", "Name": "Pump", "Volt": "230", "Amp": "5"}),
               Item(id="P-2", values={"ID": "P-2", "Name": "Fan", "Volt": "24", "Amp": ""})],
    )


def _apply(tmp_path: Path, mapping: list[str], table: ItemTable | None = None):
    """Apply a one-row layout (just the mapping row) to the table."""
    path = make_workbook(tmp_path / "db.xlsx", [mapping])
    return apply_layout(table or _table(), load_layout(path, "Word layout", required=False))


def test_combined_column_joins_values_one_per_line(tmp_path: Path) -> None:
    """The item gets the joined value under the column's key; empty values are skipped."""
    table, layout = _apply(tmp_path, ["ID", "Volt + Amp + Name"])
    [_, column] = layout.columns
    assert (column.name, column.parts, column.blank) == ("Volt + Amp + Name", ("Volt", "Amp", "Name"), False)
    assert layout.column_keys == ["ID", "Volt + Amp + Name"]
    assert table.items[0].values["Volt + Amp + Name"] == "230\n5\nPump"
    assert table.items[1].values["Volt + Amp + Name"] == "24\nFan"  # no empty line for the missing Amp
    assert "Volt + Amp + Name" not in table.column_names  # not a column of its own in the GUI
    assert layout.warnings == []


def test_combine_values() -> None:
    """Values are stripped; blank ones leave no empty line."""
    assert combine_values([" a ", "", "  ", "b\nc"]) == "a\nb\nc"
    assert combine_values(["", ""]) == ""


def test_parts_matched_loosely_and_key_uses_database_spelling(tmp_path: Path) -> None:
    """'volt  +  amp' finds Volt and Amp (with warnings); the key is written as the database spells it."""
    _, layout = _apply(tmp_path, ["ID", "volt  +  amp"])
    assert layout.column_keys == ["ID", "Volt + Amp"]
    assert len(layout.warnings) == 2 and "'volt'" in layout.warnings[0]


def test_exact_column_name_with_plus_wins(tmp_path: Path) -> None:
    """A database column really called 'Volt + Amp' is used as it is, not combined."""
    table = _table(Column(name="Volt + Amp"))
    table.items[0].values["Volt + Amp"] = "own value"
    table, layout = _apply(tmp_path, ["ID", "Volt + Amp"], table)
    assert layout.columns[1].parts == ()
    assert table.items[0].values["Volt + Amp"] == "own value"


def test_plus_without_spaces_is_a_name(tmp_path: Path) -> None:
    """'Volt+Amp' is not split (names such as 'C++ level' stay whole); the warning explains the spaces."""
    _, layout = _apply(tmp_path, ["ID", "Volt+Amp"])
    assert layout.column_keys == ["ID", None]
    assert "write spaces around the '+'" in layout.warnings[0]


def test_missing_part_gives_a_blank_column_with_warning(tmp_path: Path) -> None:
    """Like an unknown column name: blank in Word, and the warning names the missing part."""
    table, layout = _apply(tmp_path, ["ID", "Volt + Colour"])
    assert layout.column_keys == ["ID", None]
    assert "'Colour' not in the item database" in layout.warnings[0]
    assert "Volt + Colour" not in table.items[0].values


@pytest.mark.parametrize("mapping, fragment", [
    (["ID", "ID + Name"], "the ID column 'ID' cannot be combined"),
    (["ID", "Lot* + Name"], r"'Lot\*' cannot be combined"),
    (["ID", "Name + Volt*"], "cannot be an input column"),
    (["ID", "Name + Volt", "Volt*"], "combines the input column 'Volt'"),
    (["ID", "Name + name"], "'Name' is combined twice"),
    (["ID", "Name + Volt", "name + volt"], r"both map 'Name \+ Volt'"),
])
def test_combination_errors(tmp_path: Path, mapping: list[str], fragment: str) -> None:
    """Only plain database columns, each once; a combination is not mapped twice."""
    with pytest.raises(LayoutError, match=fragment):
        _apply(tmp_path, mapping)


def test_database_input_column_cannot_be_combined(tmp_path: Path) -> None:
    """An input column from the data sheet ('*' in its header) is refused too."""
    with pytest.raises(LayoutError, match="'Lot' is an input column"):
        _apply(tmp_path, ["ID", "Name + Lot"], _table(Column(name="Lot", user_input=True)))


def test_a_part_may_also_have_its_own_column(tmp_path: Path) -> None:
    """'Name' alone and in 'Name + Volt' are two different Word columns."""
    _, layout = _apply(tmp_path, ["ID", "Name", "Name + Volt"])
    assert layout.column_keys == ["ID", "Name", "Name + Volt"]


def test_gui_shows_the_parts_side_by_side(tmp_path: Path) -> None:
    """In the GUI's column order the parts take the combined column's place."""
    table, layout = _apply(tmp_path, ["Amp + Name", "ID"])
    assert [c.name for c in columns_in_layout_order(table.columns, layout, "ID")] == ["Amp", "Name", "ID", "Volt"]


def test_export_review_and_read_back(tmp_path: Path) -> None:
    """Word gets both values in one cell; reading back and reviewing use the joined text."""
    db = make_workbook(tmp_path / "db.xlsx", [["Item", "Rating"], ["ID", "Volt + Amp"]])
    client = _client(tmp_path, db)
    body = client.get("/api/items").json()
    assert body["word_columns"] == ["ID", "Volt + Amp"]
    assert [c["name"] for c in body["columns"]][:3] == ["ID", "Volt", "Amp"]
    r = client.post("/api/export", json={"selected_ids": ["P-1", "P-2"], "file_name": "x"})
    assert r.status_code == 200, r.text
    path = r.json()["path"]
    table_rows = [[cell.text for cell in row.cells] for row in Document(path).tables[-1].rows]
    assert table_rows[1:] == [["P-1", "230\n5"], ["P-2", "24\n1"]]

    source_table = ExcelItemSource(db).load()
    items, layout = apply_layout(source_table, load_layout(db, "Word layout", required=False))
    doc = read_document(path, items, layout)
    assert [c.key for c in doc.columns] == ["ID", "Volt + Amp"]
    assert doc.warnings == []
    review = review_document(doc, items)
    assert [r.status for r in review.rows] == [OK, OK]

    # A changed database value shows up as a difference in the combined cell.
    items.items[0].values["Volt + Amp"] = "400\n5"
    review = review_document(doc, items)
    assert review.rows[0].status == DIFFERENT
    assert review.rows[0].database == {"Volt + Amp": "400\n5"}
