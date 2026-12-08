// Unit tests for the GUI's pure helpers. Run with: node --test tests/js
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  chooseFilter, currentLabel, idColumnChoices, widthPercent, layoutScaleText, reviewSummary, reviewRowsShown, emptyInputsText, errorMessage, formatDateTime, headerRows, filterItems, filterValues, headerState, matchesQuery, partitionIds,
  filterSessions, layoutWarningText, sessionLabel, setMany, setUserValue, sortSessions, suggestFileName, withUserValues,
  modeNotice, currentModeName, parseOptions, applyDefaults, offList, hasHelp, helpImageUrl, relativeTo,
  emptyHistory, recordStep, undoStep, redoStep, selectAllQuestion, clampHelpWidth, helpPlacement, HELP_MIN_WIDTH,
  layoutColumnLabel, layoutColumnHeading, layoutHeaderRows, insertLayoutColumn, removeLayoutColumn, moveLayoutColumn, relabelLayoutColumn,
  explicitHeader, headerOwners, selectionRect, cellsIn, mergeCells, splitCells, setCellProps, insertHeaderRow,
  removeHeaderRow, setRowHeight,
} from '../../src/dlg/static/logic.js';

const row = (id, name, description, category, supplier = '') => (
  { id, values: { ID: id, Name: name, Description: description, Category: category, Supplier: supplier } });
const items = [
  row('A1', 'Hydraulic Pump', 'Main pump', 'Hydraulics', 'Acme'),
  row('B2', 'Pressure Sensor', 'Transducer', 'Sensors'),
  row('C3', 'Relief Valve', 'Pump protection', 'Hydraulics'),
];
const none = { search: '', onlySelected: false };

test('filter: no filter returns everything', () => {
  assert.equal(filterItems(items, none, new Set()).length, 3);
});

test('filter: search is case-insensitive and matches any column', () => {
  const ids = (f) => filterItems(items, { ...none, search: f }, new Set()).map((i) => i.id);
  assert.deepEqual(ids('HYDRAULIC'), ['A1', 'C3']);
  assert.deepEqual(ids('acme'), ['A1']);
  assert.deepEqual(ids('b2'), ['B2']);
});

test('filter: every search term must match (AND)', () => {
  const f = { ...none, search: 'pump  hydraulics' };
  assert.deepEqual(filterItems(items, f, new Set()).map((i) => i.id), ['A1', 'C3']);
  assert.deepEqual(filterItems(items, { ...none, search: 'pump sensors' }, new Set()), []);
});

test('filter: search and selected-only combine', () => {
  const sel = new Set(['A1', 'B2']);
  const f = { search: 'hydraulics', onlySelected: true };
  assert.deepEqual(filterItems(items, f, sel).map((i) => i.id), ['A1']);
});

test('filter: works with arbitrary column names', () => {
  const custom = [{ id: 'P1', values: { 'Part No': 'P1', Mass: '12 kg' } }, { id: 'P2', values: { 'Part No': 'P2' } }];
  assert.deepEqual(filterItems(custom, { ...none, search: '12 KG' }, new Set()).map((i) => i.id), ['P1']);
});

test('headerState', () => {
  assert.equal(headerState([], new Set(['A1'])), 'none');
  assert.equal(headerState(items, new Set()), 'none');
  assert.equal(headerState(items, new Set(['A1'])), 'some');
  assert.equal(headerState(items, new Set(['A1', 'B2', 'C3', 'Z'])), 'all');
});

test('setMany does not mutate its input', () => {
  const before = new Set(['A1']);
  const added = setMany(before, ['B2'], true);
  assert.deepEqual([...before], ['A1']);
  assert.deepEqual([...added].sort(), ['A1', 'B2']);
  assert.deepEqual([...setMany(added, ['A1', 'Q'], false)], ['B2']);
});

test('partitionIds keeps order and separates unknown IDs', () => {
  assert.deepEqual(partitionIds(['C3', 'X', 'A1', 'Y'], items),
    { known: ['C3', 'A1'], unknown: ['X', 'Y'] });
});

test('errorMessage handles string, list and missing detail', () => {
  assert.equal(errorMessage({ detail: 'Nope' }, 'fb'), 'Nope');
  assert.equal(errorMessage({ detail: [{ loc: ['body', 'name'], msg: 'too short' }] }, 'fb'), 'name: too short');
  assert.equal(errorMessage(null, 'fb'), 'fb');
});

const ids = (list) => list.map((i) => i.id);

test('column filters: only allowed values pass; blank cells count as ""', () => {
  const columns = { Category: new Set(['Hydraulics']) };
  assert.deepEqual(ids(filterItems(items, { ...none, columns }, new Set())), ['A1', 'C3']);
  const blanks = { Supplier: new Set(['']) };
  assert.deepEqual(ids(filterItems(items, { ...none, columns: blanks }, new Set())), ['B2', 'C3']);
  const missing = [{ id: 'X', values: {} }];
  assert.deepEqual(ids(filterItems(missing, { ...none, columns: blanks }, new Set())), ['X']);
});

test('column filters combine with each other, search and selected-only (AND)', () => {
  const columns = { Category: new Set(['Hydraulics', 'Sensors']), Supplier: new Set(['']) };
  assert.deepEqual(ids(filterItems(items, { ...none, columns }, new Set())), ['B2', 'C3']);
  assert.deepEqual(ids(filterItems(items, { ...none, columns, search: 'valve' }, new Set())), ['C3']);
  assert.deepEqual(ids(filterItems(items, { ...none, columns, onlySelected: true }, new Set(['B2']))), ['B2']);
});

test('filterValues: distinct, natural order, blanks last', () => {
  const list = [
    { id: '1', values: { Pos: 'A10' } }, { id: '2', values: { Pos: 'a2' } },
    { id: '3', values: { Pos: '' } }, { id: '4', values: { Pos: 'A10' } }, { id: '5', values: {} },
  ];
  assert.deepEqual(filterValues(list, {}, 'Pos'), ['a2', 'A10', '']);
});

test('filterValues: cascades from the other columns, ignoring its own filter', () => {
  const columns = { Category: new Set(['Sensors']), Supplier: new Set(['Acme']) };
  // Supplier list is narrowed by the Category filter only, not by its own filter.
  assert.deepEqual(filterValues(items, columns, 'Supplier'), ['']);
  assert.deepEqual(filterValues(items, { Category: new Set(['Sensors']) }, 'Category'),
    ['Hydraulics', 'Sensors']);
});

test('matchesQuery: case-insensitive substring; blanks match their label', () => {
  assert.equal(matchesQuery('Hydraulics', 'DRAU'), true);
  assert.equal(matchesQuery('Hydraulics', '  '), true);
  assert.equal(matchesQuery('Sensors', 'hyd'), false);
  assert.equal(matchesQuery('', 'blank'), true);
  assert.equal(matchesQuery('', 'x'), false);
});

test('chooseFilter: all ticked means no filter; typed text keeps only listed ticked values', () => {
  const values = ['Electrical', 'Hydraulics', 'Sensors', ''];
  assert.equal(chooseFilter(values, new Set(values), ''), null);
  assert.deepEqual([...chooseFilter(values, new Set(['Sensors', '']), '')], ['Sensors', '']);
  // Excel behaviour: with search text, unlisted values are dropped even if ticked.
  assert.deepEqual([...chooseFilter(values, new Set(values), 'sens')], ['Sensors']);
  assert.deepEqual([...chooseFilter(values, new Set(), '')], []);
});

test('sessionLabel shows the configuration name when set', () => {
  const fmt = () => 'DATE';
  assert.equal(sessionLabel({ name: 'P', configuration_name: 'Rig 7', count: 3, modified: 'x' }, fmt),
    'P — Rig 7 — 3 items — DATE');
  assert.equal(sessionLabel({ name: 'P', configuration_name: '', count: 1, modified: 'x' }, fmt),
    'P — 1 item — DATE');
  assert.equal(sessionLabel({ name: 'P', count: 0, modified: 'x' }, fmt), 'P — 0 items — DATE');
});

test('currentLabel', () => {
  assert.equal(currentLabel('', 'Rig'), '');
  assert.equal(currentLabel('P', ''), 'P');
  assert.equal(currentLabel('P', 'Rig 7'), 'P (configuration: Rig 7)');
});

test('withUserValues fills only input columns and does not mutate', () => {
  const cols = [{ name: 'ID' }, { name: 'SN', user_input: true }];
  const list = [{ id: '1', values: { ID: '1', SN: '' } }, { id: '2', values: { ID: '2', SN: '' } }];
  const merged = withUserValues(list, cols, { 1: { SN: 'S-1', ID: 'x' } });
  assert.deepEqual(merged.map((i) => i.values), [{ ID: '1', SN: 'S-1' }, { ID: '2', SN: '' }]);
  assert.equal(list[0].values.SN, '');
  assert.equal(withUserValues(list, [{ name: 'ID' }], {}), list); // no input columns: same array
});

test('typed values are searchable and filterable', () => {
  const cols = [{ name: 'ID' }, { name: 'SN', user_input: true }];
  const list = [{ id: '1', values: { ID: '1', SN: '' } }, { id: '2', values: { ID: '2', SN: '' } }];
  const merged = withUserValues(list, cols, { 2: { SN: 'abc-77' } });
  assert.deepEqual(ids(filterItems(merged, { ...none, search: 'ABC' }, new Set())), ['2']);
  assert.deepEqual(filterValues(merged, {}, 'SN'), ['abc-77', '']);
});

test('setUserValue adds, changes and removes values immutably', () => {
  const a = setUserValue({}, 'X', 'SN', '1');
  assert.deepEqual(a, { X: { SN: '1' } });
  const b = setUserValue(a, 'X', 'Lot', 'L');
  assert.deepEqual(b, { X: { SN: '1', Lot: 'L' } });
  assert.deepEqual(a, { X: { SN: '1' } });
  assert.deepEqual(setUserValue(setUserValue(b, 'X', 'SN', ''), 'X', 'Lot', ''), {});
});

test('suggestFileName: configuration first, then session, then default; Windows-safe', () => {
  assert.equal(suggestFileName('Rig 7, build B', 'Proj'), 'Rig 7, build B');
  assert.equal(suggestFileName('  ', 'Proj A'), 'Proj A');
  assert.equal(suggestFileName('', ''), 'declared_list');
  assert.equal(suggestFileName('a/b:c*d?', ''), 'a_b_c_d_');
  assert.equal(suggestFileName('Rig 7. ', ''), 'Rig 7');
  assert.equal(suggestFileName('...', ''), 'declared_list');
  assert.equal(suggestFileName('x'.repeat(150), '').length, 100);
});

const LIB = [
  { name: 'Rig 10', configuration_name: 'Build B', file: 'Rig 10.json', source: 'items.xlsx', count: 2, modified: '2026-11-18T10:00:00Z' },
  { name: 'rig 2', configuration_name: '', file: 'rig 2.json', source: 'other.xlsx', count: 12, modified: '2026-11-19T09:00:00Z' },
  { name: 'Alpha', configuration_name: 'Build A', file: 'Alpha.json', source: 'items.xlsx', count: 2, modified: '2026-11-17T08:00:00Z' },
];

test('filterSessions: terms AND over name, configuration, file and database', () => {
  assert.deepEqual(filterSessions(LIB, '').map((s) => s.name), ['Rig 10', 'rig 2', 'Alpha']);
  assert.deepEqual(filterSessions(LIB, 'RIG').map((s) => s.name), ['Rig 10', 'rig 2']);
  assert.deepEqual(filterSessions(LIB, 'rig build').map((s) => s.name), ['Rig 10']);
  assert.deepEqual(filterSessions(LIB, 'other.xlsx').map((s) => s.name), ['rig 2']);
  assert.deepEqual(filterSessions(LIB, 'alpha.json').map((s) => s.name), ['Alpha']);
});

test('sortSessions: natural text order, numbers, dates, direction, ties newest first', () => {
  assert.deepEqual(sortSessions(LIB, 'name', 'asc').map((s) => s.name), ['Alpha', 'rig 2', 'Rig 10']);
  assert.deepEqual(sortSessions(LIB, 'name', 'desc').map((s) => s.name), ['Rig 10', 'rig 2', 'Alpha']);
  assert.deepEqual(sortSessions(LIB, 'modified', 'desc').map((s) => s.name), ['rig 2', 'Rig 10', 'Alpha']);
  assert.deepEqual(sortSessions(LIB, 'count', 'asc').map((s) => s.name), ['Rig 10', 'Alpha', 'rig 2']);
  // Blank configuration sorts last, as in the column filter lists.
  assert.deepEqual(sortSessions(LIB, 'configuration_name', 'asc').map((s) => s.name), ['Alpha', 'Rig 10', 'rig 2']);
  assert.equal(LIB[0].name, 'Rig 10'); // input not modified
});

test('layoutWarningText: empty without warnings, counted and joined otherwise', () => {
  assert.equal(layoutWarningText([]), '');
  assert.equal(layoutWarningText(undefined), '');
  assert.equal(layoutWarningText(['A.']), 'Word table: 1 warning – A.');
  assert.equal(layoutWarningText(['A.', 'B.']), 'Word table: 2 warnings – A. B.');
});

test('emptyInputsText: nothing empty, left empty, written as text', () => {
  assert.equal(emptyInputsText({}, 'TBD'), '');
  assert.equal(emptyInputsText(undefined, ''), '');
  assert.equal(emptyInputsText({ Lot: 2, Note: 1 }, ''), 'Empty input cells: Lot 2, Note 1 (left empty).');
  assert.equal(emptyInputsText({ Lot: 2 }, 'TBD'), 'Empty input cells: Lot 2 (written as TBD).');
});

test('formatDateTime: local YYYY-MM-DD HH:MM, zero-padded; invalid input unchanged', () => {
  // Built from local components, so the test passes in any time zone.
  const local = new Date(2026, 0, 5, 7, 3, 59);
  assert.equal(formatDateTime(local.toISOString()), '2026-01-05 07:03');
  assert.equal(formatDateTime(new Date(2026, 10, 20, 23, 45).toISOString()), '2026-11-20 23:45');
  assert.equal(formatDateTime('not a date'), 'not a date');
  assert.equal(formatDateTime(''), '');
});

test('sessionLabel uses ISO date and time by default', () => {
  const modified = new Date(2026, 10, 20, 9, 5).toISOString();
  assert.equal(sessionLabel({ name: 'P', count: 2, modified }), 'P — 2 items — 2026-11-20 09:05');
});

test('headerRows groups cells by row, sorted by column; ignores cells outside', () => {
  const cells = [
    { row: 1, col: 1, text: 'Current' }, { row: 0, col: 2, text: 'Doc', row_span: 2 },
    { row: 0, col: 0, text: 'Electrical', col_span: 2 }, { row: 1, col: 0, text: 'Voltage' },
    { row: 5, col: 0, text: 'stray' },
  ];
  assert.deepEqual(headerRows(2, cells).map((r) => r.map((c) => c.text)),
    [['Electrical', 'Doc'], ['Voltage', 'Current']]);
  assert.deepEqual(headerRows(1, []), [[]]);
});

test('idColumnChoices: current header is selected, list unchanged', () => {
  const r = idColumnChoices('ID', ['ID', 'Name']);
  assert.deepEqual(r.options.map((o) => o.value), ['ID', 'Name']);
  assert.equal(r.selected, 'ID');
  assert.equal(r.missing, false);
});

test('idColumnChoices: a name the database lacks stays first and is marked', () => {
  const r = idColumnChoices('Part No', ['ID', 'Name']);
  assert.deepEqual(r.options[0], { value: 'Part No', label: 'Part No (not in this database)' });
  assert.equal(r.selected, 'Part No');
  assert.equal(r.missing, true);
});

test('idColumnChoices: nothing set picks the first header', () => {
  assert.equal(idColumnChoices('', ['Code', 'Name']).selected, 'Code');
  assert.equal(idColumnChoices('', []).selected, '');
});

test('widthPercent: rounds, keeps slivers visible', () => {
  assert.equal(widthPercent(0.1234), '12%');
  assert.equal(widthPercent(0.004), '<1%');
  assert.equal(widthPercent(0), '0%');
  assert.equal(widthPercent(1), '100%');
});

test('reviewSummary: totals and only the non-zero problems', () => {
  assert.equal(reviewSummary({ ok: 3, different: 0, unknown: 0, duplicate: 0 }), '3 rows: 3 OK');
  assert.equal(reviewSummary({ ok: 10, different: 1, unknown: 1, duplicate: 2 }),
    '12 rows: 10 OK · 1 different · 1 ID not in the database · 2 with a repeated ID');
  assert.equal(reviewSummary({ ok: 0, different: 0, unknown: 1, duplicate: 0 }), '1 row: 0 OK · 1 ID not in the database');
});

test('reviewRowsShown: problems only keeps different, unknown and repeated rows', () => {
  const rows = [{ status: 'ok', duplicate: false }, { status: 'different', duplicate: false },
    { status: 'unknown', duplicate: false }, { status: 'ok', duplicate: true }];
  assert.deepEqual(reviewRowsShown(rows, true), rows.slice(1));
  assert.equal(reviewRowsShown(rows, false), rows);
});

test('layoutScaleText: widths with scale factor and font sizes, parts left out when unknown', () => {
  assert.equal(
    layoutScaleText({ excel_width_cm: 20, word_width_cm: 25, excel_font_size: 11, word_font_size: 8 }),
    'Excel ≈ 20.0 cm wide → Word 25.0 cm (×1.25) · header text: Excel 11 pt, Word 8 pt');
  assert.equal(layoutScaleText({ excel_width_cm: null, word_width_cm: 24.7, word_font_size: 10.5 }),
    'Word table 24.7 cm wide · text 10.5 pt');
  assert.equal(layoutScaleText({}), '');
});

test('parseOptions: one per line, stripped, no empties or repeats', () => {
  assert.deepEqual(parseOptions(' Ann \r\n\nBob\nAnn\n  '), ['Ann', 'Bob']);
  assert.deepEqual(parseOptions(''), []);
});

test('modeNotice: only when the session says another mode', () => {
  assert.equal(modeNotice(null, 'Rig'), '');
  assert.equal(modeNotice(undefined, ''), '');
  assert.equal(modeNotice('Rig', 'Rig'), '');
  assert.equal(modeNotice('', ''), '');
  assert.equal(modeNotice('Rig', ''), 'It was saved with mode "Rig", but no mode is in use: check the database and the values.');
  assert.equal(modeNotice('', 'Lab'), 'It was saved without a mode, but mode "Lab" is in use: check the database and the values.');
});

test('applyDefaults: only empty cells of the given items, only columns with a default', () => {
  const specs = { Checked: { default: 'Ann' }, Serial: { default: '' } };
  const before = { A: { Checked: 'Bob' } };
  const after = applyDefaults(before, ['A', 'B'], specs);
  assert.deepEqual(after, { A: { Checked: 'Bob' }, B: { Checked: 'Ann' } });
  assert.deepEqual(before, { A: { Checked: 'Bob' } }); // not modified
  assert.equal(applyDefaults(before, ['A'], {}), before);
});

test('offList: only non-empty values outside a strict list', () => {
  const strict = { options: ['Ann', 'Bob'], only_options: true };
  assert.equal(offList('Eve', strict), true);
  assert.equal(offList('Ann', strict), false);
  assert.equal(offList('', strict), false);
  assert.equal(offList('Eve', { options: ['Ann'], only_options: false }), false);
  assert.equal(offList('Eve', undefined), false);
});

// Layout used below: "Item" merged over columns 0-1 in row 0; "Rating" merged down in column 2.
//   row 0: | Item (0-1)     | Rating (2, 2 rows) |
//   row 1: | No. | Name     |                    |
const cell = (row, col, text, extra = {}) => ({ row, col, row_span: 1, col_span: 1, text, align: 'left', valign: 'bottom', rotation: '', ...extra });
const grid = () => ({
  columns: [{ source: 'ID', width: 5 }, { source: 'Name', width: 20 }, { source: ['Volt', 'Amp'], width: 10 }],
  header: [cell(0, 0, 'Item', { col_span: 2 }), cell(0, 2, 'Rating', { row_span: 2 }), cell(1, 0, 'No.'), cell(1, 1, 'Name')],
  row_heights: [],
});
/** Each header row as the texts per column (a merged cell repeats its text). */
const covered = (layout) => {
  const rows = layoutHeaderRows(layout);
  const out = [...Array(rows)].map(() => Array(layout.columns.length).fill(null));
  for (const c of layout.header) {
    for (let r = c.row; r < c.row + c.row_span; r += 1) {
      for (let k = c.col; k < c.col + c.col_span; k += 1) {
        assert.equal(out[r][k], null, `overlap at ${r},${k}`);
        out[r][k] = c.text;
      }
    }
  }
  for (const row of out) assert.ok(row.every((t) => t !== null), 'gap in the header');
  return out;
};

test('layoutColumnLabel', () => {
  assert.equal(layoutColumnLabel({ source: ['A', 'B'] }), 'A + B');
  assert.equal(layoutColumnLabel({ source: 'A' }), 'A');
  assert.equal(layoutColumnLabel({ input: 'Lot' }), 'Lot');
  assert.equal(layoutColumnLabel({ blank: true }), '');
});

test('layoutColumnHeading: the readable name, else the label', () => {
  assert.equal(layoutColumnHeading({ source: 'SUPP_NM', name: 'Supplier' }), 'Supplier');
  assert.equal(layoutColumnHeading({ source: ['A', 'B'], name: '' }), 'A + B');
  assert.equal(layoutColumnHeading({ input: 'Lot' }), 'Lot');
});

test('a readable name fills new header cells and follows while the cell shows the old heading', () => {
  const added = insertLayoutColumn(grid(), 3, { source: 'SUPP_NM', name: 'Supplier', width: 8 });
  assert.equal(covered(added)[1][3], 'Supplier');
  assert.deepEqual(covered(explicitHeader({ columns: [{ source: 'A', name: 'Alpha' }], header: [], row_heights: [] })), [['Alpha']]);
  const named = insertLayoutColumn(grid(), 3, { source: 'SUPP_NM', width: 8 });
  named.columns[3].name = 'Supplier'; // typed in the Name field
  relabelLayoutColumn(named, 3, 'SUPP_NM');
  assert.equal(covered(named)[1][3], 'Supplier');
  delete named.columns[3].name; // cleared again: back to the database column
  relabelLayoutColumn(named, 3, 'Supplier');
  assert.equal(covered(named)[1][3], 'SUPP_NM');
});

test('insertLayoutColumn: inside a merge widens it; at the edge adds cells, label at the bottom', () => {
  const inside = insertLayoutColumn(grid(), 1, { source: 'Supplier', width: 8 });
  assert.deepEqual(covered(inside), [['Item', 'Item', 'Item', 'Rating'], ['No.', 'Supplier', 'Name', 'Rating']]);
  const end = insertLayoutColumn(grid(), 3, { input: 'Lot', width: 8 });
  assert.deepEqual(covered(end), [['Item', 'Item', 'Rating', ''], ['No.', 'Name', 'Rating', 'Lot']]);
  const before = grid();
  insertLayoutColumn(before, 0, { blank: true });
  assert.deepEqual(before, grid()); // not modified
  const implicit = insertLayoutColumn({ columns: [{ source: 'A' }], header: [], row_heights: [] }, 1, { source: 'B' });
  assert.deepEqual(implicit.header, []); // no header yet: still the column names
});

test('removeLayoutColumn: merges shrink, single cells go, the last column stays', () => {
  assert.deepEqual(covered(removeLayoutColumn(grid(), 0)), [['Item', 'Rating'], ['Name', 'Rating']]);
  assert.deepEqual(covered(removeLayoutColumn(grid(), 2)), [['Item', 'Item'], ['No.', 'Name']]);
  assert.throws(() => removeLayoutColumn({ columns: [{ source: 'A' }], header: [], row_heights: [] }, 0), /at least one column/);
});

test('moveLayoutColumn: swaps columns with their cells; refuses to cut a merge', () => {
  const moved = moveLayoutColumn(grid(), 0, 1); // ID and Name inside the "Item" merge
  assert.deepEqual(moved.columns.map((c) => c.source), ['Name', 'ID', ['Volt', 'Amp']]);
  assert.deepEqual(covered(moved), [['Item', 'Item', 'Rating'], ['Name', 'No.', 'Rating']]);
  assert.throws(() => moveLayoutColumn(grid(), 1, 1), /"Item" covers only one of the two columns/);
  assert.equal(moveLayoutColumn(grid(), 0, -1).columns[0].source, 'ID'); // already first: unchanged
  const flat = { columns: [{ source: 'A' }, { source: 'B' }], header: [cell(0, 0, 'a'), cell(0, 1, 'b')], row_heights: [] };
  assert.deepEqual(covered(moveLayoutColumn(flat, 1, -1)), [['b', 'a']]);
});

test('relabelLayoutColumn: the own bottom cell follows the source while it shows the old label', () => {
  const layout = insertLayoutColumn(grid(), 3, { source: 'Supplier', width: 8 });
  layout.columns[3] = { input: 'Lot', width: 8 };
  relabelLayoutColumn(layout, 3, 'Supplier');
  assert.deepEqual(covered(layout), [['Item', 'Item', 'Rating', ''], ['No.', 'Name', 'Rating', 'Lot']]);
  const typed = grid(); // "No." was written by the user: it stays
  typed.columns[0] = { source: 'Code', width: 5 };
  relabelLayoutColumn(typed, 0, 'ID');
  assert.equal(covered(typed)[1][0], 'No.');
  const merged = grid(); // column 2's only cell is merged down: still its own (one column wide)
  merged.columns[2] = { source: 'Power', width: 10 };
  relabelLayoutColumn(merged, 2, 'Rating');
  assert.equal(covered(merged)[0][2], 'Power');
});

test('explicitHeader and headerOwners', () => {
  const plain = explicitHeader({ columns: [{ source: 'A' }, { source: ['B', 'C'] }], header: [], row_heights: [] });
  assert.deepEqual(covered(plain), [['A', 'B + C']]);
  assert.deepEqual(headerOwners(grid()), [[0, 0, 1], [2, 3, 1]]);
});

test('selectionRect grows to whole merged cells', () => {
  // From "No." (1,0) to "Rating" (bottom part, 1,2): Rating covers rows 0-1, so the rectangle grows up,
  // and then takes in "Item" (0,0-1).
  assert.deepEqual(selectionRect(grid(), { row: 1, col: 0 }, { row: 1, col: 2 }), { r0: 0, c0: 0, r1: 1, c1: 2 });
  assert.deepEqual(selectionRect(grid(), { row: 1, col: 1 }, { row: 1, col: 1 }), { r0: 1, c0: 1, r1: 1, c1: 1 });
  assert.deepEqual(selectionRect(grid(), { row: 0, col: 1 }, { row: 0, col: 1 }), { r0: 0, c0: 0, r1: 0, c1: 1 });
  assert.deepEqual(cellsIn(grid(), { r0: 1, c0: 0, r1: 1, c1: 1 }), [2, 3]);
});

test('mergeCells and splitCells', () => {
  const merged = mergeCells(grid(), { r0: 1, c0: 0, r1: 1, c1: 1 });
  assert.deepEqual(covered(merged), [['Item', 'Item', 'Rating'], ['No.', 'No.', 'Rating']]);
  const empty = setCellProps(grid(), { r0: 1, c0: 0, r1: 1, c1: 0 }, { text: '' });
  assert.equal(covered(mergeCells(empty, { r0: 1, c0: 0, r1: 1, c1: 1 }))[1][0], 'Name'); // first non-empty text
  const split = splitCells(grid(), { r0: 0, c0: 0, r1: 1, c1: 2 });
  assert.deepEqual(covered(split), [['Item', '', 'Rating'], ['No.', 'Name', '']]);
  assert.equal(split.header.length, 6);
});

test('setCellProps applies to every cell of the rectangle', () => {
  const centred = setCellProps(grid(), { r0: 0, c0: 0, r1: 0, c1: 2 }, { align: 'center', rotation: 'up' });
  assert.deepEqual(centred.header.filter((c) => c.align === 'center').map((c) => c.text).sort(), ['Item', 'Rating']);
});

test('insertHeaderRow and removeHeaderRow keep the grid whole', () => {
  const top = insertHeaderRow(grid(), 0);
  assert.deepEqual(covered(top), [['', '', ''], ['Item', 'Item', 'Rating'], ['No.', 'Name', 'Rating']]);
  const middle = insertHeaderRow(grid(), 1); // "Rating" is merged down across row 1: it grows
  assert.deepEqual(covered(middle), [['Item', 'Item', 'Rating'], ['', '', 'Rating'], ['No.', 'Name', 'Rating']]);
  assert.deepEqual(covered(removeHeaderRow(middle, 1)), covered(grid()));
  assert.deepEqual(covered(removeHeaderRow(grid(), 0)), [['No.', 'Name', 'Rating']]);
  assert.throws(() => removeHeaderRow(removeHeaderRow(grid(), 0), 0), /at least one header row/);
});

test('setRowHeight pads and trims automatic heights', () => {
  assert.deepEqual(setRowHeight(grid(), 1, 40).row_heights, [null, 40]);
  assert.deepEqual(setRowHeight(setRowHeight(grid(), 1, 40), 1, null).row_heights, []);
  assert.deepEqual(insertHeaderRow(setRowHeight(grid(), 1, 40), 0).row_heights, [null, null, 40]);
  assert.deepEqual(removeHeaderRow(setRowHeight(grid(), 1, 40), 0).row_heights, [40]);
});

test('hasHelp: text or images', () => {
  assert.equal(hasHelp(undefined), false);
  assert.equal(hasHelp({ help: '', help_images: [] }), false);
  assert.equal(hasHelp({ options: ['a'] }), false);
  assert.equal(hasHelp({ help: 'x' }), true);
  assert.equal(hasHelp({ help: '', help_images: ['a.png'] }), true);
});

test('helpImageUrl encodes the column', () => {
  assert.equal(helpImageUrl('Size & code', 2), '/api/modes/help-image?column=Size+%26+code&index=2');
});

test('relativeTo: inside the folder relative, outside unchanged', () => {
  assert.equal(relativeTo('/share/modes/help/a.png', '/share/modes'), 'help/a.png');
  assert.equal(relativeTo('/share/modes/help/a.png', '/share/modes/'), 'help/a.png');
  assert.equal(relativeTo('/share/other/a.png', '/share/modes'), '/share/other/a.png');
  assert.equal(relativeTo('/share/modes2/a.png', '/share/modes'), '/share/modes2/a.png');
  assert.equal(relativeTo('/Share/Modes/a.png', '/share/modes'), '/Share/Modes/a.png'); // POSIX: case counts
  assert.equal(relativeTo('a.png', ''), 'a.png');
  assert.equal(relativeTo('C:\\Data\\Modes\\help\\a.png', 'c:\\data\\modes'), 'help/a.png');
  assert.equal(relativeTo('\\\\srv\\share\\modes\\a.png', '\\\\SRV\\share\\modes'), 'a.png');
  assert.equal(relativeTo('D:\\x\\a.png', 'C:\\data\\modes'), 'D:\\x\\a.png');
});

test('undo history: record, undo, redo', () => {
  let h = emptyHistory();
  assert.equal(undoStep(h, 'x'), null);
  assert.equal(redoStep(h, 'x'), null);
  h = recordStep(h, 'a'); // state was a, now b
  h = recordStep(h, 'b'); // now c
  let r = undoStep(h, 'c');
  assert.equal(r.snapshot, 'b');
  r = undoStep(r.history, 'b');
  assert.equal(r.snapshot, 'a');
  assert.equal(undoStep(r.history, 'a'), null);
  r = redoStep(r.history, 'a');
  assert.equal(r.snapshot, 'b');
  r = redoStep(r.history, 'b');
  assert.equal(r.snapshot, 'c');
  assert.equal(redoStep(r.history, 'c'), null);
});

test('undo history: a new change ends redo; the limit drops the oldest', () => {
  let h = recordStep(emptyHistory(), 'a');
  const r = undoStep(h, 'b');
  h = recordStep(r.history, 'a'); // changed again after undo
  assert.deepEqual(h.future, []);
  h = emptyHistory();
  for (let i = 0; i < 5; i += 1) h = recordStep(h, i, 3);
  assert.deepEqual(h.past, [2, 3, 4]);
});

test('select-all question: only above 5 rows, names the filter', () => {
  const none = { search: '', onlySelected: false, columns: {} };
  assert.equal(selectAllQuestion(5, true, none), '');
  assert.equal(selectAllQuestion(6, true, none), 'Select 6 items?');
  assert.equal(selectAllQuestion(12, false, none), 'Unselect 12 items?');
  const f = { search: ' pump ', onlySelected: true, columns: { Category: new Set(['A']), Supplier: new Set() } };
  assert.equal(selectAllQuestion(7, false, f),
    'Unselect 7 items shown with search "pump" and filter on Category, Supplier and selected only?');
});

test('clampHelpWidth keeps the drawer between the minimum and 80 % of the window', () => {
  assert.equal(clampHelpWidth(null, 1600), 416);
  assert.equal(clampHelpWidth(undefined, 800), 320); // default: 40 % of a small window
  assert.equal(clampHelpWidth(100, 1600), HELP_MIN_WIDTH);
  assert.equal(clampHelpWidth(1500, 1000), 800);
  assert.equal(clampHelpWidth(500, 200), HELP_MIN_WIDTH); // never below the minimum
  assert.equal(clampHelpWidth(Number.NaN, 1600), 416);
});

test('helpPlacement keeps the cell left of the drawer, or opens it on the left', () => {
  const base = { areaLeft: 20, areaRight: 990, viewWidth: 1000, drawerWidth: 300, scrollLeft: 0, maxScroll: 500 };
  // Already left of the drawer: nothing moves.
  assert.deepEqual(helpPlacement({ ...base, cellLeft: 100, cellRight: 300 }), { side: 'right', scrollLeft: 0 });
  // Under the drawer: the table scrolls so the cell ends 8 px before it (692).
  assert.deepEqual(helpPlacement({ ...base, cellLeft: 600, cellRight: 800 }), { side: 'right', scrollLeft: 108 });
  // Wider than the free space: its left edge stays at the table's edge.
  assert.deepEqual(helpPlacement({ ...base, cellLeft: 300, cellRight: 1000 }), { side: 'right', scrollLeft: 280 });
  // Last column, cannot scroll far enough: drawer on the left, nothing scrolls.
  assert.deepEqual(helpPlacement({ ...base, maxScroll: 50, cellLeft: 750, cellRight: 950 }), { side: 'left', scrollLeft: 0 });
  // On the left, a cell under the drawer scrolls back right when it can.
  assert.deepEqual(helpPlacement({ ...base, scrollLeft: 400, maxScroll: 450, cellLeft: 250, cellRight: 990 }),
    { side: 'left', scrollLeft: 342 });
  // Too narrow for either: drawer right, table scrolled as far as it goes.
  assert.deepEqual(helpPlacement({ ...base, viewWidth: 400, areaRight: 390, maxScroll: 10, cellLeft: 200, cellRight: 390 }),
    { side: 'right', scrollLeft: 10 });
  // On the left, a cell past the table's right edge scrolls into view.
  assert.deepEqual(helpPlacement({ ...base, areaLeft: 21, areaRight: 788, viewWidth: 800, drawerWidth: 320, maxScroll: 264,
    cellLeft: 617, cellRight: 822 }), { side: 'left', scrollLeft: 34 });
  // Last column at full scroll, a fraction of a pixel past the edge: still fits on the left.
  assert.deepEqual(helpPlacement({ ...base, areaLeft: 37, areaRight: 761.6, viewWidth: 800, drawerWidth: 320, scrollLeft: 264.3,
    maxScroll: 264, cellLeft: 557.2, cellRight: 762 }), { side: 'left', scrollLeft: 264 });
  // A cell scrolled out on the left comes back (drawer right).
  assert.deepEqual(helpPlacement({ ...base, scrollLeft: 200, cellLeft: -50, cellRight: 100 }), { side: 'right', scrollLeft: 130 });
});

test('currentModeName finds a renamed mode by a former name', () => {
  const modes = [{ name: 'Bench', former_names: ['Rig'] }, { name: 'Rig2' }, { name: 'Old', former_names: ['Rig2'] }];
  assert.equal(currentModeName('Rig', modes), 'Bench');
  assert.equal(currentModeName('Rig2', modes), 'Rig2'); // a mode with that name now wins
  assert.equal(currentModeName('Gone', modes), 'Gone');
  assert.equal(currentModeName('', modes), '');
  assert.equal(currentModeName(null, modes), null);
});
