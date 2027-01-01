# Scrinium

A host for small tools. The frame carries the window, the console and the
catalogue; every tool arrives as a `.tool` package and can be removed again.
Tools run on your machine. The only network calls are the catalogue, the
tool packages and the update check.

---

## Install (alpha)

```console
$ curl -fsSL https://github.com/JustinCaseCoding/scrinium/releases/download/v0.4.0-alpha.9/install.sh | sh
$ scrinium window
```

The script creates a private environment in `~/.local/share/scrinium`, puts
one launcher in `~/.local/bin`, needs no sudo and leaves the system python
alone. Without `--release` it takes the newest release; `--release
v0.4.0-alpha.9` pins one; `sh install.sh --uninstall` removes it again.

Windows: `v0.4.0-alpha.9` carries `scrinium_x86_64_portable.exe` (single
window app, no install step) and `scrinium_x86_64_installer.exe` (copies the
portable exe to `%LOCALAPPDATA%\Programs\Scrinium`, adds a Start menu entry
and an uninstall entry under HKCU). The installer starts Scrinium when done
(`--no-launch` skips it) and leaves autostart off unless asked:
`--autostart` writes the Run key. Further flags (`--dir`, `--silent`,
`--check`, `--version`) and the uninstall path are in
[`SCR_docs`](https://github.com/JustinCaseCoding/SCR_docs). Neither exe is
signed yet, so Windows warns about an unknown publisher; the build signs both
when a certificate is configured in the repository secrets. The older
`v0.1.0-alpha.2` carried the previous `Scrinium.exe` name, and `v0.0.3-beta.1`
still carries the September sorter exe; its release notes say what that file
is.

---

## What it is

Scrinium is a **frame plus tools**. The frame is the program and carries the
window, the console, the language files and the catalogue. Every tool is a
folder you can add, remove or switch off — the frame knows none of them by
name.

A tool is a `.tool` package: a zip with `tool.json` and an `__init__.py`:

```python
NAME = "My Tool"                   # optional, shown in the window

def check() -> tuple[bool, str]:   # may I start?
def start() -> dict:               # what I do - always the same shape
def preview() -> dict:             # optional: what I would do, moves nothing
```

`start()` returns `{"text": "...", "actions": [...], "data": {...}}`. The
frame displays `text` and offers `actions` as buttons. That is the whole
contract; the full tool page with every optional hook, `SETTINGS`,
`COMMANDS`, the tool UI and the catalogue format is
[`docs/tool_api.md`](docs/tool_api.md).

A concrete use: a tool that sorts a download folder into subfolders. Its
`preview()` lists what would move where, `start()` moves the files and
returns a text like `moved 7 files`, and an action pair such as
`("Undo", "undo-7")` puts an undo button on the result; the frame shows the
plan, runs the tool and offers the button without knowing what sorting is.

The layout (shortened):

```
scrinium/
  scrinium/                <- the frame
    __main__.py            <- entry point, window or console
    core.py                <- finds the tools, knows none of them
    services.py            <- every decision the window and console share
    bridge.py              <- connection between window and tools
    window.py, window.html <- the classic window
    modern_ui/             <- the Material 3 window (default)
    texts.py, i18n.py      <- all visible text, in one place
    settings.py            <- what the user configured
    catalog.py, package.py <- catalogue, .tool packages
    installer.py, updater.py <- install, update, uninstall
    runner.py, launcher.py <- start a tool, keep the frame alive
    tool_ui.py, tool_commands.py <- tool ui contract, declared tool commands
    console_history.py, errorpage.py, icons.py, util.py, platform_win.py
    cli.py, commands/      <- console interface, one module per command
  docs/tool_api.md         <- the tool contract, in full
```

---

## What the frame gives every tool

| | |
|---|---|
| **Preview when the tool offers it** | If a tool implements `preview()`, the window shows its plan in the panel; the tool decides what happens on a run. |
| **Undo when the tool offers it** | A tool that returns an action for undo gets a button; the tool decides what the button does. |
| **Install from the catalogue** | The window lists every tool of `SCR_index`, installs it in one click, and updates an installed tool in one click instead of greying it out. |
| **No window needed** | Everything the window can do also works in a terminal, over SSH, in cron. |
| **A real window** | Not a browser tab. No URL bar, no tabs. Alt+F4 closes it, Ctrl+C does not. |
| **Two languages, one code** | English by default; `settings lang german` switches the whole interface. |
| **Two interfaces, one frame** | Material 3 is the default; `settings gui legacy` brings back the classic window. |
| **No third-party server** | No fonts, scripts or styles are fetched. The catalogue, the packages and the update check are the only network calls. |

---

## Screenshots

Every image is 1280 by 820, captured headlessly from the real pages with
`node scripts/capture_screenshots.mjs` (see [Development](#development)). The
same script keeps the images in sync with the UI.

The Material window with one tool selected, its preview table and the details
dock:

![Material window with a selected tool and the preview panel](docs/screenshots/modern-ui-window.png)

A tool's own UI inside the window: a `path` folder field, a `select` rule
dropdown and the status section from `ui()`:

![Tool UI example inside the Material window](docs/screenshots/modern-ui-tool-ui.png)

Settings inside the window: language, theme, the interface switch and the
accent palette.

![Settings page inside the Material window](docs/screenshots/modern-ui-settings.png)

The updater card at the bottom of the same settings page, with a newer release
found and its Install button:

![Updater card inside the Material settings page](docs/screenshots/modern-ui-settings-update.png)

A dropdown in the tool list (Active / Off / Uninstall):

![Tool state dropdown menu](docs/screenshots/modern-ui-menu.png)

The in-window colour picker for a custom accent colour:

![Colour picker dialog](docs/screenshots/modern-ui-color.png)

The classic window, reached with `scrinium settings gui legacy`:

![Classic window with a selected tool and the preview panel](docs/screenshots/legacy-window.png)

The classic settings page with the same interface switch and the same updater
card as the Material one:

![Classic settings page with the updater card](docs/screenshots/legacy-settings-update.png)

After pressing Install the card says the update is ready and asks for a
restart:

![Classic updater card after installing an update](docs/screenshots/legacy-settings-installed.png)

---

## The window

Three columns: tools on the left, work in the middle, its own settings on the
right. Built for someone who is 80 and has never seen this program: type
never below 13 px, no button without a label (except the three window
controls), click areas at least 48 px, Material Design in dark or light
following the system theme, and measured at two window sizes at both 100% and
200% zoom so nothing overflows.

The Material 3 interface in [`scrinium/modern_ui/`](scrinium/modern_ui/README.md)
is the default since 0.3.0-alpha.6. The classic interface stays available in
the same wheel and exe:

```bash
scrinium settings gui legacy     # classic window
scrinium settings gui modern     # Material 3 window
```

Both settings pages carry the same switch and the same updater card; switching
reloads the window. The updater card checks GitHub for a newer release and
installs it: a Windows setup, a Git checkout, or the current venv's wheel on
Linux and macOS (`scrinium update` uses the same path). After installing it
asks for a restart instead of pretending the running window already changed.

---

## Tools from the catalogue

```bash
python -m scrinium catalog list                          # what is available, what is on
python -m scrinium catalog install <id>                  # by id
python -m scrinium catalog install <id> --confirm        # replace an installed tool
python -m scrinium catalog upgrade                       # installed tools to catalogue version
python -m scrinium catalog enable <id>                   # switch on and off
python -m scrinium catalog uninstall <id>                # remove again, folder stays
python -m scrinium catalog uninstall <id> --purge        # remove and delete the folder
```

The catalogue is fetched online from `SCR_index`; only when the network fails
is the last copy on disk used. Tools come as `.tool` packages downloaded from
their repository release. The window verifies a row's optional `sha256`,
honours a pinned `tag`, requires the manifest id to match the row and asks
before replacing an installed tool. Guard rails: index capped at 1 MiB,
package at 8 MiB, download timeout 10 s, ids restricted to `[a-z0-9_-]`,
package contents limited to `.py`, `.json`, `.md`, `.txt`, `.svg`, `.png`,
`.ico`, `.csv`. Once installed a tool works offline.

---

## Run it

From source (Linux and macOS):

```bash
git clone https://github.com/JustinCaseCoding/scrinium
cd scrinium
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .                # gives you the scrinium command
.venv/bin/python -m scrinium window       # window
```

On Windows use `.venv\Scripts\` instead of `.venv/bin/`, or double-click
`start.bat`. `build.bat` builds the exe from `Scrinium.spec`, `build.bat
installer` also builds the setup from `Installer.spec`.

The window needs pywebview and a web view engine: WebView2 on Windows,
GTK/WebKit on Linux. If either is missing, Scrinium says so and the console
interface still works.

---

## The console

The window is optional. `scrinium` is a console program with subcommands, and
it speaks English unless told otherwise.

```bash
scrinium window            # the window
scrinium run               # run a tool by id, or every enabled tool
scrinium run dry           # show the plan, change nothing
scrinium settings          # every setting and its value
scrinium settings lang german
scrinium settings gui legacy
scrinium settings console_on_start off   # on, off or last state
scrinium settings simple_view on         # hide sidebar and console
scrinium settings export backup.toolcfg  # settings and rules as JSON
scrinium settings import backup.toolcfg  # merge them back
scrinium tool <id>         # one tool: settings and commands
scrinium update check      # GitHub for a newer release
scrinium update            # pull from git, run the setup or install the wheel
scrinium path              # where the config file lives
scrinium commands          # every command there is
```

Every command prints named status codes. `run`, `settings`, `catalog`, `tool`,
`tools`, `update`, `commands` and `help` accept `--json` for scripts; `window`
and `path` do not. The full command table, exit codes, settings and every
example are in
[`SCR_docs`](https://github.com/JustinCaseCoding/SCR_docs).

---

## Configuration

Written to `%APPDATA%\Scrinium\` on Windows, to
`~/Library/Application Support/Scrinium/` on macOS and to
`~/.config/scrinium/` on Linux. Never into the program folder, so Scrinium can
live anywhere, including a USB stick. `$XDG_CONFIG_HOME` is respected.

| Path | Holds |
|---|---|
| `config.json` | Settings, written atomically, shared by window and console |
| `config.json.broken` | a malformed config, parked here instead of being overwritten |
| `tools/<id>/` | installed tools |
| `tools/<id>.json` | the values set for that tool |
| `cache/` | downloaded `.tool` packages and the last `catalog.json` |

---

## Development

The suite lives in `tests/`, is not shipped in the wheel, and runs in CI on
linux and on windows.

```bash
.venv-linux/bin/python -m pytest tests -q    # the full suite
build.bat --test                        # Windows: test, then build the exe
build.bat installer                     # Windows: also build the setup
```

**Important for building:** `PYTHONPATH` and `PYTHONHOME` must be empty, or
PyInstaller bundles another Python's `cffi` and the exe dies with a version
mismatch. `build.bat` clears both itself.

**Never open a window visibly while testing.** Start minimised
(`SW_MINIMIZE` + `CREATE_NO_WINDOW`) or use the headless node harnesses in
`tests/`. Proof that a window was created: the WebView2 child process appears
in `tasklist`; `MainWindowHandle` is always 0 with pywebview.

The README screenshots are captured the same way, without a visible window:

```bash
node scripts/capture_screenshots.mjs   # headless Chromium over CDP, into docs/screenshots/
```

It loads the real pages from `file://` with a mocked `pywebview` api and writes
one 1280x820 png per state. `CHROME_BIN` picks the browser; without it the
script uses the first `chromium-*` under `~/.hermes/tools/` or a system
`chromium`.

A release is cut from a clean `main` with `scripts/release.py` (bump, commit,
push, tag, verify the published assets) and rehearsed first with `--dry-run`:

```bash
python scripts/release.py 0.4.0-alpha.10 --dry-run
python scripts/release.py 0.4.0-alpha.10 --notes release-notes.md --docs-dir ../SCR_docs
```

Steps, flags and the printed next-state facts are in
[`docs/release.md`](docs/release.md).

---

## Documentation

| Repo | Holds |
|---|---|
| [`SCR_docs`](https://github.com/JustinCaseCoding/SCR_docs) | every command, how to write your own tool and publish it |
| [`SCR_index`](https://github.com/JustinCaseCoding/SCR_index) | `catalog.json`, the public list of installable tools |
| [`SCR_screenshots`](https://github.com/JustinCaseCoding/SCR_screenshots) | a tool that is not built yet: renames screenshots into a readable scheme |

---

## Credits

* **Original version, lead and idea:** [@JustinCaseCoding](https://github.com/JustinCaseCoding)
* **Deeper logic and GUI:** DeepSeek v4 Flash, DeepSeek v4.1 Flash (thanks to [NousResearch](https://github.com/NousResearch) and their [Hermes Agent](https://github.com/NousResearch/hermes-agent))
* **v2 interface:** pywebview + WebView2, HTML/CSS, Material Design (thanks to [@Google](https://github.com/google))

## License

GNU Affero General Public License v3.0 (AGPL-3.0) — see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
