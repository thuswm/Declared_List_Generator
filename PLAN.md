# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.13.0` (2026-12-08, pre-release) – undo/redo, select-all asks, help drawer, readable column names, modes in folders, renaming modes. Plan: [docs/archive/release-0.13.0-plan.md](docs/archive/release-0.13.0-plan.md).
- Earlier: `v0.12.0` … `v0.5.0` – pre-releases; `v0.4.0` (2026-11-20, full release) – [archive](docs/archive/).
- **Open checks:** the 0.13.0 list below. Older ones (0.7.1, 0.7.0, …) are in the [backlog](docs/backlog.md).
- **Next step:** no release planned. Wait for your Windows results, then plan the next release from them and the [backlog](docs/backlog.md).

## Your checks on Windows (0.13.0)
Checked here in a headless Firefox. First: on `main`, `git pull`, `start_dlg.bat`; header shows v0.13.0. **Note:** the example mode is now `modes\Example\mode.json`; DLG 0.12.0 and older do not see modes in folders, so move a shared mode only when everyone has 0.13.0.
- [ ] **Undo / redo:** select a few items, type a serial number, *Clear selection* → **↶ Undo** / Ctrl+Z brings each back, **↷ Redo** / Ctrl+Y repeats; Ctrl+Z inside a text box only undoes the typing there; after *Save*, Undo shows ● again.
- [ ] **Select-all:** the header tick box asks before changing more than 5 rows (with a search active, the question names it); *Cancel* changes nothing.
- [ ] **Help drawer:** mode **Example** → ⓘ on *Serial number*: the help slides in (on the left there, as those are the last columns); with your own wide table it opens on the right and the table scrolls so the cell you type in stays visible. Drag the drawer's edge → width kept after F5; Esc, ✕ and ⓘ close it. Wide enough for your code tables now? (→ `my_notes.md`)
- [ ] **Readable names:** *Edit mode…* → *Edit table layout…* → give a cryptic database column a **Name**: its Word header cell follows while it still showed the old text; *Save* → DLG's table shows the name (hover: database column); export → Word header has it.
- [ ] **Move into own folder:** your own single-file mode (marked *single file* in the editor) → **Move into own folder** → `<Name>\mode.json` with its help images copied into `<Name>\help\`; database, template and images still found; help still shows.
- [ ] **Add image…** from outside the mode folder → asks → copied into `help\`; *Cancel* keeps the full path.
- [ ] **Save as…** a new name → new folder with its own `help\`; the copy works.
- [ ] **Rename…** the mode in use → folder renamed, DLG stays in it; a session saved before the rename loads without the "other mode" notice. On the network drive: the other computer (still set to the old name) uses the renamed mode after a restart (if possible).
- [ ] At about 1000 px window width the page no longer scrolls sideways (only the table does).
