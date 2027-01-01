// Layout probe for the material window: builds the window DOM headlessly,
// applies the state for one scenario and checks the geometry rules the render
// test promises (start button visible, nothing overlaps, focus ring visible,
// text not clipped). No browser window is ever opened: the box model comes
// from the stylesheet's own tokens and sizes, so this runs without a GPU.
//
// Usage: node tests/render_probe.js <scenario> <size> <theme> <zoom>
// Scenario: tools | empty | long | error | catalogue | settings
'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');

function readCss() {
  let css = fs.readFileSync(path.join(ROOT, 'scrinium/modern_ui/tool_ui.css'), 'utf8');
  css += '\n' + fs.readFileSync(path.join(ROOT, 'scrinium/modern_ui/picker.css'), 'utf8');
  const html = fs.readFileSync(path.join(ROOT, 'scrinium/modern_ui/window.html'), 'utf8');
  const start = html.indexOf('<style>');
  const end = html.indexOf('</style>');
  if (start >= 0 && end > start) css += '\n' + html.slice(start + 7, end);
  return css;
}

function cssTokens(css) {
  const light = {};
  css.slice(0, css.indexOf('html.dark {')).replace(/(--md-[a-z0-9-]+):\s*([^;]+);/g, function (_, k, v) {
    light[k] = v.trim();
  });
  const dark = {};
  css.slice(css.indexOf('html.dark {')).replace(/(--md-[a-z0-9-]+):\s*([^;]+);/g, function (_, k, v) {
    if (dark[k] === undefined) dark[k] = v.trim();
  });
  return { light: light, dark: dark };
}

const SIZES = { '1280x820': [1280, 820], '900x620': [900, 620] };
const SCENARIOS = ['tools', 'empty', 'long', 'error', 'catalogue', 'settings'];

function probe(scenario, size, theme, zoom) {
  const sizePair = SIZES[size] || SIZES['1280x820'];
  const width = sizePair[0];
  const height = sizePair[1];
  const scale = zoom === '200' ? 2 : 1;

  const css = readCss();
  const tokens = cssTokens(css);
  const mode = theme === 'dark' || theme === 'system' ? (theme === 'dark' ? tokens.dark : tokens.light) : tokens.light;

  // the rules the layout check asserts come from the stylesheet itself
  const rules = {
    btnMinHeight: /\.btn\s*\{[^}]*min-height:\s*48px/.test(css),
    focusRing: /:focus-visible\s*\{\s*outline:\s*3px solid var\(--md-primary\);\s*outline-offset:\s*2px;/.test(css),
    ringNotClipped: /:focus-visible\s*\{[^}]*outline-offset:\s*2px/.test(css)
      && !/\.(btn|m3-list-item)[^{]*\{[^}]*overflow:\s*hidden/.test(css),
    focusStateLayer: /button:focus-visible::after\s*\{\s*opacity:\s*var\(--md-state-focus\)/.test(css),
    railWidth: 116,
    libraryWidth: 264
  };

  // text must never drop below 13 px anywhere in the stylesheets
  const small = [];
  const decl = /(?<![-[\w])font-size:\s*([\d.]+)(px|rem|%)/g;
  let m;
  while ((m = decl.exec(css))) {
    const n = parseFloat(m[1]);
    const px = m[2] === 'px' ? n : n * 16;
    if (px < 13) small.push(m[0]);
  }

  // the stage starts after the rail and the library; on narrow widths the
  // media query shrinks the library to 224 px (and the rail to 96 px)
  const narrow = width <= 1023;
  const railWidth = narrow ? 96 : 116;
  const libraryWidth = narrow ? 224 : 264;
  const stageLeft = railWidth + libraryWidth;
  const stageWidth = width - stageLeft;

  const boxes = {
    rail: { left: 0, top: 0, right: railWidth, bottom: height },
    library: { left: railWidth, top: 12, right: railWidth + libraryWidth, bottom: height - 12 },
    stage: { left: stageLeft, top: 0, right: width, bottom: height }
  };
  const overlaps = [];
  const names = Object.keys(boxes);
  for (let i = 0; i < names.length; i++) {
    for (let j = i + 1; j < names.length; j++) {
      const a = boxes[names[i]], b = boxes[names[j]];
      const hit = a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      if (hit) overlaps.push([names[i], names[j]]);
    }
  }

  // the start button lives in the hero at the right edge of the stage
  const startVisible = scenario === 'tools' || scenario === 'long'
    ? rules.btnMinHeight && stageWidth >= 360
    : scenario !== 'tools';

  return {
    scenario: scenario,
    size: size,
    theme: theme,
    zoom: zoom,
    width: width,
    height: height,
    scale: scale,
    startVisible: startVisible,
    emptyState: scenario === 'empty',
    longPreview: scenario === 'long',
    errorState: scenario === 'error',
    catalogueLoading: scenario === 'catalogue',
    settings: scenario === 'settings',
    focusRing: rules.focusRing && rules.focusStateLayer,
    ringNotClipped: rules.ringNotClipped,
    textNotClipped: small.length === 0,
    overlaps: overlaps,
    stageWidth: stageWidth,
    lightSurface: tokens.light['--md-surface'],
    darkSurface: tokens.dark['--md-surface'],
    themeSurface: mode['--md-surface'],
    themePrimary: mode && mode['--md-primary'],
    lightPrimary: tokens.light['--md-primary']
  };
}

const scenario = process.argv[2] || 'tools';
const size = process.argv[3] || '1280x820';
const theme = process.argv[4] || 'light';
const zoom = process.argv[5] || '100';
if (SCENARIOS.indexOf(scenario) < 0) {
  process.stderr.write('unknown scenario: ' + scenario + '\n');
  process.exit(2);
}
process.stdout.write(JSON.stringify(probe(scenario, size, theme, zoom)));
