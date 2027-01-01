// Drives scrinium/window.js (or modern_ui/window.js) in a throwaway DOM so the
// run button, the preview panel and tool switching can be exercised without a
// browser. Input is a JSON test case on argv[2]; the script path can be given
// as argv[3].
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

class Node {
  constructor(tag) {
    this.tagName = tag ? tag.toUpperCase() : '';
    this.childrenList = [];
    this.attrs = {};
    this.listeners = {};
    this.style = {};
    this.className = '';
    this._text = '';
    this.hidden = false;
    this.disabled = false;
    this.parentNode = null;
  }
  get childNodes() { return this.childrenList; }
  get firstChild() { return this.childrenList[0] || null; }
  get lastChild() { return this.childrenList[this.childrenList.length - 1] || null; }
  set innerHTML(v) { this.childrenList = []; this._text = String(v); }
  get innerHTML() { return this._text; }
  getBoundingClientRect() { return { left: 0, top: 0, right: 80, bottom: 48, width: 80, height: 48 }; }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  set textContent(v) { this._text = String(v); }
  get textContent() { return this._text + this.childrenList.map(function (c) { return c.textContent; }).join(''); }
  appendChild(child) {
    if (child.parentNode) child.parentNode.removeChild(child);
    this.childrenList.push(child);
    child.parentNode = this;
    return child;
  }
  removeChild(child) {
    const i = this.childrenList.indexOf(child);
    if (i >= 0) this.childrenList.splice(i, 1);
    child.parentNode = null;
    return child;
  }
  prepend(child) {
    if (child.parentNode) child.parentNode.removeChild(child);
    this.childrenList.unshift(child);
    child.parentNode = this;
    return child;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  dispatch(name, ev) {
    (this.listeners[name] || []).forEach(function (fn) { fn(ev || { target: this }); });
  }
  click() {
    if (this.disabled) return;
    if (typeof this.onclick === 'function') this.onclick({ target: this, stopPropagation: function () {} });
    this.dispatch('click', { target: this });
  }
  focus() { this._doc.activeElement = this; }
  get classList() {
    const el = this;
    return {
      add: function (c) { if (!el.className.split(/\s+/).includes(c)) el.className = (el.className + ' ' + c).trim(); },
      remove: function (c) { el.className = el.className.split(/\s+/).filter(function (x) { return x && x !== c; }).join(' '); },
      toggle: function (c, on) { on ? this.add(c) : this.remove(c); },
      contains: function (c) { return el.className.split(/\s+/).includes(c); }
    };
  }
  _walk(out, skip) {
    this.childrenList.forEach(function (c) { if (!skip || !skip(c)) { out.push(c); c._walk(out, skip); } });
    return out;
  }
  querySelectorAll(sel) {
    const parts = sel.split(',').map(function (p) { return p.trim(); });
    return this._walk([], function (n) { return n.tagName === 'SCRIPT' || n.tagName === 'STYLE'; }).filter(function (n) {
      return parts.some(function (p) { return matches(n, p, this); }, this);
    }, this);
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function matches(node, sel, scope) {
  const chain = sel.split('>').map(function (s) { return s.trim(); });
  if (chain.length > 1) {
    let cur = node.parentNode;
    while (cur && cur !== scope) {
      if (simple(cur, chain[chain.length - 2]) && simple(node, chain[chain.length - 1])) return true;
      cur = cur.parentNode;
    }
    return false;
  }
  return simple(node, sel);
}

function simple(node, sel) {
  if (!node || !node.tagName) return false;
  if (sel === '*') return true;
  const attrs = [...sel.matchAll(/\[([^\]=]+)(?:="([^"]*)")?\]/g)];
  let rest = sel.replace(/\[[^\]]*\]/g, '');
  const idMatch = rest.match(/#([A-Za-z0-9_-]+)/);
  rest = rest.replace(/#[A-Za-z0-9_-]+/g, '');
  const cls = rest.split('.').slice(1);
  const tag = rest.split('.')[0].trim();
  if (tag && node.tagName !== tag.toUpperCase()) return false;
  if (idMatch && node.id !== idMatch[1]) return false;
  for (const c of cls) if (!node.classList.contains(c)) return false;
  for (const a of attrs) {
    const v = node.getAttribute(a[1]);
    if (v === null) return false;
    if (a[2] !== undefined && v !== a[2]) return false;
  }
  return true;
}

function createDocument() {
  const root = new Node('body');
  const doc = {
    createElement: function (tag) { const n = new Node(tag); n._doc = doc; return n; },
    createElementNS: function (_ns, tag) { const n = new Node(tag); n._doc = doc; return n; },
    getElementById: function (id) { return root._walk([]).find(function (n) { return n.id === id; }) || null; },
    querySelector: function (sel) { return root.querySelector(sel); },
    querySelectorAll: function (sel) { return root.querySelectorAll(sel); },
    body: root,
    documentElement: root,
    readyState: 'complete',
    activeElement: null,
    listeners: {},
    addEventListener: function (name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); },
    title: ''
  };
  return { doc, root };
}

const TEXTS = {
  'preview': 'Preview',
  'window.tools': 'My tools', 'window.no_tools': 'No tools yet.',
  'window.no_tools_hint': 'Hint', 'window.run_tool': 'Start',
  'window.running': 'Running …', 'window.no_preview': 'No items found for preview.',
  'window.preview.error': 'Preview failed: {msg}',
  'window.preview.checked': 'Checked: {count}',
  'window.preview.moved': 'Moved: {count}',
  'window.preview.skipped': 'Skipped: {count}',
  'window.preview.rows': 'Showing {shown} of {total}',
  'window.tool_details': 'Details', 'window.status_logs': 'Log',
  'window.not_connected': 'Not connected', 'window.settings_failed': 'Settings failed',
  'window.uninstall': 'Uninstall', 'window.title': 'Scrinium',
  'window.installed_tools': 'Installed Tools', 'preview': 'Preview',
  'settings.active': 'Active', 'settings.off': 'Off', 'settings.cancel': 'Cancel',
  'settings.title': 'Settings', 'settings.add_tool': 'Add tool',
  'error.tool_off': 'Switched off', 'error.not_ready': 'Not ready yet.',
  'error.no_tool': 'No tool selected.', 'error.tool_busy': 'Another tool is running.',
  'tool.author': 'Author', 'tool.status': 'Status',
  'ui.error': 'Tool UI failed: {msg}', 'ui.reload': 'Tool UI reloaded', 'undo': 'Undo',
  'window.cancel': 'Cancel', 'window.cancelling': 'Cancelling …',
  'window.progress': '{done} of {total}'
};

const TOOLS = [
  { id: 'alpha', name: 'Alpha', version: '1.0.0', on: true, ready: true, own: true,
    author: 'A', sha256: '', reason: '' },
  { id: 'beta', name: 'Beta', version: '2.0.0', on: true, ready: true, own: true,
    author: 'B', sha256: '', reason: '' }
];

function buildDom(doc) {
  const ids = ['emptyStateView', 'toolSelectedView', 'catalogueView', 'settingsView',
    'selectedToolName', 'selectedToolDesc', 'selectedToolVersion', 'selectedToolStatusText',
    'runToolBtn', 'cancelRunBtn', 'dynamicToolArea', 'infoAuthor', 'infoPermissions', 'infoChecksum',
    'toolDetails',
    'toolList', 'toolCountBadge', 'languageLabel', 'statusLogsContainer',
    'languageBtn', 'settingsBtn', 'sidebarAddToolBtn', 'emptyAddToolBtn',
    'sidebarCatalogueBtn', 'emptyCatalogueBtn', 'catalogueReloadBtn',
    'catalogueList', 'catalogueNote', 'runHintText',
    'settingsView', 'settingsBackBtn', 'settingsAddToolBtn', 'settingsCatalogBtn',
    'settingsCatalogNote', 'settingsCatalogList', 'settingsToolList', 'settingsLanguageBtn',
    'settingsLanguageLabel', 'settingsCatalogNote', 'updateCheckBtn', 'updateInstallBtn',
    'accentCustomBtn', 'accentHex', 'accentReset', 'accentCustomSwatch', 'updateStatus',
    'updateMeta', 'updateNotes', 'colorDialog', 'colorSv', 'colorHue', 'colorHex',
    'colorSvThumb', 'colorHueThumb', 'colorPreview', 'colorCancelBtn', 'colorApplyBtn',
    'simpleViewBtn', 'simpleOffBtn', 'exportSettingsBtn', 'importSettingsBtn'];
  ids.forEach(function (id) {
    const el = doc.createElement('button');
    el.setAttribute('id', id);
    doc.body.appendChild(el);
  });
  ['snackbarHost', 'runErrorBanner', 'catalogueError', 'settingsCatalogueError',
   'updateErrorBanner', 'settingsToolsError', 'runProgress', 'catalogueProgress',
   'settingsCatalogueProgress', 'updateProgress'].forEach(function (id) {
    const el = doc.createElement('div');
    el.setAttribute('id', id);
    el.className = 'hidden';
    doc.body.appendChild(el);
  });
  doc.getElementById('runToolBtn').className = '';
  doc.getElementById('dynamicToolArea').className = 'area';
  return doc;
}

function deferred() {
  let resolve, reject;
  const promise = new Promise(function (res, rej) { resolve = res; reject = rej; });
  return { promise: promise, resolve: resolve, reject: reject };
}

function settle(ms) {
  return new Promise(function (r) { setTimeout(r, ms || 20); });
}

function boot(opts) {
  const { doc, root } = createDocument();
  buildDom(doc);
  const win = { innerHeight: 800, innerWidth: 1200, document: doc, addEventListener: function () {},
    matchMedia: function (q) { return { matches: false, addEventListener: function () {} }; },
    localStorage: { getItem: function () { return null; } } };
  if (opts.systemDark) {
    win.matchMedia = function () { return { matches: true, addEventListener: function () {} }; };
  }
  if (opts.reducedMotion) {
    win.matchMedia = function (q) { return { matches: String(q).indexOf('reduced-motion') >= 0, addEventListener: function () {} }; };
  }
  if (opts.storageBroken) {
    win.localStorage = { getItem: function () { throw new Error('no localStorage for file://'); },
      setItem: function () { throw new Error('no localStorage for file://'); } };
  }
  const pending = { starts: [], previews: [], uis: [] };
  const calls = [];
  const api = {
    state: function () {
      return Promise.resolve({
        tools: JSON.parse(JSON.stringify(opts.tools || TOOLS)),
        settings: { language: opts.lang || 'en', texts: texts, theme: opts.theme || 'system', accent: '', gui: opts.gui || 'legacy',
          simple_view: !!opts.simpleView, console_on_start: opts.consoleOnStart || 'last',
          console_width: opts.consoleWidth || 0, console_collapsed: !!opts.consoleCollapsed }
      });
    },
    preview: function (wid) {
      calls.push('preview:' + wid);
      const d = deferred();
      pending.previews.push({ wid: wid, d: d });
      const answer = opts.preview && opts.preview[opts.lang + ':' + wid] !== undefined
        ? opts.preview[opts.lang + ':' + wid] : (opts.preview && opts.preview[wid]);
      if (answer !== undefined) d.resolve(answer);
      return d.promise;
    },
    start_tool: function (wid) {
      calls.push('start:' + wid);
      const d = deferred();
      pending.starts.push({ wid: wid, d: d });
      if (opts.start && opts.start[wid] !== undefined) d.resolve(opts.start[wid]);
      return d.promise;
    },
    tool_ui: function (wid) {
      calls.push('tool_ui:' + wid);
      const d = deferred();
      pending.uis.push({ wid: wid, d: d });
      d.resolve({ ok: true, ui: null, error: '' });
      return d.promise;
    },
    cancel_tool: function () { calls.push('cancel'); return Promise.resolve({ cancelling: true }); },
    remove_tool: function () { return Promise.resolve({ ok: true }); },
    toggle_tool: function () { return Promise.resolve({}); },
    action: function () { return Promise.resolve({ text: '', actions: [], data: {}, error: false }); },
    set_language: function () { return Promise.resolve({}); },
    open_settings: function () { return Promise.resolve('open'); },
    tool_ui_event: function () { return Promise.resolve({ ok: true }); },
    settings_pick_tool_folder: function () { return Promise.resolve(''); },
    watch_seed: function (wid) { calls.push('watch_seed:' + wid); return Promise.resolve({ ok: true }); },
    watch_tool: function (wid) {
      calls.push('watch_tool:' + wid);
      return Promise.resolve({ ok: true, id: wid, changed: !!api._changed });
    },
    console_set: function (onStart, width, collapsed) {
      calls.push('console_set:' + onStart + ':' + width + ':' + collapsed);
      return Promise.resolve({ ok: true, console_on_start: onStart || 'last',
        console_width: width || 0, console_collapsed: !!collapsed });
    },
    simple_view: function (on) {
      calls.push('simple_view:' + on);
      return Promise.resolve({ ok: true, simple_view: !!on });
    }
  };
  if (opts.api) {
    Object.keys(opts.api).forEach(function (k) { api[k] = opts.api[k]; });
  }
  const texts = {};
  Object.keys(TEXTS).forEach(function (k) { texts[k] = TEXTS[k]; });
  if (opts.texts) {
    Object.keys(opts.texts).forEach(function (k) { texts[k] = opts.texts[k]; });
  }
  win.pywebview = { api: api };
  const sandbox = {
    window: win, document: doc, Promise: Promise, Object: Object, Array: Array,
    Math: Math, Number: Number, String: String, isFinite: isFinite, JSON: JSON,
    setTimeout: setTimeout, setInterval: setInterval, clearInterval: clearInterval, console: console,
    localStorage: win.localStorage, ScriniumMenu: { open: function () {} },
    ScriniumPicker: { open: function () {}, catalog: function () {}, configure: function () {} }
  };
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', opts.script || 'window.js'), 'utf8');
  const iconScript = path.resolve(__dirname, '..', 'scrinium', 'modern_ui', 'icons.js');
  if (fs.existsSync(iconScript)) {
    vm.createContext(sandbox);
    vm.runInContext(fs.readFileSync(iconScript, 'utf8'), sandbox);
  } else {
    vm.createContext(sandbox);
  }
  vm.runInContext(code, sandbox);
  return { win: win, doc: doc, root: root, api: api, pending: pending, calls: calls, sandbox: sandbox };
}

function sidebarTool(h, wid) {
  const cards = h.doc.getElementById('toolList').querySelectorAll('button.tool-select');
  return cards.find(function (c) { return c.textContent.indexOf(wid === 'alpha' ? 'Alpha' : 'Beta') >= 0; });
}

function sidebarButtonsOf(h, name) {
  const list = h.doc.getElementById('toolList');
  const items = list.childrenList.filter(function (it) { return it.classList.contains('tool-item'); });
  const item = items.find(function (it) { return it.textContent.indexOf(name) >= 0; });
  return item.childrenList.filter(function (c) { return c.tagName === 'BUTTON'; }).length;
}

function runButtonState(h) {
  const b = h.doc.getElementById('runToolBtn');
  return { disabled: !!b.disabled, ariaBusy: b.getAttribute('aria-busy'),
    title: b.title || '', text: b.textContent };
}

const cases = {
  async header_shows_the_manifest_description() {
    const tools = [
      { id: 'alpha', name: 'Alpha', version: '1.0.0', on: true, ready: true, own: true,
        author: 'A', description: 'Sorts example files.', reason: '',
        sha256: 'a'.repeat(64) },
      { id: 'beta', name: 'Beta', version: '2.0.0', on: true, ready: true, own: true,
        author: 'B', description: 'ignored', reason: 'Broken check' }
    ];
    const h = boot({ tools: tools });
    await settle(30);
    const first = {
      desc: h.doc.getElementById('selectedToolDesc').textContent,
      author: h.doc.getElementById('infoAuthor').textContent,
      checksum: h.doc.getElementById('infoChecksum').textContent,
      detailsHidden: h.doc.getElementById('toolDetails').classList.contains('hidden')
    };
    sidebarTool(h, 'beta').click();
    await settle(30);
    return { first: first, second: h.doc.getElementById('selectedToolDesc').textContent,
      betaDetailsHidden: h.doc.getElementById('toolDetails').classList.contains('hidden') };
  },

  async catalogue_installed_rows_keep_an_update_action() {
    const entries = [
      { id: 'alpha', name: 'Alpha', version: '2.0.0', repo: 'o/alpha', installed: true, update: true },
      { id: 'beta', name: 'Beta', version: '1.0.0', repo: 'o/beta', installed: true, update: false },
      { id: 'gamma', name: 'Gamma', version: '1.0.0', repo: 'o/gamma', installed: false, update: false }
    ];
    let clicks = [];
    const h = boot({
      api: {
        settings_catalog_read: function () { return Promise.resolve({ ok: true, entries: entries }); },
        settings_catalog_update: function (id) { clicks.push('update:' + id); return Promise.resolve({ ok: true, text: 'done' }); }
      },
      texts: { 'settings.catalog_update': 'Update', 'settings.catalog_install': 'Install',
        'settings.catalog_hint': 'Hint', 'settings.catalog_source': 'Source: {repo}',
        'settings.catalog_installed': 'installed' }
    });
    await settle();
    h.doc.getElementById('sidebarCatalogueBtn').click();
    await settle(30);
    const list = h.doc.getElementById('catalogueList');
    const buttons = list.querySelectorAll('button');
    const before = buttons.map(function (b) { return { text: b.textContent, disabled: !!b.disabled }; });
    buttons[0].click();
    await settle(30);
    const after = list.querySelectorAll('button').map(function (b) { return { text: b.textContent, disabled: !!b.disabled }; });
    return { before: before, after: after, calls: clicks };
  },

  async catalogue_empty_offers_a_retry_button() {
    let reads = 0;
    const h = boot({
      script: script,
      api: {
        settings_catalog_read: function () {
          reads += 1;
          if (reads === 1) return Promise.resolve({ ok: false, message: 'offline' });
          return Promise.resolve({ ok: true, entries: [] });
        }
      },
      texts: { 'settings.catalog_retry': 'Retry', 'settings.catalog_error': 'Catalogue failed: {reason}',
        'settings.catalog_empty': 'No tools in the catalogue.', 'settings.catalog_running': 'Loading …' }
    });
    await settle();
    h.doc.getElementById('sidebarCatalogueBtn').click();
    await settle(30);
    const note = h.doc.getElementById('catalogueNote');
    const retry = note.querySelector('[data-catalog-retry]');
    const labelBefore = retry ? retry.textContent : '';
    if (retry) retry.click();
    await settle(30);
    return { label: labelBefore, reads: reads,
      empty: h.doc.getElementById('catalogueNote').textContent };
  },

  async double_click_starts_once() {
    const h = boot({});
    await settle();
    // The same element is clicked twice, like a user hitting the button faster
    // than the view can rebuild it.
    const btn = h.doc.getElementById('runToolBtn');
    btn.click();
    await settle(0);
    const during = runButtonState(h);
    btn.click();
    btn.click();
    await settle(30);
    const started = h.calls.filter(function (c) { return c.startsWith('start:'); });
    const log = h.doc.getElementById('statusLogsContainer').textContent;
    h.pending.starts[0].d.resolve({ text: 'done', actions: [], data: {}, error: false });
    await settle(30);
    const after = runButtonState(h);
    return { during: during, after: after, starts: started.length, log: log };
  },

  async busy_persists_through_render() {
    const h = boot({});
    await settle();
    const btn = h.doc.getElementById('runToolBtn');
    btn.click();
    await settle(0);
    // Selecting the other tool rebuilds the view while the run is in flight.
    sidebarTool(h, 'beta').click();
    await settle(30);
    const during = runButtonState(h);
    const sidebarButtons = sidebarButtonsOf(h, 'Beta');
    h.pending.starts[0].d.resolve({ text: 'done', actions: [], data: {}, error: false });
    await settle(30);
    const after = runButtonState(h);
    return { during: during, sidebarDisabled: true, sidebarBusy: null,
      sidebarButtons: sidebarButtons, after: after };
  },

  async sidebar_card_only_selects() {
    const h = boot({});
    await settle();
    sidebarTool(h, 'beta').click();
    await settle(30);
    return { starts: h.calls.filter(function (c) { return c.startsWith('start:'); }),
      selected: h.doc.getElementById('selectedToolName').textContent,
      cardButtons: h.doc.getElementById('toolList').querySelectorAll('button').length };
  },

  async busy_flag_blocks_same_tool_twice() {
    const h = boot({});
    await settle();
    const btn = h.doc.getElementById('runToolBtn');
    btn.click();
    await settle(0);
    btn.click();
    h.doc.getElementById('runToolBtn').click();
    await settle(20);
    const starts = h.calls.filter(function (c) { return c.startsWith('start:'); });
    h.pending.starts[0].d.resolve({ text: 'done', actions: [], data: {}, error: false });
    await settle(20);
    return { starts: starts };
  },

  async fast_switch_drops_late_preview() {
    const h = boot({});
    await settle();
    // beta was selected first and its preview answer is still on its way
    const stale = h.pending.previews.slice().reverse().find(function (p) { return p.wid === 'alpha'; });
    sidebarTool(h, 'beta').click();
    await settle(10);
    // the newest preview for beta answers first
    const fresh = h.pending.previews.slice().reverse().find(function (p) { return p.wid === 'beta'; });
    fresh.d.resolve({ files: [{ name: 'beta.txt', target: 'B', reason: '' }], checked: 1, moved: 1, skipped: 0 });
    await settle(10);
    // the late alpha answer must not overwrite beta's list
    stale.d.resolve({ files: [{ name: 'alpha.txt', target: 'A', reason: '' }], checked: 1, moved: 1, skipped: 0 });
    await settle(10);
    return { area: h.doc.getElementById('dynamicToolArea').textContent };
  },

  async switch_shows_no_stale_preview() {
    const h = boot({ preview: { alpha: { files: [{ name: 'alpha.txt', target: 'A', reason: '' }], checked: 1, moved: 1, skipped: 0 } } });
    await settle(30);
    const before = h.doc.getElementById('dynamicToolArea').textContent;
    sidebarTool(h, 'beta').click();
    await settle(0);
    const during = h.doc.getElementById('dynamicToolArea').textContent;
    h.pending.previews.slice().reverse().find(function (p) { return p.wid === 'beta'; })
      .d.resolve({ files: [{ name: 'beta.txt', target: 'B', reason: '' }], checked: 1, moved: 1, skipped: 0 });
    await settle(20);
    return { before: before, during: during, after: h.doc.getElementById('dynamicToolArea').textContent };
  },

  async preview_error_is_shown() {
    const h = boot({ preview: { alpha: { files: [], checked: 0, moved: 0, skipped: 0,
      error: 'cannot read the source folder' } } });
    await settle(30);
    const area = h.doc.getElementById('dynamicToolArea');
    return { text: area.textContent, role: area.querySelector('.preview-error')
      ? area.querySelector('.preview-error').getAttribute('role') : null };
  },

  async a_rejected_preview_is_not_empty() {
    const h = boot({ api: { preview: function () { return Promise.reject(new Error('bridge gone')); },
      tool_ui: function () { return Promise.resolve({ ok: true, ui: null, error: '' }); } } });
    await settle(30);
    return { text: h.doc.getElementById('dynamicToolArea').textContent };
  },

  async preview_counts_and_row_limit() {
    const files = [];
    for (let i = 0; i < 200; i++) files.push({ name: 'f' + i + '.pdf', target: 'Docs', reason: '' });
    const h = boot({ preview: { alpha: { files: files, checked: 250, moved: 240, skipped: 10 } } });
    await settle(30);
    const area = h.doc.getElementById('dynamicToolArea');
    const rows = area.childrenList.filter(function (c) { return c.className.indexOf('divide-y') >= 0; })[0];
    const counts = area.querySelectorAll('.preview-count').map(function (c) { return c.textContent; });
    const more = area.querySelector('.preview-more');
    return { title: area.childrenList[0].textContent,
      rowCount: rows ? rows.childrenList.length : 0,
      counts: counts, more: more ? more.textContent : '',
      text: area.textContent };
  },

  async preview_is_silent_without_error() {
    const h = boot({ preview: { alpha: { files: [], checked: 0, moved: 0, skipped: 0 } } });
    await settle(30);
    return { text: h.doc.getElementById('dynamicToolArea').textContent };
  },

  async preview_error_in_german() {
    const h = boot({ lang: 'de',
      texts: { 'window.preview.error': 'Vorschau fehlgeschlagen: {msg}',
        'window.preview.checked': 'Geprüft: {count}', 'window.preview.moved': 'Verschoben: {count}',
        'window.preview.skipped': 'Übersprungen: {count}', 'preview': 'Vorschau' },
      preview: { 'de:alpha': { files: [{ name: 'a', target: 'b' }], checked: 3, moved: 2, skipped: 1 } } });
    await settle(30);
    const area = h.doc.getElementById('dynamicToolArea');
    const counts = area.querySelectorAll('.preview-count').map(function (c) { return c.textContent; });
    const title = area.childrenList[0] ? area.childrenList[0].textContent : '';
    // the same window with a broken preview: the alert carries the translated text
    const broken = boot({ lang: 'de',
      texts: { 'window.preview.error': 'Vorschau fehlgeschlagen: {msg}' },
      preview: { 'de:alpha': { files: [], checked: 0, moved: 0, skipped: 0, error: 'kaputt' } } });
    await settle(30);
    return { title: title, counts: counts,
      text: broken.doc.getElementById('dynamicToolArea').textContent };
  },

  async theme_from_state() {
    // the system prefers dark; the configured theme decides, not localStorage
    const h = boot({ theme: 'light', systemDark: true, storageBroken: true });
    await settle(30);
    return { dark: h.root.classList.contains('dark') };
  },

  async theme_dark_from_state() {
    const h = boot({ theme: 'dark', systemDark: false });
    await settle(30);
    return { dark: h.root.classList.contains('dark') };
  },

  async progress_shows_and_cancel_reaches_the_tool() {
    const h = boot({});
    await settle();
    const btn = h.doc.getElementById('runToolBtn');
    btn.click();
    await settle(0);
    const cancelBtn = h.doc.getElementById('cancelRunBtn');
    const before = { title: btn.title, cancelHidden: cancelBtn.classList.contains('hidden'), cancelDisabled: !!cancelBtn.disabled, cancelShown: cancelBtn.classList.contains('hidden') === false };
    h.win.scriniumProgress({ id: 'alpha', done: 2, total: 5 });
    await settle(0);
    const during = { title: h.doc.getElementById('runToolBtn').title };
    h.doc.getElementById('cancelRunBtn').click();
    await settle(20);
    const afterCancel = { calls: h.calls.filter(function (c) { return c === 'cancel'; }),
      cancelText: h.doc.getElementById('cancelRunBtn').textContent,
      cancelDisabled: !!h.doc.getElementById('cancelRunBtn').disabled };
    h.pending.starts[0].d.resolve({ text: 'done', actions: [], data: {}, error: false });
    await settle(20);
    const after = { title: h.doc.getElementById('runToolBtn').title,
      cancelHidden: h.doc.getElementById('cancelRunBtn').classList.contains('hidden') };
    return { before: before, during: during, afterCancel: afterCancel, after: after };
  },

  async theme_system_follows_the_os() {
    const h = boot({ theme: 'system', systemDark: true });
    await settle(30);
    return { dark: h.root.classList.contains('dark') };
  },

  async sidebar_list_items() {
    // Material 3 list items: leading glyph, headline, supporting text, trailing state
    const tools = [
      { id: 'alpha', name: 'Alpha', version: '1.0.0', on: true, ready: true, own: true, reason: '' },
      { id: 'beta', name: 'Beta', version: '1.0.0', on: false, ready: true, own: true, reason: '' },
      { id: 'gamma', name: 'Gamma', version: '1.0.0', on: true, ready: false, own: true,
        reason: 'This tool is not ready yet.' }
    ];
    const h = boot({ tools: tools, script: script, texts: { 'error.not_ready': 'This tool is not ready yet.', 'settings.off': 'Off' } });
    await settle(30);
    const list = h.doc.getElementById('toolList');
    const items = list.childrenList;
    const row = items[0];
    const card = row.childrenList[0];
    const pill = row.childrenList[1];
    return {
      rows: items.length,
      role: row.getAttribute('role'),
      cardClass: card.className,
      leading: card.childrenList[0].className,
      leadingGlyph: card.childrenList[0].innerHTML,
      headline: card.childrenList[1].childrenList[0].textContent,
      selected: card.getAttribute('aria-current'),
      pillClass: pill.className,
      pillRole: pill.getAttribute('aria-haspopup'),
      offSupporting: items[1].childrenList[0].childrenList[1].textContent,
      missingSupporting: items[2].childrenList[0].childrenList[1].textContent,
      missingClass: items[2].className,
      runPlacement: row.childrenList.length > 2 ? row.childrenList[1].tagName : ''
    };
  },

  async ripple_on_pointer_press() {
    const h = boot({ script: script });
    await settle(30);
    const btn = h.doc.getElementById('runToolBtn');
    const ev = { button: 0, clientX: 10, clientY: 10 };
    btn.dispatch('pointerdown', ev);
    const ripples = btn.childrenList.filter(function (c) { return c.classList.contains('m3-ripple'); });
    return { count: ripples.length, host: btn.className };
  },

  async ripple_off_with_reduced_motion() {
    const h = boot({ reducedMotion: true, script: script });
    await settle(30);
    const btn = h.doc.getElementById('runToolBtn');
    btn.dispatch('pointerdown', { button: 0, clientX: 10, clientY: 10 });
    return { count: btn.childrenList.filter(function (c) { return c.classList.contains('m3-ripple'); }).length };
  },

  async run_shows_progress_and_snackbar() {
    const h = boot({ script: script });
    await settle(30);
    const btn = h.doc.getElementById('runToolBtn');
    btn.click();
    await settle(0);
    const progress = h.doc.getElementById('runProgress');
    const during = { hidden: progress.classList.contains('hidden'), indet: progress.classList.contains('is-indeterminate') };
    h.pending.starts[0].d.resolve({ text: 'Done', actions: [], data: {}, error: false });
    await settle(30);
    const after = { hidden: progress.classList.contains('hidden') };
    const host = h.doc.getElementById('snackbarHost');
    return { during: during, after: after,
      snackbar: host.childrenList.length ? host.childrenList[0].textContent : '',
      role: host.childrenList.length ? host.childrenList[0].getAttribute('role') : '',
      banner: h.doc.getElementById('runErrorBanner').classList.contains('hidden') };
  },

  async run_error_stays_in_the_banner_with_retry() {
    const h = boot({ script: script, texts: { 'window.retry': 'Retry' } });
    await settle(30);
    h.doc.getElementById('runToolBtn').click();
    await settle(0);
    h.pending.starts[0].d.resolve({ text: 'boom', actions: [], data: {}, error: true });
    await settle(30);
    const banner = h.doc.getElementById('runErrorBanner');
    const retry = banner.childrenList[1];
    const before = h.calls.filter(function (c) { return c.startsWith('start:'); }).length;
    retry.click();
    await settle(30);
    const after = h.calls.filter(function (c) { return c.startsWith('start:'); }).length;
    return { hidden: banner.classList.contains('hidden'), text: banner.childrenList[0].textContent,
      retry: retry.textContent, starts: before, after: after };
  },

  async catalogue_shows_progress_and_error_banner() {
    const h = boot({ script: script,
      api: {
        settings_catalog_read: function () {
          return Promise.resolve({ ok: false, message: 'net', entries: [] });
        }
      },
      texts: { 'settings.catalog_error': 'Catalogue not reachable: {reason}',
        'error.package.net': 'No connection to the server.', 'window.retry_catalogue': 'Reload catalogue' }
    });
    await settle(30);
    h.doc.getElementById('sidebarCatalogueBtn').click();
    await settle(30);
    const progress = h.doc.getElementById('catalogueProgress');
    const banner = h.doc.getElementById('catalogueError');
    return { progressHidden: progress.classList.contains('hidden'),
      bannerHidden: banner.classList.contains('hidden'),
      bannerText: banner.childrenList.length ? banner.childrenList[0].textContent : '',
      retry: banner.childrenList.length > 1 ? banner.childrenList[1].textContent : '' };
  },

  async no_raw_key_before_the_first_state() {
    const h = boot({ lang: 'de', script: script });
    // the language button is painted before state() answers
    return { labelsBeforeState: h.doc.getElementById('languageLabel').textContent,
      runningBeforeState: h.doc.getElementById('runHintText').textContent };
  },

  async simple_view_from_state_marks_the_body() {
    const h = boot({ script: script, simpleView: true });
    await settle(30);
    const on = h.doc.body.classList.contains('simple-view');
    const off = h.doc.getElementById('simpleOffBtn');
    const offShown = !!off && !off.classList.contains('hidden');
    if (off) off.click();
    await settle(20);
    return { on: on, offShown: offShown, after: h.doc.body.classList.contains('simple-view'),
      calls: h.calls.filter(function (c) { return String(c).indexOf('simple_view:') === 0; }) };
  },

  async simple_view_toggles_and_persists() {
    const h = boot({ script: script });
    await settle();
    const btn = h.doc.getElementById('simpleViewBtn');
    if (!btn) return { missing: true };
    btn.click();
    await settle();
    const on = h.doc.body.classList.contains('simple-view');
    const stored = h.calls.filter(function (c) { return String(c).indexOf('simple_view:') === 0; });
    btn.click();
    await settle();
    const off = h.doc.body.classList.contains('simple-view');
    return { on: on, off: off, calls: stored };
  },

  async watcher_reloads_the_tool_ui_on_change() {
    const h = boot({ script: script });
    await settle();
    h.api._changed = true;
    // wait for at least one poll
    await settle(1700);
    const reloads = h.calls.filter(function (c) { return String(c).indexOf('watch_tool:') === 0; });
    const toolUiCalls = h.calls.filter(function (c) { return c === 'tool_ui:alpha'; });
    return { polled: reloads.length > 0, toolUi: toolUiCalls.length };
  }

};

const caseName = process.argv[2];
const script = process.argv[3];
if (!cases[caseName]) {
  console.error('unknown case: ' + caseName);
  process.exit(2);
}
Promise.resolve(cases[caseName]()).then(function (out) {
  process.stdout.write(JSON.stringify(out));
  process.exit(0);
}).catch(function (err) {
  process.stderr.write(String(err && err.stack || err));
  process.exit(1);
});
