/**
 * Browser GUI for the Declared List Generator.
 *
 * Talks to the FastAPI backend (/api/...). Item text is only ever inserted
 * with textContent, never innerHTML, so spreadsheet content cannot inject markup.
 */
import {
  chooseFilter, currentLabel, emptyInputsText, errorMessage, filterItems, filterSessions, filterValues,
  formatDateTime, headerRows, headerState, idColumnChoices, widthPercent, layoutScaleText, layoutWarningText,
  reviewRowsShown, reviewSummary, matchesQuery, partitionIds, sessionLabel, setMany, setUserValue,
  sortSessions, suggestFileName, withUserValues, modeNotice, currentModeName, parseOptions, applyDefaults, offList, hasHelp, helpImageUrl, relativeTo,
  clampHelpWidth, helpPlacement,
  layoutColumnLabel, layoutColumnHeading, layoutHeaderRows, insertLayoutColumn, removeLayoutColumn, moveLayoutColumn, relabelLayoutColumn,
  explicitHeader, selectionRect, cellsIn, mergeCells, splitCells, setCellProps, insertHeaderRow, removeHeaderRow,
  setRowHeight, emptyHistory, recordStep, undoStep, redoStep, selectAllQuestion,
} from './logic.js';

/** Label shown for empty cells in a filter list. */
const BLANK_LABEL = '(Blanks)';

const state = {
  columns: [], // shown columns {name, user_input}, in database order
  items: [],
  selected: new Set(),
  // columns: column name -> Set of allowed values (only filtered columns are present).
  filter: { search: '', onlySelected: false, columns: {} },
  // The open filter panel: column, offered values, ticked values, typed text, opening button.
  panel: null,
  sessions: [], // sessions in the user's library (for the "overwrite?" check on save)
  sessionName: '', // name of the session last loaded or saved
  sessionKind: 'user', // library the current session came from: 'user' | 'global' | 'other'
  sessionPath: '', // file of the session last loaded ('' after a save)
  libraryDirs: { user: '', global: '' }, // session library folders from the settings
  savedSettings: null, // last settings from the server (the Open buttons only open saved paths)
  configurationName: '', // configuration name of that session, as last loaded or saved
  userValues: {}, // values typed in user-input columns: {itemId: {column: value}}
  layoutWarnings: [], // Word table layout warnings from the last item load
  savedDatabase: '', // database, ID column and layout settings as last saved (detects a column change)
  fileNameEdited: false, // the user typed a file name; stop suggesting one
  exportedFile: '', // file name of the last export (for Open document / Open folder)
  exportedPath: '', // its full path (it may be an updated document outside the output folder)
  dirty: false, // selection changed since last load/save
  // Declared list document being worked on ({path, file_name, word, exported, version}); null when none.
  // With word: true it is a document open in MS Word, and path is Word's location (path or URL).
  document: null,
  // Modes folder, selected and active mode, what the mode replaces, library folders in use (GET /api/modes).
  modes: null,
  // The active mode's options per input column ({options, only_options, default}); {} without a mode.
  inputOptions: {},
  // From the last item load, for the Mode tab's summary: {layout, modified, inputs}; null before.
  itemsInfo: null,
  helpColumn: '', // input column whose help is shown ('' = panel closed)
  // Undo/redo of the item table: steps {selected, userValues, label}. selected and userValues are
  // never changed in place (setMany/setUserValue copy), so a step can keep them by reference.
  history: emptyHistory(),
  editingCell: '', // "id\ncolumn" of the cell whose typing is the newest step ('' = none)
};

const $ = (id) => document.getElementById(id);
const el = {
  source: $('source'), status: $('status'), dbAge: $('db-age'), itemsDate: $('items-date'),
  dbAgeDays: $('db-age-days'), rows: $('rows'), empty: $('empty'), undo: $('undo-btn'), redo: $('redo-btn'),
  search: $('search'), onlySelected: $('only-selected'), headRow: $('head-row'),
  clearFilters: $('clear-filters-btn'), panel: $('filter-panel'), panelTitle: $('filter-title'),
  panelQuery: $('filter-query'), panelAll: $('filter-all'), panelValues: $('filter-values'),
  panelOk: $('filter-ok'), panelCancel: $('filter-cancel'), panelClear: $('filter-clear'),
  settings: $('pane-settings'), itemsFile: $('items-file'), idColumn: $('id-column'), idColumnPick: $('id-column-pick'), idColumnHint: $('id-column-hint'), outputDir: $('output-dir'),
  templateFile: $('template-file'), templateBrowse: $('template-browse'),
  layoutFile: $('layout-file'), layoutBrowse: $('layout-browse'), layoutSheet: $('layout-sheet'),
  fontSize: $('font-size'), markEmpty: $('mark-empty'), emptyText: $('empty-text'),
  itemsBrowse: $('items-browse'), outputBrowse: $('output-browse'), settingsSave: $('settings-save'),
  configFile: $('config-file'), browse: $('browse-dialog'), browseTitle: $('browse-title'),
  browseRoots: $('browse-roots'), browseUp: $('browse-up'), browsePath: $('browse-path'), browseGo: $('browse-go'),
  browseList: $('browse-list'), browseError: $('browse-error'), browseChoice: $('browse-choice'),
  browseCancel: $('browse-cancel'), browseSelect: $('browse-select'),
  clear: $('clear-btn'), count: $('count'), exportBtn: $('export-btn'), exportNewBtn: $('export-new-btn'),
  selectVisible: $('select-visible'), sessionName: $('session-name'), configName: $('config-name'),
  openDoc: $('open-doc-btn'), openFolder: $('open-folder-btn'),
  current: $('current'), fileName: $('file-name'), fileNameReset: $('file-name-reset'), version: $('version'), exitBtn: $('exit-btn'), stopped: $('stopped'),
  save: $('save-btn'), saveTo: $('save-to-btn'), libraryBtn: $('library-btn'),
  reviewBtn: $('review-btn'), reviewDialog: $('review-dialog'), reviewSummary: $('review-summary'),
  reviewOnly: $('review-only'), reviewTable: $('review-table'), reviewHint: $('review-hint'),
  reviewWarnings: $('review-warnings'), reviewError: $('review-error'), reviewClose: $('review-close'),
  docOpenBtn: $('doc-open-btn'), docRow: $('doc-row'), docName: $('doc-name'), docCloseBtn: $('doc-close-btn'), library: $('library-dialog'),
  libraryFolder: $('library-folder'), libraryChange: $('library-change'), librarySearch: $('library-search'),
  libraryCount: $('library-count'), libraryRows: $('library-rows'), libraryEmpty: $('library-empty'),
  libraryError: $('library-error'), librarySkipped: $('library-skipped'), libraryChoice: $('library-choice'),
  layoutBtn: $('layout-btn'), layoutDialog: $('layout-dialog'), layoutSource: $('layout-source'),
  layoutScale: $('layout-scale'),
  layoutTable: $('layout-table'), layoutWarnings: $('layout-warnings'), layoutError: $('layout-error'),
  layoutClose: $('layout-close'),
  libraryDelete: $('library-delete'), libraryClose: $('library-close'), libraryLoad: $('library-load'),
  wordOpenBtn: $('word-open-btn'), wordDialog: $('word-dialog'), wordRows: $('word-rows'), wordEmpty: $('word-empty'),
  wordError: $('word-error'), wordRefresh: $('word-refresh'), wordCancel: $('word-cancel'), wordOpen: $('word-open'),
  tabs: [...document.querySelectorAll('.ribbon-tabs [role="tab"]')], slMode: $('sl-mode'), slDirty: $('sl-dirty'),
  slDoc: $('sl-doc'), modeNone: $('mode-none'),
  modeNewBtn: $('mode-new-btn'), setupBtn: $('setup-btn'), setupDialog: $('setup-dialog'), setupClose: $('setup-close'),
  sessionPath: $('session-path'), helpPanel: $('help-panel'), helpTitle: $('help-title'), helpText: $('help-text'),
  helpImages: $('help-images'), helpClose: $('help-close'), helpResize: $('help-resize'),
  tableWrap: document.querySelector('.table-area > .table-wrap'), imageDialog: $('image-dialog'), imageFull: $('image-full'),
  inUse: $('in-use'), inUseRows: $('in-use-rows'),
  modeBox: $('mode-box'), modeSelect: $('mode-select'), modeEditBtn: $('mode-edit-btn'), modeNote: $('mode-note'),
  modesDir: $('modes-dir'), modesBrowse: $('modes-browse'), setupSave: $('setup-save'),
  sessionsDir: $('sessions-dir'), sessionsBrowse: $('sessions-browse'), sessionsDirNote: $('sessions-dir-note'),
  globalSessionsDir: $('global-sessions-dir'), globalSessionsBrowse: $('global-sessions-browse'),
  globalSessionsDirNote: $('global-sessions-dir-note'),
  modeDialog: $('mode-dialog'), modePick: $('mode-pick'), modeFile: $('mode-file'), modeFolder: $('mode-folder'),
  modeFields: $('mode-fields'), modeColumnsBtn: $('mode-columns-btn'), modeColumnsNote: $('mode-columns-note'),
  modeInputs: $('mode-inputs'), modeInputsEmpty: $('mode-inputs-empty'), modeError: $('mode-error'),
  modeSaveAs: $('mode-save-as'), modeClose: $('mode-close'), modeSave: $('mode-save'), modeMove: $('mode-move-btn'), modeRename: $('mode-rename-btn'),
  inputLists: $('input-lists'),
  modeLayoutNote: $('mode-layout-note'), modeLayoutBtn: $('mode-layout-btn'),
  le: $('layout-editor'), leSource: $('le-source'), leImport: $('le-import'), leImportFile: $('le-import-file'),
  leStart: $('le-start'), leRemove: $('le-remove'), leNone: $('le-none'), leBody: $('le-body'),
  leColumns: $('le-columns'), leAdd: $('le-add'), leScale: $('le-scale'), lePreview: $('le-preview'),
  leWarnings: $('le-warnings'), leError: $('le-error'), leInputs: $('le-inputs'), leState: $('le-state'),
  leClose: $('le-close'), leSave: $('le-save'),
  leMerge: $('le-merge'), leSplit: $('le-split'), leAlign: $('le-align'), leValign: $('le-valign'),
  leRotation: $('le-rotation'), leRowAbove: $('le-row-above'), leRowBelow: $('le-row-below'),
  leRowRemove: $('le-row-remove'), leRowHeight: $('le-row-height'), leText: $('le-text'),
  leSelection: $('le-selection'), leHeader: $('le-header'), lePreviewBlock: $('le-preview-block'),
};

/**
 * Show a message in the status bar.
 * @param {string} text Message text.
 * @param {'ok'|'error'|'warn'} kind Visual style; errors use role=alert.
 * @param {{label: string, run: function}|null} [action] A button shown after the text.
 */
function showStatus(text, kind = 'ok', action = null) {
  el.status.textContent = text;
  if (action) {
    // One button that acts on the message, e.g. "Switch to mode 'Rig'"; gone with the next message.
    const btn = make('button', action.label, 'status-action');
    btn.type = 'button';
    btn.addEventListener('click', action.run);
    el.status.append(' ', btn);
  }
  el.status.className = `status ${kind}`;
  el.status.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  el.status.hidden = false;
}

/**
 * Show or hide the banner for an item database older than the limit in Settings.
 * It is separate from the status bar so later messages do not hide it.
 * @param {string} [warning] Warning from the server; empty hides the banner.
 */
function showDatabaseAge(warning) {
  el.dbAge.textContent = warning ? `⚠ ${warning}` : '';
  el.dbAge.hidden = !warning;
}

/** Hide the status bar. */
function clearStatus() {
  el.status.hidden = true;
}

/**
 * Call the backend and return parsed JSON (or the raw Response when asked).
 * @param {string} path URL path.
 * @param {RequestInit & {raw?: boolean}} [opts] fetch options; `raw` returns the Response.
 * @returns {Promise<*>} Parsed body, or Response when `raw`.
 * @throws {Error} With a readable message for non-2xx responses or network failure.
 */
async function api(path, opts = {}) {
  const { raw, ...init } = opts;
  let res;
  try {
    res = await fetch(path, init);
  } catch {
    throw new Error('Cannot reach the server. Is it still running?');
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const err = new Error(errorMessage(body, `Request failed (${res.status})`));
    err.status = res.status; // lets callers react to e.g. 409 (file exists)
    throw err;
  }
  if (raw) return res;
  return res.status === 204 ? null : res.json();
}

/**
 * Send JSON to the backend.
 * @param {string} path URL path.
 * @param {string} method HTTP method.
 * @param {*} body JSON-serialisable body.
 * @param {boolean} [raw] Return the Response instead of parsed JSON.
 * @returns {Promise<*>} See {@link api}.
 */
function sendJson(path, method, body, raw = false) {
  return api(path, {
    method, raw,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/**
 * Create an element with optional text and class.
 * @param {string} tag Tag name.
 * @param {string} [text] Text content.
 * @param {string} [cls] Class name.
 * @returns {HTMLElement} The new element.
 */
function make(tag, text = '', cls = '') {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

/** All items with the typed values filled into the user-input columns. */
const mergedItems = () => withUserValues(state.items, state.columns, state.userValues);

/** Items passing the current filter (typed values included). */
const visible = () => filterItems(mergedItems(), state.filter, state.selected);

/** Rebuild the table body for the current filter. */
function renderRows() {
  const shown = visible();
  const frag = document.createDocumentFragment();
  for (const item of shown) frag.append(buildRow(item));
  el.rows.replaceChildren(frag);
  el.empty.hidden = shown.length > 0;
  updateSummary();
}

/**
 * Build one table row.
 * @param {{id:string,values:Object<string,string>}} item The (merged) item.
 * @returns {HTMLTableRowElement} The row.
 */
function buildRow(item) {
  const tr = make('tr');
  tr.dataset.id = item.id;
  tr.classList.toggle('selected', state.selected.has(item.id));
  const td = make('td', '', 'check');
  const cb = make('input');
  cb.type = 'checkbox';
  cb.checked = state.selected.has(item.id);
  cb.setAttribute('aria-label', `Select ${item.id}`);
  td.append(cb);
  tr.append(td, ...state.columns.map((c) => (c.user_input ? inputCell(item, c.name) : make('td', item.values[c.name] ?? ''))));
  return tr;
}

/**
 * Rebuild one row in place, e.g. after its selection changed (its input cells change kind).
 * @param {HTMLTableRowElement} tr The row.
 * @returns {HTMLTableRowElement} The new row.
 */
function rebuildRow(tr) {
  const item = mergedItems().find((i) => i.id === tr.dataset.id);
  const fresh = buildRow(item);
  tr.replaceWith(fresh);
  return fresh;
}

/**
 * Build an editable cell for a user-input column. It is read-only while the
 * row is not selected, because only values of selected items are kept. With
 * the mode's options it is a drop-down (*only these values*) or offers them
 * as suggestions; a value outside a strict list is kept but marked.
 * @param {{id:string,values:Object<string,string>}} item The (merged) item.
 * @param {string} column Column name.
 * @returns {HTMLTableCellElement} The cell.
 */
function inputCell(item, column) {
  const td = make('td', '', 'input-cell');
  const value = item.values[column] ?? '';
  const spec = state.inputOptions[column];
  const selected = state.selected.has(item.id);
  let input;
  if (selected && spec?.only_options) {
    input = make('select', '', 'cell-input');
    const options = [new Option('', ''), ...spec.options.map((o) => new Option(o, o))];
    if (offList(value, spec)) options.push(new Option(`⚠ ${value} (not in the list)`, value));
    input.replaceChildren(...options);
    input.value = value;
  } else {
    input = make('input', '', 'cell-input');
    input.type = 'text';
    input.value = value;
    input.readOnly = !selected;
    if (selected && spec?.options.length) input.setAttribute('list', inputListId(column));
  }
  input.dataset.column = column;
  input.setAttribute('aria-label', `${column} for ${item.id}`);
  if (offList(value, spec)) {
    td.classList.add('off-list');
    td.title = `"${value}" is not one of the values the mode allows for ${column}.`;
  }
  td.append(input);
  return td;
}

/**
 * Id of the suggestion list (datalist) of an input column.
 * @param {string} column Column name.
 * @returns {string} The element id.
 */
function inputListId(column) {
  return `input-list-${Object.keys(state.inputOptions).indexOf(column)}`;
}

/** Build the suggestion lists (datalists) for the input columns that have options. */
function renderInputLists() {
  const lists = Object.entries(state.inputOptions).map(([column, spec]) => {
    const list = make('datalist');
    list.id = inputListId(column);
    list.append(...spec.options.map((o) => new Option(o)));
    return list;
  });
  el.inputLists.replaceChildren(...lists);
}

/** Refresh the count, header checkbox and button states (no row rebuild). */
function updateSummary() {
  const shown = visible();
  const n = state.selected.size;
  el.count.textContent = `${n} selected · showing ${shown.length} of ${state.items.length}`;
  const hs = headerState(shown, state.selected);
  el.selectVisible.checked = hs === 'all';
  el.selectVisible.indeterminate = hs === 'some';
  el.selectVisible.disabled = shown.length === 0;
  el.exportBtn.disabled = n === 0;
  el.exportNewBtn.disabled = n === 0;
  const nFilters = Object.keys(state.filter.columns).length;
  el.clearFilters.textContent = nFilters ? `Clear filters (${nFilters})` : 'Clear filters';
  el.clearFilters.disabled = nFilters === 0;
  el.clear.disabled = n === 0;
}

/**
 * Replace the selection and mark the session as changed.
 * @param {Set<string>} next The new selection.
 */
function changeSelection(next) {
  state.selected = next;
  setDirty(true);
}

/**
 * Record whether the session has unsaved changes and show it in the status line.
 * @param {boolean} value True when there are unsaved changes.
 */
function setDirty(value) {
  state.dirty = value;
  el.slDirty.hidden = !value;
}

// ---- Undo / redo (item table) ---------------------------------------------

/**
 * The item table's state as an undo step.
 * @param {string} label What the change after this state does (shown on the buttons).
 * @returns {{selected: Set<string>, userValues: object, label: string}} The step.
 */
function tableState(label) {
  return { selected: state.selected, userValues: state.userValues, label };
}

/**
 * Remember the table as it is now, just before a change, so the change can be undone.
 * @param {string} label What the change does, e.g. "select DL-001".
 */
function rememberStep(label) {
  state.history = recordStep(state.history, tableState(label));
  state.editingCell = '';
  updateUndoButtons();
}

/** Drop the undo history (a session or document was loaded, or the items were read again). */
function forgetHistory() {
  state.history = emptyHistory();
  state.editingCell = '';
  updateUndoButtons();
}

/** Enable the Undo/Redo buttons and name the step each would undo/redo. */
function updateUndoButtons() {
  const last = state.history.past.at(-1);
  const next = state.history.future.at(-1);
  el.undo.disabled = !last;
  el.redo.disabled = !next;
  el.undo.title = last ? `Undo: ${last.label} (Ctrl+Z)` : 'Nothing to undo';
  el.redo.title = next ? `Redo: ${next.label} (Ctrl+Y)` : 'Nothing to redo';
}

/**
 * Undo or redo one step of the item table.
 * @param {boolean} redo True to redo, false to undo.
 */
function undoRedo(redo) {
  const { history } = state;
  const step = redo ? history.future.at(-1) : history.past.at(-1);
  if (!step) return;
  // The state now goes to the other list, under the same label: it is the same change seen from the other side.
  const result = (redo ? redoStep : undoStep)(history, tableState(step.label));
  state.history = result.history;
  state.selected = result.snapshot.selected;
  state.userValues = result.snapshot.userValues;
  state.editingCell = '';
  setDirty(true); // also after Save: the table no longer matches the saved session
  renderRows();
  updateUndoButtons();
  showStatus(`${redo ? 'Redone' : 'Undone'}: ${step.label}.`);
}

/**
 * Tell whether a key press belongs to a text field (its own Ctrl+Z undoes typing there).
 * @param {EventTarget} target The element the key went to.
 * @returns {boolean} True for text inputs, text areas, drop-downs and editable content.
 */
function isTextField(target) {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable || ['TEXTAREA', 'SELECT'].includes(target.tagName)) return true;
  return target.tagName === 'INPUT' && !['checkbox', 'radio', 'button', 'submit', 'reset'].includes(target.type);
}

/** localStorage key of the open ribbon tab ('' = folded). */
const RIBBON_KEY = 'dlg.ribbonTab';

/**
 * Open one ribbon tab's group of controls, or fold the ribbon.
 * @param {string} name 'session', 'mode', 'settings', or '' to fold.
 */
function openTab(name) {
  for (const tab of el.tabs) {
    const on = tab.dataset.pane === name;
    tab.setAttribute('aria-selected', String(on));
    document.getElementById(tab.getAttribute('aria-controls')).hidden = !on;
  }
  try {
    localStorage.setItem(RIBBON_KEY, name);
  } catch {
    // Storage can be off (private mode); the tab then just isn't remembered.
  }
}

/** Open the tab that was open last time (folded on the first visit). */
function restoreTab() {
  let name = '';
  try {
    name = localStorage.getItem(RIBBON_KEY) || '';
  } catch {
    // see openTab
  }
  openTab(el.tabs.some((t) => t.dataset.pane === name) ? name : '');
}

/**
 * The heading DLG shows for a column: its readable name from the mode's layout, else its name.
 * @param {string} name The column (value key).
 * @returns {string} The heading.
 */
function columnHeading(name) {
  return state.columns.find((c) => c.name === name)?.title || name;
}

/** Build the column headers (after the select-all checkbox), each with a filter button. */
function renderHeader() {
  const check = el.headRow.firstElementChild;
  el.headRow.replaceChildren(check, ...state.columns.map(({ name, user_input: userInput, title }) => {
    const th = make('th');
    th.scope = 'col';
    const inner = make('div', '', 'th-inner');
    const btn = make('button', '▾', 'filter-btn');
    btn.type = 'button';
    btn.dataset.column = name;
    btn.setAttribute('aria-haspopup', 'dialog');
    btn.setAttribute('aria-expanded', 'false');
    // A readable name from the mode's table layout replaces a cryptic database name.
    const label = make('span', title || name);
    if (title) th.title = `Database column: ${name}`;
    if (userInput) {
      label.append(make('span', ' ✎', 'input-mark'));
      th.title = 'Typed by you for each selected item';
    }
    inner.append(label);
    if (userInput && hasHelp(state.inputOptions[name])) {
      const help = make('button', 'ⓘ', 'help-btn');
      help.type = 'button';
      help.dataset.help = name;
      help.title = `Help for ${name}`;
      help.setAttribute('aria-label', `Help for ${name}`);
      inner.append(help);
    }
    inner.append(btn);
    th.append(inner);
    return th;
  }));
  updateFilterButtons();
  // After a reload (e.g. another mode) the open help may have changed or gone.
  showHelp(state.helpColumn);
}

/**
 * Show the help of an input column in the drawer over the side of the window, or close it.
 * @param {string} column The input column ('' closes the panel).
 */
function showHelp(column) {
  const spec = state.inputOptions[column];
  if (!column || !hasHelp(spec)) {
    state.helpColumn = '';
    el.helpPanel.hidden = true;
    markHelpButtons();
    return;
  }
  state.helpColumn = column;
  el.helpTitle.textContent = `Help: ${column}`;
  el.helpText.textContent = spec.help || '';
  el.helpText.hidden = !spec.help;
  el.helpImages.replaceChildren(...(spec.help_images || []).map((name, index) => {
    const img = make('img');
    img.src = helpImageUrl(column, index);
    img.alt = `${column}: ${name}`;
    img.title = 'Click to see it full size';
    img.addEventListener('click', () => {
      el.imageFull.src = img.src;
      el.imageFull.alt = img.alt;
      el.imageDialog.showModal();
    });
    // A missing or unreadable file shows its name instead of a broken picture.
    img.addEventListener('error', () => img.replaceWith(make('p', `⚠ Image not found: ${name}`, 'help-missing')));
    return img;
  }));
  el.helpPanel.hidden = false;
  markHelpButtons();
  placeHelp();
}

/** localStorage key of the help drawer's width in pixels (dragged by the user). */
const HELP_WIDTH_KEY = 'dlg.helpWidth';

/** The help drawer's width as stored last time (the default if none or storage is off). */
function storedHelpWidth() {
  try {
    return clampHelpWidth(Number.parseFloat(localStorage.getItem(HELP_WIDTH_KEY) ?? ''), window.innerWidth);
  } catch {
    return clampHelpWidth(null, window.innerWidth);
  }
}

/**
 * Size the open help drawer and choose its side, scrolling the table sideways so the cell being
 * filled in (or, without one, the header of the help's column) is not under the drawer.
 * @param {number} [width] Drawer width in pixels (default: the stored width).
 */
function placeHelp(width = storedHelpWidth()) {
  if (el.helpPanel.hidden) return;
  const drawerWidth = clampHelpWidth(width, window.innerWidth);
  el.helpPanel.style.setProperty('--help-width', `${drawerWidth}px`);
  const active = document.activeElement;
  const cell = (el.rows.contains(active) && active.classList.contains('cell-input'))
    ? active.closest('td')
    : el.headRow.querySelector(`.help-btn[data-help="${CSS.escape(state.helpColumn)}"]`)?.closest('th');
  if (!cell) return;
  const wrap = el.tableWrap;
  const box = cell.getBoundingClientRect();
  const area = wrap.getBoundingClientRect();
  const place = helpPlacement({
    // clientLeft/clientWidth: the visible area inside the border, without a vertical scrollbar.
    cellLeft: box.left, cellRight: box.right, areaLeft: area.left + wrap.clientLeft,
    areaRight: area.left + wrap.clientLeft + wrap.clientWidth,
    viewWidth: document.documentElement.clientWidth, drawerWidth,
    scrollLeft: wrap.scrollLeft, maxScroll: wrap.scrollWidth - wrap.clientWidth,
  });
  el.helpPanel.classList.toggle('left', place.side === 'left');
  wrap.scrollLeft = place.scrollLeft;
}

/** Let the user drag the drawer's inner edge to change its width; the width is remembered. */
function bindHelpResize() {
  let dragging = false;
  const widthAt = (x) => clampHelpWidth(
    el.helpPanel.classList.contains('left') ? x : window.innerWidth - x, window.innerWidth);
  el.helpResize.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    dragging = true;
    el.helpResize.setPointerCapture(e.pointerId);
    el.helpResize.classList.add('dragging');
    e.preventDefault(); // no text selection while dragging
  });
  el.helpResize.addEventListener('pointermove', (e) => {
    // Only the width while dragging: the side and the table are settled when the drag ends.
    if (dragging) el.helpPanel.style.setProperty('--help-width', `${widthAt(e.clientX)}px`);
  });
  const end = (e) => {
    if (!dragging) return;
    dragging = false;
    el.helpResize.classList.remove('dragging');
    const width = widthAt(e.clientX);
    try {
      localStorage.setItem(HELP_WIDTH_KEY, String(width));
    } catch {
      // Storage can be off (private mode); the width then just isn't remembered.
    }
    placeHelp(width);
  };
  el.helpResize.addEventListener('pointerup', end);
  el.helpResize.addEventListener('pointercancel', end);
  window.addEventListener('resize', () => placeHelp());
}

/** Mark the ⓘ of the column whose help is open. */
function markHelpButtons() {
  for (const btn of el.headRow.querySelectorAll('.help-btn')) {
    const open = btn.dataset.help === state.helpColumn;
    btn.classList.toggle('active', open);
    btn.setAttribute('aria-expanded', String(open));
  }
}

/** Highlight the filter buttons of filtered columns. */
function updateFilterButtons() {
  for (const btn of el.headRow.querySelectorAll('.filter-btn')) {
    const active = Object.hasOwn(state.filter.columns, btn.dataset.column);
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-label', `Filter ${btn.dataset.column}${active ? ' (filtered)' : ''}`);
    btn.title = active ? 'Filtered – click to change' : 'Filter this column';
  }
}

/** Apply a change to the column filters and refresh the table. */
function filtersChanged() {
  updateFilterButtons();
  renderRows();
}

/**
 * Open the filter panel for a column, below its header button.
 * @param {HTMLButtonElement} btn The column's filter button.
 */
function openFilter(btn) {
  const column = btn.dataset.column;
  if (state.panel) closeFilter(false);
  const values = filterValues(mergedItems(), state.filter.columns, column);
  const current = state.filter.columns[column];
  state.panel = {
    column, values, button: btn, query: '',
    checked: new Set(current ? values.filter((v) => current.has(v)) : values),
  };
  el.panelTitle.textContent = `Filter: ${columnHeading(column)}`;
  el.panelQuery.value = '';
  el.panelClear.disabled = !current;
  renderFilterList();
  el.panel.hidden = false;
  btn.setAttribute('aria-expanded', 'true');
  positionPanel();
  el.panelQuery.focus();
}

/** Place the panel under its button, kept inside the window. */
function positionPanel() {
  const r = state.panel.button.getBoundingClientRect();
  const w = el.panel.offsetWidth;
  el.panel.style.left = `${Math.max(8, Math.min(r.left, window.innerWidth - w - 8))}px`;
  el.panel.style.top = `${Math.min(r.bottom + 4, Math.max(8, window.innerHeight - el.panel.offsetHeight - 8))}px`;
}

/** Values of the open panel that match the typed text. */
const listedValues = () => state.panel.values.filter((v) => matchesQuery(v, state.panel.query, BLANK_LABEL));

/** Rebuild the value checkboxes of the open panel and its select-all/OK state. */
function renderFilterList() {
  const listed = listedValues();
  const frag = document.createDocumentFragment();
  for (const v of listed) {
    const label = make('label', '', 'filter-option');
    const cb = make('input');
    cb.type = 'checkbox';
    cb.checked = state.panel.checked.has(v);
    cb.dataset.value = v;
    label.append(cb, v === '' ? make('span', BLANK_LABEL, 'filter-blank') : make('span', v));
    frag.append(label);
  }
  if (listed.length === 0) frag.append(make('p', 'No matching values.', 'muted filter-option'));
  el.panelValues.replaceChildren(frag);
  updateFilterControls();
}

/** Refresh the select-all box and OK button without rebuilding the list. */
function updateFilterControls() {
  const listed = listedValues();
  const n = listed.filter((v) => state.panel.checked.has(v)).length;
  el.panelAll.checked = listed.length > 0 && n === listed.length;
  el.panelAll.indeterminate = n > 0 && n < listed.length;
  el.panelAll.disabled = listed.length === 0;
  el.panelOk.disabled = n === 0; // an empty filter would hide every row
}

/**
 * Close the filter panel.
 * @param {boolean} [refocus] Return focus to the column's filter button.
 */
function closeFilter(refocus = true) {
  if (!state.panel) return;
  const { button } = state.panel;
  button.setAttribute('aria-expanded', 'false');
  el.panel.hidden = true;
  state.panel = null;
  if (refocus) button.focus();
}

/** Apply the open panel's choice (OK). */
function applyFilter() {
  const { column, values, checked, query } = state.panel;
  const allowed = chooseFilter(values, checked, query);
  if (allowed) state.filter.columns[column] = allowed;
  else delete state.filter.columns[column];
  closeFilter();
  filtersChanged();
}

/** Remove the open panel's column filter. */
function clearColumnFilter() {
  delete state.filter.columns[state.panel.column];
  closeFilter();
  filtersChanged();
}

/** Wire up the column filter buttons and the filter panel. */
function bindFilterEvents() {
  el.headRow.addEventListener('click', (e) => {
    const help = e.target.closest('.help-btn');
    if (help) {
      showHelp(state.helpColumn === help.dataset.help ? '' : help.dataset.help);
      return;
    }
    const btn = e.target.closest('.filter-btn');
    if (!btn) return;
    if (state.panel?.button === btn) closeFilter();
    else openFilter(btn);
  });
  el.panelQuery.addEventListener('input', () => {
    state.panel.query = el.panelQuery.value;
    renderFilterList();
  });
  el.panelValues.addEventListener('change', (e) => {
    const v = e.target.dataset.value;
    if (v === undefined) return;
    if (e.target.checked) state.panel.checked.add(v);
    else state.panel.checked.delete(v);
    updateFilterControls();
  });
  el.panelAll.addEventListener('change', () => {
    for (const v of listedValues()) {
      if (el.panelAll.checked) state.panel.checked.add(v);
      else state.panel.checked.delete(v);
    }
    renderFilterList();
  });
  el.panelOk.addEventListener('click', applyFilter);
  el.panelCancel.addEventListener('click', () => closeFilter());
  el.panelClear.addEventListener('click', clearColumnFilter);
  el.panel.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeFilter();
    else if (e.key === 'Enter' && e.target === el.panelQuery && !el.panelOk.disabled) applyFilter();
  });
  // Clicking elsewhere cancels, like a menu.
  document.addEventListener('mousedown', (e) => {
    if (state.panel && !el.panel.contains(e.target) && e.target !== state.panel.button) closeFilter(false);
  });
  window.addEventListener('resize', () => closeFilter(false));
  el.clearFilters.addEventListener('click', () => {
    state.filter.columns = {};
    closeFilter(false);
    filtersChanged();
  });
}

/** Names of the libraries, as shown to the user. */
const LIBRARY_NAMES = { user: 'My sessions', global: 'the shared library', other: 'another folder' };
/** Header suffix telling where the current session lives (none for My sessions). */
const LIBRARY_TAGS = { user: '', global: ' (shared library)', other: ' (other folder)' };

/**
 * Work out which library a folder is.
 * @param {string} folder Folder path ('' = My sessions).
 * @returns {'user'|'global'|'other'} The library.
 */
function libraryKind(folder) {
  const norm = (p) => p.replace(/[\\/]+$/, '');
  if (!folder || norm(folder) === norm(state.libraryDirs.user)) return 'user';
  if (state.libraryDirs.global && norm(folder) === norm(state.libraryDirs.global)) return 'global';
  return 'other';
}

/** Show the current session and its configuration in the page header. */
function renderCurrent() {
  const text = currentLabel(state.sessionName, state.configurationName);
  // Say where a session outside the user's library lives: plain Save puts a copy in My sessions.
  el.current.textContent = text ? text + LIBRARY_TAGS[state.sessionKind] : '—';
  el.sessionPath.textContent = state.sessionPath || 'not saved yet';
  el.sessionPath.title = state.sessionPath;
}

/** Fetch the user's library (used to ask before overwriting a session on save). */
async function refreshSessions() {
  state.sessions = await api('/api/sessions');
}

/**
 * Ask before discarding unsaved selection changes.
 * @returns {boolean} True if it is OK to continue.
 */
function confirmDiscard() {
  return !state.dirty || window.confirm('You have unsaved changes to the current selection. Discard them?');
}

/**
 * Check the session name field; complain if it is empty.
 * @returns {string} The trimmed name, or '' if missing.
 */
function requireSessionName() {
  const name = el.sessionName.value.trim();
  if (!name) {
    showStatus('Enter a session name first.', 'error');
    el.sessionName.focus();
  }
  return name;
}

/**
 * Save the current selection under the entered name.
 * @param {string} [folder] Folder to save into ("Save to…"); '' for My sessions.
 */
async function saveSession(folder = '') {
  const name = requireSessionName();
  if (!name) return;
  try {
    // Names are exact (case-sensitive) keys on the server, so compare exactly here too.
    // Overwriting needs no question only when saving the current session back to its own file.
    const existing = folder
      ? (await api(`/api/library?${new URLSearchParams({ folder })}`)).sessions.find((s) => s.name === name)
      : state.sessions.find((s) => s.name === name);
    const ownFile = folder
      ? existing?.path === state.sessionPath
      : name === state.sessionName && state.sessionKind === 'user';
    const kind = libraryKind(folder);
    const where = kind === 'other' ? ` in ${folder}` : ` in ${LIBRARY_NAMES[kind]}`;
    if (existing && !ownFile && !window.confirm(`A session named "${name}" already exists${where}. Overwrite it?`)) {
      return;
    }
    const saved = await sendJson('/api/sessions', 'POST', {
      name,
      configuration_name: el.configName.value.trim(),
      selected_ids: [...state.selected],
      user_values: state.userValues,
      folder,
    });
    state.sessionName = saved.name;
    state.sessionKind = libraryKind(folder);
    state.sessionPath = saved.path;
    state.configurationName = saved.configuration_name;
    el.configName.value = saved.configuration_name;
    setDirty(false);
    renderCurrent();
    await refreshSessions();
    const n = saved.selected_ids.length;
    showStatus(`Saved "${saved.name}" (${n} item${n === 1 ? '' : 's'}) to ${saved.path}.`);
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

/**
 * Make a loaded session the current one.
 * @param {object} session Session from the server.
 * @param {'user'|'global'|'other'} kind Library it came from.
 * @param {string} path Its file.
 */
function applySession(session, kind, path) {
  const { known, unknown } = partitionIds(session.selected_ids, state.items);
  state.selected = new Set(known);
  state.sessionName = session.name;
  state.sessionKind = kind;
  state.sessionPath = path;
  state.configurationName = session.configuration_name;
  state.userValues = session.user_values;
  setDirty(false);
  forgetHistory();
  el.sessionName.value = session.name;
  el.configName.value = session.configuration_name;
  useSuggestedName(); // a loaded session brings its own name
  renderCurrent();
  renderRows();
  const from = kind === 'user' ? '' : ` from ${LIBRARY_NAMES[kind]}`;
  const saveNote = kind === 'user' ? '' : ' Saving stores it in My sessions.';
  // A session saved under a mode's former name belongs to the renamed mode.
  const notice = modeNotice(currentModeName(session.mode, state.modes?.modes || []), state.modes?.active || '');
  const action = notice ? switchModeAction(session, kind, path) : null;
  if (unknown.length) {
    showStatus(`Loaded "${session.name}"${from}, but ${unknown.length} item(s) are not in the database `
      + `and were skipped: ${unknown.join(', ')}.${saveNote}${notice ? ` ${notice}` : ''}`, 'warn', action);
  } else {
    const n = `${known.length} item${known.length === 1 ? '' : 's'}`;
    showStatus(`Loaded "${session.name}"${from} (${n}).${saveNote}${notice ? ` ${notice}` : ''}`,
      notice ? 'warn' : 'ok', action);
  }
}

/**
 * The status button that switches to the mode a session was saved with and loads it again,
 * so items only that mode's database has are selected after all.
 * @param {object} session The loaded session (its `mode` differs from the one in use).
 * @param {'user'|'global'|'other'} kind Library it came from.
 * @param {string} path Its file.
 * @returns {{label: string, run: function}|null} The action, or null if that mode cannot be chosen here.
 */
function switchModeAction(session, kind, path) {
  const modes = state.modes;
  if (!modes?.modes_dir) return null;
  const target = currentModeName(session.mode, modes.modes);
  if (target && !modes.modes.some((m) => m.name === target && !m.error)) return null; // gone or broken
  return {
    label: target ? `Switch to mode "${target}"` : 'Switch to No mode',
    run: async () => {
      if (!await switchMode(target)) return;
      applySession(session, kind, path); // again: against the items of that mode's database
    },
  };
}

// ---- Declared list documents ---------------------------------------------

/** Choose a declared list document (starting in the output folder) and open it. */
function chooseDocument() {
  if (!confirmDiscard()) return;
  const output = state.savedSettings?.output_dir || '';
  openBrowse({
    title: 'Open a declared list document (.docx)',
    files: true,
    ext: '.docx',
    start: (!state.document?.word && state.document?.path) || output,
    shortcuts: output ? [{ name: 'Output folder', path: output }] : [],
    selectLabel: 'Open document',
    onChoose: (path) => openDocument(path),
  });
}

/**
 * Read a document's table back into the selection, typed values and configuration name.
 * The session name recorded in the document is only put in the field: saving asks before
 * overwriting a session of that name, as for any new session.
 * @param {string} path Full path of the .docx file, or the location of a document open in Word.
 * @param {boolean} [word] The document is open in MS Word.
 */
async function openDocument(path, word = false) {
  try {
    const doc = await sendJson('/api/document/open', 'POST', { path, word });
    state.selected = new Set(doc.selected_ids);
    state.userValues = doc.user_values;
    forgetHistory();
    state.sessionName = '';
    state.sessionKind = 'user';
    state.sessionPath = '';
    state.configurationName = doc.configuration_name;
    setDirty(false);
    el.sessionName.value = doc.session_name;
    el.configName.value = doc.configuration_name;
    el.fileName.value = doc.file_name.replace(/\.docx$/i, '');
    state.fileNameEdited = true; // the document's own name, not a suggestion
    el.fileNameReset.disabled = false;
    state.document = {
      path: doc.path, file_name: doc.file_name, word: doc.word, exported: doc.exported, version: doc.version,
    };
    renderDocument();
    renderCurrent();
    renderRows();
    const n = doc.selected_ids.length;
    const notes = [];
    if (doc.unknown_ids.length) {
      notes.push(`${doc.unknown_ids.length} item(s) are no longer in the database and were skipped: `
        + `${doc.unknown_ids.join(', ')}.`);
    }
    if (!doc.version) notes.push('The document is older than DLG 0.7.0: enter the configuration name if needed.');
    notes.push(...doc.warnings);
    const where = doc.word ? ' from Word' : '';
    showStatus([`Opened ${doc.file_name}${where} (${n} item${n === 1 ? '' : 's'}).`, ...notes].join(' '),
      doc.unknown_ids.length || doc.warnings.length ? 'warn' : 'ok');
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

/** Location of the document highlighted in the "Open from Word" dialog ('' if none). */
let wordChosen = '';

/** "Open from Word…": list the documents open in Word and let the user pick one. */
function chooseWordDocument() {
  if (!confirmDiscard()) return;
  el.wordDialog.showModal();
  refreshWordDocuments();
}

/** Ask the server which documents are open in Word and show them. */
async function refreshWordDocuments() {
  wordChosen = '';
  el.wordOpen.disabled = true;
  el.wordError.hidden = true;
  el.wordRows.replaceChildren();
  el.wordEmpty.hidden = false;
  el.wordEmpty.textContent = 'Asking Word…';
  let docs;
  try {
    docs = (await api('/api/word/documents')).documents;
  } catch (err) {
    el.wordEmpty.hidden = true;
    el.wordError.textContent = err.message;
    el.wordError.hidden = false;
    return;
  }
  for (const doc of docs) {
    const tr = document.createElement('tr');
    tr.dataset.location = doc.location;
    tr.tabIndex = 0;
    tr.title = doc.location;
    // Read-only documents can be opened and reviewed; Update in Word then explains why it cannot write.
    tr.append(make('td', doc.name), make('td', doc.location), make('td', doc.read_only ? 'read-only' : '', 'muted'));
    el.wordRows.append(tr);
  }
  el.wordEmpty.hidden = docs.length > 0;
  el.wordEmpty.textContent = 'No documents are open in Word. Open (check out) the document in Word, then Refresh.';
}

/**
 * Highlight a document in the "Open from Word" dialog.
 * @param {string} location Its location.
 */
function chooseWordRow(location) {
  wordChosen = location;
  for (const tr of el.wordRows.children) tr.classList.toggle('chosen', tr.dataset.location === location);
  el.wordOpen.disabled = !location;
}

/** Open the highlighted Word document and close the dialog. */
function openWordChoice() {
  if (!wordChosen) return;
  el.wordDialog.close();
  openDocument(wordChosen, true);
}

/** Last review result from the server (re-rendered when "Only rows with differences" changes). */
let lastReview = null;

/** Review the open document, or choose a document to review. */
function startReview() {
  if (state.document) {
    reviewDocument(state.document.path, state.document.word);
    return;
  }
  const output = state.savedSettings?.output_dir || '';
  openBrowse({
    title: 'Review a declared list document (.docx)',
    files: true,
    ext: '.docx',
    start: output,
    shortcuts: output ? [{ name: 'Output folder', path: output }] : [],
    selectLabel: 'Review',
    onChoose: (path) => reviewDocument(path),
  });
}

/**
 * Compare a document's table with the database and show the result.
 * @param {string} path Full path of the .docx file, or the location of a document open in Word.
 * @param {boolean} [word] The document is open in MS Word.
 */
async function reviewDocument(path, word = false) {
  lastReview = null;
  el.reviewTable.replaceChildren();
  el.reviewWarnings.replaceChildren();
  el.reviewWarnings.hidden = true;
  el.reviewError.hidden = true;
  el.reviewHint.textContent = '';
  el.reviewSummary.textContent = 'Reading…';
  el.reviewDialog.showModal();
  try {
    lastReview = await sendJson('/api/review', 'POST', { path, word });
    renderReview();
  } catch (err) {
    el.reviewSummary.textContent = '';
    el.reviewError.textContent = err.message;
    el.reviewError.hidden = false;
  }
}

/** Draw the last review: summary, the rows (all or only problems), hint and warnings. */
function renderReview() {
  const review = lastReview;
  if (!review) return;
  el.reviewSummary.textContent = `${review.file_name} · ${reviewSummary(review.counts)}`;
  el.reviewSummary.title = review.path;
  const thead = document.createElement('thead');
  const head = document.createElement('tr');
  for (const text of ['Row', 'ID', 'Status', ...review.columns.map((c) => c.header)]) head.append(make('th', text));
  thead.append(head);
  const tbody = document.createElement('tbody');
  const STATUS = { ok: 'OK', different: 'Different', unknown: 'Not in the database' };
  for (const row of reviewRowsShown(review.rows, el.reviewOnly.checked)) {
    const tr = document.createElement('tr');
    if (row.status === 'unknown') tr.classList.add('review-unknown');
    tr.append(make('td', String(row.number)), make('td', row.id));
    tr.append(make('td', STATUS[row.status] + (row.duplicate ? ' · repeated ID' : ''), `review-status-${row.status}`));
    for (const column of review.columns) {
      const td = document.createElement('td');
      const value = row.values[column.key] ?? '';
      if (column.key in row.database) {
        // Document value struck through, then the database value: what an update would write.
        td.classList.add('review-diff');
        td.title = 'Document → database';
        td.append(make('del', value || '(empty)'), ' → ', make('ins', row.database[column.key] || '(empty)'));
      } else {
        td.textContent = value;
      }
      tr.append(td);
    }
    tbody.append(tr);
  }
  if (!tbody.children.length) {
    const td = make('td', review.rows.length ? 'No rows with differences.' : 'The table has no item rows.', 'review-empty');
    td.colSpan = 3 + review.columns.length;
    const tr = document.createElement('tr');
    tr.append(td);
    tbody.append(tr);
  }
  el.reviewTable.replaceChildren(thead, tbody);
  const problems = review.counts.different + review.counts.unknown;
  const skipped = review.skipped.length ? ` Not compared: ${review.skipped.join(', ')} (typed or blank columns).` : '';
  let fix = '';
  if (problems && state.document?.path === review.path) {
    const action = state.document.word ? 'Update in Word' : `Update ${review.file_name}`;
    fix = `${action} rewrites the table from the database (typed values are kept; `
      + 'IDs not in the database are left out).';
  } else if (problems) {
    fix = 'To fix the document: Open document…, then Update.';
  } else if (!review.rows.length) {
    fix = 'The table has no item rows.';
  } else {
    fix = 'The document matches the database.';
  }
  el.reviewHint.textContent = fix + skipped;
  for (const warning of review.warnings) el.reviewWarnings.append(make('li', warning));
  el.reviewWarnings.hidden = review.warnings.length === 0;
}

/** Stop working on the open document; the selection and values stay. */
function closeDocument() {
  const name = state.document?.file_name;
  state.document = null;
  renderDocument();
  if (name) showStatus(`Closed ${name}. The selection stays; Export makes a new document from the template.`);
}

/** Show which document is being worked on (the "Document" row of the Session panel). */
function renderDocument() {
  const doc = state.document;
  el.docRow.hidden = !doc;
  el.exportNewBtn.hidden = !doc;
  el.slDoc.textContent = doc ? `${doc.file_name}${doc.word ? ' (in Word)' : ''}` : '—';
  el.slDoc.title = doc ? doc.path : '';
  if (!doc) {
    el.exportBtn.textContent = 'Export Word document';
    el.exportBtn.title = '';
    return;
  }
  if (doc.word) {
    el.exportBtn.textContent = 'Update in Word';
    el.exportBtn.title = `Put the new table into ${doc.file_name} in Word; the rest stays. The document is `
      + "not saved: review it, save it and check it in. Word's Undo reverts the change.";
  } else {
    el.exportBtn.textContent = `Update ${doc.file_name}`;
    el.exportBtn.title = `Write the new table into ${doc.file_name}; the rest of the document stays. `
      + 'A backup is made first.';
  }
  el.docName.textContent = `Editing: ${doc.file_name}${doc.word ? ' (in Word)' : ''}`;
  const exported = doc.exported ? `Exported ${doc.exported}${doc.version ? ` by DLG ${doc.version}` : ''}` : '';
  el.docName.title = [doc.path, exported].filter(Boolean).join('\n');
}

/** "Save to…": choose a folder (the libraries are offered as shortcuts), then save there. */
function saveSessionTo() {
  if (!requireSessionName()) return;
  const shortcuts = [{ name: 'My sessions', path: state.libraryDirs.user }];
  if (state.libraryDirs.global) shortcuts.unshift({ name: 'Shared library', path: state.libraryDirs.global });
  openBrowse({
    title: 'Save the session to folder',
    files: false,
    start: state.libraryDirs.global || state.libraryDirs.user,
    shortcuts,
    selectLabel: 'Save here',
    onChoose: (folder) => saveSession(folder),
  });
}

// ---- Word table check dialog ---------------------------------------------

/** Open the Word table check: fetch the layout fresh (the sheet may have been edited) and draw it. */
async function openLayoutCheck() {
  el.layoutTable.replaceChildren();
  el.layoutWarnings.replaceChildren();
  el.layoutWarnings.hidden = true;
  el.layoutError.hidden = true;
  el.layoutSource.textContent = 'Loading…';
  el.layoutScale.textContent = '';
  el.layoutDialog.showModal();
  try {
    renderLayoutCheck(await api('/api/layout'));
  } catch (err) {
    el.layoutSource.textContent = '';
    el.layoutError.textContent = err.message;
    el.layoutError.hidden = false;
  }
}

/**
 * Draw the Word header grid (with merges and proportional widths), the mapping row and the warnings.
 * @param {{source:string,header_rows:number,columns:Array,cells:Array,widths:number[],warnings:string[]}} layout
 */
function renderLayoutCheck(layout) {
  el.layoutSource.textContent = layout.source
    ? `From ${layout.source} · ${layout.columns.length} columns · ${layout.header_rows} header row(s)`
    : `Automatic table · ${layout.columns.length} columns (widths follow the content of the selected items)`;
  el.layoutScale.textContent = layoutScaleText(layout);
  fillLayoutTable(el.layoutTable, layout);
  showLayoutWarnings(el.layoutWarnings, layout.warnings);
}

/**
 * List layout warnings.
 * @param {HTMLUListElement} list The list element (hidden when there are none).
 * @param {string[]} warnings The warnings.
 */
function showLayoutWarnings(list, warnings) {
  list.replaceChildren(...warnings.map((w) => make('li', w)));
  list.hidden = warnings.length === 0;
}

/**
 * Draw a Word table layout into a table element: header with merges and proportional widths,
 * then a row with each column's source and share of the width.
 * @param {HTMLTableElement} table The element.
 * @param {{header_rows:number,columns:Array,cells:Array,widths:number[]}} layout As from /api/layout.
 */
function fillLayoutTable(table, layout) {
  const colgroup = document.createElement('colgroup');
  for (const w of layout.widths) {
    const col = document.createElement('col');
    col.style.width = `${(w * 100).toFixed(2)}%`;
    colgroup.append(col);
  }
  const thead = document.createElement('thead');
  for (const cells of headerRows(layout.header_rows, layout.cells)) {
    const tr = document.createElement('tr');
    for (const cell of cells) {
      const th = document.createElement('th');
      if (cell.rotation) {
        // A span carries the rotation: writing-mode on a table cell itself is unevenly supported.
        const text = make('span', cell.text, `rotated rotated-${cell.rotation}`);
        text.title = cell.rotation === 'down' ? 'Rotated: reads top to bottom' : 'Rotated: reads bottom to top';
        th.append(text);
      } else {
        th.textContent = cell.text;
      }
      // Same alignment as in Excel; CSS positions a rotated span the way Excel places rotated text.
      th.style.textAlign = cell.align || 'left';
      th.style.verticalAlign = cell.valign === 'center' ? 'middle' : (cell.valign || 'middle');
      if (cell.row_span > 1) th.rowSpan = cell.row_span;
      if (cell.col_span > 1) th.colSpan = cell.col_span;
      if (cell.index !== undefined) th.dataset.index = String(cell.index); // the layout editor's header grid
      tr.append(th);
    }
    thead.append(tr);
  }
  const mapping = document.createElement('tr');
  for (const [i, column] of layout.columns.entries()) {
    const td = document.createElement('td');
    td.textContent = column.user_input ? `${column.label} *` : column.label;
    // Share of the table width: the Excel widths only count relative to each other.
    td.append(make('span', `${widthPercent(layout.widths[i])} of width`, 'layout-width'));
    if (column.user_input) td.classList.add('layout-input');
    if (column.blank) td.classList.add('layout-blank');
    mapping.append(td);
  }
  const tbody = document.createElement('tbody');
  tbody.append(mapping);
  table.replaceChildren(colgroup, thead, tbody);
}

// ---- Session library dialog ----------------------------------------------

/** State of the session library dialog. */
const library = {
  kind: 'user', // shown library: 'user' | 'global' | 'other'
  otherFolder: '', // folder picked for "Other folder" (not saved)
  entries: [], // sessions in the shown folder
  chosen: '', // path of the highlighted session
  sort: { key: 'modified', dir: 'desc' },
};

/** Open the session library at the last shown library. */
function openLibrary() {
  el.library.showModal();
  el.librarySearch.focus();
  refreshLibrary();
}

/**
 * Folder of a library ('' for My sessions: the server uses its sessions_dir).
 * @param {'user'|'global'|'other'} kind Library.
 * @returns {string} Folder to list, or '' for the user's library.
 */
function libraryFolder(kind) {
  if (kind === 'global') return state.libraryDirs.global;
  if (kind === 'other') return library.otherFolder;
  return '';
}

/** Fetch and show the sessions of the selected library. */
async function refreshLibrary() {
  for (const tab of el.library.querySelectorAll('[role="tab"]')) {
    tab.setAttribute('aria-selected', String(tab.dataset.lib === library.kind));
  }
  el.libraryChange.textContent = library.kind === 'other' ? 'Choose folder…' : 'Change folder…';
  el.libraryChange.title = library.kind === 'other'
    ? 'Look at the sessions in any folder (not saved as a setting)'
    : 'Change this library\'s folder (saved in the settings)';
  el.libraryError.hidden = true;
  el.librarySkipped.hidden = true;
  library.entries = [];
  const folder = libraryFolder(library.kind);
  if (library.kind !== 'user' && !folder) {
    el.libraryFolder.textContent = library.kind === 'global'
      ? 'No shared library folder is set. Choose one with Change folder… (e.g. a folder on a network drive).'
      : 'Choose a folder to see its sessions.';
    renderLibrary();
    return;
  }
  el.libraryFolder.textContent = folder || state.libraryDirs.user;
  try {
    const data = await api(`/api/library?${new URLSearchParams({ folder })}`);
    el.libraryFolder.textContent = data.folder;
    library.entries = data.sessions;
    if (data.skipped.length) {
      el.librarySkipped.textContent = `${data.skipped.length} file(s) are not readable sessions and are not listed: `
        + data.skipped.map((s) => s.file).join(', ');
      el.librarySkipped.title = data.skipped.map((s) => s.error).join('\n');
      el.librarySkipped.hidden = false;
    }
  } catch (err) {
    el.libraryError.textContent = err.message;
    el.libraryError.hidden = false;
  }
  renderLibrary();
}

/** Rebuild the library table from the entries, search text and sort order. */
function renderLibrary() {
  const shown = sortSessions(filterSessions(library.entries, el.librarySearch.value), library.sort.key, library.sort.dir);
  if (!shown.some((s) => s.path === library.chosen)) library.chosen = '';
  for (const th of el.library.querySelectorAll('thead th')) {
    const key = th.querySelector('button').dataset.sort;
    th.setAttribute('aria-sort', key !== library.sort.key ? 'none' : library.sort.dir === 'asc' ? 'ascending' : 'descending');
  }
  const frag = document.createDocumentFragment();
  for (const s of shown) {
    const tr = document.createElement('tr');
    tr.dataset.path = s.path;
    tr.tabIndex = 0;
    tr.title = sessionLabel(s);
    tr.classList.toggle('chosen', s.path === library.chosen);
    const cells = [s.name, s.configuration_name, String(s.count), formatDateTime(s.modified), s.file];
    cells.forEach((text, i) => {
      const td = document.createElement('td');
      td.textContent = text;
      if (i === 2) td.className = 'num';
      tr.append(td);
    });
    frag.append(tr);
  }
  el.libraryRows.replaceChildren(frag);
  const total = library.entries.length;
  el.libraryCount.textContent = shown.length === total ? `${total} session(s)` : `showing ${shown.length} of ${total}`;
  el.libraryEmpty.hidden = shown.length > 0;
  el.libraryEmpty.textContent = total ? 'No sessions match the search.' : 'No sessions in this folder.';
  updateLibraryChoice();
}

/** Enable Load/Delete for the highlighted session. */
function updateLibraryChoice() {
  const entry = library.entries.find((s) => s.path === library.chosen);
  el.libraryChoice.textContent = entry ? entry.path : '';
  el.libraryLoad.disabled = !entry;
  el.libraryDelete.disabled = !entry;
}

/**
 * Highlight a session in the library table.
 * @param {string} path Its file.
 */
function chooseLibraryEntry(path) {
  library.chosen = path;
  for (const tr of el.libraryRows.children) tr.classList.toggle('chosen', tr.dataset.path === path);
  updateLibraryChoice();
}

/** Load the highlighted session and close the library. */
async function loadFromLibrary() {
  const path = library.chosen;
  if (!path || !confirmDiscard()) return;
  try {
    const session = await api(`/api/library/session?${new URLSearchParams({ path })}`);
    el.library.close();
    applySession(session, library.kind, path);
  } catch (err) {
    el.libraryError.textContent = err.message;
    el.libraryError.hidden = false;
  }
}

/** Delete the highlighted session file after confirmation. */
async function deleteFromLibrary() {
  const entry = library.entries.find((s) => s.path === library.chosen);
  if (!entry) return;
  const shared = library.kind === 'global' ? '\n\nThis is the shared library: the session is removed for everyone.' : '';
  if (!window.confirm(`Delete session "${entry.name}" (${entry.file})? This cannot be undone.${shared}`)) return;
  try {
    await api(`/api/library/session?${new URLSearchParams({ path: entry.path })}`, { method: 'DELETE' });
    const wasCurrent = state.sessionPath === entry.path
      || (library.kind === 'user' && state.sessionKind === 'user' && state.sessionName === entry.name);
    if (wasCurrent) {
      state.sessionName = '';
      state.sessionPath = '';
      state.configurationName = '';
      renderCurrent();
    }
    showStatus(`Deleted "${entry.name}".`);
    await refreshLibrary();
    await refreshSessions();
  } catch (err) {
    el.libraryError.textContent = err.message;
    el.libraryError.hidden = false;
  }
}

/** Pick another folder for the shown library (saved in the settings for My sessions / shared library). */
function changeLibraryFolder() {
  const kind = library.kind;
  const field = kind === 'user' ? 'sessions_dir' : 'global_sessions_dir';
  if (kind !== 'other' && state.modes?.overrides.includes(field)) {
    el.libraryError.textContent = `Mode "${state.modes.active}" sets this folder; change it in the Mode tab (Edit mode…).`;
    el.libraryError.hidden = false;
    return;
  }
  openBrowse({
    title: kind === 'user' ? 'Choose the folder for My sessions'
      : kind === 'global' ? 'Choose the shared library folder' : 'Choose a folder with session files',
    files: false,
    start: libraryFolder(kind) || state.libraryDirs.user,
    onChoose: async (folder) => {
      if (kind === 'other') {
        library.otherFolder = folder;
      } else {
        try {
          const cfg = await sendJson('/api/settings', 'PUT',
            kind === 'user' ? { sessions_dir: folder } : { global_sessions_dir: folder });
          state.savedSettings = cfg;
          el.sessionsDir.value = cfg.sessions_dir;
          el.globalSessionsDir.value = cfg.global_sessions_dir;
          await loadModes(); // the library folders in use
          if (kind === 'user') await refreshSessions();
          showStatus(`${kind === 'user' ? 'My sessions' : 'Shared library'} folder set to ${folder}.`);
        } catch (err) {
          el.libraryError.textContent = err.message;
          el.libraryError.hidden = false;
          return;
        }
      }
      refreshLibrary();
    },
  });
}

/** Wire up the session library dialog. */
function bindLibraryEvents() {
  el.libraryBtn.addEventListener('click', openLibrary);
  el.docOpenBtn.addEventListener('click', chooseDocument);
  el.docCloseBtn.addEventListener('click', closeDocument);
  el.wordOpenBtn.addEventListener('click', chooseWordDocument);
  el.wordRefresh.addEventListener('click', refreshWordDocuments);
  el.wordCancel.addEventListener('click', () => el.wordDialog.close());
  el.wordOpen.addEventListener('click', openWordChoice);
  el.wordRows.addEventListener('click', (e) => {
    const tr = e.target.closest('tr');
    if (tr) chooseWordRow(tr.dataset.location);
  });
  el.wordRows.addEventListener('dblclick', (e) => {
    const tr = e.target.closest('tr');
    if (!tr) return;
    chooseWordRow(tr.dataset.location);
    openWordChoice();
  });
  el.wordRows.addEventListener('keydown', (e) => {
    const tr = e.target.closest('tr');
    if (!tr || (e.key !== 'Enter' && e.key !== ' ')) return;
    e.preventDefault();
    chooseWordRow(tr.dataset.location);
    if (e.key === 'Enter') openWordChoice();
  });
  el.reviewBtn.addEventListener('click', startReview);
  el.reviewOnly.addEventListener('change', renderReview);
  el.reviewClose.addEventListener('click', () => el.reviewDialog.close());
  el.libraryClose.addEventListener('click', () => el.library.close());
  el.libraryLoad.addEventListener('click', loadFromLibrary);
  el.libraryDelete.addEventListener('click', deleteFromLibrary);
  el.libraryChange.addEventListener('click', changeLibraryFolder);
  el.librarySearch.addEventListener('input', renderLibrary);
  for (const tab of el.library.querySelectorAll('[role="tab"]')) {
    tab.addEventListener('click', () => {
      library.kind = tab.dataset.lib;
      library.chosen = '';
      refreshLibrary();
      // "Other folder" without a folder yet: go straight to choosing one.
      if (library.kind === 'other' && !library.otherFolder) changeLibraryFolder();
    });
  }
  el.library.querySelector('thead').addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-sort]');
    if (!btn) return;
    const key = btn.dataset.sort;
    // Same column flips the direction; a new column starts ascending (dates/counts: newest/largest first).
    if (library.sort.key === key) library.sort.dir = library.sort.dir === 'asc' ? 'desc' : 'asc';
    else library.sort = { key, dir: key === 'modified' || key === 'count' ? 'desc' : 'asc' };
    renderLibrary();
  });
  el.libraryRows.addEventListener('click', (e) => {
    const tr = e.target.closest('tr');
    if (tr) chooseLibraryEntry(tr.dataset.path);
  });
  el.libraryRows.addEventListener('dblclick', (e) => {
    const tr = e.target.closest('tr');
    if (!tr) return;
    chooseLibraryEntry(tr.dataset.path);
    loadFromLibrary();
  });
  el.libraryRows.addEventListener('keydown', (e) => {
    const tr = e.target.closest('tr');
    if (!tr) return;
    if (e.key === 'Enter') {
      chooseLibraryEntry(tr.dataset.path);
      loadFromLibrary();
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      const next = e.key === 'ArrowDown' ? tr.nextElementSibling : tr.previousElementSibling;
      if (next) { next.focus(); chooseLibraryEntry(next.dataset.path); }
      e.preventDefault();
    }
  });
  el.libraryRows.addEventListener('focusin', (e) => {
    const tr = e.target.closest('tr');
    if (tr) chooseLibraryEntry(tr.dataset.path);
  });
}

/** Propose a file name from the configuration/session name unless the user typed one. */
function suggestName() {
  if (!state.fileNameEdited) el.fileName.value = suggestFileName(el.configName.value, el.sessionName.value);
  el.fileNameReset.disabled = !state.fileNameEdited;
}

/** Go back to following the configuration/session name (Reset name, session load, emptied field). */
function useSuggestedName() {
  state.fileNameEdited = false;
  suggestName();
}

/**
 * Write the Word document for the selection. Without an open document: from the template
 * to the output folder. With one: back into it (in place, after a backup), or with
 * `asNew` into the output folder under the file name. Asks before replacing a file there.
 * @param {boolean} [asNew] Save an open document's update as a new file.
 */
async function exportDocument(asNew = false) {
  el.exportBtn.disabled = true;
  el.exportNewBtn.disabled = true;
  if (!el.fileName.value.trim()) useSuggestedName(); // e.g. Enter pressed in an emptied field
  const doc = state.document;
  const inPlace = Boolean(doc) && !asNew;
  const body = {
    selected_ids: [...state.selected],
    user_values: state.userValues,
    file_name: el.fileName.value.trim(),
    configuration_name: el.configName.value.trim(),
    session_name: el.sessionName.value.trim(),
    overwrite: false,
    document_path: doc ? doc.path : '',
    document_in_word: Boolean(doc?.word),
    in_place: inPlace,
  };
  try {
    let result;
    try {
      result = await sendJson('/api/export', 'POST', body);
    } catch (err) {
      if (err.status !== 409) throw err;
      if (!window.confirm(`${err.message}\n\nReplace it?`)) {
        showStatus('Export cancelled; the existing file was kept.', 'warn');
        return;
      }
      result = await sendJson('/api/export', 'POST', { ...body, overwrite: true });
    }
    const notes = [emptyInputsText(result.empty_inputs, result.empty_input_text),
      layoutWarningText(result.warnings), result.database_warning, ...result.notes].filter(Boolean);
    showDatabaseAge(result.database_warning);
    const items = `${result.count} item${result.count === 1 ? '' : 's'}`;
    let done;
    if (result.in_word) {
      done = `Updated ${result.file_name} in Word (${items}) – review, save and check it in.`;
    } else if (inPlace) {
      done = `Updated ${result.path} (${items}).${result.backup ? ` Backup of the previous version: ${result.backup}.` : ''}`;
    } else {
      done = `Saved ${items} to ${result.path}.`;
    }
    showStatus([done, ...notes].join(' '), notes.length ? 'warn' : 'ok');
    if (result.in_word) {
      // Word already shows the document, and its location may be a URL: nothing to open here.
      el.openDoc.hidden = true;
      el.openFolder.hidden = true;
      return;
    }
    state.exportedFile = result.file_name;
    state.exportedPath = result.path;
    el.openDoc.title = `Open ${result.file_name} in Word`;
    el.openFolder.title = `Show ${result.file_name} in its folder`;
    el.openDoc.hidden = false;
    el.openFolder.hidden = false;
  } catch (err) {
    showStatus(err.message, 'error');
  } finally {
    updateSummary();
  }
}

/**
 * Open the last exported document, or show it in its folder.
 * @param {boolean} folder True for the folder.
 */
async function openExported(folder) {
  if (!state.exportedFile) return;
  try {
    await sendJson('/api/open', 'POST', { path: state.exportedPath, folder });
    showStatus(folder ? `Opened the folder of ${state.exportedFile}.` : `Opening ${state.exportedFile}…`);
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

/**
 * Put settings into the panel and remember which database they describe.
 * @param {object} cfg Settings from the server (see SettingsResponse).
 */
function showSettings(cfg) {
  el.itemsFile.value = cfg.items_file;
  el.idColumn.value = cfg.id_column;
  el.templateFile.value = cfg.template_file;
  el.layoutFile.value = cfg.table_layout_file;
  el.layoutSheet.value = cfg.table_layout_sheet;
  el.fontSize.value = cfg.table_font_size ? String(cfg.table_font_size) : '';
  el.markEmpty.checked = cfg.mark_empty_inputs;
  el.emptyText.value = cfg.empty_input_text;
  el.dbAgeDays.value = cfg.max_database_age_days ? String(cfg.max_database_age_days) : '';
  el.outputDir.value = cfg.output_dir;
  el.modesDir.value = cfg.modes_dir;
  el.sessionsDir.value = cfg.sessions_dir;
  el.globalSessionsDir.value = cfg.global_sessions_dir;
  // The folders in use come from GET /api/modes (a mode may set them); these are only a first guess.
  if (!state.modes) state.libraryDirs = { user: cfg.sessions_dir, global: cfg.global_sessions_dir };
  state.savedSettings = cfg;
  // Everything that changes the columns: a change reloads the items.
  // The age limit is included so a changed limit reloads the items and updates the age banner.
  state.savedDatabase = [cfg.items_file, cfg.id_column, cfg.table_layout_file, cfg.table_layout_sheet,
    cfg.max_database_age_days].join('\n');
  refreshIdColumnChoices(cfg.id_column);
}

/** The ID column chosen in Settings: from the pick list when shown, else the text field. */
const idColumnValue = () => (el.idColumnPick.hidden ? el.idColumn.value : el.idColumnPick.value).trim();

/** Counter so only the answer to the latest headers request is shown. */
let headersTicket = 0;

/**
 * Offer the headers of the database in the Item database field as ID column choices.
 * The field may not be saved yet, so the list follows what the user is choosing.
 * If the headers cannot be read, the free text field stays, with a hint.
 * @param {string} [current] ID column to keep selected (default: the one chosen now).
 */
async function refreshIdColumnChoices(current = idColumnValue()) {
  const ticket = ++headersTicket;
  const itemsFile = el.itemsFile.value.trim();
  let headers = [];
  let modified = '';
  let problem = '';
  if (itemsFile) {
    const q = new URLSearchParams({
      items_file: itemsFile, layout_file: el.layoutFile.value.trim(), layout_sheet: el.layoutSheet.value.trim(),
    });
    try {
      ({ headers, modified } = await api(`/api/headers?${q}`));
    } catch (err) {
      problem = err.message;
    }
  }
  if (ticket !== headersTicket) return; // the fields changed again meanwhile
  el.itemsDate.textContent = modified ? `last updated ${modified}` : '';
  const usePick = headers.length > 0;
  el.idColumn.value = current;
  el.idColumn.hidden = usePick;
  el.idColumnPick.hidden = !usePick;
  el.idColumnHint.title = '';
  if (!usePick) {
    el.idColumnHint.textContent = problem ? 'Cannot read the headers of the database: type the name.' : '';
    el.idColumnHint.title = problem;
    return;
  }
  const { options, selected, missing } = idColumnChoices(current, headers);
  el.idColumnPick.replaceChildren(...options.map(({ value, label }) => {
    const option = make('option', label);
    option.value = value;
    return option;
  }));
  el.idColumnPick.value = selected;
  el.idColumnHint.textContent = missing ? `'${current}' is not a column of this database: pick the ID column.` : '';
}

/** Settings field and label for each Open button (by its data-setting). */
const OPEN_SETTINGS = {
  items_file: ['itemsFile', 'item database'],
  template_file: ['templateFile', 'Word template'],
  table_layout_file: ['layoutFile', 'table layout'],
  output_dir: ['outputDir', 'output folder'],
};

/**
 * Open a saved settings file or folder in its program (Excel, Word, Explorer).
 * The server only opens saved paths, so an edited field must be saved first.
 * @param {string} setting Key of {@link OPEN_SETTINGS}.
 */
async function openSetting(setting) {
  const [field, label] = OPEN_SETTINGS[setting];
  const saved = state.savedSettings?.[setting] ?? '';
  if (el[field].value.trim() !== saved) {
    showStatus(`The ${label} field has changed: Save settings first, then Open.`, 'warn');
    return;
  }
  try {
    await sendJson('/api/open-setting', 'POST', { setting });
    const what = setting === 'table_layout_file' && !saved ? 'item database (it holds the layout sheet)' : label;
    showStatus(`Opening the ${what}… After saving changes there, Check Word table or export again.`);
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

/** Fill the settings panel from the server. */
async function loadSettings() {
  try {
    const cfg = await api('/api/settings');
    showSettings(cfg);
    el.configFile.textContent = cfg.config_file ? `Saved in ${cfg.config_file}` : '';
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

/**
 * Save the settings; reload the items if the database changed.
 * @returns {Promise<boolean>} True if the settings were saved (even if the items then failed to load).
 */
async function saveSettings() {
  // A number field reports '' both when empty and when its text is not a number ("8,5"
  // in some locales); `badInput` tells them apart, so a typo is not saved as "template font".
  if (el.fontSize.validity.badInput) {
    showStatus('Table font size: enter a number such as 8 or 8.5 (empty = template font).', 'error');
    el.fontSize.focus();
    return false;
  }
  const ageDays = el.dbAgeDays.value === '' ? 0 : Number(el.dbAgeDays.value);
  if (el.dbAgeDays.validity.badInput || !Number.isInteger(ageDays) || ageDays < 0) {
    showStatus('Database age warning: enter a whole number of days (empty or 0 = off).', 'error');
    el.dbAgeDays.focus();
    return false;
  }
  // Settings (general) and the Mode tab's own setup share one save: both are the personal config.toml.
  el.settingsSave.disabled = true;
  el.setupSave.disabled = true;
  try {
    const before = state.savedDatabase;
    const cfg = await sendJson('/api/settings', 'PUT', {
      items_file: el.itemsFile.value.trim(),
      id_column: idColumnValue(),
      template_file: el.templateFile.value.trim(),
      table_layout_file: el.layoutFile.value.trim(),
      table_layout_sheet: el.layoutSheet.value.trim(),
      table_font_size: el.fontSize.value === '' ? 0 : Number(el.fontSize.value),
      mark_empty_inputs: el.markEmpty.checked,
      // An emptied field falls back to the default instead of failing the whole save.
      empty_input_text: el.emptyText.value.trim() || 'TBD',
      max_database_age_days: ageDays,
      output_dir: el.outputDir.value.trim(),
      modes_dir: el.modesDir.value.trim(),
      sessions_dir: el.sessionsDir.value.trim(),
      global_sessions_dir: el.globalSessionsDir.value.trim(),
    });
    showSettings(cfg);
    await loadModes(); // the modes folder may have changed, and with it the library folders in use
    await refreshSessions(); // My sessions may be another folder now
    if (state.savedDatabase === before && state.items.length) {
      showStatus('Settings saved.');
      return true;
    }
    try {
      const dropped = await loadItems();
      if (dropped.length) {
        showStatus(`Settings saved. ${dropped.length} selected item(s) are not in the new database `
          + `and were deselected: ${dropped.join(', ')}`, 'warn');
      } else {
        const warning = layoutWarningText(state.layoutWarnings);
        showStatus(`Settings saved. Loaded ${state.items.length} items.${warning ? ` ${warning}` : ''}`,
          warning ? 'warn' : 'ok');
      }
    } catch (err) {
      state.items = [];
      state.columns = [];
      state.itemsInfo = null;
      renderInUse();
      el.source.textContent = `Database: ${cfg.items_file.split(/[\\/]/).pop()} (not loaded)`;
      renderHeader();
      renderRows();
      showStatus(`Settings saved, but the items cannot be loaded: ${err.message}`, 'error');
    }
    return true;
  } catch (err) {
    showStatus(err.message, 'error');
    return false;
  } finally {
    el.settingsSave.disabled = false;
    el.setupSave.disabled = false;
  }
}

// ---- Modes ---------------------------------------------------------------

/** Fields of a mode file, in editor order: [key, label, kind]; kind is 'text', 'folder' or a file extension. */
const MODE_FIELDS = [
  ['description', 'Description', 'text'],
  ['items_file', 'Item database', '.xlsx'],
  ['id_column', 'ID column', 'text'],
  ['template_file', 'Word template', '.docx'],
  ['table_layout_file', 'Table layout', '.xlsx'],
  ['table_layout_sheet', 'Layout sheet', 'text'],
  ['sessions_dir', 'My sessions', 'folder'],
  ['global_sessions_dir', 'Shared library', 'folder'],
  ['table_font_size', 'Table font size', 'number'],
  ['mark_empty_inputs', 'Empty input cells', 'bool'],
  ['empty_input_text', 'Text for empty cells', 'text'],
];

/** Fetch the modes state and show it (header picker, Settings note, library folders). */
async function loadModes() {
  try {
    state.modes = await api('/api/modes');
  } catch {
    state.modes = null; // e.g. a request from another computer: modes are local-only, like the settings
  }
  renderModes();
}

/** Show the modes state: the header picker, the Settings note and the session library folders. */
function renderModes() {
  const modes = state.modes;
  el.modeBox.hidden = !modes || !modes.modes_dir;
  el.modeNone.hidden = !el.modeBox.hidden;
  el.modeNewBtn.hidden = el.modeBox.hidden;
  el.modeEditBtn.hidden = !modes?.active;
  el.slMode.textContent = modes?.active || 'No mode';
  el.slMode.classList.toggle('invalid', Boolean(modes?.warning));
  el.slMode.title = modes?.warning || '';
  if (!modes) return;
  state.libraryDirs = { user: modes.sessions_dir, global: modes.global_sessions_dir };
  // A mode can set the library folders; the fields keep the user's own value (used with No mode).
  const setBy = (key, folder) => (modes.overrides.includes(key) ? `Mode "${modes.active}" uses ${folder || 'none'}` : '');
  el.sessionsDirNote.textContent = setBy('sessions_dir', modes.sessions_dir);
  el.globalSessionsDirNote.textContent = setBy('global_sessions_dir', modes.global_sessions_dir);
  const options = [new Option('No mode', '')];
  for (const mode of modes.modes) {
    const option = new Option(mode.error ? `${mode.name} (cannot be used)` : mode.name, mode.name);
    option.title = mode.error || mode.description;
    option.disabled = Boolean(mode.error) && mode.name !== modes.selected;
    options.push(option);
  }
  if (modes.selected && !modes.modes.some((m) => m.name === modes.selected)) {
    options.push(new Option(`${modes.selected} (missing)`, modes.selected)); // selected, but its file is gone
  }
  el.modeSelect.replaceChildren(...options);
  el.modeSelect.value = modes.selected;
  const active = modes.modes.find((m) => m.name === modes.active);
  el.modeSelect.title = modes.warning || active?.description || 'The shared setup in use: database, template, layout, input options';
  el.modeSelect.classList.toggle('invalid', Boolean(modes.warning));
  if (modes.active) {
    const labels = MODE_FIELDS.filter(([key]) => modes.overrides.includes(key)).map(([, label]) => label.toLowerCase());
    el.modeNote.textContent = `Mode "${modes.active}" is in use${labels.length ? ` and sets: ${labels.join(', ')}` : ''}. `
      + 'The values below are your own: they apply where the mode leaves a field empty, and with No mode.';
  } else {
    el.modeNote.textContent = modes.warning;
  }
  el.modeNote.hidden = !el.modeNote.textContent;
  renderInUse();
}

/** Last part of a path (either separator), for short display. */
const baseName = (path) => path.split(/[\\/]/).pop();

/** Fill the Mode tab's summary: what builds the document now, and where each value comes from. */
function renderInUse() {
  const now = state.modes?.in_use;
  el.inUse.hidden = !now;
  if (!now) return;
  const sets = (...keys) => keys.some((k) => state.modes.overrides.includes(k));
  const info = state.itemsInfo;
  const date = info?.modified ? ` (last updated ${info.modified})` : '';
  const rows = [
    ['Item database', baseName(now.items_file) + date, now.items_file, sets('items_file')],
    ['ID column', now.id_column, '', sets('id_column')],
    ['Word template', baseName(now.template_file), now.template_file, sets('template_file')],
    ['Word table', info ? (info.layout || 'automatic: one header row with all columns') : '— (items not loaded)', '',
      sets('table_layout_file', 'table_layout_sheet')],
    ['Table font size', now.table_font_size ? `${now.table_font_size} pt` : "the template's", '', sets('table_font_size')],
    ['Empty input cells', now.mark_empty_inputs ? `write "${now.empty_input_text}"` : 'left empty', '',
      sets('mark_empty_inputs', 'empty_input_text')],
    ['Input columns', info ? (info.inputs.join(', ') || 'none') : '—', '',
      Object.keys(state.inputOptions).length > 0],
  ];
  const mode = state.modes.active;
  el.inUseRows.replaceChildren(...rows.map(([label, value, title, fromMode]) => {
    const tr = make('tr');
    const th = make('th', label);
    th.scope = 'row';
    const td = make('td', value);
    if (title) td.title = title;
    const tag = make('td', fromMode ? `mode "${mode}"` : 'your own', fromMode ? 'in-use-mode' : 'muted');
    if (label === 'Input columns') tag.textContent = fromMode ? `options from mode "${mode}"` : '';
    tr.append(th, td, tag);
    return tr;
  }));
}

/**
 * Switch to another mode (or No mode); reload the items and sessions it brings.
 * @param {string} [name] The mode; default: the one chosen in the Mode tab's picker.
 * @returns {Promise<boolean>} True if the server accepted the switch.
 */
async function switchMode(name = el.modeSelect.value) {
  try {
    state.modes = await sendJson('/api/modes/active', 'PUT', { name });
  } catch (err) {
    renderModes(); // back to the mode still in use
    showStatus(err.message, 'error');
    return false;
  }
  renderModes();
  await reloadForMode(name ? `Mode "${name}"` : 'No mode');
  return true;
}

/**
 * Reload items and sessions after the mode (or the active mode's file) changed.
 * @param {string} what Start of the status message, e.g. 'Mode "Rig"'.
 */
async function reloadForMode(what) {
  try {
    const dropped = await loadItems();
    await refreshSessions();
    const n = `${state.items.length} item${state.items.length === 1 ? '' : 's'}`;
    if (dropped.length) {
      showStatus(`${what}: loaded ${n}. ${dropped.length} selected item(s) are not in this database `
        + `and were deselected: ${dropped.join(', ')}`, 'warn');
    } else {
      const warning = layoutWarningText(state.layoutWarnings);
      showStatus(`${what}: loaded ${n}.${warning ? ` ${warning}` : ''}`, warning ? 'warn' : 'ok');
    }
  } catch (err) {
    state.items = [];
    state.columns = [];
    state.itemsInfo = null; // the summary must not show the previous database's table
    renderInUse();
    renderHeader();
    renderRows();
    showStatus(`${what}: the items cannot be loaded: ${err.message}`, 'error');
  }
}

/**
 * The mode editor's state: the mode's name ('' = new, not saved yet), its last input specs, the
 * layout's input columns, and the mode's table layout (kept as it is: edited in its own view).
 */
// folder: where its relative paths count from ('' = new mode); inFolder: false for an old single-file mode.
const modeEditor = { name: '', inputs: {}, columns: [], layout: null, folder: '', inFolder: true };

/** Build the editor's field rows once (labels, inputs, Browse buttons). */
function buildModeFields() {
  for (const [key, label, kind] of MODE_FIELDS) {
    const row = make('div', '', 'row');
    const id = `mode-f-${key}`;
    const lab = make('label', label);
    lab.htmlFor = id;
    let input;
    if (kind === 'bool') {
      input = make('select');
      input.append(new Option('Your own setting', ''), new Option('Write the text below', 'true'),
        new Option('Leave empty', 'false'));
    } else {
      const plain = kind === 'text' || kind === 'number';
      input = make('input', '', plain ? '' : 'wide path');
      input.type = kind === 'number' ? 'number' : 'text';
      input.spellcheck = false;
      input.placeholder = key === 'description' ? 'What this mode is for' : 'Empty: your own setting';
      if (kind === 'number') Object.assign(input, { min: 0, max: 72, step: 0.5, className: 'font-size' });
    }
    input.id = id;
    input.dataset.key = key;
    input.dataset.kind = kind;
    if (key === 'description') input.classList.add('wide');
    row.append(lab, input);
    if (kind === 'number') row.append(make('span', "pt · 0 = the template's font size", 'muted small'));
    if (kind !== 'text' && kind !== 'number' && kind !== 'bool') {
      const btn = make('button', 'Browse…');
      btn.type = 'button';
      btn.addEventListener('click', () => openBrowse({
        title: `Choose: ${label}`, files: kind !== 'folder', ext: kind === 'folder' ? '.xlsx' : kind,
        start: input.value.trim() || state.modes?.modes_dir || '',
        onChoose: (path) => { input.value = path; },
      }));
      row.append(btn);
    }
    el.modeFields.append(row);
  }
}

/**
 * Open the mode editor on the mode in use, or on a new mode.
 * @param {boolean} [fresh] Start a new mode instead.
 */
async function openModeEditor(fresh = false) {
  if (!state.modes?.modes_dir) {
    showStatus('Set the modes folder in Settings first.', 'error');
    return;
  }
  el.modeDialog.showModal();
  await editMode(fresh ? '' : state.modes.active || state.modes.selected || '');
}

/**
 * Show a mode in the editor.
 * @param {string} name Mode to edit; '' for a new one.
 */
async function editMode(name) {
  el.modeError.hidden = true;
  let mode = {};
  let file = null;
  if (name) {
    try {
      file = await api(`/api/modes/file?${new URLSearchParams({ name })}`);
      ({ mode } = file);
    } catch (err) {
      el.modeError.textContent = err.message;
      el.modeError.hidden = false;
      name = '';
    }
  }
  modeEditor.name = name;
  showModePlace(file);
  modeEditor.inputs = mode.inputs || {};
  modeEditor.columns = [];
  modeEditor.layout = mode.layout ?? null;
  renderModeLayoutNote();
  const options = [new Option('New mode', '')];
  for (const m of state.modes.modes) options.push(new Option(m.in_folder ? m.name : `${m.name} (single file)`, m.name));
  el.modePick.replaceChildren(...options);
  el.modePick.value = name;
  for (const input of el.modeFields.querySelectorAll('[data-key]')) {
    const value = mode[input.dataset.key];
    input.value = value === null || value === undefined ? '' : String(value);
  }
  el.modeColumnsNote.textContent = '';
  renderModeInputs();
  if (name) readModeColumns(); // fill in the columns the mode's layout has
}

/**
 * Show where the mode in the editor is stored, and offer to move an old single-file mode into a folder.
 * @param {{path: string, folder: string, in_folder: boolean}|null} file The server's answer (null = new mode).
 */
function showModePlace(file) {
  modeEditor.folder = file?.folder || '';
  modeEditor.inFolder = file ? file.in_folder : true;
  el.modeFile.textContent = file ? file.path : 'not saved yet';
  el.modeFolder.textContent = file ? file.folder : `${state.modes.modes_dir}, then its own folder once saved`;
  el.modeMove.hidden = !file || file.in_folder;
  el.modeRename.hidden = !file;
}

/** Rename the mode in the editor (its folder or old single file); unsaved edits are dropped. */
async function renameMode() {
  const name = modeEditor.name;
  const answer = window.prompt(`New name for mode "${name}" (it becomes the folder name).\n\n`
    + 'Sessions saved under the old name still find it. Unsaved changes in the editor are lost.', name);
  const newName = (answer || '').trim();
  if (!newName || newName === name) return;
  el.modeError.hidden = true;
  const wasActive = state.modes?.active === name;
  try {
    await sendJson('/api/modes/rename', 'POST', { name, new_name: newName });
  } catch (err) {
    el.modeError.textContent = err.message;
    el.modeError.hidden = false;
    return;
  }
  await loadModes(); // the Mode tab shows the new name (DLG stays in it if it was in use)
  await editMode(newName);
  showStatus(`Renamed mode "${name}" to "${newName}"${wasActive ? ' (in use)' : ''}.`, 'ok');
}

/** Move the old single-file mode in the editor into a folder of its own (unsaved edits are dropped). */
async function moveModeIntoFolder() {
  const name = modeEditor.name;
  if (!window.confirm(`Move mode "${name}" into its own folder?\n\nIts file goes to "${name}/mode.json" in the `
    + 'modes folder; help images it uses from the modes folder are copied into its help folder. Paths are '
    + 'adjusted so they still point to the same files.\n\nUnsaved changes in the editor are lost.')) return;
  el.modeError.hidden = true;
  try {
    await sendJson('/api/modes/move-to-folder', 'POST', { name });
  } catch (err) {
    el.modeError.textContent = err.message;
    el.modeError.hidden = false;
    return;
  }
  await loadModes();
  await editMode(name);
  showStatus(`Mode "${name}" now has its own folder.`, 'ok');
}

/** Collect the mode from the editor's fields and input rows. */
function collectMode() {
  const mode = {};
  for (const input of el.modeFields.querySelectorAll('[data-key]')) {
    const text = input.value.trim();
    // Empty number and choice fields mean "your own setting": sent as null.
    if (input.dataset.kind === 'number') mode[input.dataset.key] = text === '' ? null : Number(text);
    else if (input.dataset.kind === 'bool') mode[input.dataset.key] = text === '' ? null : text === 'true';
    else mode[input.dataset.key] = text;
  }
  mode.inputs = {};
  for (const tr of el.modeInputs.children) {
    const options = parseOptions(tr.querySelector('textarea.mode-options').value);
    const only = tr.querySelector('input[type="checkbox"]').checked;
    const value = tr.querySelector('input[type="text"]').value.trim();
    const help = tr.querySelector('textarea.mode-help').value.trim();
    const images = JSON.parse(tr.dataset.images);
    // Rows without any setting are left out, so the file lists only what the mode really sets.
    if (options.length || only || value || help || images.length) {
      mode.inputs[tr.dataset.column] = { options, only_options: only, default: value, help, help_images: images };
    }
  }
  if (modeEditor.layout) mode.layout = modeEditor.layout; // not shown here, but must not be lost on Save
  return mode;
}

/** Draw the input-column rows: the layout's input columns, then columns the mode lists but the layout lacks. */
function renderModeInputs() {
  const names = [...modeEditor.columns, ...Object.keys(modeEditor.inputs).filter((n) => !modeEditor.columns.includes(n))];
  const rows = names.map((name) => {
    const spec = modeEditor.inputs[name] || { options: [], only_options: false, default: '' };
    const tr = make('tr');
    tr.dataset.column = name;
    const nameCell = make('td', name);
    if (modeEditor.columns.length && !modeEditor.columns.includes(name)) {
      nameCell.append(make('span', ' (not in the layout)', 'mode-gone'));
    }
    const options = make('textarea', '', 'mode-options');
    options.rows = Math.min(Math.max(spec.options.length, 2), 6);
    options.value = spec.options.join('\n');
    options.setAttribute('aria-label', `Options for ${name}`);
    const only = make('input');
    only.type = 'checkbox';
    only.checked = spec.only_options;
    only.setAttribute('aria-label', `Only these values for ${name}`);
    const value = make('input');
    value.type = 'text';
    value.value = spec.default;
    value.setAttribute('aria-label', `Default for ${name}`);
    const cells = [nameCell, make('td'), make('td'), make('td'), make('td', '', 'mode-help-cell')];
    cells[1].append(options);
    cells[2].append(only);
    cells[3].append(value);
    cells[4].append(...helpEditor(tr, name, spec));
    tr.append(...cells);
    return tr;
  });
  el.modeInputs.replaceChildren(...rows);
  el.modeInputsEmpty.hidden = rows.length > 0;
}

/**
 * The Help cell of an input row: the help text and the list of images (kept in `tr.dataset.images`).
 * @param {HTMLTableRowElement} tr The row (holds the image list).
 * @param {string} name The input column.
 * @param {{help?: string, help_images?: string[]}} spec Its settings.
 * @returns {HTMLElement[]} The cell's contents.
 */
function helpEditor(tr, name, spec) {
  const text = make('textarea', '', 'mode-help');
  text.rows = 3;
  text.value = spec.help || '';
  text.placeholder = 'e.g. what the codes mean';
  text.setAttribute('aria-label', `Help for ${name}`);
  const list = make('ul', '', 'mode-images');
  const draw = (images) => {
    tr.dataset.images = JSON.stringify(images);
    list.replaceChildren(...images.map((image, i) => {
      const li = make('li');
      const remove = make('button', '✕');
      remove.type = 'button';
      remove.title = 'Remove this image from the help (the file stays)';
      remove.setAttribute('aria-label', `Remove ${image}`);
      remove.addEventListener('click', () => draw(images.filter((_, k) => k !== i)));
      li.append(make('span', image, 'path'), remove);
      return li;
    }));
  };
  draw(spec.help_images || []);
  const add = make('button', 'Add image…');
  add.type = 'button';
  add.title = "An image from outside the mode's folder can be copied into its help folder, so the folder holds everything";
  add.addEventListener('click', () => openBrowse({
    title: `Choose a help image for ${name} (.png, .jpg, .gif, .svg, .webp)`, files: true, ext: 'image',
    start: modeEditor.folder || state.modes?.modes_dir || '',
    onChoose: async (path) => {
      const image = await helpImageFor(path);
      const images = JSON.parse(tr.dataset.images);
      if (image && !images.includes(image)) draw([...images, image]);
    },
  }));
  return [text, list, add];
}

/**
 * The path to write for a chosen help image: relative inside the mode's folder; from elsewhere,
 * copied into the mode's help folder if the user agrees (else the full path).
 * @param {string} path The chosen file.
 * @returns {Promise<string>} The path for the mode ('' if copying failed).
 */
async function helpImageFor(path) {
  if (!modeEditor.name) {
    // The status bar is behind the dialog: say it in the dialog.
    el.modeError.textContent = 'Image kept as a full path: save the mode first to copy images into its own folder.';
    el.modeError.hidden = false;
    return path;
  }
  const inside = relativeTo(path, modeEditor.folder);
  if (inside !== path) return inside;
  if (!window.confirm(`Copy "${baseName(path)}" into the help folder of mode "${modeEditor.name}"?\n\n`
    + `(${modeEditor.folder} › help)\n\n`
    + 'Cancel uses the image where it is (full path).')) return path;
  try {
    return (await sendJson('/api/modes/help-image/copy', 'POST', { name: modeEditor.name, path })).image;
  } catch (err) {
    el.modeError.textContent = err.message;
    el.modeError.hidden = false;
    return '';
  }
}

/** Ask the server which input columns the mode (as edited) has, and add rows for them. */
async function readModeColumns() {
  const mode = collectMode();
  modeEditor.inputs = mode.inputs; // keep what was typed
  el.modeColumnsNote.textContent = 'Reading…';
  try {
    const result = await sendJson('/api/modes/columns', 'POST', { mode, name: modeEditor.name });
    modeEditor.columns = result.input_columns;
    el.modeColumnsNote.textContent = `From ${result.source}`;
  } catch (err) {
    el.modeColumnsNote.textContent = `Cannot read the input columns: ${err.message}`;
    return;
  }
  renderModeInputs();
}

/**
 * Save the mode in the editor.
 * @param {boolean} asNew Ask for a (new) name, as for a new mode.
 * @param {HTMLElement} [errorBox] Where to show a failure (default: the mode dialog's).
 * @returns {Promise<boolean>} True when saved.
 */
async function saveMode(asNew, errorBox = el.modeError) {
  errorBox.hidden = true;
  let name = modeEditor.name;
  if (asNew || !name) {
    name = (window.prompt('Name of the mode (it becomes the folder name):', name) || '').trim();
    if (!name) return false;
  }
  // from_name: the relative paths were written for that mode's folder (Save as… adjusts them).
  const body = { name, mode: collectMode(), overwrite: name === modeEditor.name, from_name: modeEditor.name };
  let saved;
  try {
    try {
      saved = await sendJson('/api/modes/file', 'PUT', body);
    } catch (err) {
      if (err.status !== 409 || !window.confirm(`${err.message}\n\nReplace it?`)) throw err;
      saved = await sendJson('/api/modes/file', 'PUT', { ...body, overwrite: true });
    }
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
    return false;
  }
  modeEditor.name = saved.name;
  modeEditor.inputs = saved.mode.inputs;
  modeEditor.layout = saved.mode.layout ?? null;
  await loadModes();
  const options = [new Option('New mode', '')];
  for (const m of state.modes.modes) options.push(new Option(m.in_folder ? m.name : `${m.name} (single file)`, m.name));
  el.modePick.replaceChildren(...options);
  el.modePick.value = saved.name;
  showModePlace(saved);
  renderModeLayoutNote();
  if (saved.name === state.modes.active) {
    await reloadForMode(`Saved mode "${saved.name}" (in use)`);
  } else {
    showStatus(`Saved mode "${saved.name}". Choose it under Mode to use it.`);
  }
  return true;
}

/** Say in the mode dialog whether the mode has a table layout of its own. */
function renderModeLayoutNote() {
  const layout = modeEditor.layout;
  el.modeLayoutNote.textContent = layout
    ? `Own layout: ${layout.columns.length} column(s), ${layoutHeaderRows(layout)} header row(s)`
    : 'None of its own: the layout sheet of its layout file or database, else the automatic table';
}

// ---- Table layout editor ---------------------------------------------------

/** Kinds of Word column sources, as offered in the editor. */
const LAYOUT_KINDS = [['source', 'Database column'], ['combined', 'Combined'], ['input', 'Input (typed in DLG)'], ['blank', 'Blank']];

/**
 * State of the table layout editor: the layout being edited (null = none of its own), the saved
 * version (to notice changes), the mode's database columns and ID column (for the pick lists).
 */
const layoutEditor = { draft: null, saved: 'null', database: [], idColumn: '', timer: 0, ticket: 0, anchor: null, rect: null };

/** Kind of a layout column, as in LAYOUT_KINDS. */
const layoutKind = (column) => {
  if (column.blank) return 'blank';
  if ('input' in column) return 'input'; // also while its name is still empty
  return Array.isArray(column.source) ? 'combined' : 'source';
};

/**
 * A layout with each column reduced to its one source key (the server sends all keys, e.g.
 * "input": "" on a database column), so the editor can tell the kinds apart by key.
 * @param {object|null} layout A layout from the server.
 * @returns {object|null} A copy with compact columns.
 */
function compactLayout(layout) {
  if (!layout) return null;
  const copy = JSON.parse(JSON.stringify(layout));
  copy.columns = copy.columns.map((c) => {
    if (c.blank) return { blank: true, width: c.width };
    if (c.source !== null && c.source !== undefined) return { source: c.source, width: c.width, ...(c.name ? { name: c.name } : {}) };
    return { input: c.input || '', width: c.width };
  });
  return copy;
}

/** Open the table layout editor on the mode being edited. */
function openLayoutEditor() {
  layoutEditor.draft = compactLayout(modeEditor.layout);
  layoutEditor.saved = JSON.stringify(layoutEditor.draft);
  el.leError.hidden = true;
  layoutEditor.anchor = null;
  layoutEditor.rect = null;
  el.leState.textContent = modeEditor.name ? `Mode "${modeEditor.name}"` : 'New mode (not saved yet)';
  el.le.showModal();
  renderLayoutEditor();
  refreshLayoutPreview();
}

/** True when the layout differs from what was opened or last saved. */
const layoutChanged = () => JSON.stringify(layoutEditor.draft) !== layoutEditor.saved;

/** Draw the editor's buttons and column list (the preview is drawn by refreshLayoutPreview). */
function renderLayoutEditor() {
  const layout = layoutEditor.draft;
  el.leNone.hidden = Boolean(layout);
  el.leBody.hidden = !layout;
  // With a layout of its own, the editable header grid is the picture; the preview shows the sheet otherwise.
  el.lePreviewBlock.hidden = Boolean(layout);
  el.leRemove.hidden = !layout;
  el.leInputs.replaceChildren(...layoutEditor.database.filter((c) => c.user_input).map((c) => new Option(c.name)));
  if (!layout) {
    el.leColumns.replaceChildren();
    return;
  }
  el.leColumns.replaceChildren(...layout.columns.map((column, i) => layoutColumnRow(column, i)));
  renderHeaderEditor();
}

/** Draw the editable header grid and the state of its tools for the current selection. */
function renderHeaderEditor() {
  const layout = explicitHeader(layoutEditor.draft);
  const rows = layoutHeaderRows(layout);
  const rect = layoutEditor.rect;
  if (rect && (rect.r1 >= rows || rect.c1 >= layout.columns.length)) layoutEditor.rect = null; // gone with a change
  const total = layout.columns.reduce((sum, c) => sum + c.width, 0) || 1;
  fillLayoutTable(el.leHeader, {
    header_rows: rows,
    cells: layout.header.map((c, index) => ({ ...c, index })),
    columns: layout.columns.map((c) => ({ label: layoutColumnLabel(c), user_input: 'input' in c, blank: Boolean(c.blank) })),
    widths: layout.columns.map((c) => c.width / total),
  });
  const chosen = new Set(layoutEditor.rect ? cellsIn(layout, layoutEditor.rect) : []);
  for (const th of el.leHeader.querySelectorAll('th[data-index]')) th.classList.toggle('le-chosen', chosen.has(Number(th.dataset.index)));
  const cells = [...chosen].map((i) => layout.header[i]);
  const one = cells.length === 1 ? cells[0] : null;
  for (const button of [el.leMerge, el.leSplit, el.leRowAbove, el.leRowBelow, el.leRowRemove]) button.disabled = !cells.length;
  el.leMerge.disabled = cells.length < 2;
  el.leSplit.disabled = !cells.some((c) => c.row_span > 1 || c.col_span > 1);
  el.leRowRemove.disabled = !cells.length || rows <= 1;
  // A format shows its value when all selected cells agree, else "—".
  const same = (key) => (cells.length && cells.every((c) => c[key] === cells[0][key]) ? cells[0][key] : null);
  for (const [select, key] of [[el.leAlign, 'align'], [el.leValign, 'valign'], [el.leRotation, 'rotation']]) {
    select.disabled = !cells.length;
    const value = same(key);
    select.value = value === null ? (key === 'rotation' ? 'mixed' : '') : value;
  }
  const r = layoutEditor.rect;
  el.leRowHeight.disabled = !r;
  const heights = r ? [...Array(r.r1 - r.r0 + 1).keys()].map((k) => layout.row_heights[r.r0 + k] ?? null) : [];
  el.leRowHeight.value = heights.length && heights.every((h) => h === heights[0]) && heights[0] !== null ? String(heights[0]) : '';
  if (document.activeElement !== el.leText) el.leText.value = one ? one.text : '';
  el.leText.disabled = !one;
  el.leSelection.textContent = !cells.length ? 'No cell selected.'
    : one ? `Row ${one.row + 1}, column ${one.col + 1}${one.row_span > 1 || one.col_span > 1 ? ` (merged ${one.row_span}×${one.col_span})` : ''}`
      : `${cells.length} cells selected (rows ${r.r0 + 1}–${r.r1 + 1}, columns ${r.c0 + 1}–${r.c1 + 1})`;
}

/**
 * Select a header cell, or (with Shift) the block from the last selected cell to it.
 * @param {MouseEvent} e The click.
 */
function headerClicked(e) {
  const th = e.target.closest('th[data-index]');
  if (!th) return;
  const cell = explicitHeader(layoutEditor.draft).header[Number(th.dataset.index)];
  const at = { row: cell.row, col: cell.col };
  if (!e.shiftKey || !layoutEditor.anchor) layoutEditor.anchor = at;
  layoutEditor.rect = selectionRect(explicitHeader(layoutEditor.draft), layoutEditor.anchor, at);
  renderHeaderEditor();
  if (!e.shiftKey && !el.leText.disabled) el.leText.focus();
}

/**
 * Apply a header operation to the selection.
 * @param {(layout:object, rect:object)=>object} operation Returns the new layout.
 * @param {(rect:object)=>{row:number,col:number}|null} [nextAt] The cell to select afterwards
 *   (null: none; default: the same block, grown to whole cells of the new header).
 */
function changeHeader(operation, nextAt) {
  const rect = layoutEditor.rect;
  if (!rect) return;
  changeLayout((layout) => {
    const result = explicitHeader(operation(layout, rect));
    const at = nextAt ? nextAt(rect) : undefined;
    if (at === null) layoutEditor.rect = null;
    else if (at) layoutEditor.rect = selectionRect(result, at, at);
    else layoutEditor.rect = selectionRect(result, { row: rect.r0, col: rect.c0 }, { row: rect.r1, col: rect.c1 });
    if (at) layoutEditor.anchor = at;
    return result;
  });
}

/**
 * A select of the database's columns (the ID column only where allowed).
 * @param {string} value The chosen column ('' = none yet).
 * @param {boolean} plainOnly Leave out the ID and input columns (they cannot be combined).
 * @returns {HTMLSelectElement} The select.
 */
function databaseColumnSelect(value, plainOnly) {
  const select = make('select');
  const names = layoutEditor.database
    .filter((c) => !plainOnly || (!c.user_input && c.name !== layoutEditor.idColumn))
    .map((c) => c.name);
  const options = names.map((n) => new Option(n, n));
  if (value && !names.includes(value)) {
    // Named in the layout but not (or not combinable) in the database: keep it visible, marked
    // (unmarked while the database's columns are not known yet).
    const known = layoutEditor.database.length > 0;
    options.unshift(new Option(known ? `⚠ ${value} (not in the database)` : value, value));
    select.classList.toggle('le-missing', known);
  }
  if (!value) options.unshift(new Option('— choose —', ''));
  select.replaceChildren(...options);
  select.value = value;
  return select;
}

/**
 * Build the editor row of one Word column.
 * @param {object} column The layout column.
 * @param {number} index Its position.
 * @returns {HTMLTableRowElement} The row.
 */
function layoutColumnRow(column, index) {
  const tr = make('tr');
  tr.dataset.index = String(index);
  const kind = make('select');
  kind.dataset.role = 'kind';
  kind.setAttribute('aria-label', `Source of column ${index + 1}`);
  kind.replaceChildren(...LAYOUT_KINDS.map(([value, label]) => new Option(label, value)));
  kind.value = layoutKind(column);

  const detail = make('td');
  if (kind.value === 'source') {
    const select = databaseColumnSelect(column.source, false);
    select.dataset.role = 'source';
    select.setAttribute('aria-label', `Database column of column ${index + 1}`);
    detail.append(select);
  } else if (kind.value === 'combined') {
    const parts = make('div', '', 'le-parts');
    column.source.forEach((name, p) => {
      const part = make('span', '', 'le-part');
      const select = databaseColumnSelect(name, true);
      select.dataset.role = 'part';
      select.dataset.part = String(p);
      select.setAttribute('aria-label', `Part ${p + 1} of column ${index + 1}`);
      part.append(select);
      if (p > 0) part.append(layoutButton('◀', 'part-left', `Put "${name}" before "${column.source[p - 1]}"`, p));
      if (column.source.length > 2) part.append(layoutButton('✕', 'part-remove', `Remove "${name}" from the combination`, p));
      if (p < column.source.length - 1) part.append(make('span', '+', 'muted'));
      parts.append(part);
    });
    parts.append(layoutButton('+ part', 'part-add', 'Add another database column to this cell'));
    detail.append(parts);
  } else if (kind.value === 'input') {
    const input = make('input');
    input.type = 'text';
    input.dataset.role = 'input';
    input.value = column.input;
    input.placeholder = 'Name of the input column';
    input.setAttribute('list', 'le-inputs');
    input.setAttribute('aria-label', `Input column name of column ${index + 1}`);
    detail.append(input);
  } else {
    detail.append(make('span', 'left empty in Word', 'muted small'));
  }

  // A readable name only for database and combined columns: an input column is named by its input.
  const nameCell = make('td');
  if (kind.value === 'source' || kind.value === 'combined') {
    const name = make('input');
    name.type = 'text';
    name.maxLength = 200;
    name.dataset.role = 'name';
    name.value = column.name || '';
    name.placeholder = layoutColumnLabel(column) || 'Readable name';
    name.title = 'Shown as the heading in DLG and as the Word header text (empty: the database name)';
    name.setAttribute('aria-label', `Name of column ${index + 1}`);
    nameCell.append(name);
  } else {
    nameCell.append(make('span', kind.value === 'input' ? 'the input\'s name' : '—', 'muted small'));
  }

  const width = make('input');
  width.type = 'number';
  width.min = '0.5';
  width.step = '0.5';
  width.value = String(column.width);
  width.dataset.role = 'width';
  width.setAttribute('aria-label', `Width of column ${index + 1}`);
  const last = layoutEditor.draft.columns.length - 1;
  const moves = make('td');
  moves.append(layoutButton('◀', 'left', 'Move left', undefined, index === 0),
    layoutButton('▶', 'right', 'Move right', undefined, index === last),
    layoutButton('✕', 'remove', 'Remove this column', undefined, last === 0));
  const cells = [make('td', String(index + 1), 'le-num'), make('td'), detail, nameCell, make('td'), moves];
  cells[1].append(kind);
  cells[4].append(width);
  tr.append(...cells);
  return tr;
}

/**
 * A small button of the column list.
 * @param {string} text Label.
 * @param {string} action What it does (data-action).
 * @param {string} title Tooltip.
 * @param {number} [part] Part index for the combination buttons.
 * @param {boolean} [disabled] Disabled.
 * @returns {HTMLButtonElement} The button.
 */
function layoutButton(text, action, title, part, disabled = false) {
  const button = make('button', text);
  button.type = 'button';
  button.dataset.action = action;
  if (part !== undefined) button.dataset.part = String(part);
  button.title = title;
  button.setAttribute('aria-label', title);
  button.disabled = disabled;
  return button;
}

/**
 * Apply a change to the layout, redraw the columns if asked, and refresh the preview.
 * @param {(layout:object)=>object|void} change Returns a new layout, or changes the draft in place.
 * @param {boolean} [redraw] Rebuild the column list (not while typing in it).
 */
function changeLayout(change, redraw = true) {
  el.leError.hidden = true;
  try {
    const result = change(layoutEditor.draft);
    if (result) layoutEditor.draft = result;
  } catch (err) {
    el.leError.textContent = err.message;
    el.leError.hidden = false;
    return;
  }
  if (redraw) renderLayoutEditor();
  refreshLayoutPreview();
}

/** A database column not used yet in the layout (for a new column), else ''. */
function unusedDatabaseColumn() {
  const used = new Set(layoutEditor.draft.columns.flatMap((c) => [c.input, ...(Array.isArray(c.source) ? c.source : [c.source])]));
  return layoutEditor.database.find((c) => !used.has(c.name))?.name || '';
}

/** Handle the column list's selects and fields. */
function layoutColumnsChanged(e) {
  const tr = e.target.closest('tr');
  if (!tr) return;
  const i = Number(tr.dataset.index);
  const role = e.target.dataset.role;
  const value = e.target.value;
  const oldLabel = layoutColumnHeading(layoutEditor.draft.columns[i]);
  const relabel = () => relabelLayoutColumn(layoutEditor.draft, i, oldLabel);
  if (role === 'kind') {
    changeLayout((layout) => {
      const old = layout.columns[i];
      const first = Array.isArray(old.source) ? old.source[0] : (old.source || old.input || '');
      const { width } = old;
      const named = old.name ? { name: old.name } : {}; // kept between database and combined
      if (value === 'source') layout.columns[i] = { source: first || unusedDatabaseColumn(), width, ...named };
      else if (value === 'combined') {
        const plain = layoutEditor.database.filter((c) => !c.user_input && c.name !== layoutEditor.idColumn).map((c) => c.name);
        const a = plain.includes(first) ? first : plain[0] || first;
        layout.columns[i] = { source: [a, plain.find((n) => n !== a) || ''], width, ...named };
      } else if (value === 'input') layout.columns[i] = { input: old.input || '', width };
      else layout.columns[i] = { blank: true, width };
      relabel();
    });
  } else if (role === 'source') {
    changeLayout((layout) => { layout.columns[i].source = value; relabel(); });
  } else if (role === 'part') {
    changeLayout((layout) => { layout.columns[i].source[Number(e.target.dataset.part)] = value; relabel(); });
  } else if (role === 'input') {
    // Typing: keep the focus (no redraw).
    changeLayout((layout) => { layout.columns[i].input = value.trim(); relabel(); }, false);
  } else if (role === 'name') {
    // Keep the field (no redraw of the column list, so the focus stays); the header grid follows.
    changeLayout((layout) => {
      const name = value.trim().replace(/\s+/g, ' ');
      if (name) layout.columns[i].name = name;
      else delete layout.columns[i].name;
      relabel();
    }, false);
    renderHeaderEditor();
  } else if (role === 'width') {
    const width = Number(value);
    if (e.target.validity.badInput || !(width > 0)) return; // e.g. half typed; the next valid value counts
    changeLayout((layout) => { layout.columns[i].width = width; }, false);
  }
}

/** Handle the column list's buttons. */
function layoutColumnsClicked(e) {
  const button = e.target.closest('button[data-action]');
  if (!button) return;
  const i = Number(button.closest('tr').dataset.index);
  const part = Number(button.dataset.part);
  const action = button.dataset.action;
  changeLayout((layout) => {
    if (['left', 'right', 'remove'].includes(action)) layoutEditor.rect = null; // the selected cells move
    if (action === 'left' || action === 'right') return moveLayoutColumn(layout, i, action === 'left' ? -1 : 1);
    if (action === 'remove') return removeLayoutColumn(layout, i);
    const oldLabel = layoutColumnHeading(layout.columns[i]);
    const parts = layout.columns[i].source;
    if (action === 'part-add') parts.push('');
    else if (action === 'part-remove') parts.splice(part, 1);
    else if (action === 'part-left') [parts[part - 1], parts[part]] = [parts[part], parts[part - 1]];
    relabelLayoutColumn(layout, i, oldLabel);
    return undefined;
  });
}

/** Refresh the preview soon (several quick changes make one request). */
function refreshLayoutPreview() {
  clearTimeout(layoutEditor.timer);
  layoutEditor.timer = setTimeout(previewLayout, 250);
}

/** Ask the server how the layout comes out in Word, and draw it. */
async function previewLayout() {
  const ticket = ++layoutEditor.ticket; // only the latest answer is drawn
  const mode = { ...collectMode(), layout: layoutEditor.draft };
  let result;
  try {
    result = await sendJson('/api/modes/layout-preview', 'POST', { mode, name: modeEditor.name });
  } catch (err) {
    if (ticket !== layoutEditor.ticket) return;
    el.leError.textContent = err.message;
    el.leError.hidden = false;
    return;
  }
  if (ticket !== layoutEditor.ticket) return;
  const firstTime = !layoutEditor.database.length;
  layoutEditor.database = result.database_columns;
  layoutEditor.idColumn = result.id_column;
  if (firstTime) renderLayoutEditor(); // the pick lists can now offer the database's columns
  const layout = result.layout;
  el.leSource.textContent = layoutEditor.draft
    ? `${layout.columns.length} column(s) · ${layout.header_rows} header row(s)`
    : (layout.source ? `Now: ${layout.source}` : 'Now: automatic table');
  el.leScale.textContent = layoutScaleText(layout);
  fillLayoutTable(el.lePreview, layout);
  showLayoutWarnings(el.leWarnings, layout.warnings);
}

/**
 * Replace the layout by one imported from an Excel layout sheet.
 * @param {string} [file] Workbook ('' = the mode's layout file, else its database).
 * @param {string} [sheet] Sheet name ('' = the mode's layout sheet setting).
 */
async function importLayout(file = '', sheet = '') {
  if (layoutEditor.draft && !window.confirm('Replace the current table layout with the one from Excel?')) return;
  el.leError.hidden = true;
  try {
    const result = await sendJson('/api/modes/import-layout', 'POST', { mode: collectMode(), file, sheet, name: modeEditor.name });
    layoutEditor.draft = compactLayout(result.layout);
    layoutEditor.rect = null;
    el.leState.textContent = `Imported from ${result.source} (not saved yet)`;
  } catch (err) {
    el.leError.textContent = err.message;
    el.leError.hidden = false;
    return;
  }
  renderLayoutEditor();
  refreshLayoutPreview();
}

/** Choose another workbook (and its layout sheet) to import. */
function importLayoutFromFile() {
  openBrowse({
    title: 'Choose the workbook with the layout sheet', files: true, ext: '.xlsx',
    start: state.modes?.modes_dir || '',
    onChoose: (file) => {
      const sheet = window.prompt('Name of the layout sheet in that workbook:', 'Word layout');
      if (sheet !== null) importLayout(file, sheet.trim());
    },
  });
}

/** Start a layout with one column per database column (the ID first), header = the names. */
function startLayoutFromDatabase() {
  if (layoutEditor.draft && !window.confirm('Replace the current table layout?')) return;
  const columns = layoutEditor.database.map((c) => ({ source: c.name, width: c.name === layoutEditor.idColumn ? 6 : 12 }));
  if (!columns.length) {
    el.leError.textContent = 'The mode\'s item database could not be read; check its path in Edit mode….';
    el.leError.hidden = false;
    return;
  }
  layoutEditor.draft = { columns, header: [], row_heights: [] };
  renderLayoutEditor();
  refreshLayoutPreview();
}

/** Remove the mode's own layout (it then uses the layout sheet again). */
function removeLayout() {
  if (!window.confirm('Remove this table layout? The mode then uses the layout sheet of its layout file or database again.')) return;
  layoutEditor.draft = null;
  renderLayoutEditor();
  refreshLayoutPreview();
}

/** Save the layout into the mode file (with the mode's other fields). */
async function saveLayout() {
  const previous = modeEditor.layout;
  modeEditor.layout = layoutEditor.draft;
  if (!await saveMode(false, el.leError)) {
    modeEditor.layout = previous; // not saved: the mode editor keeps what is in the file
    return;
  }
  layoutEditor.saved = JSON.stringify(layoutEditor.draft);
  el.leState.textContent = `Saved in mode "${modeEditor.name}"`;
  readModeColumns(); // the input columns may have changed
}

/**
 * Close the layout editor, asking first if there are unsaved changes.
 * @param {Event} [e] The dialog's cancel event (Esc), prevented when the user keeps editing.
 */
function closeLayoutEditor(e) {
  if (layoutChanged() && !window.confirm('Discard the changes to the table layout?')) {
    e?.preventDefault();
    return;
  }
  e?.preventDefault();
  el.le.close();
}

/** Wire up the table layout editor. */
function bindLayoutEditorEvents() {
  el.modeLayoutBtn.addEventListener('click', openLayoutEditor);
  el.leColumns.addEventListener('change', layoutColumnsChanged);
  el.leColumns.addEventListener('input', (e) => { if (['input', 'width', 'name'].includes(e.target.dataset.role)) layoutColumnsChanged(e); });
  el.leColumns.addEventListener('click', layoutColumnsClicked);
  el.leAdd.addEventListener('click', () => changeLayout((layout) => insertLayoutColumn(
    layout, layout.columns.length, unusedDatabaseColumn() ? { source: unusedDatabaseColumn(), width: 10 } : { blank: true, width: 10 })));
  el.leImport.addEventListener('click', () => importLayout());
  el.leImportFile.addEventListener('click', importLayoutFromFile);
  el.leStart.addEventListener('click', startLayoutFromDatabase);
  el.leRemove.addEventListener('click', removeLayout);
  el.leSave.addEventListener('click', saveLayout);
  el.leClose.addEventListener('click', () => closeLayoutEditor());
  el.le.addEventListener('cancel', closeLayoutEditor);
  el.leHeader.addEventListener('click', headerClicked);
  el.leMerge.addEventListener('click', () => changeHeader(mergeCells));
  el.leSplit.addEventListener('click', () => changeHeader(splitCells));
  for (const [select, key] of [[el.leAlign, 'align'], [el.leValign, 'valign'], [el.leRotation, 'rotation']]) {
    select.addEventListener('change', () => {
      if (select.value === '' && key !== 'rotation') return; // "—" (mixed) is not a choice
      if (select.value === 'mixed') return;
      changeHeader((layout, rect) => setCellProps(layout, rect, { [key]: select.value }));
    });
  }
  // A new level: select its cell at the selection's left edge, ready for typing.
  el.leRowAbove.addEventListener('click', () => changeHeader(
    (layout, rect) => insertHeaderRow(layout, rect.r0), (rect) => ({ row: rect.r0, col: rect.c0 })));
  el.leRowBelow.addEventListener('click', () => changeHeader(
    (layout, rect) => insertHeaderRow(layout, rect.r1 + 1), (rect) => ({ row: rect.r1 + 1, col: rect.c0 })));
  el.leRowRemove.addEventListener('click', () => changeHeader((layout, rect) => {
    let next = layout;
    for (let r = rect.r1; r >= rect.r0; r -= 1) next = removeHeaderRow(next, r); // from the bottom: rows keep their numbers
    return next;
  }, () => null));

  el.leRowHeight.addEventListener('change', () => {
    const value = el.leRowHeight.value === '' ? null : Number(el.leRowHeight.value);
    if (el.leRowHeight.validity.badInput || (value !== null && !(value > 0 && value <= 1000))) return;
    changeHeader((layout, rect) => {
      let next = layout;
      for (let r = rect.r0; r <= rect.r1; r += 1) next = setRowHeight(next, r, value);
      return next;
    });
  });
  el.leText.addEventListener('input', () => {
    // Typing: change the one selected cell; redraw the grid (the text box keeps the focus).
    changeHeader((layout, rect) => setCellProps(layout, rect, { text: el.leText.value }));
  });
}

/** Wire up the mode picker and editor. */
function bindModeEvents() {
  buildModeFields();
  bindLayoutEditorEvents();
  el.modeSelect.addEventListener('change', () => switchMode());
  el.modeEditBtn.addEventListener('click', () => openModeEditor());
  el.modeNewBtn.addEventListener('click', () => openModeEditor(true));
  el.setupBtn.addEventListener('click', () => {
    loadSettings(); // show what is saved, not what was typed and closed without saving
    el.setupDialog.showModal();
  });
  el.setupClose.addEventListener('click', () => el.setupDialog.close());
  el.modePick.addEventListener('change', () => editMode(el.modePick.value));
  el.modeColumnsBtn.addEventListener('click', readModeColumns);
  el.modeSave.addEventListener('click', () => saveMode(false));
  el.modeSaveAs.addEventListener('click', () => saveMode(true));
  el.modeMove.addEventListener('click', moveModeIntoFolder);
  el.modeRename.addEventListener('click', renameMode);
  el.modeClose.addEventListener('click', () => el.modeDialog.close());
}

// ---- Browse dialog -------------------------------------------------------

/** State of the open browse dialog. */
const browse = { files: true, ext: '.xlsx', shortcuts: [], path: '', chosen: '', onChoose: null };

/**
 * Open the browse dialog.
 * @param {{title:string, files:boolean, ext?:string, start:string, shortcuts?:Array<{name:string,path:string}>,
 *   selectLabel?:string, onChoose:(path:string)=>void}} opts
 *   `files`: choose a file (true) or a folder (false); `ext`: extension of the files to list
 *   (default `.xlsx`); `start`: folder or file to open at; `shortcuts`: extra "Go to…" entries
 *   listed first; `selectLabel`: text of the Select button.
 */
function openBrowse({ title, files, ext = '.xlsx', start, shortcuts = [], selectLabel, onChoose }) {
  Object.assign(browse, { files, ext, shortcuts, chosen: '', onChoose });
  el.browseTitle.textContent = title;
  el.browseSelect.textContent = selectLabel || (files ? 'Select file' : 'Select this folder');
  el.browse.showModal();
  navigate(start);
}

/**
 * Show a folder in the dialog.
 * @param {string} path Folder (or file) to show; '' for the home folder.
 */
async function navigate(path) {
  el.browseError.hidden = true;
  el.browseError.classList.remove('note');
  try {
    const q = new URLSearchParams({ path, files: String(browse.files), ext: browse.ext });
    const listing = await api(`/api/fs?${q}`);
    browse.path = listing.path;
    // Keep the chosen file when (re)opening at it; otherwise reset the choice.
    if (!browse.files || !listing.files.some((f) => f.path === path)) browse.chosen = '';
    else browse.chosen = path;
    el.browsePath.value = listing.path;
    el.browseUp.disabled = !listing.parent;
    el.browseUp.dataset.path = listing.parent || '';
    el.browseRoots.replaceChildren(new Option('Go to…', ''),
      ...[...browse.shortcuts, ...listing.roots].map((r) => new Option(r.name, r.path)));
    renderBrowseList(listing);
    if (listing.note) {
      // The path (e.g. a moved database) is gone: say so, but stay usable in the nearest folder.
      el.browseError.textContent = listing.note;
      el.browseError.classList.add('note');
      el.browseError.hidden = false;
    }
  } catch (err) {
    el.browseError.textContent = err.message;
    el.browseError.hidden = false;
  }
  updateBrowseChoice();
}

/**
 * Render the folders and files of a listing.
 * @param {{dirs:Array<{name:string,path:string}>, files:Array<{name:string,path:string}>}} listing
 */
function renderBrowseList(listing) {
  const items = [
    ...listing.dirs.map((d) => ({ ...d, dir: true })),
    ...listing.files.map((f) => ({ ...f, dir: false })),
  ];
  const frag = document.createDocumentFragment();
  for (const entry of items) {
    const li = make('li');
    const btn = make('button', `${entry.dir ? '📁' : '📄'} ${entry.name}`);
    btn.type = 'button';
    btn.dataset.path = entry.path;
    btn.dataset.dir = String(entry.dir);
    btn.classList.toggle('chosen', entry.path === browse.chosen);
    li.append(btn);
    frag.append(li);
  }
  if (items.length === 0) {
    frag.append(make('li', browse.files ? `No folders or ${browse.ext === 'image' ? 'image' : browse.ext} files here.` : 'No sub-folders here.', 'empty'));
  }
  el.browseList.replaceChildren(frag);
}

/** Show what "Select" will pick and enable it accordingly. */
function updateBrowseChoice() {
  const pick = browse.files ? browse.chosen : browse.path;
  el.browseChoice.textContent = pick || (browse.files ? `Choose ${browse.ext === 'image' ? 'an image' : `a ${browse.ext}`} file` : '');
  el.browseSelect.disabled = !pick;
}

/** Finish the dialog with the current choice. */
function chooseBrowse() {
  const pick = browse.files ? browse.chosen : browse.path;
  if (!pick) return;
  el.browse.close();
  browse.onChoose(pick);
}

/** Wire up the settings panel and the browse dialog. */
function bindSettingsEvents() {
  el.settingsSave.addEventListener('click', saveSettings);
  el.setupSave.addEventListener('click', async () => {
    if (await saveSettings()) el.setupDialog.close();
  });
  for (const btn of document.querySelectorAll('button.open-setting')) {
    btn.addEventListener('click', () => openSetting(btn.dataset.setting));
  }
  // The data sheet (and so its headers) depends on all three fields.
  for (const field of [el.itemsFile, el.layoutFile, el.layoutSheet]) {
    field.addEventListener('change', () => refreshIdColumnChoices());
  }
  el.idColumnPick.addEventListener('change', () => { el.idColumnHint.textContent = ''; });
  el.itemsBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the item database (.xlsx)', files: true, start: el.itemsFile.value.trim(),
    onChoose: (p) => { el.itemsFile.value = p; refreshIdColumnChoices(); el.setupSave.focus(); },
  }));
  el.layoutBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the workbook with the Word layout sheet (.xlsx)', files: true,
    start: el.layoutFile.value.trim() || el.itemsFile.value.trim(),
    onChoose: (p) => { el.layoutFile.value = p; refreshIdColumnChoices(); el.setupSave.focus(); },
  }));
  el.templateBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the Word template (.docx)', files: true, ext: '.docx', start: el.templateFile.value.trim(),
    onChoose: (p) => { el.templateFile.value = p; el.setupSave.focus(); },
  }));
  el.modesBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the modes folder', files: false, start: el.modesDir.value.trim() || el.outputDir.value.trim(),
    onChoose: (p) => { el.modesDir.value = p; el.settingsSave.focus(); },
  }));
  el.sessionsBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the folder for My sessions', files: false, start: el.sessionsDir.value.trim(),
    onChoose: (p) => { el.sessionsDir.value = p; el.settingsSave.focus(); },
  }));
  el.globalSessionsBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the shared library folder', files: false,
    start: el.globalSessionsDir.value.trim() || el.sessionsDir.value.trim(),
    onChoose: (p) => { el.globalSessionsDir.value = p; el.settingsSave.focus(); },
  }));
  el.outputBrowse.addEventListener('click', () => openBrowse({
    title: 'Choose the output folder', files: false, start: el.outputDir.value.trim(),
    onChoose: (p) => { el.outputDir.value = p; el.settingsSave.focus(); },
  }));
  el.browseList.addEventListener('click', (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    if (btn.dataset.dir === 'true') {
      navigate(btn.dataset.path);
      return;
    }
    browse.chosen = btn.dataset.path;
    for (const b of el.browseList.querySelectorAll('button')) b.classList.toggle('chosen', b === btn);
    updateBrowseChoice();
  });
  el.browseList.addEventListener('dblclick', (e) => {
    const btn = e.target.closest('button');
    if (btn && btn.dataset.dir === 'false') chooseBrowse();
  });
  el.browseUp.addEventListener('click', () => navigate(el.browseUp.dataset.path));
  el.browseRoots.addEventListener('change', () => { if (el.browseRoots.value) navigate(el.browseRoots.value); });
  el.browseGo.addEventListener('click', () => navigate(el.browsePath.value.trim()));
  el.browsePath.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault(); // Enter would otherwise close the dialog
      navigate(el.browsePath.value.trim());
    }
  });
  el.browseCancel.addEventListener('click', () => el.browse.close());
  el.browseSelect.addEventListener('click', chooseBrowse);
}

/** Stop the server (after a warning about unsaved changes) and show that it has stopped. */
async function exitTool() {
  if (state.dirty && !window.confirm('You have unsaved changes to the current session. Exit anyway?')) return;
  if (!state.dirty && !window.confirm('Stop the Declared List Generator?')) return;
  try {
    await api('/api/shutdown', { method: 'POST' });
  } catch (err) {
    showStatus(err.message, 'error');
    return;
  }
  setDirty(false); // nothing to protect any more; skip the "leave page?" prompt
  closeFilter(false);
  if (el.browse.open) el.browse.close();
  for (const node of document.body.children) {
    if (node !== el.stopped && node.tagName !== 'SCRIPT') node.hidden = true;
  }
  el.stopped.hidden = false;
  document.title = 'Declared List Generator (stopped)';
  window.close(); // only works for tabs opened by script; harmless otherwise
}

/** Wire up all event handlers. */
function bindEvents() {
  el.exitBtn.addEventListener('click', exitTool);
  el.helpClose.addEventListener('click', () => showHelp(''));
  // The open help follows the input column being filled in (columns without help leave it as it is).
  el.rows.addEventListener('focusin', (e) => {
    const column = e.target.closest('.cell-input')?.dataset.column;
    if (state.helpColumn && column && column !== state.helpColumn && hasHelp(state.inputOptions[column])) showHelp(column);
    else if (column) placeHelp(); // keep the cell clear of the open drawer
  });
  bindHelpResize();
  // Esc closes the help, unless something on top of it (a dialog, the filter pop-up) takes the Esc.
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || el.helpPanel.hidden || e.defaultPrevented) return;
    // The filter pop-up has closed itself by now, so look at where the Esc was pressed.
    if (document.querySelector('dialog[open]') || !el.panel.hidden || el.panel.contains(e.target)) return;
    showHelp('');
  });
  el.imageDialog.addEventListener('click', () => el.imageDialog.close());
  for (const tab of el.tabs) {
    // A second click on the open tab folds the ribbon away.
    tab.addEventListener('click', () => openTab(tab.getAttribute('aria-selected') === 'true' ? '' : tab.dataset.pane));
  }
  bindFilterEvents();
  bindSettingsEvents();
  bindLibraryEvents();
  bindModeEvents();
  el.layoutBtn.addEventListener('click', openLayoutCheck);
  el.layoutClose.addEventListener('click', () => el.layoutDialog.close());
  el.rows.addEventListener('change', (e) => {
    const tr = e.target.closest('tr');
    if (!tr) return;
    if (e.target.tagName === 'SELECT') {
      // A drop-down's choice (already stored by 'input'): redraw the row, so a "not in the list" mark goes away.
      rebuildRow(tr).querySelector(`[data-column="${CSS.escape(e.target.dataset.column)}"]`)?.focus();
      return;
    }
    if (e.target.type !== 'checkbox') return; // text cells are handled by 'input'
    const on = e.target.checked;
    rememberStep(`${on ? 'select' : 'unselect'} ${tr.dataset.id}`);
    changeSelection(setMany(state.selected, [tr.dataset.id], on));
    if (on) state.userValues = applyDefaults(state.userValues, [tr.dataset.id], state.inputOptions);
    // With "selected only" on, an unchecked row should disappear.
    if (state.filter.onlySelected) renderRows();
    else {
      rebuildRow(tr); // its input cells become editable (or read-only) and get the defaults
      updateSummary();
    }
  });
  el.rows.addEventListener('input', (e) => {
    if (!e.target.classList.contains('cell-input')) return;
    const id = e.target.closest('tr').dataset.id;
    const cell = `${id}\n${e.target.dataset.column}`;
    // All typing in one cell is one step; each drop-down choice is its own step.
    if (cell !== state.editingCell || e.target.tagName === 'SELECT') {
      rememberStep(`edit ${e.target.dataset.column} of ${id}`);
      state.editingCell = cell;
    }
    state.userValues = setUserValue(state.userValues, id, e.target.dataset.column, e.target.value);
    setDirty(true);
  });
  // Clicking anywhere on a row toggles it; the checkbox's own click is handled by 'change'.
  // Clicking a value cell of an unselected row selects the row and starts editing instead.
  el.rows.addEventListener('click', (e) => {
    const tr = e.target.closest('tr');
    const cb = tr?.querySelector('input[type="checkbox"]');
    if (!cb || e.target === cb) return;
    // closest(): in Firefox a click on a drop-down's <option> targets the option, not the select.
    const field = e.target.closest('.cell-input');
    if (field) {
      if (!cb.checked) {
        const column = field.dataset.column;
        cb.click(); // rebuilds the row
        el.rows.querySelector(`tr[data-id="${CSS.escape(tr.dataset.id)}"] [data-column="${CSS.escape(column)}"]`)?.focus();
      }
      return;
    }
    cb.click();
  });
  el.selectVisible.addEventListener('change', () => {
    const ids = visible().map((i) => i.id);
    const added = ids.filter((id) => !state.selected.has(id));
    const n = el.selectVisible.checked ? added.length : ids.filter((id) => state.selected.has(id)).length;
    // A slip here can wipe out a lot of selecting work, so a big change is asked for first.
    const question = selectAllQuestion(n, el.selectVisible.checked, state.filter);
    if (question && !window.confirm(question)) {
      updateSummary(); // puts the box back as it was
      return;
    }
    rememberStep(`${el.selectVisible.checked ? 'select' : 'unselect'} ${n} item${n === 1 ? '' : 's'}`);
    changeSelection(setMany(state.selected, ids, el.selectVisible.checked));
    if (el.selectVisible.checked) state.userValues = applyDefaults(state.userValues, added, state.inputOptions);
    renderRows();
  });
  el.search.addEventListener('input', () => { state.filter.search = el.search.value; renderRows(); });
  el.onlySelected.addEventListener('change', () => {
    state.filter.onlySelected = el.onlySelected.checked;
    renderRows();
  });
  el.clear.addEventListener('click', () => {
    rememberStep(`clear the selection (${state.selected.size} items)`);
    changeSelection(new Set());
    renderRows();
  });
  // Leaving a cell ends its typing step: typing there again later is a new step.
  el.rows.addEventListener('focusout', (e) => { if (e.target.classList.contains('cell-input')) state.editingCell = ''; });
  el.undo.addEventListener('click', () => undoRedo(false));
  el.redo.addEventListener('click', () => undoRedo(true));
  document.addEventListener('keydown', (e) => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || isTextField(e.target)) return;
    if (document.querySelector('dialog[open]')) return; // the editors and dialogs are not the item table
    const key = e.key.toLowerCase();
    if (key !== 'z' && key !== 'y') return;
    e.preventDefault();
    undoRedo(key === 'y' || e.shiftKey);
  });
  el.save.addEventListener('click', () => saveSession());
  el.saveTo.addEventListener('click', saveSessionTo);
  el.exportBtn.addEventListener('click', () => exportDocument());
  el.exportNewBtn.addEventListener('click', () => exportDocument(true));
  el.openDoc.addEventListener('click', () => openExported(false));
  el.openFolder.addEventListener('click', () => openExported(true));
  el.sessionName.addEventListener('keydown', (e) => { if (e.key === 'Enter') saveSession(); });
  el.configName.addEventListener('keydown', (e) => { if (e.key === 'Enter') saveSession(); });
  el.configName.addEventListener('input', () => { setDirty(true); suggestName(); });
  el.sessionName.addEventListener('input', suggestName);
  el.fileName.addEventListener('input', () => {
    // Any typing, including deleting the last character, keeps the user's text. Refilling the
    // suggestion while the field is empty made it snap back to the old name mid-edit (Windows test).
    state.fileNameEdited = true;
    el.fileNameReset.disabled = false;
  });
  // Only a field that is *left* empty goes back to following the configuration/session name.
  el.fileName.addEventListener('blur', () => { if (!el.fileName.value.trim()) useSuggestedName(); });
  el.fileNameReset.addEventListener('click', () => { useSuggestedName(); el.fileName.focus(); });
  el.fileName.addEventListener('keydown', (e) => {
    // Enter in the name field means "save under this name": with an open document, as a new file.
    if (e.key === 'Enter' && !el.exportBtn.disabled) exportDocument(Boolean(state.document));
  });
  window.addEventListener('beforeunload', (e) => { if (state.dirty) e.preventDefault(); });
}

/**
 * Fetch the item database and show it. Selected items that no longer exist
 * are dropped (with a warning), and filters on vanished columns are removed.
 * @returns {Promise<string[]>} IDs dropped from the selection.
 */
async function loadItems() {
  const data = await api('/api/items');
  state.columns = data.columns;
  state.items = data.items;
  const names = new Set(data.columns.map((c) => c.name));
  for (const column of Object.keys(state.filter.columns)) {
    if (!names.has(column)) delete state.filter.columns[column];
  }
  const { known, unknown } = partitionIds([...state.selected], state.items);
  if (unknown.length) changeSelection(new Set(known));
  forgetHistory(); // steps could bring back items this database does not have
  state.layoutWarnings = data.warnings || [];
  state.inputOptions = data.input_options || {};
  state.itemsInfo = {
    layout: data.layout, modified: data.database_modified,
    inputs: data.columns.filter((c) => c.user_input).map((c) => c.name),
  };
  renderInUse();
  renderInputLists();
  showDatabaseAge(data.database_warning);
  const warn = state.layoutWarnings.length ? '⚠ ' : '';
  const word = data.layout
    ? `${warn}Word table: ${data.layout} (${data.word_columns.length} columns)`
    : 'Word table: automatic (all columns)';
  const date = data.database_modified ? ` (${data.database_modified})` : '';
  el.source.textContent = `Database: ${data.source}${date} · ${word}`;
  el.source.title = [`Columns in the Word table: ${data.word_columns.join(', ')}`,
    ...state.layoutWarnings.map((w) => `⚠ ${w}`)].join('\n');
  renderHeader();
  renderRows();
  return unknown;
}

/** Show the app version in the header, and offer *Open from Word…* when Word can be used. */
async function showInfo() {
  try {
    const info = await api('/api/info');
    el.version.textContent = `v${info.version}`;
    el.wordOpenBtn.hidden = !info.word;
  } catch {
    // The version is cosmetic and Open from Word stays hidden; real requests report their own errors.
  }
}

/** Load items and sessions, then show the page. */
async function init() {
  bindEvents();
  restoreTab();
  suggestName();
  showInfo(); // not awaited: the header text is cosmetic
  // Settings first and independently: if the database path is wrong, they are how to fix it.
  await loadSettings();
  await loadModes(); // before the items: the mode decides the database
  try {
    await loadItems();
    if (state.modes?.warning) showStatus(state.modes.warning, 'warn');
    else if (state.layoutWarnings.length) showStatus(layoutWarningText(state.layoutWarnings), 'warn');
  } catch (err) {
    showStatus(`${err.message} – check the item database: Mode tab → Your own setup… (or the mode in use).`, 'error');
    openTab('mode');
    updateSummary();
  }
  try {
    await refreshSessions();
  } catch (err) {
    showStatus(err.message, 'error');
  }
}

init();
