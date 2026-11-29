"""Tests for updating an opened declared list document (in place, or saved as a new file)."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config
from dlg.docmeta import read_info

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ("127.0.0.1", 50000)


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    """A local client on the example database and layout."""
    cfg = Config(items_file=ROOT / "data" / "items.xlsx",
                 template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "s", output_dir=tmp_path / "out",
                 table_layout_file=ROOT / "data" / "layout_example.xlsx", max_database_age_days=0)
    return TestClient(create_app(cfg), client=LOCAL)


def _export(client: TestClient, **body) -> dict:
    """POST /api/export and return the JSON (asserting success)."""
    r = client.post("/api/export", json={"file_name": "dl", "configuration_name": "Rig 7", **body})
    assert r.status_code == 200, r.text
    return r.json()


def _ids(path: str | Path) -> list[str]:
    """IDs in DLG's table (header rows skipped)."""
    table = next(t for t in Document(str(path)).tables if t._tbl.tblPr.find(qn("w:tblCaption")) is not None)
    body_rows = [r for r in table.rows if r._tr.trPr is None or r._tr.trPr.find(qn("w:tblHeader")) is None]
    return [r.cells[0].text for r in body_rows]


def _edit_in_word(path: str) -> None:
    """Simulate the user's own work on the document: a paragraph after the table and a second table."""
    doc = Document(path)
    doc.add_paragraph("Reviewed by the user.")
    other = doc.add_table(rows=1, cols=1)
    other.cell(0, 0).text = "Revision table"
    doc.save(path)


def test_update_in_place_keeps_the_rest(client: TestClient, tmp_path: Path) -> None:
    """Only DLG's table changes; the user's text and tables stay, in order; a backup is made first."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    _edit_in_word(path)
    before = Path(path).read_bytes()
    texts_before = [p.text for p in Document(path).paragraphs]

    result = _export(client, selected_ids=["DL-002", "DL-003"], document_path=path, in_place=True)
    assert result["path"] == path and result["count"] == 2
    assert _ids(path) == ["DL-002", "DL-003"]
    doc = Document(path)
    assert [p.text for p in doc.paragraphs] == texts_before  # placeholder already gone; text untouched
    assert any(t.cell(0, 0).text == "Revision table" for t in doc.tables)
    assert len(doc.tables) == 2
    backup = Path(result["backup"])
    assert backup.parent == tmp_path / "out" / "backups" and backup.read_bytes() == before
    assert backup.name.startswith("dl ") and ":" not in backup.name
    assert read_info(doc).columns[0] == "ID"
    assert result["notes"] == []


def test_table_stays_where_it_was(client: TestClient) -> None:
    """The new table takes the old one's place among the body elements and keeps its width."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    _edit_in_word(path)

    def position_and_width(p: str) -> tuple[int, str]:
        body = list(Document(p).element.body)
        index = next(i for i, el in enumerate(body) if el.find(f"{qn('w:tblPr')}/{qn('w:tblCaption')}") is not None)
        return index, body[index].find(f"{qn('w:tblPr')}/{qn('w:tblW')}").get(qn("w:w"))

    old = position_and_width(path)
    _export(client, selected_ids=["DL-004"], document_path=path, in_place=True)
    assert position_and_width(path) == old


def test_save_as_new_file_leaves_the_document(client: TestClient, tmp_path: Path) -> None:
    """Save as new: the opened document is unchanged, no backup, the copy keeps the user's text."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    _edit_in_word(path)
    before = Path(path).read_bytes()
    result = _export(client, selected_ids=["DL-005"], document_path=path, in_place=False, file_name="dl v2")
    assert Path(path).read_bytes() == before
    assert result["backup"] == "" and result["path"] == str(tmp_path / "out" / "dl v2.docx")
    assert _ids(result["path"]) == ["DL-005"]
    assert "Reviewed by the user." in [p.text for p in Document(result["path"]).paragraphs]


def test_save_as_new_asks_before_replacing(client: TestClient) -> None:
    """Saving as new over an existing output file gives 409, as a normal export does."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    _export(client, selected_ids=["DL-001"], file_name="taken")
    r = client.post("/api/export", json={"selected_ids": ["DL-002"], "file_name": "taken",
                                         "document_path": path, "in_place": False})
    assert r.status_code == 409


def test_changed_configuration_name_gives_a_note(client: TestClient) -> None:
    """The body text is not changed, so a new configuration name is pointed out."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    result = _export(client, selected_ids=["DL-001"], document_path=path, in_place=True,
                     configuration_name="Rig 8")
    [note] = result["notes"]
    assert "'Rig 7'" in note
    assert read_info(Document(path)).configuration_name == "Rig 8"


def test_document_without_table_is_an_error(client: TestClient, tmp_path: Path) -> None:
    """A document whose DLG table was deleted cannot be updated; the file is left alone."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    doc = Document(path)
    for table in doc.tables:
        table._tbl.getparent().remove(table._tbl)
    doc.save(path)
    before = Path(path).read_bytes()
    r = client.post("/api/export", json={"selected_ids": ["DL-001"], "document_path": path, "in_place": True})
    assert r.status_code == 500 and "no declared list table" in r.json()["detail"]
    assert Path(path).read_bytes() == before
    assert not (tmp_path / "out" / "backups").exists()


def test_document_path_is_local_only(client: TestClient) -> None:
    """Updating names a local file, so other computers are refused."""
    path = _export(client, selected_ids=["DL-001"])["path"]
    remote = TestClient(client.app, client=("192.168.1.20", 50000))
    r = remote.post("/api/export", json={"selected_ids": ["DL-001"], "document_path": path, "in_place": True})
    assert r.status_code == 403


def test_open_by_path_only_for_documents_of_this_run(tmp_path: Path) -> None:
    """Open document/folder accepts the full path of a document opened or written by this run, not any file."""
    calls: list[tuple[Path, bool]] = []
    cfg = Config(items_file=ROOT / "data" / "items.xlsx",
                 template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "s", output_dir=tmp_path / "out", max_database_age_days=0)
    client = TestClient(create_app(cfg, opener=lambda path, folder: calls.append((path, folder))), client=LOCAL)
    # A document outside the output folder, opened and then updated in place.
    elsewhere = tmp_path / "projects" / "dl.docx"
    elsewhere.parent.mkdir()
    Path(_export(client, selected_ids=["DL-001"])["path"]).replace(elsewhere)
    stranger = tmp_path / "other.docx"
    stranger.write_bytes(elsewhere.read_bytes())

    assert client.post("/api/open", json={"path": str(elsewhere)}).status_code == 400  # not known yet
    assert client.post("/api/document/open", json={"path": str(elsewhere)}).status_code == 200
    _export(client, selected_ids=["DL-002"], document_path=str(elsewhere), in_place=True)
    assert client.post("/api/open", json={"path": str(elsewhere), "folder": True}).status_code == 204
    assert calls == [(elsewhere, True)]
    assert client.post("/api/open", json={"path": str(stranger)}).status_code == 400
    assert client.post("/api/open", json={"path": "relative.docx"}).status_code == 400
