# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.7.1` (2026-11-30, pre-release) – fixes from the user's Windows test of 0.7.0. Plan: [docs/archive/release-0.7.1-plan.md](docs/archive/release-0.7.1-plan.md).
- Earlier: `v0.7.0` (2026-11-29, pre-release), `v0.6.0` (2026-11-29, pre-release), `v0.5.0` (2026-11-24, pre-release), `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** user tries 0.7.1 on Windows (browse with a missing path, Open folder with spaces in the path, reopening the export that failed, column order), plus the remaining 0.7.0/0.6.0/older checks. See [backlog](docs/backlog.md).
- **Next step:** 0.8.0 step 3 (Word backend); 0.7.1 is merged into `release/0.8.0`.

## Release 0.8.0 – plan (approved 2026-11-29)
Checked-out documents: the declared list document is open (and locked) in MS Word, checked out from any document system, local file or URL. User's choices (2026-11-29): DLG must not depend on the document system; **Open from Word…** lists the documents open in Word; DLG changes the document **in Word and leaves it unsaved**: you review, save and check it in (Word's Undo reverts the change, so no backup file); `pywin32` approved as a **Windows-only** dependency. Each step: implement → test → tick here → log decisions in `docs/decisions.md`.
1. [x] **Document backend layer** (Linux-testable): read, update and review work on a *document source* instead of a file path. Today's file behaviour becomes the file backend, unchanged for the user: the table update is split into an in-memory step (replace the table in an opened document) and a *save* step (file: backup + safe save). A Word backend can then plug in at one place.
2. [x] **Flat OPC conversion** (Linux-testable): Word hands out a document as one XML string (`WordOpenXML`, "flat OPC") and takes XML back (`Range.InsertXML`). Convert flat OPC ↔ .docx in memory (standard library only), so the existing python-docx reading, review and table building are reused unchanged.
3. [ ] **Word backend** (Windows, `pywin32`; tested on Linux with a fake Word object, for real only by the user): list open documents (name, location: path or URL, read-only flag); read one via `WordOpenXML`; update by finding DLG's table (Table Title "Declared list (DLG)", else the reader's choice), replacing it via `InsertXML` with the new table, and writing the `DLG.*` custom properties via `CustomDocumentProperties`, all as **one Undo step** ("DLG: update declared list"). The document is not saved. COM is initialised per request thread. Gotchas to check in real Word: an extra empty paragraph after `InsertXML`, read-only documents (not checked out) → clear message.
4. [ ] **GUI:** *Open from Word…* (only shown when Word and `pywin32` are available) lists the open documents; opening works as *Open document…* (selection, values, names). The panel shows *Editing: <name> (in Word)*; the export button reads *Update in Word*; status: "Updated in Word – review, save and check it in." *Review…* works on it too. *Save as new file* writes a copy to the output folder. A document closed in Word meanwhile → clear message.
5. [ ] **Release:** README (workflow 2: checked-out documents) + CHANGELOG, version 0.8.0, `pywin32; sys_platform == "win32"` in `pyproject.toml`, tag `v0.8.0` (pre-release), archive this plan, open checks → backlog.
