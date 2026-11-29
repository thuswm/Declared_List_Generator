"""Tests for ``POST /api/document/open``: a declared list document read back into a selection."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from dlg.app import create_app
from dlg.config import Config

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ("127.0.0.1", 50000)


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    """A local client on the example database and layout, writing TBD into empty input cells."""
    cfg = Config(items_file=ROOT / "data" / "items.xlsx",
                 template_file=ROOT / "templates" / "declared_list_template.docx",
                 sessions_dir=tmp_path / "s", output_dir=tmp_path / "out",
                 table_layout_file=ROOT / "data" / "layout_example.xlsx",
                 mark_empty_inputs=True, empty_input_text="TBD", max_database_age_days=0)
    return TestClient(create_app(cfg), client=LOCAL)


def _export(client: TestClient, **body) -> str:
    """Export via the API and return the document path."""
    r = client.post("/api/export", json={"file_name": "dl", **body})
    assert r.status_code == 200, r.text
    return r.json()["path"]


def test_open_restores_selection_values_and_names(client: TestClient) -> None:
    """IDs, typed values, configuration and session name come back; TBD cells count as empty."""
    path = _export(client, selected_ids=["DL-003", "DL-001"], configuration_name="Rig 7", session_name="Proj A",
                   user_values={"DL-001": {"Serial number": "SN-1", "Checked by": "Ann"}})
    body = client.post("/api/document/open", json={"path": path}).json()
    assert body["selected_ids"] == ["DL-001", "DL-003"]  # document (= database) order
    assert body["unknown_ids"] == []
    # DL-003's input cells were written as TBD: not values typed by the user.
    assert body["user_values"] == {"DL-001": {"Serial number": "SN-1", "Checked by": "Ann"}}
    assert (body["configuration_name"], body["session_name"]) == ("Rig 7", "Proj A")
    assert body["file_name"] == "dl.docx" and body["version"] and body["exported"]
    assert body["warnings"] == []


def test_unknown_ids_reported(client: TestClient) -> None:
    """IDs the database no longer has are listed, not selected."""
    path = _export(client, selected_ids=["DL-001", "DL-002"])
    doc = Document(path)
    doc.tables[0].rows[-1].cells[0].text = "GONE-9"
    doc.save(path)
    body = client.post("/api/document/open", json={"path": path}).json()
    assert body["selected_ids"] == ["DL-001"]
    assert body["unknown_ids"] == ["GONE-9"]


def test_old_document_has_no_names(client: TestClient, tmp_path: Path) -> None:
    """A document without DLG properties still opens; names and version are empty."""
    from dlg.docgen import generate_declared_list
    from dlg.models import Item

    path = generate_declared_list(ROOT / "templates" / "declared_list_template.docx", ["ID", "Name"],
                                  [Item(id="DL-002", values={"ID": "DL-002", "Name": "x"})], tmp_path / "old.docx")
    body = client.post("/api/document/open", json={"path": str(path)}).json()
    assert body["selected_ids"] == ["DL-002"]
    assert (body["version"], body["configuration_name"], body["exported"]) == ("", "", "")


@pytest.mark.parametrize("path, status, fragment", [
    ("relative.docx", 400, "full path"),
    ("{tmp}/missing.docx", 400, "not found"),
    ("{template}", 400, "no declared list table"),
])
def test_errors(client: TestClient, tmp_path: Path, path: str, status: int, fragment: str) -> None:
    """Relative, missing and table-less files give a clear 400."""
    path = path.format(tmp=tmp_path, template=ROOT / "templates" / "declared_list_template.docx")
    r = client.post("/api/document/open", json={"path": path})
    assert r.status_code == status and fragment in r.json()["detail"]


def test_local_only(client: TestClient) -> None:
    """The endpoint reads local files, so other computers are refused."""
    remote = TestClient(client.app, client=("192.168.1.20", 50000))
    assert remote.post("/api/document/open", json={"path": "/x.docx"}).status_code == 403
