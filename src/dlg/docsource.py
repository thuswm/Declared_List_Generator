"""Where a declared list document comes from and goes back to.

Reading, reviewing and updating a declared list work on a *document source*
rather than a file path: the source opens the document as a python-docx
document and stores an updated one back. This keeps the table logic in one
place for every kind of source:

* :class:`FileSource` – a .docx file on disk (workflow 1). Storing it back
  makes a time-stamped backup and replaces the file safely.
* A Word source (0.8.0, Windows) – a document open in MS Word, e.g. checked
  out from a document system; it is read from and written into Word itself.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from docx import Document
from docx.document import Document as DocumentType

from dlg.docgen import backup_file, save_document
from dlg.docread import DocReadError


@runtime_checkable
class DocumentSource(Protocol):
    """A declared list document that can be opened and stored back.

    Attributes:
        kind: ``file`` or ``word`` (for the GUI and messages).
        name: Short name for messages, e.g. the file name.
        location: Full path or URL, identifying the document.
    """

    kind: str
    name: str
    location: str

    def open(self) -> DocumentType:
        """Return the document as a python-docx document.

        Raises:
            DocReadError: If the document cannot be read.
        """
        ...

    def write(self, doc: DocumentType) -> str:
        """Store an updated document back where it came from.

        Args:
            doc: The document returned by :meth:`open`, with its table replaced.

        Returns:
            Where a copy of the previous version was kept ('' if none).

        Raises:
            DocgenError: If it cannot be stored (``OutputLockedError`` when locked).
        """
        ...


class FileSource:
    """A declared list document stored as a .docx file.

    Args:
        path: The file.
        backup_dir: Folder for a copy of the previous version, made before the
            file is replaced by :meth:`write`; None for no backup.
    """

    kind = "file"

    def __init__(self, path: Path, backup_dir: Path | None = None) -> None:
        self.path = Path(path)
        self.backup_dir = backup_dir
        self.name = self.path.name
        self.location = str(self.path)

    def open(self) -> DocumentType:
        """Open the file.

        Returns:
            The document.

        Raises:
            DocReadError: If it is not a .docx file, is missing or cannot be read.
        """
        if self.path.suffix.lower() != ".docx":
            raise DocReadError(f"Not a Word document (.docx): {self.name}")
        if not self.path.is_file():
            raise DocReadError(f"Document not found: {self.path}")
        try:
            return Document(str(self.path))
        except Exception as exc:  # python-docx raises several types for bad packages
            raise DocReadError(f"Cannot read {self.name}: {exc}") from exc

    def write(self, doc: DocumentType) -> str:
        """Replace the file with the updated document, after a backup copy.

        The backup is made first, so a failed copy leaves the file unchanged.

        Args:
            doc: The updated document.

        Returns:
            The backup file ('' without a backup folder).

        Raises:
            DocgenError: If the backup or the file cannot be written
                (``OutputLockedError`` when the file is open in Word).
        """
        backup = backup_file(self.path, self.backup_dir) if self.backup_dir is not None else None
        save_document(doc, self.path)
        return str(backup) if backup else ""
