"""Tests for the DLG information stored in exported documents (custom properties, table caption)."""

from __future__ import annotations

import zipfile
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config
from dlg.docgen import generate_declared_list
from dlg.docmeta import TABLE_CAPTION, DocumentInfo, is_dlg_table, read_info, write_info
from dlg.layout import HeaderCell, LayoutColumn, TableLayout
from dlg.models import Item

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
ITEMS = [Item(id="P-1", values={"ID": "P-1", "Name": "Pump"})]
WHEN = datetime(2026, 11, 29, 13, 5, 0, tzinfo=timezone.utc)


def _custom_xml(path: Path) -> str:
    """Raw text of docProps/custom.xml in a .docx file."""
    with zipfile.ZipFile(path) as z:
        return z.read("docProps/custom.xml").decode("utf-8")


def test_export_records_info_and_caption(tmp_path: Path) -> None:
    """A saved export carries the info as custom properties and a captioned table."""
    out = generate_declared_list(
        TEMPLATE, ["ID", "Name"], ITEMS, tmp_path / "a.docx", "Rig 7",
        info=DocumentInfo(version="0.7.0", session_name="Proj A", configuration_name="Rig 7",
                          database="items.xlsx", id_column="ID", exported=WHEN))
    doc = Document(str(out))
    assert is_dlg_table(doc.tables[0])
    info = read_info(doc)
    assert info == DocumentInfo(version="0.7.0", session_name="Proj A", configuration_name="Rig 7",
                                database="items.xlsx", id_column="ID", layout="", columns=["ID", "Name"],
                                exported=WHEN)
    with zipfile.ZipFile(out) as z:
        assert "/docProps/custom.xml" in z.read("[Content_Types].xml").decode()
        assert "custom-properties" in z.read("_rels/.rels").decode()


def test_blank_layout_columns_recorded_as_null(tmp_path: Path) -> None:
    """Blank layout columns are stored as null, so the reader can skip them."""
    layout = TableLayout(columns=[LayoutColumn("ID"), LayoutColumn("", blank=True), LayoutColumn("Name, long")],
                         header_rows=1, cells=[HeaderCell(0, i, t) for i, t in enumerate(["ID", "", "Name"])],
                         widths=[1, 1, 1], source="l.xlsx › Word layout")
    out = generate_declared_list(TEMPLATE, [], [Item(id="P-1", values={"ID": "P-1", "Name, long": "x"})],
                                 tmp_path / "a.docx", layout=layout, info=DocumentInfo(layout=layout.source))
    info = read_info(Document(str(out)))
    assert info.columns == ["ID", None, "Name, long"]
    assert info.layout == "l.xlsx › Word layout"


def test_no_info_without_argument(tmp_path: Path) -> None:
    """Without info nothing is recorded, but the table is still captioned."""
    out = generate_declared_list(TEMPLATE, ["ID"], ITEMS, tmp_path / "a.docx")
    doc = Document(str(out))
    assert read_info(doc) is None
    assert is_dlg_table(doc.tables[0])


def test_template_properties_kept_and_old_dlg_values_replaced(tmp_path: Path) -> None:
    """The template's own custom properties survive; DLG values from an earlier export are replaced."""
    template = tmp_path / "t.docx"
    doc = Document(str(TEMPLATE))
    write_info(doc, DocumentInfo(version="old", session_name="Old"))
    # A property the user added to the template, not DLG's.
    part = doc.part.package.part_related_by(
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties")
    part._blob = part.blob.replace(
        b"</Properties>",
        b'<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="99" name="Department">'
        b"<vt:lpwstr>QA</vt:lpwstr></property></Properties>")
    doc.save(str(template))

    out = generate_declared_list(template, ["ID"], ITEMS, tmp_path / "a.docx",
                                 info=DocumentInfo(version="0.7.0", session_name="New"))
    xml = _custom_xml(out)
    assert 'name="Department"' in xml and "QA" in xml
    assert xml.count('name="DLG.session_name"') == 1 and "Old" not in xml
    pids = [int(p.split('"')[0]) for p in xml.split('pid="')[1:]]
    assert pids == list(range(2, 2 + len(pids)))  # unique, starting at 2
    assert read_info(Document(str(out))).session_name == "New"


def test_unreadable_columns_are_ignored(tmp_path: Path) -> None:
    """A damaged columns value (e.g. hand-edited) leaves columns None, the rest is read."""
    doc = Document(str(TEMPLATE))
    write_info(doc, DocumentInfo(version="0.7.0", columns=["ID"]))
    part = doc.part.package.part_related_by(
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties")
    part._blob = part.blob.replace(b'["ID"]', b'["ID", "Na')
    info = read_info(doc)
    assert info.version == "0.7.0" and info.columns is None


def test_export_endpoint_records_session_and_configuration(tmp_path: Path) -> None:
    """POST /api/export stores session, configuration, database, ID column and version."""
    cfg = Config(items_file=ROOT / "data" / "items.xlsx", template_file=TEMPLATE, sessions_dir=tmp_path / "s",
                 output_dir=tmp_path / "out", max_database_age_days=0)
    client = TestClient(create_app(cfg))
    r = client.post("/api/export", json={"selected_ids": ["DL-001"], "file_name": "x",
                                         "configuration_name": " Rig 7 ", "session_name": "Proj A"})
    assert r.status_code == 200, r.text
    doc = Document(r.json()["path"])
    info = read_info(doc)
    assert (info.session_name, info.configuration_name, info.database, info.id_column) == (
        "Proj A", "Rig 7", "items.xlsx", "ID")
    assert info.version == client.get("/api/info").json()["version"]
    assert info.columns[0] == "ID" and info.exported is not None
    assert doc.tables[0]._tbl.tblPr.xpath("w:tblCaption/@w:val") == [TABLE_CAPTION]
