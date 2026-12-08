# Decisions & Gotchas

Architecture decision log, newest first. Full per-phase history of release 0.1.0:
[archive/release-0.1.0-plan.md](archive/release-0.1.0-plan.md).

## 2026-12-08 – Readable column names (0.13.0 step 4)
- A mode layout column (database or combined) may have a **`name`** (≤ 200 characters, spaces tidied). Input columns are named by `input`, blank columns have none: the field is cleared for them. An empty name is **left out of the file**, so existing modes are written unchanged; older DLGs ignore the field (`extra="ignore"`), so the format version stays 2.
- The name is the column's **default header text** (`heading` in Python, `layoutColumnHeading` in `logic.js`): for a layout without header cells, for *+ Add column* and *Start with all database columns* (whose columns have no name yet, so the database names), and it follows while the column's own bottom header cell still shows the old heading (as the database name did before). Header text the user wrote is never changed.
- Internally the name travels as `LayoutColumn.title` and `Column.title` (`/api/items`, via `titled_columns`); the value keys, sessions, filters and the Word mapping stay on the database names. DLG's item table shows the title as heading with the tooltip *Database column: X*; the filter pop-up uses it too.
- Combined columns appear in DLG as their parts, so each part is headed **"Name (part)"**, e.g. *Item text (Description)*. A database column that is also a plain Word column keeps that column's name.
- Editor: the column list has **Database column(s)** and **Name** (placeholder = the database name). Typing a name redraws only the header grid, not the list, so the field keeps the focus and a click into the next field is not lost. Switching between *Database column* and *Combined* keeps the name.
- Checked in headless Firefox on the scratch Example mode: typed "Vendor" for Supplier → header grid cell follows while typing, focus kept; "Item text" for Name + Description → its user-written header "Designation" kept; kind → Combined and back keeps "Vendor"; *Save* → file has `name` only on those two columns; DLG headings *Item text (Name)*, *Item text (Description)*, *Vendor* with tooltips; filter pop-up *Filter: Vendor*.

## 2026-12-08 – Help slides in from the right (0.13.0 step 3)
- The help `<aside>` is now a **drawer** (`position: fixed`, full window height, z-index 9: under the filter pop-up, 10; dialogs are in the top layer anyway). It slides in (CSS animation when it is shown, none with *reduced motion*); the table keeps its full width.
- **Placement** (`helpPlacement` in `logic.js`, tested): the cell being filled in – or, after a click on ⓘ, the header of the help's column – must lie between two edges. Right side first: the table scrolls sideways so the cell ends 8 px before the drawer. If the table cannot scroll that far (last columns), the drawer goes **left** and the cell must start after it (scrolling right if needed). A window too narrow for either: right side, table scrolled as far as it goes. It is worked out again on every focus of an input cell, on resize of the window and after dragging the width.
- Gotcha: browsers measure in fractions of a pixel but scroll in whole ones; without 1 px tolerance the last column at full scroll was "0.4 px too far right" and the drawer covered it.
- **Width:** dragged at the drawer's inner edge (`#help-resize`, pointer capture), kept between 240 px and 80 % of the window (`clampHelpWidth`), stored in `localStorage` `dlg.helpWidth` (default min(416 px, 40 % of the window)).
- **Esc** closes the drawer, except when a dialog is open or the Esc was pressed in the filter pop-up (it closes only the pop-up). ✕ and ⓘ close it as before; it still follows the focused column.
- Found while testing (old, since 0.12.0 or earlier): at about 1000 px the page was wider than the window (toolbar/table widened the `main` grid). `main` now has `grid-template-columns: minmax(0, 1fr)`, so the table scrolls inside its box.
- Checked in headless Firefox (scratch config, Example mode) at 800, 1000 and 1600 px and with a forced-wide table: Example's input columns are the last two, so the drawer opens on the left there; with a wide table and a 250 px drawer, *Serial number* → right side with the table scrolled (cell ends at 1342, drawer from 1350), *Checked by* → left, back → right. In every case the focused cell was fully visible. Drag 200 px → width stored and used after reload; Esc in the filter pop-up leaves the help open; Esc in a cell closes it (typed value kept); ✕ closes it.

## 2026-12-04 – Select-all asks first (0.13.0 step 2)
- The header tick box asks (`window.confirm`) when it would select or unselect **more than 5** rows (`SELECT_ALL_ASK_ABOVE`); the count is the rows that actually change, not the rows shown. With an active filter the question names it: `Select 11 items shown with search "DL"?` (search, column filters, *Selected only*). Text from `selectAllQuestion` in `logic.js` (tested).
- *Cancel* changes nothing: `updateSummary()` puts the box back to its real state. *OK* is one undo step (step 1).
- Checked in headless Firefox: cancel → 0 selected and box unticked; OK → 12; unselect asks too; 1 row (search "pump") → no question; search "DL" with 1 already selected → "Select 11 items shown with search "DL"?".

## 2026-12-04 – Undo / redo in the item table (0.13.0 step 1)
- *↶ Undo* / *↷ Redo* buttons in the item toolbar (after *Clear selection*), and Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z anywhere on the page **except** in text fields (their own Ctrl+Z undoes typing) and while a dialog is open (the editors are not the item table).
- A step is the table state *before* a change: `{selected, userValues, label}`. `setMany` / `setUserValue` / `applyDefaults` always copy, so a step keeps the Set and the object **by reference** (no deep copies). The pure history helpers (`emptyHistory`, `recordStep`, `undoStep`, `redoStep`, `UNDO_LIMIT` = 100) are in `logic.js` with tests.
- Steps: ticking/unticking a row (with the mode's defaults it fills in), the select-all box, *Clear selection*, and typing in an input cell: **one step per cell** until the cell is left (`focusout`), each drop-down choice its own step. The label ("select DL-003", "select 10 items", "edit Serial number of DL-001") is shown in the button tooltips and in the status after undo/redo ("Undone: …").
- Undo/redo always marks the session as changed (●), also when it happens to return to the saved state (simple and safe).
- The history is cleared when a session is loaded, a document opened, **and whenever the items are read again** (mode switch, settings saved): an old step could bring back items the new database does not have. There is no separate "new session" action in DLG.
- Checked in headless Firefox (geckodriver via a scratch WebDriver script): select 2 → type a serial number → undo/redo of the typing; select-all → Ctrl+Z / Ctrl+Y / Ctrl+Shift+Z; Ctrl+Z in the search box leaves the table alone; *Clear selection* undone; *Save* → undo shows ● again.

## 2026-12-04 – Windows checks passed; 0.13.0 planned
- The user ran the open Windows checks for 0.12.0, 0.11.0, 0.10.0, 0.9.0 and 0.8.0 (real Word): all passed. The lists were removed from `PLAN.md`.
- Feedback on 0.12.0 (from `my_notes.md`) → release 0.13.0 plan: the select-all box is dangerous after a lot of selecting work (→ it asks before changing more than 5 rows, plus undo/redo); the help panel next to the table is awkward with a wide table (→ drawer sliding in from the right, never hiding the edited column); the editor's *Database column(s) / name* should be split, as database names can be cryptic (→ separate readable **Name**, used as DLG heading and as the default Word header text – user's choice); modes in their own folders (→ mode file + help images only; sessions stay in My sessions / Shared library – user's choice); renaming a mode.

## 2026-12-03 – Release 0.12.0
- Released as a pre-release like the earlier ones; the 0.12.0 checks are in `PLAN.md` above the 0.11.0 list.

## 2026-12-03 – Editing help in the mode editor (0.12.0 step 3)
- The *Input columns* table of the mode editor has a **Help** column: a text box, the list of images (path as stored, ✕ removes it from the help, the file stays) and *Add image…*. The image list lives in the row's `data-images` (JSON); `collectMode` reads text and images from the row, so the stop-gap from step 1 (keeping the old help) is gone. A row with only help counts as "set" and is saved.
- *Add image…* uses the browse dialog with the new `ext=image` (`/api/fs` lists all help image types at once). The chosen file is stored **relative to the modes folder** when it is inside it (`relativeTo`, logic.js: Windows paths compared ignoring case and slash kind; POSIX paths exactly; always written with `/`), otherwise as the full path. Choosing an image twice adds it once.
- The example mode got short help texts for *Serial number* and *Checked by*; no images (there are none in the repository).
- Small fix: the editor's sticky table header sits above the rows (`z-index`), so buttons no longer show through it while scrolling; the input list may be 24rem high.
- Checked in headless Firefox on the scratch modes: existing help and images shown; a missing image removed; an image added from `help/` stored as `help/size_code.png`; help text edited; *Save* → file has exactly the edited help; the help panel then shows the new text and both images.

## 2026-12-03 – Help panel (0.12.0 step 2)
- An input column with help (`hasHelp`: text or images) gets a **ⓘ** button in its header, between the name and the filter ▾. It toggles an `<aside>` **next to the table** (`.table-area` = flex: table + panel, same height limit). The panel is not a dialog, so the table stays usable while it is open. It shows the column name, the text (`pre-line`) and the images (`helpImageUrl`: column + position, never a path).
- The open help **follows focus**: focusing the input cell of another column *with* help switches the panel to it. A column without help leaves the panel as it is (so a code table stays visible while typing a neighbouring column).
- Click an image → `<dialog>` at full size (click or Esc closes). An image that fails to load becomes "⚠ Image not found: <path as written>".
- `renderHeader` re-shows the open help after every reload, so switching to a mode without that help closes the panel; switching modes keeps typed values (they are session values).
- Checked in headless Firefox with a scratch copy of the Example mode with help text and the user's snapshots (from `temp/`, copied only to the scratch folder) plus a missing image: ⓘ on both input columns, panel with text and image, ⚠ for the missing one, stays open while typing, follows focus, full-size view opens and closes, ⓘ toggles, No mode → panel and ⓘ gone.

## 2026-12-03 – Help for input columns in the mode file (0.12.0 step 1)
- User's decision: no code builder or value checks (too specific and too complex for now). A mode attaches **help** to an input column instead; values stay free text, and a reference number (e.g. an RFA) goes in the same cell. The builder idea is in the backlog.
- `InputSpec.help` (≤ 5000 characters, stripped, inner line breaks kept) and `help_images` (≤ 20; stripped, no repeats; only `.png .jpg .jpeg .gif .svg .webp`; paths as written, relative ones from the modes folder). Empty help is **left out of the file**, so existing mode files are written unchanged. The mode format version is not raised, because `InputSpec` has ignored unknown fields since 0.9.0. `/api/items` `input_options` carries the help to the page.
- `GET /api/modes/help-image?column=&index=` (local only) serves an image of the **active** mode by column and position, never by a path, so only files the mode names can be read. Media type from the validated extension, `nosniff`, and `Content-Security-Policy: default-src 'none'` so an SVG cannot run scripts on DLG's address if opened on its own. Missing file → 404 with the path.
- Until the editor gets its Help column (step 3), it keeps a column's help when the mode is saved, so it is never lost.

## 2026-12-03 – Local `temp/` folder
- `temp/` is git-ignored: the user keeps reference material there (the code-table snapshots for 0.12.0). It is never committed, and the material is not named in code or docs.

## 2026-12-03 – Release 0.11.0
- Released as a pre-release like the earlier ones; the 0.11.0 checks are in `PLAN.md`, with a note that the older check lists' *Edit modes…* / Settings fields are now in the Mode tab.
- If the items cannot be loaded at start-up, the **Mode** tab opens (it has *Your own setup…* with the database fields), not Settings.
- The mode editor dialog keeps its title *Edit modes* (its list still switches between mode files).

## 2026-12-03 – Session tab (0.11.0 step 4)
- The Session pane already held name, configuration, save/library and document buttons since step 1. New: a **Stored in** line with the session's file (*not saved yet* before the first save and after opening a document).
- Loading a session saved in another mode (or without one) still shows the notice, now with a **Switch to mode "X"** / **Switch to No mode** button in the status bar (`showStatus(text, kind, action)`; the button goes away with the next message). It switches the mode and then **applies the same session again**, so items only that mode's database has are selected after all, and the session is not marked as changed. No button if the mode file is missing or cannot be used, or without a modes folder.
- `switchMode(name)` now takes the mode name and returns whether the server accepted the switch. The picker calls it without arguments, because passing the change event as the name would be a bug.
- Checked in headless Firefox: a scratch mode "Plus" with an extra item DL-099; a session with DL-001 + DL-099 saved there (Stored in = its file); loaded with No mode → DL-099 skipped + button; button → mode Plus, both items selected, no ●.

## 2026-12-03 – Mode tab (0.11.0 step 3)
- Mode pane: the mode picker (with a modes folder), *Edit mode…* (only while a mode is in use; opens the mode editor on it), *New mode…* (the editor on a new mode), *Your own setup…*. Below it, a **summary** of what builds the document now (database with date, ID column, template, Word table, font size, empty input cells, input columns), and for each value where it comes from: `mode "X"` or `your own`. The values come from the new `in_use` in `GET /api/modes` (personal settings with the mode on top), plus the last item load for the table and input columns. If the items cannot be loaded, that part shows "—" and not the previous database's values.
- **Your own setup** is a dialog now (the fields from step 2, unchanged). It is used with No mode and for every field the mode leaves empty. It reloads the saved values on opening and closes after a successful *Save*. `saveSettings` now returns whether it saved.
- A mode can set `table_font_size` (0 = the template's font size), `mark_empty_inputs` and `empty_input_text`. They follow the same rules as the personal settings. None or `''` means "your own setting", and those values are **left out of the file**, so a mode file is unchanged unless it uses them. The **mode format version is not raised**: older DLGs ignore unknown fields (`extra="ignore"` since 0.9.0) and use their own setting. `Mode.sets()` now lists the fields a mode replaces; it is used by `/api/modes` `overrides`.
- Fix found on the way: the export, the empty-cell count, the font-size hint of *Check Word table…* and the reading of documents (the placeholder text) used the **personal** font size and empty-cell text even with a mode. They now use the settings in use.
- Mode editor: *Table font size* (number, pt) and *Empty input cells* (Your own setting / Write the text below / Leave empty) with *Text for empty cells*; empty number/choice fields are sent as `null`.
- Checked in headless Firefox: summary with No mode and with Example; the editor saves 8.5 pt / write "open" into the mode file (other keys unchanged); the summary then says `mode "Example"`; *Your own setup…* saves and closes; export with the mode → Word cells 8.5 pt and "open" in the empty *Serial number* cell.

## 2026-12-03 – Settings tab = general only (0.11.0 step 2)
- Settings pane: a one-line explanation, then *Modes folder*, *My sessions*, *Shared library* (new here; before only in the library's *Change folder…*), *Output folder*, *Database age warning*, *Save settings*. If the active mode sets a library folder, the note next to the field says which folder the mode uses. The field keeps the user's own value, which applies with No mode.
- Database, ID column, template, layout file/sheet, font size and *Empty input cells* moved unchanged into the Mode pane as **Your own setup**, with its own *Save* and the "mode sets …" note. This is an in-between state: step 3 turns it into a summary plus editor.
- Both *Save* buttons call the same `saveSettings` (one `PUT /api/settings` with every field), because both are the personal `config.toml`. After saving, the library folders and *My sessions* list are read again. *Change folder…* in the library also updates the Settings fields.
- Checked in headless Firefox: Settings shows only the five general rows; new My sessions/Shared folders saved to `config.toml` and a session saved afterwards lands in the new folder; font size saved from the Mode pane; the mode note in the Mode pane.

## 2026-12-03 – Ribbon shell (0.11.0 step 1)
- Header: title, version, tabs `Session | Mode | Settings` (`role="tab"`, each controls a `pane-…` section in `main`), *Exit*, and a status line: *Mode* (red with the reason when the selected mode is not used), *Session* (name, configuration, library tag, ● for unsaved changes), *Document* (file name, path as tooltip), and the database line with the file's date. One pane open at a time; clicking the open tab folds it. The open tab is kept in `localStorage` (`dlg.ribbonTab`); the first visit starts folded. If the items cannot be loaded, the Settings tab opens (it used to be the `<details>` panel opening).
- The mode picker moved from the header into the Mode pane. Without a modes folder the pane says how to get modes.
- `state.dirty` is now set only through `setDirty()`, which also shows or hides the ● marker. `currentLabel` no longer starts with "Session:" because the status line has that label.
- The item table's height follows the window (`max(20rem, 100vh − 17rem)` instead of 62vh), so folding the ribbon gives the space to the table.
- Checked in headless Firefox: tabs open, switch and fold; switching to the Example mode updates the status line; selecting an item shows ●, saving clears it and shows the session name; after a reload the last tab is open again.

## 2026-12-03 – Plan for 0.11.0 (approved)
- User's 0.10.0 feedback: Settings and mode settings overlap; the page is cluttered. Rule: **Settings** = how the user works with the tool (folders, warnings), **Mode** = how the document is built (database, template, layout, inputs; *No mode* = the personal setup, edited the same way), **Session** = this declared list (name, configuration, document, selection, values, its mode).
- User's choices: two releases, GUI first (0.11.0), coded input cells next (0.12.0, sketch in the backlog); a slim ribbon with tabs Session | Mode | Settings that fold, plus an always-visible status line.
- The user's reference snapshots were deleted from the working folder at the user's request (never committed). Code and docs stay generic: no standard or document names.

## 2026-12-02 – Release 0.10.0
- The example mode now has a layout of its own (version 2), generated with DLG's import from `data/layout_example.xlsx`, with *Designation* changed to the combined cell Name + Description to show that feature; its `table_layout_file`/`sheet` are empty (the mode layout replaces them). The example layout sheet stays for *No mode* and as import source.
- The WYSIWYG idea leaves the backlog (done); editor follow-ups (undo, copy between modes, drag widths, …) are listed there instead.
- Released as a pre-release; the checks for 0.10.0, 0.9.0 and 0.8.0 are listed in `PLAN.md`.

## 2026-12-02 – Layout editor view: header (0.10.0 step 4)
- Header operations are pure functions in logic.js (unit-tested), all keeping every header row × column covered exactly once: `explicitHeader` (an empty header = the column names becomes real cells on the first edit), `selectionRect` (a block **grows until it contains whole merged cells**, so every operation works on whole cells), `mergeCells` (keeps the top-left cell's format and its text, or else the first non-empty text), `splitCells` (text and format stay in the top-left part; the others get the format, no text), `setCellProps`, `insertHeaderRow` (a cell merged down across the new level grows; elsewhere empty cells), `removeHeaderRow` (merged cells shrink; the last level cannot go), `setRowHeight` (trailing automatic heights trimmed; heights move with inserted/removed levels).
- GUI: the header grid is drawn with the same function as the preview (cells tagged with their index); click selects a cell, Shift+click the block from the last click. Toolbar: *Merge* (≥ 2 cells), *Split* (a merged cell selected), Horizontal / Vertical / Rotation (show the value when all selected cells agree, else "—"), *+ Level above/below* (selects the new level's cell at the block's left edge), *Remove level* (all levels of the selection), *Height of selected level(s)* (pt; empty = automatic; applies to every level the selection covers, so a cell merged down over two levels sets both). *Cell text* edits the one selected cell (a merged cell counts as one); Enter = line break.
- With a layout of its own, the editable grid **is** the picture; the server's "Now in Word" table is shown only without one (what the sheet or automatic table gives). The width/font line, warnings and errors stay under the grid. The view scrolls (`overflow: auto`) for many columns.
- Checked in headless Firefox: start from the database columns, type a header text, add a level above, merge across + centre, merge down + rotate up, row height, split and merge again, add and remove a level, save, export → Word table with the merges, `btLr` rotation and row heights.

## 2026-12-02 – Layout editor view: columns and mapping (0.10.0 step 3)
- View: a full-size `<dialog id="layout-editor">` over the page (*Edit modes…* → *Edit table layout…*), so it stacks on the mode dialog and works with the browse dialog. The mode dialog shows whether the mode has its own layout.
- `POST /api/modes/layout-preview {mode}` (local): the mode **as edited** matched to its database → the same description *Check Word table…* uses (`describe_layout`, split out of `/api/layout`), plus `database_columns` (the database's **own** columns, before the layout adds input columns) and `id_column` for the pick lists. Invalid layout or mapping error → 400 with the reason (shown under the preview); a missing column only warns. Without a layout of its own the preview shows what the mode uses now (sheet or automatic table).
- Column operations are pure functions in logic.js (unit-tested) that keep the header grid valid: **insert** inside a merge widens it, else adds cells (the bottom one shows the column's label); **remove** shrinks merges and drops cells only over that column (the last column cannot go); **move** swaps two neighbours with their own cells and is **refused** when a merged cell covers only one of them ("split it first"). `relabelLayoutColumn`: when a column's source changes, its own bottom header cell follows **only if it still shows the old label**, so header text written by the user is never overwritten.
- Columns: kind (database column / combined / input / blank), pick lists from the database (combined parts exclude the ID and input columns, as the server would refuse them; a name the database lacks stays visible as "⚠ … (not in the database)", unmarked until the database's columns are known), parts with ◀ (earlier), ✕, *+ part*; width as a number. The editor keeps columns **compact** (one key per kind) because the server sends all keys (`"input": ""` on every column) and an input column with an empty name must still be an input column (bug found in the browser run).
- Buttons: *Import from Excel* (the mode's sheet), *Import from file…* (browse + sheet name), *Start with all database columns* (header = the names), *Remove layout*; replacing an existing layout asks first. *Save* writes the mode (as *Save* in the mode dialog; a new mode asks for its name) and refreshes the input columns; *Close*/Esc asks before discarding unsaved changes. The preview is refreshed 250 ms after the last change; only the latest answer is drawn.
- Checked in headless Firefox: no own layout → note + preview of the sheet; import (6 columns, 2 header rows); a column made combined (Name + Description); moving a column out of the "Item" merge refused, inside it allowed (header cells move along); a new input column "Lot" with width 5 (its header follows the name); *Save* → mode file version 2 with the layout; the main page then shows "Word table: mode 'Rig' (7 columns)".

## 2026-12-02 – Import a layout sheet into a mode (0.10.0 step 2)
- `modes.spec_from_layout(layout)` turns a `TableLayout` into a `LayoutSpec`; `POST /api/modes/import-layout {mode, file?, sheet?}` (local) returns `{layout, source, warnings}` **without saving**: the editor shows it, and the mode is saved from there. The button comes with the editor view (step 3).
- Source of the sheet: the mode **as edited** (its own `layout` ignored, it is what gets replaced) → its layout file, else its database; `file`/`sheet` override (an `.xlsx`; sheet matched ignoring case as usual). Errors (no sheet, broken sheet, mapping errors, unreadable database) → 400 with the reason.
- The sheet is imported **after** `apply_layout`, so the mode layout gets the database's spelling (loose matches resolved) and `A + B` cells become `source` lists. Columns the database lacks keep their **name** (and a combination keeps its parts as written), so the editor shows what was meant; they are blank with the same warning when used. `\blank` and empty mapping cells → `blank`; `*` columns → `input`. Trailing "automatic" row heights are dropped. The Excel header font size is not carried over (a mode layout has no Excel font; it only fed the font hint).
- Test: the example layout imported and exported gives **byte-identical** Word table XML to exporting the sheet directly.

## 2026-12-02 – Layout in the mode file (0.10.0 step 1)
- Format (`modes.LayoutSpec`, in `Mode.layout`): `columns` = list of `{source | input | blank, width}` (exactly one kind; `source` a name or a **list** = combined cell; a one-name list is a plain column; `input` loses a trailing `*`; `width` relative, > 0, default Excel's 8.43); `header` = list of cells `{row, col, row_span, col_span, text, align, valign, rotation}` (defaults left / bottom / horizontal, as Excel); `row_heights` = pt or null per header row. Validated: the cells cover rows × columns **exactly once** (gap, overlap, past the last column are errors), ≤ 20 header rows, ≤ 100 columns, as many heights as rows at most. An empty `header` = one row with the column names (like a sheet with only its mapping row).
- **Mode format version 2** only when the mode has a layout; a mode without one is still written as version 1 without a `layout` key, so DLG 0.9.0 keeps reading it. Version 1 files load unchanged.
- `layout_from_spec` builds the same `TableLayout` as a layout sheet (`from_excel=False`), so docgen, review, docread and *Check Word table…* are unchanged. A mode layout wins over the layout file/sheet (`load_data`; also for the editor's unsaved mode in `/api/modes/columns`). `overrides` then lists `table_layout_file` ("sets: table layout").
- Combined columns: `LayoutColumn.parts` set by the spec; `apply_layout` combines them **as listed** (no exact-name check, no splitting of " + "), so a list always means "combine" and a plain name always one column. All other mapping rules (missing column → blank + warning, ID/input columns cannot be combined, a column mapped twice) are the same code as for sheets.
- Messages: `LayoutColumn.ref` now holds the place text (`cell C5` / `column 3`) and `TableLayout.title` the layout's name (`Layout sheet …` / `Table layout of mode 'Rig'`), so errors read naturally for both. *Check Word table…* shows no "Excel ≈ cm" for a mode layout.
- GUI: the mode editor keeps a loaded `layout` and sends it back on *Save* (it would otherwise be dropped); editing comes in steps 3–4.

## 2026-12-02 – Plan for the table layout editor (0.10.0, approved)
- User: the Excel layout/mapping sheet is too complicated for multi-level headers, combined cells and mapping quirks → an editor in DLG, layout saved in the mode file in an open format.
- User's choices: keep Excel layouts working (No mode, older setups) **and** offer *Import from Excel*; editor layouts live **only in mode files** (No mode = today's behaviour); the editor is its **own large view** opened from *Edit modes…* (not a tab in the dialog).
- Design: the mode's `layout` (mode format version 2) is a JSON form of the existing internal `TableLayout` (columns with mapping and widths, header cells with spans/alignment/rotation, row heights), so docgen, review, docread and *Check Word table…* need no changes. A mode `layout` wins over a layout file/sheet.

## 2026-12-02 – Release 0.9.0
- Example mode `modes/Example.json` (tracked) with paths relative to `modes/` (`../data/items.xlsx`, `../data/layout_example.xlsx`, `../templates/…`); `Checked by` strict with default *Ann*, `Serial number` one suggestion. Tested by `test_example_mode_file_works`.
- User's choice: `modes_dir` stays **unset by default** (no project `modes` folder as default), so updating changes nothing until a modes folder is chosen; the README tells how to try the example.
- Released as a pre-release, like the earlier versions; 0.8.0's real-Word checks and the 0.9.0 checks are both listed in `PLAN.md`.

## 2026-12-02 – Drop-downs and defaults for input columns (0.9.0 step 4)
- `/api/items` returns `input_options` (the active mode's specs, only for columns the table has as input columns), so options always match the loaded columns. Without a mode: `{}` and everything works as before.
- Only **selected** rows get editable controls (as before); a column with *Only these* becomes a `<select>` (empty first entry = no value), other options a `<datalist>` on the text field (free text allowed). Unselected rows keep the plain read-only text, so a click there still selects the row (a disabled `<select>` would swallow the click).
- Rows are now built by `buildRow`; a row is **rebuilt** when its selection changes (its controls change kind) and after a drop-down choice (to clear the mark). Text fields are not rebuilt on `change` (it fires on blur and would steal the focus). The row-click handler uses `closest('.cell-input')`: in Firefox a click on an `<option>` targets the option.
- **Defaults** (`applyDefaults`, logic.js): filled into **empty** cells when the user selects items (checkbox, row click, select-all of the visible rows: only the newly selected ones). Not on session load or document open: those keep exactly what was saved, an empty cell may be intentional. Defaults are stored as normal user values, so saving/exporting needs no mode.
- A value outside a strict list (`offList`) is kept: red cell with a tooltip, and an extra drop-down entry "⚠ value (not in the list)" so the select can show it. Choosing a listed value removes the mark. Values are not checked on export (the warning is visual only).
- Checked in headless Firefox (Selenium): an off-list value typed without a mode is marked after switching to a mode; default filled on select; drop-down choice; mark cleared; suggestions only on selected rows; clicking an unselected row's input cell selects it and focuses the drop-down; the export has the chosen and default values.

## 2026-12-02 – Mode switcher and editor (0.9.0 step 3)
- API (all local only, like the settings): `GET /api/modes` (folder, selected/active mode, warning, the modes with their errors, `overrides` = settings the active mode sets, and the **session folders in use**); `PUT /api/modes/active {name}` (saved in `config.toml`; a mode that cannot be read is **refused** with 400, so switching never ends in a silent fallback); `GET`/`PUT /api/modes/file` (editor; paths as written; `PUT` 409 if the name exists unless `overwrite`); `POST /api/modes/columns` (input columns of the database + layout the **unsaved** mode would use, Word order first; relative paths against the modes folder). Pydantic messages are shortened ("Value error, " dropped) and name the field, e.g. `inputs.Lot: …`.
- `overrides` adds `table_layout_file` when the mode sets a database (its layout comes with it). The GUI's session library folders now come from `/api/modes` (a mode can set them); *Change folder…* in the library is refused for a folder the mode sets.
- Settings: `modes_dir` row (Browse; '' unsets; must exist). The Settings panel stays **personal**; a note at its top names what the active mode sets.
- Header: *Mode* select (hidden until a modes folder is set) with *No mode*, the modes (unusable ones disabled, with their error as tooltip; a selected but missing file is listed "(missing)"), and *Edit modes…*. Switching reloads items and sessions and reports deselected items, as a database change in Settings does. A mode warning (selected mode unusable) is shown in the status at start and in red on the select.
- Editor: one dialog; mode pick list (+ *New mode*), the fields (empty = personal, placeholder says so), *Browse…* (full paths), input rows = the layout's input columns, then columns the mode lists but the layout lacks ("not in the layout", kept). Rows with no options, no default and *Only these* unticked are not written. *Save* writes the mode being edited; *Save as…* / a new mode ask for the name (`window.prompt`), 409 → confirm replace. Saving the active mode reloads the items.
- Sessions: **schema v3** adds `mode` (`None` = saved before v3, `''` = no mode). The server records the active mode when saving. `modeNotice` (logic.js) gives the load notice only when the session names a mode and it differs.
- Checked in a real (headless) Firefox with Selenium from a scratch venv (not a project dependency): switch to a mode and back, Settings note, editor (fields, *Read input columns*, *Save as…* with the name prompt), session saved in a mode and loaded without one (notice), editor error for *Only these* without options. Screenshots looked right.

## 2026-12-02 – Mode files, backend (0.9.0 step 2)
- `dlg/modes.py`. A mode is `<modes_dir>/<name>.json`; the **name is the file name** (no name field inside, so they cannot disagree). The file must have `"kind": "dlg-mode"` (sessions are JSON too) and `schema_version` 1; a higher version → "made by a newer DLG". Unknown fields are ignored (pydantic `extra="ignore"`). Saved atomically (`~<name>.tmp` + replace; `list_modes` skips `~` files).
- Fields: `description`, `items_file`, `id_column`, `template_file`, `table_layout_file`, `table_layout_sheet`, `sessions_dir`, `global_sessions_dir`, `inputs: {column: {options, only_options, default}}`. Text is stripped, so "  " counts as empty (= personal setting). Options: stripped, empty and repeated ones dropped; `only_options` needs ≥ 1 option and a default from the list; input names lose a trailing `*` (written as in the layout) and must be unique.
- Mode names are checked like Windows file names on every platform (`mode_name_problem`: reserved names such as `CON`, `< > : " / \ | ? *`, trailing dot, ≤ 100 characters).
- `apply_mode`: every non-empty field replaces the personal one; relative paths resolve against the **mode file's folder**. A mode that sets `items_file` but no `table_layout_file` sets the layout file to **none** (the layout sheet in the mode's database, else the automatic table), because the personal layout file belongs to the personal database. Output folder, font size, empty-input text and the age limit always stay personal.
- `config.toml`: `modes_dir` (optional path, `""` = none, relative to `config.toml`) and `active_mode` (name, `""` = none); older files get both appended unset, so nothing changes without a mode.
- App: `cfg` stays the **personal** settings (the Settings panel shows and saves them); `current()` = `effective_settings(cfg).config`, read **on every request** (a shared mode file may be edited by others), and used for database, layout, template, ID column and the session library. A selected mode that cannot be used (no modes folder, missing or invalid file) does not block DLG: personal settings plus `mode_warning`. `/api/items` returns `mode` and `mode_warning` for step 3's header. Not yet wired: the GUI's shared-library folder comes from the Settings response (personal), so a mode's `global_sessions_dir` takes effect with step 3; `inputs` are used in step 4.

## 2026-12-02 – Combined cells (0.9.0 step 1)
- Mapping cell `A + B` (any number of parts): split on a `+` **with whitespace on both sides** (`COMBINE_SEPARATOR`), so names like `C++ level` or `Volt+Amp` stay one name; the "not in the database" warning then hints at the spaces. Only tried when the whole text matches no database column (exact or loose), so a real column named `A + B` wins.
- Representation: `LayoutColumn.parts` (database names) and `name` = the parts joined with ` + ` in the **database's spelling**. That name is the column's value key: `apply_layout` puts the joined value into every item under it. So the export, `DLG.columns`, the reader's column mapping and the review need no special code; they look the key up like any column. The key is not a column of `ItemTable` (not shown in the GUI); `/api/items` still sends it in each item's values (harmless).
- Joined value (`combine_values`): each part stripped, empty ones skipped, joined with `\n` (docgen writes a line break; the reader gives `\n` back, so the review compares equal text).
- Errors (`LayoutError`): the whole cell marked `*`; a part empty or marked `*`; the ID column; an input column (from the data sheet, or made one by another mapping cell – checked after all cells); a part named twice in one cell; the same combination in two cells; a loose-matched combined name that equals a real database column. A part the database lacks → blank column + warning (like an unknown name). A part may also have its own Word column.
- GUI order (`columns_in_layout_order`): the parts take the combined column's place, side by side.
- Reader: keys of the **current** layout's combined columns count as known. A document exported with a combination that the layout no longer has: that column is ignored with the usual "no longer in the item database" warning.

## 2026-12-02 – Release 0.8.0
- `pyproject.toml`: `pywin32; sys_platform == 'win32'` (approved as Windows-only), and `lxml` listed explicitly because `flatopc`, `docmeta` and `wordsource` import it directly (it already came with python-docx). Existing Windows installs need `pip install -e .` again; README says so.
- Released as a pre-release: real Word behaviour is unchecked (open checks in the backlog).

## 2026-12-02 – GUI for documents open in Word (0.8.0 step 4)
- `GET /api/info` has `word` (pywin32 on Windows, or a test `word_connect`); app.js shows *Open from Word…* only then. Whether Word is *running* is only asked when the dialog opens.
- `GET /api/word/documents` (local only) → name, location, read-only flag; 503 with the reason when Word is not running, 404 when Word cannot be used at all. `create_app(word_connect=…)` injects a fake Word for tests.
- One flag instead of new endpoints: `word: true` on `/api/document/open` and `/api/review` (`path` = Word's location, not checked as a file path), `document_in_word: true` on `/api/export`. With `in_place` the export updates the document in Word; the response has `in_word: true`, `backup: ''`. *Save as new file* reads from Word and writes a file to the output folder as before. A Word location is **not** added to the `/api/open` allow-list (it may be a URL; Word already shows it), and the GUI hides *Open document*/*Open folder* after an update in Word.
- Read-only documents are listed (marked "read-only"): they can be opened and reviewed; *Update in Word* then gives the 423 "check it out" message. Closed in Word meanwhile → 400 "no longer open in Word".
- GUI texts: *Editing: <name> (in Word)*, button *Update in Word* (tooltip: unsaved, Undo reverts), status "Updated <name> in Word (n items) – review, save and check it in." The review hint says *Update in Word* for a Word document.
- Not clicked through in a real browser here (no browser driver on this machine; a headless screenshot runs before the page's scripts load). Checked: API against a server with the fake Word, JS syntax, markup test. **User check:** the dialog and the whole flow on Windows with real Word.

## 2026-12-02 – Word backend (0.8.0 step 3)
- `dlg/wordsource.py`: `available()` (Windows + `pywin32` importable), `list_documents()` → `WordDocument(name, location = FullName (path or URL), read_only)`, and `WordSource(location)` implementing the `DocumentSource` protocol (`kind = "word"`). Every entry point takes a `connect` function (returns a Word `Application`); tests pass a fake (`tests/fakeword.py`), the default attaches to the running Word (`GetActiveObject`). No Word running / no pywin32 → `WordUnavailableError` (a `DocReadError`; in `write` a `DocgenError`).
- **COM per call:** each operation does `CoInitialize` → work → `CoUninitialize` (`_with_word`); COM objects live only inside the work function, nothing COM-related is returned or stored (a `WordSource` keeps just the location). On failure the traceback frames are cleared before uninitialising, so they do not keep Word objects alive. COM errors become DLG errors with Word's own text (`com_error.excepinfo[2]`).
- **Read:** `Document.WordOpenXML` → `flatopc.document_from_flat` (a snapshot; changes to it never reach Word). If the snapshot has no `DLG.*` properties, they are read through `CustomDocumentProperties` and put into the snapshot, in case `WordOpenXML` leaves out `docProps/custom.xml` (unknown until tested in real Word). Documents are found by `FullName`, case-insensitive.
- **Write:** only the table with DLG's caption in the updated snapshot goes to Word, replacing the table at the **same position** in `Document.Tables` (index counted over main-story tables: body and content controls, not nested or text-box tables, as Word counts them). Before writing: read-only → `OutputLockedError` (423, "check it out"); table count or that table's row count differs from the read → "changed in Word … try again", nothing changed. Then, inside `UndoRecord.StartCustomRecord("DLG: update declared list")` … `EndCustomRecord` (always ended; skipped on Word < 2010): `Table.Delete`, `Range(start, start).InsertXML(table_to_flat(...))`, and the `DLG.*` properties replaced via `CustomDocumentProperties` (date as a date, others as text; other properties kept). The document is not saved; `write` returns '' (no backup).
- **Extra empty paragraph:** the inserted XML ends with an empty paragraph. The texts of the 3 paragraphs after the old table are compared with those after the new one; if they moved down by exactly one empty paragraph, it is deleted. Runs of empty paragraphs are ambiguous and left alone.
- `DLG.*` property texts over 255 characters (Word's limit) are **left out** in Word rather than cut (a cut `DLG.columns` would be broken JSON); the reader then maps columns by header text.
- `docmeta` refactor: `info_properties(info)` (encoding), `write_properties(doc, values)` and `info_from_properties(raw)` split out of `write_info` / `read_info`; behaviour unchanged.
- **Open checks in real Word (user, Windows):** `WordOpenXML` includes `docProps/custom.xml`?; `InsertXML` keeps `w:tblCaption`, widths, header-row repeat and rotated text?; extra empty paragraph appears / is removed?; one Undo step reverts table + properties?; read-only (not checked out) document gives the message; a SharePoint/DMS URL as `FullName`; Track Changes on (delete + insert become revisions – acceptable?).

## 2026-12-02 – Plan for the 0.7.1 feedback (0.9.0, approved)
- Order: finish 0.8.0 (Word backend) first; the feedback features become 0.9.0.
- Combined cells: written in the layout mapping cell as `A + B`; the values are joined with a **line break**, and empty values are skipped. An exact database column name that contains ` + ` wins over the combination.
- Pull-down options for input columns are defined **in the mode file** and edited in DLG's GUI (not in an Excel sheet). Per column: *only these values* (drop-down) or suggestions (free text allowed).
- "Default values" in a mode file = **pre-filled input values** for newly selected items, not settings defaults. Font size, TBD text, etc. stay personal settings.
- Mode file format: JSON (like the session files; a future WYSIWYG layout can live there too). An empty field falls back to the personal setting.
- The user's "document review mode" idea is already covered by *Review…* (0.7.0).

## 2026-11-30 – Windows feedback fixes (0.7.1)
- Windows setup in README and `start_dlg.bat` uses `python -m venv` (user's choice) instead of the `py` launcher; README says to tick *Add python.exe to PATH*, else `python` may open the Microsoft Store.
- Browse dialog: a path that does not exist (moved database/template, disconnected drive) no longer fails with 404 (which left the dialog without a listing, so Up and Go to… were dead). `list_folder` lists the nearest existing parent, else Home, and sets `Listing.note`, shown in the dialog in muted text. `BrowseNotFoundError` removed.
- *Open folder* on Windows opened Documents (likely cause, not reproducible on Linux): `subprocess` with a list quotes the whole `/select,C:\a b\x.docx` argument when the path has a space, and Explorer then ignores it. `opener.explorer_select_command` builds `explorer /select,"<abs path>"` as a string (Windows `Popen` passes strings unchanged); `ntpath.normpath` for backslashes. **User check:** output folder path with spaces.
- "No 'TC ID' column" on reading back an export: **not reproduced** (user's layout file not available). Exports with renamed/rotated/merged/multi-level ID headers, blank columns, ID not first, case-different mapping all read back with the unchanged layout, with and without `DLG.columns`. Fails only when the layout changed after the export *and* `DLG.columns` is missing or unusable (older export, or cut by Word). Fallback: `docread._id_column_by_contents` takes the column where ≥ half of the non-empty cells are known IDs (most hits, leftmost on ties), with a warning; else the error lists the document's headers. **User check:** the same document again; the warning/error text tells which case it was.
- GUI column order: `/api/items` returns `layout.columns_in_layout_order(...)`: Word columns in layout order, then database columns not in the Word table (database order). The ID column stays **first** when the layout does not show it (it names the rows). Display only: the export still uses the layout / database order itself.

## 2026-11-29 – Flat OPC conversion (0.8.0 step 2)
- `dlg/flatopc.py`: `docx_to_flat` / `flat_to_docx`, `document_from_flat` / `document_to_flat` (python-docx documents) and `table_to_flat(table)`, a minimal package (`/_rels/.rels` + `/word/document.xml` with the table and a closing empty paragraph) for Word's `Range.InsertXML`. DLG tables carry all formatting inline, so no styles part is needed.
- **lxml, not ElementTree:** prefixes must stay as they are, because `mc:Ignorable="w14 wp14"` names prefixes inside an attribute value. For the same reason `cleanup_namespaces` is not used: taking a part out of the package only removes the one inherited `xmlns:pkg` declaration from the part's root tag (it also kept a redundant default namespace in `customXml/item1.xml` that cleanup dropped).
- XML parts (`…/xml`, `…+xml`) go inline in `pkg:xmlData`; others in base64 `pkg:binaryData` (`pkg:compression="store"`); `b64decode` skips Word's line breaks. `[Content_Types].xml` is not a part in flat OPC: rebuilt with one `Override` per part (always valid, no guessing by extension). `huge_tree` parser for large documents.
- Gotcha: `posixpath.splitext("/_rels/.rels")` gives no extension (dot file), so the extension is taken after the last dot of the base name.
- Tested: template round trip (every XML part equal in canonical form, the JPEG thumbnail byte-identical), a DLG export read through flat OPC (table, caption, `DLG.*` info), a hand-written Word-style flat OPC (padding, wrapped base64). Not yet tested against real Word output (step 3: does `Document.WordOpenXML` include `docProps/custom.xml`?).

## 2026-11-29 – Document backend layer (0.8.0 step 1)
- New `dlg/docsource.py`: a `DocumentSource` protocol (`kind`, `name`, `location`, `open() -> python-docx Document`, `write(doc) -> backup or ''`) and `FileSource(path, backup_dir)`, which holds today's file behaviour (checks + open; backup first, then the safe temp-file save). A Word source (step 3) will implement the same protocol.
- `docread.read_document(source, …)` takes a source (a path still works and becomes a `FileSource`); `DeclaredListDocument` has `name` + `location` instead of `path`. `docgen.update_declared_list` is replaced by the in-memory `replace_items_table(doc, …)`; `save_document` / `backup_file` are now public for the file backend. The export: `source.open()` → `replace_items_table` → `source.write(doc)` (in place) or `save_document(doc, target)` (save as new).
- Module order avoids a cycle: `docread` ← `docgen` ← `docsource` ← `app`; `read_document` imports `FileSource` lazily only for a plain path.
- Behaviour change: a document without DLG's table now gives **400** on update (bad input, a `DocReadError`) instead of 500. No other user-visible change.

## 2026-11-29 – Review view (0.7.0 step 5)
- `dlg/review.py` → `review_document(doc, table)`: per document row status `ok` / `different` / `unknown` (ID not in the database) plus a separate `duplicate` flag (set on **every** row of a repeated ID; such rows are still compared). Compared: mapped database columns except the ID; skipped: input (`*`), blank and unmatched columns (their headers are listed). Equality on `comparable()` = the export's `clean_text` + strip, so an unchanged item is never "different".
- `POST /api/review {path}` (local only) → columns, skipped, rows (document values + database values of differing cells), counts. Read-only; the path is added to the session's `documents` so Open document/folder may use it.
- GUI: *Review…* next to *Open document…* reviews the open document, else asks for a file. The dialog shows the problems by default ("Only rows with differences"); differing cells show `<del>document</del> → <ins>database</ins>`. Hint: with the reviewed document open, *Update* fixes it; else open it first.
- **Bug fixed on the way:** the export wrote a Windows line ending (`\r\n`) in a database value as **two** line breaks (python-docx turns both `\r` and `\n` into `<w:br/>`), i.e. an empty line in the cell. `docgen._clean` → public `clean_text`, which also turns `\r\n`/`\r` into `\n`; the review uses the same function.

## 2026-11-29 – Update a document in place (0.7.0 step 4)
- `docgen.update_declared_list(source, output, item_table, items, layout, font_size, info, backup_dir)` opens the document, finds DLG's table with `docread.find_items_table`, builds the new table in the **width of that table's section**, inserts it before the old one and removes the old one. Nothing else in the document is touched. Returns the backup path and the document's previous `DocumentInfo`. Font size 0 = the document's Normal size.
- Backup only when writing back to the source: `shutil.copy2` to `<output folder>/backups/<stem> YYYY-MM-DD HHMMSS.docx` (no colons for Windows; ` (2)` within the same second). It is made **after** the new document is built and before saving, so a document without a table, or a failed backup, leaves the file unchanged. The save reuses the export's temp-file + `os.replace` (`_save`), so a document open in Word gives the usual 423 "close it first".
- API: `ExportRequest.document_path` + `in_place`. In place → target = the document, no 409; otherwise the output folder with the usual 409. `document_path` requires a local client (export itself stays open to the network). Response: `backup`, `notes` (configuration name changed since the recorded one → reminder; the body text is not replaced).
- `/api/open` now also takes a full `path`, but only of documents this run opened or wrote (`documents` set in `create_app`), so Open document/folder work for an updated document outside the output folder without letting the browser open arbitrary files. The GUI always sends the path now.
- GUI: with a document open, the export button reads "Update <file>" and *Save as new file* appears; Enter in the file-name field means save as new.

## 2026-11-29 – Open document in the GUI (0.7.0 step 3)
- `POST /api/document/open {path}` (local only, like settings: it reads any local file) → selected IDs (known, document order), unknown IDs, input-column values, recorded configuration/session name, export time (local `YYYY-MM-DD HH:MM`) and version, reader warnings. A cell equal to the `empty_input_text` (e.g. `TBD`) counts as empty, **whatever** `mark_empty_inputs` is now: DLG wrote it, the user did not type it. Duplicate IDs: the first row's values count.
- The server stays stateless: the browser keeps `state.document` (path, name, export info) and shows the "Editing: <file>" row; step 4 will send the path with the export.
- The recorded session name only fills the **field**; `state.sessionName` stays '' so a plain Save asks before replacing a session of that name (otherwise it would silently overwrite it as "its own" session). The file name field takes the document's name (marked as edited). Opening asks first if the selection has unsaved changes; the browse dialog starts in the output folder (shortcut offered).

## 2026-11-29 – Reading a declared list document (0.7.0 step 2)
- `dlg/docread.py` → `read_document(path, table, layout)` returns columns (header + item key or None), rows (number, ID, values per key) and warnings. Values are stripped cell text; line breaks (`<w:br/>`) come back as `\n`. python-docx `row.cells` gives one cell per grid column with merges resolved, so the bottom header row holds each column's label (a cell merged down repeats its text).
- **Finding the table:** DLG caption first; else the first table whose header rows contain the ID column's **name or its header text in the current layout** (the example layout titles the ID column "No.", so searching for "ID" alone would miss 0.6.0 exports made with a layout). Header rows = leading rows with `w:tblHeader`; none marked → first row, warning.
- **Column mapping order:** `DLG.columns` if it has as many entries as the table has columns → else by position if the normalised headers equal the current Word header → else by header text (current layout header first, then column names; case and all whitespace ignored). Unmatched, second match for the same key, and keys the database no longer has → ignored with a warning. No ID column → `DocReadError`.
- Rows without an ID are skipped (counted in one warning); duplicate IDs are kept in `rows` (review needs them), listed in a warning and in `duplicate_ids`; `ids` gives each once.

## 2026-11-29 – Exported documents carry DLG information (0.7.0 step 1)
- `dlg/docmeta.py`: custom document properties `DLG.version`, `.session_name`, `.configuration_name`, `.database` (file name), `.id_column`, `.layout` (source text), `.columns` (JSON list of the Word columns' item keys, `null` = blank column), `.exported` (`vt:filetime`, UTC). Written by hand into `docProps/custom.xml` (python-docx has no API; a loaded custom part is a generic `Part`, edited via `_blob`). Other custom properties of the template are kept; old `DLG.*` values are replaced; `pid`s renumbered from 2. Empty values are left out (Word never writes empty properties).
- The items table gets `w:tblCaption` "Declared list (DLG)" (Word: Table Properties → Alt Text → Title), inserted in `CT_TblPr` order (after `tblLook`). Written on every export; the properties only when the export passes a `DocumentInfo` (the API always does). The export request has a new optional `session_name`.
- Why `columns` is stored: it maps document columns to item keys even when the layout has changed since; step 2 treats it as a hint and falls back to header text if it is missing or unreadable.
- Gotchas: LibreOffice keeps the custom properties on a round trip but **drops `tblCaption`** → the reader must also find the table by its ID column. Word's dialog limits property text to 255 characters; whether Word keeps a longer `DLG.columns` when it saves is not yet checked (fallback covers it) → open check in real Word.

## 2026-11-29 – Database age check (0.6.0 step 4)
- User's choice: warn, don't block. Setting `max_database_age_days` (int, default 3, 0 = off, max 3650; TOML must be an integer, `true`/`"3"`/`2.5` refused). Age = the file's **last-modified time** (`dlg/freshness.py`, local naive datetimes on both sides). Warn when the age is *more than* the limit; the message shows the date and whole days ("5 days ago (limit 3 days)").
- Shown in `GET /api/items` (`database_modified`, `database_warning`) → a separate, persistent banner (`#db-age`), not the status bar, which later messages overwrite. The export response repeats it, and it is checked fresh on every load/export, so a page left open still warns at export. `GET /api/headers` also returns `modified`, so Settings shows the date of the file in the *Item database* field (also before saving). A changed limit reloads the items so the banner updates.
- Tests: the shared API fixture sets the limit to 0, because the example database's mtime is the checkout time (it was 10 days old here). Age tests set mtimes with `os.utime`.

## 2026-11-29 – Layout guide and scale info (0.6.0 step 3)
- The guide is **`src/dlg/static/layout-guide.html`**, not `docs/layout-guide.md` as planned: the dialog's link must work offline from the running app, which only serves `static/` (packaged via `package-data`), and there is no Markdown renderer in the stdlib/allowed deps. README links to the file. It covers width scaling (worked example with the example template's 23.4 cm), row heights, what carries over and what is ignored. The sheet rules themselves stay in the README.
- *Check Word table…* shows a scale line: Excel table width in cm (`layout.excel_width_cm`: width units × 7 px ÷ 96 dpi, which assumes Excel's default Calibri 11, so it is shown as "≈"), Word width (`docgen.table_page`: usable width of the placeholder's section) with the factor, and both font sizes. Excel header font size = the **most common** `font.sz` of header cells with text (None → 11).
- Font hint: header font size ≠ Word table font size (±0.5 pt) → a hint in the `/api/layout` warnings **only** (not in `layout.warnings`, so no ⚠ on the main page; it is advice, not a layout problem). Template unreadable → Word width/font None, no hint (export reports the template error).
- Gotcha: `main` in style.css is a grid with gaps; the guide page reuses style.css and needs `display: block`.

## 2026-11-29 – Header alignment from Excel (0.6.0 step 2)
- Each header cell (top-left cell of a merge; mapping cells when there are no header rows) takes `alignment.horizontal`/`vertical` from the layout sheet → `HeaderCell.align`/`valign`, stored *as Excel shows it*. Excel defaults: *General*/None = left (header cells hold text), vertical None = bottom. `fill` → left, `centerContinuous` → center, `distributed` → justify; vertical `justify`/`distributed` → center (Word has no vertical justify).
- Replaces the old rule (merged = centred, others = left, always vertically centred). A merge made without *Merge & Center* is now left-aligned, as in Excel. The automatic table (no layout) keeps left/centre. Body cells unchanged. `data/layout_example.xlsx` now centres its header cells (`tools/make_examples.py`).
- **Gotcha – rotated text:** in Word the paragraph alignment runs along the turned line and the cell `vAlign` across it, so for rotated cells they are swapped (`docgen.word_alignment`). `tbRl` (down): Excel vertical top/bottom → jc left/right, Excel horizontal left/right → vAlign bottom/top. `btLr` (up): Excel vertical bottom/top → jc left/right, Excel horizontal left/right → vAlign top/bottom. Checked by rendering with LibreOffice; not yet checked in real Word.
- *Check Word table…* sets `text-align`/`vertical-align` on each `th` from the Excel values (no swap needed: CSS places the rotated span the way Excel does).

## 2026-11-29 – Email history rewrite (0.6.0 step 1)
- At the user's request, every commit and annotated tag now uses `2204014+thuswm@users.noreply.github.com` instead of the private address. Done with `git filter-repo --mailmap` (installed in a throwaway venv, not a project dependency), then `main` and all tags were force-pushed. The address only appeared in author/committer/tagger fields, never in file contents or commit messages. The file tree is unchanged; all commit hashes changed (`main` d80b30f → 3d6799c).
- The GitHub releases follow their tag names and still point at the new tags. Backup of the old history: `~/backups/dlg-before-email-rewrite-2026-11-29.bundle` (outside the repo).
- Gotchas: filter-repo removes the `origin` remote (added back by hand) and resets the work tree, so uncommitted edits must be put aside first. Other clones (the user's Windows PC) must be cloned again or `git fetch && git reset --hard origin/main` plus `git fetch --tags --force`. GitHub may keep serving old commits by hash until it cleans up.

## 2026-11-24 – Release status
- At the user's request `v0.4.0` was promoted to a full (Latest) GitHub release when `v0.5.0` was published as a pre-release, without a separate Windows check of 0.4.0 (its open checks stay in the backlog).

## 2026-11-24 – Column widths explained (0.5.0 step 5)
- User asked whether widths scale to the Word page and follow the Excel proportions: yes, unchanged since 0.3.0 (`_build_table`: `width * w / sum(w)`, width = page width − margins of the placeholder's section). Only documented in README and shown as "NN% of width" per column in *Check Word table…* (`widthPercent` in `logic.js`, "<1%" for slivers).

## 2026-11-24 – Rotated header text (0.5.0 step 4)
- User's choice: rotation comes from the **Excel cell format** (`alignment.textRotation`), not a marker in the text. Excel stores +90° as 90 and −90° as 180 → Word `w:textDirection` `btLr` / `tbRl`. Other angles and 255 (stacked) → warning, horizontal. Merged cells use the top-left cell; with no header rows, the mapping cells' own format applies.
- **Row height** (`trHeight`, rule *at least*) only for header rows holding rotated text: the Excel row height if the sheet stores one (`row_dimensions[r].height`; Excel also stores heights it grew itself), else `longest line × font size × 0.6 + 8 pt` (font: table font size setting, else the template's Normal style, else 11 pt). A rotated cell merged down shares its estimate between the rows. No font metrics in the stdlib → deliberately generous estimate.
- Gotcha fixed on the way: `_shade` appended `w:shd` after `w:vAlign` (schema order violation Word tolerated). New `_add_tc_pr` inserts `tcPr` children in CT_TcPr order; used for `shd` and `textDirection`.
- Check dialog: rotation via a `writing-mode: vertical-rl` span (+ `rotate(180deg)` for up); writing-mode on the `th` itself renders unevenly across browsers.

## 2026-11-24 – Open buttons in Settings (0.5.0 step 3)
- `POST /api/open-setting {setting}` with `setting` limited to `items_file`, `template_file`, `table_layout_file`, `output_dir` (Literal → 422 otherwise); opens only the **saved** path, never a path from the browser (same safety rule as `/api/open`). The GUI refuses with "Save settings first" when the field differs from the saved value.
- Table layout without a layout file opens the item database (the layout sheet lives there).
- The output folder uses the existing opener with `folder=False` on the directory: `os.startfile`/`open`/`xdg-open` open a directory itself on every platform, so `opener.py` needed only docs.

## 2026-11-24 – ID column pick list (0.5.0 step 2)
- `GET /api/headers?items_file=&layout_file=&layout_sheet=` (local only) reads only the header row of the file in the **Settings field, not the saved setting**, so the list follows a database being chosen. Same data-sheet rule as loading (layout sheet skipped only when no separate layout file). `#` and `*` headers are left out: they can never be the ID column.
- GUI: a `<select>` replaces the text field when headers were read; on error the text field stays with a hint (error text in its tooltip). A `<datalist>` was rejected: browsers filter its options by the current text, so with "ID" filled in the other headers would not show.
- A saved ID column the database lacks stays selectable, marked "(not in this database)", so opening Settings never changes the setting silently. Stale answers are dropped with a request counter.

## 2026-11-24 – `\blank` marker for blank columns (0.5.0 step 1)
- User's 0.4.0 test: `-` "did not work at all" and several `-` were "not allowed". A plain `-` (also repeated) worked in tests; the likely cause is autocorrect turning it into `–` (read as an unknown name → warning; twice → "mapped twice" error). The user's file was not at hand to confirm.
- User's choice: **`\blank`** (matched ignoring case and outer spaces) is the documented marker – clearer and not touched by autocorrect. `-` and look-alikes (`–` `—` `−` `‐` `‑` `‒`) still mean blank so 0.4.0 layout files keep working (`LEGACY_BLANK_MARKERS`). `\blank*` is an error. The "mapped twice" message now suggests `\blank`.

## 2026-11-20 – GitHub release status
- A release is published as a GitHub **pre-release** and promoted to a full release once the user has checked it on Windows. On 2026-11-20 the user promoted `v0.2.0` and `v0.3.0` (`v0.3.0` = Latest); `v0.4.0` stays a pre-release until its Windows check.

## 2026-11-20 – Windows start script (0.4.0 step 8)
- `start_dlg.bat` calls `%~dp0.venv\Scripts\python.exe -m dlg %*` directly instead of activating the venv (same effect, no PowerShell execution-policy issue); `cd /d "%~dp0"` so shortcuts and paths with spaces work.
- `pause` only on failure (missing `.venv`, non-zero exit), so a normal Exit closes the window but errors stay readable.
- File is plain ASCII with **CRLF**; `.gitattributes` `*.bat text eol=crlf` keeps it so on every checkout (cmd.exe labels/`goto` can fail with LF). Not runnable on Linux: `tests/test_start_script.py` checks endings and key lines (read as bytes: `read_text` hides CRLF). **Needs a real Windows run** in the release check.

## 2026-11-20 – Word table check dialog (0.4.0 step 7)
- `GET /api/layout` (not local-only, like `/api/items`): `source`, `header_rows`, `columns` (label, user_input, blank), `cells` (spans), `widths` as fractions summing to 1, `warnings`. Same `load_data()` as items/export, so the check always matches what export would do; layout errors give the same 500.
- Automatic table: one header row of the shown columns; widths from `column_weights` over **all** items (the export uses the selected ones; the dialog says so).
- GUI: "Check Word table…" button in the export row opens a `<dialog>`; the header is drawn as an HTML table with `rowSpan`/`colSpan` and a `<colgroup>` of percentages (`table-layout: fixed`). `headerRows()` in `logic.js` groups cells per row (Node-tested). Fetched fresh on every open.
- Checked visually with headless Firefox (scratch copy of the static files, data embedded): merges, widths, mapping row and warnings render correctly. Gotcha: `.layout-table td` outranks a bare `.layout-blank`, so the state classes are qualified (`.layout-table td.layout-blank`).

## 2026-11-20 – ISO dates in the GUI (0.4.0 step 6)
- `formatDateTime()` in `logic.js`: local time as `YYYY-MM-DD HH:MM` (no seconds), built from `Date` getters, not `toLocaleString()` (browser-language dependent). Invalid input is returned unchanged. Used by the session library "Modified" column and as `sessionLabel`'s default formatter. Server timestamps stay ISO 8601 UTC; library sorting still compares those strings.
- Node test builds dates from local components, so it passes in any `TZ` (checked with UTC+1, America/Los_Angeles, Asia/Kolkata).

## 2026-11-20 – Export summary of empty input cells (0.4.0 step 5)
- `ExportResponse.empty_inputs` (only columns with ≥ 1 empty cell, in **Word table order**) and `empty_input_text` (`''` when the TBD setting is off). Counted **always**, not only with TBD on: the point is to notice missing input before the document goes out.
- GUI: `emptyInputsText()` in `logic.js`; the export status becomes `warn` when there are empty input cells or layout warnings.

## 2026-11-20 – "TBD" for empty input cells (0.4.0 step 4)
- Applied **on the items at export** (`docgen.fill_empty_inputs`, called from `/api/export`), not in the table builder: one place for the layout and automatic tables, blank layout columns have no key so are never filled, and the per-column counts it returns feed step 5.
- Only input columns that are **in the Word table** are filled (layout: `column_keys`; automatic: all shown columns). Space-only values count as empty. Typed values in the browser/session are never changed.
- Config: `mark_empty_inputs` (TOML bool, strictly `true`/`false`) and `empty_input_text` (stripped, 1–100 chars, checked on load and in `PUT /api/settings`). The GUI sends `TBD` when the field is emptied, so a cleared field never blocks saving the other settings.

## 2026-11-20 – Lenient column matching (0.4.0 step 3)
- In `apply_layout`, via `_match_column`: exact name first, else `" ".join(name.split()).casefold()` equality. A loose match gives a warning and the layout column is **renamed to the database name**, so item keys, session `user_values` and input columns all use the database spelling.
- Loose match on two database columns → `LayoutError` (no guessing). Two mapping cells resolving to the same column (e.g. `Volt` and `volt`, or `Lot*` and `LOT*`) → `LayoutError` "both map the column" (the exact duplicate check in `parse_layout` cannot see these).
- Header text in a one-row header keeps the user's spelling from the sheet.

## 2026-11-20 – Blank Word columns and layout warnings (0.4.0 steps 1–2)
- `TableLayout.columns` is now a list of `LayoutColumn` (name, user_input, **blank**, ref = Excel cell) instead of `models.Column`: blank columns are Word-only and must never reach the browser table or the session. `column_keys` gives `None` for blank columns; docgen writes `""` for them (no reliance on a missing key in `Item.values`).
- `TableLayout.warnings`: `parse_layout` adds one per empty mapping cell; `apply_layout` adds one per unknown non-`*` name and now returns **`(table, layout)`** (layout copied via `dataclasses.replace`, inputs untouched). Unknown names keep their text (label `Colour (blank)`, and the header text in a one-row header).
- `-` → blank, no warning. `-*` is an error (a blank column cannot be an input column). Table span unchanged (first → last *filled* mapping cell; `-` counts as filled).
- API: `ItemsResponse.warnings`, `ExportResponse.warnings`; `word_columns` holds display labels (blank columns marked `(blank)`). GUI: `layoutWarningText()` in `logic.js`; warn status on start, after Settings save and after export; ⚠ on the "Word table" label, warnings in its tooltip.
- Step 2: unmapped database columns were already allowed; covered by `test_unmapped_database_columns_are_allowed` and a README sentence.

## 2026-11-20 – 0.4.0 planning decisions (user, plan approved)
- **`-` placeholder** in a mapping cell = blank Word column on purpose (no warning, works at the table edge); the table span stays first → last filled mapping cell so notes beside the table are never picked up.
- Optional steps O1–O4 (preview, lenient matching, `start_dlg.bat`, export summary) all taken into 0.4.0.
- Source: user's Windows test of the 0.3.0 pre-release. Background: the tool is being prepared for a real database where some Word columns will have no database counterpart.
- **"To be filled in by the user" = the existing `*` input column**, typed in the tool. It already works for columns the database lacks (0.3.0 appends them); no new marker in the layout sheet.
- **Missing data is a warning, not an error:** an empty mapping cell inside the table or an unknown non-`*` name → blank Word column + warning.
- **"TBD" option:** a setting writes a text (default `TBD`) into empty cells of **input (`*`) columns only** (user choice over "input + blank columns" and "every empty cell").
- **ISO dates:** the non-ISO dates seen were the session library's "Modified" column (browser locale). Excel date cells are already `YYYY-MM-DD`.
- Database columns that are not mapped are fine (already the case); only documented and tested.

## 2026-11-19 – Open document / folder after export (0.3.0 step 7)
- `POST /api/open {file_name, folder}` (local-only, 204). It takes a **plain file name, not a path**: it must equal `Path(name).name`, contain no `/` or `\`, end in `.docx` and exist in the *current* output folder (400/404 otherwise). The browser can therefore never make the server open another file or start a program.
- `dlg/opener.py` `open_path(path, folder)`: on Windows `os.startfile` for the document and `explorer "/select,<path>"` for the folder (file highlighted; Explorer's exit code is meaningless, so it is not checked); on macOS `open` / `open -R`; elsewhere a detached, silent `xdg-open` (file or parent folder). `OSError` (e.g. no xdg-open) → `OpenError` → 500 with message.
- The opener is injected into `create_app(opener=...)`, so tests and the browser check record calls instead of opening programs on the desktop. The real commands are only tested by mocking `subprocess.Popen`/`os.startfile`: **still to check on Windows with real Word/Explorer.**
- GUI: "Open document" / "Open folder" stay hidden until the first successful export, then act on that export's file name.

## 2026-11-19 – Table font size (0.3.0 step 6)
- Setting `table_font_size` (pt, a TOML number; `0` = keep the template's size), valid range 4–72 in half-point steps (`config.font_size_problem`, shared by the config loader and `PUT /api/settings`). GUI: a number field in Settings; empty = 0. The GUI refuses `validity.badInput` itself, because `Number('')`/NaN would otherwise turn a typo into "template font" (and `JSON.stringify(NaN)` is `null`, which the API reads as "unchanged").
- `docgen._set_font_size` sets the size on every run **and every paragraph mark** (`w:pPr/w:rPr/w:sz` + `szCs`). Word sizes an empty cell by its paragraph mark, so empty cells would otherwise keep the template size and make rows taller. It walks `w:tc` elements so merged cells are handled once. `rPr` is appended to `pPr` after `jc` (schema order; only `sectPr`/`pPrChange` may follow, never in cells).
- **Compact cells (user decision, option 2 of 3):** the example template's document defaults are 10 pt space after each paragraph and 1.15 line spacing. These apply inside the table, so at 7 pt the rows were barely lower (seen in the LibreOffice rendering). When a font size is set, cell paragraphs therefore also get 0 space before/after and single line spacing. With size 0 the template's spacing is kept untouched. The rejected options were "always compact" and "leave it to the template".

## 2026-11-19 – Word table layout sheet (0.3.0 step 5)
- **User decisions:** the mapping row is **not printed** (only the rows above it form the header, so a title can span down through all levels; with no rows above, the mapping names are a one-row header). The header style stays fixed: bold, grey, vertically centred, and merged cells also centred horizontally. It is not copied from Excel.
- `dlg/layout.py`: `load_layout(path, sheet, required)` → `TableLayout(columns, header_rows, cells: HeaderCell(row, col, text, row_span, col_span), widths, source)`. The workbook is opened in **full mode** (read-only mode has no merged cells or column widths). The sheet name is matched exactly first, then ignoring case.
- **Rules:** the table spans the first to the last filled cell of the mapping row, and gaps are an error. Header rows run from the first row with text in those columns. Unrelated merges outside the table are ignored. A merge that partly sticks out of the table is an error, and so is **any merge touching the mapping row**. Gotcha: Excel/openpyxl erase the text of all but the top-left merged cell, so a title merged down into the mapping row erased that column's name and the table silently started one column later. A test caught this.
- **Widths:** openpyxl stores one `ColumnDimension` per *group* of columns (`min`..`max`) and reports a made-up width of 13 for columns without one. So only entries with `customWidth` are used; the rest get `sheet_format.defaultColWidth` or Excel's 8.43.
- `apply_layout(table, layout)` merges the mapped columns into the browser table: `X*` makes a database column an input column (sheet values ignored, ID column refused), input columns missing from the database are appended, and an unknown non-input column → error listing the available ones. Mapping names refer to *shown* columns: a `#` column cannot be mapped (it stays ignored completely).
- **Data sheet:** `ExcelItemSource(skip_sheet=)` reads the first sheet that is *not* the layout sheet, so the layout sheet may come first. It is only skipped when the layout lives in the database workbook.
- **Settings:** `table_layout_file` (optional, `""` = the item database) and `table_layout_sheet` (default `Word layout`). A missing sheet in the database workbook → automatic table; a separately chosen file must contain the sheet (error otherwise). Layout errors → 500 on `/api/items` and export, prefixed "Word table layout:", so the GUI shows them like database errors. A change to either setting reloads the items.
- `/api/items` adds `layout` (source text, `""` = automatic) and `word_columns`; the GUI shows "Word table: … (n columns)" next to the database name, with the column list as a tooltip.
- **docgen:** `_build_table(..., layout)` creates `header_rows` rows, sets the column widths on *every* cell **before** merging (python-docx adds up the widths of merged cells), then merges per `HeaderCell` and marks all header rows `tblHeader` (repeated on each page). Without a layout, the same code builds one header row from the column names.
- Example: `tools/make_examples.py` also writes `data/layout_example.xlsx` (merges across and down, an input column only in the layout). It is a separate file, so the example database still shows the automatic table and the existing tests are unchanged. Re-running the script rewrites the other example files with new zip timestamps but the same content; don't commit those. Checked visually: LibreOffice rendering of the exported table.
- README gained a "Word table layout" section now (not at release), so the user can try it.

## 2026-11-19 – Save to… (0.3.0 step 4, reduced)
- Step 4 was reduced with the user to "Save to…" so they can try it out. Opening single `.json` files directly was dropped for now, since the library's Other folder tab already loads from any folder.
- `POST /api/sessions` takes an optional `folder` (absolute, existing, local-only, checked inside the handler because a plain save must keep working for remote clients) and now returns the session plus `path` (`SavedSession`).
- GUI: a "Save to…" button opens the folder dialog at the shared library (else My sessions). Both libraries are listed first under "Go to…" (`openBrowse({shortcuts, selectLabel})`), and the button reads "Save here". Plain Save still writes to My sessions.
- Overwrite question: for Save to…, it is skipped only when the same-named session in the target folder *is* the current session's file (`sessionPath`); for plain Save, the previous rule applies. The header shows "(shared library)" or "(other folder)" for the current session's location. `libraryKind(folder)` maps a folder to its library by comparing paths, ignoring trailing separators.

## 2026-11-19 – Session library browser (0.3.0 step 3)
- **Path-based library API** (all local-only, since they read/delete files by path): `GET /api/library?folder=` (empty = `sessions_dir`; a missing user library is just empty because it is created on first save, while another missing folder → 404) returns `{folder, sessions: [summary + file + path], skipped: [{file, error}]}`. `GET`/`DELETE /api/library/session?path=`. The name-based `/api/sessions` endpoints stay for saving into the user library and for the overwrite check.
- `SessionStore.scan()` reports unreadable files (the GUI lists them as "not listed"), and `list()` is built on it. `delete_file` first parses the file as a session, so a wrong path can never delete an unrelated file. Only `.json` files are accepted.
- **Settings:** `sessions_dir` (now changeable at runtime: the store is created per request, like the item source) and new optional `global_sessions_dir` (`""` in the file / `None` in memory, `_OPTIONAL_PATH_KEYS`). Changed values must be existing absolute folders; `""` unsets the shared library. They are set from the library dialog ("Change folder…"), not from the Settings panel, which avoids two places to edit them.
- **GUI:** "Session library…" button replaces the Saved drop-down. A modal dialog has tabs My sessions / Shared library / Other folder (other = any folder via Browse, not persisted; the browse dialog opens on top of it), plus a search box (all terms over name, configuration, file, database) and a table sortable by Name, Configuration, Items, Modified, File (default newest first, `aria-sort`). Click selects; double-click, Enter or Load loads; arrow keys move. Delete asks first, with a warning in the shared library. Helpers `filterSessions`/`sortSessions` live in `logic.js` (Node-tested). Blank configuration sorts last, the same as in the filter lists.
- **Loading from the shared library or another folder:** the header shows "(from the shared library)", and saving writes into My sessions. The "overwrite?" check therefore fires whenever a same-named session exists in My sessions, unless the current session came from My sessions itself (state `sessionKind`/`sessionPath`).

## 2026-11-19 – Template file in Settings (0.3.0 step 2)
- `template_file` joins `GET`/`PUT /api/settings` and the Settings panel ("Word template" + Browse). Like the output folder, only a *changed* value is validated, so a template that has since gone missing doesn't block saving other settings (export reports it then).
- A changed template is checked on save, not just at export: absolute path, `.docx`, readable by python-docx, and has the `{{DECLARED_LIST}}` paragraph (`docgen.check_template`, which shares `_open_template` with export). `.dotx` is not accepted: python-docx cannot open Word template packages.
- `/api/fs` takes `ext` (`.xlsx` default, `.docx`; allowlist `BROWSE_EXTENSIONS`, others → 400). The GUI dialog's `openBrowse({ext})` shows the extension in its hints. Word lock files `~$*.docx` were already hidden by the `~$` rule.

## 2026-11-19 – Windows test fixes (0.3.0 step 1)
- **Caching:** an HTTP middleware sets `Cache-Control: no-cache` on every response (GUI files and API) unless one is already set. The browser may still cache, but revalidates first; `StaticFiles` sends ETag/Last-Modified, so an unchanged file costs only a 304. Before, browsers cached `app.js`/`logic.js` heuristically and kept the old version after an update.
- **Version:** `dlg.get_version()` reads `pyproject.toml` of the checkout first, then the installed metadata. Gotcha: with the editable install (`pip install -e`), the metadata keeps the version from install time and goes stale after a `git pull`. A `pyproject.toml` of another project is ignored (name must be `dlg`). `GET /api/info` → `{version}`; shown as `vX.Y.Z` in the header (not awaited, cosmetic).
- **File-name field:** typing, including deleting the last character, keeps the user's text. Before, an emptied field was refilled with the suggestion immediately, so the old name snapped back mid-edit. Now the suggestion only returns when the field is *left* empty (blur), on Reset name (disabled while following the suggestion), on session load, or when exporting with an empty field.
- `output/` (default export folder) is git-ignored.
- Checked in headless Chromium with real Backspace key events (scratch script over DevTools protocol).

## 2026-11-19 – 0.3.0 planning decisions (user, not yet implemented)
- **Word table layout (step 5) is drawn in Excel, not in the Word template:** header rows hold free text; merged cells (across and down) become merged cells in Word. The last row in use is the mapping row: each cell names a data-sheet column, data rows follow beneath in that order.
- Default location: sheet "Word layout" inside the database workbook; a "Table layout" setting can point to another `.xlsx` file and sheet.
- A column ending in `*` is an input column in either place (data sheet or mapping row). A mapping-row input column does not have to exist in the database; the browser table shows it as an input column.
- Only mapped columns appear in Word, in mapping order; `#` still hides columns from the browser table. No layout sheet → current automatic table. Unknown column in the mapping row → error listing the available columns.
- Excel column widths in the layout sheet set the relative Word column widths, scaled to the table width.
- **Session library (steps 3–4):** "loading other sessions" means opening session files from any folder. Library = user folder (`sessions_dir`) + global/shared folder (new setting) + any folder via Browse. Merging several sessions into one selection → backlog (user wants to think it through).
- The Template-file setting (step 2) stays, but is no longer a prerequisite for step 5.
- **Table font size (step 6)** is a separate setting (default = template font), not read from the layout sheet's mapping row.

## 2026-11-18 – Exit button (0.2.0 step 10)
- `POST /api/shutdown` (local-only, 202) schedules `on_shutdown` as a FastAPI background task, so the response is sent before the server begins to stop. `create_app(..., on_shutdown=None)` → 503 "use Ctrl+C" (tests/programmatic use).
- The launcher builds `uvicorn.Server(uvicorn.Config(...))` itself instead of `uvicorn.run`, and `on_shutdown` sets `server.should_exit = True`: uvicorn's normal graceful shutdown (finishes open requests, process exits with code 0). Verified end to end: clicking Exit in headless Chromium ends the server process.
- GUI: Exit button top right; confirms (stronger wording with unsaved changes); afterwards hides the app, shows a "stopped" panel, clears the dirty flag (no "leave page?" prompt) and tries `window.close()` (only works for script-opened tabs).
- Gotcha: author CSS `display: flex/grid` on `header`/`main` overrides the `hidden` attribute, so "hidden" elements stayed visible; the check passed because it read the attribute. Added a global `[hidden] { display: none !important; }`, and browser checks now assert the computed `display`.

## 2026-11-18 – Output file name & location (0.2.0 step 9)
- `POST /api/export` now **writes** `<output_dir>/<name>.docx` (folder created) and returns `{path, file_name, count}`; the browser download, `render_to_bytes` and `DOCX_MEDIA_TYPE` are gone. Request adds `file_name`, `configuration_name`, `overwrite`.
- Existing file without `overwrite` → 409; the GUI confirms and resends with `overwrite: true` (`api()` errors now carry `status`).
- File names are **validated, not silently changed** (user sees exactly what is written): Windows-forbidden characters `< > : " / \ | ? *` and control chars → 400 on every platform (a name that works on Linux must work on Windows); reserved device names (`CON`, `NUL`, …; shared `WINDOWS_RESERVED_NAMES` from `sessions.py`) → 400; trailing dots/spaces stripped (Windows drops them anyway); `.docx` added if missing (case-insensitive).
- Atomic write: save to `~<stem>.tmp.docx` next to the target, then `os.replace`. `PermissionError` (target open in Word on Windows) → `OutputLockedError` → 423 "close it in Word"; temp file removed.
- `{{CONFIGURATION_NAME}}` is replaced in body paragraphs, (nested) table cells and all headers/footers that are not linked to the previous section (touching a linked one would create an empty header). Replaced **before** the item table is inserted so item data containing the placeholder text is never substituted. Placeholder inside one run keeps that run's formatting; one split across runs is collapsed into the first run. Text boxes are not searched.
- GUI: File name field next to Export, suggested from configuration → session → `declared_list` (Windows-forbidden characters become `_` in the suggestion). Once the user types a name it sticks; emptying the field resumes suggestions; loading a session resets to the suggestion. Enter in the field exports.
- Test gotcha: `Config()` defaults `output_dir` to the project's `output/`, so every exporting test must set `output_dir=tmp_path / ...`.

## 2026-11-18 – Paths & browsing (0.2.0 step 8)
- Browsers cannot reveal real file paths, so the local server lists folders: `GET /api/fs?path=&files=` (`dlg/filebrowser.py`, stdlib only). Empty path = home; a file path lists its folder (dialog opens at the current file). Roots: Home + drives (`os.listdrives()` on 3.12+, else drive-letter probe) on Windows, Home + `/` elsewhere. Hidden: dot-files, Office lock files `~$*.xlsx`, Windows hidden attribute. Sorting case-insensitive. 404 missing / 403 unreadable.
- `GET`/`PUT /api/settings`: `items_file`, `id_column`, `output_dir`. Everything is validated before anything changes; on a failed config write the in-memory values are rolled back. Saved with `save_config` (rewrites the file; user comments are lost — acceptable, file is tool-generated).
- **ID column added to the GUI settings** (not in the original step): the browser check showed a database with another ID header (`Part No`) is unusable without editing the config file, and the real ID header is not yet known.
- Gotcha: the default output folder does not exist until the first export, and the GUI always sends all fields, so validating an *unchanged* `output_dir` blocked every save. Only changed values are validated now.
- Paths must be absolute (a relative path would resolve against the server's working folder).
- **Local-only:** `/api/fs` and `/api/settings` require the client to be `127.0.0.1`/`::1` (FastAPI dependency `require_local`), so they stay local even with `--host` on a network. Tests use `TestClient(client=("127.0.0.1", …))`.
- The item source is now created per request from the current config (`source()`), so a new database applies without restart. The launcher passes the config path to `create_app(config, config_path)`; with `None` (tests) changes stay in memory.
- GUI: collapsible Settings panel, opens automatically when the database fails to load; `<dialog>` browse dialog (Go to…, Up, editable path + Go/Enter, folders then files, double-click selects a file; folder mode selects the current folder). After a database change, filters on vanished columns are dropped and unknown selected IDs are deselected with a warning.

## 2026-11-18 – User-input columns (0.2.0 step 7)
- Header ending in `*` (trailing whitespace before it allowed, `Lot *` → `Lot`) marks an input column: `Column.user_input = True`. The sheet's cells in that column are **ignored** (values come only from the user), so `Item.values` holds `""` there. A header of only `*` is skipped; `X` + `X*` is a duplicate-header error; the ID column may not be an input column. `#X*` is simply omitted.
- Merging happens in one place per side: `ItemTable.with_user_values()` (server, export) and `withUserValues()` (GUI: table, search, filter lists). Both only fill input columns, so a session/request can never override database data.
- Export request carries `user_values`; the Word table shows them at the column's sheet position like any other column.
- GUI: input cells are `readOnly` (not `disabled`) for unselected rows so a click still reaches the cell: clicking one selects the row and focuses the input. Text-input `change` events are ignored by the selection handler (only checkboxes toggle). Typed values stay in memory when a row is deselected (reappear if reselected) but are dropped on save (selected items only).
- Example database has a `Serial number*` column.

## 2026-11-18 – Configuration name in the GUI (0.2.0 step 6)
- "Configuration" text field (max 500) under the session name; saved with the session (trimmed by the API), filled on load; editing it marks the session as changed. Enter saves.
- Saved list entry: `Name — Configuration — n item(s) — date` (configuration omitted when empty); full text also as tooltip. Header shows `Session: … · Configuration: …` after load/save, hidden after deleting the current session. Label builders `sessionLabel`/`currentLabel` live in `logic.js` (Node-tested).
- Saving under a new name keeps the field's configuration name ("save as" copies it).
- Gotcha (test tooling): `pkill -f "<pattern>"` also matched the shell running it, killed the shell and left a test server alive on the port, so a later run talked to the old server. Stop background test processes by PID (`$!`) instead.

## 2026-11-18 – Session schema v2 (0.2.0 step 5)
- `schema_version` 2 adds `configuration_name` (str) and `user_values` (`{item_id: {column: value}}`). `sessions.migrate()` upgrades raw data one version per step (v1 → v2 just sets the version; model defaults fill the new fields). The file on disk is only rewritten on the next save.
- On save, `user_values` keeps only non-empty values of *selected* items (values of deselected items are dropped), in selection order. API strips `configuration_name`.
- **Name-collision fix:** a session is identified by the exact `name` inside the file, not by the filename. Lookup tries `<safe name>.json` first and checks the stored name; otherwise scans the folder. New sessions get the first free filename (`x.json`, `x (2).json`, ...). `Path.exists()` follows the file system, so case-only differences collide correctly on Windows (separate files there, same as Linux). Old v1 files with sanitised names are still found by their real name.
- A corrupt file at the preferred path is reported (422/400) rather than silently skipped, as before. Unrelated corrupt files are skipped during scans.
- Windows device names (`CON`, `NUL`, `COM1`, ...) get a `_` prefix in the filename.
- GUI: session-name "overwrite?" check is now exact (case-sensitive), matching the server. Until steps 6–7, the GUI keeps the loaded session's `configuration_name`/`user_values` and sends them back on save, so nothing is lost.

## 2026-11-18 – Excel-style column filters (0.2.0 step 4)
- State: `filter.columns = {column: Set(allowed values)}`; a column is absent when unfiltered. Blank cells are the value `""`, listed as "(Blanks)" (last in the list); typing "blank" finds them.
- Like Excel: a column's value list only shows values from rows passing the *other* column filters (not its own, not search/selected-only). With text typed in the panel, OK keeps only the listed *and* ticked values. All values ticked = filter removed. OK is disabled when nothing is ticked (would hide everything).
- Value list sorted with natural order (`A2` before `A10`), case-insensitive.
- Filters are view state: not saved in sessions, reset on reload.
- Panel: one shared `role="dialog"` element, `position: fixed`, clamped inside the window; Escape/Cancel/outside click cancel; focus returns to the column's button. Closed on window resize (position would go stale).
- Pure logic in `logic.js` (`filterValues`, `matchesQuery`, `chooseFilter`, `filterItems`), Node-tested. UI checked in headless Chromium driven over the DevTools protocol (scratch script, not part of the repo: Playwright's Python package isn't installed).

## 2026-11-18 – Columns from the Excel file (0.2.0 step 3)
- Model: `ItemTable(id_column, columns: list[Column], items)`, `Item(id, values: dict[column -> text])`. `values` holds every shown column (incl. the ID column) in sheet order, `""` for empty cells. `Column` is an object (not a bare string) so step 7 can add a `user_input` flag without changing the API shape.
- `ItemSource.load() -> ItemTable` replaces `load_items()`. Fixed `name/description/category/extra` fields, `TABLE_COLUMNS`, the docgen `Column` dataclass and the category dropdown are gone.
- Headers are stripped; `#`-prefixed and empty headers are skipped; duplicate shown headers are an error (values are keyed by header). Missing ID column → error naming the `id_column` setting and listing the available columns. Empty sheet → error.
- Cell text: dates without time → `YYYY-MM-DD`; whole floats → no `.0`.
- Word column widths: weight = max(average text length, longest single word incl. header), clamped 4..40, scaled to the text width. Keeps codes unbroken and stops one long description column from squeezing the rest.
- Config: `id_column` (default `ID`, must be non-empty). Settings missing from an existing config file are **appended** with defaults (not rewritten, so user edits/comments survive), so new settings become visible to the user.
- Sessions are unchanged (IDs only), so v1 files keep working; if `id_column` is changed to a different column, old sessions' IDs will no longer match (reported as unknown on load).
- Example database gets a `#Internal note` column to demonstrate the omit marker.

## 2026-11-18 – README for Linux and Windows (0.2.0 step 2)
- Windows commands use `.venv\Scripts\python` directly (works in PowerShell and cmd without activation); `py -3` launcher for creating the venv.
- `".[dev]"` in double quotes: cmd does not treat single quotes as quoting.
- Gotcha: PowerShell may block `Activate.ps1` (execution policy); README offers calling the venv Python directly or `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Windows paths in `config.toml`: doubled backslashes in `"..."`, or `'...'` literal strings, or forward slashes (checked with `tomllib`).

## 2026-11-18 – 0.2.0 scope update after Windows test
- Windows test: the exported `.docx` opens correctly in real MS Word.
- **Columns come from the Excel file** (names, number, order); nothing is hard-coded. The ID column name is a config setting `id_column` (default `ID`) because the real database's ID header is not known yet; IDs must be unique (sessions store selections by ID). Missing ID column → clear error naming the setting.
- **Omit marker:** a header starting with `#` (e.g. `#Internal note`) is ignored everywhere: not shown, not searchable, not exported. Empty headers are ignored as before.
- **User-input marker** stays a trailing `*`; markers are stripped for display/export.
- **Filtering:** the single category dropdown is replaced by Excel-style filters on every column (distinct-value checklist + text box), combined with the global search.
- Word table: Excel columns in sheet order, widths derived from content length (no per-column config). The Word table contains exactly the non-omitted Excel columns – the automatic `No.` column is dropped.
- README must give setup/run instructions for both Linux and Windows.
- Order: column model before user-input columns, since `*` columns build on it.

## 2026-11-17 – 0.2.0 design decisions
- **Config file:** TOML (read with `tomllib`, small hand-written writer), one per user, created with defaults on first run. Linux/macOS `$XDG_CONFIG_HOME/dlg/config.toml` (default `~/.config/dlg/config.toml`), Windows `%APPDATA%\dlg\config.toml`, override `--config <path>`. Replaces `DLG_*` env vars. Settings: `items_file`, `template_file`, `sessions_dir`, `output_dir`, `host`, `port` (+ `id_column` from 2026-11-18).
- **Folder/file browsing:** server-side browser dialog in the GUI (no `tkinter`), localhost only.
- **Output:** written to `output_dir` only (no browser download) under a user-given name (default from the configuration name); GUI shows the saved path. `{{CONFIGURATION_NAME}}` placeholder in the template.
- **User-input columns:** header ends with `*`; values per selected item saved in the session and written as extra Word columns.
- **Session schema v2:** `configuration_name`, `user_values` (`{item_id: {column: value}}`); v1 files still load; filename-collision fix (`a/b` vs `a_b`) in the same change.
- **Exit button:** `POST /api/shutdown`, localhost only; GUI shows "server stopped".

## 2026-11-17 – Versioning and documentation layout
- Semantic versioning, annotated git tags (`v0.1.0` = first workable version). Version lives in `pyproject.toml` and matches the tag. Session `schema_version` is separate from the app version.
- Short-lived feature branches merged into `main`; tag `main` at each release.
- `PLAN.md` holds only the current release plus links; finished phases move to `docs/archive/` at release time.
- `my_notes.md` is the user's private scratch file (git-ignored); decisions from it are copied into these docs.
- The tool is developed on Linux but must also work on Windows; each user has a personal config file, created on first run or when missing.

## 2026-11-17 – Config file (0.2.0 step 1)
- `src/dlg/config.py`: `Config` dataclass, `load_config` (creates defaults if missing), `save_config` (atomic, hand-written flat TOML via JSON string escaping so Windows backslashes are safe), `default_config_path` (XDG/`~/.config` or `%APPDATA%`).
- Relative paths in the file resolve against the config file's folder; defaults are absolute paths in the project folder (so the file written on first run is explicit). Unknown keys are ignored; wrong types / bad TOML raise `ConfigError` (launcher prints it, exit code 2).
- `Settings` and the `DLG_*` env vars are gone. The module-level `app = create_app()` was removed because importing `dlg.app` would create a config file as a side effect; the launcher passes `create_app(config)` to uvicorn (so `uvicorn dlg.app:app` no longer works; use `python -m dlg`). Tests never touch the real user config.

## Carried over from 0.1.0 (still relevant)
- **Stack:** FastAPI + pydantic + uvicorn, vanilla HTML/JS, `openpyxl` (read), `python-docx` (write).
- **Item DB** sits behind the `ItemSource` interface (Excel in v1). IDs are always strings; duplicate IDs / missing ID or Name headers raise `ItemSourceError`; unmapped columns go to `Item.extra`.
- **Sessions:** JSON validated by pydantic, atomic writes, newer `schema_version` refused. (Name-collision gotcha fixed in 0.2.0 step 5.)
- **Word export:** placeholder paragraph must be exactly `{{DECLARED_LIST}}` in a landscape section; columns defined in `TABLE_COLUMNS`; rows follow database order. Gotchas: keep the section break when the placeholder paragraph holds it; set `tblGrid` widths (LibreOffice); keep `w:tblPr` child order (Word). Not yet verified in real Word.
- **API:** Excel re-read on every request; export rejects empty (400) / unknown IDs (422). Session routes use `{name:path}`.
- **GUI:** pure logic in `logic.js` (Node-testable); data written with `textContent` only (no `innerHTML`). Unknown IDs in a loaded session are dropped with a warning.
- **Security:** default bind is 127.0.0.1 because there is no authentication.
