# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.10.0` (2026-12-02, pre-release) – table layout editor; the layout is saved in the mode file. Plan: [docs/archive/release-0.10.0-plan.md](docs/archive/release-0.10.0-plan.md).
- Earlier: `v0.9.0` (modes, combined cells, drop-downs), `v0.8.0` (documents open in Word), `v0.7.1`, `v0.7.0`, `v0.6.0`, `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the three lists below (0.8.0 needs real Word); older ones (0.7.1, 0.7.0, …) in the [backlog](docs/backlog.md). *Open folder* confirmed working (2026-12-02).
- **Next step:** 0.11.0 step 3 (Mode tab: summary, editor for the own setup, font size and empty-cell text in modes).

## Release 0.11.0 – plan: ribbon and a clear Settings / Mode / Session split (approved 2026-12-03)
From your 0.10.0 notes: Settings and mode settings overlap, and the page is cluttered. Your choices (2026-12-03): GUI first, coded cells next (0.12.0, [backlog](docs/backlog.md)); a slim ribbon with **tabs** and a status line that is always visible. Rule: **Settings** = how *you* use the tool, **Mode** = how the *document* is built, **Session** = *this* declared list. Each step: implement → test (pytest, JS tests, headless Firefox) → tick → `docs/decisions.md`.
1. [x] **Ribbon shell:** the header becomes `[Session] [Mode] [Settings]` tabs plus a status line (*Mode: … · Session: … (unsaved ●) · Document: … · database date*) and *Exit*. A tab click opens its group under the tabs, and a second click folds it. The open tab is remembered in the browser. The search/selection/export bar and the item table stay below, so the table gets the freed space. Controls only move; their behaviour stays the same.
2. [x] **Settings tab = general only:** modes folder, output folder, database age warning, and the session folders (*My sessions*, *Shared library*; today only in the library dialog). *Save settings* as now.
3. [ ] **Mode tab = everything that builds the document:** mode picker; a short summary of what is in use (database + date, ID column, template, table layout, input columns); *Edit mode…*, *New…*, *Save as…*, *Edit table layout…*. **No mode** works the same way: *Edit…* opens the same editor for your personal setup (database, ID column, template, layout file/sheet) that lives in `config.toml` today. Table font size and *Empty input cells* text move here too, and a mode can set them (mode file stays readable by 0.10.0; to be checked).
4. [ ] **Session tab = this declared list:** name, configuration, *Save* / *Save to…* / *Library…*, *Open document…* / *Open from Word…* / *Review…* / *Close document*, and where the session or document is stored. A session already records its mode. Loading one saved in another mode now offers **Switch to mode 'X'** instead of only a notice.
5. [ ] **Release:** README (new layout, screenshot text), CHANGELOG, version 0.11.0, tag, archive this plan, add your checks here, push.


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
