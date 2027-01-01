// Headless contrast probe for the modern window: loads window.html in a
// headless Chromium over CDP, drives a mocked pywebview state per scenario and
// theme, and reports every visible text node whose computed colour is close to
// its effective background or whose textContent is empty. No window is opened.
//
// Usage: node tests/contrast_harness.mjs <scenario> <theme> [accent] [shot.png]
// Scenario: settings | settings-custom-accent | catalogue
'use strict';

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const PAGE = pathToFileURL(path.join(ROOT, 'scrinium', 'modern_ui', 'window.html')).href;

const scenario = process.argv[2] || 'settings';
const theme = process.argv[3] || 'light';
const accent = process.argv[4] || '';
const shot = process.argv[5] || '';

const TEXTS = {
  'window.tools': 'My tools', 'settings.title': 'Settings', 'settings.back': 'Back',
  'settings.language': 'Language', 'settings.language_hint': 'Choose the interface language.',
  'settings.general': 'General', 'settings.appearance': 'Theme',
  'settings.theme_hint': 'System, light or dark.', 'settings.light': 'Light', 'settings.dark': 'Dark',
  'settings.system': 'System', 'settings.gui': 'Interface', 'settings.gui_hint': 'Classic or modern look.',
  'settings.gui_modern': 'Modern', 'settings.gui_legacy': 'Classic',
  'settings.console_on_start': 'Console on start', 'settings.console_on_start_hint': 'Show the console at the start.',
  'settings.console_on': 'On', 'settings.console_off': 'Off', 'settings.console_last': 'Last time',
  'settings.simple_view': 'Simple view', 'settings.simple_view_hint': 'Only the big start button.',
  'settings.export': 'Export', 'settings.import': 'Import', 'settings.accent': 'Accent colour',
  'settings.accent_hint': 'Pick a colour or enter a hex value.', 'settings.accent_custom': 'Custom colour',
  'settings.accent_reset': 'Default', 'settings.tools': 'Tools', 'settings.catalog': 'Tool catalogue',
  'settings.updates': 'Updates', 'settings.updates_hint': 'Check for a newer version.',
  'settings.trust': 'Trust the source of a tool before you run it.',
  'settings.catalog_hint': 'Tools from the public index.', 'settings.catalog_load': 'Load catalogue',
  'settings.add_tool': 'Add tool', 'settings.update_check': 'Check now', 'settings.update_install': 'Install',
  'window.run_tool': 'Start', 'window.offline_badge': 'Runtime: Local Sandbox',
  'rail.catalog': 'Catalogue', 'window.installed_tools': 'Installed Tools',
  'settings.active': 'Active', 'settings.off': 'Off', 'settings.cancel': 'Cancel', 'settings.apply': 'Apply',
  'settings.remove': 'Remove', 'settings.catalog_source': 'Source: {repo}',
  'settings.catalog_install': 'Install', 'settings.catalog_update': 'Update',
  'settings.catalog_running': 'Loading catalogue …', 'window.retry_catalogue': 'Reload catalogue',
  'window.retry_update': 'Check again', 'settings.update_checking': 'Checking …'
};

function stateFor() {
  const tools = [
    { id: 't1', name: 'Example Tool', version: '1.0.0', on: true, ready: true, own: true, reason: '' },
    { id: 't2', name: 'Duplicate Finder', version: '0.9.0', on: false, ready: true, own: true, reason: '' }
  ];
  return { tools: tools, settings: { language: 'en', texts: TEXTS, theme: theme, accent: accent, gui: 'modern' } };
}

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
  for (let i = 0; i < 120; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (res.ok) return;
    } catch (e) { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('chrome devtools port never answered');
}

const measure = function () {
  const parse = (s) => {
    const m = String(s).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  };
  const lum = (c) => {
    const v = c.slice(0, 3).map((x) => { x /= 255; return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  };
  const ratio = (a, b) => {
    const l1 = lum(a), l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };
  const blend = (top, under) => {
    const a = top[3];
    return [0, 1, 2].map((i) => top[i] * a + under[i] * (1 - a));
  };
  const bgOf = (el) => {
    const chain = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) chain.push(getComputedStyle(n).backgroundColor);
    let c = [253, 248, 253, 1];
    const body = document.body ? getComputedStyle(document.body).backgroundColor : '';
    const root = getComputedStyle(document.documentElement).backgroundColor;
    const base = parse(body && body !== 'rgba(0, 0, 0, 0)' ? body : root);
    if (base) c = base.slice();
    for (let i = chain.length - 1; i >= 0; i--) {
      const p = parse(chain[i]);
      if (p && p[3] > 0) c = blend(p, c);
    }
    return c;
  };
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' && parseFloat(s.opacity) > 0.05;
  };
  const scopeSel = '#settingsView:not(.hidden) [data-i18n], #settingsView:not(.hidden) .setting-card *, #catalogueView:not(.hidden) [data-i18n], #catalogueView:not(.hidden) [class]';
  const all = Array.from(document.querySelectorAll([scopeSel, '#toolList .m3-list-item *', '.rail-item *', '#settingsToolList *', '#settingsCatalogList *'].join(',')));
  const seen = new Set();
  const out = [];
  for (const el of all) {
    if (seen.has(el)) continue;
    seen.add(el);
    if (el.closest('svg') || el.tagName === 'SVG' || el.tagName === 'PATH') continue;
    if (!visible(el)) continue;
    const hasOwnText = Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!hasOwnText) continue;
    const s = getComputedStyle(el);
    const fg = parse(s.color);
    const bg = bgOf(el);
    const r = ratio(fg.slice(0, 3), bg);
    out.push({
      tag: el.tagName.toLowerCase(),
      cls: el.className && el.className.baseVal !== undefined ? '' : String(el.className || ''),
      text: el.textContent.trim().slice(0, 40),
      color: s.color,
      bg: 'rgb(' + bg.map(Math.round).join(',') + ')',
      ratio: Math.round(r * 100) / 100
    });
  }
  // empty i18n labels that should carry text; an empty span collapses to 0x0,
  // so its own box is not checked, only that the view and its parent are shown
  const viewShown = (el) => {
    const view = el.closest('#settingsView');
    if (!view || view.classList.contains('hidden')) return false;
    const parent = el.parentElement;
    return !!parent && parent.getBoundingClientRect().width > 0 && getComputedStyle(parent).display !== 'none';
  };
  const emptyLabels = Array.from(document.querySelectorAll('#settingsView [data-i18n]'))
    .filter((el) => viewShown(el) && !el.textContent.trim() && !el.querySelector('svg'))
    .map((el) => ({ key: el.getAttribute('data-i18n'), cls: String(el.className || '') }));
  const dark = document.documentElement.classList.contains('dark');
  return { dark: dark, items: out, emptyLabels: emptyLabels,
    surface: getComputedStyle(document.documentElement).getPropertyValue('--md-surface').trim(),
    primary: getComputedStyle(document.documentElement).getPropertyValue('--md-primary').trim() };
};

async function main() {
  const chrome = findChrome();
  const port = 9300 + Math.floor(Math.random() * 500);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'scrinium-contrast-'));
  const proc = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run',
    '--remote-debugging-port=' + port, '--user-data-dir=' + profile, '--window-size=1280,820',
    '--force-color-profile=srgb', 'about:blank'], { stdio: 'ignore' });
  let code = 0;
  try {
    await waitForDevtools(port);
    const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
    const target = list.find((t) => t.type === 'page');
    const cdp = await connect(target.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 820, deviceScaleFactor: 1, mobile: false });
    await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme === 'dark' ? 'dark' : 'light' }] });
    await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: `
      window.__CONTRAST_STATE__ = ${JSON.stringify(stateFor())};
      (function () {
        var state = window.__CONTRAST_STATE__;
        ${process.env.CONTRAST_BREAK_API ? "window.pywebview = { api: {} }; return;" : ""}
        window.pywebview = { api: {
          state: function () { return Promise.resolve(state); },
          preview: function () { return Promise.resolve({ files: [], checked: 0, moved: 0, skipped: 0 }); },
          tool_ui: function () { return Promise.resolve({ ok: true, ui: null, error: '' }); },
          settings_read: function () { return Promise.resolve({ language: 'en', theme: state.settings.theme, accent: state.settings.accent, gui: 'modern', tools: state.tools.map(function (t) { return { id: t.id, name: t.name, on: t.on, beta: false }; }), own_tools: [], texts: state.settings.texts, version: '0.4.0' }); },
          settings_set_theme: function (t) { return Promise.resolve(state); },
          settings_set_accent: function () { return Promise.resolve(state); },
          settings_set_gui: function () { return Promise.resolve(state); },
          settings_set_language: function () { return Promise.resolve(state); },
          settings_pick_tool_folder: function () { return Promise.resolve(''); },
          update_check: function () { return Promise.resolve({ ok: true, current: '0.4.0', messages: [] }); },
          settings_catalog_read: function () { return Promise.resolve({ ok: true, entries: [
            { id: 'example', name: 'Example Tool', version: '1.2.0', description: 'Sort a folder into subfolders.', repo: 'example/tools', installed: false },
            { id: 'dups', name: 'Duplicate Finder', version: '0.9.0', description: 'Lists duplicate files.', repo: 'example/tools', installed: true }
          ] }); }
        } };
      })();` });
    await cdp.send('Page.navigate', { url: PAGE });
    await new Promise((r) => setTimeout(r, 1500));
    if (scenario === 'catalogue') {
      await cdp.send('Runtime.evaluate', { expression: "document.getElementById('sidebarCatalogueBtn').click()" });
    } else {
      await cdp.send('Runtime.evaluate', { expression: "document.getElementById('settingsBtn').click()" });
    }
    await new Promise((r) => setTimeout(r, 900));
    if (scenario === 'catalogue') {
      await cdp.send('Runtime.evaluate', { expression: "document.getElementById('catalogueReloadBtn').click()" });
      await new Promise((r) => setTimeout(r, 900));
    }
    if (accent) {
      await cdp.send('Runtime.evaluate', { expression: `window.ScriniumTheme.apply(${JSON.stringify(theme)}, ${JSON.stringify(accent)})` });
      await new Promise((r) => setTimeout(r, 400));
    }
    const res = await cdp.send('Runtime.evaluate', { expression: '(' + measure.toString() + ')()', returnByValue: true });
    if (shot) {
      const png = await cdp.send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(shot, Buffer.from(png.data, 'base64'));
    }
    const value = res.result.value;
    const low = value.items.filter((i) => i.ratio < 3);
    const report = { scenario: scenario, theme: theme, accent: accent, dark: value.dark,
      surface: value.surface, primary: value.primary, count: value.items.length,
      lowContrast: low, emptyLabels: value.emptyLabels,
      minRatio: value.items.reduce((m, i) => Math.min(m, i.ratio), 99) };
    process.stdout.write(JSON.stringify(report, null, 1));
  } finally {
    try { proc.kill('SIGKILL'); } catch (e) { /* already gone */ }
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* best effort */ }
  }
  return code;
}

main().then(function (c) { process.exit(c); }).catch(function (err) {
  console.error(err && err.stack || err);
  process.exit(1);
});
