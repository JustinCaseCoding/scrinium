# Scrinium

A framework for small tools: run them from a real window or from a terminal,
and see what they would do before anything starts.

> Tools run on the machine you are on. Only the catalogue and the tool packages
> are fetched; nothing you process is ever uploaded.

---

## Install (alpha)

```console
$ curl -fsSL https://github.com/JustinCaseCoding/scrinium/releases/download/v0.3.1-alpha.7/install.sh | sh
$ scrinium help
```

A private environment in `~/.local/share/scrinium`, one launcher in
`~/.local/bin`, no sudo, no system python touched. The script takes the newest
release on its own; `--release v0.3.1-alpha.7` pins one. `sh install.sh --uninstall`
takes it back off.

Windows: `v0.3.1-alpha.7` carries `scrinium_x86_64_portable.exe` (single window
app) and `scrinium_x86_64_installer.exe` (carries the portable exe and copies it
to `%LOCALAPPDATA%\Programs\Scrinium`). Both are built on `windows-latest` by
the `ci` workflow and carry a version resource. The setup prints a summary when
done, adds a Start menu entry and an uninstall entry under HKCU, and does not
start Scrinium at logon unless asked: `scrinium_x86_64_installer.exe --autostart`
writes the Run key (off by default; it can also be switched in the tray menu).
Other flags: `--dir` picks the install folder, `--no-launch` skips the start,
`--silent` prints nothing, `--check` only looks for a newer release, `--version`
prints the installer version. `scrinium_x86_64_portable.exe --uninstall` removes
the entries again and deletes the folder after the exe has exited. Neither exe
is signed yet, so Windows warns about an unknown publisher; the build signs both
when a certificate is configured in the repository secrets. The older
`v0.1.0-alpha.2` carried the previous `Scrinium.exe` name, and `v0.0.3-beta.1`
still carries the September sorter exe; its release notes say what that file is.

---

## Documentation

| Repo | Holds |
|---|---|
| [`SCR_docs`](https://github.com/JustinCaseCoding/SCR_docs) | every command, and how to write your own tool and publish it |
| [`SCR_index`](https://github.com/JustinCaseCoding/SCR_index) | `catalog.json`, the public list of installable tools |
| [`SCR_screenshots`](https://github.com/JustinCaseCoding/SCR_screenshots) | a tool that is not built yet: renames screenshots into a readable scheme |

---

## What it is

Scrinium is a **frame plus tools**. The frame is the program and carries the
window, the console, the language files and the catalogue. Every tool is a
folder you can add, remove or switch off — the frame knows none of them by
name.

```
scrinium/
  scrinium/                <- the frame
    __main__.py            <- entry point, window or console
    core.py                <- finds the tools, knows none of them
    bridge.py              <- connection between window and tools
    window.py, window.html <- the real window and its interface
    settings.html          <- its settings page
    texts.py, i18n.py      <- all visible text, in one place
    language/en.py, de.py  <- one table per language
    settings.py            <- what the user configured
    catalog.py             <- reads the public tool catalogue
    package.py             <- installs and verifies .tool packages
    installer.py           <- install, update, uninstall
    updater.py             <- version check against released packages
    runner.py, launcher.py <- start a tool, keep the frame alive
    services.py            <- what window and console both do
    platform_win.py, errorpage.py, icons.py, util.py
    cli.py                 <- headless interface
    commands/              <- one module per console command
      run_cmd.py, catalog_cmd.py, tool_cmd.py,
      tools_cmd.py, settings_cmd.py, help_cmd.py, output.py, shared.py
  docs/tool_api.md         <- the tool contract, in full
```

The frame ships no tool of its own. A tool is a `.tool` package - a zip with
`tool.json` and an `__init__.py`:

```python
NAME = "My Tool"                   # optional, shown in the window

def check() -> tuple[bool, str]:   # may I start?
def start() -> dict:               # what I do - always the same shape
def preview() -> dict:             # what I would do, moves nothing
```

`start()` always returns:

```python
{"text": "...", "actions": [...], "data": {...}}
```

**That is the whole contract.** The frame displays `text` and offers `actions`
as buttons. It does not know what the tool does, so a new tool is a new folder
and no change anywhere else. Details, extra hooks and the exact status codes:
[`docs/tool_api.md`](docs/tool_api.md).

---

## Tools from the catalogue

Tools are distributed as `.tool` packages: a zip with `tool.json` and
`__init__.py`. Scrinium reads `catalog.json` from `SCR_index`, then downloads
the matching release asset of the tool repository.

```bash
python -m scrinium catalog list                          # what is available, what is on
python -m scrinium catalog install <id>                  # by id
python -m scrinium catalog install <owner>/<repo>        # or by repository name
python -m scrinium catalog upgrade                       # installed tools to catalogue version
python -m scrinium catalog upgrade <id>                  # only this one
python -m scrinium catalog enable <id>                   # switch on and off
python -m scrinium catalog uninstall <id>                # remove again, folder stays
python -m scrinium catalog uninstall <id> --purge        # remove and delete the folder
```

The catalogue is fetched online first; only when the network fails is the last
copy on disk used, so a fresh `catalog.json` is never hidden behind an old one.
`catalog upgrade` prints `old -> new` for every tool it updates, and `--json`
returns the same as `{"updated": n, "tools": [{"id", "old", "new"}], "failed": [...]}`.
A cached package is only reused for the exact version the catalogue lists.

`--purge` also deletes a folder that a plain uninstall left behind, so a half
removed tool is never stuck on disk.

Guard rails: index capped at 1 MiB, package at 8 MiB, download timeout 10 s,
ids restricted to `[a-z0-9_-]`, and package contents limited to `.py`,
`.json`, `.md`, `.txt`, `.svg`, `.png`, `.ico`, `.csv`. A package that is
unsafe, incomplete or already installed is rejected with a named status
instead of half-installed. Once a tool is installed it also works offline.

Before anything is unpacked the window shows the name, version, author, id
and source from `package.check()` and the full-rights warning, so installing
is never a single blind click. A catalogue row can carry an optional `sha256`
and `tag`: the download is verified against the checksum and a pinned tag
replaces `releases/latest`. The package manifest id has to match the row, so
a row cannot overwrite another tool, and replacing an installed tool is
confirmed first (`--confirm` in the console).

---

## What the frame gives every tool

| | |
|---|---|
| **Preview before every change** | The window shows the plan first, then you click. Nothing happens until then. |
| **Install from the catalogue** | The window lists every tool of `SCR_index`, installs it in one click, and updates an installed tool in one click instead of greying it out. |
| **No window needed** | Everything the window can do also works in a terminal, over SSH, in cron. |
| **A real window** | Not a browser tab. No URL bar, no tabs. Alt+F4 closes it, Ctrl+C does not. |
| **Two languages, one code** | English by default; `settings lang german` switches the whole interface. |
| **Two interfaces, one frame** | Material 3 is the default; `settings gui legacy` brings back the classic window. |
| **No third-party server** | No fonts, scripts or styles are fetched. The catalogue and the packages are the only network calls. |

---

## Run it

From source, on Linux and macOS:

```bash
git clone https://github.com/JustinCaseCoding/scrinium
cd scrinium
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .                # gives you the scrinium command
.venv/bin/python -m scrinium window        # window

```

After `pip install -e .` the command `scrinium` works from any folder:
`scrinium window` opens the window, `scrinium commands` lists everything, and a
bare `scrinium` prints the help.
Copy or link `.venv/bin/scrinium` into a folder on your `PATH` to keep it.

On Windows use `.venv\Scripts\` instead of `.venv/bin/`, or just double-click
`start.bat`. `build.bat` builds the exe from `Scrinium.spec`, `build.bat
installer` also builds the setup from `Installer.spec`; the names the bat
prints are `scrinium_x86_64_portable.exe` and `scrinium_x86_64_installer.exe`.

The window needs pywebview and a web view engine: WebView2 on Windows,
GTK/WebKit on Linux. If it is missing, Scrinium says so and the console
interface still works.

---

## The window

Three columns: tools on the left, work in the middle, its own settings on the
right.

Designed for someone who is 80 and has never seen this program:

- Type never below 13 px, mostly 17–34 px
- No button without a label (except the three window controls)
- Click areas at least 48 px high
- Material Design, dark or light, following the system theme
- Measured at four window sizes: nothing overflows, nothing gets cut off

## Interfaces: Material and Legacy

The Material 3 interface in [`scrinium/modern_ui/`](scrinium/modern_ui/README.md)
is the default window since 0.3.0-alpha.6. The classic interface stays available
and ships in the same wheel and exe:

```bash
scrinium settings gui legacy     # classic window
scrinium settings gui modern     # Material 3 window
```

Both settings pages carry the same switch and the same updater card; switching
reloads the window. The updater card checks GitHub for a newer release and
installs it: a Windows setup, a Git checkout, or the current venv's wheel on
Linux and macOS (`scrinium update` uses the same path). After installing it asks
for a restart instead of pretending the running window already changed.

![Modern UI main window](docs/screenshots/modern-ui-window.png)

![Modern UI settings view inside the main window](docs/screenshots/modern-ui-settings.png)

![Modern UI dropdown menu](docs/screenshots/modern-ui-menu.png)

![Modern UI colour picker dialog](docs/screenshots/modern-ui-color.png)

---

## The console

The window is optional. `scrinium` is a console program with subcommands, and
it speaks English unless told otherwise.

```bash
python -m scrinium window            # the window
python -m scrinium run               # run a tool by id
python -m scrinium run dry           # show the plan, change nothing
python -m scrinium settings          # every setting and its value
python -m scrinium settings lang german
python -m scrinium settings gui legacy
python -m scrinium settings gui modern
python -m scrinium catalog list
python -m scrinium tool <id>         # one tool: settings and commands
python -m scrinium update check      # GitHub for a newer release
python -m scrinium update            # pull from git or run the windows setup
python -m scrinium path              # where the config file lives
python -m scrinium commands          # every command there is
```

Every command prints named status codes and accepts `--json` for scripts.
The full table, exit codes and examples: [`SCR_docs`](https://github.com/JustinCaseCoding/SCR_docs).

---

## Configuration

Written to `%APPDATA%\Scrinium\` on Windows, to
`~/Library/Application Support/Scrinium/` on macOS and to
`~/.config/scrinium/` on Linux. Never into the program folder — that way
Scrinium can live anywhere, including a USB stick. `$XDG_CONFIG_HOME` is
respected, so `XDG_CONFIG_HOME=/tmp/try python -m scrinium settings` works on
a throwaway file.

| Path | Holds |
|---|---|
| `config.json` | Settings, written atomically, shared by window and console |
| `tools/<id>/` | installed tools |
| `cache/` | downloaded `.tool` packages and the last `catalog.json` |

---

## Development

The suite lives in `tests/`, is not shipped in the wheel, and runs in CI on
linux and on windows. Run it with

```bash
.venv-linux/bin/python -m pytest tests -q    # the full suite
build.bat --test                        # Windows: test, then build the exe
build.bat installer                     # Windows: also build the setup
```

**Important for building:** `PYTHONPATH` and `PYTHONHOME` must be empty.
If something global points at another Python, PyInstaller bundles its `cffi`
and the finished exe dies with a version mismatch. `build.bat` clears both
itself.

**Never open a window visibly while testing.** Start minimised
(`SW_MINIMIZE` + `CREATE_NO_WINDOW`) and read the DOM through `evaluate_js`.
Proof that a window was created: the WebView2 child process appears in
`tasklist`. `MainWindowHandle` is always 0 with pywebview and proves nothing.

---

## Credits

* **Original version + leading and idea:** [@JustinCaseCoding](https://github.com/JustinCaseCoding)
* **Deeper logic and GUI:** DeepSeek v4 Flash, DeepSeek v4.1 Flash (thanks to [NousResearch](https://github.com/NousResearch) and their [Hermes Agent](https://github.com/NousResearch/hermes-agent)
* **v2 interface:** pywebview + WebView2, HTML/CSS, Material Design (thanks to [@Google](https://github.com/google))

## License

GNU Affero General Public License v3.0 (AGPL-3.0) — see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
