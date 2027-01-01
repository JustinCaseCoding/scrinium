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
      btn.classList.remove('bg-light-primary', 'dark:bg-dark-primary',
                           'text-light-on-primary', 'dark:text-dark-on-primary');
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
    console.error(ev ? ev.reason : 'Promise rejected');
  });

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
    return (DATA && DATA.texts && DATA.texts[k]) ? DATA.texts[k] : k;
  }

  function renderTools(dat) {
    DATA = dat || {};
    if (DATA.lang) document.documentElement.lang = DATA.lang;
    var h1 = document.querySelector('h1');
    if (h1) h1.textContent = txt('settings.title');
    var genH = document.getElementById('generalHeading');
    if (genH) genH.textContent = txt('settings.language');
    var toolH = document.getElementById('toolMgmtHeading');
    if (toolH) toolH.textContent = txt('settings.tools');

    var langTxt = document.getElementById('settingsLanguageLabel');
    if (langTxt && dat.language) langTxt.textContent = dat.language === 'de' ? 'Deutsch' : 'English';
    syncGui(dat.gui);
    renderUpdate();

    var list = document.getElementById('settingsToolList');
    if (!list) return;
    list.innerHTML = '';
    var tools = (dat.tools || []).concat(dat.own_tools || []);
    tools.forEach(function (t) {
      var row = document.createElement('div');
      row.className = 'flex items-center justify-between gap-gutter-md px-gutter-lg py-gutter-sm';
      var left = document.createElement('div');
      left.className = 'min-w-0';
      var title = document.createElement('div');
      title.className = 'text-title-md text-light-on-surface dark:text-dark-on-surface truncate';
      title.textContent = (typeof t === 'string') ? t : (t.name || t.id || t.path || 'Tool');
      left.appendChild(title);
      row.appendChild(left);

      if (t && t.id) {
        var on = !!t.on;
        var sel = document.createElement('button');
        sel.type = 'button';
        sel.className = 'pkg-status-btn rounded-full px-gutter-md py-gutter-xs border cursor-pointer font-label text-label-lg ' + (on
          ? 'bg-light-success-container dark:bg-dark-success-container text-light-on-success-container dark:text-dark-on-success-container border-light-outline-variant dark:border-dark-outline-variant'
          : 'bg-light-surface-container-high dark:bg-dark-surface-container-high text-light-on-surface-variant dark:text-dark-on-surface-variant border-light-outline-variant dark:border-dark-outline-variant');
        sel.textContent = on ? txt('settings.active') : txt('settings.off');
        sel.onclick = function () {
          if (!API) return;
          API.toggle_tool(t.id, !on).then(load);
        };
        row.appendChild(sel);
      } else if (t && t.path) {
        var rm = document.createElement('button');
        rm.className = 'pkg-uninstall-btn rounded-full px-gutter-md py-gutter-xs border border-light-outline-variant dark:border-dark-outline-variant text-light-error dark:text-dark-error cursor-pointer';
        rm.textContent = txt('settings.remove');
        rm.onclick = function () {
          if (!API) return;
          API.settings_remove_tool(t.path).then(load);
        };
        row.appendChild(rm);
      }
      list.appendChild(row);
    });
    // with no tools the empty box disappears as well.
    list.classList.toggle('hidden', tools.length === 0);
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
      title.className = 'text-title-md text-light-on-surface dark:text-dark-on-surface truncate';
      title.textContent = entry.name + (entry.version ? ' ' + entry.version : '');
      left.appendChild(title);

      if (entry.description) {
        var desc = document.createElement('div');
        desc.className = 'text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant';
        desc.textContent = entry.description;
        left.appendChild(desc);
      }

      var source = document.createElement('div');
      source.className = 'text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant truncate';
      source.textContent = txt('settings.catalog_source').replace('{repo}', entry.repo);
      left.appendChild(source);
      row.appendChild(left);

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'shrink-0 rounded-full px-gutter-md py-gutter-xs border font-label text-label-lg cursor-pointer ' + (entry.installed && !entry.update
        ? 'border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface-variant dark:text-dark-on-surface-variant'
        : 'border-light-primary dark:border-dark-primary text-light-primary dark:text-dark-primary');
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
    var key = 'error.package.' + code;
    return txt(key);
  }

  function start() {
    document.querySelectorAll('.theme-pill').forEach(function (btn) {
      btn.onclick = function () {
        var value = btn.getAttribute('data-theme-choice');
        applyTheme(value);
        if (API) API.settings_set_theme(value).then(load);
      };
    });
    document.querySelectorAll('[data-component-id="button-icon"], [data-component-id="button-secondary"]').forEach(function (b) { b.onclick = function () { if (API) API.close_settings(); }; });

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
