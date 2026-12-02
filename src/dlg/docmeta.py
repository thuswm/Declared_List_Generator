"""DLG information stored inside exported Word documents.

An exported document carries hidden *custom document properties* (Word:
File → Info → Properties → Advanced → Custom) that say which tool, session,
configuration, database and columns produced it, and its items table gets a
caption (Word: Table Properties → Alt Text → Title). Both are invisible in
the printed document and let DLG find and read its table again later.

python-docx has no API for custom properties, so the ``docProps/custom.xml``
part is read and written here directly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

from docx.document import Document as DocumentType
from docx.opc.constants import CONTENT_TYPE, RELATIONSHIP_TYPE
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import Table
from lxml import etree

#: Caption given to the items table; how DLG recognises its own table.
TABLE_CAPTION = "Declared list (DLG)"

#: Prefix of DLG's custom property names, so other properties of the template are left alone.
PREFIX = "DLG."

_CUSTOM_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
_VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
#: Format ID that Office uses for all user-defined custom properties.
_FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
_PARTNAME = "/docProps/custom.xml"

#: Schema order of the ``w:tblPr`` children after ``w:tblLook`` (ECMA-376 CT_TblPr):
#: the caption must come before these.
_AFTER_CAPTION = (qn("w:tblDescription"), qn("w:tblPrChange"))


@dataclass
class DocumentInfo:
    """What DLG records about an export.

    Attributes:
        version: DLG version that wrote the document.
        session_name: Session name at export time ('' if none).
        configuration_name: Configuration name written into the document.
        database: File name of the item database.
        id_column: Header of the ID column.
        layout: Origin of the Word table layout ('' for the automatic table).
        columns: Item value key of each Word column, in table order; None
            for a blank layout column. None if not recorded.
        exported: Export time (UTC); set when written if None.
    """

    version: str = ""
    session_name: str = ""
    configuration_name: str = ""
    database: str = ""
    id_column: str = ""
    layout: str = ""
    columns: list[str | None] | None = None
    exported: datetime | None = field(default=None)


def mark_table(table: Table) -> None:
    """Give the items table DLG's caption (``w:tblCaption``), in schema order.

    Args:
        table: The items table.
    """
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblCaption")):
        tbl_pr.remove(old)
    caption = OxmlElement("w:tblCaption")
    caption.set(qn("w:val"), TABLE_CAPTION)
    later = next((child for child in tbl_pr if child.tag in _AFTER_CAPTION), None)
    if later is None:
        tbl_pr.append(caption)
    else:
        later.addprevious(caption)


def is_dlg_table(table: Table) -> bool:
    """Tell whether a table carries DLG's caption.

    Args:
        table: Any table of a document.

    Returns:
        True for a table exported by DLG 0.7.0 or later.
    """
    caption = table._tbl.tblPr.find(qn("w:tblCaption"))
    return caption is not None and caption.get(qn("w:val")) == TABLE_CAPTION


#: Format of ``DLG.exported`` (``vt:filetime``, UTC).
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def info_properties(info: DocumentInfo) -> dict[str, tuple[str, str]]:
    """Encode ``info`` as DLG's custom properties.

    Args:
        info: What to record; ``exported`` defaults to now (UTC).

    Returns:
        Property name without the ``DLG.`` prefix → (``vt`` type, text), in
        writing order. Empty values are left out (Word never writes empty
        properties; :func:`read_info` treats a missing one as '').
    """
    values: dict[str, tuple[str, str]] = {
        "version": ("lpwstr", info.version),
        "session_name": ("lpwstr", info.session_name),
        "configuration_name": ("lpwstr", info.configuration_name),
        "database": ("lpwstr", info.database),
        "id_column": ("lpwstr", info.id_column),
        "layout": ("lpwstr", info.layout),
        "exported": ("filetime", (info.exported or datetime.now(timezone.utc)).strftime(TIME_FORMAT)),
    }
    if info.columns is not None:
        # JSON keeps names with commas and the blank (null) columns intact.
        values["columns"] = ("lpwstr", json.dumps(info.columns, ensure_ascii=False))
    return {name: value for name, value in values.items() if value[1]}


def write_info(doc: DocumentType, info: DocumentInfo) -> None:
    """Store ``info`` as custom document properties, keeping the template's own ones.

    Args:
        doc: Document being exported.
        info: What to record; ``exported`` defaults to now (UTC).
    """
    write_properties(doc, info_properties(info))


def write_properties(doc: DocumentType, values: dict[str, tuple[str, str]]) -> None:
    """Replace the document's ``DLG.*`` custom properties, keeping all others.

    Args:
        doc: The document.
        values: Property name without the prefix → (``vt`` type, text), as
            from :func:`info_properties`.
    """
    part = _custom_part(doc)
    root = etree.fromstring(part.blob) if part is not None else etree.Element(
        f"{{{_CUSTOM_NS}}}Properties", nsmap={None: _CUSTOM_NS, "vt": _VT_NS})
    for prop in list(root):
        if (prop.get("name") or "").startswith(PREFIX):
            root.remove(prop)  # replaced below: a template may carry an older export's values
    for name, (vt_type, value) in values.items():
        prop = etree.SubElement(root, f"{{{_CUSTOM_NS}}}property", fmtid=_FMTID, name=PREFIX + name)
        etree.SubElement(prop, f"{{{_VT_NS}}}{vt_type}").text = value
    # Property IDs must be unique and start at 2 (0 and 1 are reserved).
    for pid, prop in enumerate(root, start=2):
        prop.set("pid", str(pid))
    blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    if part is None:
        package = doc.part.package
        part = Part(PackURI(_PARTNAME), CONTENT_TYPE.OFC_CUSTOM_PROPERTIES, blob, package)
        package.relate_to(part, RELATIONSHIP_TYPE.CUSTOM_PROPERTIES)
    else:
        # python-docx loads this part as a generic Part, whose content is its blob.
        part._blob = blob


def read_info(doc: DocumentType) -> DocumentInfo | None:
    """Read DLG's custom document properties.

    Args:
        doc: An opened document.

    Returns:
        The recorded information, or None if the document has none (not
        exported by DLG 0.7.0 or later). Unreadable values are left empty.
    """
    part = _custom_part(doc)
    if part is None:
        return None
    try:
        root = etree.fromstring(part.blob)
    except etree.XMLSyntaxError:
        return None
    raw = {
        (prop.get("name") or "")[len(PREFIX):]: (prop[0].text or "") if len(prop) else ""
        for prop in root
        if (prop.get("name") or "").startswith(PREFIX)
    }
    return info_from_properties(raw)


def info_from_properties(raw: dict[str, str]) -> DocumentInfo | None:
    """Decode DLG's custom properties (the inverse of :func:`info_properties`).

    Args:
        raw: Property name without the ``DLG.`` prefix → text; the export
            time in :data:`TIME_FORMAT`.

    Returns:
        The recorded information, or None if ``raw`` is empty. Unreadable
        values are left empty.
    """
    if not raw:
        return None
    info = DocumentInfo(**{k: raw.get(k, "") for k in (
        "version", "session_name", "configuration_name", "database", "id_column", "layout")})
    try:
        columns = json.loads(raw["columns"]) if raw.get("columns") else None
        if isinstance(columns, list) and all(c is None or isinstance(c, str) for c in columns):
            info.columns = columns
    except json.JSONDecodeError:
        pass  # e.g. cut short by hand-editing: the reader then matches columns by header text
    try:
        info.exported = datetime.strptime(raw.get("exported", ""), TIME_FORMAT).replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    return info


def _custom_part(doc: DocumentType) -> Part | None:
    """Return the document's custom properties part, if it has one.

    Args:
        doc: The document.

    Returns:
        The part, or None.
    """
    try:
        return doc.part.package.part_related_by(RELATIONSHIP_TYPE.CUSTOM_PROPERTIES)
    except KeyError:
        return None
