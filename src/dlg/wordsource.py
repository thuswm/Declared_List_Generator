"""Declared list documents open in MS Word (Windows, ``pywin32``).

A document checked out from a document system (or any document open in
Word) is read from and written into the running Word through its COM
object model, so DLG never needs to know where it came from:

* **Reading:** ``Document.WordOpenXML`` gives the whole document as flat
  OPC XML, which :mod:`dlg.flatopc` turns into a python-docx document. The
  usual reading, review and table building then work on it unchanged.
* **Updating:** only DLG's table is replaced in Word (``Range.InsertXML``
  with the new table) and the ``DLG.*`` custom properties are set through
  ``CustomDocumentProperties``, together as **one Undo step**. The document
  is left unsaved: the user reviews it, saves it and checks it in. Word's
  Undo reverts the change, so no backup file is made.

COM objects belong to the thread that created them and the web server
handles each request in a pool thread, so every operation initialises COM,
does all its work and releases it again (:func:`_with_word`). No COM object
is kept between calls; a :class:`WordSource` only remembers the document's
location.

For tests (and Linux), every public entry point takes a ``connect``
function that returns a Word ``Application``-like object instead of the
real Word.
"""

from __future__ import annotations

import importlib.util
import sys
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, TypeVar

from docx.document import Document as DocumentType
from docx.oxml.ns import qn
from docx.table import Table
from lxml import etree

from dlg.docgen import DocgenError, OutputLockedError
from dlg.docmeta import (
    PREFIX, TABLE_CAPTION, TIME_FORMAT, info_properties, read_info, write_properties,
)
from dlg.docread import DocReadError
from dlg.flatopc import FlatOpcError, document_from_flat, table_to_flat

#: Name of the Undo step in Word's Undo list.
UNDO_NAME = "DLG: update declared list"

#: Word's limit for the text of a custom document property.
MAX_PROPERTY_TEXT = 255

# Office's MsoDocProperties values for CustomDocumentProperties.Add.
_MSO_PROPERTY_DATE = 3
_MSO_PROPERTY_STRING = 4

#: Returns a Word ``Application`` object (the real one, or a fake in tests).
Connect = Callable[[], Any]

_T = TypeVar("_T")


class WordUnavailableError(DocReadError):
    """Raised when Word cannot be reached: not Windows, no ``pywin32``, or Word not running."""


@dataclass(frozen=True)
class WordDocument:
    """A document open in Word.

    Attributes:
        name: Word's name for it, e.g. ``Rig 7.docx``.
        location: Full path or URL (Word's ``FullName``); identifies the document.
        read_only: Open read-only (e.g. not checked out): it cannot be updated.
    """

    name: str
    location: str
    read_only: bool


def available() -> bool:
    """Tell whether documents open in Word can be used at all on this computer.

    Returns:
        True on Windows with ``pywin32`` installed. Whether Word is running
        is only known when it is asked (:func:`list_documents`).
    """
    return sys.platform == "win32" and importlib.util.find_spec("win32com") is not None


def list_documents(connect: Connect | None = None) -> list[WordDocument]:
    """List the documents open in Word.

    Args:
        connect: Returns the Word application; None for the running Word.

    Returns:
        The documents in Word's order.

    Raises:
        WordUnavailableError: If Word cannot be reached.
    """
    def run(word: Any) -> list[WordDocument]:
        documents = word.Documents
        return [_describe(documents.Item(i)) for i in range(1, documents.Count + 1)]

    return _with_word(connect, run, WordUnavailableError)


class WordSource:
    """A declared list document open in Word (see :class:`dlg.docsource.DocumentSource`).

    Args:
        location: The document's full path or URL, as listed by :func:`list_documents`.
        connect: Returns the Word application; None for the running Word.
    """

    kind = "word"

    def __init__(self, location: str, connect: Connect | None = None) -> None:
        self.location = location
        self.name = location.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] or location
        self._connect = connect
        # Row count of each main-story table when read, to notice edits in Word before writing.
        self._table_rows: list[int] | None = None

    def open(self) -> DocumentType:
        """Read the document from Word.

        Returns:
            A python-docx snapshot of the document (changes to it do not reach Word).

        Raises:
            DocReadError: If Word cannot be reached, the document is no longer
                open, or its XML cannot be read.
        """
        def run(word: Any) -> DocumentType:
            wdoc = self._find(word, DocReadError)
            try:
                doc = document_from_flat(wdoc.WordOpenXML)
            except FlatOpcError as exc:
                raise DocReadError(f"Cannot read {self.name} from Word: {exc}") from exc
            if read_info(doc) is None:
                # Not sure WordOpenXML always carries docProps/custom.xml; Word's own list is certain.
                values = _read_properties(wdoc)
                if values:
                    write_properties(doc, values)
            return doc

        doc = _with_word(self._connect, run, DocReadError)
        self._table_rows = [len(tbl.findall(qn("w:tr"))) for tbl in _main_story_tables(doc)]
        return doc

    def write(self, doc: DocumentType) -> str:
        """Put the updated table and DLG's properties into the document in Word, unsaved.

        Only the table marked by DLG in ``doc`` is copied into Word, replacing
        the table at the same place; everything else in Word stays as it is.
        Table and properties form one Undo step (:data:`UNDO_NAME`).

        Args:
            doc: The snapshot from :meth:`open`, with its table replaced
                (:func:`dlg.docgen.replace_items_table`).

        Returns:
            '' (no backup: Word's Undo reverts the change).

        Raises:
            OutputLockedError: If the document is open read-only.
            DocgenError: If Word cannot be reached, the document is no longer
                open or was changed in Word since it was read, or Word refuses
                the change.
        """
        tables = _main_story_tables(doc)
        index = next((i for i, tbl in enumerate(tables) if _has_dlg_caption(tbl)), None)
        if index is None:
            raise DocgenError(f"{self.name}: the updated document has no DLG table to put into Word.")
        xml = table_to_flat(Table(tables[index], doc))
        info = read_info(doc)
        values = info_properties(info) if info is not None else {}

        def run(word: Any) -> str:
            wdoc = self._find(word, DocgenError)
            if wdoc.ReadOnly:
                raise OutputLockedError(
                    f"{self.name} is open read-only in Word. Check it out (or open it for editing) and try again."
                )
            self._check_unchanged(wdoc, len(tables), index)
            undo = _start_undo(word)
            try:
                _replace_table(wdoc, index + 1, xml)
                _write_properties(wdoc, values)
            finally:
                if undo is not None:
                    undo.EndCustomRecord()
            return ""

        return _with_word(self._connect, run, DocgenError)

    def _find(self, word: Any, error: type[Exception]) -> Any:
        """Return this document's Word object.

        Args:
            word: The Word application.
            error: Exception type to raise when it is not open.

        Raises:
            error: If no open document has this location.
        """
        documents = word.Documents
        wanted = self.location.casefold()  # Windows paths ignore case; so does Word's own lookup
        for i in range(1, documents.Count + 1):
            wdoc = documents.Item(i)
            if str(wdoc.FullName).casefold() == wanted:
                return wdoc
        raise error(f"{self.name} is no longer open in Word. Open it in Word and try again.")

    def _check_unchanged(self, wdoc: Any, count: int, index: int) -> None:
        """Make sure Word's tables still match the snapshot, so the right table is replaced.

        Args:
            wdoc: The Word document.
            count: Number of main-story tables in the snapshot.
            index: 0-based position of the table to replace.

        Raises:
            DocgenError: If tables were added, removed or got other row counts in Word.
        """
        word_tables = wdoc.Tables
        same = word_tables.Count == count
        if same and self._table_rows is not None:
            same = len(self._table_rows) == count and word_tables.Item(index + 1).Rows.Count == self._table_rows[index]
        if not same:
            raise DocgenError(f"{self.name} was changed in Word while DLG updated it. Try again.")


def _with_word(connect: Connect | None, work: Callable[[Any], _T], error: type[Exception]) -> _T:
    """Run ``work`` with the Word application, initialising COM for this thread around it.

    All COM objects must be released before COM is uninitialised, so they
    live only inside ``work`` and nothing COM-related is returned.

    Args:
        connect: Returns the Word application; None for the running Word.
        work: Does the job; gets the application.
        error: Exception type for COM failures (DLG's own errors pass through).

    Returns:
        What ``work`` returns.

    Raises:
        WordUnavailableError: If Word cannot be reached (wrapped in ``error``
            unless it is a ``DocReadError`` type).
        error: If Word fails.
    """
    def guarded(word: Any) -> _T:
        try:
            return work(word)
        except (DocReadError, DocgenError):
            raise
        except Exception as exc:  # pywintypes.com_error and friends; not importable off Windows
            raise error(f"Word reported an error: {_com_message(exc)}") from exc

    if connect is not None:
        return guarded(connect())
    try:
        import pythoncom  # noqa: PLC0415 – Windows-only dependency
        import win32com.client  # noqa: PLC0415
    except ImportError as exc:
        raise _unavailable("Documents open in Word need Windows with pywin32 installed.", error) from exc
    pythoncom.CoInitialize()
    word = None
    try:
        try:
            word = win32com.client.GetActiveObject("Word.Application")
        except Exception as exc:  # com_error: no running Word registered
            raise _unavailable("Word is not running. Start Word and open the document first.", error) from exc
        return guarded(word)
    except BaseException as exc:
        _drop_frames(exc)
        raise
    finally:
        word = None  # release the application before COM is uninitialised
        pythoncom.CoUninitialize()


def _drop_frames(exc: BaseException) -> None:
    """Clear the local variables kept alive by an exception's tracebacks.

    The finished frames of a failed operation still hold Word objects; they
    must be released before COM is uninitialised, not whenever the error is
    garbage-collected later.

    Args:
        exc: The exception, with its chained causes.
    """
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        traceback.clear_frames(current.__traceback__)  # skips frames still running
        current = current.__cause__ or current.__context__


def _unavailable(message: str, error: type[Exception]) -> Exception:
    """Build the "Word unavailable" error in the type the caller documents.

    Args:
        message: What is missing.
        error: The caller's error type.

    Returns:
        A ``WordUnavailableError`` for readers, else ``error``.
    """
    return WordUnavailableError(message) if issubclass(WordUnavailableError, error) else error(message)


def _com_message(exc: Exception) -> str:
    """Pick the readable text out of a COM error.

    ``com_error.args`` is (hresult, text, excepinfo, argerror); excepinfo's
    third entry holds Word's own description, e.g. "This method or property
    is not available because the document is locked for editing."

    Args:
        exc: The exception.

    Returns:
        Word's description, else the exception text.
    """
    args = getattr(exc, "args", ())
    if len(args) >= 3 and isinstance(args[2], tuple) and len(args[2]) >= 3 and args[2][2]:
        return str(args[2][2])
    if len(args) >= 2 and isinstance(args[1], str) and args[1]:
        return args[1]
    return str(exc)


def _describe(wdoc: Any) -> WordDocument:
    """Describe a Word document for the list.

    Args:
        wdoc: Word's document object.

    Returns:
        Name, location and read-only flag.
    """
    return WordDocument(name=str(wdoc.Name), location=str(wdoc.FullName), read_only=bool(wdoc.ReadOnly))


def _main_story_tables(doc: DocumentType) -> list[etree._Element]:
    """List the tables Word counts in ``Document.Tables``, in document order.

    That is every table in the body text (also inside content controls),
    but not tables nested in a table cell or inside a text box, which Word
    keeps in ``Cell.Tables`` and the text box's own story.

    Args:
        doc: The document.

    Returns:
        The ``w:tbl`` elements.
    """
    skip = {qn("w:tbl"), qn("w:txbxContent")}
    return [tbl for tbl in doc.element.body.iter(qn("w:tbl"))
            if not any(ancestor.tag in skip for ancestor in tbl.iterancestors())]


def _has_dlg_caption(tbl: etree._Element) -> bool:
    """Tell whether a ``w:tbl`` carries DLG's caption."""
    caption = tbl.find(f"{qn('w:tblPr')}/{qn('w:tblCaption')}")
    return caption is not None and caption.get(qn("w:val")) == TABLE_CAPTION


def _start_undo(word: Any) -> Any:
    """Start Word's custom Undo record, so the whole update is one Undo step.

    Args:
        word: The Word application.

    Returns:
        The ``UndoRecord`` to end, or None if this Word has none (before Word 2010).
    """
    try:
        undo = word.UndoRecord
        undo.StartCustomRecord(UNDO_NAME)
    except Exception:  # an old Word: the update still works, as several Undo steps
        return None
    return undo


def _following_texts(wdoc: Any, position: int, count: int = 3) -> list[str]:
    """Return the text of up to ``count`` paragraphs starting at ``position``.

    Args:
        wdoc: The Word document.
        position: A character position (here: right after a table).
        count: How many paragraphs.

    Returns:
        Their texts, each ending with Word's paragraph mark ``\\r``.
    """
    texts: list[str] = []
    paragraph = wdoc.Range(position, position).Paragraphs.First
    while paragraph is not None and len(texts) < count:
        texts.append(str(paragraph.Range.Text))
        paragraph = paragraph.Next()
    return texts


def _replace_table(wdoc: Any, number: int, xml: str) -> None:
    """Replace one table of the Word document by the table in ``xml``.

    Args:
        wdoc: The Word document.
        number: 1-based position of the table in ``Document.Tables``.
        xml: Flat OPC XML of a document holding just the new table
            (:func:`dlg.flatopc.table_to_flat`).
    """
    old = wdoc.Tables.Item(number)
    start = old.Range.Start
    before = _following_texts(wdoc, old.Range.End)
    old.Delete()
    wdoc.Range(start, start).InsertXML(xml)
    # The XML ends with the empty paragraph a document needs after a table. If Word keeps it,
    # everything after the table has moved down by one empty paragraph: remove that one again.
    new = wdoc.Tables.Item(number)
    after = _following_texts(wdoc, new.Range.End)
    if after and after[0] == "\r" and after != before and after[1:] == before[:len(after) - 1]:
        wdoc.Range(new.Range.End, new.Range.End).Paragraphs.First.Range.Delete()


def _read_properties(wdoc: Any) -> dict[str, tuple[str, str]]:
    """Read the ``DLG.*`` custom properties through Word's object model.

    Args:
        wdoc: The Word document.

    Returns:
        Name without the prefix → (``vt`` type, text), as in the .docx part.
    """
    values: dict[str, tuple[str, str]] = {}
    props = wdoc.CustomDocumentProperties
    for i in range(1, props.Count + 1):
        prop = props.Item(i)
        name = str(prop.Name)
        if not name.startswith(PREFIX):
            continue
        value = prop.Value
        if isinstance(value, datetime):
            # pywin32 returns dates as aware datetimes (or naive local time in old versions).
            stamp = value.astimezone(timezone.utc) if value.tzinfo else value.astimezone().astimezone(timezone.utc)
            values[name[len(PREFIX):]] = ("filetime", stamp.strftime(TIME_FORMAT))
        else:
            values[name[len(PREFIX):]] = ("lpwstr", str(value))
    return values


def _write_properties(wdoc: Any, values: dict[str, tuple[str, str]]) -> None:
    """Replace the ``DLG.*`` custom properties through Word's object model.

    Texts longer than Word's limit are left out rather than cut (a cut
    ``DLG.columns`` would be broken JSON): the reader then matches the
    columns by their header text.

    Args:
        wdoc: The Word document.
        values: From :func:`dlg.docmeta.info_properties`.
    """
    props = wdoc.CustomDocumentProperties
    # Collect first: deleting while counting up would skip properties.
    old = [str(props.Item(i).Name) for i in range(1, props.Count + 1)]
    for name in old:
        if name.startswith(PREFIX):
            props.Item(name).Delete()
    for name, (vt_type, text) in values.items():
        if vt_type == "filetime":
            stamp = datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)
            props.Add(PREFIX + name, False, _MSO_PROPERTY_DATE, stamp)
        elif len(text) <= MAX_PROPERTY_TEXT:
            props.Add(PREFIX + name, False, _MSO_PROPERTY_STRING, text)
