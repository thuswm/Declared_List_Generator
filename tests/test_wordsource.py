"""Tests for the Word backend, against a fake Word object model (real Word: user check on Windows)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from docx import Document

from dlg.docgen import DocgenError, OutputLockedError, generate_declared_list, replace_items_table
from dlg.docmeta import TABLE_CAPTION, DocumentInfo, read_info
from dlg.docread import DocReadError, read_document
from dlg.docsource import DocumentSource
from dlg.flatopc import docx_to_flat
from dlg.models import Column, Item, ItemTable
from dlg import wordsource
from dlg.wordsource import UNDO_NAME, WordSource, WordUnavailableError, list_documents

from fakeword import FakeDocument, FakeWord

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"
TABLE = ItemTable(
    id_column="ID",
    columns=[Column(name="ID"), Column(name="Name")],
    items=[Item(id=i, values={"ID": i, "Name": f"Part {i}"}) for i in ("A", "B", "C")],
)
LOCATION = "https://dms.example/sites/rig/Rig 7.docx"
EXPORTED = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def _export(tmp_path: Path, ids: list[str]) -> str:
    """Flat OPC of a DLG export of some items of TABLE."""
    items = [i for i in TABLE.items if i.id in ids]
    path = generate_declared_list(TEMPLATE, TABLE.column_names, items, tmp_path / "dl.docx",
                                  info=DocumentInfo(version="0.7.0", configuration_name="Rig 7", exported=EXPORTED))
    return docx_to_flat(path.read_bytes())


def _word(tmp_path: Path, ids: list[str] = ["A"], **kwargs: bool) -> tuple[FakeWord, FakeDocument]:  # noqa: B006
    """Fake Word with the export open, plus an unrelated document."""
    doc = FakeDocument(_export(tmp_path, ids), LOCATION, **kwargs)
    other = FakeDocument(docx_to_flat(TEMPLATE.read_bytes()), r"C:\Docs\Other.docx")
    return FakeWord(other, doc), doc


def _update(source: WordSource, ids: list[str], name: str = "Rig 8") -> str:
    """Run the export's update steps on a source."""
    doc = source.open()
    items = [i for i in TABLE.items if i.id in ids]
    info = DocumentInfo(version="0.8.0", configuration_name=name, database="items.xlsx", id_column="ID")
    replace_items_table(doc, TABLE, items, info=info, name=source.name)
    return source.write(doc)


def _rows(table_block: object) -> list[str]:
    """The ID cell texts of a fake table (header row included)."""
    import docx.table  # noqa: PLC0415

    return [row.cells[0].text for row in docx.table.Table(table_block.tbl, Document()).rows]


def test_lists_open_documents(tmp_path: Path) -> None:
    """Name, location (path or URL) and read-only flag, in Word's order."""
    word, _ = _word(tmp_path, read_only=True)
    docs = list_documents(lambda: word)
    assert [(d.name, d.location, d.read_only) for d in docs] == [
        ("Other.docx", r"C:\Docs\Other.docx", False), ("Rig 7.docx", LOCATION, True)]


def test_word_source_is_a_document_source() -> None:
    """It plugs in where a FileSource does; the name comes from the URL or path."""
    source = WordSource(LOCATION)
    assert isinstance(source, DocumentSource)
    assert (source.kind, source.name) == ("word", "Rig 7.docx")
    assert WordSource(r"C:\a\b.docx").name == "b.docx"


def test_reads_the_document_from_word(tmp_path: Path) -> None:
    """Reading goes through WordOpenXML; the location matches regardless of case."""
    word, _ = _word(tmp_path, ["A", "C"])
    doc = read_document(WordSource(LOCATION.upper(), lambda: word), TABLE, None)
    assert doc.ids == ["A", "C"]
    assert doc.info is not None and doc.info.configuration_name == "Rig 7"


def test_properties_come_from_word_when_the_xml_has_none(tmp_path: Path) -> None:
    """If WordOpenXML lacks docProps/custom.xml, DLG's properties are read through the object model."""
    word, fake = _word(tmp_path)
    flat = fake.WordOpenXML
    start = flat.index('<pkg:part pkg:name="/docProps/custom.xml"')
    flat = flat[:start] + flat[flat.index("</pkg:part>", start) + len("</pkg:part>"):]
    fake.WordOpenXML = re.sub(r"<Relationship [^>]*custom-properties[^>]*/>", "", flat)
    props = fake.CustomDocumentProperties
    props.Add("Company", False, 4, "ACME")
    props.Add("DLG.configuration_name", False, 4, "From Word")
    props.Add("DLG.exported", False, 3, EXPORTED)
    info = read_info(WordSource(LOCATION, lambda: word).open())
    assert info is not None
    assert (info.configuration_name, info.exported) == ("From Word", EXPORTED)


def test_closed_document_gives_a_clear_message(tmp_path: Path) -> None:
    """A document closed in Word since it was listed."""
    word, _ = _word(tmp_path)
    source = WordSource(r"C:\gone.docx", lambda: word)
    with pytest.raises(DocReadError, match="no longer open in Word"):
        source.open()
    with pytest.raises(DocgenError, match="no longer open in Word"):
        source.write(_doc_with_dlg_table())


def test_update_replaces_only_the_table_as_one_undo_step(tmp_path: Path) -> None:
    """New table in place of the old one, caption kept, the rest untouched, nothing saved."""
    word, fake = _word(tmp_path, ["A"])
    before = fake.texts()
    other_before = word.Documents.Item(1).texts()
    assert _update(WordSource(LOCATION, lambda: word), ["B", "C"]) == ""  # no backup
    assert fake.texts() == before
    table = fake.Tables.Item(1)
    assert table.caption == TABLE_CAPTION
    assert _rows(table) == ["ID", "B", "C"]
    assert word.UndoRecord.calls == [f"start {UNDO_NAME}", "end"]
    assert word.Documents.Item(1).texts() == other_before


def test_update_writes_the_properties_in_word(tmp_path: Path) -> None:
    """DLG.* replaced through CustomDocumentProperties; other properties stay."""
    word, fake = _word(tmp_path)
    fake.CustomDocumentProperties.Add("Company", False, 4, "ACME")
    fake.CustomDocumentProperties.Add("DLG.session_name", False, 4, "old session")
    _update(WordSource(LOCATION, lambda: word), ["B"])
    props = fake.CustomDocumentProperties.as_dict()
    assert props["Company"] == "ACME"
    assert "DLG.session_name" not in props  # the new export has none
    assert props["DLG.configuration_name"] == "Rig 8"
    assert json.loads(props["DLG.columns"]) == ["ID", "Name"]
    assert isinstance(props["DLG.exported"], datetime) and props["DLG.exported"].tzinfo is not None


def test_long_property_text_is_left_out(tmp_path: Path) -> None:
    """Word keeps at most 255 characters; a cut DLG.columns would be broken JSON."""
    word, fake = _word(tmp_path)
    _update(WordSource(LOCATION, lambda: word), ["B"], name="x" * 300)
    props = fake.CustomDocumentProperties.as_dict()
    assert "DLG.configuration_name" not in props
    assert "DLG.columns" in props


def test_extra_empty_paragraph_after_insert_is_removed(tmp_path: Path) -> None:
    """If Word keeps the XML's closing empty paragraph, it is deleted again."""
    word, fake = _word(tmp_path)
    fake.keep_last_paragraph = True
    before = fake.texts()
    _update(WordSource(LOCATION, lambda: word), ["B"])
    assert fake.texts() == before


def test_read_only_document_is_not_changed(tmp_path: Path) -> None:
    """Not checked out → a clear message (423 in the API) and no change."""
    word, fake = _word(tmp_path, read_only=True)
    with pytest.raises(OutputLockedError, match="read-only in Word"):
        _update(WordSource(LOCATION, lambda: word), ["B"])
    assert fake.inserted == [] and word.UndoRecord.calls == []


def test_tables_changed_in_word_meanwhile(tmp_path: Path) -> None:
    """A table added in Word between reading and writing: nothing is replaced."""
    word, fake = _word(tmp_path)
    source = WordSource(LOCATION, lambda: word)
    doc = source.open()
    replace_items_table(doc, TABLE, TABLE.items[:1], info=DocumentInfo(version="0.8.0"))
    fake.blocks.insert(0, fake.Tables.Item(1).__class__(fake.Tables.Item(1).tbl, fake))
    with pytest.raises(DocgenError, match="changed in Word"):
        source.write(doc)
    assert fake.inserted == []


def test_word_error_ends_the_undo_record(tmp_path: Path) -> None:
    """A failure inside Word is reported and the Undo record is still closed."""
    word, fake = _word(tmp_path)
    fake.fail_insert = True
    with pytest.raises(DocgenError, match="Word reported an error: InsertXML failed"):
        _update(WordSource(LOCATION, lambda: word), ["B"])
    assert word.UndoRecord.calls == [f"start {UNDO_NAME}", "end"]


def test_com_error_text_is_words_description() -> None:
    """pywintypes.com_error carries Word's message in excepinfo."""
    exc = Exception(-2147352567, "Exception occurred.", (0, "Microsoft Word", "The document is locked.", None, 0, 0), None)
    assert wordsource._com_message(exc) == "The document is locked."
    assert wordsource._com_message(Exception(-1, "Call was rejected.", None, None)) == "Call was rejected."


@pytest.mark.skipif(wordsource.available(), reason="pywin32 present")
def test_without_pywin32_word_is_unavailable() -> None:
    """On Linux (or without pywin32) a clear message instead of an ImportError."""
    assert wordsource.available() is False
    with pytest.raises(WordUnavailableError, match="pywin32"):
        list_documents()
    with pytest.raises(WordUnavailableError):
        WordSource(LOCATION).open()
    with pytest.raises(DocgenError, match="pywin32"):
        WordSource(LOCATION).write(_doc_with_dlg_table())


def _doc_with_dlg_table() -> Document:
    """A document whose only table has DLG's caption."""
    from dlg.docmeta import mark_table  # noqa: PLC0415

    doc = Document()
    mark_table(doc.add_table(rows=1, cols=1))
    return doc
