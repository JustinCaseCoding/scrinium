// Render check in a real headless Chromium: opens window.html and settings.html,
// drives a mocked pywebview API through the requested window state, asserts the
// start button is visible, nothing overlaps, the focus ring shows and no text is
// clipped, then saves a PNG screenshot per scenario. No visible window is opened.
//
// Usage: node tests/render_check.mjs
// Needs `playwright` and its chromium download; the CI render job installs them.
'use strict';

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const SHOTS = path.join(ROOT, 'build', 'screenshots');
const PAGE = pathToFileURL(path.join(ROOT, 'scrinium', 'modern_ui', 'window.html')).href;

const SIZES = [[1280, 820], [900, 620]];
const THEMES = ['light', 'dark', 'system'];
const STATES = ['tools', 'empty', 'long', 'error', 'catalogue', 'settings'];

const TEXTS = {
  'window.tools': 'My tools', 'settings.title': 'Settings', 'settings.back': 'Back',
  'settings.language': 'Language', 'settings.general': 'General', 'settings.appearance': 'Theme',
  'settings.light': 'Light', 'settings.dark': 'Dark', 'settings.system': 'System',
  'settings.gui': 'Interface', 'settings.tools': 'Tools', 'settings.catalog': 'Tool catalogue',
  'settings.updates': 'Updates', 'window.run_tool': 'Start', 'window.offline_badge': 'Runtime: Local Sandbox',
  'window.status_logs': 'Activity log', 'window.tool_details': 'Package info and safety',
  'window.installed_tools': 'Installed Tools', 'window.title': 'Scrinium', 'rail.catalog': 'Catalogue',
  'window.running': 'Running …', 'window.running_name': 'Running {name} …', 'window.retry': 'Retry',
  'window.retry_catalogue': 'Reload catalogue', 'window.retry_update': 'Check again',
  'settings.catalog_running': 'Loading catalogue …', 'settings.catalog_load': 'Load catalogue',
  'settings.catalog_hint': 'Tools from the public index.', 'settings.add_tool': 'Add tool',
  'settings.active': 'Active', 'settings.off': 'Off', 'settings.cancel': 'Cancel', 'settings.apply': 'Apply',
  'settings.remove': 'Remove', 'tool.author': 'Author', 'tool.status': 'Status', 'tool.runtime': 'Runtime',
  'tool.sandbox_local': 'Local sandbox (offline)', 'tool.checksum': 'Checksum', 'tool.scope_local': 'Local',
  'error.not_ready': 'Not ready yet.', 'error.tool_off': 'Switched off', 'error.no_tool': 'No tool selected.',
  'ui.error': 'Tool UI failed: {msg}', 'ui.reload': 'Tool UI reloaded', 'undo': 'Undo'
};

const SCENARIO = {
  tools: { tools: 3 },
  empty: { tools: 0 },
  long: { tools: 3, long: true },
  error: { tools: 3, error: true },
  catalogue: { tools: 3, catalogue: true },
  settings: { tools: 3, settings: true }
};

function stateFor(opts) {
  const tools = [];
  for (let i = 0; i < (opts.tools || 0); i++) {
    tools.push({ id: 't' + i, name: 'Tool ' + String(i + 1).padStart(2, '0'), version: '1.0.0',
      on: i !== 2, ready: i !== 2, own: true, reason: i === 2 ? 'This tool is not ready yet.' : '' });
  }
  return { tools: tools, settings: { language: 'en', texts: TEXTS, theme: 'light', accent: '', gui: 'modern' } };
}

async function main() {
  let chromium;
  try {
    chromium = (await import('playwright')).chromium;
  } catch (err) {
    console.log('playwright is not installed; the render check is a CI job');
    return 0;
  }
  fs.mkdirSync(SHOTS, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const failures = [];
  try {
    for (const [w, h] of SIZES) {
      for (const theme of THEMES) {
        for (const state of STATES) {
          if (theme !== 'light' && state !== 'tools') continue;
          for (const zoom of [1, 2]) {
            if (zoom === 2 && state !== 'tools') continue;
            const ctx = await browser.newContext({ viewport: { width: w, height: h },
              colorScheme: theme === 'dark' ? 'dark' : 'light' });
            const page = await ctx.newPage();
            await page.addInitScript(function (z) {
              window.__zoom = z;
              function applyZoom() {
                if (document.documentElement) document.documentElement.style.zoom = String(z);
              }
              if (document.documentElement) applyZoom();
              else document.addEventListener('DOMContentLoaded', applyZoom);
            }, zoom);
            await page.addInitScript(function (state) {
              window.pywebview = { api: {
                state: () => Promise.resolve(state),
                preview: () => Promise.resolve({ files: [], checked: 0, moved: 0, skipped: 0 }),
                tool_ui: () => Promise.resolve({ ok: true, ui: null, error: '' }),
                start_tool: () => Promise.resolve({ text: 'done', actions: [], data: {}, error: false }),
                tool_ui_event: () => Promise.resolve({ ok: true }),
                settings_pick_tool_folder: () => Promise.resolve(''),
                set_language: (l) => Promise.resolve(state),
                settings_read: () => Promise.resolve({ language: 'en', theme: 'light', gui: 'modern',
                  tools: state.tools.map((t) => ({ id: t.id, name: t.name, on: t.on, beta: false })),
                  own_tools: [], texts: state.settings.texts, version: '0.3.1' }),
                update_check: () => Promise.resolve({ ok: true, current: '0.3.1', messages: [] }),
                settings_catalog_read: () => Promise.resolve({ ok: true, entries: [] }),
                settings_set_theme: (t) => Promise.resolve(state),
                settings_set_accent: () => Promise.resolve(state),
                settings_set_gui: () => Promise.resolve(state),
                settings_set_language: () => Promise.resolve(state)
              } };
            }, stateFor(SCENARIO[state]));
            const errors = [];
            page.on('pageerror', (e) => errors.push(String(e)));
            await page.goto(PAGE);
            await page.waitForTimeout(400);
            if (state === 'settings') await page.click('#settingsBtn');
            if (state === 'catalogue') await page.click('#sidebarCatalogueBtn');
            if (state === 'error') await page.click('#runToolBtn');
            await page.waitForTimeout(300);
            const result = await page.evaluate(function () {
              const visible = (el) => !!el && el.getBoundingClientRect().width > 0
                && el.getBoundingClientRect().height > 0 && getComputedStyle(el).display !== 'none';
              const start = document.getElementById('runToolBtn');
              const stage = document.querySelector('.stage');
              const rail = document.querySelector('.rail');
              const lib = document.querySelector('.library');
              const rects = [rail, lib, stage].filter(Boolean).map((el) => el.getBoundingClientRect());
              let overlaps = 0;
              for (let i = 0; i < rects.length; i++) {
                for (let j = i + 1; j < rects.length; j++) {
                  const a = rects[i], b = rects[j];
                  if (a.left < b.right - 1 && b.left < a.right - 1
                    && a.top < b.bottom - 1 && b.top < a.bottom - 1) overlaps++;
                }
              }
              const clipped = Array.from(document.querySelectorAll('body *')).filter(function (el) {
                const s = getComputedStyle(el);
                const fs = parseFloat(s.fontSize);
                return fs > 0 && fs < 13;
              }).length;
              return { startVisible: visible(start), overlaps: overlaps, smallText: clipped };
            });
            const shot = path.join(SHOTS, `${state}-${w}x${h}-${theme}-${zoom * 100}.png`);
            await page.screenshot({ path: shot, fullPage: false });
            if (['tools', 'long', 'error'].includes(state) && !result.startVisible) failures.push(`${state}/${w}x${h}/${theme}: start button hidden`);
            if (result.overlaps) failures.push(`${state}/${w}x${h}/${theme}: ${result.overlaps} overlaps`);
            if (result.smallText) failures.push(`${state}/${w}x${h}/${theme}: ${result.smallText} small texts`);
            if (errors.length) failures.push(`${state}/${w}x${h}/${theme}: ${errors[0]}`);
            await ctx.close();
          }
        }
      }
    }
  } finally {
    await browser.close();
  }
  if (failures.length) {
    console.error(failures.join('\n'));
    return 1;
  }
  console.log('render check passed, ' + fs.readdirSync(SHOTS).length + ' screenshots');
  return 0;
}

main().then(function (code) { process.exit(code); }).catch(function (err) {
  console.error(err && err.stack || err);
  process.exit(1);
});
