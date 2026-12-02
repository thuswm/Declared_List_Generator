"""Tests for the API's documents-open-in-Word endpoints, against a fake Word."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config
from dlg.flatopc import docx_to_flat
from dlg.wordsource import WordUnavailableError

from fakeword import FakeDocument, FakeWord

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ("127.0.0.1", 50000)
LOCATION = "https://dms.example/sites/rig/Rig 7.docx"


def _config(tmp_path: Path) -> Config:
    """The example database and layout, writing into tmp_path."""
    return Config(items_file=ROOT / "data" / "items.xlsx",
                  template_file=ROOT / "templates" / "declared_list_template.docx",
                  sessions_dir=tmp_path / "s", output_dir=tmp_path / "out",
                  table_layout_file=ROOT / "data" / "layout_example.xlsx", max_database_age_days=0)


@pytest.fixture()
def setup(tmp_path: Path) -> tuple[TestClient, FakeWord, FakeDocument]:
    """A local client whose "Word" has a DLG export of DL-001 and DL-002 open."""
    plain = TestClient(create_app(_config(tmp_path)), client=LOCAL)
    r = plain.post("/api/export", json={"file_name": "seed", "configuration_name": "Rig 7",
                                        "selected_ids": ["DL-001", "DL-002"],
                                        "user_values": {"DL-001": {"Serial number": "SN-1"}}})
    assert r.status_code == 200, r.text
    seed = Path(r.json()["path"])
    fake = FakeDocument(docx_to_flat(seed.read_bytes()), LOCATION)
    seed.unlink()
    word = FakeWord(fake)
    client = TestClient(create_app(_config(tmp_path), word_connect=lambda: word), client=LOCAL)
    return client, word, fake


def _body_ids(fake: FakeDocument) -> list[str]:
    """IDs in the fake document's DLG table (rows after the header rows)."""
    import docx.table  # noqa: PLC0415
    from docx.oxml.ns import qn  # noqa: PLC0415

    table = docx.table.Table(fake.Tables.Item(1).tbl, Document())
    return [r.cells[0].text for r in table.rows if r._tr.trPr is None or r._tr.trPr.find(qn("w:tblHeader")) is None]


def test_info_and_list(setup: tuple[TestClient, FakeWord, FakeDocument]) -> None:
    """The GUI learns that Word can be used and gets the open documents."""
    client, _, _ = setup
    assert client.get("/api/info").json()["word"] is True
    r = client.get("/api/word/documents")
    assert r.status_code == 200
    assert r.json() == {"documents": [{"name": "Rig 7.docx", "location": LOCATION, "read_only": False}]}


def test_list_is_local_only(tmp_path: Path) -> None:
    """Another computer must not see which documents are open here."""
    client = TestClient(create_app(_config(tmp_path), word_connect=FakeWord), client=("10.0.0.9", 50000))
    assert client.get("/api/word/documents").status_code == 403


def test_without_word_support(tmp_path: Path) -> None:
    """No pywin32 (Linux): no Word button, and the Word endpoints answer 404."""
    client = TestClient(create_app(_config(tmp_path)), client=LOCAL)
    assert client.get("/api/info").json()["word"] is False
    assert client.get("/api/word/documents").status_code == 404
    assert client.post("/api/document/open", json={"path": LOCATION, "word": True}).status_code == 404


def test_word_not_running(tmp_path: Path) -> None:
    """503 with the reason, so the GUI can say "start Word"."""
    def connect() -> FakeWord:
        raise WordUnavailableError("Word is not running.")

    client = TestClient(create_app(_config(tmp_path), word_connect=connect), client=LOCAL)
    r = client.get("/api/word/documents")
    assert r.status_code == 503 and "not running" in r.json()["detail"]


def test_open_from_word(setup: tuple[TestClient, FakeWord, FakeDocument]) -> None:
    """Selection, typed values and names come back as for a file; the path is Word's location."""
    client, _, _ = setup
    r = client.post("/api/document/open", json={"path": LOCATION, "word": True})
    assert r.status_code == 200, r.text
    doc = r.json()
    assert (doc["path"], doc["file_name"], doc["word"]) == (LOCATION, "Rig 7.docx", True)
    assert doc["selected_ids"] == ["DL-001", "DL-002"]
    assert doc["user_values"] == {"DL-001": {"Serial number": "SN-1"}}
    assert doc["configuration_name"] == "Rig 7"


def test_review_in_word(setup: tuple[TestClient, FakeWord, FakeDocument]) -> None:
    """Review reads the document from Word."""
    client, _, _ = setup
    r = client.post("/api/review", json={"path": LOCATION, "word": True})
    assert r.status_code == 200, r.text
    assert r.json()["path"] == LOCATION and r.json()["counts"]["ok"] == 2


def test_closed_in_word_meanwhile(setup: tuple[TestClient, FakeWord, FakeDocument]) -> None:
    """A clear message instead of a crash."""
    client, word, _ = setup
    word.Documents.docs.clear()
    r = client.post("/api/document/open", json={"path": LOCATION, "word": True})
    assert r.status_code == 400 and "no longer open in Word" in r.json()["detail"]


def test_update_in_word(setup: tuple[TestClient, FakeWord, FakeDocument], tmp_path: Path) -> None:
    """The table changes in Word as one Undo step; no file and no backup are written."""
    client, word, fake = setup
    r = client.post("/api/export", json={"selected_ids": ["DL-003"], "configuration_name": "Rig 7",
                                         "document_path": LOCATION, "document_in_word": True, "in_place": True})
    assert r.status_code == 200, r.text
    result = r.json()
    assert (result["path"], result["file_name"], result["in_word"], result["backup"]) == (
        LOCATION, "Rig 7.docx", True, "")
    assert _body_ids(fake) == ["DL-003"]
    assert word.UndoRecord.calls[-1] == "end"
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())
    # Opening "it" via /api/open is not offered: Word already shows it.
    assert client.post("/api/open", json={"path": LOCATION}).status_code == 400


def test_save_word_document_as_new_file(setup: tuple[TestClient, FakeWord, FakeDocument], tmp_path: Path) -> None:
    """Save as new file: a copy with the update in the output folder; Word's document stays."""
    client, _, fake = setup
    r = client.post("/api/export", json={"selected_ids": ["DL-003"], "file_name": "copy",
                                         "document_path": LOCATION, "document_in_word": True})
    assert r.status_code == 200, r.text
    assert r.json()["in_word"] is False
    assert Path(r.json()["path"]) == tmp_path / "out" / "copy.docx"
    assert _body_ids(fake) == ["DL-001", "DL-002"] and fake.inserted == []


def test_read_only_document_gives_423(setup: tuple[TestClient, FakeWord, FakeDocument]) -> None:
    """Not checked out: the GUI shows the message, nothing changes."""
    client, _, fake = setup
    fake.ReadOnly = True
    r = client.post("/api/export", json={"selected_ids": ["DL-003"], "document_path": LOCATION,
                                         "document_in_word": True, "in_place": True})
    assert r.status_code == 423 and "read-only in Word" in r.json()["detail"]
    assert fake.inserted == []
