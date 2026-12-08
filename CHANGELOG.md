# Changelog

Format: one entry per release, newest first. Versioning: [SemVer](https://semver.org/).

## [0.13.0] – 2026-12-08
Safer selecting, help in a drawer, readable column names and modes in their own folders (from the user's 0.12.0 feedback). Checked here in a headless Firefox; not yet tried on Windows.
- **Undo / redo** in the item table: buttons next to *Clear selection* and Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z) outside text boxes, for selecting, unselecting, *Clear selection* and typed values (one step per cell), up to 100 steps.
- **The select-all box asks** before selecting or unselecting more than 5 rows, naming the active filter.
- **Help in a drawer:** the help of an input column slides in over the right side of the window instead of taking width from the table. The table scrolls so the cell you fill in stays visible; for the last columns the drawer opens on the left. Its width can be dragged and is remembered; Esc closes it.
- **Readable column names:** the table layout editor has separate *Database column(s)* and **Name** columns. The name is DLG's heading for the column (combined parts: *Name (part)*) and the default Word header text; stored as `name` in the mode's layout, left out when empty.
- **Each mode in its own folder:** `modes/<Name>/mode.json` with help images in `<Name>/help/`; relative paths count from the mode's folder. Old single-file modes still work; **Move into own folder** converts one. *Save as…* gives the copy its own folder and images; *Add image…* copies an image from elsewhere into the mode's `help/` (asks first). The example mode is now `modes/Example/mode.json`. **DLG 0.12.0 and older do not see modes in folders.**
- **Rename a mode** (*Rename…* in the mode editor): the old name is kept in `former_names`, so sessions and settings that use it still find the mode.
- Fix: at about 1000 px the page could get wider than the window; now only the table scrolls sideways.
- Mode format version unchanged (2; new fields are left out when unused and ignored by older DLGs). Session files unchanged (`schema_version` 3).

## [0.12.0] – 2026-12-03
Help for input columns (from the user's 0.10.0 notes, simplified on 2026-12-03: help instead of a code builder). Checked here in a headless Firefox; not yet tried on Windows.
- **Help text and images per input column:** in the mode editor's new *Help* column, a mode can give an input column a help text and images, e.g. a table of the codes that go into it. *Add image…* lists image files (.png, .jpg, .gif, .svg, .webp) and stores an image inside the modes folder relative to it, so the help travels with a shared modes folder.
- **ⓘ in the column header** opens the help next to the item table. It stays open while you type, switches to the column you are filling in (if it has help), and shows images full size on a click. A missing image is named with ⚠. Values are not checked against the help.
- The example mode has short help texts. Mode files without help are written as before; older DLGs ignore the help (mode format unchanged). Session files unchanged (`schema_version` 3).

## [0.11.0] – 2026-12-03
A tidier page with a clear split between Settings, Mode and Session (from the user's 0.10.0 feedback). Checked here in a headless Firefox; not yet tried on Windows.
- **Ribbon:** three tabs at the top – **Session**, **Mode**, **Settings** – each open a group of controls; clicking the open tab folds it away and the item table gets the space. The open tab is remembered. A **status line** always shows the mode, the session (● = unsaved changes), the document being edited and the item database with its date.
- **Settings** now holds only how you work with DLG: modes folder, *My sessions* and *Shared library* folders (new here), output folder, database age warning.
- **Mode** tab: the mode picker, *Edit mode…*, *New mode…*, and a **summary** of what builds the document now (database, ID column, template, Word table, font size, empty input cells, input columns), each marked as coming from the mode or your own. Your own database, template, layout, font size and empty-cell setting moved to **Your own setup…** (used with *No mode* and where the mode leaves a field empty).
- **Modes can set the table font size and the empty input cells** (write a text, or leave empty). Unset, they are left out of the mode file, so older DLGs read it as before.
- **Session** tab: *Stored in* shows the session's file. Loading a session saved with another mode offers **Switch to mode "X"**, which also selects the items only that mode's database has.
- Fix: the export, the empty-cell count, the font hint of *Check Word table…* and opening documents used your own font size and empty-cell text even when a mode was in use (it could not set them before, so nothing changed in practice). Session files unchanged (`schema_version` 3), mode format unchanged.

## [0.10.0] – 2026-12-02
The Word table layout can be made in DLG instead of an Excel sheet. Checked here in a headless Firefox; not yet tried on Windows.
- **Table layout editor** (*Edit modes…* → *Edit table layout…*): a large view to set the Word columns – each a database column, a combined cell (several columns, one per line), an input column or blank, with a relative width – and the header: cell text with line breaks, header levels, merge and split, alignment, rotation (±90°) and row heights. The editable header is the preview; the table's width in cm and any warnings are shown below it.
- The layout is saved **in the mode file** (JSON, mode format version 2) and wins over a layout file or sheet. Without a mode, or in a mode without a layout, the Excel layout sheet works as before.
- **Import from Excel** takes over an existing layout sheet (the mode's, or another workbook's) unchanged: the exported Word table is identical. *Start with all database columns* begins from scratch.
- Merged header cells stay consistent: a column added inside a merge widens it, moving a column out of a merge is refused; a column's header cell follows its source unless you wrote other text.
- Messages about a mode's layout name the column ("column 3") instead of an Excel cell.
- The example mode (`modes/Example.json`) now has a two-level layout made in DLG with a combined cell. A mode without a layout is still written as version 1, so DLG 0.9.0 can read it. Session files unchanged (`schema_version` 3).

## [0.9.0] – 2026-12-02
From the user's 0.7.1 feedback. Checked here in a headless Firefox; not yet tried on Windows.
- **Combined cells:** `Name + Description` (spaces around the `+`) in a mapping cell of the layout sheet puts the values of several database columns into one Word cell, one per line; empty values are skipped. The browser shows the parts side by side; *Review…* and reading documents back use the combined text. Only plain database columns can be combined (not the ID or input columns).
- **Modes:** a mode file (JSON, in a shared *Modes folder* set in Settings) holds the setup for one kind of declared list: item database, ID column, template, layout file and sheet, session folders, and options for input columns. Choose the mode in the page header (*No mode* = your own settings, as before); empty fields fall back to your own settings. Relative paths count from the modes folder, so it can live on a network drive. A broken mode file does not stop DLG: your own settings are used, with a warning.
- **Edit modes…** creates and changes modes in DLG: the fields, *Read input columns* (from the mode's database and layout), and per input column its options, *Only these* and a default. *Save* / *Save as…*.
- **Drop-downs and defaults:** an input column with *Only these* is a drop-down in selected rows; other options are suggestions. Selecting an item fills in the mode's defaults (as normal values, so documents do not depend on the mode). A value outside a strict list is kept but shown in red.
- Session files record the mode (`schema_version` 3; older files load as before). Loading a session saved with another mode shows a notice.
- Example mode: `modes/Example.json` (set *Modes folder* to the project's `modes` folder to try it). New `config.toml` keys `modes_dir` and `active_mode` (empty by default: nothing changes until you choose a modes folder).

## [0.8.0] – 2026-12-02
Checked-out documents: work on a declared list document that is open in MS Word. Tested with a stand-in for Word only; not yet tried in real Word.
- **Open from Word…** (Session panel, Windows with `pywin32`) lists the documents open in Word – local files and documents checked out from a document system or SharePoint (path or URL) – and opens one like *Open document…*: selection, typed values, configuration and session name. The panel shows *Editing: <name> (in Word)*.
- **Update in Word** puts the new table and DLG's document properties into the document in Word, as one Undo step ("DLG: update declared list"), and leaves it **unsaved**: review, save and check it in yourself. No backup file (Word's Undo reverts the change). Only DLG's table is replaced; the rest of the document is not touched.
- **Review…** and **Save as new file** work on a document open in Word too.
- Clear messages when Word is not running, the document was closed in Word, it is read-only (not checked out), or its tables changed in Word during the update.
- New dependency on Windows only: `pywin32` (installed by `pip install -e .`). Linux/macOS unchanged. Session files unchanged (`schema_version` 2).

## [0.7.1] – 2026-11-30
Fixes from the user's Windows test of 0.7.0.
- **Browse dialog:** a database, template, layout or output folder that no longer exists opens the dialog at the nearest existing folder (or Home) with a note, instead of "Folder not found" with no way to navigate away.
- **Open folder** on Windows shows the document in its folder; it opened *Documents* when the path contained spaces.
- **Open document… / Review…:** if no header identifies the ID column (e.g. the layout renamed it after the export), the column holding known IDs is used, with a warning. Otherwise the error now lists the table's headers.
- **Column order:** with a table layout, the selection table shows the columns in the Word table's order; database columns not in Word follow (the ID column stays first).
- README / `start_dlg.bat`: Windows setup uses `python -m venv .venv`. Session files unchanged (`schema_version` 2).

## [0.7.0] – 2026-11-29
Open, update and review an existing declared list document. Started before the 0.6.0 Windows check; not yet tried on Windows or in real Word.
- **Exports carry DLG information:** hidden custom document properties (Word: File → Info → Properties → Advanced → Custom, `DLG.…`: version, session, configuration, database, ID column, layout, Word columns, export time) and the table title "Declared list (DLG)" in its Alt Text. Nothing visible changes; the template's own custom properties are kept.
- **Open document…** (Session panel) reads a document back in: its items become the selection, input column values the typed values (`TBD` cells count as empty), the recorded configuration and session name fill the fields. Documents from before 0.7.0 open too (table found by the ID column). The panel shows *Editing: <file>* with *Close document*.
- **Update in place:** with a document open, the export button reads *Update <file>*: the new table replaces the old one where it was, everything else in the document stays, and the previous version is copied to `<output folder>/backups/` first. *Save as new file* writes the updated document to the output folder instead. The configuration name in the body text is not changed (a reminder appears if it was).
- **Review…** compares a document's table with the database: rows OK / different / not in the database / listed twice, differing cells as *document → database*. Typed and blank columns are not compared.
- *Open document* / *Open folder* also work for an updated document outside the output folder (only documents this session opened or wrote).
- Fix: a Windows line ending in a database value gave two line breaks (an empty line) in the Word cell. Session files unchanged (`schema_version` 2).

## [0.6.0] – 2026-11-29
Changes from the user's test of the 0.5.0 pre-release. Not yet tried on Windows or in real Word.
- **Header alignment follows Excel:** each Word header cell gets the horizontal and vertical alignment of its layout cell (top-left cell for merges; *General* = left, Excel's default vertical = bottom). Rotated text is placed where Excel shows it. Replaces "merged = centred, others = left". A merge without *Merge & Center* is now left-aligned, as in Excel. The example layout centres its headers.
- **Layout guide:** a new page (*How the Excel layout maps to Word*, linked from *Check Word table…* and the README) explains width scaling, row heights, what carries over and what is ignored. Tip: use the same font size in the layout sheet as in the Word table.
- *Check Word table…* shows the **table width in Excel and in Word** (cm, with the scale factor) and **both font sizes**, with a hint when the font sizes differ.
- **Database age warning:** new setting `max_database_age_days` (Settings → *Database age warning*, default 3, 0 = off). An item database file older than that gives a banner and a note in the export summary; exporting still works. Settings shows the database file's date.
- Repository history: all commits and tags now use the GitHub noreply e-mail address (history rewritten, so commit hashes changed; re-clone or reset other clones). Session files unchanged (`schema_version` 2).

## [0.5.0] – 2026-11-24
Changes from the user's test of the 0.4.0 pre-release. Not yet tried on Windows or in real Word.
- **`\blank` marks a blank Word column** in the layout sheet's mapping row (any case, as often as needed). `-` still works, as do dashes such as `–` that autocorrect puts in its place (likely cause of "`-` does not work" in 0.4.0).
- **ID column pick list:** Settings → *ID column* lists the headers of the chosen item database (also before saving); typing stays possible if the file cannot be read.
- **Open buttons in Settings** for the item database, Word template, table layout and output folder: open the saved file in Excel/Word (folder in the file manager) while adjusting the layout or template.
- **Rotated header text:** header cells turned ±90° in the layout sheet (Format Cells → Orientation) are rotated in Word, with a header row height from Excel or estimated to fit; shown rotated in *Check Word table…*.
- *Check Word table…* shows each column's **share of the table width**; README explains that layout column widths are relative and the table fills the page width.
- Header cell properties are now written in the order the Word file format requires (shading was out of order; Word tolerated it). Session files unchanged (`schema_version` 2).

## [0.4.0] – 2026-11-20
Changes from the Windows test of 0.3.0, plus four smaller additions. Not yet tried on Windows.
- **Blank Word columns instead of layout errors:** an empty cell in the layout sheet's mapping row, or a name the database lacks, now gives an empty Word column and a **warning** (status bar, ⚠ on the "Word table" label) instead of stopping. A **`-`** in the mapping row is a blank column on purpose (no warning, also at the table edge).
- **Lenient column names:** mapping names match database columns ignoring case and extra spaces, with a warning. Ambiguous matches and two names on one column are errors.
- **"TBD" for empty input cells:** new settings `mark_empty_inputs` / `empty_input_text` (Settings → *Empty input cells*) write a text such as `TBD` into empty cells of input (`*`) columns in Word.
- **Export summary:** after every export the status lists the empty input cells per column.
- **Check Word table…:** a dialog shows the Word header as it will be exported (merges, widths, column sources) plus layout warnings, before opening Word.
- **ISO dates** (`YYYY-MM-DD HH:MM`) in the session library, independent of the browser language.
- **`start_dlg.bat`:** start the tool on Windows by double-click or a desktop shortcut.
- Database columns that the layout does not map are documented as allowed. Session files unchanged (`schema_version` 2).

## [0.3.0] – 2026-11-19
Changes from the Windows test of 0.2.0. Steps 3–7 not yet tried on Windows; Open document/folder not yet tried with real Word/Explorer.
- **No more F5 after an update:** the GUI files are always revalidated; the app version is shown in the page header.
- **File-name field** no longer snaps back to the old name when emptied; the suggestion returns when the field is left empty, or with **Reset name**.
- **Word template** chosen in Settings with Browse.
- **Session library** dialog replaces the "Saved" drop-down: My sessions, a **Shared library** (new setting `global_sessions_dir`) or any folder; search, sorting, load and delete.
- **Save to…** saves the session into a chosen folder (e.g. the shared library) and asks before replacing a file there.
- **Multi-level Word table header** drawn in an Excel layout sheet (`Word layout` in the database workbook, or settings `table_layout_file` / `table_layout_sheet`): free header text, merged cells across and down, last row maps the database columns (`*` = input column, may exist only in the layout), Excel column widths become the Word widths. Example: `data/layout_example.xlsx`. Without a layout sheet the table is built as before.
- **Table font size** setting (`table_font_size`, 0 = template's size); with a size set the cells get compact spacing.
- **Open document / Open folder** buttons after an export (local only; only the exported file in the output folder).
- `output/` is git-ignored. Session files unchanged (`schema_version` 2).

## [0.2.0] – 2026-11-18
Changes from the first test run on Windows. Not yet tested on Windows or in real Word.
- **Per-user config file** (`config.toml`, created on first run; `%APPDATA%\dlg` on Windows, `~/.config/dlg` on Linux) replaces the `DLG_*` environment variables. New settings are appended to older files.
- **Columns come from the Excel file** (names, number, order) for the table and the Word export. ID column set by `id_column` (default `ID`). Header `#Name` = column ignored; header `Name*` = value typed by the user per item.
- **Excel-style column filters** on every column (value checklist with search), replacing the category dropdown.
- **User-input columns:** editable cells for selected items, saved in the session and exported.
- **Configuration name** per session: field in the GUI, shown in the saved list and page header, `{{CONFIGURATION_NAME}}` placeholder in the template.
- **Settings panel** with a Browse dialog for the item database and output folder, plus the ID column; saved to the config file.
- **Export** writes to the output folder under a chosen file name (suggested from the configuration name), asks before overwriting, refuses names that are invalid on Windows, reports files left open in Word.
- **Exit button** stops the server cleanly.
- **Session files v2** (`configuration_name`, `user_values`); v1 files still load. Names that map to the same file name (`a/b`, `a_b`, case-only on Windows) no longer overwrite each other.
- README: setup and run instructions for Windows and Linux.

## [0.1.0] – 2026-11-17
First workable version.
- Browser GUI: searchable/filterable item table, select-all-visible, save/load/delete sessions, export.
- Item database read from an Excel file (`ItemSource` interface).
- Sessions stored as JSON (`schema_version` 1).
- Word export of the selection as a table in a landscape section of a template.
- `python -m dlg` launcher; README.
