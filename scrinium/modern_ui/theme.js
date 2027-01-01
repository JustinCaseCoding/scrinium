/* applies theme and accent from the python settings; nothing is stored in the browser */
(function () {
  'use strict';

  var root = document.documentElement;
  var query = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var mode = 'system';
  var accent = '';
  var ROLES = ['primary', 'on-primary', 'primary-container', 'on-primary-container',
    'secondary', 'on-secondary', 'secondary-container', 'on-secondary-container',
    'tertiary', 'on-tertiary', 'tertiary-container', 'on-tertiary-container'];

  function toHsl(hex) {
    var c = [1, 3, 5].map(function (i) { return parseInt(hex.substr(i, 2), 16) / 255; });
    var max = Math.max.apply(null, c), min = Math.min.apply(null, c), d = max - min;
    var h = 0, l = (max + min) / 2;
    if (d) {
      if (max === c[0]) h = ((c[1] - c[2]) / d + 6) % 6;
      else if (max === c[1]) h = (c[2] - c[0]) / d + 2;
      else h = (c[0] - c[1]) / d + 4;
    }
    return { h: h * 60, s: d ? d / (1 - Math.abs(2 * l - 1)) : 0 };
  }

  function rgb(h, s, l) {
    h = (h + 360) % 360;
    var a = s * Math.min(l, 1 - l);
    return [0, 8, 4].map(function (n) {
      var k = (n + h / 30) % 12;
      return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))));
    });
  }

  function luminance(c) {
    var v = c.map(function (x) {
      x /= 255;
      return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
  }

  /* color with a fixed relative luminance, so contrast does not depend on the hue */
  function tone(h, s, y) {
    var lo = 0, hi = 1;
    for (var i = 0; i < 20; i++) {
      var mid = (lo + hi) / 2;
      if (luminance(rgb(h, s, mid)) < y) lo = mid; else hi = mid;
    }
    return 'rgb(' + rgb(h, s, lo).join(',') + ')';
  }

  function derive(hex, dark) {
    var base = toHsl(hex), h = base.h, s = Math.min(base.s, 0.7);
    var family = [['primary', h, s], ['secondary', h, s * 0.3], ['tertiary', h + 60, s * 0.6]];
    var out = {};
    family.forEach(function (f) {
      out[f[0]] = tone(f[1], f[2], dark ? 0.52 : 0.11);
      out['on-' + f[0]] = dark ? tone(f[1], f[2], 0.02) : '#ffffff';
      out[f[0] + '-container'] = tone(f[1], f[2], dark ? 0.07 : 0.77);
      out['on-' + f[0] + '-container'] = tone(f[1], f[2], dark ? 0.77 : 0.015);
    });
    return out;
  }

  function paint() {
    var dark = mode === 'dark' || (mode === 'system' && !!query && query.matches);
    root.classList.toggle('dark', dark);
    var colors = /^#[0-9a-f]{6}$/.test(accent) ? derive(accent, dark) : {};
    ROLES.forEach(function (role) {
      if (colors[role]) root.style.setProperty('--md-' + role, colors[role]);
      else root.style.removeProperty('--md-' + role);
    });
  }

  if (query) {
    if (query.addEventListener) query.addEventListener('change', function () { paint(); });
    else if (query.addListener) query.addListener(function () { paint(); });
  }

  window.ScriniumTheme = {
    apply: function (nextMode, nextAccent) {
      mode = nextMode || 'system';
      accent = nextAccent || '';
      paint();
    }
  };
})();
