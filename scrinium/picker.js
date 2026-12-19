/* the package picker, drawn inside the window so both pages share one design */
(function () {
  'use strict';

  var STATE = { root: null, list: null, pathLine: null, note: null,
                install: null, up: null, file: '', folder: '', parent: '',
                api: null, txt: null, pkgText: null, noteReporter: null,
                onDone: null };

  var KEY_BOUND = false;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(id, className, text) {
    var node = el('button', className, text);
    node.type = 'button';
    node.id = id;
    return node;
  }

  function build() {
    var root = el('div', 'picker-overlay');
    root.id = 'pickerOverlay';

    var card = el('div', 'picker-card');

    var head = el('div', 'picker-head');
    head.appendChild(el('h2', 'picker-title', STATE.txt('picker.title')));
    head.appendChild(el('p', 'picker-hint', STATE.txt('picker.hint')));
    card.appendChild(head);

    var bar = el('div', 'picker-bar');
    var up = button('pickerUpBtn', 'picker-btn', '\u2191 ' + STATE.txt('picker.up'));
    up.onclick = function () { if (STATE.parent) load(STATE.parent); };
    bar.appendChild(up);
    var home = button('pickerHomeBtn', 'picker-btn', STATE.txt('picker.home'));
    home.onclick = function () { load(''); };
    bar.appendChild(home);
    var pathLine = el('span', 'picker-path');
    bar.appendChild(pathLine);
    card.appendChild(bar);

    var list = el('div', 'picker-list');
    card.appendChild(list);

    var foot = el('div', 'picker-foot');
    var note = el('span', 'picker-note');
    foot.appendChild(note);
    var actions = el('div', 'picker-actions');
    var cancel = button('pickerCancelBtn', 'picker-btn', STATE.txt('picker.cancel'));
    cancel.onclick = hide;
    actions.appendChild(cancel);
    var install = button('pickerInstallBtn', 'picker-btn picker-go', STATE.txt('picker.install'));
    install.disabled = true;
    install.onclick = go;
    actions.appendChild(install);
    foot.appendChild(actions);
    card.appendChild(foot);

    root.appendChild(card);
    root.addEventListener('click', function (ev) {
      if (ev.target === root) hide();
    });
    document.body.appendChild(root);

    STATE.root = root;
    STATE.list = list;
    STATE.pathLine = pathLine;
    STATE.note = note;
    STATE.install = install;
    STATE.up = up;

    if (!KEY_BOUND) {
      KEY_BOUND = true;
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && STATE.root && STATE.root.classList.contains('open')) hide();
      });
    }
  }

  function show() {
    if (!STATE.root) build();
    STATE.root.classList.add('open');
  }

  function hide() {
    if (!STATE.root) return;
    STATE.root.classList.remove('open');
  }

  function say(text, bad) {
    STATE.note.textContent = text || '';
    STATE.note.className = 'picker-note' + (bad ? ' bad' : '');
  }

  function allow(yes) {
    STATE.install.disabled = !yes;
  }

  function render(data) {
    STATE.list.innerHTML = '';
    STATE.file = '';
    STATE.folder = (data && data.path) || '';
    STATE.parent = (data && data.parent) || '';
    STATE.pathLine.textContent = STATE.folder;
    STATE.up.disabled = !STATE.parent;
    allow(false);
    if (!data || !data.ok) {
      say((STATE.pkgText && STATE.pkgText(data && data.message)) ||
          (data && data.message) || '', true);
      return;
    }
    if (!data.entries.length) {
      say(STATE.txt('picker.empty'), false);
      return;
    }
    say(STATE.txt('picker.open_hint'), false);
    data.entries.forEach(function (entry) {
      var row = el('button', 'picker-row');
      row.type = 'button';
      row.appendChild(el('span', 'picker-glyph', entry.dir ? '\u25B8' : '\u25AB'));
      row.appendChild(el('span', 'picker-name', entry.name));
      if (!entry.dir) {
        row.appendChild(el('span', 'picker-size',
                           Math.max(1, Math.round(entry.size / 1024)) + ' KB'));
      }
      row.onclick = function () {
        if (entry.dir) return load(entry.path);
        Array.prototype.forEach.call(STATE.list.children, function (other) {
          other.className = 'picker-row';
        });
        row.className = 'picker-row on';
        STATE.file = entry.path;
        allow(true);
        say(entry.name, false);
      };
      STATE.list.appendChild(row);
    });
  }

  function load(path) {
    if (!STATE.api) return;
    STATE.api.browse(path).then(render).catch(function (e) {
      say(String(e), true);
    });
  }

  function go() {
    if (!STATE.file) return say(STATE.txt('picker.pick_first'), true);
    allow(false);
    say(STATE.txt('picker.installing'), false);
    STATE.api.install_package(STATE.file).then(function (res) {
      if (!res || !res.ok) {
        allow(true);
        return say((STATE.pkgText && STATE.pkgText(res && res.message)) ||
                   STATE.txt('settings.add_tool'), true);
      }
      hide();
      if (STATE.noteReporter) STATE.noteReporter(STATE.txt('settings.catalog_installed'));
      if (STATE.onDone) STATE.onDone();
    }).catch(function (e) {
      allow(true);
      say(String(e), true);
    });
  }

  function open(opts) {
    if (STATE.root) {
      STATE.root.remove();
      STATE.root = null;
    }
    STATE.api = opts.api;
    STATE.txt = opts.txt;
    STATE.pkgText = opts.pkgText || null;
    STATE.noteReporter = opts.note || null;
    STATE.onDone = opts.done || null;
    show();
    render({ ok: true, path: '', parent: '', entries: [] });
    say(STATE.txt('picker.open_hint'), false);
    load('');
  }

  window.ScriniumPicker = { open: open, close: hide };
})();
