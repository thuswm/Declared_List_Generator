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
