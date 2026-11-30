"""Tests for the folder listing used by the browse dialog."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from dlg.filebrowser import BrowseError, list_folder, roots


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """A folder with sub-folders, matching/non-matching and hidden files."""
    (tmp_path / "beta").mkdir()
    (tmp_path / "Alpha").mkdir()
    (tmp_path / ".hidden_dir").mkdir()
    for name in ("b.xlsx", "A.XLSX", "notes.txt", "~$b.xlsx", ".secret.xlsx", "c.xlsm"):
        (tmp_path / name).write_text("x")
    return tmp_path


def test_lists_folders_and_xlsx_files_sorted(tree: Path) -> None:
    """Folders and .xlsx files (any case) are listed, sorted case-insensitively; hidden/lock files are not."""
    listing = list_folder(tree)
    assert listing.path == str(tree.resolve())
    assert [d.name for d in listing.dirs] == ["Alpha", "beta"]
    assert [f.name for f in listing.files] == ["A.XLSX", "b.xlsx"]
    assert listing.files[1].path == str(tree.resolve() / "b.xlsx")
    assert listing.parent == str(tree.resolve().parent)


def test_folders_only(tree: Path) -> None:
    """With no extensions, only folders are listed (choosing an output folder)."""
    listing = list_folder(tree, ())
    assert listing.files == []
    assert len(listing.dirs) == 2


def test_file_path_lists_its_folder(tree: Path) -> None:
    """Opening at a file shows the folder containing it."""
    assert list_folder(tree / "b.xlsx").path == str(tree.resolve())


def test_empty_path_is_home() -> None:
    """No path means the home folder."""
    assert list_folder("").path == str(Path.home().resolve())


def test_root_has_no_parent() -> None:
    """At a file-system root there is no parent folder."""
    root = Path(Path.home().anchor)
    assert list_folder(root, ()).parent is None


def test_missing_folder_lists_nearest_existing_parent(tmp_path: Path) -> None:
    """A moved folder or file lists the closest existing parent with a note, so the user can navigate on."""
    (tmp_path / "a").mkdir()
    for missing in (tmp_path / "a" / "gone" / "deeper", tmp_path / "a" / "gone" / "old.docx"):
        listing = list_folder(missing, (".docx",))
        assert listing.path == str((tmp_path / "a").resolve())
        assert listing.parent == str(tmp_path.resolve())
        assert listing.note.startswith(f"Not found: {missing}.")


def test_existing_folder_has_no_note(tmp_path: Path) -> None:
    """The note is only set for a fallback."""
    assert list_folder(tmp_path).note == ""


def test_missing_drive_lists_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Without any existing parent (a disconnected drive) the home folder is listed."""
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    real_is_dir = Path.is_dir
    monkeypatch.setattr(Path, "is_dir", lambda self: self == tmp_path or (real_is_dir(self) and tmp_path in self.parents))
    listing = list_folder("/nowhere/at/all", ())
    assert listing.path == str(tmp_path.resolve())
    assert "Not found" in listing.note


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="POSIX permissions; root can read anything")
def test_unreadable_folder(tmp_path: Path) -> None:
    """A folder without read permission raises BrowseError."""
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        with pytest.raises(BrowseError, match="Cannot open"):
            list_folder(locked)
    finally:
        locked.chmod(0o755)


def test_roots_per_platform() -> None:
    """Home is always offered; '/' on Linux/macOS."""
    linux = roots("linux")
    assert [r.name for r in linux] == ["Home", "/"]
    assert linux[0].path == str(Path.home())
    assert roots("win32")[0].name == "Home"
