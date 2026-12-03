# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.12.0` (2026-12-03, pre-release) – help text and images for input columns. Plan: [docs/archive/release-0.12.0-plan.md](docs/archive/release-0.12.0-plan.md).
- Earlier: `v0.11.0` (ribbon tabs, status line, Settings/Mode/Session split), `v0.10.0` (table layout editor), `v0.9.0` (modes, combined cells, drop-downs), `v0.8.0` (documents open in Word), `v0.7.1`, `v0.7.0`, `v0.6.0`, `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the five lists below (0.8.0 needs real Word); older ones (0.7.1, 0.7.0, …) in the [backlog](docs/backlog.md). *Open folder* confirmed working (2026-12-02).
- **Next step:** no release planned. Wait for your Windows results (0.12.0 and 0.11.0 first), then plan the next release from them and the [backlog](docs/backlog.md).

## Your checks on Windows (0.12.0)
Checked here in a headless Firefox. First: on `main`, `git pull`, `start_dlg.bat`; header shows v0.12.0. Do the 0.11.0 list too (same session is fine).
- [ ] Mode **Example**: *Serial number* and *Checked by* have **ⓘ**; it opens the help next to the table, ✕ or ⓘ again closes it.
- [ ] Your own mode: *Edit mode…* → *Help* column of an input column: type a help text, **Add image…** a snapshot from a `help` folder inside your modes folder (stored as `help/….png`), *Save*.
- [ ] ⓘ shows text and image; click the image → full size, click/Esc closes; the panel stays open while you type in a selected row and switches to another column with help when you click into it.
- [ ] Rename or move an image file → the panel shows "⚠ Image not found"; ✕ in the editor removes it from the help.
- [ ] Modes folder on the network drive: the images show on both computers (if possible).
- [ ] Is the help panel wide enough for your code tables? (→ `my_notes.md`)

## Your checks on Windows (0.11.0)
Checked here in a headless Firefox. First: on `main`, `git pull`, `.venv\Scripts\pip install -e ".[dev]"`, `start_dlg.bat`; header shows v0.11.0. **Note for the older lists below:** since 0.11.0 the mode picker and *Edit mode…* are in the **Mode** tab, and database / template / layout / font size / empty input cells are under Mode → **Your own setup…** (not in Settings).
- [ ] Ribbon: *Session* / *Mode* / *Settings* open and switch; clicking the open tab folds it; after F5 the last tab is open again; the item table gets taller when folded.
- [ ] Status line: mode, session (● after a change, gone after *Save*), document (after *Open document…*), database with its date.
- [ ] Settings shows only modes folder, My sessions, Shared library, output folder, age warning. Change *Shared library* there → the session library uses it (and *Change folder…* in the library updates the field).
- [ ] Mode tab with **Example**: the summary says `mode "Example"` for database, template, Word table; `your own` for font size and empty input cells. With *No mode*: all `your own`.
- [ ] *Your own setup…*: change the font size, *Save* → dialog closes, summary and export use it.
- [ ] *Edit mode…* on your own mode: set *Table font size* and *Empty input cells* = *Write the text below* + a text; *Save* → summary says `mode "…"`; export → Word has that size and text. The mode file still opens in DLG 0.10.0 (optional).
- [ ] *New mode…* opens the editor on a new mode.
- [ ] Save a session in a mode, switch to *No mode*, load it → notice with **Switch to mode "…"** → items of that mode's database selected, no ●. Session tab → *Stored in* shows the file.
- [ ] Is the page less cluttered now? What should move or go? (→ `my_notes.md`)

## Your checks on Windows (0.10.0)
Checked here in a headless Firefox. Do the *First* step of the 0.9.0 list first (`git pull` on `main`, `pip install`), header shows v0.10.0.
- [ ] Choose mode **Example** (modes folder = the project's `modes`): the Word table has two header levels and *Designation* = Name and Description in one cell; export and look at it in Word.
- [ ] *Edit modes…* → your own mode → *Edit table layout…* → **Import from Excel** (your real layout sheet): the view shows your columns and header; *Save*; export → the Word table is the same as with the sheet.
- [ ] Columns: change a source, make a combined cell (*+ part*, ◀, ✕), an input column, a blank one; widths; move (◀ ▶; moving out of a merged header cell is refused), remove, *+ Add column*.
- [ ] Header: select (click, Shift+click a block), type text with a line break, *Merge* / *Split*, alignment, rotation, *+ Level above/below*, *Remove level*, level height; export and compare in Word (merges, rotated text, heights).
- [ ] *Close* with unsaved changes asks; *Remove layout* goes back to the sheet; a mode without a layout still opens in DLG 0.9.0 if you have it somewhere (optional).
- [ ] Is the editor easier than the Excel sheet for your real layout? What is missing? (→ `my_notes.md`)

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
