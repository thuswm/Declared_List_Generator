# Declared List Generator (DLG)

Pick items from a database in your browser, save the selection as a session,
and export a Word document containing the declared list as a table.

## Setup

Requires Python 3.11 or newer. The project's dependencies are installed into a
virtual environment (`.venv`) in the project folder, so a plain `python -m dlg`
from the system Python fails with `No module named dlg`. Either activate the
venv or call its Python directly (both shown below).

All commands are run from the project folder. Each setup step is needed only once.

### Linux / macOS (bash, zsh)

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'          # drop '[dev]' if you don't need the tests
.venv/bin/python tools/make_examples.py    # writes the example database, table layout and template
```

### Windows (PowerShell or Command Prompt)

Install Python from [python.org](https://www.python.org/downloads/windows/)
and tick *Add python.exe to PATH* in the installer (otherwise `python` may start
the Microsoft Store instead). Then:

```bat
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\python tools\make_examples.py
```

Use double quotes around `".[dev]"`: Command Prompt does not understand single quotes.
On Windows this also installs `pywin32`, which DLG needs to work on documents
open in MS Word (*Open from Word…*). After updating from a version before 0.8.0,
run the `pip install` line again to get it.

## Run

Linux / macOS:

```bash
.venv/bin/python -m dlg                    # starts the server and opens the browser
```

Windows:

```bat
.venv\Scripts\python -m dlg
```

Or **double-click `start_dlg.bat`** in the project folder: no console commands
needed. For a desktop icon, right-click `start_dlg.bat` → *Show more options* →
*Send to* → *Desktop (create shortcut)*. A console window stays open while the
tool runs; closing it (or **Exit** in the browser) stops the tool. If `.venv`
is missing or the tool stops with an error, the window stays open so the
message can be read. Arguments are passed on, e.g. `start_dlg.bat --port 8001`.

Alternatively, activate the venv once per terminal and then use plain `python -m dlg`:

| Shell              | Activate                         |
|--------------------|----------------------------------|
| bash / zsh         | `source .venv/bin/activate`      |
| PowerShell         | `.venv\Scripts\Activate.ps1`     |
| Command Prompt     | `.venv\Scripts\activate.bat`     |

If PowerShell refuses to run `Activate.ps1` ("running scripts is disabled on this
system"), either call `.venv\Scripts\python` directly as above, or allow local
scripts once for your user:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Options: `--config`, `--port 9000`, `--no-browser`, `--host`. The server listens on
`127.0.0.1` only by default. There is no authentication, so do not expose it
on an untrusted network. If the port is already in use, pick another with
`--port`. Stop the tool with the **Exit** button at the top right of the page
(it warns about unsaved changes first), or with Ctrl+C in the terminal.

### Configuration

Each user has a personal TOML file, created with defaults the first time the
tool starts (or whenever it is missing; delete it to reset):

| Platform      | Location                                                   |
|---------------|------------------------------------------------------------|
| Linux / macOS | `$XDG_CONFIG_HOME/dlg/config.toml`, else `~/.config/dlg/config.toml` |
| Windows       | `%APPDATA%\dlg\config.toml`                                |

Use a different file with `python -m dlg --config path/to/config.toml`.

To open it for editing: `xdg-open ~/.config/dlg/config.toml` (Linux),
`notepad "$env:APPDATA\dlg\config.toml"` (PowerShell) or
`notepad "%APPDATA%\dlg\config.toml"` (Command Prompt).

| Key             | Default                                    | Meaning                                  |
|-----------------|--------------------------------------------|------------------------------------------|
| `items_file`    | `data/items.xlsx` (in the project)         | Excel item database                      |
| `template_file` | `templates/declared_list_template.docx`    | Word template                            |
| `sessions_dir`  | `sessions/` (in the project)               | Folder for session files ("My sessions") |
| `global_sessions_dir` | empty                                | Shared session library, e.g. on a network drive ("Shared library") |
| `output_dir`    | `output/` (in the project)                 | Folder for generated Word documents      |
| `id_column`     | `ID`                                       | Header of the item-database column holding the unique item IDs |
| `table_layout_file` | empty                                  | Workbook with the Word table layout; empty = the layout sheet inside the item database |
| `table_layout_sheet` | `Word layout`                         | Name of the layout sheet                 |
| `table_font_size` | `0`                                      | Word table font size in pt (4–72, steps of 0.5); 0 = the template's size |
| `mark_empty_inputs` | `false`                                | Write `empty_input_text` into empty cells of input (`*`) columns in Word |
| `empty_input_text` | `TBD`                                   | Text for those cells (1–100 characters) |
| `max_database_age_days` | `3`                                | Warn when the item database file is older than this many days; 0 = off |
| `modes_dir`     | empty                                      | Folder with shared mode files (see *Modes*); empty = no modes |
| `active_mode`   | empty                                      | Mode in use (its name); empty = your own settings alone |
| `host`, `port`  | `127.0.0.1`, `8000`                        | Where the server listens                 |

Relative paths in the file are resolved against the folder containing it.
Saving settings in the GUI rewrites the file (your own comments in it are lost).
Windows paths: inside double quotes a backslash must be doubled
(`"C:\\Data\\items.xlsx"`); single quotes (`'C:\Data\items.xlsx'`) or forward
slashes (`"C:/Data/items.xlsx"`) also work.
`--host` / `--port` on the command line override the file. The old `DLG_*`
environment variables are no longer used. Settings added by a newer version
are appended to an existing file with their defaults, so you can see and change them.

### Modes

A **mode** is the shared setup for one kind of declared list, so a team does
not have to set it up by hand: item database, ID column, Word template, table
layout file and sheet, session library folders, table font size, the text for
empty input cells, and for each input (✎) column its options, default value
and help (text and images). Each mode is a **folder** in the **modes
folder** (Settings → *Modes folder*, e.g. on a network drive):
`<Name>/mode.json`, with its help images in `<Name>/help/`. The mode's name
is the folder name. Modes from DLG 0.12.0 and older are single files
(`<Name>.json`); they still work (marked *single file* in the editor), but
DLG 0.12.0 and older do not see modes in folders.

- Once a modes folder is set, the **Mode** tab shows a picker with *No mode*
  and the modes in the folder. Choosing one reloads the items and the session
  library from its database and folders; the choice is saved in your
  `config.toml`. The tab's summary shows what builds the document now and,
  for each value, whether it comes from the mode or is your own. Your own
  setup (*Your own setup…*) applies where the mode leaves a field empty, and
  with *No mode*.
- **Edit mode…** (the mode in use) and **New mode…** open the editor (its
  *Mode* list switches to another mode file): fill in what
  it should set (empty = each user's own setting), **Read input columns** to
  list the input columns of its database and layout, and give each one
  options (one per line), *Only these* (a drop-down) and a default. **Save**,
  or **Save as…** under a new name (a new folder with its own copies of the
  help images; paths still point to the same database and template).
  Relative paths count from the mode's folder, so the folder can be shared or
  moved as a whole; *Browse…* gives full paths. The editor shows the mode's
  file and folder.
- **Move into own folder** (single-file modes only): moves `<Name>.json` to
  `<Name>/mode.json`, copies the help images it uses from the modes folder
  into `<Name>/help/` (copies, as other modes may share them) and adjusts
  relative paths so they still point to the same files.
- **Rename…** renames the mode's folder (or single file). It refuses a name
  that is taken or not allowed. The mode remembers its old names
  (`former_names`), so sessions saved under an old name still belong to it,
  and a user whose settings still name the old mode is switched to the new
  name. If it is the mode in use, DLG stays in it. Unsaved edits in the editor
  are dropped by *Move* and *Rename* (they ask first).
- A mode that names an item database but no layout file uses the layout
  sheet of that database (or the automatic table), not your own layout file.
  A mode can set the **table font size** (0 = the template's) and **Empty
  input cells** (write a text, or leave empty); left empty they are your own.
  Output folder and the age warning are always your own (Settings).
- A mode file that is missing or broken does not stop DLG: your own settings
  are used, and a warning says why.
- **Try it:** set *Modes folder* to the project's `modes` folder and choose
  **Example** in the Mode tab. It uses the example database and template with a
  two-level table layout made in DLG (*Designation* combines Name and
  Description); *Checked by* becomes a drop-down (default *Ann*) and *Serial
  number* offers a suggestion.
- **Input columns with options:** in a selected row, a column with *Only
  these* is a drop-down; other options are offered as suggestions while you
  type (any text is allowed). When you **select** an item, the mode's
  **default** values fill its empty input cells; they are normal values from
  then on (saved, exported, changeable), so the document does not depend on
  the mode. Loading a session or opening a document does not add defaults.
  A value that is not in a strict list (from an older session, a document or
  another mode) is kept, but shown in red with a ⚠ entry in the drop-down;
  choose a listed value to fix it.
- **Help for input columns:** in the editor's *Help* column a mode can give
  an input column a help text and images (e.g. a table of the codes that go
  into it). *Add image…* takes .png, .jpg, .gif, .svg or .webp: an image
  inside the mode's folder is stored relative to it (e.g. `help/codes.png`);
  one from elsewhere is **copied into the mode's `help/` folder** if you agree
  (*Cancel* keeps its full path). A mode that is not saved yet keeps full
  paths. A column with help gets **ⓘ** in its header: it opens the help in a
  **drawer over the right side of the window**. The table scrolls sideways so
  the cell you are filling in stays left of it; for the last columns, which
  cannot scroll that far, the drawer opens on the left instead. Drag its
  inner edge to change the width (remembered); ✕, ⓘ or Esc close it. It stays
  open while you type and switches to the column you are filling in, if that
  one has help too; click an image to see it full size. Values are **not
  checked** against the help.
- Saved sessions record the mode in use. Loading a session saved with
  another mode (or without one) shows a notice with a **Switch to mode "X"**
  button: it switches the mode and loads the session again, so items only
  that mode's database has are selected too.

### Table layout editor

A mode can hold its own **Word table layout**, made in DLG instead of an
Excel layout sheet: *Edit mode…* → **Edit table layout…** opens a large
view. A mode's layout wins over any layout file or sheet; without a mode
(or in a mode without a layout) the Excel layout sheet works as before.

- **Getting started:** **Import from Excel** takes over the layout sheet the
  mode would use (its layout file, else its database), **Import from file…**
  another workbook's sheet; **Start with all database columns** begins with
  one Word column per database column. Nothing is saved until **Save**.
- **Columns** (left to right in Word): choose each column's source –
  a *database column*, a *combined* cell (several database columns, one per
  line; *+ part*, ◀ to reorder, ✕ to remove a part), an *input* column (typed
  in DLG) or *blank* – and its **width** (relative: the table always fills the
  page width). ◀ ▶ move a column, ✕ removes it, **+ Add column** adds one. A
  name the database lacks stays visible with ⚠ (blank in Word, with a warning).
- **Name:** a database or combined column can get a readable name, for
  database names that are cryptic. DLG's item table shows it as the column
  heading (hover: the database column; the parts of a combined column are
  headed *Name (part)*), and it is the default text of the column's Word
  header cell. Input columns are named by their input.
- **Header:** click a cell to select it, **Shift+click** to select a block
  (it always takes in whole merged cells). Type its **text** (Enter = new
  line); **Merge** / **Split**; horizontal and vertical alignment; rotation
  (±90°); **+ Level above / below**, **Remove level**, and the height of the
  selected level(s) in pt. A column's own header cell follows its source (or
  name) as long as you have not written other text there.
- Adding a column inside a merged header cell widens it; moving a column out
  of one is refused (split it first). The width line under the grid gives the
  Word table's width in cm; warnings and errors are shown there too.
- **Save** stores the layout in the mode file (format version 2; a mode
  without a layout is still written as version 1, which DLG 0.9.0 can read).
  **Remove layout** goes back to the layout sheet. *Close* (or Esc) asks
  before discarding unsaved changes.

## Using it

**The page:** at the top, three tabs open a group of controls each; click
the open tab again to fold it away, so the item table gets the space (the
open tab is remembered). Below them a **status line** always shows the mode,
the session (● = unsaved changes), the document being edited and the item
database with its date.

- **Session** – this declared list: name, configuration, save, the session
  library, opening and reviewing documents (see below), and *Stored in*: the
  session's file.
- **Mode** – what builds the document: the mode (if a modes folder is set),
  a summary of the database, ID column, template, Word table, font size,
  empty input cells and input columns in use, and the buttons *Edit mode…*,
  *New mode…* and **Your own setup…**.
- **Settings** – how you work with DLG: *Modes folder*, *My sessions* and
  *Shared library* folders, *Output folder* and *Database age warning*;
  **Save settings**.

**Your own setup…** (Mode tab): choose the **Item database**
(.xlsx), **Word template** (.docx) and **Table layout** (.xlsx, optional)
with **Browse…**, set the **ID column**, **Layout sheet** and
**Table font size**, choose whether **Empty input cells** get a text such as
`TBD`, and **Save**. Like the Settings, they are written to your configuration
file and take effect immediately: the new database is loaded, and selected
items that are not in it are deselected. If the database cannot be loaded at
start-up, the Mode tab opens and the status bar says what is wrong; fix
the path or ID column under *Your own setup…* (or in the mode). The **ID column** is a pick
list of the headers of the database named in *Item database* (also before
saving); if that file cannot be read, type the name instead. **Open** next to
a file or the output folder opens the *saved* path in Excel, Word or the file
manager (Table layout without a file: the item database, which holds the
layout sheet). Handy while adjusting: change the layout or template, save it
there, then **Check Word table…** or export again – both read the files
afresh. Settings and
browsing only work from the computer running the tool.

1. Tick the items that belong on the declared list (click the checkbox or the
   row). The header checkbox selects (or unselects) everything currently
   shown; when that would change more than 5 rows it asks first, naming the
   filter if one is active.
   - **↶ Undo** / **↷ Redo** (or Ctrl+Z / Ctrl+Y, Ctrl+Shift+Z, outside text
     boxes) undo selecting, unselecting, *Clear selection* and typed values
     (one step per cell you typed in), up to 100 steps. The history starts
     afresh when a session or document is loaded or the items are read again
     (e.g. another mode).
   - **Search** looks in all shown columns (every word must match).
   - **Column filters** work like Excel's: click ▾ in a column header, tick the
     values to show (type in the box to narrow the list; Enter = OK). The list
     only offers values left by the other columns' filters. A filtered column's
     ▾ is highlighted; **Clear filters** removes them all.
   - Search, column filters and **Selected only** all apply together.
     Filters are not saved in the session.
   - **Input columns** (marked ✎) take a value you type per item, e.g. a
     serial number. Their cells are editable for selected rows; clicking the
     cell of an unselected row selects it. Typed values are saved with the
     session, are searchable and filterable, and go into the Word table.
2. Enter a **Name** and, optionally, a **Configuration** (what the items
   belong to, e.g. `Rig 7, build B`) and **Save** to store the selection as a
   session in My sessions. **Save to…** saves it into a folder you choose
   (the shared library, My sessions or any folder) and asks before replacing
   a file there. The status line shows the current session and configuration;
   the Session tab shows where it is stored.
   - **Session library…** lists the sessions of a folder: **My sessions**,
     the **Shared library** (`global_sessions_dir`; **Change folder…** or
     Settings set it) or any **Other folder**. Search by name, configuration or file, sort
     by clicking a column header, and **Load** or **Delete** the selected session.
     Dates are shown as `YYYY-MM-DD HH:MM` (local time), whatever the browser language.
   - **Open document…** reads an exported declared list document back in:
     its items become the selection, the values of input (✎) columns become
     typed values (cells holding the *Empty input cells* text such as `TBD`
     count as empty), and the configuration and session name recorded at
     export fill the fields. Items no longer in the database are listed and
     skipped. The Session tab then shows **Editing: <file>** (hover for the
     path and export date); **Close document** stops working on it (the
     selection stays). Saving asks before replacing a session with the
     recorded name. Documents from before 0.7.0 open too (found by the ID
     column), but have no recorded configuration name. Since 0.7.0 every
     export records this in hidden document properties (Word: File → Info →
     Properties → Advanced → Custom, `DLG.…`) and gives the table the Alt
     Text title "Declared list (DLG)"; nothing visible changes.
   - While a document is open, the export button reads **Update <file>**: it
     writes the new table into that document where the old one was, in the
     page width of that section, and leaves everything else (text, other
     tables, sections, headers and footers) as it is. A copy of the previous
     version is saved first in `<output folder>/backups/` (e.g.
     `Rig 7 2026-11-29 143005.docx`; the status shows its path). The
     configuration name in the document text is **not** changed (it was
     filled in at the first export); if you changed it, the status reminds
     you to edit it in Word. **Save as new file** (or Enter in the file-name
     field) writes the updated document to the output folder under the file
     name instead and leaves the opened document alone. Close the document in
     Word before updating it.
   - **Review…** compares a document's table with the item database (the
     open document, else one you choose; nothing is changed). The dialog
     counts the rows that are OK, different, not in the database or listed
     twice, and lists them (tick off *Only rows with differences* to see all).
     A differing cell shows the document value struck through and the
     database value after it. Only database columns are compared: typed (`*`)
     and blank columns are skipped (named below the table). Values count as
     equal when they differ only in leading/trailing spaces or line endings.
     To fix a document: open it and **Update** it.
   - **Open from Word…** (Windows only) works on a document that is open in
     MS Word, e.g. checked out from a document management system or opened
     from SharePoint. DLG does not need to know where it came from: it lists
     the documents open in Word (name, path or URL, *read-only*), and opening
     one works like **Open document…**. The panel shows **Editing: <name> (in
     Word)** and the export button reads **Update in Word**: the new table and
     the hidden `DLG.…` properties are put into the document **in Word**, as a
     single Undo step ("DLG: update declared list"), and the document is **not
     saved**. Check it in Word, save it and check it in as usual; Word's Undo
     reverts DLG's change, so no backup file is made. A read-only document (not
     checked out) can be opened and reviewed but not updated. **Review…** works
     on it too, and **Save as new file** writes an updated copy to the output
     folder. If Word is not running, or the document was closed meanwhile, DLG
     says so. Only shown when `pywin32` is installed.
3. Check the **File name** (suggested from the configuration name, else the
   session name; `.docx` is added) and click **Export Word document**. The
   file is written to the output folder (created if needed) and the full path
   is shown. If a file of that name exists you are asked before it is replaced;
   if it is open in Word, close it and export again. Characters not allowed in
   Windows file names (`< > : " / \ | ? *`) are refused. Emptying the field
   and leaving it brings the suggestion back (as does **Reset name**).
   After the export, **Open document** opens it in Word and **Open folder**
   shows it in Explorer (Finder on macOS, the file manager on Linux).

The Excel file is re-read on every page load, so you can edit it and refresh.
The app version is shown in the page header.

## File formats

**Item database (Excel).** First sheet (other than the Word layout sheet),
first row = headers. The columns of the sheet are the columns of the tool:
every column with a header is shown in the browser table and, without a
layout sheet, written to the Word table, in sheet order.

- **ID column:** one column holds a unique ID per item (selections are saved
  by ID). Its header is set by `id_column` in the configuration file (default
  `ID`). Rows without an ID are skipped; duplicate IDs are an error.
- **Omitting a column:** start its header with `#` (e.g. `#Internal note`).
  The tool then ignores it completely: not shown, not searched, not exported.
  Columns without a header are ignored too.
- **User-input column:** end its header with `*` (e.g. `Serial number*`). The
  user types its value per selected item in the tool; the `*` is not shown or
  exported, and the sheet's own cells in that column are ignored. The ID column
  cannot be an input column.
- Two shown columns with the same header are an error (`Serial` and
  `Serial*` count as the same header).
- Dates are shown as `YYYY-MM-DD`; whole numbers without a decimal part.

**Session file (JSON).** One readable file per session in the sessions folder:

```json
{
  "schema_version": 2,
  "name": "Project A",
  "configuration_name": "Rig 7, build B",
  "created": "2026-11-17T18:34:41Z",
  "modified": "2026-11-18T09:12:03Z",
  "source": "items.xlsx",
  "selected_ids": ["DL-001", "DL-003"],
  "user_values": {"DL-001": {"Serial number": "SN-1234"}}
}
```

- `name` identifies the session. The file name is a readable form of it; if
  two names give the same file name (e.g. `a/b` and `a_b`, or `Proj` and `proj`
  on Windows), the second is stored as `a_b (2).json`.
- `configuration_name` describes the configuration the items belong to;
  `user_values` holds the values typed in input columns, for selected items only
  (values of deselected items are dropped on save).
- Files from version 0.1.0 (`schema_version` 1) still load; they are written in
  the new format the next time they are saved. Files from a newer version of
  the tool are refused with a clear message.

**Word template.** Any `.docx`. Put a paragraph containing exactly
`{{DECLARED_LIST}}` where the table should go. The table is inserted there and
inherits that section's page setup, so put the placeholder in a **landscape
section** (with portrait sections before and after, as in the example
template). Without a layout sheet (below), the table has one repeating
header row and exactly the shown (non-`#`) columns of the item database; column
widths follow the length of their content.

The table's font size can be set in *Your own setup…* (Mode tab) → *Table font size*, or by the mode (pt; empty or
0 keeps the template's size and spacing). With a size set, the table cells are
also made compact: no space before/after paragraphs, single line spacing.

With *Your own setup…* → *Empty input cells* → **Write** ticked (or a mode that sets it), every cell of an input
(`*`) column that was left empty is written as the given text (default `TBD`),
so missing input stands out in the document. Empty database values and blank
layout columns stay empty. The values typed in the tool are not changed.
After every export the status bar lists the empty input cells per column, e.g.
"Empty input cells: Serial number 3 (written as TBD)." (or "left empty" with
the setting off), so missing input is noticed before the document goes out.

`{{CONFIGURATION_NAME}}` anywhere in the template (body text, tables, headers
and footers) is replaced by the configuration name entered in the tool, e.g.
`Configuration: {{CONFIGURATION_NAME}}` as in the example template. Text boxes
are not searched.

**Word table layout (Excel sheet, optional).** Since 0.10.0 a mode can hold
a layout made in DLG's own editor instead (see *Table layout editor*); the
sheet keeps working without a mode, and **Import from Excel** takes it over.
Draws a multi-level table header
with merged cells. By default it is a sheet called `Word layout` in the item
database workbook; *Your own setup…* → *Table layout* / *Layout sheet* can point to
another `.xlsx` and sheet. Example: `data/layout_example.xlsx` (written by
`tools/make_examples.py`). **How the layout maps to Word** (width scaling, row
heights, alignment, what is ignored) is explained in the
[layout guide](src/dlg/static/layout-guide.html), also linked from
*Check Word table…* in the tool. Tip: use the same font size in the layout
sheet as the Word table's (*Table font size*) to judge the proportions.

```
        A        B              C           D           E                F
1   | Item                  | Supplier  | Category  | Traceability                |
2   | No.    | Designation  | (merged ↓)| (merged ↓)| Serial number  | Checked by |
3     ID       Name           Supplier    Category    Serial number*   Checked by*   ← mapping row
```

- The **last used row is the mapping row**. Each cell names a column of the
  data sheet; the selected items are written beneath the header in that order.
  The mapping row itself is **not printed**. The table spans its first to last
  filled cell; a column may be mapped once.
- **`\blank`** in the mapping row (any case) is a **blank Word column** on
  purpose: its cells stay empty (the header comes from the rows above). Use it
  as often as needed; it also works at the left or right edge of the table.
  (The 0.4.0 marker `-`, and dashes such as `–` that autocorrect puts in its
  place, still work.)
- The rows **above** it are the Word header: free text; merged cells (across
  and down) become merged cells in Word; Alt+Enter line breaks are kept. With
  no rows above, the mapping names form a one-row header. Merged cells must not
  include the mapping row (merging erases the text of all but the first cell).
- **Only mapped columns** go to Word, in mapping order. Database columns that
  are not mapped are fine: they are still shown in the browser (hide them there
  with `#` as before) but not written to Word.
- A mapping name ending in `*` is a **user-input column**, even if the data
  sheet has it as a normal column. It does not have to exist in the database:
  the tool adds it to the browser table as an input column.
- An **empty mapping cell** inside the table, or a mapping name that is not a
  shown database column (and has no `*`), gives a blank Word column plus a
  **warning** (status bar, ⚠ on the "Word table" label; hover it for details).
  The export still works. Use `\blank` to silence the warning, or `*` to type the
  column in the tool.
- **`Name + Description`** in a mapping cell is a **combined column**: one
  Word cell holds the values of both database columns, one per line (any
  number of columns; empty values leave no empty line). Write spaces around
  the `+`; `Volt+Amp` is read as one name. Only plain database columns can be
  combined – not the ID column, not input (`*`) columns, and each column once
  per cell. A column may also have a Word column of its own next to a
  combination. The browser shows the parts side by side; *Review…* compares
  the combined text. If the database has a column really named `A + B`, that
  column is used. A part the database lacks makes the column blank, with a warning.
- Mapping names **ignore case and extra spaces** (`part  no` finds `Part No`),
  with a warning so the layout can be corrected. An exact name always wins; a
  name that loosely matches two database columns, or two mapping names that
  land on the same column, are errors.
- **Column widths** in the layout sheet count only **relative to each other**:
  the Word table always fills the usable page width (page width minus left and
  right margins) of the template section holding `{{DECLARED_LIST}}`, and each
  column gets its share of it. Example: Excel widths 10, 20 and 10 give 25 %,
  50 % and 25 % of the page width, however wide the Excel columns are.
  *Check Word table…* shows each column's share.
- **Rotated header text:** turn a header cell's text by −90° (reads top to
  bottom) or +90° (bottom to top) in Excel (Format Cells → Alignment →
  Orientation); Word shows it the same way. The row's height in Word is the
  Excel row height if the sheet stores one (set it by dragging the row
  border), otherwise an estimate from the longest line of text (on the
  generous side). Other angles give a warning and stay horizontal.
- **Alignment:** header text is aligned in Word as in Excel (Format Cells →
  Alignment → Horizontal / Vertical; *General* = left, Excel's default vertical
  = bottom). A merged cell uses its top-left cell: *Merge & Center* centres it,
  a plain merge leaves it on the left, as in Excel. Rotated text is placed
  where Excel shows it.
- **Check Word table…** (next to *Export*) shows the header as it will be
  exported: merged cells, alignment, rotated text, column widths in proportion,
  the table width in Excel and in Word (cm, with the scale factor), both font
  sizes (with a hint when they differ), and a
  last row naming each column's source and its share of the width (input `*` columns in bold, blank columns in red), plus
  any layout warnings. It re-reads the sheet each time, so you can fix the
  layout in Excel, save, and check again without restarting.
- No layout sheet in the database workbook → the automatic table. A separately
  chosen layout file must contain the named sheet.

## Behaviour worth knowing

- **Database age:** the item database must be kept up to date. When its file
  was last changed more than `max_database_age_days` ago (Settings →
  *Database age warning*, default 3 days), a red-edged banner says so ("Item
  database last updated 2026-11-24 14:46, 5 days ago …") and the export
  summary repeats it. Exporting still works. The age is the file's
  last-modified time; the status line and the Mode tab show it.

- After an export, **Open document** opens it in the program registered for
  `.docx` (normally Word) and **Open folder** shows it in its folder (on
  Windows with the file selected). Both only work on the computer running the
  tool.
- Export rows follow **database order**, not the order you clicked.
- Loading a session whose items are no longer in the database skips them and
  lists their IDs in a warning. They are dropped if you save again.

## Tests

```bash
.venv/bin/pytest          # Linux/macOS: Python tests (also runs the JS tests if Node is installed)
.venv\Scripts\pytest      # Windows
node --test tests/js      # JS tests alone (needs Node.js)
```

## Layout

```
src/dlg/
  config.py        per-user config file
  models.py        Column, Item, ItemTable and Session models
  sources/         ItemSource interface and the Excel implementation
  sessions.py      session JSON storage
  layout.py        Word table layout sheet (multi-level header)
  filebrowser.py   folder listing for the Browse dialog
  docgen.py        Word generation
  opener.py        open the exported document or its folder
  app.py           FastAPI routes + static GUI
  static/          index.html, app.js, logic.js, style.css
tools/make_examples.py   example database, table layout and template
start_dlg.bat            Windows start script (double-click)
PLAN.md                  current status and plan (decisions in docs/decisions.md)
```

Swapping the item database later means writing another class with a
`name` and `load()` returning an `ItemTable` (see `sources/base.py`) and using it in `app.py`.
