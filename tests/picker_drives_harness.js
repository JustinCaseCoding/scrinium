// Drives scrinium/picker.js on windows: drive rows, up-jump to them, empty roots.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const harness = fs.readFileSync(path.join(__dirname, 'picker_harness.js'), 'utf8');
const domStart = harness.indexOf('class Node');
const domEnd = harness.indexOf('const TEXTS');
const source = harness.slice(domStart, domEnd);
const factory = new Function(source + '\nreturn { createDocument: createDocument };');
const { createDocument } = factory();

const TEXTS = {
  'picker.title': 'T', 'picker.hint': 'H', 'picker.up': 'U', 'picker.home': 'HM',
  'picker.empty': 'E', 'picker.open_hint': 'O', 'picker.drives': 'DR',
  'picker.cancel': 'C', 'picker.install': 'I', 'picker.pick_first': 'P',
  'settings.add_tool': 'A'
};

function settle(ms) { return new Promise(function (r) { setTimeout(r, ms || 30); }); }

function boot() {
  const { doc, root } = createDocument();
  const code = fs.readFileSync(path.resolve(__dirname, '..', 'scrinium', 'picker.js'), 'utf8');
  const win = {};
  win.innerHeight = 800; win.innerWidth = 1200;
  const sandbox = { window: win, innerHeight: 800, innerWidth: 1200, document: doc,
    Promise: Promise, Object: Object, Array: Array, Math: Math, Number: Number,
    String: String, isFinite: isFinite, JSON: JSON, setTimeout: setTimeout };
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return { doc, root, picker: win.ScriniumPicker };
}

function windowsBrowse(p) {
  if (p === 'D:\\') {
    return Promise.resolve({ ok: true, path: 'D:\\', parent: '', drives: ['C:\\', 'D:\\'],
      entries: [{ name: 'pkgs', dir: true, path: 'D:\\pkgs', size: 0 }] });
  }
  if (p === 'D:\\pkgs') {
    return Promise.resolve({ ok: true, path: 'D:\\pkgs', parent: '', drives: ['C:\\', 'D:\\'],
      entries: [{ name: 'from-d.tool', dir: false, path: 'D:\\pkgs\\from-d.tool', size: 4096 }] });
  }
  return Promise.resolve({ ok: true, path: 'C:\\Users\\me', parent: '', drives: ['C:\\', 'D:\\'],
    entries: [] });
}

function rowNames(list) {
  return list.querySelectorAll('button.picker-row').map(function (r) {
    return r.querySelector('.picker-name').textContent;
  });
}

function driveFlow() {
  const { doc, root, picker } = boot();
  const calls = [];
  const api = {
    browse: function (p) { calls.push('browse:' + p); return windowsBrowse(p); },
    package_details: function () { return Promise.resolve({ ok: true, name: 'Demo' }); },
    install_package: function () { return Promise.resolve({ ok: true }); }
  };
  const opener = doc.createElement('button');
  root.appendChild(opener);
  opener.focus();
  picker.open({ api: api, txt: function (k) { return TEXTS[k] || k; } });
  return settle().then(function () {
    const list = root.querySelector('.picker-list');
    const out = {};
    out.firstRows = rowNames(list).join(',');
    out.driveRows = list.querySelectorAll('button.picker-drive').length;
    out.upEnabledOnHome = !doc.getElementById('pickerUpBtn').disabled;
    // Click the D: root, then walk into it.
    const dRow = list.querySelectorAll('button.picker-drive')[1];
    dRow.click();
    return settle().then(function () {
      out.afterDriveClick = calls.join(',');
      out.dPath = root.querySelector('.picker-path').textContent;
      const sub = list.querySelectorAll('button.picker-row').filter(function (n) {
        return !n.classList.contains('picker-drive');
      })[0];
      sub.click();
      return settle().then(function () {
        out.dFileNames = rowNames(list).join(',');
        const file = list.querySelectorAll('button.picker-row').filter(function (n) {
          return !n.classList.contains('picker-drive');
        })[0];
        file.click();
        out.fileSelected = file.getAttribute('aria-current');
        out.installEnabled = !root.querySelector('button.picker-go').disabled;
        return settle().then(function () { return out; });
      });
    });
  });
}

function rootUpFlow() {
  const { doc, root, picker } = boot();
  const calls = [];
  const api = {
    browse: function (p) {
      calls.push('browse:' + p);
      if (p === 'D:\\') {
        return Promise.resolve({ ok: true, path: 'D:\\', parent: '',
          drives: ['C:\\', 'D:\\'],
          entries: [{ name: 'pkgs', dir: true, path: 'D:\\pkgs', size: 0 }] });
      }
      return Promise.resolve({ ok: true, path: 'C:\\', parent: '', drives: ['C:\\', 'D:\\'], entries: [] });
    }
  };
  picker.open({ api: api, txt: function (k) { return TEXTS[k] || k; } });
  return settle().then(function () {
    const up = doc.getElementById('pickerUpBtn');
    const out = {};
    out.atDriveRoot = calls.join(',');
    out.upAtDriveRootEnabled = !up.disabled;
    out.emptyNote = doc.getElementById('pickerNote').textContent;
    out.emptyRows = rowNames(root.querySelector('.picker-list')).join(',');
    calls.length = 0;
    up.click();
    return settle().then(function () {
      out.upClickBrowse = calls.join(',');
      out.listAfterUp = rowNames(root.querySelector('.picker-list')).join(',');
      out.driveRowCountAfterUp = root.querySelectorAll('button.picker-drive').length;
      out.upDisabledOnDriveList = up.disabled;
      out.pathAfterUp = root.querySelector('.picker-path').textContent;
      out.noteAfterUp = doc.getElementById('pickerNote').textContent;
      out.installDisabledOnDriveList = root.querySelector('button.picker-go').disabled;
      return out;
    });
  });
}

Promise.resolve()
  .then(driveFlow)
  .then(function (a) {
    return rootUpFlow().then(function (b) {
      process.stdout.write(JSON.stringify({ drive: a, rootUp: b }));
    });
  })
  .catch(function (e) { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
