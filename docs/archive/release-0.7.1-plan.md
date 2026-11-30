# Declared List Generator – Release 0.7.1 plan (archived)

Archived at release 2026-11-30. Links are relative to the repo root:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Release 0.7.1 – Windows feedback fixes (approved 2026-11-30)
From the user's Windows test of 0.7.0 (`my_notes.md`). Branch `hotfix/0.7.1` from `main` → tag `v0.7.1` → merge into `release/0.8.0`. Each step: implement → test → tick → `docs/decisions.md`.
1. [x] **README / start script:** Windows setup uses `python -m venv .venv` instead of `py -3 -m venv` (also the hint in `start_dlg.bat`).
2. [x] **Browse dialog, missing path:** `list_folder` falls back to the nearest existing parent folder (else Home) instead of failing, and returns a note ("… not found, showing …") the dialog shows in place of the red error; Up and Go-to then work. Covers database, template, layout and output folder.
3. [x] **Open folder on Windows:** `explorer /select,<path>` opens *Documents* when its argument is quoted as a whole – `subprocess` quotes it when the path has spaces. Build the command line ourselves (`explorer /select,"<resolved path>"`); unit-test the exact command string.
4. [x] **Reading back a renamed ID column:** "The table in output.docx has no 'TC ID' column". Reproduce first (with the user's layout sheet + output.docx if possible). Then: the error lists the document's header texts; as a last fallback, find the ID column by its **contents** (the column whose cells are mostly known IDs) before giving up.
5. [x] **GUI column order follows the layout:** with a layout, the selection table shows the Word columns in layout order, then database columns that are not in the Word table. Without a layout: database order (unchanged).
6. [x] **Release:** CHANGELOG, version 0.7.1, tag `v0.7.1` (pre-release), merge into `release/0.8.0`, open checks → backlog.
