/* The right-hand console: tabs, filters, input line and the command palette.
 *
 * Shared by both windows. A page passes in the bridge API, the text lookup and
 * the active tool; lines live in the bridge (per-tool ring buffer), the console
 * only keeps the tab, filters, collapse state and input history in the page.
 */
(function () {
  'use strict';

  var STORAGE_KEY = 'scrinium_console';

  var STATE = {
    api: null, txt: null, onEvent: null, activeTool: '',
    tab: '', level: '', search: '', since: 0,
    lines: [], tabs: [], history: [], histPos: -1,
    collapsed: false, unread: 0, poll: null, palette: null,
    busy: false, dryRun: false, width: 0, resizing: null
  };

  var WIDTH_MIN = 220;
  var WIDTH_MAX = 1100;
  var WIDTH_STEP = 8;

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function t(key, values) {
    var text = STATE.txt ? STATE.txt(key) : key;
    Object.keys(values || {}).forEach(function (name) {
      text = text.replace('{' + name + '}', values[name]);
    });
    return text;
  }

  function stored() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function save() {
    var out = { tab: STATE.tab, level: STATE.level, search: STATE.search,
                collapsed: STATE.collapsed, width: STATE.width };
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(out));
    } catch (e) {
      // webkitgtk has no localStorage for file:// pages; state still lives here
    }
  }

  function restore() {
    var saved = stored();
    if (!saved) return;
    STATE.tab = typeof saved.tab === 'string' ? saved.tab : '';
    STATE.level = typeof saved.level === 'string' ? saved.level : '';
    STATE.search = typeof saved.search === 'string' ? saved.search : '';
    STATE.collapsed = !!saved.collapsed;
    STATE.width = clampWidth(saved.width);
  }

  function clampWidth(value) {
    var width = Number(value) || 0;
    if (width <= 0) return 0;
    return Math.max(WIDTH_MIN, Math.min(WIDTH_MAX, Math.round(width)));
  }

  function widthTarget() {
    return document.getElementById('consolePanel')
      || document.getElementById('consoleDock')
      || null;
  }

  function applyWidth(width) {
    STATE.width = clampWidth(width);
    var panel = widthTarget();
    if (!panel) return STATE.width;
    var dock = panel.classList.contains('dock');
    if (STATE.width) {
      if (dock) {
        panel.style.height = STATE.width + 'px';
        panel.style.width = '';
      } else {
        panel.style.width = STATE.width + 'px';
        panel.style.height = '';
      }
      panel.classList.add('has-width');
    } else {
      panel.style.width = '';
      panel.style.height = '';
      panel.classList.remove('has-width');
    }
    return STATE.width;
  }

  function savePreference() {
    if (!STATE.api || !STATE.api.console_set) return Promise.resolve(null);
    return Promise.resolve(STATE.api.console_set(null, STATE.width || 0,
      !!STATE.collapsed)).catch(function () { return null; });
  }

  function resizeTo(width) {
    var next = applyWidth(width);
    save();
    return next;
  }

  function finishResize() {
    if (!STATE.resizing) return;
    STATE.resizing = null;
    savePreference();
  }

  function bindResize() {
    var handle = document.getElementById('consoleResizeHandle');
    if (!handle || handle._tuiBound) return;
    handle._tuiBound = true;
    handle.setAttribute('role', 'separator');
    handle.setAttribute('aria-orientation', 'vertical');
    handle.setAttribute('tabindex', '0');
    handle.setAttribute('aria-label', t('console.resize'));
    var startX = 0;
    var startWidth = 0;
    function move(ev) {
      if (!STATE.resizing) return;
      var x = ev && ev.clientX !== undefined ? ev.clientX : null;
      if (x === null) return;
      var delta = x - startX;
      var width = startWidth + (STATE.resizing.side === 'left' ? delta : -delta);
      applyWidth(width);
    }
    function end() {
      if (!STATE.resizing) return;
      finishResize();
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerup', end);
    }
    handle.addEventListener('pointerdown', function (ev) {
      STATE.resizing = { side: 'left', start: (STATE.width || 360) };
      startX = ev && ev.clientX !== undefined ? ev.clientX : 0;
      startWidth = STATE.width || 360;
      document.addEventListener('pointermove', move);
      document.addEventListener('pointerup', end);
    });
    handle.addEventListener('keydown', function (ev) {
      var step = ev.shiftKey ? WIDTH_STEP * 4 : WIDTH_STEP;
      var base = STATE.width || 360;
      if (ev.key === 'ArrowLeft') { resizeTo(base - step); savePreference(); ev.preventDefault(); }
      else if (ev.key === 'ArrowRight') { resizeTo(base + step); savePreference(); ev.preventDefault(); }
      else if (ev.key === 'Home') { resizeTo(WIDTH_MIN); savePreference(); ev.preventDefault(); }
      else if (ev.key === 'End') { resizeTo(WIDTH_MAX); savePreference(); ev.preventDefault(); }
    });
  }

  function renderTabs() {
    var box = document.getElementById('consoleTabs');
    if (!box) return;
    box.innerHTML = '';
    var rows = [{ tool: '', label: t('console.tab_all') }];
    (STATE.tabs || []).forEach(function (row) {
      rows.push({ tool: row.tool, label: row.tool, count: row.count });
    });
    if (STATE.tab && !rows.some(function (row) { return row.tool === STATE.tab; })) {
      rows.push({ tool: STATE.tab, label: STATE.tab, count: 0 });
    }
    rows.forEach(function (row) {
      var active = (STATE.tab || '') === row.tool;
      var b = el('button', 'console-tab' + (active ? ' is-active' : ''),
                 row.label + (row.count !== undefined ? ' (' + row.count + ')' : ''));
      b.type = 'button';
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', active ? 'true' : 'false');
      b.setAttribute('data-console-tab', row.tool);
      b.onclick = function () { selectTab(row.tool); };
      box.appendChild(b);
    });
  }

  function selectTab(tab) {
    STATE.tab = tab || '';
    STATE.since = 0;
    STATE.lines = [];
    save();
    return refresh();
  }

  function lineMatches(row) {
    if (STATE.level && row.level !== STATE.level) return false;
    if (STATE.search) {
      var needle = STATE.search.toLowerCase();
      if ((row.text + ' ' + row.tool).toLowerCase().indexOf(needle) < 0) return false;
    }
    return true;
  }

  function renderLines() {
    var box = document.getElementById('statusLogsContainer');
    if (!box) return;
    var nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 24;
    box.innerHTML = '';
    var shown = (STATE.lines || []).filter(lineMatches);
    if (!shown.length) {
      var empty = el('div', 'console-empty', t('console.empty'));
      if (STATE.level || STATE.search) {
        empty.textContent = t('console.filter_none');
      }
      box.appendChild(empty);
    }
    shown.forEach(function (row) {
      var line = el('div', 'console-line console-level-' + row.level);
      line.setAttribute('data-console-line', String(row.id || ''));
      line.appendChild(el('span', 'console-time', row.time || ''));
      line.appendChild(el('span', 'console-level', t('console.level_' + row.level)));
      if (row.tool) line.appendChild(el('span', 'console-tool', row.tool));
      line.appendChild(el('span', 'console-text', row.text || ''));
      if (row.details) {
        var more = el('details', 'console-details');
        more.appendChild(el('summary', '', '…'));
        more.appendChild(el('pre', '', row.details));
        line.appendChild(more);
      }
      box.appendChild(line);
    });
    var jump = document.getElementById('consoleJumpBtn');
    if (jump) jump.classList.toggle('hidden', nearBottom);
    if (nearBottom) box.scrollTop = box.scrollHeight;
  }

  function jump() {
    var box = document.getElementById('statusLogsContainer');
    if (box) box.scrollTop = box.scrollHeight;
  }

  function updateBadge() {
    var toggle = document.getElementById('consoleToggleBtn');
    if (toggle) {
      var label = STATE.collapsed ? t('console.expand') : t('console.collapse');
      toggle.setAttribute('aria-expanded', STATE.collapsed ? 'false' : 'true');
      toggle.setAttribute('aria-label', label);
      toggle.title = label;
    }
    var badge = document.getElementById('consoleUnreadBadge');
    if (badge) {
      badge.textContent = STATE.unread ? t('console.collapsed_new', { count: STATE.unread }) : '';
      badge.classList.toggle('hidden', !STATE.unread);
    }
    var panel = document.getElementById('consolePanel');
    if (panel) panel.classList.toggle('is-collapsed', !!STATE.collapsed);
  }

  function schedule() {
    if (STATE.poll) return;
    STATE.poll = setTimeout(function () { STATE.poll = null; refresh(); }, 120);
  }

  function refresh() {
    if (!STATE.api || !STATE.api.console_lines) return Promise.resolve();
    return Promise.resolve(STATE.api.console_lines(STATE.tab || '', STATE.level || '',
      STATE.search || '', STATE.since)).then(function (res) {
      if (!res || !res.ok) return;
      var fresh = res.lines || [];
      if (fresh.length && STATE.lines.length && STATE.since && fresh[0].id <= STATE.since) {
        fresh = fresh.filter(function (row) { return row.id > STATE.since; });
      }
      STATE.lines = STATE.since ? STATE.lines.concat(fresh) : fresh;
      STATE.tabs = res.tabs || [];
      if (typeof res.last === 'number') STATE.since = res.last;
      if (STATE.collapsed) STATE.unread += fresh.length;
      renderTabs();
      renderLines();
      updateBadge();
      return res;
    }).catch(function () {});
  }

  function append(row) {
    if (!row) return;
    if (row.tool && !STATE.tabs.some(function (item) { return item.tool === row.tool; })) {
      STATE.tabs.push({ tool: row.tool, count: 1 });
    }
    if ((STATE.tab || '') !== '' && row.tool && row.tool !== STATE.tab) {
      renderTabs();
      return;
    }
    STATE.lines.push(row);
    if (typeof row.id === 'number' && row.id > STATE.since) STATE.since = row.id;
    if (STATE.collapsed) STATE.unread += 1;
    renderTabs();
    renderLines();
    updateBadge();
  }

  function log(level, text, tool, details) {
    if (!text) return;
    append({ level: level || 'info', text: String(text), tool: tool || '',
             time: new Date().toTimeString().slice(0, 8), details: details || '' });
  }

  function copyAll() {
    var text = (STATE.lines || []).filter(lineMatches).map(function (row) {
      return [row.time, row.level, row.tool, row.text].filter(Boolean).join(' ');
    }).join('\n');
    var button = document.getElementById('consoleCopyBtn');
    var done = function (ok) {
      if (!button) return;
      var old = button.textContent;
      button.textContent = ok ? t('console.copied') : t('console.copy_failed');
      setTimeout(function () { button.textContent = old; }, 1200);
    };
    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); },
        function () { done(false); });
    } else {
      done(false);
    }
  }

  function clear() {
    if (!STATE.api || !STATE.api.console_clear) return Promise.resolve();
    return Promise.resolve(STATE.api.console_clear(STATE.tab || '')).then(function (res) {
      STATE.lines = [];
      STATE.since = res && typeof res.last === 'number' ? res.last : 0;
      STATE.unread = 0;
      STATE.tabs = (res && res.tabs) || [];
      renderTabs();
      renderLines();
      updateBadge();
      return res;
    });
  }

  function toggleCollapse(on) {
    STATE.collapsed = on === undefined ? !STATE.collapsed : !!on;
    if (!STATE.collapsed) STATE.unread = 0;
    save();
    updateBadge();
    savePreference();
    return STATE.collapsed;
  }

  function setFilter(name, value) {
    STATE[name] = value || '';
    STATE.since = 0;
    STATE.lines = [];
    save();
    return refresh();
  }

  function setSearch(value) {
    if (STATE.search === (value || '')) return Promise.resolve();
    return setFilter('search', value);
  }

  function activeTool() {
    return STATE.activeTool || '';
  }

  function parseInput(text) {
    var raw = String(text || '').trim();
    if (!raw) return null;
    var force = false;
    if (raw.charAt(0) === '!') {
      force = true;
      raw = raw.slice(1).trim();
    }
    var words = raw.split(/\s+/);
    if (words[0] === 'help' || words[0] === '?') {
      return { kind: 'help', words: words.slice(1), force: force };
    }
    if (words[0] === 'clear') return { kind: 'clear', force: force };
    if (words[0] === 'dry') {
      return { kind: 'dry', value: words[1] || '', force: force };
    }
    if (words[0] === 'tool' && words.length > 1) {
      return { kind: 'command', wid: words[1], name: words[2] || '',
               args: words.slice(3), force: force };
    }
    return { kind: 'command', wid: '', name: words[0], args: words.slice(1),
             force: force };
  }

  function runCommand(wid, name, args) {
    if (!STATE.api || !STATE.api.console_command) return Promise.resolve();
    var target = wid || activeTool();
    if (!target) {
      log('error', t('console.command_missing', { name: name, id: '—' }));
      return Promise.resolve();
    }
    if (STATE.busy) {
      log('warn', t('console.running', { label: name }));
      return Promise.resolve();
    }
    STATE.busy = true;
    return Promise.resolve(STATE.api.console_command(target, name, args || [], {}))
      .then(function (res) {
        STATE.busy = false;
        if (!res) return;
        if (res.line) append(res.line);
        if (res.error && (!res.line || res.line.text !== res.error)) {
          log('error', res.error, target);
        }
        if (typeof STATE.onEvent === 'function') STATE.onEvent(res, target, name);
        refresh();
        return res;
      }).catch(function (err) {
        STATE.busy = false;
        log('error', String((err && err.message) || err), target);
      });
  }

  function confirmInline(wid, name) {
    return new Promise(function (resolve) {
      var bar = document.getElementById('consoleConfirmBar');
      var text = document.getElementById('consoleConfirmText');
      var go = document.getElementById('consoleConfirmGo');
      var no = document.getElementById('consoleConfirmNo');
      if (!bar || !go || !no) { resolve(true); return; }
      if (text) text.textContent = t('console.confirm_text', { label: name });
      bar.classList.remove('hidden');
      function done(value) {
        bar.classList.add('hidden');
        go.onclick = null;
        no.onclick = null;
        resolve(value);
      }
      go.textContent = t('console.confirm_run');
      go.onclick = function () { done(true); };
      no.onclick = function () { done(false); };
    });
  }

  function isDangerous(wid, name) {
    if (!STATE.api || !STATE.api.tool_commands) return Promise.resolve(false);
    return Promise.resolve(STATE.api.tool_commands(wid)).then(function (res) {
      var rows = (res && res.commands) || [];
      var hit = rows.filter(function (row) { return row.name === name; });
      return !!(hit.length && hit[0].dangerous);
    }).catch(function () { return false; });
  }

  function runMacro(wid, steps) {
    var list = Array.isArray(steps) ? steps.slice(0, 24) : [];
    if (!list.length) return Promise.resolve({ ok: true, steps: 0 });
    if (STATE.api && STATE.api.console_macro) {
      return Promise.resolve(STATE.api.console_macro(wid || activeTool(), list))
        .then(function (res) {
          if (res && res.line) append(res.line);
          if (typeof STATE.onEvent === 'function') STATE.onEvent(res, wid || activeTool(), 'macro');
          refresh();
          return res;
        });
    }
    var index = 0;
    function next(last) {
      if (index >= list.length) return Promise.resolve(last || { ok: true });
      var step = list[index] || {};
      var name = typeof step === 'string' ? step : step.name;
      var args = typeof step === 'object' && Array.isArray(step.args) ? step.args : [];
      var label = typeof step === 'object' && step.label ? step.label : name;
      index += 1;
      log('info', t('console.macro_step', { n: index, label: label }), wid || activeTool());
      return runCommand(wid, name, args).then(function (res) {
        if (res && res.ok === false) {
          log('error', t('console.macro_failed', { n: index,
            error: res.error || res.text || name }), wid || activeTool());
          return res;
        }
        var continue_on_fail = typeof step === 'object' && step.only_on_success === false;
        return continue_on_fail ? next(res) : (res && res.ok === false ? res : next(res));
      });
    }
    return next(null).then(function (res) {
      log('ok', t('console.macro_done', { count: list.length }), wid || activeTool());
      return res;
    });
  }

  function confirmDanger(wid, name) {
    return isDangerous(wid, name).then(function (dangerous) {
      return dangerous ? confirmInline(wid, name) : true;
    });
  }

  function runLine(text, forced) {
    var parsed = parseInput(text);
    if (!parsed) return Promise.resolve();
    STATE.history.push(String(text));
    if (STATE.history.length > 100) STATE.history.shift();
    STATE.histPos = -1;
    if (parsed.kind === 'clear') return clear();
    if (parsed.kind === 'dry') {
      var flag = parsed.value === 'on' ? true : parsed.value === 'off' ? false : undefined;
      return toggleDry(flag);
    }
    if (parsed.kind === 'help') return showHelp(parsed.words[0]);
    var wid = parsed.wid || activeTool();
    if (!wid) {
      log('error', t('console.command_missing', { name: parsed.name, id: '—' }));
      return Promise.resolve();
    }
    var confirmed = !!parsed.force || !!forced;
    var gate = confirmed ? Promise.resolve(true) : isDangerous(wid, parsed.name)
      .then(function (dangerous) {
        return dangerous ? confirmInline(wid, parsed.name) : true;
      });
    return gate.then(function (ok) {
      if (!ok) return;
      return runCommand(wid, parsed.name, parsed.args);
    });
  }

  function showHelp(name) {
    if (!STATE.api || !STATE.api.tool_commands) return Promise.resolve();
    var wid = activeTool();
    if (!wid) {
      log('error', t('console.no_command', { name: name || 'help' }));
      return Promise.resolve();
    }
    return Promise.resolve(STATE.api.tool_commands(wid)).then(function (res) {
      var rows = (res && res.commands) || [];
      if (name) {
        var hit = rows.filter(function (row) { return row.name === name; });
        if (!hit.length) {
          log('error', t('console.help_unknown', { name: name }), wid);
          return;
        }
        rows = hit;
      }
      rows.forEach(function (row) {
        var usage = row.name;
        if (row.args && row.args.length) {
          usage += ' ' + row.args.map(function (a) { return a.value; }).join(' ');
        }
        log('info', usage + ' — ' + row.help, wid);
      });
    });
  }

  function toggleDry(on) {
    if (!STATE.api || !STATE.api.dry_run) return Promise.resolve();
    var want = on === undefined ? !STATE.dryRun : on;
    return Promise.resolve(STATE.api.dry_run(want))
      .then(function (res) {
        STATE.dryRun = !!(res && res.dry_run);
        var button = document.getElementById('consoleDryBtn');
        if (button) {
          button.setAttribute('aria-pressed', STATE.dryRun ? 'true' : 'false');
          button.classList.toggle('is-on', STATE.dryRun);
        }
        log('info', t(STATE.dryRun ? 'console.dry_on' : 'console.dry_off'));
        if (typeof STATE.onEvent === 'function') {
          STATE.onEvent({ dry_run: STATE.dryRun }, '', 'dry');
        }
        return res;
      });
  }

  function paletteOpen() {
    var dialog = document.getElementById('commandPalette');
    if (!dialog) return;
    var input = document.getElementById('paletteInput');
    var list = document.getElementById('paletteList');
    STATE.palette = { items: [], index: 0 };
    dialog.classList.remove('hidden');
    if (list) list.innerHTML = '';
    if (input) { input.value = ''; input.focus(); }
    loadPalette('');
  }

  function paletteClose() {
    var dialog = document.getElementById('commandPalette');
    if (dialog) dialog.classList.add('hidden');
    STATE.palette = null;
    var open = document.getElementById('consoleInput');
    if (open) open.focus();
  }

  function loadPalette(query) {
    if (!STATE.api || !STATE.api.command_palette) return;
    Promise.resolve(STATE.api.command_palette()).then(function (res) {
      if (!STATE.palette) return;
      var rows = (res && res.commands) || [];
      var needle = String(query || '').toLowerCase();
      rows = rows.filter(function (row) {
        return !needle || (row.name + ' ' + row.tool + ' ' + (row.tool_name || ''))
          .toLowerCase().indexOf(needle) >= 0;
      });
      STATE.palette.items = rows.slice(0, 80);
      STATE.palette.index = 0;
      renderPalette();
    }).catch(function () {});
  }

  function renderPalette() {
    var list = document.getElementById('paletteList');
    if (!list || !STATE.palette) return;
    list.innerHTML = '';
    var items = STATE.palette.items;
    if (!items.length) {
      var input = document.getElementById('paletteInput');
      list.appendChild(el('div', 'palette-empty',
        t('console.palette_empty', { query: input ? input.value : '' })));
      return;
    }
    items.forEach(function (row, i) {
      var b = el('button', 'palette-item' + (i === STATE.palette.index ? ' is-active' : ''));
      b.type = 'button';
      b.setAttribute('role', 'option');
      b.setAttribute('aria-selected', i === STATE.palette.index ? 'true' : 'false');
      b.appendChild(el('span', 'palette-name', row.name));
      b.appendChild(el('span', 'palette-tool',
        (row.tool_name || row.tool) + ' · ' + row.help));
      if (row.dangerous) b.appendChild(el('span', 'palette-danger', '!'));
      b.onclick = function () { paletteRun(row); };
      list.appendChild(b);
    });
  }

  function paletteRun(row) {
    if (!row) return;
    paletteClose();
    STATE.tab = row.tool;
    STATE.since = 0;
    save();
    isDangerous(row.tool, row.name).then(function (dangerous) {
      return dangerous ? confirmInline(row.tool, row.name) : true;
    }).then(function (ok) {
      if (!ok) return;
      return runCommand(row.tool, row.name, []);
    });
  }

  function paletteKey(ev) {
    if (!STATE.palette) return;
    var items = STATE.palette.items || [];
    if (ev.key === 'Escape') { paletteClose(); ev.preventDefault(); return; }
    if (ev.key === 'ArrowDown' && items.length) {
      STATE.palette.index = (STATE.palette.index + 1) % items.length;
      renderPalette(); ev.preventDefault(); return;
    }
    if (ev.key === 'ArrowUp' && items.length) {
      STATE.palette.index = (STATE.palette.index - 1 + items.length) % items.length;
      renderPalette(); ev.preventDefault(); return;
    }
    if (ev.key === 'Enter') {
      var row = items[STATE.palette.index];
      if (row) { paletteRun(row); ev.preventDefault(); }
    }
  }

  function historyKey(ev, input) {
    if (ev.key === 'ArrowUp' && STATE.history.length) {
      STATE.histPos = STATE.histPos < 0 ? STATE.history.length - 1
        : Math.max(0, STATE.histPos - 1);
      input.value = STATE.history[STATE.histPos];
      ev.preventDefault();
      return true;
    }
    if (ev.key === 'ArrowDown' && STATE.histPos >= 0) {
      STATE.histPos += 1;
      if (STATE.histPos >= STATE.history.length) {
        STATE.histPos = -1;
        input.value = '';
      } else {
        input.value = STATE.history[STATE.histPos];
      }
      ev.preventDefault();
      return true;
    }
    return false;
  }

  function bind() {
    var input = document.getElementById('consoleInput');
    if (input) {
      input.addEventListener('keydown', function (ev) {
        if (historyKey(ev, input)) return;
        if (ev.key === 'Enter') {
          ev.preventDefault();
          var text = input.value;
          input.value = '';
          runLine(text);
        }
      });
    }
    var clearBtn = document.getElementById('consoleClearBtn');
    if (clearBtn) clearBtn.onclick = function () { clear(); };
    var copyBtn = document.getElementById('consoleCopyBtn');
    if (copyBtn) copyBtn.onclick = copyAll;
    var jumpBtn = document.getElementById('consoleJumpBtn');
    if (jumpBtn) jumpBtn.onclick = jump;
    var toggleBtn = document.getElementById('consoleToggleBtn');
    if (toggleBtn) toggleBtn.onclick = function () { toggleCollapse(); };
    var dryBtn = document.getElementById('consoleDryBtn');
    if (dryBtn) dryBtn.onclick = function () { toggleDry(); };
    var search = document.getElementById('consoleSearch');
    if (search) search.addEventListener('input', function () { setSearch(search.value); });
    var level = document.getElementById('consoleLevel');
    if (level) level.addEventListener('change', function () {
      setFilter('level', level.value);
    });
    document.querySelectorAll('[data-console-level-chip]').forEach(function (chip) {
      chip.onclick = function () {
        setFilter('level', chip.getAttribute('data-console-level-chip') || '');
      };
    });
    var reset = document.getElementById('consoleFilterReset');
    if (reset) reset.onclick = function () {
      if (level) level.value = '';
      if (search) search.value = '';
      STATE.level = '';
      STATE.search = '';
      setFilter('level', '');
    };
    var palette = document.getElementById('commandPalette');
    if (palette) {
      palette.addEventListener('click', function (ev) {
        if (ev.target === palette) paletteClose();
      });
    }
    var palInput = document.getElementById('paletteInput');
    if (palInput) {
      palInput.addEventListener('input', function () { loadPalette(palInput.value); });
      palInput.addEventListener('keydown', paletteKey);
    }
    var palClose = document.getElementById('paletteClose');
    if (palClose) palClose.onclick = paletteClose;
  }

  function bindKeys() {
    if (typeof document.addEventListener !== 'function') return;
    document.addEventListener('keydown', function (ev) {
      if (STATE.palette) {
        if (ev.key === 'Escape') { paletteClose(); ev.preventDefault(); }
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === 'k' || ev.key === 'K')) {
        ev.preventDefault();
        paletteOpen();
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === 'b' || ev.key === 'B')) {
        ev.preventDefault();
        toggleCollapse();
      }
    });
  }

  function applyStart(opts) {
    var mode = opts && opts.onStart ? String(opts.onStart) : '';
    var width = opts && opts.width !== undefined ? opts.width : undefined;
    if (width !== undefined) STATE.width = clampWidth(width);
    if (mode === 'on') STATE.collapsed = false;
    else if (mode === 'off') STATE.collapsed = true;
    else if (mode === 'last') STATE.collapsed = !!opts.lastCollapsed;
    if (STATE.collapsed) STATE.unread = 0;
  }

  function mount(opts) {
    STATE.api = opts.api || null;
    STATE.txt = opts.txt || function (key) { return key; };
    STATE.onEvent = opts.onEvent || null;
    STATE.activeTool = opts.activeTool || '';
    STATE.lines = [];
    STATE.since = 0;
    STATE.tabs = [];
    restore();
    applyStart(opts);
    bind();
    bindKeys();
    bindResize();
    applyWidth(STATE.width);
    updateBadge();
    return refresh();
  }

  function unmount() {
    if (STATE.poll) { clearTimeout(STATE.poll); STATE.poll = null; }
    STATE.api = null;
  }

  window.ScriniumConsole = {
    mount: mount,
    unmount: unmount,
    refresh: refresh,
    schedule: schedule,
    log: log,
    append: append,
    clear: clear,
    toggle: toggleCollapse,
    collapse: function (on) { return toggleCollapse(!!on); },
    collapsed: function () { return !!STATE.collapsed; },
    width: function (value) {
      if (value === undefined) return STATE.width;
      var next = resizeTo(value);
      savePreference();
      return next;
    },
    applyStart: applyStart,
    savePreference: savePreference,
    sync: function () {
      applyWidth(STATE.width);
      updateBadge();
      return STATE.collapsed;
    },
    unread: function () { return STATE.unread; },
    tab: function () { return STATE.tab; },
    setTab: selectTab,
    setLevel: function (value) { return setFilter('level', value); },
    setSearch: setSearch,
    filter: lineMatches,
    dry: toggleDry,
    runLine: runLine,
    runCommand: runCommand,
    runMacro: runMacro,
    confirm: confirmDanger,
    palette: paletteOpen,
    paletteClose: paletteClose,
    paletteKey: paletteKey,
    setActiveTool: function (wid) { STATE.activeTool = wid || ''; },
    state: STATE
  };
})();
