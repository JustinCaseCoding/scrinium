// Drives scrinium/settings.js in a throwaway DOM: one row per tool, a confirm
// dialog before removal and a refresh after toggles and language changes.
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
    this.id = '';
    this.title = '';
  }
  get childNodes() { return this.childrenList; }
  get firstChild() { return this.childrenList[0] || null; }
  get lastChild() { return this.childrenList[this.childrenList.length - 1] || null; }
  set innerHTML(v) { if (v === '') { this.childrenList = []; this._text = ''; } }
  get innerHTML() { return this._text; }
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
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  click() {
    if (this.disabled) return;
    if (typeof this.onclick === 'function') this.onclick({ target: this, stopPropagation: function () {} });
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
  _walk(out) {
    this.childrenList.forEach(function (c) { out.push(c); c._walk(out); });
    return out;
  }
  querySelectorAll(sel) {
    return this._walk([]).filter(function (n) {
      return sel.split(',').map(function (s) { return s.trim(); }).some(function (p) { return simple(n, p); });
    });
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function simple(node, sel) {
  if (!node || !node.tagName) return false;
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
    getElementById: function (id) { return root._walk([]).find(function (n) { return n.id === id; }) || null; },
    querySelector: function (sel) { return root.querySelector(sel); },
    querySelectorAll: function (sel) { return root.querySelectorAll(sel); },
    body: root,
    documentElement: root,
    readyState: 'complete',
    activeElement: null,
    addEventListener: function () {},
    title: ''
  };
  return { doc, root };
}

const TEXTS = {
  'settings.title': 'Settings', 'settings.tools': 'Tools', 'settings.language': 'Language',
  'settings.active': 'On', 'settings.off': 'Off', 'settings.remove': 'Remove',
  'settings.remove_title': 'Remove this tool?',
  'settings.remove_text': '{name} will be removed.',
  'settings.cancel': 'Cancel', 'settings.back': 'Back',
  'settings.update_never': 'never', 'settings.update_installed': 'Installed {version}',
  'settings.update_check': 'Check', 'settings.update_install': 'Install update',
  'settings.update_failed': 'Update failed: {reason}'
};

function deferred() {
  let resolve, reject;
  const promise = new Promise(function (res, rej) { resolve = res; reject = rej; });
  return { promise: promise, resolve: resolve, reject: reject };
}

function settle(ms) { return new Promise(function (r) { setTimeout(r, ms || 20); }); }

function boot(opts) {
  const { doc, root } = createDocument();
  const header = doc.createElement('header');
  const h1 = doc.createElement('h1');
  h1.setAttribute('id', 'settingsTitle');
  header.appendChild(h1);
  doc.body.appendChild(header);
  ['settingsToolList', 'settingsCatalogList', 'settingsCatalogNote', 'settingsLanguageLabel',
    'settingsUpdateStatus', 'updateStatus', 'updateMeta', 'updateNotes', 'updateCheckBtn',
    'updateInstallBtn', 'settingsCloseBtn', 'settingsLanguageBtn', 'settingsAddToolBtn',
    'settingsCatalogBtn', 'generalHeading', 'toolMgmtHeading'].forEach(function (id) {
    const el = doc.createElement('div');
    el.setAttribute('id', id);
    doc.body.appendChild(el);
  });
  const win = { addEventListener: function () {}, matchMedia: function () { return { matches: false, addEventListener: function () {} }; },
    localStorage: { getItem: function () { return null; }, setItem: function () {} } };
  const calls = [];
  const data = opts.data || {};
  const api = {
    settings_read: function () { calls.push('read'); return Promise.resolve(JSON.parse(JSON.stringify(data))); },
    toggle_tool: function (id, on) { calls.push('toggle:' + id + ':' + on); return Promise.resolve({}); },
    settings_remove_tool: function (path) { calls.push('remove:' + path); return Promise.resolve({ ok: true }); },
    settings_set_language: function (lang) { calls.push('lang:' + lang); data.language = lang; return Promise.resolve({}); },
    settings_set_gui: function () { return Promise.resolve({}); },
    settings_set_theme: function () { return Promise.resolve({}); },
    close_settings: function () { calls.push('close'); return Promise.resolve('closed'); },
    update_check: function () { return Promise.resolve({ ok: true }); },
    update_install: function () { return Promise.resolve({ ok: true }); },
    package_details: function () { return Promise.resolve({ ok: true }); }
  };
  if (opts.api) Object.keys(opts.api).forEach(function (k) { api[k] = opts.api[k]; });
  win.pywebview = { api: api };
  const sandbox = {
    window: win, document: doc, Promise: Promise, Object: Object, Array: Array,
    Math: Math, Number: Number, String: String, JSON: JSON,
    setTimeout: setTimeout, setInterval: setInterval, clearInterval: clearInterval, console: console,
    localStorage: win.localStorage, ScriniumMenu: { open: function () {} },
    ScriniumPicker: { open: function () {}, catalog: function () {}, configure: function () {} }
  };
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', 'settings.js'), 'utf8');
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return { win: win, doc: doc, root: root, api: api, data: data, calls: calls, sandbox: sandbox };
}

function rows(h) {
  return h.doc.getElementById('settingsToolList').childrenList.map(function (row) {
    const buttons = row.querySelectorAll('button');
    return { text: row.textContent, buttons: buttons.map(function (b) { return { text: b.textContent, pressed: b.getAttribute('aria-pressed'), cls: b.className }; }) };
  });
}

function confirmBox(h) {
  return h.doc.querySelector('[role="alertdialog"]');
}

const cases = {
  async one_row_per_tool_with_toggle_and_confirmed_remove() {
    const h = boot({ data: {
      language: 'en', gui: 'legacy', theme: 'system', version: '1.0.0',
      tools: [{ id: 'alpha', name: 'Alpha', path: '/cfg/tools/alpha', on: true }],
      own_tools: [{ path: '/cfg/tools/alpha', name: 'alpha', source: 'user' }],
      texts: TEXTS
    } });
    await settle(30);
    const before = rows(h);
    const rm = h.doc.getElementById('settingsToolList').querySelectorAll('button').find(function (b) { return b.textContent === 'Remove'; });
    if (!rm) return { missing: true, before: before, calls: h.calls, list: h.doc.getElementById('settingsToolList').className };
    rm.click();
    await settle(10);
    const box = confirmBox(h);
    const shown = box ? box.getAttribute('role') : null;
    const notRemovedYet = h.calls.filter(function (c) { return c.startsWith('remove:'); });
    const ok = box ? box.querySelectorAll('button').find(function (b) { return b.textContent === 'Remove'; }) : null;
    const cancel = box ? box.querySelectorAll('button').find(function (b) { return b.textContent === 'Cancel'; }) : null;
    let cancelled = 'none';
    if (cancel) { cancel.click(); await settle(10); cancelled = confirmBox(h) ? 'still-open' : 'closed'; }
    rm.click();
    await settle(10);
    const box2 = confirmBox(h);
    if (box2) box2.querySelectorAll('button').find(function (b) { return b.textContent === 'Remove'; }).click();
    await settle(30);
    const after = h.calls.filter(function (c) { return c.startsWith('remove:'); });
    return { before: before, shown: shown, notRemovedYet: notRemovedYet, cancelled: cancelled,
      after: after, boxAfter: confirmBox(h) ? 'open' : 'closed' };
  },

  async toggle_marks_pressed_state() {
    const h = boot({ data: {
      language: 'en', gui: 'legacy', theme: 'system', version: '1.0.0',
      tools: [{ id: 'alpha', name: 'Alpha', path: '/cfg/tools/alpha', on: true },
              { id: 'beta', name: 'Beta', path: '/cfg/tools/beta', on: false }],
      own_tools: [],
      texts: TEXTS
    } });
    await settle(30);
    const buttons = h.doc.getElementById('settingsToolList').querySelectorAll('button');
    buttons[0].click();
    await settle(30);
    return { calls: h.calls, pressed: buttons.map(function (b) { return b.getAttribute('aria-pressed'); }) };
  },

  async language_switch_reloads_the_page() {
    const h = boot({ data: { language: 'en', gui: 'legacy', theme: 'system', version: '1.0.0',
      tools: [], own_tools: [], texts: TEXTS } });
    await settle(30);
    let picked = null;
    h.sandbox.ScriniumMenu = { open: function (_anchor, items, current, cb) { picked = { current: current }; cb('de'); } };
    // rebind uses the sandbox closure's ScriniumMenu via global lookup at call time
    const btn = h.doc.getElementById('settingsLanguageBtn');
    btn.click();
    await settle(30);
    return { picked: picked, calls: h.calls, lang: h.doc.documentElement.lang };
  }
};

const caseName = process.argv[2];
if (!cases[caseName]) { console.error('unknown case: ' + caseName); process.exit(2); }
Promise.resolve(cases[caseName]()).then(function (out) {
  process.stdout.write(JSON.stringify(out));
}).catch(function (err) {
  process.stderr.write(String(err && err.stack || err));
  process.exit(1);
});
