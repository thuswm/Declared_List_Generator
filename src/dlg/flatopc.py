"""Convert between a .docx package and Word's "flat OPC" XML.

A .docx file is a zip of parts (``word/document.xml``, styles, images, …)
plus ``[Content_Types].xml``. Word's object model hands out a whole document
as one XML string instead (``Document.WordOpenXML``) and takes such a string
back (``Range.InsertXML``): every part becomes a ``pkg:part`` element with
its name and content type, XML parts inline (``pkg:xmlData``) and binary
parts in base64 (``pkg:binaryData``). Converting between the two lets DLG
read and build tables with python-docx for documents open in Word too.

Namespace prefixes are kept exactly as they are (lxml, not ElementTree):
Word refers to prefixes by name inside attribute values such as
``mc:Ignorable="w14 wp14"``, so renaming them would damage the document.
"""

from __future__ import annotations

import base64
import copy
import io
import zipfile

from docx import Document
from docx.document import Document as DocumentType
from docx.table import Table
from lxml import etree

#: Namespace of Word's flat OPC package format.
PKG_NS = "http://schemas.microsoft.com/office/2006/xmlPackage"
_CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_RELS_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_CONTENT_TYPES = "[Content_Types].xml"
_RELS_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
_DOCUMENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_OFFICE_DOCUMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument"

# Large Word documents (embedded images) exceed lxml's default safety limits.
_PARSER = etree.XMLParser(huge_tree=True, remove_blank_text=False)


class FlatOpcError(Exception):
    """Raised when a package or a flat OPC string cannot be converted."""


def _pkg(name: str) -> str:
    """Return a qualified name in the flat OPC namespace."""
    return f"{{{PKG_NS}}}{name}"


def _is_xml(content_type: str) -> bool:
    """Tell whether a part's content is XML (stored inline rather than in base64).

    Args:
        content_type: The part's content type.

    Returns:
        True for ``…/xml`` and ``…+xml`` types.
    """
    return content_type.endswith("/xml") or content_type.endswith("+xml")


def docx_to_flat(data: bytes) -> str:
    """Convert a .docx package to a flat OPC string.

    Args:
        data: The .docx file's bytes.

    Returns:
        The flat OPC XML.

    Raises:
        FlatOpcError: If the package or one of its XML parts cannot be read.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        types = etree.fromstring(archive.read(_CONTENT_TYPES), _PARSER)
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError) as exc:
        raise FlatOpcError(f"Not a Word package: {exc}") from exc
    defaults = {el.get("Extension", "").lower(): el.get("ContentType", "")
                for el in types.iter(f"{{{_CT_NS}}}Default")}
    overrides = {el.get("PartName", ""): el.get("ContentType", "")
                 for el in types.iter(f"{{{_CT_NS}}}Override")}

    package = etree.Element(_pkg("package"), nsmap={"pkg": PKG_NS})
    for info in archive.infolist():
        if info.is_dir() or info.filename == _CONTENT_TYPES:
            continue
        name = "/" + info.filename
        # Not posixpath.splitext: it sees "/_rels/.rels" as a hidden file without an extension.
        extension = name.rsplit("/", 1)[-1].rpartition(".")[2].lower()
        content_type = overrides.get(name) or defaults.get(extension, "")
        if not content_type:
            raise FlatOpcError(f"Part {name} has no content type.")
        part = etree.SubElement(package, _pkg("part"), {_pkg("name"): name, _pkg("contentType"): content_type})
        content = archive.read(info)
        if _is_xml(content_type):
            try:
                root = etree.fromstring(content, _PARSER)
            except etree.XMLSyntaxError as exc:
                raise FlatOpcError(f"Part {name} is not valid XML: {exc}") from exc
            etree.SubElement(part, _pkg("xmlData")).append(root)
        else:
            part.set(_pkg("compression"), "store")
            etree.SubElement(part, _pkg("binaryData")).text = base64.b64encode(content).decode("ascii")
    return _flat_text(package)


def flat_to_docx(flat: str | bytes) -> bytes:
    """Convert a flat OPC string to a .docx package.

    Args:
        flat: The flat OPC XML, e.g. from Word's ``WordOpenXML``.

    Returns:
        The .docx file's bytes, with a ``[Content_Types].xml`` built from the
        parts' content types.

    Raises:
        FlatOpcError: If the XML is not a flat OPC package.
    """
    try:
        package = etree.fromstring(flat.encode("utf-8") if isinstance(flat, str) else flat, _PARSER)
    except etree.XMLSyntaxError as exc:
        raise FlatOpcError(f"Not valid XML: {exc}") from exc
    if package.tag != _pkg("package"):
        raise FlatOpcError("Not a flat OPC package (no pkg:package element).")

    types = etree.Element(f"{{{_CT_NS}}}Types", nsmap={None: _CT_NS})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for part in package.iter(_pkg("part")):
            name = part.get(_pkg("name"), "")
            content_type = part.get(_pkg("contentType"), "")
            if not name.startswith("/") or not content_type:
                raise FlatOpcError(f"Part without a name or content type: {name or '(unnamed)'}")
            xml_data = part.find(_pkg("xmlData"))
            binary = part.find(_pkg("binaryData"))
            if xml_data is not None and len(xml_data):
                content = _part_xml(xml_data[0])
            elif binary is not None:
                # b64decode skips the line breaks Word puts into long base64 text.
                content = base64.b64decode(binary.text or "")
            else:
                raise FlatOpcError(f"Part {name} has no content.")
            archive.writestr(name[1:], content)
            # An override per part is always valid; no guessing by file extension.
            etree.SubElement(types, f"{{{_CT_NS}}}Override", PartName=name, ContentType=content_type)
        archive.writestr(_CONTENT_TYPES, etree.tostring(types, xml_declaration=True, encoding="UTF-8",
                                                        standalone=True))
    return buffer.getvalue()


def document_from_flat(flat: str | bytes) -> DocumentType:
    """Open a flat OPC string as a python-docx document.

    Args:
        flat: The flat OPC XML.

    Returns:
        The document.

    Raises:
        FlatOpcError: If the XML is not a usable Word package.
    """
    data = flat_to_docx(flat)
    try:
        return Document(io.BytesIO(data))
    except Exception as exc:  # python-docx raises several types for bad packages
        raise FlatOpcError(f"Not a Word document: {exc}") from exc


def document_to_flat(doc: DocumentType) -> str:
    """Convert a python-docx document to a flat OPC string.

    Args:
        doc: The document.

    Returns:
        The flat OPC XML.
    """
    buffer = io.BytesIO()
    doc.save(buffer)
    return docx_to_flat(buffer.getvalue())


def table_to_flat(table: Table) -> str:
    """Wrap one table in a minimal flat OPC document, for Word's ``Range.InsertXML``.

    DLG's tables carry all their formatting directly (borders, shading,
    widths, font sizes), so a package with just the document part and its
    relationship is enough; nothing refers to styles or other parts.

    Args:
        table: A table built by DLG (in any python-docx document).

    Returns:
        The flat OPC XML of a document whose body is the table followed by
        the empty paragraph a table must not end a document without.
    """
    document = etree.Element(f"{{{_W_NS}}}document", nsmap={"w": _W_NS})
    body = etree.SubElement(document, f"{{{_W_NS}}}body")
    body.append(copy.deepcopy(table._tbl))
    etree.SubElement(body, f"{{{_W_NS}}}p")

    rels = etree.Element(f"{{{_RELS_NS}}}Relationships", nsmap={None: _RELS_NS})
    etree.SubElement(rels, f"{{{_RELS_NS}}}Relationship", Id="rId1", Type=_OFFICE_DOCUMENT,
                     Target="word/document.xml")

    package = etree.Element(_pkg("package"), nsmap={"pkg": PKG_NS})
    for name, content_type, root in (("/_rels/.rels", _RELS_TYPE, rels),
                                     ("/word/document.xml", _DOCUMENT_TYPE, document)):
        part = etree.SubElement(package, _pkg("part"), {_pkg("name"): name, _pkg("contentType"): content_type})
        etree.SubElement(part, _pkg("xmlData")).append(root)
    return _flat_text(package)


def _flat_text(package: etree._Element) -> str:
    """Serialise a flat OPC package the way Word writes one.

    Args:
        package: The ``pkg:package`` element.

    Returns:
        The XML text with declaration and Word's ``mso-application`` hint.
    """
    body = etree.tostring(package, encoding="unicode")
    return ('<?xml version="1.0" standalone="yes"?>\n'
            '<?mso-application progid="Word.Document"?>\n' + body)


def _part_xml(root: etree._Element) -> bytes:
    """Serialise an XML part taken out of a flat OPC package.

    Args:
        root: The part's root element (inside ``pkg:xmlData``).

    Returns:
        The part's bytes with an XML declaration, namespace declarations as in the package.
    """
    text = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    # Serialising a sub-element repeats the package's xmlns:pkg on the part's root tag. Only that
    # declaration is removed: lxml's cleanup_namespaces would also drop declarations that look
    # unused but are not (mc:Ignorable names prefixes inside an attribute value) and a redundant
    # default namespace. Parts never use the pkg namespace themselves.
    return text.replace(f' xmlns:pkg="{PKG_NS}"'.encode(), b"", 1)
