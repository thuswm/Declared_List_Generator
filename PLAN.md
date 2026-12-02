# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.9.0` (2026-12-02, pre-release) – combined cells, modes (shared setup files, editor), drop-downs and defaults for input columns. Plan: [docs/archive/release-0.9.0-plan.md](docs/archive/release-0.9.0-plan.md).
- Earlier: `v0.8.0` (2026-12-02, documents open in Word), `v0.7.1`, `v0.7.0`, `v0.6.0`, `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the two lists below (0.8.0 needs real Word); older ones (0.7.1, 0.7.0, …) in the [backlog](docs/backlog.md). *Open folder* confirmed working (2026-12-02).
- **Next step:** 0.10.0 step 4 (editor view: header levels, cell text, merge/split, alignment, rotation, row heights) on `release/0.10.0`. Steps 1–3 done.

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

## Release 0.10.0 – plan: table layout editor (approved 2026-12-02)
The Excel layout sheet has become too complicated for multi-level headers, merges and mapping quirks. User's choices (2026-12-02): an editor in DLG; the layout is saved **in the mode file** (JSON), only modes use it; Excel layouts **keep working** (No mode, older setups) and can be **imported** once; the editor is its **own large view**, opened from *Edit modes…*. The export, *Review…*, reading documents back and *Check Word table…* already work on DLG's internal table description, not on Excel, so they stay unchanged. Each step: implement → test → tick → `docs/decisions.md`.
1. [x] **Layout in the mode file (backend):** mode format version 2 adds `layout`: the Word columns in order, each mapped to a database column, a combination of columns (one per line), an input column (typed in DLG) or blank, with a relative width; the header rows as cells with text, position, spans (merges), alignment and rotation; optional header row heights. Validated (cells cover the header grid exactly, no overlaps). It becomes the same internal layout an Excel sheet gives; a mode's `layout` wins over any layout file/sheet. Version 1 mode files still load. A mapped column the database no longer has → blank column + warning (as today).
2. [x] **Import from Excel:** turn an existing layout sheet (layout file + sheet, or the mode's database) into that `layout`, with the usual warnings, so current layouts carry over. Button in the editor.
3. [x] **Editor view – columns and mapping:** a full-page *Table layout* view from *Edit modes…*. Columns: add, remove, move left/right; per column choose the source from the database's columns (several = combined, order adjustable), an input column (name), or blank; width. A live preview of the Word table (as *Check Word table…*: widths in % and cm, font sizes).
4. [ ] **Editor view – header:** header levels (add/remove rows), type cell text (line breaks allowed), select a rectangle of cells → *Merge* / *Split*, horizontal and vertical alignment, rotation (±90°), row height. *Save* stores the layout in the mode (with the mode's other fields); *Cancel*.
5. [ ] **Release:** README (layout editor; Excel sheet as the alternative), layout guide, CHANGELOG, the example mode gets a layout, version 0.10.0, tag, archive this plan, checks in this file, push.
