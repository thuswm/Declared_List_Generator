"""Tests for converting between .docx packages and Word's flat OPC XML."""

from __future__ import annotations

import base64
import io
import textwrap
import zipfile
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn
from lxml import etree

from dlg.docgen import generate_declared_list
from dlg.docmeta import DocumentInfo, is_dlg_table, read_info
from dlg.docread import read_document
from dlg.flatopc import (
    FlatOpcError, document_from_flat, document_to_flat, docx_to_flat, flat_to_docx, table_to_flat,
)
from dlg.layout import apply_layout, load_layout
from dlg.models import Item
from dlg.sources.excel import ExcelItemSource

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "declared_list_template.docx"


def _parts(data: bytes) -> dict[str, bytes]:
    """All parts of a .docx package by name, without [Content_Types].xml."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n: z.read(n) for n in z.namelist() if n != "[Content_Types].xml"}


def _c14n(xml: bytes) -> bytes:
    """Canonical XML: equal for equal content, whatever the attribute or declaration order."""
    return etree.tostring(etree.fromstring(xml), method="c14n")


def test_template_round_trip_keeps_every_part() -> None:
    """docx → flat → docx gives the same parts: XML equal (canonical form), binaries identical."""
    data = TEMPLATE.read_bytes()
    before, after = _parts(data), _parts(flat_to_docx(docx_to_flat(data)))
    assert set(before) == set(after)
    for name, content in before.items():
        if name.endswith((".xml", ".rels")):
            assert _c14n(after[name]) == _c14n(content), name
        else:
            assert after[name] == content, name  # e.g. docProps/thumbnail.jpeg


def test_prefixes_named_in_mc_ignorable_survive() -> None:
    """mc:Ignorable names prefixes in an attribute value; their declarations must stay."""
    document = _parts(flat_to_docx(docx_to_flat(TEMPLATE.read_bytes())))["word/document.xml"]
    root = etree.fromstring(document)
    ignorable = root.get("{http://schemas.openxmlformats.org/markup-compatibility/2006}Ignorable")
    assert ignorable
    for prefix in ignorable.split():
        assert prefix in root.nsmap, prefix
    assert b"xmlns:pkg" not in document


def test_flat_text_looks_like_words() -> None:
    """XML declaration, Word's mso-application hint, inline XML and base64 binaries."""
    flat = docx_to_flat(TEMPLATE.read_bytes())
    assert flat.startswith('<?xml version="1.0" standalone="yes"?>\n<?mso-application progid="Word.Document"?>')
    package = etree.fromstring(flat.split("\n", 2)[2].encode())
    parts = {p.get(f"{{{package.nsmap['pkg']}}}name"): p for p in package}
    assert parts["/word/document.xml"][0].tag.endswith("xmlData")
    assert parts["/docProps/thumbnail.jpeg"][0].tag.endswith("binaryData")
    assert "[Content_Types].xml" not in flat.split("pkg:name=")[1:]


def test_exported_document_reads_the_same_through_flat_opc(tmp_path: Path) -> None:
    """A DLG export converted to flat OPC and back reads the same: table, caption and DLG info."""
    table, layout = apply_layout(ExcelItemSource(ROOT / "data" / "items.xlsx").load(),
                                 load_layout(ROOT / "data" / "layout_example.xlsx", "Word layout", required=True))
    items = [i for i in table.items if i.id in ("DL-001", "DL-004")]
    path = generate_declared_list(TEMPLATE, table.column_names, items, tmp_path / "dl.docx", "Rig 7", layout,
                                  info=DocumentInfo(version="0.8.0", configuration_name="Rig 7"))
    doc = document_from_flat(docx_to_flat(path.read_bytes()))
    assert is_dlg_table(doc.tables[0])
    assert read_info(doc).configuration_name == "Rig 7"

    class FlatSource:
        kind, name, location = "word", "dl.docx", "https://example.invalid/dl.docx"

        def open(self):
            return document_from_flat(document_to_flat(Document(str(path))))

        def write(self, doc):  # pragma: no cover - not used here
            return ""

    assert read_document(FlatSource(), table, layout).ids == ["DL-001", "DL-004"]


def test_reads_flat_opc_written_like_word() -> None:
    """Word pads parts, marks binaries as stored and wraps base64 text in lines."""
    jpeg = b"\xff\xd8\xff\xe0" + bytes(range(256)) * 3
    wrapped = "\n".join(textwrap.wrap(base64.b64encode(jpeg).decode(), 76))
    flat = f"""<?xml version="1.0" standalone="yes"?>
<?mso-application progid="Word.Document"?>
<pkg:package xmlns:pkg="http://schemas.microsoft.com/office/2006/xmlPackage">
  <pkg:part pkg:name="/_rels/.rels" pkg:contentType="application/vnd.openxmlformats-package.relationships+xml" pkg:padding="512">
    <pkg:xmlData>
      <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
        <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
      </Relationships>
    </pkg:xmlData>
  </pkg:part>
  <pkg:part pkg:name="/word/document.xml" pkg:contentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml">
    <pkg:xmlData>
      <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello from Word</w:t></w:r></w:p></w:body></w:document>
    </pkg:xmlData>
  </pkg:part>
  <pkg:part pkg:name="/word/media/image1.jpeg" pkg:contentType="image/jpeg" pkg:compression="store">
    <pkg:binaryData>{wrapped}</pkg:binaryData>
  </pkg:part>
</pkg:package>"""
    data = flat_to_docx(flat)
    assert _parts(data)["word/media/image1.jpeg"] == jpeg
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        types = z.read("[Content_Types].xml").decode()
    assert 'PartName="/word/document.xml"' in types and 'PartName="/word/media/image1.jpeg"' in types
    assert Document(io.BytesIO(data)).paragraphs[0].text == "Hello from Word"


def test_table_package_for_insert_xml(tmp_path: Path) -> None:
    """table_to_flat gives a minimal document holding just the table (plus the closing paragraph)."""
    path = generate_declared_list(TEMPLATE, ["ID", "Name"], [Item(id="A", values={"ID": "A", "Name": "Pump"})],
                                  tmp_path / "x.docx")
    table = Document(str(path)).tables[0]
    flat = table_to_flat(table)
    assert set(_parts(flat_to_docx(flat))) == {"_rels/.rels", "word/document.xml"}
    doc = document_from_flat(flat)
    body = list(doc.element.body)
    assert [el.tag for el in body] == [qn("w:tbl"), qn("w:p")]
    assert is_dlg_table(doc.tables[0])
    assert [c.text for c in doc.tables[0].rows[-1].cells] == ["A", "Pump"]


@pytest.mark.parametrize("flat, message", [
    ("not xml <", "Not valid XML"),
    ("<root/>", "no pkg:package"),
    ('<pkg:package xmlns:pkg="http://schemas.microsoft.com/office/2006/xmlPackage">'
     '<pkg:part pkg:name="/a.xml" pkg:contentType="application/xml"/></pkg:package>', "has no content"),
    ('<pkg:package xmlns:pkg="http://schemas.microsoft.com/office/2006/xmlPackage">'
     '<pkg:part pkg:name="a.xml" pkg:contentType="application/xml"><pkg:xmlData><a/></pkg:xmlData></pkg:part>'
     '</pkg:package>', "without a name"),
])
def test_bad_flat_opc(flat: str, message: str) -> None:
    """Broken flat OPC gives a clear error."""
    with pytest.raises(FlatOpcError, match=message):
        flat_to_docx(flat)


def test_bad_package() -> None:
    """A non-zip is refused when converting to flat OPC."""
    with pytest.raises(FlatOpcError, match="Not a Word package"):
        docx_to_flat(b"not a zip")
