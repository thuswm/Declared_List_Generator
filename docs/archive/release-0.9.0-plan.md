# Declared List Generator – Release 0.9.0 plan (archived)

Archived at release 2026-12-02. Links are relative to the repo root:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Release 0.9.0 – plan (from the 0.7.1 feedback, approved 2026-12-02)
Started after the 0.8.0 release (user's choice, 2026-12-02). Design choices: [decisions](docs/decisions.md) 2026-12-02.
1. [x] **Combined cells:** a layout mapping cell `Name + Description` puts both database values into one Word cell, one value per line; empty values are skipped. Applies to database columns only: an ID or `*` column in a combination is an error. Review compares the joined text, `DLG.columns` records the combination, and the GUI shows the parts next to each other.
2. [x] **Mode files (backend):** `dlg/modes.py`. A JSON mode file (with `schema_version`) holds the setup for one task: database, ID column, template, layout file + sheet, session library folders, and per input column: options, *only these values*, default. Relative paths resolve against the mode file's folder, so a mode can be shared on a network drive. An empty field falls back to the personal setting. `config.toml` gets `modes_dir` and `active_mode`. Without a mode, DLG works as it does today.
3. [x] **Mode switcher + editor (GUI):** the active mode is shown in the header, chosen from the modes folder, or *No mode*. Switching reloads the database and layout. A mode is edited, created and saved (*Save as*) in a Settings-like view; it lists the layout's input columns for their options and defaults. Session files record the mode name (session schema v3); loading a session made with another mode shows a notice.
4. [x] **Pull-downs + defaults:** an input cell with options becomes a drop-down (*only these values*) or a text field with suggestions. The default is filled in when an item is selected, and it is stored as a normal value, so the export does not need the mode. A value outside a strict list (from an old session or an opened document) is kept, but it gets a warning mark.
5. [x] **Release:** README + CHANGELOG, an example mode file, version 0.9.0, tag, archive this plan.
