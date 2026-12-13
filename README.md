# Scrinium

Sorts your **Downloads** folder into category subfolders — automatically,
visibly, and always reversibly.

> We do not want to know what you are downloading. Everything happens on your
> machine, nothing is uploaded, ever.

---

## What it is

Scrinium is a **frame plus tools**. The frame is the program; the tools are
folders you can add, remove or switch off.

```
Scrinium/
  scrinium/             <- what Scrinium itself needs
    core.py             <- finds the tools, knows none of them
    bridge.py           <- connection between window and tools
    window.py           <- starts the real window
    window.html         <- the interface
    texts.py            <- all visible text, in one place
    language/de.py, en.py
    settings.py         <- what the user configured
    catalog.py          <- reads the public tool catalogue
    package.py          <- installs .tool packages
    updater.py          <- version check against released packages
    cli.py              <- headless interface
    engine.py, rules.py, categories.py, history.py, watcher.py
  tools/
    _downloadsorter/    <- a tool
      __init__.py       <- NAME, check(), start(), preview()
      logic/rules.py    <- the actual decision
```

A tool is a folder with these things:

```python
NAME  = "Downloads-Sortierer"

def check() -> tuple[bool, str]:   # may I start?
def start() -> dict:               # what I do - always the same shape
def preview() -> dict:             # what I would do, moves nothing
```

`start()` always returns:

```python
{"text": "...", "actions": [...], "data": {...}}
```

**That is the whole contract.** The frame displays `text` and offers
`actions` as buttons — it does not know what a duplicate finder does. So a
new tool is a new folder. No code change anywhere else.

---

## Tool catalogue

Tools are distributed as `.tool` packages: a zip with `tool.json` and
`__init__.py`. Scrinium reads `catalog.json` from the public index repo, then
downloads the matching release asset of the tool repo.

Guard rails: index capped at 1 MiB, package at 8 MiB, download timeout 10 s,
ids restricted to `[a-z0-9_-]`, and package contents limited to `.py`,
`.json`, `.md`, `.txt`, `.svg`, `.png`, `.ico`, `.csv`. A package that is
unsafe, incomplete or already installed is rejected with a named status
instead of half-installed.

| Repo | Role |
|---|---|
| [`SCR_index`](https://github.com/JustinCaseCoding/SCR_index) | `catalog.json` and the tool README template |
| [`SCR_downloads`](https://github.com/JustinCaseCoding/SCR_downloads) | the Downloads-Sortierer tool and its release asset |
| [`SCR_screenshots`](https://github.com/JustinCaseCoding/SCR_screenshots) | screenshots, not published yet |

---

## What makes it different

| | |
|---|---|
| **Preview before every move** | The window shows exactly which file goes where, *then* you click. Nothing moves until then. |
| **Full undo** | Every move is written to a journal. `python -m scrinium --undo <run_id>` puts everything back. |
| **Never grabs half-downloads** | `.crdownload`, `.part`, `~$` locks and files younger than 30 s are skipped — automatically. |
| **Never overwrites** | Name conflicts become `name_01`, `name_02`. The existing file is never touched. |
| **Idempotent** | Running it twice moves nothing the second time. |
| **Your folders stay German** | Switching the interface to English never renames `Dokumente` or `Bilder`. |
| **Headless CLI** | The whole engine works without a window — for Task Scheduler, cron or scripts. |
| **A real window** | Not a browser tab. No URL bar, no tabs. Alt+F4 closes it, Ctrl+C does not. |

---

## Run it

From source, on Linux and macOS:

```bash
git clone https://github.com/JustinCaseCoding/scrinium
cd scrinium
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m scrinium            # window
.venv/bin/python -m scrinium --dry-run  # CLI
```

On Windows use `.venv\Scripts\` instead of `.venv/bin/`. There is no
packaged binary for Linux yet; `Scrinium.exe` and `Scrinium-Setup.exe` are
built from `Scrinium.spec` with `build.bat`.

The window needs pywebview and a web view engine: WebView2 on Windows,
GTK/WebKit on Linux. If it is missing, Scrinium says so and the CLI still
works.

---

## The window

Three columns: tools on the left, work in the middle, folder and safety
notes on the right.

Designed for someone who is 80 and has never seen this program:

- Type never below 13 px, mostly 17–34 px
- No button without a label (except the three window controls)
- Click areas at least 48 px high
- Material Design, dark or light
- Measured at four window sizes: nothing overflows, nothing gets cut off

---

## CLI

The window is optional:

```bash
python -m scrinium --dry-run                 # preview only, moves nothing
python -m scrinium --once                    # sort now
python -m scrinium --once --json             # machine readable
python -m scrinium --source ~/Other          # sort a different folder
python -m scrinium --lang en --dry-run       # English labels
python -m scrinium --history                 # recent runs
python -m scrinium --undo 20261004-101530    # undo a run
python -m scrinium --stats                   # lifetime totals
python -m scrinium --check-update            # ask the index for a newer tool
```

Every run prints its `run_id`; keep it if you might want to undo.

---

## Configuration

Written to `%APPDATA%\Scrinium\` on Windows and to `~/.config/Scrinium/`
on Linux, never into the program folder — that way you can put Scrinium
anywhere, including a USB stick.

| File | Purpose |
|---|---|
| `config.json` | Settings. Written atomically. |
| `laeufe.json` | The sort runs, with everything needed for undo. |
| `update-check.json` | When the update check last ran. |

> **Known problems:**
> - The old core (`engine.py`) keeps its journal in `history.jsonl`, the tool
>   in `tools/_downloadsorter/` uses `laeufe.json`. Two journals, one program.
> - `config.py` still falls back to `~/Scrinium` when `%APPDATA%` is unset, so
>   the CLI and the window can end up with two different config folders on
>   Linux.

---

## Tools

Scrinium is a host, not one program. A tool is a folder with an
`__init__.py` that offers `check()` and `start()`; the window, the CLI and the
language files come from the host. The contract is written down in
[`docs/tool_api.md`](docs/tool_api.md).

## Development

Tests live outside the repository on purpose: the distributed repo carries no
test code. Locally the suite is run with

```bash
.venv/bin/python -m pytest tests -q     # 384 passed, 13 skipped
build.bat --test                        # Windows: test, then build the exe
build.bat installer                     # Windows: also build Scrinium-Setup.exe
```

**Important for building:** `PYTHONPATH` and `PYTHONHOME` must be empty.
If something global points at another Python, PyInstaller bundles its `cffi`
and the finished exe dies with a version mismatch. `build.bat` clears both
itself.

**Never open a window visibly while testing.** Start minimised
(`SW_MINIMIZE` + `CREATE_NO_WINDOW`) and read the DOM through `evaluate_js`.
Proof that a window was created: the WebView2 child process appears in
`tasklist`. `MainWindowHandle` is always 0 with pywebview and proves nothing.

Project-specific rules live in `.hermes.md`.

---

## Credits

* **Original version + leading and idea:** [@JustinCaseCoding](https://github.com/JustinCaseCoding)
* **Deeper logic and GUI:** DeepSeek v4
* **v2 interface:** pywebview + WebView2, HTML/CSS, Material Design (thanks to [@Google](https://github.com/google))

## License

GNU Affero General Public License v3.0 (AGPL-3.0) — see [LICENSE](LICENSE).
Copyright (c) 2026 Justin Case.
