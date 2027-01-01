# Material 3 interface

The Material 3 window of Scrinium. It is the default interface since
0.3.0-alpha.6; the classic interface lives in the parent `scrinium/` folder and
stays selectable.

Switch from the console:

    scrinium settings gui modern
    scrinium settings gui legacy

Both settings views also carry the switch and the updater card. The files listed
below are bundled in the wheel and the Windows exe.

## Material Web decision

`@material/web` (Material Web Components, Lit, Apache-2.0) is evaluated and
**not** vendored: the library is in maintenance mode, a Lit bundle plus the
components would add several hundred KB to every wheel and exe, and the host
must work offline in pywebview on WebKitGTK and WebView2. Instead the Material 3
rules are copied into the hand-written CSS as tokens in `tool_ui.css`:

- colour roles (`--md-primary`, `--md-surface-container-*`, `--md-on-*`,
  `--md-outline*`, `--md-error*`) in light and dark sets, plus the accent
  derivation in `theme.js` and the teal fallback palette
- the type scale (`text-display-*` through `text-label-*`) on the system font
  stack, never below 13 px, with no Google Fonts or bundled Roboto
- the shape scale (`--md-shape-xs` to `--md-shape-full`) and the elevation
  shadows (`--md-elevation-0` to `--md-elevation-5`, dark mode carries a hairline)
- state layers (`--md-state-*`), the ripple, and one 3 px focus ring
- motion durations and easings (`--md-motion-duration-*`, `--md-easing-*`)
  with `prefers-reduced-motion` rules
- the local SVG icon set in `icons.js` (24 px grid, 20/24 px, `aria-hidden`)

Files:

- `window.html` — main window and inline settings view; scripts come only from files (strict CSP, no inline code; `'unsafe-eval'` is granted for pywebview's `new Function` API and its `evaluate_js` replies, without it every label stays blank in WebKitGTK)
- `window.js` — behaviour of the main window, loaded by `window.html`
- `icons.js` — one local Material-style SVG icon set on a 24 px grid
- `win32.js` — adds the `win32` class on Windows so the corner keeps its colour
- `theme.js` — theme and accent handling (derives the accent colour roles)
- `scrinium.png` — copy of the original icon for the rail
- `tool_ui.css` — shared Material 3 tokens and component styles (also used by the classic page)
- `picker.css` — package picker sheet styles
- `picker.js` / `tool_ui.js` — runtime assets copied for a complete snapshot

Preview from the repository root:

    python -c "import os, scrinium.window as w; w._html_path = lambda: os.path.abspath('scrinium/modern_ui/window.html'); w.start()"