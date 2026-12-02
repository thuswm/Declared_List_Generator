# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.9.0` (2026-12-02, pre-release) – combined cells, modes (shared setup files, editor), drop-downs and defaults for input columns. Plan: [docs/archive/release-0.9.0-plan.md](docs/archive/release-0.9.0-plan.md).
- Earlier: `v0.8.0` (2026-12-02, documents open in Word), `v0.7.1`, `v0.7.0`, `v0.6.0`, `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the two lists below (0.8.0 needs real Word); older ones (0.7.1, 0.7.0, …) in the [backlog](docs/backlog.md). *Open folder* confirmed working (2026-12-02).
- **Next step:** no release planned. Wait for the Windows results, then plan the next release from them and the [backlog](docs/backlog.md) (e.g. the WYSIWYG layout editor).

## Your checks on Windows (0.9.0)
Checked here in a headless Firefox. Tick or note findings in `my_notes.md`.
- [ ] **First:** on `main`, `git pull`, then `.venv\Scripts\pip install -e ".[dev]"` (installs `pywin32` for 0.8.0); `start_dlg.bat`; header shows v0.9.0.
- [ ] Without a modes folder nothing changed: no *Mode* in the header, your database and sessions as before.
- [ ] Settings → *Modes folder* = the project's `modes` folder → header shows *Mode*; choose **Example**: items reload, the Settings note names what it sets; back to *No mode*.
- [ ] *Edit modes…*: *New mode* with your own database/layout (also a relative path such as `..\data\x.xlsx`), *Read input columns*, options + *Only these* + a default, *Save*; *Save as…* under another name (and the "replace?" question).
- [ ] With that mode: an input column with *Only these* is a drop-down in selected rows; selecting an item fills the default; a value typed before (without the mode) is red with ⚠; options without *Only these* appear as suggestions; the export has the values.
- [ ] Save a session in a mode, switch to *No mode*, load it → notice. A broken mode file (e.g. a typo in the JSON) → warning, your own settings used.
- [ ] A modes folder on the network drive, used from two computers (if possible).
- [ ] Combined cells: `Name + Description` (spaces around `+`) in a mapping cell of your layout: both values in one Word cell, one per line; parts side by side in the browser; *Check Word table…*, *Review…* on the export.

## Your checks on Windows (0.8.0, real Word)
Tested here with a fake Word only. Tick or note findings in `my_notes.md`.
- [ ] *Open from Word…* is shown. With Word closed: "Word is not running". With Word open: lists local files and a checked-out document (URL); read-only ones marked.
- [ ] Open a DLG export from Word: selection, typed values, configuration name; *Editing: … (in Word)*; tooltip shows the export date.
- [ ] *Update in Word*: only DLG's table changes; the table keeps its Alt Text title, widths, repeating header rows and rotated text.
- [ ] No extra empty paragraph after the table.
- [ ] File → Info → Properties → Advanced → Custom: `DLG.…` updated.
- [ ] **One** Ctrl+Z reverts table and properties (Undo list: "DLG: update declared list"); the document stays unsaved.
- [ ] Read-only document (not checked out) → "check it out" message. Close the document in Word, then Update → "no longer open in Word".
- [ ] *Review…* and *Save as new file* on a Word document.
- [ ] Track Changes on: what happens (are the revisions acceptable?).
