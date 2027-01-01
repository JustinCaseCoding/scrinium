// Drives scrinium/tool_ui.js in a throwaway DOM so the event pipeline can be
// exercised without a browser. Input is a JSON test case on argv[2].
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
  }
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
    return child;
  }
  prepend(child) { this.childrenList.unshift(child); return child; }
  insertBefore(child, ref) {
    const i = ref ? this.childrenList.indexOf(ref) : -1;
    if (i >= 0) this.childrenList.splice(i, 0, child); else this.childrenList.push(child);
    child.parentNode = this;
    return child;
  }
  setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); if (k === 'class') this.className = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(name, fn) { (this.listeners[name] = this.listeners[name] || []).push(fn); }
  dispatch(name, ev) {
    const event = ev || { target: this };
    (this.listeners[name] || []).forEach(function (fn) { fn(event); });
  }
  click() { this.dispatch('click'); }
  fireInput() { this.dispatch('input'); }
  fireChange() { this.dispatch('change'); }
  get classList() {
    const el = this;
    return {
      add: function (c) { if (!el.className.split(/\s+/).includes(c)) el.className = (el.className + ' ' + c).trim(); },
      remove: function (c) { el.className = el.className.split(/\s+/).filter(function (x) { return x && x !== c; }).join(' '); },
      toggle: function (c, on) { on ? this.add(c) : this.remove(c); },
      contains: function (c) { return el.className.split(/\s+/).includes(c); }
    };
  }
  get type() { return this._type || ''; }
  set type(v) { this._type = v; }
  matches(sel) {
    const classes = sel.split('.');
    const tag = classes[0];
    const name = classes.slice(1).join(' ');
    if (tag && this.tagName !== tag.toUpperCase()) return false;
    return name ? this.className.split(/\s+/).includes(name) : true;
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
  // supports comma list, tag, #id, .class, [attr], [attr="v"]
  return sel.split(',').some(function (part) {
    part = part.trim();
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
  const root = new Node('div');
  const doc = {
    createElement: function (tag) { return new Node(tag); },
    createElementNS: function (_ns, tag) { return new Node(tag); },
    getElementById: function (id) { return root._walk([]).find(function (n) { return n.id === id; }) || null; },
    body: root,
    documentElement: root,
    readyState: 'complete'
  };
  return { doc, root };
}

function loadToolUi() {
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', 'tool_ui.js'), 'utf8');
  const win = {};
  const sandbox = { window: win, document: createDocument().doc, Promise: Promise, Object: Object,
    Array: Array, Math: Math, Number: Number, String: String, isFinite: isFinite, JSON: JSON };
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return { win, sandbox };
}

const cases = {
  event_patches_updates_only: function (h) {
    const { doc } = h.makeDoc();
    const tree = {
      type: 'col', children: [
        { type: 'text', id: 'status', text: 'idle' },
        { type: 'button', id: 'go', label: 'Go', action: 'run', variant: 'primary', size: 'md' },
        { type: 'input', id: 'name', label: 'Name', value: 'a' }
      ]
    };
    const logs = [];
    const calls = [];
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function (l, m) { logs.push([l, m]); },
      onEvent: function (key, values) {
        calls.push([key, values]);
        return { ok: true, text: 'sorted 12', updates: { status: { text: 'done' }, go: { loading: true } } };
      }
    });
    const before = root.querySelector('[data-tui-id="status"]');
    const beforeChildren = root.childrenList.length;
    const input = root.querySelector('[data-tui-field="name"]');
    input.value = 'changed';
    root.querySelector('button').click();
    return Promise.resolve().then(function () { return new Promise(function (r) { setTimeout(r, 20); }); }).then(function () {
      const after = root.querySelector('[data-tui-id="status"]');
      const callsAfter = root.childrenList.length;
      const button = root.querySelector('button');
      return {
        calls: calls,
        statusText: after.textContent,
        sameNode: before === after,
        childCount: beforeChildren === callsAfter ? 1 : 0,
        loading: button.classList.contains('is-loading'),
        logs: logs
      };
    });
  },

  event_ignores_missing_ids: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'text', id: 'status', text: 'idle' },
      { type: 'text', id: 'other', text: 'keep' }
    ] };
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function () {},
      onEvent: function () { return { ok: true, updates: { status: { text: 'done' }, ghost: { text: 'nope' } } }; }
    });
    root.querySelector('[data-tui-id="status"]').click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return {
        status: root.querySelector('[data-tui-id="status"]').textContent,
        other: root.querySelector('[data-tui-id="other"]').textContent,
        ghosts: root.querySelectorAll('[data-tui-id="ghost"]').length
      };
    });
  },

  event_error_goes_to_log: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'button', id: 'go', label: 'Go', action: 'run', variant: 'primary', size: 'md' }
    ] };
    const logs = [];
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function (l, m) { logs.push([l, m]); },
      onEvent: function () { return { ok: false, text: 'bad input', error: 'bad input', trace: 'Traceback: x' }; }
    });
    root.querySelector('button').click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return { logs: logs, loading: root.querySelector('button').classList.contains('is-loading') };
    });
  },

  event_reload_calls_reload: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'text', id: 'status', text: 'idle' },
      { type: 'button', id: 'go', label: 'Go', action: 'reload', variant: 'primary', size: 'md' }
    ] };
    const reloads = [];
    const trees = [];
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function () {},
      onEvent: function () { return { ok: true, reload: true, text: 'reloaded' }; },
      onReload: function (key) { reloads.push(key); return Promise.resolve(); },
      onTree: function (t) { trees.push(t); }
    });
    root.querySelector('button').click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return { reloads: reloads, trees: trees.length };
    });
  },

  update_value_sets_control_and_slider_output: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'input', id: 'name', label: 'Name', value: 'a' },
      { type: 'slider', id: 'level', label: 'Level', value: 1, min: 0, max: 10, step: 1 }
    ] };
    const root = h.ui.render(doc.body, tree, { txt: function (k) { return k; }, onLog: function () {} });
    h.ui.applyUpdates(root, { name: { value: 'b' }, level: { value: 7 } });
    return {
      input: root.querySelector('[data-tui-field="name"]').value,
      slider: root.querySelector('[data-tui-field="level"]').value,
      output: root.querySelector('.tui-slider-value').textContent
    };
  },

  update_table_rows: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'table', id: 'tbl', columns: ['A', 'B'], rows: [['1', '2']] }
    ] };
    const root = h.ui.render(doc.body, tree, { txt: function (k) { return k; }, onLog: function () {} });
    h.ui.applyUpdates(root, { tbl: { rows: [['3', '4'], ['5', '6']], columns: ['A', 'B'] } });
    const cells = root.querySelectorAll('td').map(function (c) { return c.textContent; });
    return { cells: cells };
  },

  update_swaps_the_tree_in_place: function (h) {
    const { doc } = h.makeDoc();
    const logs = [];
    let tree = { type: 'col', children: [
      { type: 'text', id: 'status', text: 'one' },
      { type: 'button', id: 'go', label: 'Go', action: 'run', variant: 'primary', size: 'md' }
    ] };
    const api = {
      txt: function (k) { return k; },
      onLog: function (l, m) { logs.push([l, m]); },
      onEvent: function () { return { ok: true, ui: { type: 'col', children: [
        { type: 'text', id: 'status', text: 'two' }
      ] } }; },
      onTree: function (next) { tree = next; return !!h.ui.update(doc.body, next); }
    };
    const root = h.ui.render(doc.body, tree, api);
    root.querySelector('button').click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return {
        roots: doc.body.querySelectorAll('[data-tui-root]').length,
        text: doc.body.querySelector('[data-tui-id="status"]').textContent,
        buttonGone: doc.body.querySelectorAll('button').length
      };
    });
  },

  update_without_a_root_returns_null: function (h) {
    const { doc } = h.makeDoc();
    return { result: h.ui.update(doc.body, { type: 'text', text: 'x' }) === null };
  },

  stale_live_event_is_dropped: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'text', id: 'status', text: '0' },
      { type: 'slider', id: 'level', label: 'Level', value: 0, min: 0, max: 10, step: 1, action: 'set', live: true }
    ] };
    let calls = 0;
    let resolveFirst;
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function () {},
      onEvent: function () {
        calls += 1;
        if (calls === 1) {
          return new Promise(function (r) { resolveFirst = r; });
        }
        return { ok: true, updates: { status: { text: 'new' } } };
      }
    });
    const input = root.querySelector('[data-tui-field="level"]');
    input.value = '5';
    input.fireInput();
    input.value = '9';
    input.fireInput();
    return new Promise(function (r) { setTimeout(r, 10); }).then(function () {
      resolveFirst({ ok: true, updates: { status: { text: 'old' } } });
      return new Promise(function (r) { setTimeout(r, 20); });
    }).then(function () {
      return { text: root.querySelector('[data-tui-id="status"]').textContent, calls: calls };
    });
  },

  rulelist_renders_rows_and_patches_items: function (h) {
    const { doc } = h.makeDoc();
    const calls = [];
    const tree = { type: 'col', children: [
      { type: 'rulelist', id: 'rules', title: 'Rules', action: 'rule_edit',
        items: [{ ext: '.pdf', folder: 'Docs' }, { ext: '.jpg', folder: 'Photos' }] }
    ] };
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; },
      onLog: function () {},
      onEvent: function (key, values) {
        calls.push([key, values.rule_ext, values.rule_folder, values.rule_index]);
        return { ok: true, items: [{ ext: '.zip', folder: 'Archives' }],
          updates: { rules: { items: [{ ext: '.zip', folder: 'Archives' }] } } };
      }
    });
    const before = root.querySelectorAll('.tui-rule-row').length;
    const inputs = root.querySelectorAll('input[data-tui-rule]');
    const firstExt = inputs[0].value;
    const addBtn = root.querySelector('[data-tui-rule-add]');
    addBtn.click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      const after = root.querySelectorAll('.tui-rule-row').length;
      const cells = root.querySelectorAll('input[data-tui-rule]').map(function (n) { return n.value; });
      return { before: before, firstExt: firstExt, addText: addBtn.textContent,
        after: after, cells: cells, calls: calls };
    });
  },

  rulelist_remove_sends_the_row: function (h) {
    const { doc } = h.makeDoc();
    const calls = [];
    const tree = { type: 'col', children: [
      { type: 'rulelist', id: 'rules', action: 'rule_edit',
        items: [{ ext: '.pdf', folder: 'Docs' }] }
    ] };
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; }, onLog: function () {},
      onEvent: function (key, values) {
        calls.push([key, values.rule_ext, values.rule_folder, values.rule_index]);
        return { ok: true };
      }
    });
    root.querySelector('[data-tui-rule-remove]').click();
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return { calls: calls, rows: root.querySelectorAll('.tui-rule-row').length };
    });
  },

  chart_click_sends_label_and_value: function (h) {
    const { doc } = h.makeDoc();
    const calls = [];
    const tree = { type: 'col', children: [
      { type: 'chart', id: 'sales', kind: 'bar', click: 'pick_series',
        data: { labels: ['Jan', 'Feb'], values: [3, 8] } }
    ] };
    const root = h.ui.render(doc.body, tree, {
      txt: function (k) { return k; }, onLog: function () {},
      onEvent: function (key, values) {
        calls.push([key, values.chart_label, values.chart_value, values.chart_index, values.chart_id]);
        return { ok: true };
      }
    });
    const bar = root.querySelectorAll('.tui-chart-bar')[1];
    root.querySelector('svg').dispatch('click', { target: bar });
    return new Promise(function (r) { setTimeout(r, 20); }).then(function () {
      return { calls: calls, barLabel: bar.getAttribute('data-tui-label'),
        barTip: bar.getAttribute('data-tui-tip') };
    });
  },

  chart_threshold_marks_over_bars: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'chart', id: 'load', kind: 'bar', data: { labels: ['a', 'b'],
        values: [2, 9], threshold: 5 } }
    ] };
    const root = h.ui.render(doc.body, tree, { txt: function (k) { return k; }, onLog: function () {} });
    const bars = root.querySelectorAll('.tui-chart-bar');
    return { over: bars.map(function (b) { return b.classList.contains('is-over'); }),
      tips: bars.map(function (b) { return b.getAttribute('data-tui-tip'); }) };
  },

  chart_hover_shows_a_tooltip: function (h) {
    const { doc } = h.makeDoc();
    const tree = { type: 'col', children: [
      { type: 'chart', id: 'sales', kind: 'bar', click: 'pick',
        data: { labels: ['Jan'], values: [4] } }
    ] };
    const root = h.ui.render(doc.body, tree, { txt: function (k) { return k; }, onLog: function () {},
      onEvent: function () { return { ok: true }; } });
    const svg = root.querySelector('svg');
    const bar = root.querySelector('.tui-chart-bar');
    svg.dispatch('mouseover', { target: bar });
    const shown = root.querySelector('.tui-chart-tip');
    const text = shown ? shown.textContent : '';
    const visible = !!shown && !shown.classList.contains('hidden');
    const hiddenBefore = root.querySelector('.tui-chart-tip.hidden') !== null;
    svg.dispatch('mouseout', { target: bar });
    const after = root.querySelector('.tui-chart-tip');
    return { text: text, visible: visible,
      hiddenAfter: !!after && after.classList.contains('hidden'),
      hiddenBefore: hiddenBefore };
  }

};

const { doc, root } = createDocument();
const mod = loadToolUi();
const ui = mod.win.ScriniumToolUI;
const caseName = process.argv[2];
if (!cases[caseName]) {
  console.error('unknown case: ' + caseName);
  process.exit(2);
}
const helper = { makeDoc: function () { const d = createDocument(); return { doc: d.doc, root: d.root }; }, ui: ui };
Promise.resolve(cases[caseName](helper)).then(function (out) {
  process.stdout.write(JSON.stringify(out));
}).catch(function (err) {
  process.stderr.write(String(err && err.stack || err));
  process.exit(1);
});
