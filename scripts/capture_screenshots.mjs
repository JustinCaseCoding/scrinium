// Captures the README screenshots with a headless Chromium over CDP.
//
// Every page is loaded from file://, driven through a mocked pywebview API
// and photographed with Page.captureScreenshot. Nothing visible is opened:
// the browser runs with --headless=new and no window is ever mapped.
//
// Usage: node scripts/capture_screenshots.mjs [out-dir]
// Default out-dir is docs/screenshots. CHROME_BIN overrides the browser,
// PYTHON the interpreter used to read the english language table.
'use strict';

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const OUT = path.resolve(process.argv[2] || path.join(ROOT, 'docs', 'screenshots'));
const WIDTH = 1280;
const HEIGHT = 820;
const PYTHON = process.env.PYTHON || '/home/fzimmermann/Dokumente/GitHub/scrinium/.venv-linux/bin/python';
const VERSION = '0.4.0-alpha.9';
const NEW_VERSION = '0.4.0-alpha.10';

const PAGE_MODERN = pathToFileURL(path.join(ROOT, 'scrinium', 'modern_ui', 'window.html')).href;
const PAGE_LEGACY = pathToFileURL(path.join(ROOT, 'scrinium', 'window.html')).href;
const PAGE_SETTINGS = pathToFileURL(path.join(ROOT, 'scrinium', 'settings.html')).href;

function findChrome() {
  if (process.env.CHROME_BIN) return process.env.CHROME_BIN;
  const candidates = [];
  const tools = path.join(os.homedir(), '.hermes', 'tools');
  if (fs.existsSync(tools)) {
    const dirs = fs.readdirSync(tools).filter((n) => n.startsWith('chromium-')).sort().reverse();
    for (const name of dirs) {
      candidates.push(path.join(tools, name, 'chrome-linux64', 'chrome'));
      candidates.push(path.join(tools, name, 'chrome-linux', 'chrome'));
    }
  }
  candidates.push('/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome');
  for (const c of candidates) if (fs.existsSync(c)) return c;
  throw new Error('no chromium found; set CHROME_BIN');
}

function readTexts() {
  const script = [
    'import json, sys',
    'sys.path.insert(0, sys.argv[1])',
    'from scrinium.language import en',
    'print(json.dumps(en.TEXTS, ensure_ascii=False))'
  ].join('\n');
  const out = execFileSync(PYTHON, ['-c', script, ROOT],
    { encoding: 'utf8', env: { ...process.env, PYTHONPATH: ROOT } });
  return JSON.parse(out);
}

function fillTemplate(texts, raw) {
  const out = {};
  for (const [k, v] of Object.entries(texts)) {
    out[k] = typeof v === 'string' ? v.replace(/\{(\w+)\}/g, (_, name) =>
      (raw && Object.prototype.hasOwnProperty.call(raw, name)) ? String(raw[name]) : `{${name}}`) : v;
  }
  return out;
}

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.seq = 0;
    this.pending = new Map();
    ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.seq;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => this.pending.set(id, { resolve, reject }));
  }
}

function connect(url) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(url);
    ws.addEventListener('open', () => resolve(new Cdp(ws)));
    ws.addEventListener('error', (err) => reject(err));
  });
}

async function waitForDevtools(port) {
  for (let i = 0; i < 100; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (res.ok) return;
    } catch (e) { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('chrome devtools port never answered');
}

function fixture(raw, opts = {}) {
  const texts = fillTemplate(readTexts(), raw || { current: VERSION, version: NEW_VERSION });
  const tools = [
    { id: 'example', name: 'Example Tool', version: '1.2.0', author: 'JustinCaseCoding',
      description: 'Sort a folder into subfolders.', on: true, ready: true, own: true,
      reason: 'Sort a folder into subfolders.',
      sha256: '3f9a1c7e5b2d4a8f0c6e1b3d9a7f5c2e8b4d6a0f1c3e5b7d9a2f4c6e8b0d1a3f' },
    { id: 'duplicates', name: 'Duplicate Finder', version: '0.9.0', author: 'JustinCaseCoding',
      description: 'Lists duplicate files and previews what would go.', on: true, ready: true, own: true,
      reason: 'Lists duplicate files and previews what would go.' },
    { id: 'renamer', name: 'Renamer', version: '1.0.0', author: 'JustinCaseCoding',
      description: 'Renames screenshots into a readable scheme.', on: true, ready: true, own: true,
      reason: 'Renames screenshots into a readable scheme.' }
  ];
  return {
    texts,
    tools,
    settings: { language: 'en', texts, theme: opts.theme || 'light', accent: '', gui: 'modern' },
    preview: {
      files: [
        { name: 'invoice_2026_01.pdf', target: 'Docs', reason: '', size: 120000 },
        { name: 'holiday-01.jpg', target: 'Images', reason: '', size: 2400000 },
        { name: 'notes.txt', target: 'Docs', reason: 'already sorted', size: 800 }
      ], checked: 3, moved: 2, skipped: 1
    },
    result: { text: 'Moved 2 files.', actions: [['Undo', 'undo-2']], data: { moved: 2 }, error: false },
    toolUi: {
      type: 'grid',
      children: [
        { type: 'section', title: 'Folder', at: [1, 1, 12, 2], children: [
          { type: 'row', children: [
            { type: 'path', id: 'folder', label: 'Folder to sort', value: '~/Downloads' },
            { type: 'select', id: 'rule', label: 'Rule', value: 'by_type', options: [
              { value: 'by_type', label: 'By file type' }, { value: 'by_date', label: 'By date' }] }
          ] }
        ] },
        { type: 'section', title: 'Status', at: [1, 3, 12, 1], children: [
          { type: 'row', children: [
            { type: 'badge', text: 'Done', tone: 'success', id: 'status' },
            { type: 'text', text: 'Moved 2 files, skipped 1.' }
          ] }
        ] }
      ]
    },
    update: {
      ok: true, available: true, current: VERSION, version: NEW_VERSION,
      size_h: '12 MB', notes: 'Fixes the catalogue reload and adds the tool UI table state.',
      message: `Scrinium ${NEW_VERSION} is available (installed: ${VERSION}).`
    },
    version: VERSION
  };
}

const MOCK = `(function () {
  var FIX = window.__FIX;
  var OPTS = window.__OPTS || {};
  var state = { tools: FIX.tools, settings: FIX.settings, texts: FIX.texts, version: FIX.version };
  var api = {
    state: function () { return Promise.resolve(state); },
    preview: function () { return Promise.resolve(FIX.preview); },
    tool_ui: function () { return Promise.resolve({ ok: true, ui: OPTS.toolUi ? FIX.toolUi : null, error: '' }); },
    start_tool: function () { return Promise.resolve(FIX.result); },
    cancel_tool: function () { return Promise.resolve({ ok: true }); },
    action: function () { return Promise.resolve(FIX.result); },
    tool_ui_event: function () { return Promise.resolve({ ok: true }); },
    toggle_tool: function () { return Promise.resolve(state); },
    remove_tool: function () { return Promise.resolve({ ok: true }); },
    settings_pick_tool_folder: function () { return Promise.resolve(''); },
    settings_read: function () {
      return Promise.resolve({ language: 'en', theme: FIX.settings.theme, gui: FIX.settings.gui,
        tools: FIX.tools.map(function (t) { return { id: t.id, name: t.name, on: t.on, beta: false,
          path: '/tmp/scrinium/tools/' + t.id }; }),
        own_tools: [], texts: FIX.texts, version: FIX.version });
    },
    update_check: function () { return Promise.resolve(FIX.update); },
    update_install: function () {
      return Promise.resolve({ ok: true, restart: true,
        info: FIX.update, message: 'Update ready. Restart Scrinium to use it.' });
    },
    settings_catalog_read: function () { return Promise.resolve({ ok: true, entries: [] }); },
    settings_catalog_update: function () { return Promise.resolve({ ok: true, old: '1.0.0', new: '1.2.0' }); },
    settings_remove_tool: function () { return Promise.resolve({ ok: true }); },
    settings_set_theme: function (t) { FIX.settings.theme = t; return Promise.resolve(state); },
    settings_set_accent: function (a) { FIX.settings.accent = a; return Promise.resolve(state); },
    settings_set_gui: function (g) { FIX.settings.gui = g; return Promise.resolve(state); },
    settings_set_language: function (l) { FIX.settings.language = l; return Promise.resolve(state); },
    close_settings: function () {},
    set_language: function (l) { FIX.settings.language = l; return Promise.resolve(state); },
    console_log: function () { return Promise.resolve({ lines: [], tabs: [] }); },
    console_command: function () { return Promise.resolve({ ok: true, text: 'ok', actions: [] }); }
  };
  window.pywebview = { api: api };
  try { localStorage.setItem('scrinium_theme', OPTS.theme || 'light'); } catch (e) {}
  window.addEventListener('DOMContentLoaded', function () {
    try { window.dispatchEvent(new Event('pywebviewready')); } catch (e) {}
  });
})();`;

async function evaluate(cdp, expr) {
  const res = await cdp.send('Runtime.evaluate',
    { expression: expr, awaitPromise: true, returnByValue: true });
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text || 'evaluate failed');
  return res.result && res.result.value;
}

async function shot(cdp, name) {
  const res = await cdp.send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(OUT, name);
  fs.writeFileSync(file, Buffer.from(res.data, 'base64'));
  console.log('wrote', path.relative(ROOT, file));
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const chrome = findChrome();
  const port = 9222 + Math.floor(Math.random() * 500);
  const userData = fs.mkdtempSync(path.join(os.tmpdir(), 'scrinium-shots-'));
  const proc = spawn(chrome, [
    '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
    '--force-device-scale-factor=1', `--window-size=${WIDTH},${HEIGHT}`,
    `--remote-debugging-port=${port}`, `--user-data-dir=${userData}`, 'about:blank'
  ], { stdio: 'ignore' });
  const errors = [];
  try {
    await waitForDevtools(port);
    const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const target = list.find((t) => t.type === 'page');
    const cdp = await connect(target.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride',
      { width: WIDTH, height: HEIGHT, deviceScaleFactor: 1, mobile: false });
    await cdp.send('Emulation.setEmulatedMedia',
      { features: [{ name: 'prefers-color-scheme', value: 'light' }] });

    async function page(url, opts, action, name, raw) {
      const fix = fixture(raw, opts);
      const source = [
        "window.addEventListener('error', function (e) { window.__ERR = String(e.message); });",
        `window.__FIX = ${JSON.stringify(fix)};`,
        `window.__OPTS = ${JSON.stringify(opts || {})};`,
        MOCK
      ].join('\n');
      const added = await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source });
      await cdp.send('Page.navigate', { url });
      await new Promise((r) => setTimeout(r, 1500));
      if (action) { await action(); await new Promise((r) => setTimeout(r, 700)); }
      const err = await evaluate(cdp, 'window.__ERR || ""');
      if (err) errors.push(`${name}: ${err}`);
      await cdp.send('Page.removeScriptToEvaluateOnNewDocument', { identifier: added.identifier });
    }

    await page(PAGE_MODERN, {}, null, 'modern-ui-window');
    await shot(cdp, 'modern-ui-window.png');

    await page(PAGE_MODERN, {}, () => evaluate(cdp,
      "document.getElementById('settingsBtn').click(); true"), 'modern-ui-settings');
    await shot(cdp, 'modern-ui-settings.png');

    await page(PAGE_MODERN, {}, () => evaluate(cdp, [
      "document.getElementById('settingsBtn').click();",
      "document.getElementById('updateCheckBtn').click();",
      "var main = document.querySelector('.app-main');",
      "if (main) main.scrollTop = 100000;",
      "true"
    ].join('\n')), 'modern-ui-settings-update');
    await evaluate(cdp, "var m = document.querySelector('.app-main'); if (m) m.scrollTop = m.scrollHeight; true");
    await new Promise((r) => setTimeout(r, 600));
    await shot(cdp, 'modern-ui-settings-update.png');

    await page(PAGE_MODERN, {}, () => evaluate(cdp, [
      "var pill = document.querySelector('#toolList .m3-list-trailing');",
      "if (pill) pill.click();",
      "true"
    ].join('\n')), 'modern-ui-menu');
    await shot(cdp, 'modern-ui-menu.png');

    await page(PAGE_MODERN, {}, () => evaluate(cdp, [
      "document.getElementById('settingsBtn').click();",
      "var b = document.getElementById('accentCustomBtn');",
      "if (b) b.click();",
      "true"
    ].join('\n')), 'modern-ui-color');
    await shot(cdp, 'modern-ui-color.png');

    await page(PAGE_MODERN, { toolUi: true }, null, 'modern-ui-tool-ui');
    await shot(cdp, 'modern-ui-tool-ui.png');

    await page(PAGE_LEGACY, { theme: 'light' }, null, 'legacy-window');
    await shot(cdp, 'legacy-window.png');

    await page(PAGE_SETTINGS, { theme: 'light' }, () => evaluate(cdp, [
      "var b = document.getElementById('updateCheckBtn');",
      "if (b) b.click();",
      "var main = document.querySelector('main');",
      "if (main) main.scrollTop = 100000;",
      "true"
    ].join('\n')), 'legacy-settings-update');
    await shot(cdp, 'legacy-settings-update.png');

    await page(PAGE_SETTINGS, { theme: 'light' }, () => evaluate(cdp, [
      "var b = document.getElementById('updateInstallBtn');",
      "if (b) b.click();",
      "var main = document.querySelector('main');",
      "if (main) main.scrollTop = 100000;",
      "true"
    ].join('\n')), 'legacy-settings-installed');
    await shot(cdp, 'legacy-settings-installed.png');
  } finally {
    proc.kill('SIGTERM');
    fs.rmSync(userData, { recursive: true, force: true, maxRetries: 5 });
  }
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }
}

main().catch((err) => { console.error(err && err.stack || err); process.exit(1); });
