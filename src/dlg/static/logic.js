/**
 * Pure, DOM-free helpers for the Declared List Generator GUI.
 *
 * Kept separate from app.js so they can be unit-tested with Node's built-in
 * test runner (see tests/js/logic.test.js).
 */

/**
 * Build the lower-cased text an item is searched against (all shown columns).
 * @param {{id:string,values:Object<string,string>}} item
 * @returns {string} Space-joined searchable text.
 */
function searchText(item) {
  return [item.id, ...Object.values(item.values || {})].join(' ').toLowerCase();
}

/**
 * Check an item against the column filters.
 * @param {{values:Object<string,string>}} item The item.
 * @param {Object<string,Set<string>>} columnFilters Allowed values per filtered column.
 * @param {string} [except] Column to ignore (used to build that column's value list).
 * @returns {boolean} True if the item's value is allowed in every filtered column.
 */
function passesColumnFilters(item, columnFilters, except) {
  for (const [column, allowed] of Object.entries(columnFilters || {})) {
    if (column === except) continue;
    if (!allowed.has(item.values[column] ?? '')) return false;
  }
  return true;
}

/**
 * Filter items by column filters, search text and "selected only" (all must pass).
 * Every whitespace-separated search term must appear somewhere in the item.
 * @param {Array} items All items.
 * @param {{search:string,onlySelected:boolean,columns?:Object<string,Set<string>>}} filter
 *   Active filter; `columns` maps a column name to its allowed values (absent = unfiltered).
 * @param {Set<string>} selected IDs of selected items.
 * @returns {Array} Items that pass the filter, in original order.
 */
export function filterItems(items, filter, selected) {
  const terms = filter.search.toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter((item) => {
    if (filter.onlySelected && !selected.has(item.id)) return false;
    if (!passesColumnFilters(item, filter.columns)) return false;
    if (terms.length === 0) return true;
    const text = searchText(item);
    return terms.every((t) => text.includes(t));
  });
}

/**
 * Sort cell values for a filter list: natural order ("A2" before "A10"), blanks last.
 * @param {string} a First value.
 * @param {string} b Second value.
 * @returns {number} Comparison result.
 */
function compareValues(a, b) {
  if (a === '' || b === '') return (a === '') - (b === '');
  return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
}

/**
 * List the values to offer in a column's filter, like Excel: only values of
 * items that pass the filters on the *other* columns.
 * @param {Array} items All items.
 * @param {Object<string,Set<string>>} columnFilters Active column filters.
 * @param {string} column The column whose filter is being opened.
 * @returns {string[]} Distinct values, sorted; '' (blank) last if present.
 */
export function filterValues(items, columnFilters, column) {
  const values = new Set();
  for (const item of items) {
    if (passesColumnFilters(item, columnFilters, column)) values.add(item.values[column] ?? '');
  }
  return [...values].sort(compareValues);
}

/**
 * Check whether a value matches the text typed in a filter panel.
 * @param {string} value Cell value ('' = blank).
 * @param {string} query Typed text.
 * @param {string} blankLabel Label shown for blank values, so typing it finds them.
 * @returns {boolean} True if the value should be listed.
 */
export function matchesQuery(value, query, blankLabel = '(Blanks)') {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (value === '' ? blankLabel : value).toLowerCase().includes(q);
}

/**
 * Work out a column's new filter when OK is pressed in its filter panel.
 * As in Excel, only values that are both listed (match the typed text) and
 * checked are kept.
 * @param {string[]} values All values offered for the column.
 * @param {Set<string>} checked Values whose box is ticked.
 * @param {string} query Text typed in the panel's search box.
 * @returns {Set<string>|null} Allowed values, or null when nothing is filtered out.
 */
export function chooseFilter(values, checked, query) {
  const allowed = new Set(values.filter((v) => checked.has(v) && matchesQuery(v, query)));
  return allowed.size === values.length ? null : allowed;
}

/**
 * Work out the state of the "select all visible" header checkbox.
 * @param {Array} visible Currently visible items.
 * @param {Set<string>} selected IDs of selected items.
 * @returns {'none'|'some'|'all'} How many of the visible items are selected.
 */
export function headerState(visible, selected) {
  if (visible.length === 0) return 'none';
  const n = visible.filter((i) => selected.has(i.id)).length;
  if (n === 0) return 'none';
  return n === visible.length ? 'all' : 'some';
}

/**
 * Return a new selection with the given IDs added or removed.
 * @param {Set<string>} selected Current selection (not modified).
 * @param {string[]} ids IDs to change.
 * @param {boolean} on True to select, false to deselect.
 * @returns {Set<string>} The updated selection.
 */
export function setMany(selected, ids, on) {
  const next = new Set(selected);
  for (const id of ids) {
    if (on) next.add(id);
    else next.delete(id);
  }
  return next;
}

/**
 * Split session IDs into those still in the database and those that are not.
 * @param {string[]} ids IDs stored in a session.
 * @param {Array} items All current items.
 * @returns {{known:string[],unknown:string[]}} The partition, order preserved.
 */
export function partitionIds(ids, items) {
  const present = new Set(items.map((i) => i.id));
  return {
    known: ids.filter((id) => present.has(id)),
    unknown: ids.filter((id) => !present.has(id)),
  };
}

/**
 * Turn an error response body into a readable message.
 * FastAPI sends `detail` as a string, or as a list for validation errors.
 * @param {*} body Parsed JSON body (may be null).
 * @param {string} fallback Message to use when nothing better is available.
 * @returns {string} Human-readable message.
 */
export function errorMessage(body, fallback) {
  const detail = body && body.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${(d.loc || []).slice(1).join('.')}: ${d.msg}`).join('; ');
  }
  return fallback;
}

/**
 * Text for a saved session in the load list.
 * @param {{name:string,configuration_name?:string,count:number,modified:string}} s Session summary.
 * @param {(iso:string) => string} [formatDate] Date formatter (injectable for tests).
 * @returns {string} e.g. "Project A — Rig 7 — 3 items — 18/11/2026, 09:12".
 */
export function sessionLabel(s, formatDate = formatDateTime) {
  const parts = [s.name];
  if (s.configuration_name) parts.push(s.configuration_name);
  parts.push(`${s.count} item${s.count === 1 ? '' : 's'}`, formatDate(s.modified));
  return parts.join(' — ');
}

/**
 * Text for the status line's "Session:" entry describing the current session.
 * @param {string} sessionName Name of the loaded/saved session ('' = none).
 * @param {string} configurationName Its configuration name ('' = none).
 * @returns {string} The text after "Session:", or '' when no session is current.
 */
export function currentLabel(sessionName, configurationName) {
  if (!sessionName) return '';
  return configurationName ? `${sessionName} (configuration: ${configurationName})` : sessionName;
}

/**
 * Fill the user's typed values into the user-input columns, so search,
 * filters and the table all see them. Inputs are not modified.
 * @param {Array} items All items (input columns hold '').
 * @param {Array<{name:string,user_input?:boolean}>} columns Shown columns.
 * @param {Object<string,Object<string,string>>} userValues Typed values per item ID and column.
 * @returns {Array} Items with merged values (the same objects if there are no input columns).
 */
export function withUserValues(items, columns, userValues) {
  const inputs = columns.filter((c) => c.user_input).map((c) => c.name);
  if (inputs.length === 0) return items;
  return items.map((item) => {
    const typed = userValues[item.id] || {};
    const values = { ...item.values };
    for (const c of inputs) values[c] = typed[c] ?? '';
    return { ...item, values };
  });
}

/**
 * Return new user values with one value changed (empty values are removed).
 * @param {Object<string,Object<string,string>>} userValues Current values (not modified).
 * @param {string} id Item ID.
 * @param {string} column Column name.
 * @param {string} value Typed value.
 * @returns {Object<string,Object<string,string>>} Updated values.
 */
export function setUserValue(userValues, id, column, value) {
  const row = { ...(userValues[id] || {}) };
  if (value === '') delete row[column];
  else row[column] = value;
  const next = { ...userValues };
  if (Object.keys(row).length) next[id] = row;
  else delete next[id];
  return next;
}

/** Characters Windows does not allow in file names (the server rejects them too). */
const BAD_FILENAME_CHARS = /[<>:"/\\|?*\u0000-\u001f]/g;

/**
 * Suggest an output file name (without .docx) from the configuration or session name.
 * @param {string} configurationName Configuration name ('' if none).
 * @param {string} sessionName Session name ('' if none).
 * @returns {string} A file name that is valid on Windows and Linux.
 */
export function suggestFileName(configurationName, sessionName) {
  const base = (configurationName.trim() || sessionName.trim() || 'declared_list');
  const cleaned = base.replace(BAD_FILENAME_CHARS, '_').slice(0, 100).replace(/[ .]+$/, '');
  return cleaned || 'declared_list';
}

/**
 * Filter the session library by search text. Every whitespace-separated term
 * must appear in the name, configuration, file name or database (case-insensitive).
 * @param {Array<{name:string,configuration_name:string,file:string,source:string}>} sessions Library entries.
 * @param {string} query Typed search text.
 * @returns {Array} Matching entries, in the given order.
 */
export function filterSessions(sessions, query) {
  const terms = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (terms.length === 0) return sessions;
  return sessions.filter((s) => {
    const text = [s.name, s.configuration_name, s.file, s.source].join(' ').toLowerCase();
    return terms.every((t) => text.includes(t));
  });
}

/**
 * Sort session library entries by one column. Text sorts naturally and
 * case-insensitively ("Rig 2" before "Rig 10"); ties keep the newest first.
 * @param {Array} sessions Library entries (not modified).
 * @param {'name'|'configuration_name'|'count'|'modified'|'file'} key Column to sort by.
 * @param {'asc'|'desc'} dir Direction.
 * @returns {Array} A sorted copy.
 */
export function sortSessions(sessions, key, dir) {
  const sign = dir === 'desc' ? -1 : 1;
  const cmp = (a, b) => {
    if (key === 'count') return a.count - b.count;
    // ISO timestamps from the server sort correctly as text.
    if (key === 'modified') return a.modified < b.modified ? -1 : a.modified > b.modified ? 1 : 0;
    return compareValues(a[key] ?? '', b[key] ?? '');
  };
  return [...sessions].sort((a, b) => sign * cmp(a, b) || (a.modified < b.modified ? 1 : a.modified > b.modified ? -1 : 0));
}

/**
 * Turn Word table layout warnings into one status-bar sentence.
 * @param {string[]} warnings Warnings from the server (may be empty).
 * @returns {string} '' without warnings, else e.g. "Word table: 2 warnings – A … B …".
 */
export function layoutWarningText(warnings) {
  if (!warnings || warnings.length === 0) return '';
  const count = warnings.length === 1 ? '1 warning' : `${warnings.length} warnings`;
  return `Word table: ${count} – ${warnings.join(' ')}`;
}

/**
 * Describe the empty input cells of an export in one sentence.
 * @param {Object<string,number>} emptyInputs Empty cells per input column (only columns with some).
 * @param {string} text Text written into them; '' when they were left empty.
 * @returns {string} '' when nothing is empty, else e.g. "Empty input cells: Lot 2, Note 1 (written as TBD)."
 */
export function emptyInputsText(emptyInputs, text) {
  const parts = Object.entries(emptyInputs || {}).map(([column, n]) => `${column} ${n}`);
  if (parts.length === 0) return '';
  const how = text ? `written as ${text}` : 'left empty';
  return `Empty input cells: ${parts.join(', ')} (${how}).`;
}

/**
 * Format a timestamp as ISO-style local date and time, "YYYY-MM-DD HH:MM".
 * Used instead of toLocaleString(), whose format depends on the browser's
 * language settings (e.g. "20.11.2026, 14:05:09" or "11/20/2026, 2:05:09 PM").
 * @param {string} iso Timestamp from the server (ISO 8601, with time zone).
 * @returns {string} The local date and time, or the input unchanged if it is not a valid date.
 */
export function formatDateTime(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso ?? '');
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/**
 * Group Word header cells into table rows for drawing with rowspan/colspan.
 * @param {number} headerRows Number of header rows.
 * @param {Array<{row:number,col:number,text:string,row_span:number,col_span:number}>} cells
 *   Header cells covering the grid (merged cells once, at their top-left corner).
 * @returns {Array<Array>} One array of cells per header row, sorted by column.
 */
export function headerRows(headerRows, cells) {
  const rows = Array.from({ length: Math.max(headerRows, 0) }, () => []);
  for (const cell of cells || []) {
    if (cell.row >= 0 && cell.row < rows.length) rows[cell.row].push(cell);
  }
  for (const row of rows) row.sort((a, b) => a.col - b.col);
  return rows;
}

/**
 * Options for the ID column pick list in Settings.
 * The saved name stays selectable even if the database lacks it (marked), so
 * opening Settings never silently changes the ID column.
 * @param {string} current The ID column now set ('' if none).
 * @param {string[]} headers Headers of the database in the Item database field.
 * @returns {{options: Array<{value:string,label:string}>, selected: string, missing: boolean}}
 *   `missing`: `current` is set but not among the headers.
 */
export function idColumnChoices(current, headers) {
  const missing = Boolean(current) && !headers.includes(current);
  const options = headers.map((h) => ({ value: h, label: h }));
  if (missing) options.unshift({ value: current, label: `${current} (not in this database)` });
  return { options, selected: current || headers[0] || '', missing };
}

/**
 * Format a column's share of the table width for the Check Word table dialog.
 * @param {number} fraction Share of the total width (0..1).
 * @returns {string} E.g. "12%", or "<1%" for a sliver that would round to 0.
 */
export function widthPercent(fraction) {
  const pct = Math.round((fraction || 0) * 100);
  return pct === 0 && fraction > 0 ? '<1%' : `${pct}%`;
}

/**
 * Summarise a document review in one line.
 * @param {{ok:number,different:number,unknown:number,duplicate:number}} counts Rows per status.
 * @returns {string} E.g. "12 rows: 10 OK · 1 different · 1 ID not in the database · 2 with a repeated ID".
 */
export function reviewSummary(counts) {
  const total = counts.ok + counts.different + counts.unknown;
  const parts = [`${counts.ok} OK`];
  if (counts.different) parts.push(`${counts.different} different`);
  if (counts.unknown) parts.push(`${counts.unknown} ID${counts.unknown === 1 ? '' : 's'} not in the database`);
  if (counts.duplicate) parts.push(`${counts.duplicate} with a repeated ID`);
  return `${total} row${total === 1 ? '' : 's'}: ${parts.join(' · ')}`;
}

/**
 * Choose the review rows to show.
 * @param {Array<{status:string,duplicate:boolean}>} rows Reviewed rows.
 * @param {boolean} onlyProblems Show only rows that differ, are unknown or repeat an ID.
 * @returns {Array} The rows to show, in document order.
 */
export function reviewRowsShown(rows, onlyProblems) {
  return onlyProblems ? rows.filter((r) => r.status !== 'ok' || r.duplicate) : rows;
}

/**
 * Describe how the layout sheet's size compares with the Word table, for the Check Word table dialog.
 * @param {{excel_width_cm?:number|null,word_width_cm?:number|null,excel_font_size?:number|null,word_font_size?:number|null}} layout
 * @returns {string} E.g. "Excel ≈ 23.4 cm wide → Word 24.7 cm (×1.06) · header text: Excel 11 pt, Word 8 pt",
 *   or '' when nothing is known (automatic table and an unreadable template).
 */
export function layoutScaleText(layout) {
  const parts = [];
  const excel = layout.excel_width_cm;
  const word = layout.word_width_cm;
  if (excel && word) parts.push(`Excel ≈ ${excel.toFixed(1)} cm wide → Word ${word.toFixed(1)} cm (×${(word / excel).toFixed(2)})`);
  else if (word) parts.push(`Word table ${word.toFixed(1)} cm wide`);
  const pt = (size) => `${Number(size.toFixed(1))} pt`;
  if (layout.excel_font_size && layout.word_font_size) {
    parts.push(`header text: Excel ${pt(layout.excel_font_size)}, Word ${pt(layout.word_font_size)}`);
  } else if (layout.word_font_size) {
    parts.push(`text ${pt(layout.word_font_size)}`);
  }
  return parts.join(' · ');
}

/**
 * Turn the editor's options text into an option list: one per line, stripped, no empties or repeats.
 * @param {string} text Text of the options box.
 * @returns {string[]} The options, in order.
 */
export function parseOptions(text) {
  const options = [];
  for (const line of text.split(/\r?\n/)) {
    const option = line.trim();
    if (option && !options.includes(option)) options.push(option);
  }
  return options;
}

/**
 * The current name of the mode a session (or setting) names: a renamed mode keeps its former names.
 * @param {string|null|undefined} name The name as saved.
 * @param {Array<{name: string, former_names?: string[]}>} modes The modes in the modes folder.
 * @returns {string|null|undefined} The mode's name now, or `name` unchanged if no mode has or had it.
 */
export function currentModeName(name, modes) {
  if (!name || modes.some((m) => m.name === name)) return name;
  return modes.find((m) => (m.former_names || []).includes(name))?.name ?? name;
}

/**
 * Notice for a loaded session that was saved with a different mode than the one in use.
 * @param {string|null|undefined} sessionMode Mode recorded in the session ('' = none; null = not recorded,
 *   i.e. saved before DLG 0.9.0).
 * @param {string} activeMode Mode in use ('' = none).
 * @returns {string} The notice, or '' when the modes agree or the session does not say.
 */
export function modeNotice(sessionMode, activeMode) {
  if (sessionMode === null || sessionMode === undefined || sessionMode === activeMode) return '';
  const saved = sessionMode ? `with mode "${sessionMode}"` : 'without a mode';
  const now = activeMode ? `mode "${activeMode}" is in use` : 'no mode is in use';
  return `It was saved ${saved}, but ${now}: check the database and the values.`;
}

/**
 * Fill the mode's default values into newly selected items, where nothing is typed yet.
 * The defaults become normal values (saved, exported), so the document does not need the mode.
 * @param {Object<string,Object<string,string>>} userValues Current values (not modified).
 * @param {string[]} ids Items that were just selected.
 * @param {Object<string,{default:string}>} specs The mode's input options per column.
 * @returns {Object<string,Object<string,string>>} Updated values.
 */
export function applyDefaults(userValues, ids, specs) {
  let next = userValues;
  for (const [column, spec] of Object.entries(specs || {})) {
    if (!spec.default) continue;
    for (const id of ids) {
      if (!(next[id]?.[column] ?? '')) next = setUserValue(next, id, column, spec.default);
    }
  }
  return next;
}

/**
 * Tell whether a value lies outside a column's strict option list (it is kept, but marked).
 * @param {string} value The cell's value.
 * @param {{options:string[],only_options:boolean}|undefined} spec The mode's options for the column.
 * @returns {boolean} True for a non-empty value that a strict list does not contain.
 */
export function offList(value, spec) {
  return Boolean(spec?.only_options && value && !spec.options.includes(value));
}

// ---- Table layout editor: column operations on a mode's layout -------------
// A layout is {columns: [{source|input|blank, width}], header: [cells], row_heights}; an empty
// header means "one row with the column names". The operations keep the header cells covering
// every header row and column exactly once, as the server requires.

/**
 * The text a layout column stands for: its source column, "A + B" for a combination, the input name, or ''.
 * @param {{source?:string|string[]|null,input?:string,blank?:boolean}} column A layout column.
 * @returns {string} The label.
 */
export function layoutColumnLabel(column) {
  if (Array.isArray(column.source)) return column.source.join(' + ');
  return column.source || column.input || '';
}

/**
 * The default header text of a layout column: its readable name if it has one, else its label.
 * @param {{source?:string|string[]|null,input?:string,blank?:boolean,name?:string}} column A layout column.
 * @returns {string} The heading.
 */
export function layoutColumnHeading(column) {
  return column.name || layoutColumnLabel(column);
}

/**
 * Number of header rows of a layout (at least 1).
 * @param {{header:Array<{row:number,row_span?:number}>}} layout The layout.
 * @returns {number} The rows.
 */
export function layoutHeaderRows(layout) {
  return Math.max(1, ...layout.header.map((c) => c.row + (c.row_span || 1)));
}

/** Deep copy of a layout (they are plain JSON). */
const copyLayout = (layout) => JSON.parse(JSON.stringify(layout));

/**
 * Insert a column; merged header cells across the insertion point grow, other rows get a new cell
 * (the bottom one shows the column's label).
 * @param {object} layout The layout (not modified).
 * @param {number} index Position of the new column (0 = first; columns.length = at the end).
 * @param {object} column The new column.
 * @returns {object} The new layout.
 */
export function insertLayoutColumn(layout, index, column) {
  const next = copyLayout(layout);
  next.columns.splice(index, 0, column);
  if (!next.header.length) return next;
  const rows = layoutHeaderRows(layout);
  const covered = new Set();
  for (const cell of next.header) {
    const span = cell.col_span || 1;
    if (cell.col >= index) cell.col += 1;
    else if (cell.col + span > index) {
      cell.col_span = span + 1; // the merge spans the insertion point: it takes in the new column
      for (let r = cell.row; r < cell.row + (cell.row_span || 1); r += 1) covered.add(r);
    }
  }
  const free = [...Array(rows).keys()].filter((r) => !covered.has(r));
  for (const r of free) {
    const text = r === free[free.length - 1] ? layoutColumnHeading(column) : '';
    next.header.push({ row: r, col: index, row_span: 1, col_span: 1, text, align: 'left', valign: 'bottom', rotation: '' });
  }
  return next;
}

/**
 * Remove a column; merged header cells over it shrink, cells only over it go.
 * @param {object} layout The layout (not modified).
 * @param {number} index The column.
 * @returns {object} The new layout.
 * @throws {Error} For the last column (a table needs one).
 */
export function removeLayoutColumn(layout, index) {
  if (layout.columns.length <= 1) throw new Error('The table needs at least one column.');
  const next = copyLayout(layout);
  next.columns.splice(index, 1);
  next.header = next.header.filter((cell) => {
    const span = cell.col_span || 1;
    if (cell.col > index) cell.col -= 1;
    else if (cell.col + span > index) {
      if (span === 1) return false;
      cell.col_span = span - 1; // starting at the removed column, it now starts at the next one
    }
    return true;
  });
  return next;
}

/**
 * Move a column one place left or right, with its own header cells.
 * @param {object} layout The layout (not modified).
 * @param {number} index The column.
 * @param {-1|1} delta Direction.
 * @returns {object} The new layout.
 * @throws {Error} If a merged header cell covers only one of the two columns (it would be cut).
 */
export function moveLayoutColumn(layout, index, delta) {
  const other = index + delta;
  if (other < 0 || other >= layout.columns.length) return layout;
  const a = Math.min(index, other);
  const next = copyLayout(layout);
  [next.columns[a], next.columns[a + 1]] = [next.columns[a + 1], next.columns[a]];
  for (const cell of next.header) {
    const span = cell.col_span || 1;
    const coversA = cell.col <= a && a < cell.col + span;
    const coversB = cell.col <= a + 1 && a + 1 < cell.col + span;
    if (coversA !== coversB && span > 1) {
      throw new Error(`The merged header cell "${cell.text || '(empty)'}" covers only one of the two columns; `
        + 'split it first, or move the columns inside it.');
    }
    if (coversA && !coversB) cell.col = a + 1;
    else if (coversB && !coversA) cell.col = a;
  }
  return next;
}

/**
 * After a column's source or name changed: if its own bottom header cell still shows the old
 * heading, show the new one. Header text the user wrote (anything else) is kept.
 * @param {object} layout The layout (changed in place).
 * @param {number} index The column.
 * @param {string} oldLabel Its heading (layoutColumnHeading) before the change.
 */
export function relabelLayoutColumn(layout, index, oldLabel) {
  const label = layoutColumnHeading(layout.columns[index]);
  // The lowest header cell over this column alone (a merged cell belongs to several columns).
  const own = layout.header
    .filter((c) => c.col === index && (c.col_span || 1) === 1)
    .sort((a, b) => b.row - a.row)[0];
  if (own && own.text === oldLabel && label !== oldLabel) own.text = label;
}

// ---- Table layout editor: header operations ----------------------------------
// A rectangle is {r0, c0, r1, c1} (inclusive). Cells have row, col, row_span, col_span.

/** A new header cell with the editor's defaults. */
const headerCell = (row, col, text = '', extra = {}) => ({
  row, col, row_span: 1, col_span: 1, text, align: 'left', valign: 'bottom', rotation: '', ...extra,
});

/**
 * The layout with an explicit header: an empty header (= one row with the column names) is
 * written out as cells, so it can be edited.
 * @param {object} layout The layout (not modified).
 * @returns {object} A copy with header cells.
 */
export function explicitHeader(layout) {
  const next = copyLayout(layout);
  if (!next.header.length) next.header = next.columns.map((c, i) => headerCell(0, i, layoutColumnHeading(c)));
  return next;
}

/**
 * Which header cell covers each grid position.
 * @param {object} layout The layout (with an explicit header).
 * @returns {number[][]} For each row and column, the index of the covering cell in `layout.header`.
 */
export function headerOwners(layout) {
  const grid = [...Array(layoutHeaderRows(layout))].map(() => Array(layout.columns.length).fill(-1));
  layout.header.forEach((c, i) => {
    for (let r = c.row; r < c.row + (c.row_span || 1); r += 1) {
      for (let k = c.col; k < c.col + (c.col_span || 1); k += 1) grid[r][k] = i;
    }
  });
  return grid;
}

/**
 * The rectangle spanned by two grid positions, grown until it contains whole (merged) cells.
 * @param {object} layout The layout (with an explicit header).
 * @param {{row:number,col:number}} a One corner.
 * @param {{row:number,col:number}} b The other corner.
 * @returns {{r0:number,c0:number,r1:number,c1:number}} The rectangle (inclusive).
 */
export function selectionRect(layout, a, b) {
  const rect = { r0: Math.min(a.row, b.row), c0: Math.min(a.col, b.col), r1: Math.max(a.row, b.row), c1: Math.max(a.col, b.col) };
  let grown = true;
  while (grown) {
    grown = false;
    for (const c of layout.header) {
      const r1 = c.row + (c.row_span || 1) - 1;
      const c1 = c.col + (c.col_span || 1) - 1;
      const meets = c.row <= rect.r1 && r1 >= rect.r0 && c.col <= rect.c1 && c1 >= rect.c0;
      if (meets && (c.row < rect.r0 || r1 > rect.r1 || c.col < rect.c0 || c1 > rect.c1)) {
        Object.assign(rect, { r0: Math.min(rect.r0, c.row), r1: Math.max(rect.r1, r1), c0: Math.min(rect.c0, c.col), c1: Math.max(rect.c1, c1) });
        grown = true;
      }
    }
  }
  return rect;
}

/** Indexes of the header cells inside a rectangle (whole cells, as selectionRect makes them). */
export function cellsIn(layout, rect) {
  return layout.header.map((c, i) => [c, i])
    .filter(([c]) => c.row >= rect.r0 && c.row <= rect.r1 && c.col >= rect.c0 && c.col <= rect.c1)
    .map(([, i]) => i);
}

/**
 * Merge the cells of a rectangle into one. It keeps the top-left cell's format, and its text
 * (or, if that is empty, the first non-empty text).
 * @param {object} layout The layout (not modified).
 * @param {{r0:number,c0:number,r1:number,c1:number}} rect Whole cells (see selectionRect).
 * @returns {object} The new layout.
 */
export function mergeCells(layout, rect) {
  const next = explicitHeader(layout);
  const inside = new Set(cellsIn(next, rect));
  const cells = next.header.filter((_, i) => inside.has(i)).sort((x, y) => x.row - y.row || x.col - y.col);
  const merged = { ...cells[0], row: rect.r0, col: rect.c0, row_span: rect.r1 - rect.r0 + 1, col_span: rect.c1 - rect.c0 + 1 };
  if (!merged.text) merged.text = cells.find((c) => c.text)?.text || '';
  next.header = [...next.header.filter((_, i) => !inside.has(i)), merged];
  return next;
}

/**
 * Split the merged cells of a rectangle into single cells; the text and format stay in the
 * top-left part, the others get the same format and no text.
 * @param {object} layout The layout (not modified).
 * @param {{r0:number,c0:number,r1:number,c1:number}} rect Whole cells.
 * @returns {object} The new layout.
 */
export function splitCells(layout, rect) {
  const next = explicitHeader(layout);
  const inside = new Set(cellsIn(next, rect));
  const header = [];
  next.header.forEach((c, i) => {
    if (!inside.has(i) || ((c.row_span || 1) === 1 && (c.col_span || 1) === 1)) {
      header.push(c);
      return;
    }
    for (let r = c.row; r < c.row + c.row_span; r += 1) {
      for (let k = c.col; k < c.col + c.col_span; k += 1) {
        const first = r === c.row && k === c.col;
        header.push({ ...c, row: r, col: k, row_span: 1, col_span: 1, text: first ? c.text : '' });
      }
    }
  });
  next.header = header;
  return next;
}

/**
 * Set format fields (align, valign, rotation, text) on every cell of a rectangle.
 * @param {object} layout The layout (not modified).
 * @param {{r0:number,c0:number,r1:number,c1:number}} rect Whole cells.
 * @param {object} props The fields to set.
 * @returns {object} The new layout.
 */
export function setCellProps(layout, rect, props) {
  const next = explicitHeader(layout);
  for (const i of cellsIn(next, rect)) Object.assign(next.header[i], props);
  return next;
}

/**
 * Insert a header row (a new level). Cells merged down across the new row grow; elsewhere the
 * row gets empty cells.
 * @param {object} layout The layout (not modified).
 * @param {number} at Position of the new row (0 = on top; the row count = at the bottom).
 * @returns {object} The new layout.
 */
export function insertHeaderRow(layout, at) {
  const next = explicitHeader(layout);
  const covered = new Set();
  for (const c of next.header) {
    const span = c.row_span || 1;
    if (c.row >= at) c.row += 1;
    else if (c.row + span > at) {
      c.row_span = span + 1;
      for (let k = c.col; k < c.col + (c.col_span || 1); k += 1) covered.add(k);
    }
  }
  for (let k = 0; k < next.columns.length; k += 1) if (!covered.has(k)) next.header.push(headerCell(at, k));
  if (next.row_heights.length > at) next.row_heights.splice(at, 0, null);
  return next;
}

/**
 * Remove a header row. Cells merged down over it shrink; cells only in it go.
 * @param {object} layout The layout (not modified).
 * @param {number} row The row.
 * @returns {object} The new layout.
 * @throws {Error} For the last header row (a table needs one).
 */
export function removeHeaderRow(layout, row) {
  const next = explicitHeader(layout);
  if (layoutHeaderRows(next) <= 1) throw new Error('The table needs at least one header row.');
  next.header = next.header.filter((c) => {
    const span = c.row_span || 1;
    if (c.row > row) c.row -= 1;
    else if (c.row + span > row) {
      if (span === 1) return false;
      c.row_span = span - 1;
    }
    return true;
  });
  if (next.row_heights.length > row) next.row_heights.splice(row, 1);
  return next;
}

/**
 * Set the minimum height of a header row.
 * @param {object} layout The layout (not modified).
 * @param {number} row The row.
 * @param {number|null} height Points; null = automatic.
 * @returns {object} The new layout.
 */
export function setRowHeight(layout, row, height) {
  const next = explicitHeader(layout);
  while (next.row_heights.length <= row) next.row_heights.push(null);
  next.row_heights[row] = height;
  while (next.row_heights.length && next.row_heights[next.row_heights.length - 1] === null) next.row_heights.pop();
  return next;
}

/**
 * Whether a mode gives an input column any help (text or images).
 * @param {{help?: string, help_images?: string[]}|undefined} spec The column's options from the mode.
 * @returns {boolean} True if there is something to show.
 */
export function hasHelp(spec) {
  return Boolean(spec?.help || spec?.help_images?.length);
}

/**
 * Address of one help image of the active mode (the server picks the file; no path is sent).
 * @param {string} column The input column.
 * @param {number} index Position in its help images.
 * @returns {string} The URL.
 */
export function helpImageUrl(column, index) {
  return `/api/modes/help-image?${new URLSearchParams({ column, index: String(index) })}`;
}

/**
 * Write a path inside a folder relative to it (with "/"), so a shared folder can be moved as a whole.
 * Paths outside the folder are returned unchanged. Windows paths (drive letter or UNC) compare
 * without regard to case or the kind of slash.
 * @param {string} path Full path of a file.
 * @param {string} folder Full path of the folder ('' = none).
 * @returns {string} The relative path, or `path` itself.
 */
export function relativeTo(path, folder) {
  if (!folder) return path;
  const windows = /^([a-z]:|[\\/]{2})/i.test(folder);
  const norm = (p) => {
    const text = windows ? p.replace(/\\/g, '/').toLowerCase() : p;
    return text.replace(/\/+$/, '');
  };
  const base = `${norm(folder)}/`;
  if (!norm(path).startsWith(base)) return path;
  return path.slice(base.length).replace(/\\/g, '/');
}

/** Most steps the item table's undo history keeps. */
export const UNDO_LIMIT = 100;

/**
 * An empty undo history.
 * @returns {{past: Array, future: Array}} The history (past = undoable, newest last).
 */
export function emptyHistory() {
  return { past: [], future: [] };
}

/**
 * Record the state *before* a change, so it can be undone. A new change ends any redo.
 * @param {{past: Array, future: Array}} history Current history (not modified).
 * @param {*} snapshot The state before the change.
 * @param {number} [limit] Most steps kept; the oldest are dropped.
 * @returns {{past: Array, future: Array}} The new history.
 */
export function recordStep(history, snapshot, limit = UNDO_LIMIT) {
  return { past: [...history.past, snapshot].slice(-limit), future: [] };
}

/**
 * Undo one step.
 * @param {{past: Array, future: Array}} history Current history (not modified).
 * @param {*} current The state now (it becomes the redo step).
 * @returns {{history: {past: Array, future: Array}, snapshot: *}|null} The state to return to, or null.
 */
export function undoStep(history, current) {
  if (!history.past.length) return null;
  return {
    history: { past: history.past.slice(0, -1), future: [...history.future, current] },
    snapshot: history.past.at(-1),
  };
}

/**
 * Redo one undone step.
 * @param {{past: Array, future: Array}} history Current history (not modified).
 * @param {*} current The state now (it becomes an undo step again).
 * @returns {{history: {past: Array, future: Array}, snapshot: *}|null} The state to go to, or null.
 */
export function redoStep(history, current) {
  if (!history.future.length) return null;
  return {
    history: { past: [...history.past, current], future: history.future.slice(0, -1) },
    snapshot: history.future.at(-1),
  };
}

/** The select-all box changes up to this many rows without asking. */
export const SELECT_ALL_ASK_ABOVE = 5;

/**
 * The question the select-all box asks before changing many rows.
 * @param {number} n Rows it would select or unselect.
 * @param {boolean} on True to select, false to unselect.
 * @param {{search: string, onlySelected: boolean, columns: Object<string, Set<string>>}} filter The filter in use.
 * @returns {string} The question, or '' when n is small enough to change without asking.
 */
export function selectAllQuestion(n, on, filter) {
  if (n <= SELECT_ALL_ASK_ABOVE) return '';
  const parts = [];
  if (filter.search.trim()) parts.push(`search "${filter.search.trim()}"`);
  const columns = Object.keys(filter.columns || {});
  if (columns.length) parts.push(`filter on ${columns.join(', ')}`);
  if (filter.onlySelected) parts.push('selected only');
  const shown = parts.length ? ` shown with ${parts.join(' and ')}` : '';
  return `${on ? 'Select' : 'Unselect'} ${n} items${shown}?`;
}

/** Narrowest and default width of the help drawer, in CSS pixels. */
export const HELP_MIN_WIDTH = 240;
export const HELP_DEFAULT_WIDTH = 416;

/**
 * Keep a help drawer width usable on the current screen.
 * @param {number|null|undefined} width Wanted width in pixels (not a number = the default).
 * @param {number} viewWidth Width of the window.
 * @returns {number} Width between HELP_MIN_WIDTH and 80 % of the window (never below the minimum).
 */
export function clampHelpWidth(width, viewWidth) {
  const wanted = Number.isFinite(width) ? width : Math.min(HELP_DEFAULT_WIDTH, viewWidth * 0.4);
  return Math.round(Math.max(HELP_MIN_WIDTH, Math.min(wanted, viewWidth * 0.8)));
}

/**
 * Where the help drawer goes, and how far the table scrolls sideways, so the cell being
 * filled in stays visible. The drawer prefers the right side and the table scrolls left to make
 * room; when the table cannot scroll far enough (last columns), the drawer opens on the left.
 * All positions are window pixels (as from getBoundingClientRect).
 * @param {{cellLeft: number, cellRight: number, areaLeft: number, areaRight: number, viewWidth: number,
 *   drawerWidth: number, scrollLeft: number, maxScroll: number, margin?: number}} p The cell, the
 *   edges of the table's visible area, the window width, the drawer width and the table's
 *   current and largest sideways scroll.
 * @returns {{side: 'right'|'left', scrollLeft: number}} Drawer side and the table's new scroll.
 */
export function helpPlacement({
  cellLeft, cellRight, areaLeft, areaRight, viewWidth, drawerWidth, scrollLeft, maxScroll, margin = 8,
}) {
  // Scroll needed to bring the cell between two edges; a cell wider than the gap shows its left part.
  // Browsers measure in fractions of a pixel but scroll in whole ones: allow 1 px either way.
  const fit = (lo, hi) => {
    const to = scrollLeft + Math.min(Math.max(0, cellRight - hi), cellLeft - lo);
    return { to: Math.min(Math.max(to, 0), maxScroll), ok: to >= -1 && to <= maxScroll + 1 };
  };
  const right = fit(areaLeft, Math.min(areaRight, viewWidth - drawerWidth - margin));
  if (right.ok) return { side: 'right', scrollLeft: right.to };
  const left = fit(Math.max(areaLeft, drawerWidth + margin), areaRight);
  if (left.ok) return { side: 'left', scrollLeft: left.to };
  // A window too narrow for both: keep the drawer right and show as much of the cell as possible.
  return { side: 'right', scrollLeft: right.to };
}
