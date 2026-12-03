# Declared List Generator – Release 0.12.0 plan (archived)

Archived at release 2026-12-03. Links are relative to the repo root:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Release 0.12.0 – plan: help for input columns (approved 2026-12-03)
Your decision (2026-12-03): no code builder and no checking of values, as that would make DLG too specific and too complex. Instead, a mode can attach **help** to an input column: a text and/or images, shown while the user fills in that column. The values stay free text (a number such as an RFA number goes in the same cell). Each step: implement → test → tick → `docs/decisions.md`.
1. [x] **Help in the mode file:** each input column's settings get `help` (text, line breaks kept) and `help_images` (image files: .png, .jpg, .gif, .svg; paths relative to the modes folder, e.g. `help/codes.png`, so the help travels with a shared modes folder). Older DLGs ignore them; the mode format version stays the same. A server endpoint (local only) serves only the images the **active** mode names, so it can't be used to read other files.
2. [x] **Showing the help:** an input column with help gets a **ⓘ** in its header. It opens a help panel next to the table that stays open while you type (not a dialog that blocks the table), with the text and the images (click an image to see it full size). The panel follows the column whose cell you are in. A missing image shows its name with ⚠ instead of breaking the panel.
3. [x] **Editing the help:** in the mode editor's *Input columns* table, a **Help** column per input column: a text box and an image list with *Add image…* (browse) and ✕. An image chosen inside the modes folder is stored as a relative path. The example mode gets a short help text.
4. [x] **Release:** README, CHANGELOG, version 0.12.0, tag, archive this plan, your checks here, push.

Assumption: help is only for **input** columns (the ones users fill in). Database columns come from Excel and are not typed in DLG.
