// Drives scrinium/console.js in a throwaway DOM: tabs, filters, input line,
// dangerous confirmation, dry mode, palette and the collapse state.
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
    this.value = '';
    this.parentNode = null;
    this.scrollTop = 0;
    this.scrollHeight = 0;
    this.clientHeight = 0;
  }
  get childNodes() { return this.childrenList; }
  get firstChild() { return this.childrenList[0] || null; }
  get lastChild() { return this.childrenList[this.childrenList.length - 1] || null; }
  set innerHTML(v) { if (v === '') { this.childrenList = []; this._text = ''; } }
  get innerHTML() { return this._text; }
  set textContent(v) { this._text = String(v); this.childrenList = []; }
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
  prepend(child) { this.appendChild(child); this.childrenList.unshift(this.childrenList.pop()); return child; }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  dispatch(name, ev) { (this.listeners[name] || []).forEach(function (fn) { fn(ev || { target: this }); }); }
  click() {
    if (this.disabled) return;
    if (typeof this.onclick === 'function') this.onclick({ target: this, stopPropagation: function () {} });
  }
  focus() { this._doc.activeElement = this; }
  get classList() {
    const el = this;
    return {
      add: (c) => { if (!el.className.split(/\s+/).includes(c)) el.className = (el.className + ' ' + c).trim(); },
      remove: (c) => { el.className = el.className.split(/\s+/).filter(function (x) { return x && x !== c; }).join(' '); },
      toggle: function (c, on) { on ? this.add(c) : this.remove(c); },
      contains: (c) => el.className.split(/\s+/).includes(c)
    };
  }
  _walk(out) { this.childrenList.forEach(function (c) { out.push(c); c._walk(out); }); return out; }
  querySelectorAll(sel) {
    const parts = sel.split(',').map(function (p) { return p.trim(); });
    return this._walk([]).filter(function (n) {
      return parts.some(function (p) { return simple(n, p); });
    });
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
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
    getElementById: function (id) { return root._walk([]).find(function (n) { return n.id === id; }) || null; },
    querySelectorAll: function (sel) { return root.querySelectorAll(sel); },
    querySelector: function (sel) { return root.querySelector(sel); },
    body: root, documentElement: root, readyState: 'complete',
    activeElement: null, listeners: {},
    addEventListener: function (name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); },
    dispatch: function (name, ev) { (this.listeners[name] || []).forEach(function (fn) { fn(ev || {}); }); }
  };
  return { doc, root };
}

function buildDom(doc) {
  const ids = ['consolePanel', 'consoleTabs', 'consoleDryBtn', 'consoleToggleBtn',
    'consoleUnreadBadge', 'consoleCopyBtn', 'consoleClearBtn', 'consoleLevel',
    'consoleSearch', 'consoleFilterReset', 'statusLogsContainer', 'consoleJumpBtn',
    'consoleConfirmBar', 'consoleConfirmText', 'consoleConfirmGo', 'consoleConfirmNo',
    'consoleInput', 'commandPalette', 'paletteInput', 'paletteList', 'paletteClose'];
  ids.forEach(function (id) {
    const el = doc.createElement('div');
    el.setAttribute('id', id);
    doc.body.appendChild(el);
  });
  return doc;
}

const TEXTS = {
  'console.title': 'Console', 'console.tab_all': 'All', 'console.clear': 'Clear',
  'console.copy': 'Copy', 'console.copied': 'Copied', 'console.jump_bottom': 'Jump to bottom',
  'console.help_unknown': 'Unknown command: {name}', 'console.empty': 'No output yet.',
  'console.level_info': 'info', 'console.level_warn': 'warn',
  'console.level_error': 'error', 'console.level_ok': 'ok',
  'console.filter_none': 'Nothing matches.', 'console.collapse': 'Hide console',
  'console.expand': 'Show console', 'console.collapsed_new': '{count} new',
  'console.dry_run': 'Dry run', 'console.dry_on': 'Dry mode is on.',
  'console.dry_off': 'Dry mode is off.', 'console.confirm_text': '{label} is dangerous.',
  'console.confirm_run': 'Run it', 'console.cancel': 'Cancel',
  'console.palette': 'Command palette', 'console.palette_hint': 'Search commands',
  'console.palette_empty': 'No command matches {query}.', 'console.palette_placeholder': 'Type',
  'console.running': 'Running {label}…', 'console.no_command': 'No command named {name}.',
  'console.command_missing': 'The command {name} is not available for {id}.',
  'console.done': 'Done.', 'console.input_placeholder': 'Type a command',
  'console.filter_reset': 'Reset filters', 'console.filter_search': 'Search',
  'console.filter_level': 'Level', 'console.filter_all': 'All',
  'console.copy_failed': 'Could not copy.'
};

function boot(opts) {
  const { doc, root } = createDocument();
  buildDom(doc);
  const calls = [];
  const lines = (opts.lines || []).slice();
  const tabs = opts.tabs || [];
  const commands = opts.commands || [
    { name: 'run', label: 'run', help: 'Run the tool', args: [], dangerous: false, tool: 'alpha' },
    { name: 'delete_all', label: 'delete_all', help: 'Remove every rule', args: [], dangerous: true, tool: 'alpha' }
  ];
  const paletteCommands = opts.palette || commands;
  let dry = !!opts.dry;
  const api = {
    console_lines: function (wid, level, search, since) {
      calls.push(['lines', wid, level, search, since]);
      return Promise.resolve({ ok: true, lines: lines.filter(function (row) {
        return (!wid || row.tool === wid)
          && (!level || row.level === level)
          && (!search || (row.text + ' ' + row.tool).toLowerCase().indexOf(search.toLowerCase()) >= 0);
      }), tabs: tabs, last: lines.reduce(function (m, r) { return Math.max(m, r.id || 0); }, 0) });
    },
    console_clear: function (wid) {
      calls.push(['clear', wid]);
      return Promise.resolve({ ok: true, tabs: [], last: 0, removed: 1 });
    },
    console_command: function (wid, name, args) {
      calls.push(['command', wid, name, args]);
      return Promise.resolve({ ok: true, text: name + ' done', line: {},
        actions: opts.actions || null });
    },
    console_macro: function (wid, steps) {
      calls.push(['macro', wid, steps]);
      return Promise.resolve({ ok: true, text: 'macro done', line: {} });
    },
    tool_commands: function (wid) {
      return Promise.resolve({ ok: true, id: wid, commands: commands });
    },
    command_palette: function () {
      return Promise.resolve({ ok: true, commands: paletteCommands });
    },
    dry_run: function (on) {
      calls.push(['dry', on]);
      if (on !== null && on !== undefined) dry = !!on;
      return Promise.resolve({ ok: true, dry_run: dry });
    },
    console_set: function (onStart, width, collapsed) {
      calls.push(['console_set', onStart, width, collapsed]);
      return Promise.resolve({ ok: true, console_on_start: onStart || 'last',
        console_width: width || 0, console_collapsed: !!collapsed });
    }
  };
  const storage = {};
  const win = {
    localStorage: {
      getItem: function (k) { return Object.prototype.hasOwnProperty.call(storage, k) ? storage[k] : null; },
      setItem: function (k, v) { storage[k] = String(v); }
    },
    addEventListener: function () {}
  };
  const sandbox = {
    window: win, document: doc, Promise: Promise, Object: Object, Array: Array,
    Math: Math, Number: Number, String: String, Date: Date, JSON: JSON,
    setTimeout: setTimeout, clearTimeout: clearTimeout,
    localStorage: win.localStorage, navigator: {}
  };
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', 'console.js'), 'utf8');
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  win.ScriniumConsole.mount({
    api: api,
    txt: function (key) { return TEXTS[key] || key; },
    activeTool: opts.activeTool || 'alpha',
    onStart: opts.onStart,
    width: opts.width,
    lastCollapsed: opts.lastCollapsed
  });
  return { win: win, doc: doc, root: root, api: api, calls: calls, storage: storage };
}

function settle(ms) { return new Promise(function (r) { setTimeout(r, ms || 20); }); }

const cases = {
  async tabs_and_filters() {
    const h = boot({
      lines: [
        { id: 1, time: '10:00:00', level: 'info', tool: 'alpha', text: 'alpha started' },
        { id: 2, time: '10:00:01', level: 'error', tool: 'beta', text: 'beta broke' }
      ],
      tabs: [{ tool: 'alpha', count: 1 }, { tool: 'beta', count: 1 }]
    });
    await settle();
    const tabs = h.doc.getElementById('consoleTabs').querySelectorAll('.console-tab')
      .map(function (b) { return b.textContent; });
    const allCount = h.doc.getElementById('statusLogsContainer').querySelectorAll('.console-line').length;
    h.doc.getElementById('consoleLevel').value = 'error';
    h.doc.getElementById('consoleLevel').dispatch('change', { target: { value: 'error' } });
    await settle();
    const errors = h.doc.getElementById('statusLogsContainer').querySelectorAll('.console-line');
    const texts = errors.map(function (n) { return n.querySelector('.console-text').textContent; });
    return { tabs: tabs, allCount: allCount, errorTexts: texts,
      levelCalls: h.calls.filter(function (c) { return c[0] === 'lines' && c[2] === 'error'; }).length };
  },

  async tabs_survive_switch() {
    const h = boot({
      lines: [
        { id: 1, time: '10:00:00', level: 'info', tool: 'alpha', text: 'alpha line' },
        { id: 2, time: '10:00:01', level: 'info', tool: 'beta', text: 'beta line' }
      ],
      tabs: [{ tool: 'alpha', count: 1 }, { tool: 'beta', count: 1 }]
    });
    await settle();
    const tabButtons = h.doc.getElementById('consoleTabs').querySelectorAll('.console-tab');
    tabButtons[2].click();
    await settle();
    const after = h.doc.getElementById('statusLogsContainer').textContent;
    return { tab: h.win.ScriniumConsole.tab(), text: after,
      active: h.doc.getElementById('consoleTabs').querySelectorAll('.console-tab.is-active').length };
  },

  async command_from_input_logs_and_runs() {
    const h = boot({});
    await settle();
    const input = h.doc.getElementById('consoleInput');
    input.value = 'run';
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    return { commands: h.calls.filter(function (c) { return c[0] === 'command'; }),
      history: h.win.ScriniumConsole.state.history.slice() };
  },

  async input_history_with_arrows() {
    const h = boot({});
    await settle();
    const input = h.doc.getElementById('consoleInput');
    function enter(text) {
      input.value = text;
      input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    }
    enter('preview');
    enter('run');
    await settle();
    input.value = '';
    input.dispatch('keydown', { key: 'ArrowUp', preventDefault: function () {} });
    const up1 = input.value;
    input.dispatch('keydown', { key: 'ArrowUp', preventDefault: function () {} });
    const up2 = input.value;
    input.dispatch('keydown', { key: 'ArrowDown', preventDefault: function () {} });
    const down = input.value;
    return { up1: up1, up2: up2, down: down };
  },

  async dangerous_command_needs_bang() {
    const h = boot({});
    await settle();
    const input = h.doc.getElementById('consoleInput');
    input.value = 'delete_all';
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    const barShown = !h.doc.getElementById('consoleConfirmBar').classList.contains('hidden');
    const beforeGo = h.calls.filter(function (c) { return c[0] === 'command'; }).length;
    // cancel: nothing runs
    h.doc.getElementById('consoleConfirmNo').click();
    await settle();
    const afterNo = h.calls.filter(function (c) { return c[0] === 'command'; }).length;
    // confirm: it runs
    input.value = 'delete_all';
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    h.doc.getElementById('consoleConfirmGo').click();
    await settle();
    const afterGo = h.calls.filter(function (c) { return c[0] === 'command'; }).length;
    return { barShown: barShown, beforeGo: beforeGo, afterNo: afterNo, afterGo: afterGo };
  },

  async bang_runs_dangerous_without_confirming() {
    const h = boot({});
    await settle();
    const input = h.doc.getElementById('consoleInput');
    input.value = '!delete_all';
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    const barShown = !h.doc.getElementById('consoleConfirmBar').classList.contains('hidden');
    return { barShown: barShown,
      commands: h.calls.filter(function (c) { return c[0] === 'command'; }) };
  },

  async dry_toggle_persists() {
    const h = boot({});
    await settle();
    h.doc.getElementById('consoleDryBtn').click();
    await settle();
    const pressed = h.doc.getElementById('consoleDryBtn').getAttribute('aria-pressed');
    return { pressed: pressed, calls: h.calls.filter(function (c) { return c[0] === 'dry'; }) };
  },

  async collapse_hides_and_counts_unread() {
    const h = boot({ lines: [{ id: 1, time: '10:00:00', level: 'info', tool: 'alpha', text: 'x' }] });
    await settle();
    h.doc.getElementById('consoleToggleBtn').click();
    const collapsed = h.win.ScriniumConsole.collapsed();
    const panelClass = h.doc.getElementById('consolePanel').classList.contains('is-collapsed');
    h.win.ScriniumConsole.log('error', 'new error', 'alpha');
    const unread = h.doc.getElementById('consoleUnreadBadge').textContent;
    const badgeHidden = h.doc.getElementById('consoleUnreadBadge').classList.contains('hidden');
    h.doc.getElementById('consoleToggleBtn').click();
    const open = h.win.ScriniumConsole.collapsed();
    return { collapsed: collapsed, panelClass: panelClass, unread: unread,
      badgeHidden: badgeHidden, open: open };
  },

  async palette_search_and_enter() {
    const h = boot({});
    await settle();
    h.doc.dispatch('keydown', { ctrlKey: true, key: 'k', preventDefault: function () {} });
    await settle();
    const open = !h.doc.getElementById('commandPalette').classList.contains('hidden');
    const input = h.doc.getElementById('paletteInput');
    input.value = 'delete';
    input.dispatch('input', { target: input });
    await settle();
    const shown = h.doc.getElementById('paletteList').querySelectorAll('.palette-item')
      .map(function (b) { return b.querySelector('.palette-name').textContent; });
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    const barShown = !h.doc.getElementById('consoleConfirmBar').classList.contains('hidden');
    return { open: open, shown: shown, barShown: barShown,
      closed: h.doc.getElementById('commandPalette').classList.contains('hidden') };
  },

  async palette_escape_closes() {
    const h = boot({});
    await settle();
    h.doc.dispatch('keydown', { ctrlKey: true, key: 'k', preventDefault: function () {} });
    await settle();
    h.doc.dispatch('keydown', { key: 'Escape', preventDefault: function () {} });
    return { closed: h.doc.getElementById('commandPalette').classList.contains('hidden') };
  },

  async clear_empties_the_tab() {
    const h = boot({ lines: [{ id: 1, time: '10:00:00', level: 'info', tool: 'alpha', text: 'x' }] });
    await settle();
    h.doc.getElementById('consoleClearBtn').click();
    await settle();
    return { lines: h.doc.getElementById('statusLogsContainer').querySelectorAll('.console-line').length,
      calls: h.calls.filter(function (c) { return c[0] === 'clear'; }) };
  },

  async help_lists_commands() {
    const h = boot({});
    await settle();
    const input = h.doc.getElementById('consoleInput');
    input.value = 'help';
    input.dispatch('keydown', { key: 'Enter', preventDefault: function () {} });
    await settle();
    return { lines: h.doc.getElementById('statusLogsContainer').querySelectorAll('.console-line')
      .map(function (n) { return n.querySelector('.console-text').textContent; }) };
  },

  async ctrl_b_toggles_collapse() {
    const h = boot({});
    await settle();
    h.doc.dispatch('keydown', { ctrlKey: true, key: 'b', preventDefault: function () {} });
    return { collapsed: h.win.ScriniumConsole.collapsed() };
  },

  async macro_runs_all_steps_through_the_bridge() {
    const h = boot({});
    await settle();
    const res = await h.win.ScriniumConsole.runMacro('alpha',
      [{ name: 'preview', label: 'Preview first' }, 'run']);
    return { res: res, calls: h.calls.filter(function (c) { return c[0] === 'macro'; }) };
  },

  async macro_falls_back_to_steps_without_the_bridge() {
    const h = boot({});
    await settle();
    h.api.console_macro = null;
    const res = await h.win.ScriniumConsole.runMacro('alpha', ['preview', 'run']);
    return { ok: res.ok, commands: h.calls.filter(function (c) { return c[0] === 'command'; }) };
  },

  async console_width_persists() {
    const h = boot({ lines: [{ id: 1, time: '10:00:00', level: 'info', tool: 'alpha', text: 'x' }] });
    await settle();
    h.win.ScriniumConsole.width(420);
    await settle();
    const panel = h.doc.getElementById('consolePanel');
    return { width: h.win.ScriniumConsole.width(), style: panel.style.width,
      stored: JSON.parse(h.storage['scrinium_console'] || '{}').width,
      saved: h.calls.filter(function (c) { return c[0] === 'console_set'; }) };
  },

  async console_start_mode_hides_on_off() {
    const off = boot({ onStart: 'off' });
    await settle();
    const collapsedOff = off.win.ScriniumConsole.collapsed();
    const on = boot({ onStart: 'on' });
    await settle();
    const collapsedOn = on.win.ScriniumConsole.collapsed();
    const last = boot({ onStart: 'last', lastCollapsed: true });
    await settle();
    const collapsedLast = last.win.ScriniumConsole.collapsed();
    return { collapsedOff: collapsedOff, collapsedOn: collapsedOn,
      collapsedLast: collapsedLast };
  },

  async console_resize_handle_sets_width() {
    const h = boot({ lines: [] });
    await settle();
    const handle = h.doc.createElement('div');
    handle.setAttribute('id', 'consoleResizeHandle');
    h.doc.body.appendChild(handle);
    h.win.ScriniumConsole.mount({ api: h.api, txt: function (k) { return k; },
      activeTool: 'alpha', width: 360 });
    const key = { key: 'ArrowRight', shiftKey: false, preventDefault: function () {} };
    handle.dispatch('keydown', key);
    await settle();
    return { width: h.win.ScriniumConsole.width(),
      saved: h.calls.filter(function (c) { return c[0] === 'console_set'; }).length };
  }

};

const caseName = process.argv[2];
if (!cases[caseName]) {
  console.error('unknown case: ' + caseName);
  process.exit(2);
}
Promise.resolve(cases[caseName]()).then(function (out) {
  process.stdout.write(JSON.stringify(out));
}).catch(function (err) {
  process.stderr.write(String(err && err.stack || err));
  process.exit(1);
});
