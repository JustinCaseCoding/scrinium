(function () {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  var SLICE_COLORS = ['tui-chart-slice-0', 'tui-chart-slice-1', 'tui-chart-slice-2',
    'tui-chart-slice-3', 'tui-chart-slice-4', 'tui-chart-slice-5'];
  var ICONS = {
    add: 'M12 5v14M5 12h14',
    close: 'M18 6L6 18M6 6l12 12',
    delete: 'M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6',
    folder: 'M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z',
    info: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 16v-4M12 8h.01',
    play: 'M6 4l14 8-14 8z',
    refresh: 'M21 12a9 9 0 1 1-3-6.7M21 3v6h-6',
    settings: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1',
    check: 'M20 6L9 17l-5-5',
    warning: 'M12 3l10 18H2zM12 9v4M12 17h.01'
  };

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svg(tag, attrs) {
    var node = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach(function (key) {
      node.setAttribute(key, String(attrs[key]));
    });
    return node;
  }

  function applyColor(value) {
    var tokens = {
      primary: 'var(--tui-primary)',
      secondary: 'var(--tui-muted)',
      danger: 'var(--tui-error)',
      error: 'var(--tui-error)',
      success: 'var(--tui-success)',
      warning: 'var(--tui-warn)',
      warn: 'var(--tui-warn)',
      muted: 'var(--tui-muted)',
      surface: 'var(--tui-surface)'
    };
    if (!value) return '';
    if (Object.prototype.hasOwnProperty.call(tokens, value)) return tokens[value];
    return value;
  }

  function applyBox(node, spec) {
    if (spec.width === 'full') {
      node.style.width = '100%';
    } else if (typeof spec.width === 'number') {
      node.style.width = spec.width + 'px';
      node.style.maxWidth = '100%';
    }
    if (typeof spec.height === 'number') node.style.height = spec.height + 'px';
  }

  function applyPlacement(node, spec) {
    if (!Array.isArray(spec.at) || spec.at.length !== 4) return;
    node.style.gridColumn = spec.at[0] + ' / span ' + spec.at[2];
    node.style.gridRow = spec.at[1] + ' / span ' + spec.at[3];
  }

  function iconSvg(name, cls) {
    var path = ICONS[name];
    if (!path) return null;
    var s = svg('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.setAttribute('class', 'tui-btn-icon' + (cls ? ' ' + cls : ''));
    s.appendChild(svg('path', { d: path }));
    return s;
  }

  function formatNumber(value) {
    if (typeof value !== 'number' || !isFinite(value)) return '0';
    if (Math.abs(value) >= 1000000) return (value / 1000000).toFixed(1) + 'M';
    if (Math.abs(value) >= 1000) return (value / 1000).toFixed(1) + 'k';
    if (Number.isInteger(value)) return String(value);
    return value.toFixed(2);
  }

  function emptyChart(width, height) {
    var s = svg('svg', { viewBox: '0 0 ' + width + ' ' + height, 'class': 'tui-chart-svg' });
    return s;
  }

  function lineChart(node, kind) {
    var width = 640;
    var height = node.height || 220;
    var values = Array.isArray(node.data.values) ? node.data.values : [];
    var labels = Array.isArray(node.data.labels) ? node.data.labels : [];
    if (!values.length) return emptyChart(width, height);
    var pad = kind === 'sparkline'
      ? { l: 4, r: 4, t: 6, b: 6 }
      : { l: 40, r: 14, t: 14, b: 26 };
    var plotW = width - pad.l - pad.r;
    var plotH = height - pad.t - pad.b;
    var min = Math.min(0, Math.min.apply(null, values));
    var max = Math.max.apply(null, values.concat([node.data.threshold || min, 0]));
    if (max === min) max = min + 1;
    var threshold = node.data.threshold;
    if (typeof threshold === 'number' && threshold > max) max = threshold;
    var range = max - min;
    var s = svg('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      'class': 'tui-chart-svg',
      role: 'img'
    });
    function xAt(i) {
      if (values.length === 1) return pad.l + plotW / 2;
      return pad.l + (plotW * i) / (values.length - 1);
    }
    function yAt(value) {
      return pad.t + plotH * (1 - (value - min) / range);
    }
    if (kind !== 'sparkline') {
      for (var g = 0; g <= 4; g++) {
        var gy = pad.t + (plotH * g) / 4;
        s.appendChild(svg('line', { x1: pad.l, y1: gy, x2: width - pad.r, y2: gy, 'class': 'tui-chart-grid' }));
      }
      s.appendChild(svg('line', { x1: pad.l, y1: pad.t + plotH, x2: width - pad.r, y2: pad.t + plotH, 'class': 'tui-chart-axis' }));
      var step = Math.max(1, Math.ceil(labels.length / 6));
      labels.forEach(function (label, i) {
        if (i % step !== 0 && i !== labels.length - 1) return;
        var t = svg('text', { x: xAt(i), y: height - 7, 'class': 'tui-chart-label', 'text-anchor': 'middle' });
        t.textContent = String(label).slice(0, 16);
        s.appendChild(t);
      });
      var top = svg('text', { x: 4, y: pad.t + 4, 'class': 'tui-chart-label' });
      top.textContent = formatNumber(max);
      s.appendChild(top);
      var bottom = svg('text', { x: 4, y: pad.t + plotH + 4, 'class': 'tui-chart-label' });
      bottom.textContent = formatNumber(min);
      s.appendChild(bottom);
      if (typeof threshold === 'number') {
        var ty = yAt(threshold);
        s.appendChild(svg('line', { x1: pad.l, y1: ty, x2: width - pad.r, y2: ty, 'class': 'tui-chart-threshold' }));
      }
    }
    var points = values.map(function (value, i) { return xAt(i) + ',' + yAt(value); });
    if (kind !== 'sparkline') {
      var area = 'M' + xAt(0) + ',' + (pad.t + plotH) + ' L' + points.join(' L') + ' L' + xAt(values.length - 1) + ',' + (pad.t + plotH) + ' Z';
      s.appendChild(svg('path', { d: area, 'class': 'tui-chart-area' }));
    }
    s.appendChild(svg('polyline', { points: points.join(' '), 'class': 'tui-chart-line' }));
    var over = typeof threshold === 'number';
    values.forEach(function (value, i) {
      var cls = 'tui-chart-bar';
      if (kind === 'sparkline') cls += ' tui-chart-dot-spark';
      if (over && value >= threshold) cls += ' is-over';
      var dot = svg('circle', { cx: xAt(i), cy: yAt(value), r: kind === 'sparkline' ? 2 : 3, 'class': cls });
      markPoint(dot, node, value, labels[i], i);
      s.appendChild(dot);
    });
    return s;
  }

  function markPoint(elem, node, value, label, index) {
    var written = (label ? label + ': ' : '') + formatNumber(value);
    elem.setAttribute('data-tui-point', String(index));
    elem.setAttribute('data-tui-value', String(value));
    if (label !== undefined && label !== null && label !== '') {
      elem.setAttribute('data-tui-label', String(label));
    }
    elem.setAttribute('data-tui-tip', written);
    var title = svg('title');
    title.textContent = written;
    elem.appendChild(title);
    return elem;
  }

  function chartTip(body, text) {
    var tip = body.querySelector('.tui-chart-tip');
    if (!text) {
      if (tip) tip.classList.add('hidden');
      return;
    }
    if (!tip) {
      tip = el('span', 'tui-chart-tip');
      tip.setAttribute('role', 'status');
      body.appendChild(tip);
    }
    tip.textContent = String(text);
    tip.classList.remove('hidden');
  }

  function bindChart(body, node, ctx) {
    if (!ctx || typeof ctx.options.onEvent !== 'function') return;
    var svgEl = body.querySelector('svg');
    if (!svgEl) return;
    function pointOf(ev) {
      var target = ev && ev.target;
      while (target && target !== svgEl) {
        if (target.getAttribute && target.getAttribute('data-tui-tip') !== null) return target;
        target = target.parentNode;
      }
      return null;
    }
    svgEl.addEventListener('mouseover', function (ev) {
      var hit = pointOf(ev);
      chartTip(body, hit ? hit.getAttribute('data-tui-tip') : '');
    });
    svgEl.addEventListener('mouseout', function () { chartTip(body, ''); });
    svgEl.addEventListener('click', function (ev) {
      var hit = pointOf(ev);
      if (!hit || !node.click) return;
      var label = hit.getAttribute('data-tui-label');
      var value = hit.getAttribute('data-tui-value');
      var values = collectValues(ctx.root);
      if (label !== null && label !== '') values.chart_label = label;
      values.chart_value = value;
      values.chart_index = hit.getAttribute('data-tui-point');
      if (node.id) values.chart_id = node.id;
      handleEvent(ctx, node.click, values, null);
    });
  }

  function barChart(node) {
    var width = 640;
    var height = node.height || 220;
    var values = Array.isArray(node.data.values) ? node.data.values : [];
    var labels = Array.isArray(node.data.labels) ? node.data.labels : [];
    if (!values.length) return emptyChart(width, height);
    var pad = { l: 40, r: 14, t: 14, b: 26 };
    var plotW = width - pad.l - pad.r;
    var plotH = height - pad.t - pad.b;
    var max = Math.max.apply(null, values.concat([node.data.threshold || 0, 0]));
    var min = Math.min(0, Math.min.apply(null, values));
    if (max === min) max = min + 1;
    var threshold = node.data.threshold;
    if (typeof threshold === 'number' && threshold > max) max = threshold;
    var range = max - min;
    var s = svg('svg', { viewBox: '0 0 ' + width + ' ' + height, 'class': 'tui-chart-svg', role: 'img' });
    function yAt(value) { return pad.t + plotH * (1 - (value - min) / range); }
    for (var g = 0; g <= 4; g++) {
      var gy = pad.t + (plotH * g) / 4;
      s.appendChild(svg('line', { x1: pad.l, y1: gy, x2: width - pad.r, y2: gy, 'class': 'tui-chart-grid' }));
    }
    s.appendChild(svg('line', { x1: pad.l, y1: pad.t + plotH, x2: width - pad.r, y2: pad.t + plotH, 'class': 'tui-chart-axis' }));
    if (typeof threshold === 'number') {
      s.appendChild(svg('line', { x1: pad.l, y1: yAt(threshold), x2: width - pad.r, y2: yAt(threshold), 'class': 'tui-chart-threshold' }));
    }
    var slot = plotW / values.length;
    var barW = Math.max(2, Math.min(48, slot * 0.68));
    var step = Math.max(1, Math.ceil(labels.length / 8));
    values.forEach(function (value, i) {
      var cx = pad.l + slot * (i + 0.5);
      var y = yAt(value);
      var base = yAt(Math.max(0, min));
      var barCls = 'tui-chart-bar';
      if (typeof threshold === 'number' && value >= threshold) barCls += ' is-over';
      var rect = svg('rect', {
        x: cx - barW / 2,
        y: Math.min(y, base),
        width: barW,
        height: Math.max(1, Math.abs(base - y)),
        rx: 2,
        'class': barCls
      });
      markPoint(rect, node, value, labels[i], i);
      s.appendChild(rect);
      if (labels[i] && (i % step === 0 || i === values.length - 1)) {
        var t = svg('text', { x: cx, y: height - 7, 'class': 'tui-chart-label', 'text-anchor': 'middle' });
        t.textContent = String(labels[i]).slice(0, 10);
        s.appendChild(t);
      }
    });
    var top = svg('text', { x: 4, y: pad.t + 4, 'class': 'tui-chart-label' });
    top.textContent = formatNumber(max);
    s.appendChild(top);
    return s;
  }

  function pieChart(node) {
    var width = 640;
    var height = node.height || 220;
    var values = (Array.isArray(node.data.values) ? node.data.values : []).map(function (v) {
      return typeof v === 'number' && isFinite(v) && v > 0 ? v : 0;
    });
    var labels = Array.isArray(node.data.labels) ? node.data.labels : [];
    var total = values.reduce(function (a, b) { return a + b; }, 0);
    if (total <= 0) return emptyChart(width, height);
    var r = Math.max(20, Math.min(width / 4, height / 2 - 12));
    var cx = width / 2;
    var cy = height / 2;
    var startAngle = -Math.PI / 2;
    var s = svg('svg', { viewBox: '0 0 ' + width + ' ' + height, 'class': 'tui-chart-svg', role: 'img' });
    values.forEach(function (value, i) {
      if (value <= 0) return;
      var sweep = (value / total) * Math.PI * 2;
      var x1 = cx + r * Math.cos(startAngle);
      var y1 = cy + r * Math.sin(startAngle);
      var endAngle = startAngle + sweep;
      var x2 = cx + r * Math.cos(endAngle);
      var y2 = cy + r * Math.sin(endAngle);
      var large = sweep > Math.PI ? 1 : 0;
      var d;
      if (sweep >= Math.PI * 2 - 0.0001) {
        d = 'M' + (cx - r) + ',' + cy + ' A' + r + ',' + r + ' 0 1 1 ' + (cx + r) + ',' + cy + ' A' + r + ',' + r + ' 0 1 1 ' + (cx - r) + ',' + cy + ' Z';
      } else {
        d = 'M' + cx + ',' + cy + ' L' + x1 + ',' + y1 + ' A' + r + ',' + r + ' 0 ' + large + ' 1 ' + x2 + ',' + y2 + ' Z';
      }
      var slice = svg('path', { d: d, 'class': SLICE_COLORS[i % SLICE_COLORS.length] });
      markPoint(slice, node, value, labels[i], i);
      s.appendChild(slice);
      startAngle = endAngle;
    });
    return s;
  }

  function gaugeChart(node) {
    var width = 640;
    var height = node.height || 220;
    var low = typeof node.data.min === 'number' ? node.data.min : 0;
    var high = typeof node.data.max === 'number' ? node.data.max : 100;
    if (high <= low) high = low + 1;
    var value = typeof node.data.value === 'number' ? node.data.value : low;
    var ratio = Math.max(0, Math.min(1, (value - low) / (high - low)));
    var cx = width / 2;
    var cy = Math.min(height - 34, height / 2 + 34);
    var r = Math.max(24, Math.min(width * 0.22, cy - 22));
    var s = svg('svg', { viewBox: '0 0 ' + width + ' ' + height, 'class': 'tui-chart-svg', role: 'img' });
    var left = cx - r;
    var right = cx + r;
    s.appendChild(svg('path', {
      d: 'M' + left + ',' + cy + ' A' + r + ',' + r + ' 0 0 1 ' + right + ',' + cy,
      'class': 'tui-chart-gauge-bg'
    }));
    var angle = Math.PI + ratio * Math.PI;
    var ex = cx + r * Math.cos(angle);
    var ey = cy + r * Math.sin(angle);
    if (ratio > 0.0001) {
      var d = ratio >= 0.9999
        ? 'M' + left + ',' + cy + ' A' + r + ',' + r + ' 0 0 1 ' + right + ',' + cy
        : 'M' + left + ',' + cy + ' A' + r + ',' + r + ' 0 0 1 ' + ex + ',' + ey;
      s.appendChild(svg('path', { d: d, 'class': 'tui-chart-gauge-value' }));
    }
    var label = svg('text', { x: cx, y: cy - 12, 'class': 'tui-chart-gauge-text' });
    label.textContent = formatNumber(value);
    s.appendChild(label);
    if (node.data.label) {
      var caption = svg('text', { x: cx, y: cy + 16, 'class': 'tui-chart-gauge-label' });
      caption.textContent = String(node.data.label).slice(0, 40);
      s.appendChild(caption);
    }
    return s;
  }

  function chartSvg(node) {
    if (node.kind === 'bar') return barChart(node);
    if (node.kind === 'pie') return pieChart(node);
    if (node.kind === 'gauge') return gaugeChart(node);
    if (node.kind === 'sparkline') return lineChart(node, 'sparkline');
    return lineChart(node, 'line');
  }

  function collectValues(root) {
    var values = {};
    if (!root) return values;
    root.querySelectorAll('[data-tui-field]').forEach(function (control) {
      var key = control.getAttribute('data-tui-field');
      if (!key) return;
      values[key] = control.type === 'checkbox' ? !!control.checked : control.value;
    });
    return values;
  }

  function log(ctx, level, message) {
    if (!message) return;
    if (ctx.options && typeof ctx.options.onLog === 'function') {
      ctx.options.onLog(level, String(message));
    }
  }

  function handleEvent(ctx, key, values, source) {
    if (!key) return;
    if (!ctx.options || typeof ctx.options.onEvent !== 'function') {
      log(ctx, 'error', 'tool ui event handler is missing');
      return;
    }
    var button = source && source.tagName === 'BUTTON' ? source : null;
    if (button) {
      button._tuiBaseDisabled = button.disabled;
      button.classList.add('is-loading');
      button.disabled = true;
    }
    var finished = false;
    function finish() {
      if (finished) return;
      finished = true;
      if (!button) return;
      button.classList.remove('is-loading');
      button.disabled = !!button._tuiBaseDisabled;
    }
    ctx.seq = (ctx.seq || 0) + 1;
    var seq = ctx.seq;
    function round(res) {
      if (seq !== ctx.seq) return Promise.resolve(res || {});
      res = res || {};
      if (res.reload && typeof ctx.options.onReload === 'function') {
        finish();
        return Promise.resolve(ctx.options.onReload(key)).then(function () {
          if (res.text) log(ctx, res.ok === false ? 'error' : 'info', res.text);
          if (res.ok === false && res.error && res.error !== res.text) log(ctx, 'error', res.error);
          if (res.trace) log(ctx, 'error', res.trace);
          return res;
        });
      }
      if (res.ui) {
        if (typeof ctx.options.onTree === 'function') {
          ctx.options.onTree(res.ui);
        } else {
          ctx.root.innerHTML = '';
          ctx.root.appendChild(renderNode(res.ui, ctx));
        }
      } else if (res.updates) {
        applyUpdates(ctx.root, res.updates);
      }
      if (res.text) log(ctx, res.ok === false ? 'error' : 'info', res.text);
      if (res.ok === false && res.error && res.error !== res.text) log(ctx, 'error', res.error);
      if (res.trace) log(ctx, 'error', res.trace);
      finish();
      return Promise.resolve(res);
    }
    return Promise.resolve()
      .then(function () { return ctx.options.onEvent(key, values || {}); })
      .then(function (res) { return round(res); })
      .catch(function (err) {
        finish();
        log(ctx, 'error', String((err && err.message) || err));
      });
  }

  function findTarget(root, id) {
    if (!root) return null;
    if (root.getAttribute && root.getAttribute('data-tui-id') === id) return root;
    return root.querySelector('[data-tui-id="' + id + '"]');
  }

  function rebuildSelect(select, options, value) {
    if (!select) return;
    select.innerHTML = '';
    (options || []).forEach(function (option) {
      var o = document.createElement('option');
      o.value = option.value !== undefined ? String(option.value) : '';
      o.textContent = option.label !== undefined ? String(option.label) : o.value;
      select.appendChild(o);
    });
    if (value !== undefined && value !== null) select.value = String(value);
  }

  function updateChart(target, node, ctx) {
    var body = target.querySelector('[data-tui-chart]');
    if (!body) return;
    body.innerHTML = '';
    var chart = chartSvg(node);
    chart.setAttribute('data-tui-chart-svg', '1');
    body.appendChild(chart);
    bindChart(body, node, ctx || (target._tuiCtx || null));
    var tip = body.querySelector('.tui-chart-tip');
    if (tip) tip.classList.add('hidden');
  }

  function replaceNode(target, fresh) {
    target.innerHTML = '';
    while (fresh.childNodes.length) target.appendChild(fresh.firstChild);
  }

  function applyUpdates(root, updates, ctx) {
    if (!root || !updates) return;
    ctx = ctx || (root._tuiCtx || null);
    Object.keys(updates).forEach(function (id) {
      var target = findTarget(root, id);
      if (!target) return;
      var patch = updates[id] || {};
      var node = target._tuiNode || {};
      if (Object.prototype.hasOwnProperty.call(patch, 'hidden')) {
        target.hidden = !!patch.hidden;
        node.hidden = !!patch.hidden;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'text')) {
        var text = target.getAttribute('data-tui-text') !== null
          ? target
          : target.querySelector('[data-tui-text]');
        if (text) text.textContent = String(patch.text == null ? '' : patch.text);
        node.text = patch.text;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'label')) {
        var label = target.querySelector('[data-tui-label], .tui-btn-label, .tui-section-title');
        if (label) label.textContent = String(patch.label == null ? '' : patch.label);
        node.label = patch.label;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'title')) {
        var title = target.querySelector('.tui-section-title, .tui-chart-title');
        if (title) title.textContent = String(patch.title == null ? '' : patch.title);
        node.title = patch.title;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'value')) {
        var control = target.matches && target.matches('[data-tui-field]')
          ? target
          : target.querySelector('[data-tui-field]');
        if (control) {
          if (control.type === 'checkbox') control.checked = !!patch.value;
          else control.value = patch.value == null ? '' : String(patch.value);
        }
        var output = target.querySelector('.tui-slider-value');
        if (output) output.textContent = String(patch.value == null ? '' : patch.value);
        node.value = patch.value;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'options')) {
        var select = target.querySelector('select[data-tui-field]');
        rebuildSelect(select, patch.options, node.value);
        node.options = patch.options;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'disabled')) {
        target.querySelectorAll('button, input, select, textarea').forEach(function (c) {
          c.disabled = !!patch.disabled;
          if (c.tagName === 'BUTTON') c._tuiBaseDisabled = !!patch.disabled;
        });
        node.disabled = !!patch.disabled;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'loading')) {
        var btn = target.matches && target.matches('button') ? target : target.querySelector('button');
        if (btn) {
          btn.classList.toggle('is-loading', !!patch.loading);
          btn.disabled = !!patch.loading || !!patch.disabled;
        }
        node.loading = !!patch.loading;
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'data')) {
        if (node.type === 'chart') {
          node.data = patch.data;
          updateChart(target, node, ctx);
        }
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'items')) {
        if (node.type === 'rulelist') {
          node.items = Array.isArray(patch.items) ? patch.items : [];
          replaceNode(target, renderRulelist(node, ctx));
          target._tuiNode = node;
        }
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'columns')
        || Object.prototype.hasOwnProperty.call(patch, 'rows')) {
        if (node.type === 'table') {
          if (Object.prototype.hasOwnProperty.call(patch, 'columns')) node.columns = patch.columns;
          if (Object.prototype.hasOwnProperty.call(patch, 'rows')) node.rows = patch.rows;
          replaceNode(target, renderTable(node));
        }
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'tone')) {
        if (node.type === 'badge') {
          target.className = 'tui-badge tui-badge-' + String(patch.tone || 'neutral');
          node.tone = patch.tone;
        }
      }
      if (Object.prototype.hasOwnProperty.call(patch, 'color')) {
        target.style.color = applyColor(patch.color);
        node.color = patch.color;
      }
    });
  }

  function fieldShell(node, ctx) {
    var wrap = el('div', 'tui-field');
    if (node.label) {
      var label = el('label', 'tui-label', node.label);
      label.setAttribute('data-tui-label', '1');
      wrap.appendChild(label);
    }
    if (node.hint) {
      var hint = el('div', 'tui-support', node.hint);
      hint.setAttribute('data-tui-label', '1');
      wrap.appendChild(hint);
    }
    if (node.error) {
      var err = el('div', 'tui-field-error', node.error);
      err.setAttribute('role', 'alert');
      wrap.appendChild(err);
    }
    return wrap;
  }

  function controlChange(ctx, node, control, useInput) {
    if (!node.action) return;
    var eventName = useInput ? 'input' : 'change';
    control.addEventListener(eventName, function () {
      handleEvent(ctx, node.action, collectValues(ctx.root), control);
    });
  }

  function renderInput(node, ctx, isPath) {
    var wrap = fieldShell(node, ctx);
    var row = isPath ? el('div', 'tui-path-row') : wrap;
    var multiline = node.multiline;
    var control = el(multiline ? 'textarea' : 'input', 'tui-control');
    if (!multiline) control.type = node.kind_hint || 'text';
    control.value = node.value == null ? '' : String(node.value);
    if (node.placeholder) control.placeholder = node.placeholder;
    if (node.disabled) control.disabled = true;
    ['min', 'max', 'step'].forEach(function (name) {
      if (node[name] !== undefined) control[name] = node[name];
    });
    if (node.id) control.setAttribute('data-tui-field', node.id);
    controlChange(ctx, node, control, false);
    if (!isPath) {
      wrap.appendChild(control);
      return wrap;
    }
    row.appendChild(control);
    var pick = el('button', 'tui-btn tui-btn-secondary tui-btn-md');
    pick.type = 'button';
    var pickIcon = iconSvg('folder');
    if (pickIcon) pick.appendChild(pickIcon);
    pick.appendChild(el('span', '', '...'));
    var chooseLabel = ctx.options && typeof ctx.options.txt === 'function'
      ? ctx.options.txt('ui.choose_folder')
      : '';
    pick.title = chooseLabel || 'ui.choose_folder';
    pick.setAttribute('aria-label', pick.title);
    pick.addEventListener('click', function () {
      if (!ctx.options || typeof ctx.options.onPickFolder !== 'function') return;
      Promise.resolve(ctx.options.onPickFolder()).then(function (path) {
        if (!path) return;
        control.value = String(path);
        if (node.action) handleEvent(ctx, node.action, collectValues(ctx.root), pick);
      }).catch(function (err) {
        log(ctx, 'error', String((err && err.message) || err));
      });
    });
    row.appendChild(pick);
    wrap.appendChild(row);
    return wrap;
  }

  function renderCheck(node, ctx, isSwitch) {
    var label = el('label', 'tui-check');
    var input = el('input');
    input.type = 'checkbox';
    if (isSwitch) {
      input.setAttribute('role', 'switch');
      input.className = 'tui-switch';
    }
    input.checked = !!node.value;
    if (node.disabled) input.disabled = true;
    if (node.id) input.setAttribute('data-tui-field', node.id);
    controlChange(ctx, node, input, false);
    label.appendChild(input);
    var text = el('span', '', node.label || '');
    text.setAttribute('data-tui-label', '1');
    label.appendChild(text);
    return label;
  }

  function renderSelect(node, ctx) {
    var wrap = fieldShell(node, ctx);
    var select = el('select', 'tui-control');
    if (node.id) select.setAttribute('data-tui-field', node.id);
    if (node.disabled) select.disabled = true;
    rebuildSelect(select, node.options, node.value);
    controlChange(ctx, node, select, false);
    wrap.appendChild(select);
    return wrap;
  }

  function renderSlider(node, ctx) {
    var wrap = fieldShell(node, ctx);
    var row = el('div', 'tui-slider-row');
    var input = el('input');
    input.type = 'range';
    input.min = node.min;
    input.max = node.max;
    input.step = node.step;
    input.value = node.value;
    if (node.disabled) input.disabled = true;
    if (node.id) input.setAttribute('data-tui-field', node.id);
    var output = el('span', 'tui-slider-value', formatNumber(Number(node.value)));
    input.addEventListener('input', function () {
      output.textContent = formatNumber(Number(input.value));
      if (node.live && node.action) handleEvent(ctx, node.action, collectValues(ctx.root), input);
    });
    if (!node.live && node.action) controlChange(ctx, node, input, false);
    row.appendChild(input);
    row.appendChild(output);
    wrap.appendChild(row);
    return wrap;
  }

  function renderButton(node, ctx) {
    var btn = el('button', 'tui-btn tui-btn-' + (node.variant || 'secondary') + ' tui-btn-' + (node.size || 'md'));
    btn.type = 'button';
    if (node.disabled || node.loading) btn.disabled = true;
    btn._tuiBaseDisabled = !!(node.disabled || node.loading);
    if (node.loading) btn.classList.add('is-loading');
    if (node.icon) {
      var icon = iconSvg(node.icon);
      if (icon) btn.appendChild(icon);
    }
    btn.appendChild(el('span', 'tui-btn-label', node.label || ''));
    if (node.color) btn.style.color = applyColor(node.color);
    applyBox(btn, node);
    btn.addEventListener('click', function () {
      if (!node.action) return;
      handleEvent(ctx, node.action, collectValues(ctx.root), btn);
    });
    return btn;
  }

  function renderTable(node) {
    var wrap = el('div', 'tui-table-wrap');
    var table = el('table', 'tui-table');
    if (node.columns && node.columns.length) {
      var thead = el('thead');
      var tr = el('tr');
      node.columns.forEach(function (col) { tr.appendChild(el('th', '', col)); });
      thead.appendChild(tr);
      table.appendChild(thead);
    }
    var tbody = el('tbody');
    (node.rows || []).forEach(function (row) {
      var tr = el('tr');
      (row || []).forEach(function (cell) { tr.appendChild(el('td', '', cell)); });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    return wrap;
  }

  function renderChart(node, ctx) {
    var wrap = el('div', 'tui-chart');
    if (node.title) {
      var title = el('div', 'tui-chart-title', node.title);
      title.setAttribute('data-tui-label', '1');
      wrap.appendChild(title);
    }
    var body = el('div', 'tui-chart-body');
    body.setAttribute('data-tui-chart', '1');
    body.appendChild(chartSvg(node));
    bindChart(body, node, ctx);
    if (node.click) wrap.setAttribute('data-tui-clickable', '1');
    wrap.appendChild(body);
    return wrap;
  }

  function ruleField(cls, name, value, placeholder) {
    var input = el('input', cls);
    input.type = 'text';
    input.setAttribute('data-tui-rule', name);
    input.setAttribute('data-tui-field', '');
    input.value = value == null ? '' : String(value);
    if (placeholder) input.placeholder = placeholder;
    return input;
  }

  function renderRulelist(node, ctx) {
    var wrap = el('div', 'tui-rules');
    var head = el('div', 'tui-rules-head');
    if (node.title) {
      var title = el('div', 'tui-rules-title', node.title);
      title.setAttribute('data-tui-label', '1');
      head.appendChild(title);
    }
    var extLabel = ctx && ctx.options && typeof ctx.options.txt === 'function'
      ? ctx.options.txt('ui.rule_ext') : 'ui.rule_ext';
    var folderLabel = ctx && ctx.options && typeof ctx.options.txt === 'function'
      ? ctx.options.txt('ui.rule_folder') : 'ui.rule_folder';
    var addLabel = ctx && ctx.options && typeof ctx.options.txt === 'function'
      ? ctx.options.txt('ui.rule_add') : 'ui.rule_add';
    var removeLabel = ctx && ctx.options && typeof ctx.options.txt === 'function'
      ? ctx.options.txt('ui.rule_remove') : 'ui.rule_remove';
    var headLabels = el('div', 'tui-rules-labels');
    var l1 = el('span', 'tui-label', extLabel);
    var l2 = el('span', 'tui-label', folderLabel);
    headLabels.appendChild(l1);
    headLabels.appendChild(l2);
    wrap.appendChild(head);
    wrap.appendChild(headLabels);
    var rows = el('div', 'tui-rules-rows');
    rows.setAttribute('data-tui-rules', '1');
    var items = Array.isArray(node.items) ? node.items : [];
    items.forEach(function (item, index) {
      rows.appendChild(ruleRow(item, index, node, ctx, removeLabel));
    });
    if (!items.length) {
      var empty = el('div', 'tui-rules-empty', ctx && ctx.options && typeof ctx.options.txt === 'function'
        ? ctx.options.txt('ui.rule_empty') : '');
      empty.setAttribute('data-tui-rules-empty', '1');
      rows.appendChild(empty);
    }
    wrap.appendChild(rows);
    if (node.action) {
      var addBtn = el('button', 'tui-btn tui-btn-secondary tui-btn-md tui-rules-add');
      addBtn.type = 'button';
      addBtn.textContent = addLabel;
      addBtn.setAttribute('data-tui-rule-add', '1');
      addBtn.addEventListener('click', function () {
        var values = collectValues(ctx.root);
        values.rule_ext = '';
        values.rule_folder = '';
        if (node.id) values.rule_id = node.id;
        handleEvent(ctx, node.action, values, addBtn);
      });
      wrap.appendChild(addBtn);
    }
    return wrap;
  }

  function ruleRow(item, index, node, ctx, removeLabel) {
    var row = el('div', 'tui-rule-row');
    row.setAttribute('data-tui-rule', String(index));
    row.appendChild(ruleField('tui-control tui-rule-ext', 'ext',
      item && item.ext !== undefined ? item.ext : '',
      ctx && ctx.options && typeof ctx.options.txt === 'function' ? ctx.options.txt('ui.rule_ext') : ''));
    row.appendChild(ruleField('tui-control tui-rule-folder', 'folder',
      item && item.folder !== undefined ? item.folder : '',
      ctx && ctx.options && typeof ctx.options.txt === 'function' ? ctx.options.txt('ui.rule_folder') : ''));
    if (node.action) {
      var remove = el('button', 'tui-btn tui-btn-ghost tui-btn-sm tui-rule-remove');
      remove.type = 'button';
      remove.textContent = removeLabel || '−';
      var icon = iconSvg('delete');
      if (icon) remove.insertBefore(icon, remove.firstChild || null);
      remove.setAttribute('data-tui-rule-remove', '1');
      remove.addEventListener('click', function () {
        var values = collectValues(ctx.root);
        values.rule_ext = item && item.ext ? item.ext : '';
        values.rule_folder = item && item.folder ? item.folder : '';
        values.rule_index = String(index);
        if (node.id) values.rule_id = node.id;
        handleEvent(ctx, node.action, values, remove);
      });
      row.appendChild(remove);
    }
    return row;
  }

  function renderNode(node, ctx) {
    if (!node || typeof node !== 'object') return el('div');
    var out;
    if (node.type === 'grid' || node.type === 'row' || node.type === 'col' || node.type === 'section') {
      if (node.type === 'grid') {
        out = el('div', 'tui-grid');
      } else if (node.type === 'row') {
        out = el('div', 'tui-row');
      } else if (node.type === 'section') {
        out = el('div', 'tui-section');
        if (node.title) {
          var secTitle = el('div', 'tui-section-title', node.title);
          secTitle.setAttribute('data-tui-label', '1');
          out.appendChild(secTitle);
        }
      } else {
        out = el('div', 'tui-col');
      }
      (node.children || []).forEach(function (child) {
        out.appendChild(renderNode(child, ctx));
      });
    } else if (node.type === 'heading') {
      out = el('h' + Math.min(4, (node.level || 2) + 1), 'tui-heading tui-heading-' + (node.level || 2) + ' tui-size-' + (node.size || 'md'), node.text);
      out.setAttribute('data-tui-text', '1');
    } else if (node.type === 'text') {
      out = el('p', 'tui-text tui-size-' + (node.size || 'md'), node.text);
      out.setAttribute('data-tui-text', '1');
    } else if (node.type === 'label') {
      out = el('span', 'tui-label', node.text);
      out.setAttribute('data-tui-text', '1');
    } else if (node.type === 'code') {
      out = el('pre', 'tui-code', node.text);
      out.setAttribute('data-tui-text', '1');
    } else if (node.type === 'badge') {
      out = el('span', 'tui-badge tui-badge-' + (node.tone || 'neutral'), node.text);
      out.setAttribute('data-tui-text', '1');
    } else if (node.type === 'divider') {
      out = el('hr', 'tui-divider');
    } else if (node.type === 'button') {
      out = renderButton(node, ctx);
    } else if (node.type === 'input') {
      out = renderInput(node, ctx, false);
    } else if (node.type === 'path') {
      out = renderInput(node, ctx, true);
    } else if (node.type === 'switch' || node.type === 'checkbox') {
      out = renderCheck(node, ctx, node.type === 'switch');
    } else if (node.type === 'select') {
      out = renderSelect(node, ctx);
    } else if (node.type === 'slider') {
      out = renderSlider(node, ctx);
    } else if (node.type === 'table') {
      out = renderTable(node);
    } else if (node.type === 'chart') {
      out = renderChart(node, ctx);
    } else if (node.type === 'rulelist') {
      out = renderRulelist(node, ctx);
    } else {
      out = el('div', 'tui-empty');
    }
    out._tuiNode = node;
    if (node.id) out.setAttribute('data-tui-id', node.id);
    if (node.hidden) out.hidden = true;
    applyPlacement(out, node);
    if (node.color && node.type !== 'button' && node.type !== 'badge') out.style.color = applyColor(node.color);
    if (node.type !== 'section' && node.type !== 'grid' && node.type !== 'row' && node.type !== 'col'
      && node.type !== 'input' && node.type !== 'path' && node.type !== 'switch' && node.type !== 'checkbox'
      && node.type !== 'select' && node.type !== 'slider' && node.type !== 'table' && node.type !== 'chart') {
      applyBox(out, node);
    }
    return out;
  }

  function render(container, tree, options) {
    if (!container) return null;
    container.innerHTML = '';
    var ctx = { root: null, options: options || {} };
    var root = el('div', 'tui-root');
    root.setAttribute('data-tui-root', '1');
    root._tuiCtx = ctx;
    ctx.root = root;
    if (tree) root.appendChild(renderNode(tree, ctx));
    container.appendChild(root);
    return root;
  }

  function update(container, tree) {
    var root = container && container.querySelector('[data-tui-root]');
    if (!root || !root._tuiCtx) return null;
    root.innerHTML = '';
    if (tree) root.appendChild(renderNode(tree, root._tuiCtx));
    return root;
  }

  window.ScriniumToolUI = {
    render: render,
    update: update,
    applyUpdates: applyUpdates,
    chartSvg: chartSvg
  };
})();