// Drives scrinium/picker.js in a throwaway DOM: dialog, focus, selection.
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
    this.open = false;
  }
  get children() { return this.childrenList; }
  get childNodes() { return this.childrenList; }
  get firstChild() { return this.childrenList[0] || null; }
  get lastChild() { return this.childrenList[this.childrenList.length - 1] || null; }
  set innerHTML(v) { if (v === '') { this.childrenList = []; this._text = ''; } }
  get innerHTML() { return this._text; }
  set textContent(v) { this._text = String(v); this.childrenList = []; }
  get textContent() { return this._text; }
  appendChild(child) {
    if (child.parentNode) {
      const i = child.parentNode.childrenList.indexOf(child);
      if (i >= 0) child.parentNode.childrenList.splice(i, 1);
    }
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
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  dispatch(name, ev) {
    (this.listeners[name] || []).forEach(function (fn) { fn(ev || { target: this }); });
  }
  click() {
    if (typeof this.onclick === 'function') this.onclick({ target: this, stopPropagation: function () {} });
    this.dispatch('click', { target: this });
  }
  getBoundingClientRect() { return { left: 10, top: 10, right: 90, bottom: 34, width: 80, height: 24 }; }
  showModal() { this.open = true; }
  close() { this.open = false; }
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
    return this._walk([]).filter(function (n) { return nodeMatches(n, sel); });
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function nodeMatches(node, sel) {
  return sel.split(',').some(function (part) {
    part = part.trim();
    if (part === '*') return true;
    const attrs = [...part.matchAll(/\[([^\]=]+)(?:="([^"]*)")?\]/g)];
    part = part.replace(/\[[^\]]*\]/g, '');
    const idMatch = part.match(/#([A-Za-z0-9_-]+)/);
    const cls = part.split('.').slice(1);
    const tag = part.split('.')[0].split('#')[0].trim();
    if (tag && node.tagName !== tag.toUpperCase()) return false;
    if (idMatch && node.id !== idMatch[1]) return false;
    for (const c of cls) if (!node.classList.contains(c)) return false;
    for (const a of attrs) {
      const v = node.getAttribute(a[1]);
      if (v === null) return false;
      if (a[2] !== undefined && v !== a[2]) return false;
    }
    return true;
  });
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
    addEventListener: function (name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  };
  return { doc, root };
}

const TEXTS = {
  'picker.title': 'T', 'picker.hint': 'H', 'picker.up': 'U', 'picker.home': 'HM',
  'picker.cancel': 'C', 'picker.install': 'I', 'picker.empty': 'E', 'picker.open_hint': 'O',
  'picker.installing': 'W', 'picker.pick_first': 'P', 'settings.add_tool': 'A',
  'settings.catalog_installed': 'D',
  'confirm.install_title': 'Q', 'confirm.install_text': 'X',
  'confirm.install_warning': 'WARN', 'confirm.name': 'N', 'confirm.version': 'V',
  'confirm.author': 'AU', 'confirm.id': 'ID', 'confirm.source': 'S',
  'confirm.checksum': 'CS', 'confirm.pinned': 'P', 'confirm.unknown': '?',
  'confirm.install': 'GO', 'confirm.replace_title': 'RQ', 'confirm.replace_text': 'R',
  'confirm.replace': 'RG', 'confirm.cancel': 'CN'
};

function settle(ms) { return new Promise(function (r) { setTimeout(r, ms || 30); }); }


function menuFlow(doc, root, win, out) {
  const menu = win.ScriniumMenu;
  const anchor = doc.createElement('button');
  anchor.setAttribute('aria-expanded', 'false');
  root.appendChild(anchor);
  anchor.focus();
  const picked = [];
  const items = menu ? [
    menu.item('on', 'Active'), menu.item('off', 'Off'), menu.item('remove', 'Uninstall', 'item')
  ] : [];
  menu.open(anchor, items, 'off', function (v) { picked.push(v); }, 'Options');
  const popup = doc.body.querySelector('.scrinium-menu');
  const choices = popup ? popup.querySelectorAll('button') : [];
  out.menuRole = popup && popup.getAttribute('role');
  out.menuLabel = popup && popup.getAttribute('aria-label');
  out.anchorExpanded = anchor.getAttribute('aria-expanded');
  out.itemRoles = choices.map(function (b) { return b.getAttribute('role'); }).join(',');
  out.checked = choices.map(function (b) { return b.getAttribute('aria-checked'); }).join(',');
  out.selectedFocus = doc.activeElement && doc.activeElement.getAttribute('aria-checked');
  popup.onkeydown({ key: 'ArrowDown', preventDefault: function () {}, stopPropagation: function () {} });
  out.afterDown = doc.activeElement && doc.activeElement.querySelector('.scrinium-menu-label').textContent;
  popup.onkeydown({ key: 'ArrowDown', preventDefault: function () {}, stopPropagation: function () {} });
  out.afterSecondDown = doc.activeElement && doc.activeElement.querySelector('.scrinium-menu-label').textContent;
  popup.onkeydown({ key: 'Home', preventDefault: function () {}, stopPropagation: function () {} });
  out.afterHome = doc.activeElement && doc.activeElement.querySelector('.scrinium-menu-label').textContent;
  popup.onkeydown({ key: 'Escape', preventDefault: function () {}, stopPropagation: function () {} });
  out.menuClosed = !doc.body.querySelector('.scrinium-menu');
  out.focusBackToAnchor = doc.activeElement === anchor;
  out.anchorCollapsed = anchor.getAttribute('aria-expanded');
  out.picked = picked.join(',');
  return out;
}

function catalogFlow(picker, doc, root, win, calls, out) {
  // The catalogue path: ScriniumPicker.configure() supplies api/txt, then
  // catalog(entry) shows the confirm dialog and sends only after the click.
  const api = {
    settings_catalog_install: function (id, confirm) {
      calls.push('catalog:' + id + (confirm ? ':confirmed' : ''));
      return Promise.resolve({ ok: true });
    }
  };
  picker.configure({ api: api, txt: function (k) { return TEXTS[k] || k; } });
  const entry = { id: 'demo', name: 'Demo', version: '1.0.0',
                  author: 'Someone', repo: 'owner/toolrepo', update: true,
                  sha256: '0'.repeat(64), tag: 'v1.2.0' };
  picker.catalog(entry);
  const confirm = doc.getElementById('confirmOverlay');
  out.catalogConfirmShown = !!(confirm && confirm.classList.contains('open'));
  out.catalogTitle = doc.getElementById('confirmTitle').textContent;
  out.catalogWarning = confirm ? confirm.querySelector('.confirm-warning').textContent : '';
  out.catalogRows = confirm
    ? confirm.querySelectorAll('dt').map(function (dt) { return dt.textContent; }).join(',')
    : '';
  out.catalogInstallBeforeConfirm = calls.indexOf('catalog:demo') >= 0;
  const goBtn = doc.getElementById('confirmGoBtn');
  goBtn.click();
  return settle().then(function () {
    out.catalogClosed = !confirm.classList.contains('open');
    out.catalogCalls = calls.join(',');
    return replaceFlow(picker, doc, root, win, calls, out);
  });
}

function replaceFlow(picker, doc, root, win, calls, out) {
  // A tool that is already on disk: the first call is refused with
  // replace=true, the dialog re-opens with the replace wording.
  let tries = 0;
  const api = {
    settings_catalog_install: function (id, confirm) {
      calls.push('replace:' + id + ':' + !!confirm);
      tries += 1;
      if (tries === 1) {
        return Promise.resolve({ ok: false, message: 'already_installed',
                                 replace: true, id: id, name: 'Demo',
                                 version: '1.0.0' });
      }
      return Promise.resolve({ ok: true });
    }
  };
  picker.configure({ api: api });
  picker.catalog({ id: 'demo', name: 'Demo', version: '1.0.0', repo: 'u/r' });
  const confirm = doc.getElementById('confirmOverlay');
  doc.getElementById('confirmGoBtn').click();
  return settle().then(function () {
    out.replaceTitle = doc.getElementById('confirmTitle').textContent;
    out.replaceButton = doc.getElementById('confirmGoBtn').textContent;
    out.replaceReShown = confirm.classList.contains('open');
    doc.getElementById('confirmGoBtn').click();
    return settle().then(function () {
      out.replaceClosed = !confirm.classList.contains('open');
      out.replaceCalls = calls.filter(function (c) { return c.startsWith('replace:'); }).join(',');
      return menuFlow(doc, root, win, out);
    });
  });
}

function run() {
  const { doc, root } = createDocument();
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', 'picker.js'), 'utf8');
  const win = {};
  win.innerHeight = 800; win.innerWidth = 1200;
  const sandbox = { window: win, innerHeight: 800, innerWidth: 1200, document: doc, Promise: Promise, Object: Object, Array: Array,
    Math: Math, Number: Number, String: String, isFinite: isFinite, JSON: JSON, setTimeout: setTimeout };
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  const picker = win.ScriniumPicker;
  const calls = [];
  const api = {
    browse: function (p) {
      calls.push('browse');
      if (p === 'root/dir') return Promise.resolve({ ok: true, path: 'root/dir', parent: 'root', entries: [
        { name: 'a.tool', dir: false, path: 'root/dir/a.tool', size: 2048 }
      ] });
      return Promise.resolve({ ok: true, path: 'root', parent: '', entries: [
        { name: 'sub', dir: true, path: 'root/dir', size: 0 }
      ] });
    },
    package_details: function (what) {
      calls.push('details');
      return Promise.resolve({
        ok: true, message: 'ok', name: 'Demo', version: '1.0.0',
        author: 'Someone', id: 'demo', source: what && what.file ? what.file : 'owner/toolrepo',
        warn: true, replace: false, checksum: '', tag: ''
      });
    },
    install_package: function (p, confirm) {
      calls.push(confirm ? 'install:confirmed' : 'install');
      return Promise.resolve({ ok: true });
    },
    settings_catalog_install: function (id, confirm) {
      calls.push('catalog:' + id + (confirm ? ':confirmed' : ''));
      return Promise.resolve({ ok: true });
    }
  };
  const opener = doc.createElement('button');
  root.appendChild(opener);
  opener.focus();
  let done = 0;
  picker.open({ api: api, txt: function (k) { return TEXTS[k] || k; }, done: function () { done += 1; } });
  return settle().then(function () {
    const dialog = doc.getElementById('pickerOverlay');
    const out = {
      tag: dialog.tagName,
      modal: dialog.open,
      role: dialog.getAttribute('role'),
      ariaModal: dialog.getAttribute('aria-modal'),
      labelledby: dialog.getAttribute('aria-labelledby'),
      focusInDialog: dialog._walk([]).indexOf(doc.activeElement) >= 0,
      focusAt: doc.activeElement && doc.activeElement.id
    };
    const rows = root.querySelectorAll('button.picker-row');
    out.rowCount = rows.length;
    out.rowGlyph = rows[0].querySelector('svg') ? 'svg' : 'none';
    rows[0].click();
    return settle().then(function () {
      const files = root.querySelectorAll('button.picker-row');
      out.fileCount = files.length;
      files[0].click();
      out.selected = files[0].getAttribute('aria-current');
      out.installEnabled = !root.querySelector('button.picker-go').disabled;
      root.querySelector('button.picker-go').click();
      return settle().then(function () {
        const confirm = doc.getElementById('confirmOverlay');
        out.confirmTag = confirm && confirm.tagName;
        out.confirmModal = !!(confirm && confirm.open);
        out.confirmRole = confirm && confirm.getAttribute('role');
        out.confirmTitle = doc.getElementById('confirmTitle').textContent;
        out.confirmWarning = confirm ? confirm.querySelector('.confirm-warning').textContent : '';
        out.confirmRows = confirm
          ? confirm.querySelectorAll('dt').map(function (dt) { return dt.textContent; }).join(',')
          : '';
        out.confirmValue = confirm
          ? confirm.querySelectorAll('dd')[0].textContent
          : '';
        out.installBeforeConfirm = calls.indexOf('install') >= 0;
        const goBtn = doc.getElementById('confirmGoBtn');
        out.cancelFocused = doc.activeElement === doc.getElementById('confirmCancelBtn');
        goBtn.click();
        return settle().then(function () {
          out.closed = !dialog.open;
          out.confirmClosed = !confirm.classList.contains('open');
          out.focusBack = doc.activeElement === opener;
          out.done = done;
          out.calls = calls.join(',');
          return catalogFlow(picker, doc, root, win, calls, out);
        });
      });
    });
  });
}

run().then(function (out) { process.stdout.write(JSON.stringify(out)); })
  .catch(function (e) { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
