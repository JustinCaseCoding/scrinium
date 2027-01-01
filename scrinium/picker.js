/* the package picker, drawn inside the window so both pages share one design */
(function () {
  'use strict';

  var STATE = { root: null, list: null, pathLine: null, note: null,
                install: null, up: null, file: '', folder: '', parent: '',
                api: null, txt: null, pkgText: null, noteReporter: null,
                onDone: null, opener: null };

  var TITLE_ID = 'pickerTitle';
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
    svg.setAttribute('class', 'picker-glyph');
    var path = document.createElementNS(ns, 'path');
    path.setAttribute('d', ICONS[name]);
    svg.appendChild(path);
    return svg;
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
      row.appendChild(glyph(entry.dir ? 'folder' : 'file'));
      row.appendChild(el('span', 'picker-name', entry.name));
      if (!entry.dir) {
        row.appendChild(el('span', 'picker-size',
                           Math.max(1, Math.round(entry.size / 1024)) + ' KB'));
      }
      row.onclick = function () {
        if (entry.dir) return load(entry.path);
        Array.prototype.forEach.call(STATE.list.children, function (other) {
          other.className = 'picker-row';
          other.removeAttribute('aria-current');
        });
        row.className = 'picker-row on';
        row.setAttribute('aria-current', 'true');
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
    show();
    if (STATE.root && STATE.root.querySelector) {
      var t = STATE.root.querySelector('.picker-title');
      if (t) t.id = TITLE_ID;
    }
    render({ ok: true, path: '', parent: '', entries: [] });
    say(STATE.txt('picker.open_hint'), false);
    load('');
  }

  window.ScriniumPicker = { open: open, close: hide };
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
