/* the package picker, drawn inside the window so both pages share one design */
(function () {
  'use strict';

  var STATE = { root: null, list: null, pathLine: null, note: null,
                install: null, up: null, file: '', folder: '', parent: '',
                api: null, txt: null, pkgText: null, noteReporter: null,
                onDone: null, opener: null, confirm: null, fields: null,
                warning: null, title: null, goBtn: null, cancelBtn: null,
                pending: null, drives: [] };

  var TITLE_ID = 'pickerTitle';
  /* the same 24 px grid and paths as the window's local icon set; picker.js is
     shared with the classic page, so it keeps its own table instead of asking for it */
  var ICONS = {
    folder: 'M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z',
    file: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M9 15h6M9 11h6'
  };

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

  function glyph(name) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    svg.setAttribute('class', 'picker-glyph');
    var path = document.createElementNS(ns, 'path');
    path.setAttribute('d', ICONS[name]);
    svg.appendChild(path);
    return svg;
  }

  function buildConfirm() {
    var root = el('dialog', 'confirm-overlay');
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
    root.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        hideConfirm();
      }
    });
    document.body.appendChild(root);

    STATE.confirm = root;
    STATE.fields = list;
    STATE.warning = warn;
    STATE.title = title;
    STATE.goBtn = goBtn;
    STATE.cancelBtn = cancel;
  }

  function showConfirm() {
    if (!STATE.confirm) buildConfirm();
    var root = STATE.confirm;
    if (typeof root.showModal === 'function') {
      if (!root.open) root.showModal();
    } else {
      root.setAttribute('open', '');
    }
    STATE.goBtn.disabled = false;
    root.classList.add('open');
    if (STATE.cancelBtn) STATE.cancelBtn.focus();
  }

  function hideConfirm() {
    var root = STATE.confirm;
    if (!root) return;
    if (typeof root.close === 'function') {
      if (root.open) root.close();
    } else {
      root.removeAttribute('open');
    }
    root.classList.remove('open');
    if (STATE.install) STATE.install.focus();
  }

  function setRow(label, value) {
    var dt = el('dt', '', label);
    var dd = el('dd', '', value || STATE.txt('confirm.unknown'));
    STATE.fields.appendChild(dt);
    STATE.fields.appendChild(dd);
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
        say((STATE.pkgText && STATE.pkgText(res && res.message)) ||
            (res && res.message) || STATE.txt('settings.add_tool'), true);
        allow(true);
        return;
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

  function build() {
    var root = el('dialog', 'picker-overlay');
    root.id = 'pickerOverlay';
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');

    var card = el('div', 'picker-card');

    var head = el('div', 'picker-head');
    var title = el('h2', 'picker-title', STATE.txt('picker.title'));
    title.id = TITLE_ID;
    root.setAttribute('aria-labelledby', TITLE_ID);
    head.appendChild(title);
    head.appendChild(el('p', 'picker-hint', STATE.txt('picker.hint')));
    card.appendChild(head);

    var bar = el('div', 'picker-bar');
    var up = button('pickerUpBtn', 'picker-btn', STATE.txt('picker.up'));
    up.onclick = function () {
      if (STATE.parent) return load(STATE.parent);
      if (STATE.drives.length) loadDriveList();
    };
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
    note.id = 'pickerNote';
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
  }

  function isOpen() {
    return !!(STATE.root && STATE.root.open);
  }

  function show() {
    if (!STATE.root) build();
    if (typeof STATE.root.showModal === 'function') {
      if (!STATE.root.open) STATE.root.showModal();
    } else {
      STATE.root.setAttribute('open', '');
    }
    STATE.root.classList.add('open');
    if (STATE.up && !STATE.up.disabled) STATE.up.focus();
    else if (STATE.install) STATE.install.focus();
  }

  function hide() {
    if (!STATE.root) return;
    hideConfirm();
    if (typeof STATE.root.close === 'function') {
      if (STATE.root.open) STATE.root.close();
    } else {
      STATE.root.removeAttribute('open');
    }
    STATE.root.classList.remove('open');
    if (STATE.opener && STATE.opener.focus) STATE.opener.focus();
  }

  function say(text, bad) {
    STATE.note.textContent = text || '';
    STATE.note.className = 'picker-note' + (bad ? ' bad' : '');
  }

  function allow(yes) {
    STATE.install.disabled = !yes;
  }

  function folderRow(label, className, onClick) {
    var row = el('button', 'picker-row' + (className ? ' ' + className : ''));
    row.type = 'button';
    row.appendChild(glyph('folder'));
    row.appendChild(el('span', 'picker-name', label));
    row.onclick = onClick;
    return row;
  }

  function driveItems() {
    STATE.drives.forEach(function (drive) {
      STATE.list.appendChild(folderRow(drive, 'picker-drive',
                                       function () { load(drive); }));
    });
  }

  function render(data) {
    STATE.list.innerHTML = '';
    STATE.file = '';
    STATE.folder = (data && data.path) || '';
    STATE.parent = (data && data.parent) || '';
    STATE.drives = (data && data.drives) || [];
    STATE.pathLine.textContent = STATE.folder;
    STATE.up.disabled = !STATE.parent && !STATE.drives.length;
    allow(false);
    if (!data || !data.ok) {
      say((STATE.pkgText && STATE.pkgText(data && data.message)) ||
          (data && data.message) || '', true);
      if (STATE.drives.length) driveItems();
      return;
    }
    driveItems();
    if (!data.entries.length) {
      say(STATE.txt('picker.empty'), false);
      return;
    }
    say(STATE.txt('picker.open_hint'), false);
    data.entries.forEach(function (entry) {
      var row = el('button', 'picker-row');
      row.type = 'button';
      row.appendChild(glyph(entry.dir ? 'folder' : 'file'));
      row.appendChild(el('span', 'picker-name', entry.name));
      if (!entry.dir) {
        row.appendChild(el('span', 'picker-size',
                           Math.max(1, Math.round(entry.size / 1024)) + ' KB'));
      }
      var check = el('span', 'picker-row-check');
      check.setAttribute('aria-hidden', 'true');
      row.appendChild(check);
      row.onclick = function () {
        if (entry.dir) return load(entry.path);
        Array.prototype.forEach.call(STATE.list.children, function (other) {
          other.className = 'picker-row';
          other.removeAttribute('aria-current');
          var mark = other.querySelector('.picker-row-check');
          if (mark) mark.textContent = '';
        });
        row.className = 'picker-row on';
        row.setAttribute('aria-current', 'true');
        var tick = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        tick.setAttribute('viewBox', '0 0 24 24');
        tick.setAttribute('aria-hidden', 'true');
        tick.setAttribute('focusable', 'false');
        tick.setAttribute('class', 'picker-glyph picker-row-tick');
        var tickPath = document.createElementNS('http://www.w3.org/2000/svg', 'path');
        tickPath.setAttribute('d', 'M20 6L9 17l-5-5');
        tick.appendChild(tickPath);
        check.appendChild(tick);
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

  function loadDriveList() {
    STATE.folder = '';
    STATE.file = '';
    STATE.parent = '';
    STATE.pathLine.textContent = '';
    STATE.list.innerHTML = '';
    allow(false);
    STATE.up.disabled = true;
    driveItems();
    say(STATE.txt('picker.drives'), false);
  }

  function go() {
    if (!STATE.file) return say(STATE.txt('picker.pick_first'), true);
    allow(false);
    say(STATE.txt('picker.installing'), false);
    STATE.pending = { catalog: false, id: '', path: STATE.file, replace: false };
    showDetails({ file: STATE.file });
  }

  function installCatalog(id) {
    STATE.pending = { catalog: true, id: id, path: '', replace: false };
    showDetails({ id: id });
  }

  function open(opts) {
    if (STATE.root) {
      if (STATE.root.open) hide();
      STATE.root.remove();
      STATE.root = null;
    }
    STATE.api = opts.api;
    STATE.txt = opts.txt;
    STATE.pkgText = opts.pkgText || null;
    STATE.noteReporter = opts.note || null;
    STATE.onDone = opts.done || null;
    STATE.opener = document.activeElement;
    STATE.drives = [];
    show();
    if (STATE.root && STATE.root.querySelector) {
      var t = STATE.root.querySelector('.picker-title');
      if (t) t.id = TITLE_ID;
    }
    render({ ok: true, path: '', parent: '', entries: [], drives: [] });
    say(STATE.txt('picker.open_hint'), false);
    load('');
  }

  function configure(opts) {
    STATE.api = opts.api || STATE.api;
    STATE.txt = opts.txt || STATE.txt;
    STATE.pkgText = opts.pkgText || STATE.pkgText;
    STATE.noteReporter = opts.note || STATE.noteReporter;
    STATE.onDone = opts.done || STATE.onDone;
  }

  function catalogInstall(entry, replace) {
    var info = entry || {};
    var id = String(info.id || '');
    if (!id) return Promise.resolve({ ok: false, message: 'unknown_tool' });
    STATE.pending = { catalog: true, id: id, path: '', replace: !!replace };
    if (info.replace && !replace) {
      fillConfirm(info, true);
      return Promise.resolve({ ok: false, message: 'already_installed',
                               replace: true });
    }
    fillConfirm(info, false);
    return Promise.resolve({ ok: false, message: 'confirm' });
  }

  window.ScriniumPicker = { open: open, close: hide, configure: configure,
                            catalog: catalogInstall };
})();

/* the small popup menu both pages use: roles, arrow keys, Escape, focus back */
(function () {
  'use strict';

  var MENU = null;
  var ANCHOR = null;
  var KEY_BOUND = false;

  function items() {
    if (!MENU || !MENU.querySelectorAll) return [];
    return Array.prototype.slice.call(
      MENU.querySelectorAll('[role="menuitemradio"], [role="menuitem"]'));
  }

  function close(restoreFocus) {
    if (!MENU) return;
    if (MENU.parentNode) MENU.parentNode.removeChild(MENU);
    var anchor = ANCHOR;
    MENU = null;
    ANCHOR = null;
    if (anchor) anchor.setAttribute('aria-expanded', 'false');
    if (restoreFocus && anchor && anchor.focus) anchor.focus();
  }

  function onKey(ev) {
    if (!MENU) return;
    var list = items();
    if (!list.length) return;
    var at = list.indexOf(document.activeElement);
    if (ev.key === 'ArrowDown') {
      list[(at < 0 ? 0 : at + 1) % list.length].focus();
    } else if (ev.key === 'ArrowUp') {
      list[at < 0 ? list.length - 1 : (at - 1 + list.length) % list.length].focus();
    } else if (ev.key === 'Home') {
      list[0].focus();
    } else if (ev.key === 'End') {
      list[list.length - 1].focus();
    } else if (ev.key === 'Escape') {
      close(true);
    } else if (ev.key === 'Tab') {
      close(false);
      return;
    } else {
      return;
    }
    ev.preventDefault();
    ev.stopPropagation();
  }

  function option(value, label, kind) {
    return { value: value, label: label, kind: kind || 'radio' };
  }

  function menuCheckIcon() {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'ico scrinium-menu-tick');
    var path = document.createElementNS(ns, 'path');
    path.setAttribute('d', 'M20 6L9 17l-5-5');
    svg.appendChild(path);
    return svg;
  }

  function show(anchor, entries, current, choose, label) {
    close(false);
    var menu = document.createElement('div');
    menu.className = 'scrinium-menu';
    menu.setAttribute('role', 'menu');
    menu.setAttribute('aria-label', label || '');
    menu.setAttribute('tabindex', '-1');
    entries.forEach(function (entry) {
      var selected = entry.value === current;
      var b = document.createElement('button');
      b.type = 'button';
      b.tabIndex = -1;
      b.className = 'scrinium-menu-item' + (selected ? ' is-selected' : '') + (entry.danger ? ' is-danger' : '');
      b.setAttribute('role', entry.kind === 'item' ? 'menuitem' : 'menuitemradio');
      if (entry.kind !== 'item') b.setAttribute('aria-checked', selected ? 'true' : 'false');
      var text = document.createElement('span');
      text.className = 'scrinium-menu-label';
      text.textContent = entry.label;
      b.appendChild(text);
      var check = document.createElement('span');
      check.className = 'scrinium-menu-check';
      if (selected) check.appendChild(menuCheckIcon());
      b.appendChild(check);
      b.onclick = function (ev) {
        ev.stopPropagation();
        close(false);
        choose(entry.value);
      };
      menu.appendChild(b);
    });
    menu.onkeydown = onKey;
    document.body.appendChild(menu);
    var r = anchor.getBoundingClientRect();
    var top = r.bottom + 6;
    if (top + menu.offsetHeight > window.innerHeight - 8) {
      top = Math.max(8, r.top - menu.offsetHeight - 6);
    }
    var left = r.left;
    if (left + menu.offsetWidth > window.innerWidth - 8) left = r.right - menu.offsetWidth;
    left = Math.max(8, Math.min(left, window.innerWidth - menu.offsetWidth - 8));
    menu.style.top = top + 'px';
    menu.style.left = left + 'px';
    MENU = menu;
    ANCHOR = anchor;
    anchor.setAttribute('aria-expanded', 'true');
    if (!KEY_BOUND) {
      KEY_BOUND = true;
      document.addEventListener('click', function () { close(false); });
      document.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape' && MENU) {
          close(true);
          ev.preventDefault();
        }
      });
    }
    var target = menu.querySelector('[aria-checked="true"]') || menu.querySelector('button');
    if (target) target.focus();
  }

  window.ScriniumMenu = { open: show, close: close, item: option };
})();
