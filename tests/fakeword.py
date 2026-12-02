"""A small stand-in for Word's COM object model, enough for :mod:`dlg.wordsource`.

The document body is a list of blocks (paragraphs and tables); block ``k``
occupies the character positions ``[k, k + 1)``. That is far coarser than
Word, but it keeps what DLG relies on: tables and the paragraphs after them
have positions, ``Range(p, p)`` starts at the block at ``p``, deleting a
table moves the next block up, and ``InsertXML`` inserts blocks there.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from docx.oxml.ns import qn
from docx.oxml.parser import oxml_parser
from lxml import etree

from dlg.flatopc import PKG_NS


@dataclass(eq=False)  # blocks are found by identity, not by equal text
class FakeParagraph:
    """A paragraph block."""

    text: str
    doc: FakeDocument | None = None

    @property
    def Range(self) -> FakeRange:  # noqa: N802 – Word's name
        k = self.doc.blocks.index(self)
        return FakeRange(self.doc, k, k + 1)

    def Next(self) -> FakeParagraph | None:  # noqa: N802
        k = self.doc.blocks.index(self) + 1
        block = self.doc.blocks[k] if k < len(self.doc.blocks) else None
        return block if isinstance(block, FakeParagraph) else None


@dataclass
class FakeRows:
    """``Table.Rows``."""

    Count: int  # noqa: N815


@dataclass(eq=False)
class FakeTable:
    """A table block, holding the ``w:tbl`` XML it was made from."""

    tbl: etree._Element
    doc: FakeDocument | None = None

    @property
    def Rows(self) -> FakeRows:  # noqa: N802
        return FakeRows(len(self.tbl.findall(qn("w:tr"))))

    @property
    def Range(self) -> FakeRange:  # noqa: N802
        k = self.doc.blocks.index(self)
        return FakeRange(self.doc, k, k + 1)

    def Delete(self) -> None:  # noqa: N802
        self.doc.blocks.remove(self)

    @property
    def caption(self) -> str | None:
        """The table's ``w:tblCaption`` value (for assertions)."""
        caption = self.tbl.find(f"{qn('w:tblPr')}/{qn('w:tblCaption')}")
        return None if caption is None else caption.get(qn("w:val"))


class FakeParagraphs:
    """``Range.Paragraphs``."""

    def __init__(self, rng: FakeRange) -> None:
        self._rng = rng

    @property
    def First(self) -> FakeParagraph | None:  # noqa: N802
        blocks = self._rng.doc.blocks
        block = blocks[self._rng.Start] if self._rng.Start < len(blocks) else None
        return block if isinstance(block, FakeParagraph) else None


@dataclass
class FakeRange:
    """``Document.Range(start, end)``."""

    doc: FakeDocument
    Start: int  # noqa: N815
    End: int  # noqa: N815

    @property
    def Text(self) -> str:  # noqa: N802
        return "".join(b.text + "\r" for b in self.doc.blocks[self.Start:self.End] if isinstance(b, FakeParagraph))

    @property
    def Paragraphs(self) -> FakeParagraphs:  # noqa: N802
        return FakeParagraphs(self)

    def Delete(self) -> None:  # noqa: N802
        del self.doc.blocks[self.Start:self.End]

    def InsertXML(self, xml: str) -> None:  # noqa: N802
        """Insert the body of a flat OPC document; Word-like, its last empty paragraph is merged."""
        if self.doc.fail_insert:
            raise RuntimeError("InsertXML failed")
        self.doc.inserted.append(xml)
        blocks = body_blocks(flat_body(xml), self.doc)
        if not self.doc.keep_last_paragraph and blocks and isinstance(blocks[-1], FakeParagraph):
            blocks.pop()
        self.doc.blocks[self.Start:self.Start] = blocks


@dataclass(eq=False)
class FakeProperty:
    """A custom document property."""

    Name: str  # noqa: N815
    Value: Any  # noqa: N815
    Type: int  # noqa: N815
    owner: FakeProperties | None = None

    def Delete(self) -> None:  # noqa: N802
        self.owner.items.remove(self)


class FakeProperties:
    """``Document.CustomDocumentProperties``."""

    def __init__(self) -> None:
        self.items: list[FakeProperty] = []

    @property
    def Count(self) -> int:  # noqa: N802
        return len(self.items)

    def Item(self, key: int | str) -> FakeProperty:  # noqa: N802
        if isinstance(key, int):
            return self.items[key - 1]
        return next(p for p in self.items if p.Name == key)

    def Add(self, name: str, link: bool, kind: int, value: Any) -> FakeProperty:  # noqa: N802
        prop = FakeProperty(name, value, kind, self)
        self.items.append(prop)
        return prop

    def as_dict(self) -> dict[str, Any]:
        """Name → value (for assertions)."""
        return {p.Name: p.Value for p in self.items}


class FakeTables:
    """``Document.Tables``."""

    def __init__(self, doc: FakeDocument) -> None:
        self._doc = doc

    def _all(self) -> list[FakeTable]:
        return [b for b in self._doc.blocks if isinstance(b, FakeTable)]

    @property
    def Count(self) -> int:  # noqa: N802
        return len(self._all())

    def Item(self, number: int) -> FakeTable:  # noqa: N802
        return self._all()[number - 1]


class FakeDocument:
    """A document open in the fake Word.

    Args:
        flat: Its flat OPC XML (``WordOpenXML``); the blocks are made from its body.
        full_name: ``FullName``, a path or URL.
        read_only: ``ReadOnly``.
    """

    def __init__(self, flat: str, full_name: str, read_only: bool = False) -> None:
        self.WordOpenXML = flat  # noqa: N815 – a snapshot, not updated by changes
        self.FullName = full_name  # noqa: N815
        self.Name = full_name.replace("\\", "/").rsplit("/", 1)[-1]  # noqa: N815
        self.ReadOnly = read_only  # noqa: N815
        self.CustomDocumentProperties = FakeProperties()  # noqa: N815
        self.blocks: list[FakeParagraph | FakeTable] = body_blocks(flat_body(flat), self)
        self.keep_last_paragraph = False  # True: InsertXML behaves as feared (extra empty paragraph)
        self.fail_insert = False
        self.inserted: list[str] = []

    @property
    def Tables(self) -> FakeTables:  # noqa: N802
        return FakeTables(self)

    def Range(self, start: int, end: int) -> FakeRange:  # noqa: N802
        return FakeRange(self, start, end)

    def texts(self) -> list[str]:
        """The blocks as text: paragraphs' text, ``<table>`` for tables (for assertions)."""
        return [b.text if isinstance(b, FakeParagraph) else "<table>" for b in self.blocks]


@dataclass
class FakeUndoRecord:
    """``Application.UndoRecord``: logs the calls."""

    calls: list[str] = field(default_factory=list)

    def StartCustomRecord(self, name: str) -> None:  # noqa: N802
        self.calls.append(f"start {name}")

    def EndCustomRecord(self) -> None:  # noqa: N802
        self.calls.append("end")


class FakeDocuments:
    """``Application.Documents``."""

    def __init__(self, docs: list[FakeDocument]) -> None:
        self.docs = docs

    @property
    def Count(self) -> int:  # noqa: N802
        return len(self.docs)

    def Item(self, number: int) -> FakeDocument:  # noqa: N802
        return self.docs[number - 1]


class FakeWord:
    """``Word.Application`` with some open documents."""

    def __init__(self, *docs: FakeDocument) -> None:
        self.Documents = FakeDocuments(list(docs))  # noqa: N815
        self.UndoRecord = FakeUndoRecord()  # noqa: N815


def flat_body(flat: str) -> etree._Element:
    """The ``w:body`` of a flat OPC document's main part."""
    # python-docx's parser, so table elements have its helpers (test assertions read them as tables).
    text = flat.split("\n", 2)[2] if flat.startswith("<?xml") else flat
    package = etree.fromstring(text.encode(), oxml_parser)
    for part in package.iter(f"{{{PKG_NS}}}part"):
        if part.get(f"{{{PKG_NS}}}name") == "/word/document.xml":
            return part[0][0].find(qn("w:body"))
    raise AssertionError("no document part")


def body_blocks(body: etree._Element, doc: FakeDocument) -> list[FakeParagraph | FakeTable]:
    """Blocks for the body's paragraphs and tables (section properties are skipped)."""
    blocks: list[FakeParagraph | FakeTable] = []
    for child in body:
        if child.tag == qn("w:p"):
            blocks.append(FakeParagraph("".join(t.text or "" for t in child.iter(qn("w:t"))), doc))
        elif child.tag == qn("w:tbl"):
            blocks.append(FakeTable(child, doc))
    return blocks
