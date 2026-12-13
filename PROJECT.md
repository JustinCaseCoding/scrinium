# Scrinium — project overview

The working document for this project: what it is, how it is built, what is
broken, and what comes next. Written for the maintainer, not as release notes.

Status: 13 December 2026, version 0.0.1.

---

## What this is

A frame for small tools that never act blindly. A tool shows its plan first
and acts on click; the frame only renders what the tool returns. Scrinium is
the host: which tools it runs is a matter of what is installed, not of what
Scrinium is. The frame carries no tool of its own.

Two surfaces, one core: a pywebview window for normal use, and a headless CLI
for cron jobs and scripts. Both read the same configuration and the same tool
folders.

---

## Architecture

The program is **a frame plus tools**. The frame knows the contract, not the
tools. Adding a tool means adding a folder.

```
scrinium/          the frame
  core.py          discovery: finds tools, validates their contract
  bridge.py        the JS <-> Python API
  window.py        starts pywebview, HTML lives next to it
  window.html      the interface, with its own text table
  settings.html    the settings pane, with its own text table
  picker.js        the package picker, drawn inside the window
  picker.css       its own rules, so no page has to provide them
  settings.py      user configuration (XDG on Linux, %APPDATA% on Windows)
  package.py       installs .tool packages
  catalog.py       reads catalog.json, resolves release assets
  updater.py       version comparison against released packages
  installer.py     builds/installs the Windows setup
  texts.py         loads language/de.py and language/en.py
  i18n.py          the translation table used by the CLI
  cli.py           headless interface
  launcher.py      entry point for window and console
  runner.py        runs a tool in-process, collects its result
  commands/        one module per cli command
  platform_win.py, monitors.py
                   Windows-only platform bits (ctypes)
  icons.py         icon generation
tools/             installed tools, one folder each (empty in the repo)
```

The frame ships no tool of its own. Everything a tool does lives in its own
repository, is installed into `tools/`, and is read through `tool.json` plus
`__init__.py`. The cli and the window both go through the same `core.py`
discovery, so they cannot disagree about which tools exist.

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

Every tool carries its own pair as well: `language/en.py` and
`language/de.py` inside the `.tool` package, keys prefixed with the tool id.
The host merges them when a tool loads, so tool text never enters this repo
and a tool without tables still runs with its own `NAME`.

---

## Tests

The suite lives in `tests/`, one file per area, gitignored and never shipped.
Currently **219 passed, 13 skipped**. Run it with
`.venv-linux/bin/python -m pytest tests -q`.

`tests/test_ui_contract.py` is the important one: it checks the HTML text
tables against the language files, which is why translation changes survive
without losing text. Any language work goes through it.

---

## Console

The console has words, not flags: `scrinium help` prints the command list,
`scrinium help <command>` prints one of them, and no command carries a `-h`.
`--json` and `--version` are the only flags left on the root.

The language is a setting, not a flag: `scrinium settings lang de` switches
window and console together and takes effect in the output of the very call
that changes it. `german`, `deutsch` and `english` are accepted as words too.

A bare `scrinium` prints the help; it never opens the window. The window is
`scrinium window`, and the double-click launcher `main.pyw` which calls the
same entry with the window as its default.

`scrinium update check` asks GitHub for a newer release, `scrinium update`
pulls it: a git checkout is fast-forwarded, Windows uses the release installer.
The check exits 2 when a newer release exists, 0 when not; the pull exits 0
when it worked, 1 when it did not.

---

## Releases

Version lives in `scrinium/__init__.py` alone; `pyproject.toml` reads it from
there. The tag carries the same text with a `v`: `VERSION = "0.1.0-alpha.1"`
belongs to tag `v0.1.0-alpha.1`. `updater.parse_version` orders them, so
`-alpha.1` sorts under `-alpha.2` and both under the plain release.

`0.1.0-alpha.1` is out as a pre-release: wheel plus `scripts/install.sh`, both
attached to the release. The installer is pinned to that version string on
purpose — a new release means editing one line. Linux only; the Windows build
waits for #2.

Wheels are built with `python -m pip wheel . --no-deps -w <dir>`, which needs
no extra tooling on the machine.

`v0.0.3-beta.1` is the older release, and it holds exactly one asset:
`scrinium.exe`, 31.9 MB, uploaded on 7 September 2026. The tag sits on the commit
that tree was built from (`sorter.py`, `main.pyw`, `start.bat`, `start.vbs`), so
tag and binary agree. It is the download sorter as one exe: no catalogue, no
console, no updater. Its `VERSION` is not involved - the `2.0.0` line only
appears a month later in `c86d2ea`, which is when the package became Scrinium.

The exe stays in this repository on purpose: the project began as that sorter,
and the first release should not be moved away from where it was published. That
is why the release carries notes of its own instead of being deleted.

### Windows build

`.github/workflows/windows.yml` runs `build.bat installer` on `windows-latest`
and uploads `dist/Scrinium.exe` plus `dist/Scrinium-Setup.exe` as an artifact.
It triggers on pushes that touch the package, `main.pyw`, a spec, `build.bat` or
`assets/`, and on dispatch. The artifact is attached to the release by hand
(`gh release upload <tag> <files>`), not by the workflow - #21 is the same
problem on the Linux side.

Two things break the build if they are changed carelessly:

- `Scrinium.spec` and `Installer.spec` are hand-written but were ignored by
  `*.spec` in `.gitignore`. They are exceptions now; without them CI fails with
  "spec file not found".
- PyInstaller pulls `setuptools`, and its `_distutils_hack` makes
  `hook-distutils` alias `distutils` onto an already excluded module:
  `Target module "distutils" already imported as ExcludedModule('distutils',)`.
  The workflow uninstalls `setuptools` after installing, which is enough.

Tests are not in the repository (`tests/` is ignored), so CI builds but runs no
tests. A red suite therefore cannot block a release; only the build can. That gap
is issue #23: either track `tests/` or keep the sentence above as the honest
statement of what CI does not do.

### What CI does not prove

The exes in `v0.1.0-alpha.1` were compiled, not clicked. Issue #24 is the
by-hand list for the first real Windows run: window opens without a console
flash, `scrinium help`, `scrinium settings lang de`, `scrinium run dry`,
`scrinium update check`, then `Scrinium-Setup.exe` install and uninstall, and a
note of anything needing admin rights or writing outside `%LOCALAPPDATA%`.
Issue #2 stays open until that list is done - the build is solved, the run is
not.

Both issues are on the board; every change here also updates issues and board,
which is the standing rule of this repository.

---

## Building

`Scrinium.spec` plus `build.bat` produce `Scrinium.exe` and `Scrinium-Setup.exe`
on Windows. `PYTHONPATH` and `PYTHONHOME` must be empty or PyInstaller bundles
a foreign `cffi`. There is no packaged Linux binary; on Linux run
`python -m scrinium`.

---

## Open problems

1. **`monitors.py` and `icons.py` without a runtime caller** — the first serves
   the tests (finding a monitor without opening a window), the second serves
   `build.bat` (generating `assets/scrinium.ico`). Neither is dead code,
   neither is used at run time.
2. **Tool manifest keys** — `tool.json` carries `version`, `author` and
   `sha256`; `_manifest()` in `bridge.py` reads them, `package.py` only checks
   `id`, `name` and `version`. One contract for both would be cleaner.
3. **Screenshots repo** — public but empty; it promises nothing a user could
   check.

---

## Next steps

1. Decide how tool repos and anonymous downloads coexist long term (asset
   mirror in an index release, token at install time, or staying public).
2. Test the live catalogue import end to end in the window.
3. Build `SCR_downloads` from scratch as a plain tool against `tool_api.md`.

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

Keeping them current is part of the work, not a follow-up: every change gets
its commit **and** the matching issue plus card status in the same pass. A
defect that is noticed but not fixed right away becomes an issue with a
sentence, never a note that dies in a chat. A finished change closes its issue
and moves its card to Done; a blocked one moves to Backlog with the reason.

The maintainer decides priority and pushes the block; the agent keeps issues,
card states and `PROJECT.md` in step with the code it commits.
