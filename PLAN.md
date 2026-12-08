# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.12.0` (2026-12-03, pre-release) – help text and images for input columns. Plan: [docs/archive/release-0.12.0-plan.md](docs/archive/release-0.12.0-plan.md).
- Earlier: `v0.11.0` … `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Windows checks:** 0.12.0, 0.11.0, 0.10.0, 0.9.0 and 0.8.0 (real Word) **all passed** (user, 2026-12-04). Older open checks (0.7.1, 0.7.0, …) are in the [backlog](docs/backlog.md).
- **Next step:** step 7 (release: README, CHANGELOG, version 0.13.0, tag, archive, your checks, push) on branch `release/0.13.0`.

## Release 0.13.0 – plan: safer selecting, floating help, mode folders (approved 2026-12-04)
From your 0.12.0 feedback. Each step: implement → test → tick → `docs/decisions.md`.
1. [x] **Undo / redo in the item table:** *Undo* / *Redo* buttons (next to the table) and Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z) outside text boxes. Covers selecting/unselecting (single rows, select-all, clear) and typed values (one step per edited cell, not per key). History lives in the page, up to 100 steps; it is cleared when a session or document is loaded or a new session started (undoing into another session would be confusing). Undo after *Save* marks the session as changed again (●).
2. [x] **Select-all asks first:** the header tick box asks "Select N items?" / "Unselect N items?" when it would change more than 5 rows (the message names the filter if one is active). With Undo from step 1 a slip can be reverted anyway.
3. [x] **Help slides in from the right:** the help panel becomes a drawer that slides in over the right side of the screen instead of taking width from the table. When the cell you are typing in would be hidden, the table scrolls sideways so it stays left of the drawer; if it is the last column and cannot scroll far enough, the drawer opens on the left instead. Width can be dragged at its edge and is remembered (answers the "wide enough for code tables?" question). ✕, ⓘ and Esc close it; it still follows the focused column.
4. [x] **Readable column names:** the table editor's *Database column(s) / name* becomes two columns: **Database column(s)** (the pick list, for database and combined columns) and **Name** (free text). DLG's item table shows the name as heading (tooltip: the database column(s)); without a name, the database column as today. *Start with all database columns* and *+ Add column* fill new header cells with the name. Input columns: the name is the input's name (as now). Stored as `name` in the layout column; older DLGs ignore it. *(Done: parts of a combined column are headed "Name (part)" in DLG, as DLG shows them as separate columns.)*
5. [x] **Each mode in its own folder:** `modes/<Name>/mode.json` with its help images in `modes/<Name>/help/`. The mode's name is the folder name. Relative paths in the mode (database, template, images) are read from the mode's folder. Old single files `modes/<Name>.json` still work; the mode editor offers **Move into own folder** (moves the file, copies the help images it names from the modes folder into `<Name>/help/`, rewrites relative paths so they still point to the same files). *Add image…* copies a picked image from outside the mode folder into its `help/` (asks first). The example mode moves to `modes/Example/`. Note: DLG 0.12.0 and older do not see modes in folders.
6. [x] **Rename a mode:** *Rename…* in the mode editor renames the folder (or old single file); refuses a name that exists or is not allowed. If it is the active mode, DLG stays in it under the new name. The mode file keeps its former names (`former_names`), so sessions saved under the old name still find it (no "mode missing" notice).
7. [ ] **Release:** README, CHANGELOG, version 0.13.0, tag, archive this plan, your checks here, push.

Assumptions (say if wrong): Undo is for the item table only (the layout and mode editors have their own *Close* without saving); sessions saved in a mode still go to My sessions / Shared library, not into the mode folder (your choice, 2026-12-04).
