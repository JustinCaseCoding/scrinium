(function () {
  'use strict';

  var SVG_MAP = {
    add: '<path d="M12 5v14M5 12h14"/>',
    arrow_back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    arrow_forward: '<path d="M5 12h14M12 5l7 7-7 7"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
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
    return '<svg class="ico ' + (cls || '') + '" viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + p + '</svg>';
  }

  function icon(name, size, filled) {
    if (window.ScriniumIcons && window.ScriniumIcons.svg) return window.ScriniumIcons.svg(name, size, filled);
    return iconSvg(name, '');
  }

  /* Material ripple: a circle that grows from the pointer and fades out */
  function rippleAt(el, ev) {
    if (!el || !ev || typeof el.getBoundingClientRect !== 'function') return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    var x = (ev.clientX !== undefined) ? ev.clientX - r.left : r.width / 2;
    var y = (ev.clientY !== undefined) ? ev.clientY - r.top : r.height / 2;
    var size = Math.max(r.width, r.height) * 2;
    var dot = document.createElement('span');
    dot.className = 'm3-ripple';
    dot.style.width = dot.style.height = size + 'px';
    dot.style.left = (x - size / 2) + 'px';
    dot.style.top = (y - size / 2) + 'px';
    el.appendChild(dot);
    setTimeout(function () { if (dot.parentNode) dot.parentNode.removeChild(dot); }, 420);
  }

  function bindRipple(el) {
    if (!el || el._ripple) return;
    el._ripple = true;
    el.addEventListener('pointerdown', function (ev) {
      if (ev.button !== undefined && ev.button !== 0) return;
      rippleAt(el, ev);
    });
  }

  var SNACK = null;
  var SNACK_TIMER = 0;

  /* Material snackbar: transient message with an optional action; failures
     that must stay visible go into the inline banner instead */
  function snackbar(msg, actionLabel, onAction) {
    var host = document.getElementById('snackbarHost');
    if (!host) return;
    if (SNACK_TIMER) clearTimeout(SNACK_TIMER);
    host.innerHTML = '';
    var bar = document.createElement('div');
    bar.className = 'm3-snackbar';
    bar.setAttribute('role', 'status');
    bar.setAttribute('aria-live', 'polite');
    var text = document.createElement('span');
    text.className = 'm3-snackbar-text';
    text.textContent = msg || '';
    bar.appendChild(text);
    if (actionLabel) {
      var act = document.createElement('button');
      act.type = 'button';
      act.className = 'm3-snackbar-action';
      act.textContent = actionLabel;
      act.onclick = function () {
        host.innerHTML = '';
        if (onAction) onAction();
      };
      bar.appendChild(act);
    }
    host.appendChild(bar);
    SNACK = bar;
    SNACK_TIMER = setTimeout(function () {
      if (SNACK && SNACK.parentNode) SNACK.parentNode.removeChild(SNACK);
      SNACK = null;
    }, 6000);
  }

  /* linear progress: determinate when a total is known, indeterminate otherwise */
  function progressSet(id, value, total, label) {
    var p = document.getElementById(id);
    if (!p) return;
    p.classList.remove('hidden');
    var bar = p.querySelector('.m3-progress-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.className = 'm3-progress-bar';
      p.appendChild(bar);
    }
    var known = typeof total === 'number' && total > 0 && typeof value === 'number';
    p.classList.toggle('is-indeterminate', !known);
    if (known) {
      var pct = Math.max(0, Math.min(100, Math.round(value / total * 100)));
      p.setAttribute('aria-valuenow', String(pct));
      p.setAttribute('aria-valuetext', pct + '%');
      p.style.setProperty('--md-progress-value', pct + '%');
    } else {
      p.removeAttribute('aria-valuenow');
      p.removeAttribute('aria-valuetext');
    }
    if (label) p.setAttribute('aria-label', label);
  }

  function progressDone(id) {
    var p = document.getElementById(id);
    if (!p) return;
    p.classList.add('hidden');
    p.classList.remove('is-indeterminate');
    p.removeAttribute('aria-valuenow');
    p.removeAttribute('aria-valuetext');
  }

  /* inline banner: a failure that stays until it is fixed, with an optional retry */
  function bannerShow(id, msg, retryLabel, onRetry) {
    var b = document.getElementById(id);
    if (!b) return;
    b.innerHTML = '';
    b.classList.remove('hidden');
    var text = document.createElement('span');
    text.className = 'm3-banner-text';
    text.textContent = msg || '';
    b.appendChild(text);
    if (retryLabel) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn btn-text';
      btn.textContent = retryLabel;
      btn.onclick = function () { if (onRetry) onRetry(); };
      b.appendChild(btn);
    }
  }

  function bannerHide(id) {
    var b = document.getElementById(id);
    if (b) b.classList.add('hidden');
  }

  function applyTheme(mode) {
    var m = mode === 'dark' || mode === 'light' ? mode : 'system';
    var isDark = m === 'dark' || (m === 'system' && !!window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.classList.toggle('dark', isDark);
  }

  (function () {
    try {
      var saved = localStorage.getItem('scrinium_lang');
      if (saved === 'de' || saved === 'en') document.documentElement.lang = saved;
    } catch (e) {
      // no storage for file urls
    }
  })();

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
  var STATE = { tools: [], settings: {}, preview: null, result: null, toolUi: null, toolUiError: null, version: '', texts: null };
  var UPDATE_INFO = null;
  var UPDATE_BUSY = '';
  var UPDATE_MESSAGE = '';
  var UPDATE_SHOW_INSTALL = false;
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
      if (k && txt(k)) el.setAttribute('aria-label', txt(k));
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
    progressDone('runProgress');
    bannerHide('runProgressBanner');
    progressSet('runProgress', null, 0, fillText('window.running_name', { name: t.name || t.id }));
    if (window.ScriniumConsole && API.console_command) {
      return window.ScriniumConsole.runCommand(t.id, 'run', []).then(function (res) {
        RUNNING = false;
        PROGRESS = null;
        CANCEL_SENT = false;
        progressDone('runProgress');
        if (res && res.text !== undefined) {
          STATE.result = { text: res.text, actions: res.actions || [],
                           data: res.data || {}, error: !res.ok };
        }
        if (res && res.preview) STATE.preview = res.preview;
        renderSidebar();
        renderSelectedTool();
        if (res && res.ok === false) {
          bannerShow('runErrorBanner', res.text || res.error || '', txt('window.retry'), function () { runTool(t); });
        } else if (res && res.text) {
          snackbar(res.text);
        }
        loadPreview();
        loadToolUi();
      }).catch(function (err) {
        RUNNING = false;
        PROGRESS = null;
        CANCEL_SENT = false;
        progressDone('runProgress');
        renderSidebar();
        renderSelectedTool();
        renderLog('error', String((err && err.message) || err));
        bannerShow('runErrorBanner', String((err && err.message) || err), txt('window.retry'), function () { runTool(t); });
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
      progressDone('runProgress');
      if (res && res.error) {
        bannerShow('runErrorBanner', (res && res.text) || fillText('error.crashed', { name: t.name || t.id, msg: txt('error.no_text') }), txt('window.retry'), function () { runTool(t); });
      } else if (res && res.text) {
        snackbar(res.text);
      }
      loadPreview();
      loadToolUi();
    }).catch(function (err) {
      RUNNING = false;
      PROGRESS = null;
      CANCEL_SENT = false;
      renderSidebar();
      renderSelectedTool();
      progressDone('runProgress');
      renderLog('error', String((err && err.message) || err));
      bannerShow('runErrorBanner', String((err && err.message) || err), txt('window.retry'), function () { runTool(t); });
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
      var missing = !t.on || !t.ready;
      var item = document.createElement('div');
      item.className = 'tool-item' + (active ? ' is-active' : '') + (missing ? ' m3-list-missing' : '');
      item.setAttribute('role', 'listitem');

      var card = document.createElement('button');
      card.type = 'button';
      card.className = 'tool-select';
      card.classList.add('m3-list-item');
      if (active) card.classList.add('is-selected');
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
      bindRipple(card);

      var leading = document.createElement('span');
      leading.className = 'm3-list-leading';
      leading.setAttribute('aria-hidden', 'true');
      leading.innerHTML = icon(t.on ? 'extension' : 'extension_off', 24, active);
      card.appendChild(leading);

      var text = document.createElement('span');
      text.className = 'm3-list-text';
      var headline = document.createElement('span');
      headline.className = 'm3-list-headline';
      headline.textContent = t.name || t.id;
      text.appendChild(headline);

      var supporting = document.createElement('span');
      supporting.className = 'm3-list-supporting';
      if (!t.on) supporting.textContent = txt('settings.off');
      else if (t.reason) supporting.textContent = t.reason;
      else if (!t.ready) supporting.textContent = txt('error.not_ready');
      if (supporting.textContent) text.appendChild(supporting);
      card.appendChild(text);

      var pill = document.createElement('button');
      pill.type = 'button';
      var status = t.on ? txt('active') : txt('disabled');
      pill.className = 'tool-status m3-list-trailing' + (t.on ? ' is-on' : '');
      pill.setAttribute('aria-haspopup', 'menu');
      pill.setAttribute('aria-expanded', 'false');
      pill.setAttribute('aria-label', (t.name || t.id) + ': ' + status);
      var dot = document.createElement('span');
      dot.className = 'm3-state-dot';
      dot.setAttribute('aria-hidden', 'true');
      pill.appendChild(dot);
      var statusLabel = document.createElement('span');
      statusLabel.className = 'm3-list-trailing-text';
      statusLabel.textContent = status;
      pill.appendChild(statusLabel);
      pill.onclick = function (e) {
        e.stopPropagation();
        if (!API) return;
        var items = [
          { value: 'on', label: txt('active') },
          { value: 'off', label: txt('disabled') }
        ];
        if (t.own) items.push({ value: 'remove', label: txt('uninstall'), danger: true });
        ScriniumMenu.open(pill, items, t.on ? 'on' : 'off', function (v) {
          if (v === 'remove') return confirmRemove(t, pill);
          API.toggle_tool(t.id, v === 'on').then(reload);
        });
      };
      item.appendChild(card);
      item.appendChild(pill);
      list.appendChild(item);
    });
  }

  function renderSelectedTool() {
    var emptyView = document.getElementById('emptyStateView');
    var toolView = document.getElementById('toolSelectedView');
    var catView = document.getElementById('catalogueView');
    var tool = currentTool();
    showView();
    if (VIEW === 'settings') {
      STALE = true;
      return;
    }
    STALE = false;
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
    if (verEl) verEl.textContent = tool.version || (tool.beta ? txt('window.beta') : '—');
    var statusTxt = document.getElementById('selectedToolStatusText');
    if (statusTxt) statusTxt.textContent = tool.on ? txt('active') : txt('disabled');
    if (runBtn) {
      var blocked = !tool.on || !tool.ready;
      runBtn.disabled = blocked || RUNNING;
      if (RUNNING) {
        runBtn.setAttribute('aria-busy', 'true');
        runBtn.title = PROGRESS ? progressLabel() : fillText('window.running_name', { name: tool.name || tool.id });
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
      resCard.className = 'p-gutter-md rounded-xl border result-card ' + (STATE.result.error
        ? 'bg-error-container text-on-error-container border-outline-variant'
        : 'bg-success-container text-on-success-container border-outline-variant');
      var resText = document.createElement('div');
      resText.className = 'text-title-md';
      resText.textContent = STATE.result.text || '';
      resCard.appendChild(resText);
      (STATE.result.actions || []).forEach(function (a) {
        var btn = document.createElement('button');
        btn.className = 'mt-2 px-gutter-md py-gutter-xs rounded-full border border-outline-variant bg-surface-container text-on-surface cursor-pointer inline-flex items-center gap-1';
        btn.innerHTML = icon('undo', 20);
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
    list.className = 'divide-y divide-outline-variant rounded-lg border border-outline-variant overflow-hidden';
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
    STATE.texts = (z.settings && z.settings.texts) || z.texts || STATE.texts || null;
    document.title = txt('window.title');
    if (!SELECTED && STATE.tools.length) {
      SELECTED = STATE.tools[0].id;
    }
    applyStaticLabels();
    syncAppearance();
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
    return txt('error.package.' + code);
  }

  function catalogRetryButton() {
    var retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'btn btn-tonal';
    retry.setAttribute('data-catalog-retry', '1');
    retry.textContent = txt('settings.catalog_retry');
    retry.onclick = function () {
      if (!API || !API.settings_catalog_read) return;
      var inSettings = document.getElementById('settingsView')
        && !document.getElementById('settingsView').classList.contains('hidden');
      var note = document.getElementById(inSettings ? 'settingsCatalogNote' : 'catalogueNote');
      if (note) note.textContent = txt('settings.catalog_running');
      function show(res) {
        if (inSettings) renderCatalog(res); else renderCatalogue(res);
      }
      API.settings_catalog_read().then(show).catch(function (err) {
        show({ ok: false, message: String((err && err.message) || err) });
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
      var reason = pkgText((data && data.message) || '');
      if (note) note.textContent = txt('settings.catalog_error').replace('{reason}', reason);
      bannerShow('catalogueError', txt('settings.catalog_error').replace('{reason}', reason), txt('window.retry_catalogue'), showCatalogue);
      return;
    }
    bannerHide('catalogueError');
    var rows = data.entries || [];
    if (!rows.length) {
      if (note) {
        note.textContent = txt('settings.catalog_empty');
        note.appendChild(catalogRetryButton());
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
    progressSet('catalogueProgress', null, 0, txt('settings.catalog_running'));
    if (!API) return;
    ScriniumPicker.configure({
      api: API,
      txt: txt,
      pkgText: pkgText,
      note: function (text) { renderLog('info', text); },
      done: function () { settingsChanged(); }
    });
    API.settings_catalog_read().then(function (data) {
      progressDone('catalogueProgress');
      renderCatalogue(data);
      if (data && data.ok && !(data.entries || []).length) bannerHide('catalogueError');
    }).catch(function (e) {
      progressDone('catalogueProgress');
      renderCatalogue({ ok: false, message: String((e && e.message) || e) });
    });
  }

  function installTool() {
    if (!API) return renderLog('error', txt('notConnected'));
    ScriniumPicker.open({
      api: API,
      txt: txt,
      pkgText: pkgText,
      note: function (text) { renderLog('info', text); },
      done: function () { settingsChanged(); }
    });
  }

  var VIEW_BEFORE = 'auto';
  var STALE = false;

  function showView() {
    var settings = VIEW === 'settings';
    var tool = currentTool();
    var shown = settings ? 'settingsView' : VIEW === 'catalogue' ? 'catalogueView'
      : tool ? 'toolSelectedView' : 'emptyStateView';
    ['settingsView', 'catalogueView', 'toolSelectedView', 'emptyStateView'].forEach(function (id) {
      document.getElementById(id).classList.toggle('hidden', id !== shown);
    });
    [['settingsBtn', 'settings'], ['sidebarCatalogueBtn', 'catalogue']].forEach(function (pair) {
      var button = document.getElementById(pair[0]);
      if (VIEW === pair[1]) button.setAttribute('aria-current', 'page');
      else button.removeAttribute('aria-current');
    });
  }

  var COLOR = null;
  var COLOR_RETURN = null;

  function hexToRgb(hex) {
    return [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16); });
  }

  function rgbToHsv(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min, h = 0;
    if (d) {
      if (max === r) h = ((g - b) / d + 6) % 6;
      else if (max === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
    }
    return { h: h * 60, s: max ? d / max : 0, v: max };
  }

  function hsvToRgb(h, s, v) {
    h = ((h % 360) + 360) % 360;
    var c = v * s, x = c * (1 - Math.abs((h / 60) % 2 - 1)), m = v - c;
    var r = 0, g = 0, b = 0;
    if (h < 60) { r = c; g = x; }
    else if (h < 120) { r = x; g = c; }
    else if (h < 180) { g = c; b = x; }
    else if (h < 240) { g = x; b = c; }
    else if (h < 300) { r = x; b = c; }
    else { r = c; b = x; }
    return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
  }

  function rgbToHex(rgb) {
    return '#' + rgb.map(function (n) { return ('0' + n.toString(16)).slice(-2); }).join('');
  }

  function updateColorUi(skipHex) {
    if (!COLOR) return;
    var hex = rgbToHex(hsvToRgb(COLOR.h, COLOR.s, COLOR.v));
    COLOR.hex = hex;
    var dialog = document.getElementById('colorDialog');
    dialog.style.setProperty('--color-hue', String(COLOR.h));
    dialog.style.setProperty('--color-current', hex);
    var sv = document.getElementById('colorSv');
    var hue = document.getElementById('colorHue');
    document.getElementById('colorSvThumb').style.left = 'clamp(11px, ' + (COLOR.s * 100) + '%, calc(100% - 11px))';
    document.getElementById('colorSvThumb').style.top = 'clamp(11px, ' + ((1 - COLOR.v) * 100) + '%, calc(100% - 11px))';
    document.getElementById('colorHueThumb').style.left = 'clamp(12px, ' + (COLOR.h / 360 * 100) + '%, calc(100% - 12px))';
    document.getElementById('colorPreview').style.background = hex;
    if (!skipHex) document.getElementById('colorHex').value = hex;
    sv.setAttribute('aria-valuenow', String(Math.round(COLOR.s * 100)));
    sv.setAttribute('aria-valuetext', hex);
    hue.setAttribute('aria-valuenow', String(Math.round(COLOR.h)));
    hue.setAttribute('aria-valuetext', hex);
  }

  function setColorFromHex(hex) {
    if (!/^#[0-9a-f]{6}$/.test(hex)) return;
    var rgb = hexToRgb(hex);
    var hsv = rgbToHsv(rgb[0], rgb[1], rgb[2]);
    COLOR = { h: hsv.h, s: hsv.s, v: hsv.v, hex: hex };
    updateColorUi();
  }

  function setColorFromHsv(h, s, v) {
    if (!COLOR) return;
    COLOR.h = Math.max(0, Math.min(360, h));
    COLOR.s = Math.max(0, Math.min(1, s));
    COLOR.v = Math.max(0, Math.min(1, v));
    updateColorUi();
  }

  function bindDrag(el, handler) {
    var active = false;
    el.addEventListener('pointerdown', function (ev) {
      if (ev.button !== undefined && ev.button !== 0) return;
      active = true;
      if (el.setPointerCapture) {
        try { el.setPointerCapture(ev.pointerId); } catch (e) {}
      }
      handler(ev);
      el.focus();
      ev.preventDefault();
    });
    el.addEventListener('pointermove', function (ev) { if (active) handler(ev); });
    function end(ev) {
      if (!active) return;
      active = false;
      if (el.releasePointerCapture) {
        try { el.releasePointerCapture(ev.pointerId); } catch (e) {}
      }
    }
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
  }

  function openColorDialog() {
    var current = (STATE.settings && STATE.settings.accent) || '#6750a4';
    COLOR_RETURN = document.getElementById('accentCustomBtn');
    document.getElementById('colorDialog').classList.remove('hidden');
    setColorFromHex(current);
    document.getElementById('colorSv').focus();
  }

  function closeColorDialog(focusBack) {
    document.getElementById('colorDialog').classList.add('hidden');
    COLOR = null;
    if (focusBack && COLOR_RETURN && COLOR_RETURN.focus) COLOR_RETURN.focus();
    COLOR_RETURN = null;
  }

  function trapColorFocus(ev) {
    var dialog = document.getElementById('colorDialog');
    var nodes = Array.prototype.slice.call(dialog.querySelectorAll('button, input, [tabindex="0"]')).filter(function (n) {
      return !n.disabled && n.offsetParent !== null;
    });
    if (!nodes.length) return;
    var first = nodes[0], last = nodes[nodes.length - 1];
    if (!dialog.contains(document.activeElement)) {
      first.focus();
      ev.preventDefault();
    } else if (ev.shiftKey && document.activeElement === first) {
      last.focus();
      ev.preventDefault();
    } else if (!ev.shiftKey && document.activeElement === last) {
      first.focus();
      ev.preventDefault();
    }
  }

  function bindColorDialog() {
    var sv = document.getElementById('colorSv');
    var hue = document.getElementById('colorHue');
    var hex = document.getElementById('colorHex');
    bindDrag(sv, function (ev) {
      if (!COLOR) return;
      var r = sv.getBoundingClientRect();
      setColorFromHsv(COLOR.h, (ev.clientX - r.left) / r.width, 1 - (ev.clientY - r.top) / r.height);
    });
    bindDrag(hue, function (ev) {
      if (!COLOR) return;
      var r = hue.getBoundingClientRect();
      setColorFromHsv((ev.clientX - r.left) / r.width * 360, COLOR.s, COLOR.v);
    });
    sv.addEventListener('keydown', function (ev) {
      if (!COLOR) return;
      var step = ev.shiftKey ? 0.1 : 0.02;
      var s = COLOR.s, v = COLOR.v;
      if (ev.key === 'ArrowLeft') s -= step;
      else if (ev.key === 'ArrowRight') s += step;
      else if (ev.key === 'ArrowUp') v += step;
      else if (ev.key === 'ArrowDown') v -= step;
      else return;
      ev.preventDefault();
      setColorFromHsv(COLOR.h, s, v);
    });
    hue.addEventListener('keydown', function (ev) {
      if (!COLOR) return;
      var step = ev.shiftKey ? 10 : 2;
      var h = COLOR.h;
      if (ev.key === 'ArrowLeft' || ev.key === 'ArrowDown') h -= step;
      else if (ev.key === 'ArrowRight' || ev.key === 'ArrowUp') h += step;
      else if (ev.key === 'Home') h = 0;
      else if (ev.key === 'End') h = 360;
      else return;
      ev.preventDefault();
      setColorFromHsv(h, COLOR.s, COLOR.v);
    });
    hex.addEventListener('input', function (ev) {
      var value = ev.target.value.trim().toLowerCase();
      if (value.charAt(0) !== '#') value = '#' + value;
      if (!/^#[0-9a-f]{6}$/.test(value)) return;
      var rgb = hexToRgb(value);
      var hsv = rgbToHsv(rgb[0], rgb[1], rgb[2]);
      COLOR = { h: hsv.h, s: hsv.s, v: hsv.v, hex: value };
      updateColorUi(true);
    });
    hex.addEventListener('change', function () {
      if (COLOR) hex.value = COLOR.hex;
    });
    document.getElementById('colorCancelBtn').onclick = function () { closeColorDialog(true); };
    document.getElementById('colorApplyBtn').onclick = function () {
      if (!COLOR) return;
      var chosen = COLOR.hex;
      closeColorDialog(false);
      saveAppearance('accent', chosen);
      var button = document.getElementById('accentCustomBtn');
      if (button) button.focus();
    };
    document.getElementById('colorDialog').onclick = function (ev) {
      if (ev.target === this) closeColorDialog(true);
    };
  }

  function syncAppearance() {
    var mode = STATE.settings.theme || 'system';
    var accent = STATE.settings.accent || '';
    if (window.ScriniumTheme && window.ScriniumTheme.apply) window.ScriniumTheme.apply(mode, accent);
    else applyTheme(mode);
    document.querySelectorAll('.theme-pill').forEach(function (b) {
      var on = b.getAttribute('data-theme-choice') === mode;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
    document.querySelectorAll('.accent-dot').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-accent') === accent ? 'true' : 'false');
      b.title = b.getAttribute('aria-label') || '';
    });
    var swatch = document.getElementById('accentCustomSwatch');
    if (swatch) swatch.style.background = accent || '#6750a4';
    document.getElementById('accentHex').value = accent;
  }

  function saveAppearance(key, value) {
    if (!API) return renderLog('error', txt('notConnected'));
    STATE.settings[key] = value;
    syncAppearance();
    var call = key === 'theme' ? API.settings_set_theme : API.settings_set_accent;
    call(value).catch(function (err) { renderLog('error', String(err)); });
  }

  function syncConsoleStart(mode) {
    var current = mode === 'on' || mode === 'off' ? mode : 'last';
    document.querySelectorAll('[data-console-start]').forEach(function (b) {
      var on = b.getAttribute('data-console-start') === current;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }

  function saveConsoleStart(value) {
    if (!API) return renderLog('error', txt('notConnected'));
    STATE.settings.console_on_start = value;
    syncConsoleStart(value);
    var call = API.console_set ? API.console_set(value) : Promise.resolve(null);
    call.catch(function (err) { renderLog('error', String(err)); });
  }

  function syncSimpleView() {
    var on = !!(STATE.settings && STATE.settings.simple_view);
    document.body.classList.toggle('simple-view', on);
    var btn = document.getElementById('simpleViewBtn');
    if (btn) {
      btn.setAttribute('aria-checked', on ? 'true' : 'false');
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
    var off = document.getElementById('simpleOffBtn');
    if (off) off.classList.toggle('hidden', !on);
  }

  function saveSimpleView(value) {
    if (!API) return renderLog('error', txt('notConnected'));
    STATE.settings.simple_view = !!value;
    syncSimpleView();
    var call = API.simple_view ? API.simple_view(!!value) : Promise.resolve(null);
    call.then(function () {
      renderLog('info', txt(value ? 'window.simple_view_on' : 'window.simple_view_off'));
    }).catch(function (err) { renderLog('error', String(err)); });
  }

  function exportSettings() {
    if (!API || !API.export_toolcfg) return renderLog('error', txt('notConnected'));
    return API.export_toolcfg('').then(function (res) {
      if (res && res.ok) {
        snackbar(fillText('settings.export_done', { path: res.path || '' }));
      } else if (res && res.message && res.message !== 'cancelled') {
        snackbar(fillText('settings.export_failed', { reason: res.message }));
      }
    }).catch(function (err) {
      snackbar(fillText('settings.export_failed', { reason: String((err && err.message) || err) }));
    });
  }

  function importSettings() {
    if (!API || !API.import_toolcfg) return renderLog('error', txt('notConnected'));
    return API.import_toolcfg('').then(function (res) {
      if (res && res.ok) {
        snackbar(fillText('settings.import_done', { path: res.path || '' }));
        settingsChanged();
      } else if (res && res.message && res.message !== 'cancelled') {
        snackbar(fillText('settings.import_failed', { reason: res.message }));
      }
    }).catch(function (err) {
      snackbar(fillText('settings.import_failed', { reason: String((err && err.message) || err) }));
    });
  }

  function syncGui(gui) {
    var current = gui === 'legacy' ? 'legacy' : 'modern';
    document.querySelectorAll('.gui-pill').forEach(function (b) {
      var on = b.getAttribute('data-gui-choice') === current;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
    });
  }

  function saveGui(value) {
    if (!API) return renderLog('error', txt('notConnected'));
    STATE.settings.gui = value;
    syncGui(value);
    API.settings_set_gui(value).catch(function (err) { renderLog('error', String(err)); });
  }

  function fillText(key, values) {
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
        parts.push(fillText('settings.update_installed', {version: UPDATE_INFO.current}));
      } else if (STATE.version) {
        parts.push(fillText('settings.update_installed', {version: STATE.version}));
      }
      if (UPDATE_INFO && UPDATE_INFO.size_h) {
        parts.push(fillText('settings.update_size', {size: UPDATE_INFO.size_h}));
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
    if (check) check.disabled = !!UPDATE_BUSY;
  }

  function checkForUpdate() {
    if (!API) return renderLog('error', txt('notConnected'));
    UPDATE_BUSY = 'settings.update_checking';
    UPDATE_MESSAGE = '';
    UPDATE_SHOW_INSTALL = false;
    renderUpdate();
    progressSet('updateProgress', null, 0, txt('settings.update_checking'));
    API.update_check().then(function (res) {
      progressDone('updateProgress');
      UPDATE_BUSY = '';
      UPDATE_INFO = res || {};
      UPDATE_SHOW_INSTALL = !!(res && res.ok && res.available);
      if (res && !res.ok) {
        UPDATE_MESSAGE = fillText('settings.update_failed', {reason: res.error || res.message || ''});
        bannerShow('updateErrorBanner', UPDATE_MESSAGE, txt('window.retry_update'), checkForUpdate);
      } else {
        UPDATE_MESSAGE = '';
        bannerHide('updateErrorBanner');
        if (res && res.ok) snackbar(res.message || txt('update.current', { current: STATE.version }));
      }
      renderUpdate();
    }).catch(function (err) {
      progressDone('updateProgress');
      UPDATE_BUSY = '';
      UPDATE_MESSAGE = fillText('settings.update_failed', {reason: String((err && err.message) || err)});
      bannerShow('updateErrorBanner', UPDATE_MESSAGE, txt('window.retry_update'), checkForUpdate);
      renderUpdate();
    });
  }

  function installUpdate() {
    if (!API) return renderLog('error', txt('notConnected'));
    UPDATE_BUSY = 'settings.update_installing';
    UPDATE_SHOW_INSTALL = false;
    renderUpdate();
    progressSet('updateProgress', null, 0, txt('settings.update_installing'));
    API.update_install().then(function (res) {
      progressDone('updateProgress');
      UPDATE_BUSY = '';
      if (res && res.info) UPDATE_INFO = res.info;
      UPDATE_SHOW_INSTALL = false;
      if (res && res.status === 'no_source') {
        UPDATE_MESSAGE = res.message || txt('update.no_source');
        bannerShow('updateErrorBanner', UPDATE_MESSAGE, txt('window.retry_update'), installUpdate);
      } else if (res && res.ok) {
        UPDATE_MESSAGE = res.restart ? txt('settings.update_restart') : (res.message || '');
        bannerHide('updateErrorBanner');
        snackbar(UPDATE_MESSAGE);
      } else {
        UPDATE_MESSAGE = fillText('settings.update_failed', {
          reason: (res && (res.message || res.status)) || ''
        });
        bannerShow('updateErrorBanner', UPDATE_MESSAGE, txt('window.retry_update'), installUpdate);
      }
      renderUpdate();
    }).catch(function (err) {
      progressDone('updateProgress');
      UPDATE_BUSY = '';
      UPDATE_MESSAGE = fillText('settings.update_failed', {reason: String((err && err.message) || err)});
      bannerShow('updateErrorBanner', UPDATE_MESSAGE, txt('window.retry_update'), installUpdate);
      renderUpdate();
    });
  }

  function loadSettings() {
    if (!API) return;
    API.settings_read().then(renderSettings);
  }

  function settingsChanged() {
    reload();
    loadSettings();
  }

  function bindSettings() {
    document.getElementById('settingsBtn').onclick = function () {
      if (VIEW !== 'settings') VIEW_BEFORE = VIEW;
      VIEW = 'settings';
      showView();
      loadSettings();
    };
    document.getElementById('settingsBackBtn').onclick = function () {
      VIEW = VIEW_BEFORE;
      // only rebuild after changes, so typed tool inputs survive a visit
      if (STALE) renderSelectedTool(); else showView();
    };
    document.querySelectorAll('.theme-pill').forEach(function (b) {
      b.onclick = function () { saveAppearance('theme', b.getAttribute('data-theme-choice')); };
    });
    document.querySelectorAll('.accent-dot').forEach(function (b) {
      b.onclick = function () { saveAppearance('accent', b.getAttribute('data-accent')); };
    });
    document.querySelectorAll('.gui-pill[data-gui-choice]').forEach(function (b) {
      b.onclick = function () { saveGui(b.getAttribute('data-gui-choice')); };
    });
    document.querySelectorAll('[data-console-start]').forEach(function (b) {
      b.onclick = function () { saveConsoleStart(b.getAttribute('data-console-start')); };
    });
    var simpleBtn = document.getElementById('simpleViewBtn');
    if (simpleBtn) simpleBtn.onclick = function () { saveSimpleView(!(STATE.settings && STATE.settings.simple_view)); };
    var simpleOff = document.getElementById('simpleOffBtn');
    if (simpleOff) simpleOff.onclick = function () { saveSimpleView(false); };
    var exportBtn = document.getElementById('exportSettingsBtn');
    if (exportBtn) exportBtn.onclick = exportSettings;
    var importBtn = document.getElementById('importSettingsBtn');
    if (importBtn) importBtn.onclick = importSettings;
    document.getElementById('updateCheckBtn').onclick = checkForUpdate;
    document.getElementById('updateInstallBtn').onclick = installUpdate;
    document.getElementById('accentCustomBtn').onclick = openColorDialog;
    document.getElementById('accentHex').onchange = function (ev) {
      var value = ev.target.value.trim().toLowerCase();
      if (value.charAt(0) !== '#') value = '#' + value;
      if (/^#[0-9a-f]{6}$/.test(value)) saveAppearance('accent', value);
      else syncAppearance();
    };
    document.getElementById('accentReset').onclick = function () { saveAppearance('accent', ''); };
    var langBtn = document.getElementById('settingsLanguageBtn');
    langBtn.onclick = function (ev) {
      ev.stopPropagation();
      if (!API) return renderLog('error', txt('notConnected'));
      ScriniumMenu.open(langBtn, [
        { value: 'en', label: 'English' },
        { value: 'de', label: 'Deutsch' }
      ], lang(), function (v) {
        API.settings_set_language(v).then(function (z) { applyState(z); loadSettings(); });
      });
    };
    document.getElementById('settingsAddToolBtn').onclick = installTool;
    document.getElementById('settingsCatalogBtn').onclick = loadCatalog;
  }

  function loadCatalog() {
    if (!API) return renderLog('error', txt('notConnected'));
    var note = document.getElementById('settingsCatalogNote');
    if (note) note.textContent = txt('settings.catalog_running');
    progressSet('settingsCatalogueProgress', null, 0, txt('settings.catalog_running'));
    ScriniumPicker.configure({
      api: API,
      txt: txt,
      pkgText: pkgText,
      note: function (text) { renderLog('info', text); },
      done: function () { settingsChanged(); }
    });
    return API.settings_catalog_read().then(function (data) {
      progressDone('settingsCatalogueProgress');
      renderCatalog(data);
    }).catch(function (e) {
      progressDone('settingsCatalogueProgress');
      renderCatalog({ ok: false, message: String((e && e.message) || e) });
    });
  }

  function renderSettings(dat) {
    STATE.version = dat.version || STATE.version || '';
    STATE.settings.gui = dat.gui || STATE.settings.gui || 'modern';
    syncGui(STATE.settings.gui);
    syncConsoleStart(STATE.settings.console_on_start);
    syncSimpleView();
    renderUpdate();

    var langTxt = document.getElementById('settingsLanguageLabel');
    if (langTxt && dat.language) langTxt.textContent = dat.language === 'de' ? 'Deutsch' : 'English';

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
      title.className = 'text-title-md text-on-surface truncate';
      title.textContent = (typeof t === 'string') ? t : (t.name || t.id || t.path || 'Tool');
      left.appendChild(title);
      row.appendChild(left);

      if (t && t.id) {
        var on = !!t.on;
        var sel = document.createElement('button');
        sel.type = 'button';
        sel.className = 'pkg-status-btn rounded-full px-gutter-md py-gutter-xs border cursor-pointer font-label text-label-lg ' + (on
          ? 'bg-success-container text-on-success-container border-outline-variant'
          : 'bg-surface-container-high text-on-surface-variant border-outline-variant');
        sel.setAttribute('role', 'switch');
        sel.setAttribute('aria-checked', on ? 'true' : 'false');
        sel.setAttribute('aria-label', (t.name || t.id) + ': ' + (on ? txt('settings.active') : txt('settings.off')));
        sel.setAttribute('title', on ? txt('settings.active') : txt('settings.off'));
        sel.textContent = on ? txt('settings.active') : txt('settings.off');
        sel.onclick = function () {
          if (!API) return;
          sel.disabled = true;
          API.toggle_tool(t.id, !on).then(function () {
            snackbar((t.name || t.id) + ': ' + (!on ? txt('settings.active') : txt('settings.off')));
            settingsChanged();
          }).catch(function (e) {
            sel.disabled = false;
            bannerShow('settingsToolsError', String((e && e.message) || e), txt('window.retry'), settingsChanged);
          });
        };
        row.appendChild(sel);
      } else if (t && t.path) {
        var rm = document.createElement('button');
        rm.className = 'pkg-uninstall-btn rounded-full px-gutter-md py-gutter-xs border border-outline-variant text-error cursor-pointer';
        rm.textContent = txt('settings.remove');
        rm.onclick = function () {
          if (!API) return;
          rm.disabled = true;
          API.settings_remove_tool(t.path).then(function () {
            snackbar(txt('settings.remove') + ': ' + (t.name || t.path));
            settingsChanged();
          }).catch(function (e) {
            rm.disabled = false;
            bannerShow('settingsToolsError', String((e && e.message) || e), txt('window.retry'), settingsChanged);
          });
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
      var reason = pkgText((data && data.message) || '');
      if (note) note.textContent = txt('settings.catalog_error').replace('{reason}', reason);
      bannerShow('settingsCatalogueError', txt('settings.catalog_error').replace('{reason}', reason), txt('window.retry_catalogue'), function () { loadCatalog(); });
      return;
    }
    bannerHide('settingsCatalogueError');
    var rows = data.entries || [];
    if (!rows.length) {
      if (note) {
        note.textContent = txt('settings.catalog_empty');
        note.appendChild(catalogRetryButton());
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
      btn.className = 'shrink-0 rounded-full px-gutter-md py-gutter-xs border font-label text-label-lg ' + (entry.installed
        ? 'border-outline-variant text-on-surface-variant'
        : 'border-primary text-primary cursor-pointer');
      btn.textContent = entry.installed
        ? (entry.update ? txt('settings.catalog_update')
                        : txt('settings.catalog_installed'))
        : txt('settings.catalog_install');
      btn.disabled = !!entry.installed && !entry.update;
      btn.setAttribute('data-updating', '0');
      btn.onclick = function () {
        if (!API || btn.disabled) return;
        if (entry.installed && entry.update) {
          btn.disabled = true;
          btn.setAttribute('data-updating', '1');
          progressSet('settingsCatalogueProgress', null, 0, fillText('settings.catalog_running_name', { name: entry.name }));
          return API.settings_catalog_update(entry.id).then(function (res) {
            progressDone('settingsCatalogueProgress');
            var msg = (res && res.text) || (txt('settings.catalog_updated').replace('{id}', entry.id)
              .replace('{old}', entry.version || '').replace('{new}', entry.version || ''));
            if (res && res.error) bannerShow('settingsCatalogueError', msg, txt('window.retry_catalogue'), loadCatalog);
            else snackbar(msg);
            return API.settings_catalog_read().then(renderCatalog);
          }).catch(function (e) {
            progressDone('settingsCatalogueProgress');
            bannerShow('settingsCatalogueError', String((e && e.message) || e), txt('window.retry_catalogue'), loadCatalog);
          });
        }
        ScriniumPicker.catalog(entry);
        return API.settings_catalog_read().then(renderCatalog);
      };
      row.appendChild(btn);
      list.appendChild(row);
    });
    list.classList.remove('hidden');
  }


  function bindUi() {
    document.querySelectorAll('button').forEach(bindRipple);
    bindSettings();
    bindColorDialog();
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
    document.addEventListener('keydown', function (ev) {
      if (COLOR) {
        if (ev.key === 'Escape') {
          closeColorDialog(true);
          ev.preventDefault();
          return;
        }
        if (ev.key === 'Tab') {
          trapColorFocus(ev);
          return;
        }
      }
    });

    var runBtn = document.getElementById('runToolBtn');
    if (runBtn) runBtn.onclick = function () {
      var t = currentTool();
      if (!t) return renderLog('info', txt('error.no_tool'));
      runTool(t);
    };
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
          if (!STATE.toolUi) renderSelectedTool();
        }
        if (wid && wid === SELECTED) loadPreview();
      }
    });
  }

  function syncConsoleTool() {
    if (window.ScriniumConsole) window.ScriniumConsole.setActiveTool(SELECTED || '');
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
