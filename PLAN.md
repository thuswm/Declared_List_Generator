# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.8.0` (2026-12-02, pre-release) – documents open in MS Word (*Open from Word…*, *Update in Word*). Tested with a fake Word only. Plan: [docs/archive/release-0.8.0-plan.md](docs/archive/release-0.8.0-plan.md).
- Earlier: `v0.7.1` (2026-11-30), `v0.7.0` (2026-11-29), `v0.6.0` (2026-11-29), `v0.5.0` (2026-11-24) – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the list below; older ones (0.7.1, 0.7.0, …) in the [backlog](docs/backlog.md). *Open folder* confirmed working (2026-12-02).
- **Next step:** 0.9.0 step 5 (release: CHANGELOG, example mode file, version 0.9.0, tag). Steps 1–4 are done.

## Your checks on Windows (0.8.0, real Word)
Tested here with a fake Word only. Tick or note findings in `my_notes.md`.
- [ ] `git pull`, then `.venv\Scripts\pip install -e ".[dev]"` (installs `pywin32`); `start_dlg.bat`; header shows v0.8.0.
- [ ] *Open from Word…* is shown. With Word closed: "Word is not running". With Word open: lists local files and a checked-out document (URL); read-only ones marked.
- [ ] Open a DLG export from Word: selection, typed values, configuration name; *Editing: … (in Word)*; tooltip shows the export date.
- [ ] *Update in Word*: only DLG's table changes; the table keeps its Alt Text title, widths, repeating header rows and rotated text.
- [ ] No extra empty paragraph after the table.
- [ ] File → Info → Properties → Advanced → Custom: `DLG.…` updated.
- [ ] **One** Ctrl+Z reverts table and properties (Undo list: "DLG: update declared list"); the document stays unsaved.
- [ ] Read-only document (not checked out) → "check it out" message. Close the document in Word, then Update → "no longer open in Word".
- [ ] *Review…* and *Save as new file* on a Word document.
- [ ] Track Changes on: what happens (are the revisions acceptable?).
- [ ] *Optional, branch `release/0.9.0`:* modes – Settings → *Modes folder* (e.g. a network folder), *Edit modes…* → new mode with a database/layout, *Read input columns*, save; choose it under **Mode** in the header (items reload), back to *No mode*; save a session in a mode and load it without one (notice). Give an input column options + *Only these* + a default: drop-down, default on selecting, a typed-before value marked red; options without *Only these* as suggestions.
- [ ] *Optional, branch `release/0.9.0`:* combined cells – write `Name + Description` (spaces around `+`) in a mapping cell of your layout: both values in one Word cell, one per line; parts side by side in the browser; *Check Word table…*, *Review…* on the export.

## Release 0.9.0 – plan (from the 0.7.1 feedback, approved 2026-12-02)
Started after the 0.8.0 release (user's choice, 2026-12-02). Design choices: [decisions](docs/decisions.md) 2026-12-02.
1. [x] **Combined cells:** a layout mapping cell `Name + Description` puts both database values into one Word cell, one value per line; empty values are skipped. Applies to database columns only: an ID or `*` column in a combination is an error. Review compares the joined text, `DLG.columns` records the combination, and the GUI shows the parts next to each other.
2. [x] **Mode files (backend):** `dlg/modes.py`. A JSON mode file (with `schema_version`) holds the setup for one task: database, ID column, template, layout file + sheet, session library folders, and per input column: options, *only these values*, default. Relative paths resolve against the mode file's folder, so a mode can be shared on a network drive. An empty field falls back to the personal setting. `config.toml` gets `modes_dir` and `active_mode`. Without a mode, DLG works as it does today.
3. [x] **Mode switcher + editor (GUI):** the active mode is shown in the header, chosen from the modes folder, or *No mode*. Switching reloads the database and layout. A mode is edited, created and saved (*Save as*) in a Settings-like view; it lists the layout's input columns for their options and defaults. Session files record the mode name (session schema v3); loading a session made with another mode shows a notice.
4. [x] **Pull-downs + defaults:** an input cell with options becomes a drop-down (*only these values*) or a text field with suggestions. The default is filled in when an item is selected, and it is stored as a normal value, so the export does not need the mode. A value outside a strict list (from an old session or an opened document) is kept, but it gets a warning mark.
5. [ ] **Release:** README + CHANGELOG, an example mode file, version 0.9.0, tag, archive this plan.

