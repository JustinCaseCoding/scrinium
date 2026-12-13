/* the package picker, drawn inside the window so both pages share one design */
(function () {
  'use strict';

  var STATE = { root: null, list: null, pathLine: null, note: null,
                install: null, up: null, file: '', folder: '', parent: '',
                api: null, txt: null, pkgText: null, noteReporter: null,
                onDone: null };

  var KEY_BOUND = false;

  var ROW = 'w-full text-left flex items-center gap-gutter-md px-gutter-lg py-gutter-sm rounded-lg font-body text-body-md text-light-on-surface dark:text-dark-on-surface hover:bg-light-surface-container-high dark:hover:bg-dark-surface-container-high';
  var ROW_ON = ROW + ' ring-1 ring-light-primary dark:ring-dark-primary bg-light-surface-container-high dark:bg-dark-surface-container-high';

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(id, className) {
    var node = el('button', className);
    node.type = 'button';
    node.id = id;
    return node;
  }

  function build() {
    var root = el('div', 'hidden fixed inset-0 z-[120] items-center justify-center bg-black/60 backdrop-blur-sm');
    root.id = 'pickerOverlay';

    var card = el('div', 'w-[680px] max-w-[92vw] h-[min(560px,78vh)] flex flex-col rounded-[28px] overflow-hidden bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant shadow-2xl');

    var head = el('div', 'px-gutter-lg pt-gutter-lg pb-gutter-md border-b border-light-outline-variant dark:border-dark-outline-variant');
    head.appendChild(el('h2', 'font-headline text-title-md text-light-on-surface dark:text-dark-on-surface')).textContent = STATE.txt('picker.title');
    head.appendChild(el('p', 'mt-gutter-xs font-body text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant')).textContent = STATE.txt('picker.hint');
    card.appendChild(head);

    var bar = el('div', 'flex items-center gap-gutter-sm px-gutter-lg py-gutter-sm border-b border-light-outline-variant dark:border-dark-outline-variant');
    var up = button('pickerUpBtn', 'shrink-0 inline-flex items-center gap-gutter-xs h-9 px-gutter-md rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high border border-light-outline-variant dark:border-dark-outline-variant font-label text-label-md text-light-on-surface dark:text-dark-on-surface hover:opacity-90');
    up.appendChild(el('span', 'text-light-on-surface-variant dark:text-dark-on-surface-variant', '\u2191'));
    up.appendChild(el('span', null, STATE.txt('picker.up')));
    up.onclick = function () { if (STATE.parent) load(STATE.parent); };
    bar.appendChild(up);
    var home = button('pickerHomeBtn', 'shrink-0 inline-flex items-center h-9 px-gutter-md rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high border border-light-outline-variant dark:border-dark-outline-variant font-label text-label-md text-light-on-surface dark:text-dark-on-surface hover:opacity-90');
    home.textContent = STATE.txt('picker.home');
    home.onclick = function () { load(''); };
    bar.appendChild(home);
    var pathLine = el('span', 'min-w-0 truncate font-body text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant');
    bar.appendChild(pathLine);
    card.appendChild(bar);

    var list = el('div', 'flex-1 min-h-0 overflow-y-auto py-gutter-xs');
    card.appendChild(list);

    var foot = el('div', 'flex items-center justify-between gap-gutter-md px-gutter-lg py-gutter-md border-t border-light-outline-variant dark:border-dark-outline-variant');
    var note = el('span', 'min-w-0 truncate font-body text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant');
    foot.appendChild(note);
    var actions = el('div', 'flex items-center gap-gutter-sm shrink-0');
    var cancel = button('pickerCancelBtn', 'inline-flex items-center justify-center min-h-[44px] px-gutter-lg rounded-full bg-light-surface-container-high dark:bg-dark-surface-container-high text-light-on-surface dark:text-dark-on-surface font-label text-label-lg border border-light-outline-variant dark:border-dark-outline-variant hover:opacity-90');
    cancel.textContent = STATE.txt('picker.cancel');
    cancel.onclick = function () { hide(); };
    actions.appendChild(cancel);
    var install = button('pickerInstallBtn', 'inline-flex items-center justify-center min-h-[44px] px-gutter-xl rounded-full bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed');
    install.textContent = STATE.txt('picker.install');
    install.disabled = true;
    install.onclick = go;
    actions.appendChild(install);
    foot.appendChild(actions);
    card.appendChild(foot);

    root.appendChild(card);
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
        if (ev.key === 'Escape' && STATE.root && !STATE.root.classList.contains('hidden')) hide();
      });
    }
  }

  function show() {
    if (!STATE.root) build();
    STATE.root.classList.remove('hidden');
    STATE.root.classList.add('flex');
  }

  function hide() {
    if (!STATE.root) return;
    STATE.root.classList.add('hidden');
    STATE.root.classList.remove('flex');
  }

  function say(text, bad) {
    STATE.note.textContent = text || '';
    STATE.note.className = 'min-w-0 truncate font-body text-label-md ' + (bad
      ? 'text-light-error dark:text-dark-error'
      : 'text-light-on-surface-variant dark:text-dark-on-surface-variant');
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
      say(STATE.pkgText ? STATE.pkgText(data && data.message) : (data && data.message), true);
      return;
    }
    if (!data.entries.length) {
      say(STATE.txt('picker.empty'), false);
      return;
    }
    say(STATE.txt('picker.open_hint'), false);
    data.entries.forEach(function (entry) {
      var row = el('button', ROW);
      row.type = 'button';
      row.appendChild(el('span', 'shrink-0 w-5 text-center text-light-on-surface-variant dark:text-dark-on-surface-variant',
                         entry.dir ? '\u25B8' : '\u25AB'));
      row.appendChild(el('span', 'min-w-0 flex-1 truncate', entry.name));
      if (!entry.dir) {
        row.appendChild(el('span', 'shrink-0 font-label text-label-md text-light-on-surface-variant dark:text-dark-on-surface-variant',
                           Math.max(1, Math.round(entry.size / 1024)) + ' KB'));
      }
      row.onclick = function () {
        if (entry.dir) return load(entry.path);
        Array.prototype.forEach.call(STATE.list.children, function (other) {
          other.className = ROW;
        });
        row.className = ROW_ON;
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
    say(STATE.txt('settings.catalog_running'), false);
    STATE.api.install_package(STATE.file).then(function (res) {
      if (!res || !res.ok) {
        allow(true);
        return say((STATE.pkgText && STATE.pkgText(res && res.message)) || STATE.txt('addTool'), true);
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
