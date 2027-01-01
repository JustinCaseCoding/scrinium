/* the package picker, drawn inside the window so both pages share one design */
(function () {
  'use strict';

  var STATE = { root: null, list: null, pathLine: null, note: null,
                install: null, up: null, file: '', folder: '', parent: '',
                api: null, txt: null, pkgText: null, noteReporter: null,
                onDone: null, confirm: null, fields: null, warning: null,
                title: null, goBtn: null, cancelBtn: null, pending: null };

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
    hideConfirm();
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

  function buildConfirm() {
    var root = el('div', 'confirm-overlay');
    root.id = 'confirmOverlay';
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-labelledby', 'confirmTitle');

    var card = el('div', 'confirm-card');
    var head = el('div', 'confirm-head');
    var title = el('h2', 'confirm-title', '');
    title.id = 'confirmTitle';
    head.appendChild(title);
    head.appendChild(el('p', 'confirm-text', STATE.txt('confirm.install_text')));
    card.appendChild(head);

    var list = el('dl', 'confirm-list');
    card.appendChild(list);

    var warn = el('p', 'confirm-warning', STATE.txt('confirm.install_warning'));
    warn.setAttribute('role', 'alert');
    card.appendChild(warn);

    var foot = el('div', 'confirm-foot');
    var note = el('span', 'confirm-note');
    foot.appendChild(note);
    var actions = el('div', 'picker-actions');
    var cancel = button('confirmCancelBtn', 'picker-btn', STATE.txt('confirm.cancel'));
    cancel.onclick = hideConfirm;
    actions.appendChild(cancel);
    var goBtn = button('confirmGoBtn', 'picker-btn picker-go', STATE.txt('confirm.install'));
    goBtn.onclick = confirmGo;
    actions.appendChild(goBtn);
    foot.appendChild(actions);
    card.appendChild(foot);

    root.appendChild(card);
    root.addEventListener('click', function (ev) {
      if (ev.target === root) hideConfirm();
    });
    document.body.appendChild(root);

    STATE.confirm = root;
    STATE.fields = list;
    STATE.warning = warn;
    STATE.title = title;
    STATE.goBtn = goBtn;
    STATE.cancelBtn = cancel;

    if (!KEY_BOUND) {
      KEY_BOUND = true;
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && STATE.confirm &&
            STATE.confirm.classList.contains('open')) hideConfirm();
      });
    }
  }

  function showConfirm() {
    if (!STATE.confirm) buildConfirm();
    STATE.goBtn.disabled = false;
    STATE.confirm.classList.add('open');
    if (STATE.cancelBtn) STATE.cancelBtn.focus();
  }

  function hideConfirm() {
    if (!STATE.confirm) return;
    STATE.confirm.classList.remove('open');
    if (STATE.install) STATE.install.focus();
  }

  function setRow(label, value) {
    STATE.fields.appendChild(el('dt', '', label));
    STATE.fields.appendChild(el('dd', '', value || STATE.txt('confirm.unknown')));
  }

  function fillConfirm(info, replace) {
    if (!STATE.confirm) buildConfirm();
    STATE.fields.innerHTML = '';
    STATE.title.textContent = STATE.txt(replace ? 'confirm.replace_title'
                                                : 'confirm.install_title');
    setRow(STATE.txt('confirm.name'), info.name);
    setRow(STATE.txt('confirm.version'), info.version);
    setRow(STATE.txt('confirm.author'), info.author);
    setRow(STATE.txt('confirm.id'), info.id);
    setRow(STATE.txt('confirm.source'), info.source || info.repo);
    var checksum = info.checksum || info.sha256;
    if (checksum) setRow(STATE.txt('confirm.checksum'), checksum);
    if (info.tag) setRow(STATE.txt('confirm.pinned'), info.tag);
    STATE.warning.textContent = replace
      ? STATE.txt('confirm.replace_text').replace('{name}', info.name || info.id)
          .replace('{id}', info.id)
      : STATE.txt('confirm.install_warning');
    STATE.goBtn.textContent = STATE.txt(replace ? 'confirm.replace'
                                                : 'confirm.install');
    showConfirm();
  }

  function showDetails(what) {
    if (!STATE.api || !STATE.api.package_details) {
      allow(true);
      return Promise.resolve();
    }
    return STATE.api.package_details(what).then(function (res) {
      if (!res || !res.ok) {
        allow(true);
        return say((STATE.pkgText && STATE.pkgText(res && res.message)) ||
                   (res && res.message) || STATE.txt('settings.add_tool'), true);
      }
      STATE.pending.id = String(res.id || STATE.pending.id);
      fillConfirm(res, !!res.replace);
    }).catch(function (e) {
      allow(true);
      say(String(e), true);
    });
  }

  function confirmGo() {
    if (!STATE.pending) return;
    STATE.goBtn.disabled = true;
    STATE.goBtn.textContent = STATE.txt('picker.installing');
    send(STATE.pending, true);
  }

  function send(pending, replace) {
    var call = pending.catalog
      ? STATE.api.settings_catalog_install(pending.id, replace)
      : STATE.api.install_package(pending.path, replace);
    return Promise.resolve(call).then(function (res) {
      if (res && res.replace && !res.ok) {
        STATE.pending = { catalog: pending.catalog, id: pending.id,
                          path: pending.path, replace: true };
        fillConfirm(res, true);
        return;
      }
      STATE.pending = null;
      hideConfirm();
      if (!res || !res.ok) {
        allow(true);
        return say((STATE.pkgText && STATE.pkgText(res && res.message)) ||
                   (res && res.message) || STATE.txt('settings.add_tool'), true);
      }
      hide();
      if (STATE.noteReporter) STATE.noteReporter(STATE.txt('settings.catalog_installed'));
      if (STATE.onDone) STATE.onDone();
    }).catch(function (e) {
      hideConfirm();
      allow(true);
      say(String(e), true);
    });
  }

  function go() {
    if (!STATE.file) return say(STATE.txt('picker.pick_first'), true);
    allow(false);
    say(STATE.txt('picker.installing'), false);
    STATE.pending = { catalog: false, id: '', path: STATE.file, replace: false };
    showDetails({ file: STATE.file });
  }

  function catalogInstall(entry, replace) {
    var info = entry || {};
    var id = String(info.id || '');
    if (!id) return Promise.resolve({ ok: false, message: 'unknown_tool' });
    info.id = id;
    info.source = info.source || info.repo || '';
    STATE.pending = { catalog: true, id: id, path: '', replace: !!replace };
    if (info.replace && !replace) {
      fillConfirm(info, true);
      return Promise.resolve({ ok: false, message: 'already_installed',
                               replace: true });
    }
    fillConfirm(info, false);
    return Promise.resolve({ ok: false, message: 'confirm' });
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

  window.ScriniumPicker = { open: open, close: hide, configure: configure,
                            catalog: catalogInstall };
})();
