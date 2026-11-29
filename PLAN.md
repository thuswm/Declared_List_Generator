# Declared List Generator – Plan

Keep this file short (about one screen). Details live elsewhere:
[decisions](docs/decisions.md) · [backlog](docs/backlog.md) · [changelog](CHANGELOG.md) · [archive](docs/archive/) · [README](README.md)

## Status
- **Released:** `v0.5.0` (2026-11-24, GitHub pre-release). Plan: [docs/archive/release-0.5.0-plan.md](docs/archive/release-0.5.0-plan.md). Earlier releases: [archive](docs/archive/).
- **Open checks:** user tries 0.5.0 (and the 0.4.0/0.3.0 open checks) on Windows and in real Word. See [backlog](docs/backlog.md).
- **Next step:** 0.6.0 step 4 (database age check).

## Release 0.6.0 – plan (approved 2026-11-29)
From the user's 0.5.0 feedback (`my_notes.md`). Scope chosen by the user: small items now, then 0.7.0 = read and review an existing document, 0.8.0 = checked-out document open in Word (see backlog). Each step: implement → test → tick here → log decisions in `docs/decisions.md`.
1. [x] **Email cleanup (history rewrite):** first save a backup (`git bundle`). Then use `git filter-repo` (from a scratchpad venv, not a project dependency) to change `thuswm@gmail.com` to the GitHub noreply address in all commits and annotated tags. Check the result: tag list, `git log` emails, tests pass. Then force-push `main` and the tags (**only after your go**). Check that the five GitHub releases still point at their tags. Gotchas: every commit hash changes, and other clones (the Windows PC) must be cloned again or reset to `origin/main`. Done first so that 0.6.0 is built on the rewritten history.
2. [x] **Header alignment follows Excel:** each header cell (top-left cell for merged cells, mapping row included) takes its horizontal alignment (left/centre/right/justify; Excel's *General* = left for text) and vertical alignment (top/centre/bottom) from the layout sheet. This replaces today's rule (merged = centred, others = left, vertical always centre). *Check Word table…* shows the same alignment. Change of behaviour: a cell merged without *Merge & Center* becomes left-aligned, as Excel shows it. Body cells are unchanged.
3. [x] **Layout guide:** new user-facing guide (done as `src/dlg/static/layout-guide.html`, served by the app, see decisions), linked from the README and from the *Check Word table…* dialog. It explains how each part of the Excel layout maps to Word: column widths (relative, scaled to page width, with a worked example), row heights (only rows with rotated text use the Excel height; other rows fit their content in Word), merges, alignment, rotation, `\blank` and `*` columns, and what is ignored (fill colours, borders, fonts). Main tip: **use the same font size in the layout sheet as `table_font_size`** to judge the proportions. Extra: *Check Word table…* warns when the header font size in the layout differs from the table font size.
4. [ ] **Database age check:** new setting `max_database_age_days` (default 3, 0 = off). The age is the item database file's last-modified time. If the file is older than the limit, the page shows a warning banner ("Item database last updated YYYY-MM-DD HH:MM, N days ago – please update it") and the export summary repeats it. Export is still allowed. Settings shows the file's date next to the path.
5. [ ] **Release:** README + CHANGELOG, version 0.6.0, tag `v0.6.0` (pre-release), archive this plan, open checks → backlog.
