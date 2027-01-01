(function () {
  'use strict';

  var SVG_MAP = {
    add: '<path d="M12 5v14M5 12h14"/>',
    arrow_back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    arrow_forward: '<path d="M5 12h14M12 5l7 7-7 7"/>',
    close: '<path d="M18 6L6 18M6 6l12 12"/>',
    computer: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    dark_mode: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    delete_outline: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
    extension: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    extension_off: '<path d="M2 2l20 20M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91"/>',
    light_mode: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    offline_bolt: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    picture_as_pdf: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M9 15h6M9 11h6"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    translate: '<path d="M5 8l6 6M4 14l6-6 2-3M2 5h12M7 2h1M22 22l-5-10-5 10M14 18h6"/>',
    folder: '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    undo: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>'
  };
  function iconSvg(name, cls) {
    var p = SVG_MAP[name] || SVG_MAP.extension;
    return '<svg class="ico ' + (cls || '') + '" viewBox="0 0 24 24" aria-hidden="true">' + p + '</svg>';
  }

  function storedTheme() {
    // webkitgtk has no localStorage for file:// pages, so never let it throw
    try {
      var saved = localStorage.getItem('scrinium_theme');
      return (saved === 'dark' || saved === 'light' || saved === 'system') ? saved : null;
    } catch (e) {
      return null;
    }
  }

  var themeMode = 'system';

  function applyTheme(mode) {
    if (mode === 'dark' || mode === 'light' || mode === 'system') themeMode = mode;
    var m = themeMode;
    var isDark = m === 'dark' || (m === 'system' && (!window.matchMedia || window.matchMedia('(prefers-color-scheme: dark)').matches));
    document.documentElement.classList.toggle('dark', isDark);
  }
  applyTheme(storedTheme());
  (function () {
    try {
      var saved = localStorage.getItem('scrinium_lang');
      if (saved === 'de' || saved === 'en') document.documentElement.lang = saved;
    } catch (e) {
      // no storage for file urls
    }
  })();
  window.addEventListener('storage', function (ev) {
    if (ev.key === 'scrinium_theme') applyTheme(ev.newValue);
  });
  if (window.matchMedia) {
    var themeQuery = window.matchMedia('(prefers-color-scheme: dark)');
    if (themeQuery.addEventListener) themeQuery.addEventListener('change', function () { applyTheme(); });
  }

  window.addEventListener('unhandledrejection', function (ev) {
    var msg = (ev && ev.reason) ? String(ev.reason) : 'Unknown error';
    renderLog('error', msg);
  });

  // label alias -> key in scrinium/language/<code>.py
  var ALIASES = {
    sidebarTitle: 'window.tools',
    addTool: 'settings.add_tool',
    settings: 'settings.title',
    emptyTitle: 'window.no_tools',
    emptyDesc: 'window.no_tools_hint',
    runTool: 'window.run_tool',
    running: 'window.running',
    active: 'settings.active',
    disabled: 'settings.off',
    uninstall: 'window.uninstall',
    cancel: 'settings.cancel',
    previewTitle: 'preview',
    noPreview: 'window.no_preview',
    infoTitle: 'window.tool_details',
    authorLbl: 'source',
    permLbl: 'status',
    logsTitle: 'window.status_logs',
    undo: 'undo',
    notConnected: 'window.not_connected',
    settingsFailed: 'window.settings_failed'
  };

  var API = null;
  var STATE = { tools: [], settings: {}, preview: null, result: null, toolUi: null, toolUiError: null };
  var SELECTED = null;
  var VIEW = 'auto';
  var RUNNING = false;
  var PROGRESS = null;
  var CANCEL_SENT = false;
  var PREVIEW_SEQ = 0;

  function lang() {
    return (STATE.settings && STATE.settings.language === 'de') ? 'de' : 'en';
  }
  function txt(k) {
    var t = STATE.texts || {};
    var key = ALIASES[k] || k;
    return t[key] || '';
  }

  function ready() {
    // pywebview sets empty api object first, then methods
    function isReady() {
      return !!(window.pywebview && window.pywebview.api && typeof window.pywebview.api.state === 'function');
    }
    return new Promise(function (resolve) {
      if (isReady()) return resolve(window.pywebview.api);
      var done = false;
      function check() {
        if (!done && isReady()) {
          done = true;
          clearInterval(t);
          resolve(window.pywebview.api);
        }
      }
      window.addEventListener('pywebviewready', check);
      var n = 0;
      var t = setInterval(function () {
        n += 1;
        check();
        if (!done && n > 150) {
          done = true;
          clearInterval(t);
          resolve(null);
        }
      }, 40);
    });
  }

  function renderLog(level, msg) {
    var box = document.getElementById('statusLogsContainer');
    if (box && !window.ScriniumConsole) return legacyLog(box, level, msg);
    if (window.ScriniumConsole) {
      window.ScriniumConsole.append({ level: level || 'info', text: String(msg),
        tool: SELECTED || '', time: new Date().toTimeString().slice(0, 8) });
      return;
    }
  }

  function legacyLog(box, level, msg) {
    var row = document.createElement('div');
    row.className = 'shrink-0 break-words whitespace-pre-wrap ' + (level === 'error'
      ? 'text-error'
      : 'text-on-surface-variant');
    row.textContent = msg;
    box.prepend(row);
    while (box.childNodes.length > 120) {
      box.removeChild(box.lastChild);
    }
  }

  function currentTool() {
    for (var i = 0; i < STATE.tools.length; i++) {
      if (STATE.tools[i].id === SELECTED) return STATE.tools[i];
    }
    return null;
  }

  function applyStaticLabels() {
    document.documentElement.lang = lang();
    try {
      localStorage.setItem('scrinium_lang', lang());
    } catch (e) {
      // no storage for file urls, the state read keeps the language
    }
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var k = el.getAttribute('data-i18n');
      if (k) el.textContent = txt(k);
    });
    document.querySelectorAll('[data-i18n-aria-label]').forEach(function (el) {
      var k = el.getAttribute('data-i18n-aria-label');
      if (k) el.setAttribute('aria-label', txt(k));
    });
    var lbl = document.getElementById('languageLabel');
    if (lbl) lbl.textContent = lang() === 'en' ? 'English' : 'Deutsch';
  }

  function runTool(t) {
    if (RUNNING) return;
    if (!API) return renderLog('error', txt('notConnected'));
    if (!t.on) return renderLog('error', txt('error.tool_off'));
    if (!t.ready) return renderLog('error', t.reason || txt('error.not_ready'));
    RUNNING = true;
    PROGRESS = null;
    CANCEL_SENT = false;
    SELECTED = t.id;
    renderSidebar();
    renderSelectedTool();
    renderLog('info', (t.name || t.id) + ': ' + txt('running'));
    if (window.ScriniumConsole && API.console_command) {
      return window.ScriniumConsole.runCommand(t.id, 'run', []).then(function (res) {
        RUNNING = false;
        if (res && res.text !== undefined) {
          STATE.result = { text: res.text, actions: res.actions || [],
                           data: res.data || {}, error: !res.ok };
        }
        if (res && res.preview) STATE.preview = res.preview;
        renderSidebar();
        renderSelectedTool();
        loadPreview();
        loadToolUi();
      }).catch(function () {
        RUNNING = false;
        renderSidebar();
        renderSelectedTool();
      });
    }
    API.start_tool(t.id).then(function (res) {
      RUNNING = false;
      PROGRESS = null;
      CANCEL_SENT = false;
      STATE.result = res || null;
      renderSidebar();
      renderSelectedTool();
      renderLog(res && res.error ? 'error' : 'info', (res && res.text) || '');
      loadPreview();
      loadToolUi();
    }).catch(function (err) {
      RUNNING = false;
      PROGRESS = null;
      CANCEL_SENT = false;
      renderSidebar();
      renderSelectedTool();
      renderLog('error', String((err && err.message) || err));
    });
  }

  function progressLabel() {
    if (!PROGRESS) return txt('running');
    return txt('window.progress')
      .replace('{done}', String(PROGRESS.done))
      .replace('{total}', String(PROGRESS.total));
  }

  function showProgress(step) {
    if (!step) return;
    PROGRESS = { done: Number(step.done) || 0, total: Number(step.total) || 0 };
    if (!RUNNING) return;
    renderSelectedTool();
  }

  function cancelRun() {
    if (!RUNNING || CANCEL_SENT || !API || !API.cancel_tool) return;
    CANCEL_SENT = true;
    renderSidebar();
    renderSelectedTool();
    API.cancel_tool().then(function (res) {
      renderLog('info', txt('window.cancel'));
    }).catch(function (err) {
      CANCEL_SENT = false;
      renderLog('error', String((err && err.message) || err));
      renderSidebar();
      renderSelectedTool();
    });
  }



  function confirmRemove(t, anchor) {
    ScriniumMenu.open(anchor, [
      { value: 'yes', label: txt('uninstall') + ': ' + (t.name || t.id), danger: true },
      { value: 'no', label: txt('cancel') }
    ], 'no', function (v) {
      if (v !== 'yes' || !API) return;
      API.remove_tool(t.id).then(function (res) {
        if (SELECTED === t.id) {
          SELECTED = null;
          STATE.toolUi = null;
          STATE.toolUiError = null;
        }
        STATE.result = null;
        renderLog('info', txt('uninstall') + ': ' + (t.name || t.id));
        reload();
      });
    });
  }

  function renderSidebar() {
    var list = document.getElementById('toolList');
    var badge = document.getElementById('toolCountBadge');
    if (badge) badge.textContent = String(STATE.tools.length);
    if (!list) return;
    list.innerHTML = '';
    STATE.tools.forEach(function (t) {
      var active = t.id === SELECTED;
      var item = document.createElement('div');
      item.className = 'tool-item' + (active ? ' is-active' : '');
      item.setAttribute('role', 'listitem');

      var card = document.createElement('button');
      card.type = 'button';
      card.className = 'tool-select' + (active ? ' is-active' : '');
      if (active) card.setAttribute('aria-current', 'true');
      card.onclick = function () {
        SELECTED = t.id;
        VIEW = 'auto';
        STATE.preview = null;
        STATE.result = null;
        STATE.toolUi = null;
        STATE.toolUiError = null;
        syncConsoleTool();
        renderSidebar();
        renderSelectedTool();
        loadPreview();
        loadToolUi();
      };

      var top = document.createElement('span');
      top.className = 'flex items-center justify-between gap-gutter-sm';
      var left = document.createElement('span');
      left.className = 'flex items-center gap-gutter-sm min-w-0';
      left.innerHTML = iconSvg('extension', 'text-[20px] text-primary');
      var title = document.createElement('span');
      title.className = 'text-title-md truncate text-on-surface';
      title.textContent = t.name || t.id;
      left.appendChild(title);
      top.appendChild(left);

      var pill = document.createElement('button');
      pill.type = 'button';
      var status = t.on ? txt('active') : txt('disabled');
      pill.className = 'tool-status inline-flex items-center gap-1 shrink-0 font-label text-label-md rounded-full px-gutter-sm py-0.5 border cursor-pointer ' + (t.on
        ? 'border-success text-success bg-success-container'
        : 'border-outline-variant text-on-surface-variant bg-surface-container');
      pill.setAttribute('aria-haspopup', 'menu');
      pill.setAttribute('aria-expanded', 'false');
      pill.setAttribute('aria-label', (t.name || t.id) + ': ' + status);
      var dot = document.createElement('span');
      dot.className = 'w-1.5 h-1.5 rounded-full ' + (t.on ? 'bg-success' : 'bg-outline');
      var statusLabel = document.createElement('span');
      statusLabel.textContent = status;
      pill.appendChild(dot);
      pill.appendChild(statusLabel);
      pill.onclick = function (e) {
        e.stopPropagation();
        if (!API) return;
        var items = [
          { value: 'on', label: txt('active') },
          { value: 'off', label: txt('disabled') }
        ];
        if (t.own) items.push({ value: 'remove', label: txt('uninstall') });
        ScriniumMenu.open(pill, items, t.on ? 'on' : 'off', function (v) {
          if (v === 'remove') return confirmRemove(t, pill);
          API.toggle_tool(t.id, v === 'on').then(reload);
        });
      };
      top.appendChild(pill);
      card.appendChild(top);

      if (t.reason) {
        var sub = document.createElement('span');
        sub.className = 'text-label-md mt-0.5 text-on-surface-variant truncate';
        sub.textContent = t.reason;
        card.appendChild(sub);
      }
      item.appendChild(card);
      list.appendChild(item);
    });
  }

  function renderSelectedTool() {
    var emptyView = document.getElementById('emptyStateView');
    var toolView = document.getElementById('toolSelectedView');
    var catView = document.getElementById('catalogueView');
    var tool = currentTool();
    if (catView && VIEW === 'catalogue') {
      if (emptyView) emptyView.classList.add('hidden');
      if (toolView) toolView.classList.add('hidden');
      catView.classList.remove('hidden');
      return;
    }
    if (catView) catView.classList.add('hidden');
    if (!tool) {
      if (emptyView) emptyView.classList.remove('hidden');
      if (toolView) toolView.classList.add('hidden');
      return;
    }
    if (emptyView) emptyView.classList.add('hidden');
    if (toolView) toolView.classList.remove('hidden');

    var nameEl = document.getElementById('selectedToolName');
    var descEl = document.getElementById('selectedToolDesc');
    var verEl = document.getElementById('selectedToolVersion');
    var statusEl = document.getElementById('selectedToolStatusBadge');
    var runBtn = document.getElementById('runToolBtn');
    if (nameEl) nameEl.textContent = tool.name || tool.id;
    if (descEl) descEl.textContent = tool.reason || tool.description || '';
    if (verEl) verEl.textContent = tool.version || (tool.beta ? 'beta' : '—');
    var statusTxt = document.getElementById('selectedToolStatusText');
    if (statusTxt) statusTxt.textContent = tool.on ? txt('active') : txt('disabled');
    if (runBtn) {
      var blocked = !tool.on || !tool.ready;
      runBtn.disabled = blocked || RUNNING;
      if (RUNNING) {
        runBtn.setAttribute('aria-busy', 'true');
        runBtn.title = progressLabel();
      } else {
        runBtn.removeAttribute('aria-busy');
        runBtn.title = !tool.on ? txt('error.tool_off')
          : (tool.ready ? txt('runTool') : (tool.reason || txt('error.not_ready')));
      }
    }

    var infoAuthor = document.getElementById('infoAuthor');
    var infoPerm = document.getElementById('infoPermissions');
    var infoSum = document.getElementById('infoChecksum');
    if (infoAuthor) infoAuthor.textContent = tool.author || '—';
    if (infoPerm) infoPerm.textContent = tool.ready ? 'OK' : (tool.reason || '—');
    if (infoSum) infoSum.textContent = tool.sha256 || '—';
    // rows without real data would only show a dash
    document.querySelectorAll('#toolSelectedView dl > dt').forEach(function (dt) {
      var dd = dt.nextElementSibling;
      if (dd && dd.textContent.trim() === '—') {
        dt.classList.add('hidden');
        dd.classList.add('hidden');
      } else {
        dt.classList.remove('hidden');
        dd.classList.remove('hidden');
      }
    });
    var details = document.getElementById('toolDetails');
    if (details) details.classList.toggle('hidden', !tool.sha256);

    var cancelBtn = document.getElementById('cancelRunBtn');
    if (cancelBtn) {
      cancelBtn.classList.toggle('hidden', !RUNNING);
      cancelBtn.disabled = !RUNNING || CANCEL_SENT;
      cancelBtn.textContent = CANCEL_SENT ? txt('window.cancelling') : txt('window.cancel');
      cancelBtn.onclick = cancelRun;
    }

    var area = document.getElementById('dynamicToolArea');
    if (!area) return;
    area.innerHTML = '';

    if (STATE.toolUiError) {
      var errCard = document.createElement('div');
      errCard.className = 'tui-error';
      var errHead = document.createElement('div');
      errHead.textContent = STATE.toolUiError.error || txt('ui.error').replace('{msg}', '');
      errCard.appendChild(errHead);
      if (STATE.toolUiError.trace) {
        var errTrace = document.createElement('pre');
        errTrace.textContent = STATE.toolUiError.trace;
        errCard.appendChild(errTrace);
      }
      area.appendChild(errCard);
      return;
    }

    if (STATE.toolUi && window.ScriniumToolUI) {
      var uiWid = SELECTED;
      window.ScriniumToolUI.render(area, STATE.toolUi, {
        txt: txt,
        onEvent: function (key, values) {
          if (!API || !API.tool_ui_event) return Promise.resolve({ ok: false, error: txt('notConnected') });
          if (window.ScriniumConsole && window.ScriniumConsole.confirm) {
            return window.ScriniumConsole.confirm(uiWid, key).then(function (ok) {
              if (!ok) return { ok: false, text: '' };
              return API.tool_ui_event(uiWid, key, values);
            });
          }
          return API.tool_ui_event(uiWid, key, values);
        },
        onPickFolder: function () {
          if (!API || !API.settings_pick_tool_folder) return Promise.resolve('');
          return API.settings_pick_tool_folder();
        },
        onLog: function (level, msg) { renderLog(level, msg); },
        onReload: function (key) { return reloadToolUi(key); },
        onTree: function (tree) {
          STATE.toolUi = tree;
          STATE.toolUiError = null;
          if (!window.ScriniumToolUI.update(area, tree)) renderSelectedTool();
        }
      });
      return;
    }

    if (STATE.result) {
      var resCard = document.createElement('div');
      resCard.className = 'p-gutter-md rounded-md border ' + (STATE.result.error
        ? 'bg-error-container text-on-error-container border-outline-variant'
        : 'bg-success-container text-on-success-container border-outline-variant');
      var resText = document.createElement('div');
      resText.className = 'text-title-md';
      resText.textContent = STATE.result.text || '';
      resCard.appendChild(resText);
      (STATE.result.actions || []).forEach(function (a) {
        var btn = document.createElement('button');
        btn.className = 'mt-2 px-gutter-md py-gutter-xs rounded-full border border-outline-variant bg-surface-container text-on-surface cursor-pointer inline-flex items-center gap-1';
        btn.innerHTML = iconSvg('undo', '');
        var btnLabel = document.createElement('span');
        btnLabel.textContent = a[0] || txt('undo');
        btn.appendChild(btnLabel);
        btn.onclick = function () {
          if (window.ScriniumConsole && API && API.console_command
              && /^[A-Za-z0-9_-]{1,64}$/.test(String(a[1]))) {
            window.ScriniumConsole.runCommand(SELECTED, String(a[1]), [])
              .then(function (res) { if (res && res.text !== undefined) {
                STATE.result = { text: res.text, actions: res.actions || [],
                                 data: res.data || {}, error: !res.ok };
                renderSelectedTool();
                loadPreview();
              } });
            return;
          }
          if (!API || !API.action) return;
          API.action(SELECTED, a[1]).then(function (r) {
            STATE.result = r;
            renderSelectedTool();
            loadPreview();
          });
        };
        resCard.appendChild(btn);
      });
      area.appendChild(resCard);
    }

    renderPreview(area);
  }

  function previewFill(key, values) {
    var text = txt(key);
    Object.keys(values || {}).forEach(function (name) {
      text = text.replace('{' + name + '}', values[name]);
    });
    return text;
  }

  function renderPreview(area) {
    var p = STATE.preview;
    var files = (p && Array.isArray(p.files)) ? p.files : [];
    if (p && p.error) {
      var errP = document.createElement('div');
      errP.className = 'tui-error preview-error';
      errP.setAttribute('role', 'alert');
      errP.textContent = previewFill('window.preview.error', { msg: p.error });
      area.appendChild(errP);
      return;
    }
    if (!files.length) {
      return;
    }
    var pTitle = document.createElement('div');
    pTitle.className = 'text-title-md text-on-surface';
    pTitle.textContent = txt('previewTitle');
    area.appendChild(pTitle);

    var counts = document.createElement('div');
    counts.className = 'preview-counts text-label-md text-on-surface-variant';
    [['checked', p.checked], ['moved', p.moved], ['skipped', p.skipped]].forEach(function (pair) {
      if (typeof pair[1] !== 'number' || pair[1] < 0) return;
      var chip = document.createElement('span');
      chip.className = 'preview-count preview-count-' + pair[0];
      chip.textContent = previewFill('window.preview.' + pair[0], { count: pair[1] });
      counts.appendChild(chip);
    });
    if (counts.childNodes.length) area.appendChild(counts);

    var total = (typeof p.checked === 'number' && p.checked > files.length) ? p.checked : files.length;
    var shown = Math.min(files.length, 50);
    if (total > shown) {
      var more = document.createElement('div');
      more.className = 'preview-more text-label-md text-on-surface-variant';
      more.textContent = previewFill('window.preview.rows', { shown: shown, total: total });
      area.appendChild(more);
    }

    var list = document.createElement('div');
    list.className = 'divide-y divide-outline-variant rounded-md border border-outline-variant overflow-hidden';
    files.slice(0, 50).forEach(function (d) {
      var row = document.createElement('div');
      row.className = 'flex items-center justify-between gap-gutter-md px-gutter-md py-gutter-xs bg-surface-container-low';
      var left = document.createElement('span');
      left.className = 'text-body-md truncate text-on-surface';
      left.textContent = d.name || '';
      var right = document.createElement('span');
      right.className = 'text-label-md shrink-0 text-primary';
      right.textContent = d.target || d.reason || '';
      row.appendChild(left);
      row.appendChild(right);
      list.appendChild(row);
    });
    area.appendChild(list);
  }

  function reloadToolUi(key) {
    if (!API || !SELECTED || !API.tool_ui) return Promise.resolve();
    var wid = SELECTED;
    renderLog('info', txt('ui.reload') + ' (' + key + ')');
    return API.tool_ui(wid).then(function (res) {
      if (SELECTED !== wid) return;
      if (res && res.ok) {
        STATE.toolUi = res.ui || null;
        STATE.toolUiError = null;
      } else {
        STATE.toolUi = null;
        STATE.toolUiError = res || { ok: false, error: txt('ui.error').replace('{msg}', '') };
      }
      renderSelectedTool();
      if (STATE.toolUiError) {
        renderLog('error', STATE.toolUiError.error || txt('ui.error').replace('{msg}', ''));
        if (STATE.toolUiError.trace) renderLog('error', STATE.toolUiError.trace);
      }
    }).catch(function (err) {
      if (SELECTED !== wid) return;
      STATE.toolUi = null;
      STATE.toolUiError = { ok: false, error: String((err && err.message) || err) };
      renderSelectedTool();
      renderLog('error', STATE.toolUiError.error);
    });
  }

  function loadToolUi() {
    if (API && SELECTED) watchTool(SELECTED);
    if (!API || !SELECTED || !API.tool_ui) {
      STATE.toolUi = null;
      STATE.toolUiError = null;
      renderSelectedTool();
      return;
    }
    var wid = SELECTED;
    API.tool_ui(wid).then(function (res) {
      if (SELECTED !== wid) return;
      if (res && res.ok) {
        STATE.toolUi = res.ui || null;
        STATE.toolUiError = null;
      } else {
        STATE.toolUi = null;
        STATE.toolUiError = res || { ok: false, error: txt('ui.error').replace('{msg}', '') };
      }
      renderSelectedTool();
      if (STATE.toolUiError) {
        renderLog('error', STATE.toolUiError.error || txt('ui.error').replace('{msg}', ''));
      }
    }).catch(function (err) {
      if (SELECTED !== wid) return;
      STATE.toolUi = null;
      STATE.toolUiError = { ok: false, error: String((err && err.message) || err) };
      renderSelectedTool();
      renderLog('error', STATE.toolUiError.error);
    });
  }

  function loadPreview() {
    if (!API || !SELECTED) {
      STATE.preview = null;
      renderSelectedTool();
      return;
    }
    var wid = SELECTED;
    var seq = ++PREVIEW_SEQ;
    API.preview(wid).then(function (v) {
      if (SELECTED !== wid || seq !== PREVIEW_SEQ) return;
      STATE.preview = v || null;
      renderSelectedTool();
    }).catch(function (err) {
      if (SELECTED !== wid || seq !== PREVIEW_SEQ) return;
      STATE.preview = { files: [], checked: 0, moved: 0, skipped: 0,
        error: String((err && err.message) || err) };
      renderSelectedTool();
    });
  }

  function applyState(z) {
    if (!z) return;
    STATE.tools = z.tools || [];
    STATE.settings = z.settings || {};
    STATE.texts = (z.settings && z.settings.texts) || z.texts || STATE.texts || {};
    applyTheme(STATE.settings.theme || 'system');
    document.title = txt('window.title');
    if (!SELECTED && STATE.tools.length) {
      SELECTED = STATE.tools[0].id;
    }
    applyStaticLabels();
    applyTheme(STATE.settings.theme || 'system');
    syncConsoleTool();
    syncDry();
    syncSimpleView();
    syncConsolePrefs();
    if (window.ScriniumConsole) window.ScriniumConsole.refresh();
    renderSidebar();
    loadPreview();
    loadToolUi();
  }

  function reload() {
    if (!API) return;
    API.state().then(applyState);
  }

  function pkgText(code) {
    if (!code) return '';
    var text = txt('error.package.' + code);
    return text || String(code);
  }

  function catalogueRetryButton() {
    var retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'px-gutter-md py-gutter-xs rounded-full border border-outline-variant text-primary font-label text-label-lg cursor-pointer';
    retry.setAttribute('data-catalog-retry', '1');
    retry.textContent = txt('settings.catalog_retry');
    retry.onclick = function () {
      if (!API || !API.settings_catalog_read) return;
      var note = document.getElementById('catalogueNote');
      if (note) note.textContent = txt('settings.catalog_running');
      API.settings_catalog_read().then(renderCatalogue).catch(function (err) {
        renderCatalogue({ ok: false, message: String((err && err.message) || err) });
      });
    };
    return retry;
  }

  function renderCatalogue(data) {
    var list = document.getElementById('catalogueList');
    var note = document.getElementById('catalogueNote');
    if (!list) return;
    list.innerHTML = '';
    list.classList.add('hidden');
    if (!data || !data.ok) {
      if (note) {
        note.textContent = txt('settings.catalog_error').replace('{reason}', pkgText((data && data.message) || ''));
        note.appendChild(catalogueRetryButton());
      }
      return;
    }
    var rows = data.entries || [];
    if (!rows.length) {
      if (note) {
        note.textContent = txt('settings.catalog_empty');
        note.appendChild(catalogueRetryButton());
      }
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
          return API.settings_catalog_read().then(renderCatalogue);
        }
        btn.disabled = true;
        btn.setAttribute('data-updating', '1');
        return API.settings_catalog_update(entry.id).then(function (res) {
          if (res && res.text) renderLog('info', res.text);
          return API.settings_catalog_read();
        }).then(renderCatalogue);
      };
      row.appendChild(btn);
      list.appendChild(row);
    });
    list.classList.remove('hidden');
  }

  function showCatalogue() {
    VIEW = 'catalogue';
    renderSelectedTool();
    var note = document.getElementById('catalogueNote');
    if (note) note.textContent = txt('settings.catalog_running');
    if (!API) return;
    ScriniumPicker.configure({
      api: API,
      txt: txt,
      pkgText: pkgText,
      note: function (text) { renderLog('info', text); },
      done: function () { reload(); }
    });
    API.settings_catalog_read().then(renderCatalogue).catch(function (e) {
      renderCatalogue({ ok: false, message: String(e) });
    });
  }

  function installTool() {
    if (!API) return renderLog('error', txt('notConnected'));
    ScriniumPicker.open({
      api: API,
      txt: txt,
      pkgText: pkgText,
      note: function (text) { renderLog('info', text); },
      done: function () { reload(); }
    });
  }

  function bindUi() {
    var langBtn = document.getElementById('languageBtn');
    if (langBtn) langBtn.onclick = function (ev) {
      ev.stopPropagation();
      if (!API) return renderLog('error', txt('notConnected'));
      ScriniumMenu.open(langBtn, [
        { value: 'en', label: 'English' },
        { value: 'de', label: 'Deutsch' }
      ], lang(), function (v) {
        API.set_language(v).then(applyState);
      });
    };
    var setBtn = document.getElementById('settingsBtn');
    if (setBtn) setBtn.onclick = function () {
      if (!API) return renderLog('error', txt('notConnected'));
      API.open_settings().then(function (r) {
        if (r === 'open') return;
        renderLog('error', txt('settingsFailed'));
      });
    };
    var runBtn = document.getElementById('runToolBtn');
    if (runBtn) runBtn.onclick = function () {
      var t = currentTool();
      if (!t) return renderLog('info', txt('error.no_tool'));
      runTool(t);
    };
    var simpleOff = document.getElementById('simpleOffBtn');
    if (simpleOff) simpleOff.onclick = function () { saveSimpleView(false); };
    ['sidebarAddToolBtn', 'emptyAddToolBtn'].forEach(function (id) {
      var b = document.getElementById(id);
      if (b) b.onclick = installTool;
    });
    ['sidebarCatalogueBtn', 'emptyCatalogueBtn', 'catalogueReloadBtn'].forEach(function (id) {
      var b = document.getElementById(id);
      if (b) b.onclick = function () {
        if (!API) return renderLog('error', txt('notConnected'));
        showCatalogue();
      };
    });
  }

  function consoleOpts() {
    var st = STATE.settings || {};
    return { onStart: st.console_on_start || 'last',
             width: st.console_width || 0,
             lastCollapsed: !!st.console_collapsed };
  }

  function syncConsolePrefs() {
    if (!window.ScriniumConsole) return;
    var opts = consoleOpts();
    if (typeof window.ScriniumConsole.applyStart === 'function') {
      window.ScriniumConsole.applyStart(opts);
    }
    if (typeof window.ScriniumConsole.width === 'function') {
      window.ScriniumConsole.width(opts.width || 0);
    }
    if (typeof window.ScriniumConsole.sync === 'function') {
      window.ScriniumConsole.sync();
    }
  }

  function mountConsole() {
    if (!window.ScriniumConsole) return;
    window.ScriniumConsole.mount({
      api: API,
      txt: txt,
      activeTool: SELECTED || '',
      onStart: (STATE.settings || {}).console_on_start || 'last',
      width: (STATE.settings || {}).console_width || 0,
      lastCollapsed: !!(STATE.settings || {}).console_collapsed,
      onEvent: function (res, wid, name) {
        if (res && res.preview) {
          STATE.preview = res.preview;
          renderSelectedTool();
        }
        if (res && res.updates && STATE.toolUi && window.ScriniumToolUI) {
          var area = document.getElementById('dynamicToolArea');
          if (area) window.ScriniumToolUI.applyUpdates(area, res.updates);
        }
        if (res && res.ui && STATE.toolUi && window.ScriniumToolUI) {
          var area2 = document.getElementById('dynamicToolArea');
          if (area2) window.ScriniumToolUI.update(area2, res.ui);
        }
        if (res && res.actions) {
          STATE.result = { text: res.text || '', actions: res.actions,
                           data: res.data || {}, error: !res.ok };
          renderSelectedTool();
        }
        if (wid && wid === SELECTED) loadPreview();
      }
    });
  }

  function syncConsoleTool() {
    if (window.ScriniumConsole) window.ScriniumConsole.setActiveTool(SELECTED || '');
  }

  function syncSimpleView() {
    var on = !!(STATE.settings && STATE.settings.simple_view);
    document.body.classList.toggle('simple-view', on);
    var off = document.getElementById('simpleOffBtn');
    if (off) off.classList.toggle('hidden', !on);
  }

  function saveSimpleView(value) {
    if (!API) return renderLog('error', txt('notConnected'));
    STATE.settings.simple_view = !!value;
    syncSimpleView();
    if (API.simple_view) API.simple_view(!!value).catch(function () {});
  }

  function syncDry() {
    var on = !!(STATE.settings && STATE.settings.dry_run);
    var btn = document.getElementById('consoleDryBtn');
    if (btn) {
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.classList.toggle('is-on', on);
    }
    if (window.ScriniumConsole) window.ScriniumConsole.state.dryRun = on;
  }

  var WATCH_MS = 1500;
  var WATCH_TIMER = 0;
  var WATCH_SEEN = '';

  function watchTool(wid) {
    if (!API || !wid || !API.watch_seed || !API.watch_tool) return;
    if (WATCH_SEEN === wid) return;
    WATCH_SEEN = wid;
    API.watch_seed(wid).catch(function () {});
  }

  function pollWatch() {
    if (!API || !SELECTED || !API.watch_tool) return;
    var wid = SELECTED;
    watchTool(wid);
    Promise.resolve(API.watch_tool(wid)).then(function (res) {
      if (!res || !res.ok || !res.changed || SELECTED !== wid) return;
      WATCH_SEEN = '';
      renderLog('info', txt('ui.reload') + ' (' + wid + ')');
      loadToolUi();
      loadPreview();
    }).catch(function () {});
  }

  function startWatch() {
    if (WATCH_TIMER) return;
    WATCH_TIMER = setInterval(pollWatch, WATCH_MS);
  }

  function start() {
    bindUi();
    window.scriniumProgress = showProgress;
    applyStaticLabels();
    ready().then(function (api) {
      API = api;
      if (window.ScriniumConsole) mountConsole();
      if (!api) {
        renderLog('error', txt('notConnected'));
        renderSelectedTool();
        return;
      }
      reload();
      startWatch();
    });
  }

  window.scrinium = { state: applyState, start: start };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
