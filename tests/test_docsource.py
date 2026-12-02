"""Tests for document sources: the file backend and a stand-in for other backends (e.g. Word)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from docx import Document
from docx.document import Document as DocumentType

from dlg.docgen import DocgenError, generate_declared_list, replace_items_table
from dlg.docmeta import DocumentInfo, read_info
from dlg.docread import DocReadError, read_document
from dlg.docsource import DocumentSource, FileSource
from dlg.models import Column, Item, ItemTable
from dlg.review import DIFFERENT, review_document

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
TABLE = ItemTable(
    id_column="ID",
    columns=[Column(name="ID"), Column(name="Name")],
    items=[Item(id=i, values={"ID": i, "Name": f"Part {i}"}) for i in ("A", "B", "C")],
)


class MemorySource:
    """A document held in memory, like a document open in Word: no file is involved."""

    kind = "memory"

    def __init__(self, data: bytes, name: str = "In memory.docx") -> None:
        self.data = data
        self.name = name
        self.location = f"memory://{name}"
        self.writes = 0

    def open(self) -> DocumentType:
        return Document(io.BytesIO(self.data))

    def write(self, doc: DocumentType) -> str:
        buffer = io.BytesIO()
        doc.save(buffer)
        self.data = buffer.getvalue()
        self.writes += 1
        return ""


def _exported(tmp_path: Path, ids: list[str]) -> Path:
    """A DLG export of some items of TABLE."""
    items = [i for i in TABLE.items if i.id in ids]
    return generate_declared_list(TEMPLATE, TABLE.column_names, items, tmp_path / "dl.docx",
                                  info=DocumentInfo(version="0.8.0", configuration_name="Rig 7"))


def test_sources_satisfy_the_protocol(tmp_path: Path) -> None:
    """Both the file backend and the stand-in are document sources."""
    assert isinstance(FileSource(tmp_path / "x.docx"), DocumentSource)
    assert isinstance(MemorySource(b""), DocumentSource)


def test_read_update_and_review_without_a_file(tmp_path: Path) -> None:
    """Reading, replacing the table and reviewing work on any source, not only files."""
    source = MemorySource(_exported(tmp_path, ["A"]).read_bytes())
    doc = read_document(source, TABLE, None)
    assert doc.ids == ["A"] and doc.name == "In memory.docx" and doc.location == "memory://In memory.docx"

    opened = source.open()
    previous = replace_items_table(opened, TABLE, TABLE.items[1:], info=DocumentInfo(version="0.8.0"),
                                   name=source.name)
    assert previous.configuration_name == "Rig 7"
    source.write(opened)
    assert source.writes == 1
    assert read_document(source, TABLE, None).ids == ["B", "C"]

    changed = TABLE.model_copy(deep=True)
    changed.items[2].values["Name"] = "Part C v2"
    review = review_document(read_document(source, changed, None), changed)
    assert [r.status for r in review.rows] == ["ok", DIFFERENT]


def test_replace_needs_a_table(tmp_path: Path) -> None:
    """A document without DLG's table cannot be updated: a read error, nothing changed."""
    source = MemorySource(TEMPLATE.read_bytes(), name="template.docx")
    with pytest.raises(DocReadError, match="template.docx has no declared list table"):
        replace_items_table(source.open(), TABLE, TABLE.items, name=source.name)


def test_file_source_write_makes_a_backup_first(tmp_path: Path) -> None:
    """The file backend copies the previous version before replacing the file."""
    path = _exported(tmp_path, ["A"])
    before = path.read_bytes()
    source = FileSource(path, backup_dir=tmp_path / "backups")
    doc = source.open()
    replace_items_table(doc, TABLE, TABLE.items, name=source.name)
    backup = Path(source.write(doc))
    assert backup.read_bytes() == before
    assert read_document(path, TABLE, None).ids == ["A", "B", "C"]
    assert read_info(Document(str(path))).configuration_name == "Rig 7"  # no new info passed: kept


def test_file_source_failed_backup_leaves_the_file(tmp_path: Path) -> None:
    """If the backup cannot be made, the document is not replaced."""
    path = _exported(tmp_path, ["A"])
    before = path.read_bytes()
    blocker = tmp_path / "backups"
    blocker.write_text("a file where the folder should be")
    source = FileSource(path, backup_dir=blocker)
    doc = source.open()
    replace_items_table(doc, TABLE, TABLE.items, name=source.name)
    with pytest.raises(DocgenError, match="backup"):
        source.write(doc)
    assert path.read_bytes() == before


def test_file_source_without_backup_folder(tmp_path: Path) -> None:
    """Without a backup folder the file is just replaced."""
    path = _exported(tmp_path, ["A"])
    source = FileSource(path)
    doc = source.open()
    replace_items_table(doc, TABLE, TABLE.items[2:], name=source.name)
    assert source.write(doc) == ""
    assert read_document(path, TABLE, None).ids == ["C"]


@pytest.mark.parametrize("name, content, message", [
    ("a.txt", b"x", "Not a Word document"),
    ("missing.docx", None, "not found"),
    ("broken.docx", b"not a zip", "Cannot read"),
])
def test_file_source_open_errors(tmp_path: Path, name: str, content: bytes | None, message: str) -> None:
    """Wrong type, missing and damaged files give clear read errors."""
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(DocReadError, match=message):
        FileSource(path).open()
