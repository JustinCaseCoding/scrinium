# Scrinium — project overview

The working document for this project: what it is, how it is built, what is
broken, and what comes next. Written for the maintainer, not as release notes.

Status: 12 December 2026, version 2.0.0.

---

## What this is

A frame for small tools that never act blindly. It shows the plan first,
moves on click, journals every move, and can undo a whole run. Everything
happens locally; no file, name or path ever leaves the machine. Scrinium is
the host: which tools it runs is a matter of what is installed, not of what
Scrinium is.

Two surfaces, one engine: a pywebview window for normal use, and a headless
CLI for cron jobs and scripts.

---

## Architecture

The program is **a frame plus tools**. The frame knows the contract, not the
tools. Adding a tool means adding a folder.

```
scrinium/          the frame
  core.py          discovery: finds tools, validates their contract
  bridge.py        the JS <-> Python API, largest module (~600 lines)
  window.py        starts pywebview, HTML lives next to it
  window.html      the interface, with its own text table
  settings.html    the settings pane, with its own text table
  settings.py      user configuration (XDG on Linux)
  config.py        legacy configuration reader
  package.py       installs .tool packages
  catalog.py       reads catalog.json, resolves release assets
  updater.py       version comparison against released packages
  installer.py     builds/installs the Windows setup
  texts.py         loads language/de.py and language/en.py
  i18n.py          the translation table used by the CLI
  cli.py           headless interface
  engine.py        legacy sort engine used by the CLI
  rules.py, categories.py, history.py, watcher.py
                   legacy engine parts: 17 categories, history.jsonl journal
  platform_win.py, monitors.py
                   Windows-only platform bits (ctypes)
  icons.py         icon generation
tools/
  _downloadsorter/ bundled example tool
    __init__.py    NAME, check(), start(), preview(), undo()
    logic/rules.py the actual decision making
```

**The honest structural debt:** tools keep their own logic and their own
journal inside the tool folder; the old flat cli still runs the built-in
`engine.py` with its own journal in `history.jsonl`. They share neither
configuration nor undo history. Moving the cli onto the tool contract is the
largest open task.

---

## Tool contract

```python
NAME = "My Tool"

def check() -> tuple[bool, str]   # may I start?
def start() -> dict               # always {"text", "actions", "data"}
def preview() -> dict             # what I would do, moves nothing
```

The frame renders `text`, turns `actions` into buttons, and knows nothing
about what a tool does. Every status the frame reports is a named code, never a
sentence: `unsafe_path`, `file_not_allowed`, `no_manifest`, `no_tool`,
`incomplete_manifest`, `already_installed`, `unreadable`, `ok`.

---

## The five repositories

| Repo | Role | State |
|---|---|---|
| `scrinium` | the frame: window, console, catalogue client, tool installation | being built right now, has to be fully working at the end |
| `SCR_index` | `catalog.json`: Scrinium reads the list of tool repositories from here. Anyone can open a pull request to publish their own tool | public |
| `SCR_docs` | the documentation: every Scrinium command, and how to build a tool and publish it | public |
| `SCR_downloads` | one of the tools: sorts a downloads folder into subfolders | will be rebuilt from scratch later, not important right now |
| `SCR_screenshots` | a tool that has not been started: names screenshots in a readable way. OCR (tesseract) first; optional two models on top - a vision model for images that carry no text, and a text model that turns the OCR result into a sensible file name | licence and README only, no code |

Scrinium is the frame in all of this. A tool repository is one tool, never the
program: which tools a machine runs is a matter of what is installed there.

All five were private or partly private for a while; all are public again as
of 12 December 2026, because the catalogue download path needs anonymous
access to release assets.

---

## Catalogue and packages

Flow: `catalog.json` in `SCR_index` → entry with `id, name, repo, asset` →
`api.github.com/repos/{repo}/releases/latest` → install as `.tool` (zip with
`tool.json` and `__init__.py`).

Limits are deliberate: index 1 MiB, package 8 MiB, 10 s timeout, ids only
`[a-z0-9_-]`, package contents only `.py .json .md .txt .svg .png .ico .csv`.
Bad input yields a status code, never a half-installed tool.

**Proven end to end:** the live catalogue entry loads, the release asset of
`SCR_downloads` 2.0.0 downloads anonymously, installs, imports, and exposes
the full contract. Verified without opening a window.

---

## Languages

Keys and identifiers are English everywhere: `error.*`, `status.*`,
`action.*`. German appears only as display text, in `language/de.py` and in
the text tables inside `window.html` and `settings.html`. Each of those files
carries its own table; editing `language/de.py` alone leaves raw keys on
screen.

---

## Tests

The suite lives outside the repository on purpose: the distributed repo
carries no test code. Locally it sits in `tests/`, 17 files, currently **435 passed,
13 skipped**.

`tests/test_ui_contract.py` is the important one: it checks the HTML text
tables against the language files, which is why translation changes survive
without losing text. Any language work goes through it.

---

## Building

`Scrinium.spec` plus `build.bat` produce `Scrinium.exe` and `Scrinium-Setup.exe`
on Windows. `PYTHONPATH` and `PYTHONHOME` must be empty or PyInstaller bundles
a foreign `cffi`. There is no packaged Linux binary; on Linux run
`python -m scrinium`.

---

## Open problems

1. **Two cores, two journals** — see above. The CLI and the window can report
   different histories for the same folder.
2. **Two config folders on Linux** — `settings.py` uses `~/.config/Scrinium`,
   `config.py` falls back to `~/Scrinium` when `%APPDATA%` is unset. The CLI
   reads the legacy path.
3. **Tooling without a caller in the app** — `monitors.py` serves the tests
   (finding a monitor without opening a window), `icons.py` serves `build.bat`
   (generating `assets/scrinium.ico`). Neither is dead code, neither is used at
   runtime.
4. **Tool manifest keys** — `downloadsorter/tool.json` uses `author` and
   `source` now; nothing reads them yet, only `id`, `name` and `version` are
   used by `package.py`.
5. **Screenshots repo** — public but empty; it promises nothing a user could
   check.

---

## Next steps

1. Decide how tool repos and anonymous downloads coexist long term (asset
   mirror in an index release, token at install time, or staying public).
2. Make `tool.json` keys English and resolve the display-name drift.
3. Test the live catalogue import end to end in the window.
4. Unify the two cores, starting with the journal.
5. Move `config.py` onto `settings.config_dir()` and migrate existing files.

---

## Task board

`PROJECT.md` (this file) explains the architecture and the contract. The
**task board** is the public one:
<https://github.com/users/JustinCaseCoding/projects/1>

Every open task exists as an issue in the repository it touches, and every
issue has an item on the board; the item carries the status. Title in English,
one sentence of body, no essays.

| Status | Means |
|---|---|
| Backlog | blocked, or waiting for a decision by the maintainer |
| Ready | can be started without asking |
| In progress | being worked on right now |
| In review | change is open, needs a human look |
| Done | merged **and** checked |

The board is a view, not a source of truth: closing an issue does not move the
card, so the status is set explicitly. Issues from `SCR_index`,
`SCR_downloads` and the app repository all land on the same board.
