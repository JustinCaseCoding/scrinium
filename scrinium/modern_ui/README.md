# Modern UI draft

Alternative Material 3 interface for Scrinium, kept as a self-contained snapshot.
It is **not active**: the application still loads the UI files from the parent
`scrinium/` folder.

Files:

- `window.html` — main window draft
- `theme.js` — theme and accent handling (settings are a view inside `window.html`)
- `scrinium.png` — copy of the original icon for the rail
- `tool_ui.css` — shared Material tokens and component styles
- `picker.css` — package picker sheet styles
- `picker.js` / `tool_ui.js` — unchanged runtime assets copied for a complete snapshot

The active UI files in `scrinium/` are the current shipped interface.
The nine visual review points (#91–#99) and the follow-up visual reviews (clean
rail labels, softer button motion, refined dropdown menus, 12 accent presets,
and an in-window Material 3 colour picker instead of the native colour dialog)
are implemented in this draft and await review before the draft is activated.

Preview from the repository root:

    python -c "import os, scrinium.window as w; w._html_path = lambda: os.path.abspath('scrinium/modern_ui/window.html'); w.start()"
