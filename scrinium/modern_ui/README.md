# Material 3 interface

The Material 3 window of Scrinium. It is the default interface since
0.3.0-alpha.6; the classic interface lives in the parent `scrinium/` folder and
stays selectable.

Switch from the console:

    scrinium settings gui modern
    scrinium settings gui legacy

Both settings views also carry the switch and the updater card. The files listed
below are bundled in the wheel and the Windows exe.

Files:

- `window.html` — main window and inline settings view; scripts come only from files (strict CSP, no inline code)
- `window.js` — behaviour of the main window, loaded by `window.html`
- `win32.js` — adds the `win32` class on Windows so the corner keeps its colour
- `theme.js` — theme and accent handling
- `scrinium.png` — copy of the original icon for the rail
- `tool_ui.css` — shared Material tokens and component styles
- `picker.css` — package picker sheet styles
- `picker.js` / `tool_ui.js` — runtime assets copied for a complete snapshot

Preview from the repository root:

    python -c "import os, scrinium.window as w; w._html_path = lambda: os.path.abspath('scrinium/modern_ui/window.html'); w.start()"