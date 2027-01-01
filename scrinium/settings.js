(function () {
  'use strict';

  function storedTheme() {
    // webkitgtk has no localStorage for file urls, so never let it throw
    try {
      var saved = localStorage.getItem('scrinium_theme');
      return (saved === 'dark' || saved === 'light' || saved === 'system') ? saved : null;
    } catch (e) {
      return null;
    }
  }

  function saveTheme(m) {
    try {
      localStorage.setItem('scrinium_theme', m);
    } catch (e) {
      // nothing to persist, the window still themes itself
    }
  }

  var themeMode = 'system';

  function applyTheme(mode) {
    if (mode === 'dark' || mode === 'light' || mode === 'system') themeMode = mode;
    var m = themeMode;
    saveTheme(m);
    var isDark = m === 'dark' || (m === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.classList.toggle('dark', isDark);
    document.querySelectorAll('.theme-pill').forEach(function (btn) {
      var on = btn.getAttribute('data-theme-choice') === m;
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.classList.remove('bg-primary', 'text-on-primary');
      // set on the element itself: escapes every specificity trap in the stylesheet.
      btn.style.backgroundColor = on ? (isDark ? '#A8C7FA' : '#D5E3FF') : '';
      btn.style.color = on ? '#103158' : '';
    });
  }
  applyTheme(storedTheme());

  function syncGui(gui) {
    var current = gui === 'legacy' ? 'legacy' : 'modern';
    document.querySelectorAll('.gui-pill').forEach(function (btn) {
      var on = btn.getAttribute('data-gui-choice') === current;
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  window.addEventListener('unhandledrejection', function (ev) {
    showStatus(String((ev && ev.reason && ev.reason.message) || (ev && ev.reason) || 'Promise rejected'), true);
  });

  // lang and theme before paint: the page starts in English and the
  // configured language and theme follow as soon as they are known.
  (function () {
    try {
      var saved = localStorage.getItem('scrinium_lang');
      if (saved === 'de' || saved === 'en') document.documentElement.lang = saved;
    } catch (e) {
      // no storage for file urls, the data read sets the language later
    }
  })();

  var API = null;
  var DATA = null;
  var UPDATE_INFO = null;
  var UPDATE_BUSY = '';
  var UPDATE_MESSAGE = '';
  var UPDATE_SHOW_INSTALL = false;

  function fill(key, values) {
    var text = txt(key);
    Object.keys(values || {}).forEach(function (name) {
      text = text.replace('{' + name + '}', values[name]);
    });
    return text;
  }

  function renderUpdate() {
    var status = document.getElementById('updateStatus');
    var meta = document.getElementById('updateMeta');
    var notes = document.getElementById('updateNotes');
    var install = document.getElementById('updateInstallBtn');
    var check = document.getElementById('updateCheckBtn');
    if (!status) return;
    if (UPDATE_BUSY) status.textContent = txt(UPDATE_BUSY);
    else if (UPDATE_MESSAGE) status.textContent = UPDATE_MESSAGE;
    else if (UPDATE_INFO) status.textContent = UPDATE_INFO.message || '';
    else status.textContent = txt('settings.update_never');
    if (meta) {
      var parts = [];
      if (UPDATE_INFO && UPDATE_INFO.current) {
        parts.push(fill('settings.update_installed', {version: UPDATE_INFO.current}));
      } else if (DATA && DATA.version) {
        parts.push(fill('settings.update_installed', {version: DATA.version}));
      }
      if (UPDATE_INFO && UPDATE_INFO.size_h) {
        parts.push(fill('settings.update_size', {size: UPDATE_INFO.size_h}));
      }
      meta.textContent = parts.join(' · ');
    }
    if (notes) {
      var body = (UPDATE_INFO && UPDATE_INFO.available && UPDATE_INFO.notes) ? UPDATE_INFO.notes : '';
      notes.textContent = body ? txt('settings.update_notes') + '\n' + body : '';
      notes.classList.toggle('hidden', !body);
    }
    if (install) {
      install.classList.toggle('hidden', !UPDATE_SHOW_INSTALL || !!UPDATE_BUSY);
      install.disabled = !!UPDATE_BUSY;
    }
    if (check) {
      check.disabled = !!UPDATE_BUSY;
    }
  }

  function checkForUpdate() {
    if (!API) return;
    UPDATE_BUSY = 'settings.update_checking';
    UPDATE_MESSAGE = '';
    UPDATE_SHOW_INSTALL = false;
    renderUpdate();
    API.update_check().then(function (res) {
      UPDATE_BUSY = '';
      UPDATE_INFO = res || {};
      UPDATE_SHOW_INSTALL = !!(res && res.ok && res.available);
      if (res && !res.ok) {
        UPDATE_MESSAGE = fill('settings.update_failed', {reason: res.error || res.message || ''});
      } else {
        UPDATE_MESSAGE = '';
      }
      renderUpdate();
    });
  }

  function installUpdate() {
    if (!API) return;
    UPDATE_BUSY = 'settings.update_installing';
    UPDATE_SHOW_INSTALL = false;
    renderUpdate();
    API.update_install().then(function (res) {
      UPDATE_BUSY = '';
      if (res && res.info) UPDATE_INFO = res.info;
      UPDATE_SHOW_INSTALL = false;
      if (res && res.status === 'no_source') {
        UPDATE_MESSAGE = res.message || txt('update.no_source');
      } else if (res && res.ok) {
        UPDATE_MESSAGE = res.restart ? txt('settings.update_restart') : (res.message || '');
      } else {
        UPDATE_MESSAGE = fill('settings.update_failed', {
          reason: (res && (res.message || res.status)) || ''
        });
      }
      renderUpdate();
    });
  }

  function ready() {
    // pywebview sets empty api object first, then methods
    function isReady() {
      return !!(window.pywebview && window.pywebview.api && typeof window.pywebview.api.settings_read === 'function');
    }
    return new Promise(function (resolve) {
      if (isReady()) return resolve(window.pywebview.api);
      var n = 0;
      var t = setInterval(function () {
        n += 1;
        if (isReady() || n > 100) {
          clearInterval(t);
          resolve(isReady() ? window.pywebview.api : null);
        }
      }, 40);
    });
  }

  function txt(k) {
    return (DATA && DATA.texts && DATA.texts[k]) ? DATA.texts[k] : '';
  }

  var STATUS = null;

  function showStatus(message, danger) {
    document.querySelectorAll('.settings-status').forEach(function (old) {
      old.classList.add('hidden');
    });
    if (!STATUS) {
      var host = document.querySelector('h1');
      if (!host) return;
      STATUS = document.createElement('p');
      STATUS.setAttribute('role', 'status');
      STATUS.setAttribute('aria-live', 'polite');
      STATUS.className = 'settings-status font-body text-body-md px-gutter-lg';
      host.parentNode.appendChild(STATUS);
    }
    STATUS.textContent = message || '';
    STATUS.classList.toggle('text-error', !!danger);
    STATUS.classList.toggle('hidden', !message);
  }

  function renderTools(dat) {
    DATA = dat || {};
    document.documentElement.lang = DATA.language === 'de' ? 'de' : 'en';
    try {
      localStorage.setItem('scrinium_lang', DATA.language === 'de' ? 'de' : 'en');
    } catch (e) {
      // no storage for file urls, the language still lands on the document
    }
    document.title = txt('settings.title');

    var langTxt = document.getElementById('settingsLanguageLabel');
    if (langTxt && dat.language) langTxt.textContent = dat.language === 'de' ? 'Deutsch' : 'English';
    syncGui(dat.gui);
    renderUpdate();

    var list = document.getElementById('settingsToolList');
    if (!list) return;
    list.innerHTML = '';
    // One row per tool. A loaded tool already carries its folder path, so its
    // own_tools entry is folded in instead of producing a second row; an own
    // entry that could not be loaded stays listed as a plain removal row.
    var listed = {};
    (dat.tools || []).forEach(function (t) {
      listed[norm(t.path)] = true;
      listed[norm(osName(t.path))] = true;
    });
    var tools = (dat.tools || []).map(function (t) {
      return { id: t.id, name: t.name || t.id, on: !!t.on, path: t.path || '' };
    });
    (dat.own_tools || []).forEach(function (t) {
      if (typeof t === 'string') {
        if (listed[norm(t)] || listed[norm(osName(t))]) return;
        tools.push({ name: osName(t), path: t });
        return;
      }
      if (!t || !t.path) return;
      if (listed[norm(t.path)] || listed[norm(t.id)] || listed[norm(t.name)]) return;
      tools.push({ id: t.id || '', name: t.name || t.id || osName(t.path),
        path: t.path, on: !!t.on });
    });
    tools.forEach(function (t) {
      var row = document.createElement('div');
      row.className = 'flex items-center justify-between gap-gutter-md px-gutter-lg py-gutter-sm';
      var left = document.createElement('div');
      left.className = 'min-w-0';
      var title = document.createElement('div');
      title.className = 'text-title-md text-on-surface truncate';
      title.textContent = t.name || t.id || t.path || 'Tool';
      left.appendChild(title);
      row.appendChild(left);

      if (t.id) {
        var sel = document.createElement('button');
        sel.type = 'button';
        sel.setAttribute('aria-pressed', t.on ? 'true' : 'false');
        sel.className = 'pkg-status-btn rounded-full px-gutter-md py-gutter-xs border cursor-pointer font-label text-label-lg ' + (t.on
          ? 'bg-success-container text-on-success-container border-outline-variant'
          : 'bg-surface-container-high text-on-surface-variant border-outline-variant');
        sel.textContent = t.on ? txt('settings.active') : txt('settings.off');
        sel.onclick = function () {
          if (!API) return;
          API.toggle_tool(t.id, !t.on).then(load);
        };
        row.appendChild(sel);
      }
      if (t.path) {
        var rm = document.createElement('button');
        rm.type = 'button';
        rm.className = 'pkg-uninstall-btn rounded-full px-gutter-md py-gutter-xs border border-outline-variant text-error cursor-pointer';
        rm.textContent = txt('settings.remove');
        rm.onclick = function () {
          if (!API) return;
          confirmRemove(t.name || t.id || t.path, function () {
            API.settings_remove_tool(t.path).then(load);
          });
        };
        row.appendChild(rm);
      }
      list.appendChild(row);
    });
    // with no tools the empty box disappears as well.
    list.classList.toggle('hidden', tools.length === 0);
  }

  function norm(value) {
    return String(value || '').replace(/\\/g, '/').replace(/\/+$/, '').toLowerCase();
  }

  function osName(path) {
    return String(path || '').split(/[\\/]/).pop().replace(/^_/, '');
  }

  function confirmRemove(name, done) {
    var host = document.querySelector('h1');
    if (!host) return;
    var scrim = document.createElement('div');
    scrim.className = 'settings-scrim flex items-center justify-center p-gutter-md';
    scrim.setAttribute('role', 'alertdialog');
    scrim.setAttribute('aria-modal', 'true');
    scrim.setAttribute('aria-label', txt('settings.remove_title'));
    var box = document.createElement('div');
    box.className = 'max-w-md w-full rounded-lg bg-surface-container border border-outline-variant p-gutter-lg flex flex-col gap-gutter-md';
    var title = document.createElement('h2');
    title.className = 'font-headline text-title-lg text-on-surface';
    title.textContent = txt('settings.remove_title');
    var text = document.createElement('p');
    text.className = 'font-body text-body-md text-on-surface-variant';
    text.textContent = txt('settings.remove_text').replace('{name}', name);
    var actions = document.createElement('div');
    actions.className = 'flex items-center justify-end gap-gutter-sm';
    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'min-h-[48px] px-gutter-lg rounded-full border border-outline-variant font-label text-label-lg text-on-surface';
    cancel.textContent = txt('settings.cancel');
    var ok = document.createElement('button');
    ok.type = 'button';
    ok.className = 'min-h-[48px] px-gutter-lg rounded-full border border-error font-label text-label-lg text-error';
    ok.textContent = txt('settings.remove');
    actions.appendChild(cancel);
    actions.appendChild(ok);
    box.appendChild(title);
    box.appendChild(text);
    box.appendChild(actions);
    scrim.appendChild(box);
    host.parentNode.appendChild(scrim);
    function close() {
      if (scrim.parentNode) scrim.parentNode.removeChild(scrim);
    }
    cancel.onclick = close;
    ok.onclick = function () {
      close();
      done();
    };
    ok.focus();
  }

  function renderCatalog(data) {
    var list = document.getElementById('settingsCatalogList');
    var note = document.getElementById('settingsCatalogNote');
    if (!list) return;
    list.innerHTML = '';
    list.classList.add('hidden');
    if (!data || !data.ok) {
      if (note) note.textContent = txt('settings.catalog_error').replace('{reason}', pkgMessage((data && data.message) || ''));
      return;
    }
    var rows = data.entries || [];
    if (!rows.length) {
      if (note) note.textContent = txt('settings.catalog_empty');
      return;
    }
    if (note) note.textContent = txt('settings.catalog_hint');
    rows.forEach(function (entry) {
      var row = document.createElement('div');
      row.className = 'flex items-center justify-between gap-gutter-md px-gutter-lg py-gutter-sm';

      var left = document.createElement('div');
      left.className = 'min-w-0';
      var title = document.createElement('div');
      title.className = 'text-title-md text-on-surface truncate';
      title.textContent = entry.name + (entry.version ? ' ' + entry.version : '');
      left.appendChild(title);

      if (entry.description) {
        var desc = document.createElement('div');
        desc.className = 'text-body-md text-on-surface-variant';
        desc.textContent = entry.description;
        left.appendChild(desc);
      }

      var source = document.createElement('div');
      source.className = 'text-label-sm text-on-surface-variant truncate';
      source.textContent = txt('settings.catalog_source').replace('{repo}', entry.repo);
      left.appendChild(source);
      row.appendChild(left);

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'shrink-0 rounded-full px-gutter-md py-gutter-xs border font-label text-label-lg cursor-pointer ' + (entry.installed && !entry.update
        ? 'border-outline-variant text-on-surface-variant'
        : 'border-primary text-primary');
      btn.textContent = entry.installed
        ? txt('settings.catalog_update')
        : txt('settings.catalog_install');
      btn.disabled = false;
      btn.setAttribute('data-updating', '0');
      btn.onclick = function () {
        if (!API || btn.disabled) return;
        if (!entry.installed) {
          ScriniumPicker.catalog(entry);
          return API.settings_catalog_read().then(renderCatalog);
        }
        btn.disabled = true;
        btn.setAttribute('data-updating', '1');
        return API.settings_catalog_update(entry.id).then(function (res) {
          if (res && res.text && note) note.textContent = res.text;
          return API.settings_catalog_read();
        }).then(renderCatalog);
      };
      row.appendChild(btn);
      list.appendChild(row);
    });
    list.classList.remove('hidden');
  }


  function applyI18n() {
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (key) el.textContent = txt(key);
    });
    document.querySelectorAll('[data-i18n-aria-label]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-aria-label');
      if (key) el.setAttribute('aria-label', txt(key));
    });
  }

  function load() {
    if (!API) return;
    API.settings_read().then(function (dat) {
      DATA = dat || {};
      applyTheme(DATA.theme || 'system');
      renderTools(dat);
      applyI18n();
      document.title = txt('settings.title');
    });
  }

  function pkgMessage(code) {
    if (!code) return '';
    return txt('error.package.' + code) || String(code);
  }

  function start() {
    document.querySelectorAll('.theme-pill').forEach(function (btn) {
      btn.onclick = function () {
        var value = btn.getAttribute('data-theme-choice');
        applyTheme(value);
        if (API) API.settings_set_theme(value).then(load);
      };
    });
    var closeBtn = document.getElementById('settingsCloseBtn');
    if (closeBtn) closeBtn.onclick = function () { if (API) API.close_settings(); };

    ready().then(function (api) {
      API = api;
      if (!api) return;
      var langBtn = document.getElementById('settingsLanguageBtn');
      if (langBtn) langBtn.onclick = function (ev) {
        ev.stopPropagation();
        ScriniumMenu.open(langBtn, [
          { value: 'en', label: 'English' },
          { value: 'de', label: 'Deutsch' }
        ], (DATA && DATA.language) || 'en', function (v) {
          api.settings_set_language(v).then(load);
        });
      };
      document.querySelectorAll('.gui-pill').forEach(function (btn) {
        btn.onclick = function () {
          if (!API) return;
          var value = btn.getAttribute('data-gui-choice');
          syncGui(value);
          API.settings_set_gui(value).then(function () {
            if (API) API.close_settings();
          });
        };
      });
      var exportBtn = document.getElementById('settingsExportBtn');
      if (exportBtn) exportBtn.onclick = function () {
        if (!API || !API.export_toolcfg) return;
        API.export_toolcfg('').then(function (res) {
          if (res && res.ok) showStatus(fill('settings.export_done', { path: res.path || '' }));
          else if (res && res.message && res.message !== 'cancelled') showStatus(fill('settings.export_failed', { reason: res.message }), true);
        }).catch(function (err) { showStatus(fill('settings.export_failed', { reason: String((err && err.message) || err) }), true); });
      };
      var importBtn = document.getElementById('settingsImportBtn');
      if (importBtn) importBtn.onclick = function () {
        if (!API || !API.import_toolcfg) return;
        API.import_toolcfg('').then(function (res) {
          if (res && res.ok) { showStatus(fill('settings.import_done', { path: res.path || '' })); load(); }
          else if (res && res.message && res.message !== 'cancelled') showStatus(fill('settings.import_failed', { reason: res.message }), true);
        }).catch(function (err) { showStatus(fill('settings.import_failed', { reason: String((err && err.message) || err) }), true); });
      };
      var updateCheckBtn = document.getElementById('updateCheckBtn');
      if (updateCheckBtn) updateCheckBtn.onclick = checkForUpdate;
      var updateInstallBtn = document.getElementById('updateInstallBtn');
      if (updateInstallBtn) updateInstallBtn.onclick = installUpdate;
      var addBtn = document.getElementById('settingsAddToolBtn');
      if (addBtn) addBtn.onclick = function () {
        ScriniumPicker.open({
          api: api,
          txt: txt,
          pkgText: pkgMessage,
          done: function () { load(); }
        });
      };
      var catBtn = document.getElementById('settingsCatalogBtn');
      if (catBtn) catBtn.onclick = function () {
        var note = document.getElementById('settingsCatalogNote');
        if (note) note.textContent = txt('settings.catalog_running');
        ScriniumPicker.configure({
          api: api,
          txt: txt,
          pkgText: pkgMessage,
          done: function () { load(); }
        });
        api.settings_catalog_read().then(renderCatalog);
      };
      load();
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
