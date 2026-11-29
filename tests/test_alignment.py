"""Tests for header alignment: read from the Excel cell format, written as Word alignment."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx.oxml.ns import qn
from openpyxl import Workbook
from openpyxl.styles import Alignment

from dlg.docgen import build_document, word_alignment
from dlg.layout import HeaderCell, load_layout
from dlg.models import Item

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
ITEMS = [Item(id="P-1", values={"ID": "P-1", "Name": "Pump", "Volt": "230"})]


def make_layout(path: Path, rows, alignments: dict[str, Alignment], merges=()) -> Path:
    """Write a workbook whose first sheet is the layout, with aligned cells."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Word layout"
    for row in rows:
        ws.append(row)
    for rng in merges:
        ws.merge_cells(rng)
    for ref, alignment in alignments.items():
        ws[ref].alignment = alignment
    wb.save(path)
    return path


def _word_alignment(doc, row: int) -> list[tuple[str | None, str | None]]:
    """Paragraph ``jc`` and cell ``vAlign`` of each cell in a table row."""
    out = []
    for tc in doc.tables[0].rows[row]._tr.tc_lst:
        jc = tc.find(f"{qn('w:p')}/{qn('w:pPr')}/{qn('w:jc')}")
        v_align = tc.tcPr.find(qn("w:vAlign"))
        out.append((None if jc is None else jc.get(qn("w:val")),
                    None if v_align is None else v_align.get(qn("w:val"))))
    return out


def test_alignment_read_from_excel(tmp_path: Path) -> None:
    """Horizontal and vertical alignment come from the cell; General/default = left/bottom."""
    path = make_layout(tmp_path / "l.xlsx", [["Plain", "Centred", "Right"], ["ID", "Name", "Volt"]],
                       {"B1": Alignment(horizontal="center", vertical="center"),
                        "C1": Alignment(horizontal="right", vertical="top")})
    layout = load_layout(path, "Word layout", required=True)
    assert [(c.align, c.valign) for c in layout.cells] == [
        ("left", "bottom"), ("center", "center"), ("right", "top")]


def test_merged_cell_uses_top_left_alignment(tmp_path: Path) -> None:
    """A merge without Merge & Center stays left-aligned, as Excel shows it (centred before 0.6.0)."""
    path = make_layout(tmp_path / "l.xlsx",
                       [["Centred group", None, "Left group", None], ["ID", "Name", "Volt", "Note"]],
                       {"A1": Alignment(horizontal="center", vertical="center")},
                       merges=("A1:B1", "C1:D1"))
    layout = load_layout(path, "Word layout", required=True)
    assert [(c.text, c.align) for c in layout.cells] == [("Centred group", "center"), ("Left group", "left")]


@pytest.mark.parametrize("excel, expected", [
    ("general", "left"), ("fill", "left"), ("centerContinuous", "center"),
    ("justify", "justify"), ("distributed", "justify"),
])
def test_other_excel_horizontal_values(tmp_path: Path, excel: str, expected: str) -> None:
    """Excel's rarer horizontal settings map to the nearest Word alignment."""
    path = make_layout(tmp_path / "l.xlsx", [["Head"], ["ID"]], {"A1": Alignment(horizontal=excel)})
    assert load_layout(path, "Word layout", required=True).cells[0].align == expected


def test_mapping_names_as_header_use_their_alignment(tmp_path: Path) -> None:
    """Without header rows, the mapping cells' own alignment applies."""
    path = make_layout(tmp_path / "l.xlsx", [["ID", "Name"]], {"B1": Alignment(horizontal="right")})
    layout = load_layout(path, "Word layout", required=True)
    assert [c.align for c in layout.cells] == ["left", "right"]


def test_word_header_aligned_as_in_excel(tmp_path: Path) -> None:
    """Word gets the paragraph and cell alignment of each header cell; body cells keep theirs."""
    path = make_layout(tmp_path / "l.xlsx", [["Plain", "Centred", "Right"], ["ID", "Name", "Volt"]],
                       {"B1": Alignment(horizontal="center", vertical="center"),
                        "C1": Alignment(horizontal="right", vertical="top")})
    layout = load_layout(path, "Word layout", required=True)
    doc = build_document(TEMPLATE, [], ITEMS, layout=layout)
    assert _word_alignment(doc, 0) == [("left", "bottom"), ("center", "center"), ("right", "top")]
    assert _word_alignment(doc, 1) == [(None, None)] * 3


def test_automatic_table_header_unchanged() -> None:
    """Without a layout the header stays left-aligned and vertically centred."""
    doc = build_document(TEMPLATE, ["ID", "Name"], ITEMS)
    assert _word_alignment(doc, 0) == [("left", "center")] * 2


@pytest.mark.parametrize("rotation, align, valign, expected", [
    # Turned down (tbRl): starts at the top, lines stack from the right.
    ("down", "center", "center", ("center", "center")),
    ("down", "left", "top", ("left", "bottom")),
    ("down", "right", "bottom", ("right", "top")),
    # Turned up (btLr): starts at the bottom, lines stack from the left.
    ("up", "left", "bottom", ("left", "top")),
    ("up", "right", "top", ("right", "bottom")),
    ("up", "justify", "center", ("center", "center")),
])
def test_rotated_text_swaps_alignments(rotation: str, align: str, valign: str, expected: tuple[str, str]) -> None:
    """For rotated text Excel's vertical alignment drives the paragraph and vice versa."""
    spec = HeaderCell(0, 0, "Text", rotation=rotation, align=align, valign=valign)
    assert word_alignment(spec) == expected


def test_layout_endpoint_reports_alignment(tmp_path: Path) -> None:
    """GET /api/layout passes the alignment on to the Check Word table dialog."""
    from fastapi.testclient import TestClient

    from dlg.app import create_app
    from dlg.config import Config

    layout = make_layout(tmp_path / "l.xlsx", [["No.", "Designation"], ["ID", "Name"]],
                         {"B1": Alignment(horizontal="center", vertical="top")})
    cfg = Config(items_file=ROOT / "data" / "items.xlsx", template_file=TEMPLATE, sessions_dir=tmp_path / "s",
                 output_dir=tmp_path, table_layout_file=layout)
    cells = TestClient(create_app(cfg)).get("/api/layout").json()["cells"]
    assert [(c["align"], c["valign"]) for c in cells] == [("left", "bottom"), ("center", "top")]


def _layout_response(tmp_path: Path, layout: Path, font_size: float, template: Path = TEMPLATE) -> dict:
    """GET /api/layout for a layout file and table font size."""
    from fastapi.testclient import TestClient

    from dlg.app import create_app
    from dlg.config import Config

    cfg = Config(items_file=ROOT / "data" / "items.xlsx", template_file=template, sessions_dir=tmp_path / "s",
                 output_dir=tmp_path, table_layout_file=layout, table_font_size=font_size)
    return TestClient(create_app(cfg)).get("/api/layout").json()


def test_header_font_size_is_the_most_common(tmp_path: Path) -> None:
    """One odd-sized cell does not decide the layout's header font size."""
    from openpyxl.styles import Font

    path = tmp_path / "l.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Word layout"
    ws.append(["No.", "Designation", "Note"])
    ws.append(["ID", "Name", "Volt"])
    for ref, size in (("A1", 8), ("B1", 8), ("C1", 14)):
        ws[ref].font = Font(sz=size)
    wb.save(path)
    assert load_layout(path, "Word layout", required=True).header_font_size == 8.0


def test_layout_endpoint_reports_sizes_and_font_hint(tmp_path: Path) -> None:
    """Widths in cm and font sizes are reported; differing font sizes add a hint."""
    layout = make_layout(tmp_path / "l.xlsx", [["No.", "Designation"], ["ID", "Name"]], {})
    body = _layout_response(tmp_path, layout, font_size=8)
    # Two default-width columns (8.43 units of 7 px at 96 dpi).
    assert body["excel_width_cm"] == round(2 * 8.43 * 7 / 96 * 2.54, 1)
    assert body["word_width_cm"] > 20  # landscape A4 section minus margins
    assert (body["excel_font_size"], body["word_font_size"]) == (11.0, 8.0)
    [hint] = body["warnings"]
    assert "11 pt" in hint and "8 pt" in hint


def test_no_font_hint_when_sizes_match(tmp_path: Path) -> None:
    """Same font size in Excel and Word: no hint."""
    layout = make_layout(tmp_path / "l.xlsx", [["No.", "Designation"], ["ID", "Name"]], {})
    assert _layout_response(tmp_path, layout, font_size=11)["warnings"] == []


def test_unreadable_template_leaves_word_size_unknown(tmp_path: Path) -> None:
    """The dialog still works when the template is missing; Word width/font are None."""
    layout = make_layout(tmp_path / "l.xlsx", [["No.", "Designation"], ["ID", "Name"]], {})
    body = _layout_response(tmp_path, layout, font_size=8, template=tmp_path / "missing.docx")
    assert body["word_width_cm"] is None and body["word_font_size"] is None
    assert body["warnings"] == []
