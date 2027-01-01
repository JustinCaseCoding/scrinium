# Tool api

Scrinium is a host. A tool is a `.tool` package - a zip with `tool.json` and
an `__init__.py` - installed into the config directory. The host loads the
module, asks it `check()`, calls `start()` and shows what comes back.
Nothing else is required, and nothing else is allowed: no imports from
the host beyond `scrinium.texts`.

## Where a tool lives

| place | who puts it there |
| --- | --- |
| `<config dir>/tools/<id>/` | installed from the catalogue, from a `.tool` file, or by hand |

The frame ships no tool. The folder name is the id, case does not matter.

A tool that is switched off is listed from its `tool.json` and never
imported: `preview()`, `start()`, `run_action()` and the tool UI do not run.

## The package

`id.tool` is a zip, flat or with one top folder:

```
tool.json      id, name, version; author and description are optional
__init__.py    NAME, check(), start(), preview()
```

The host rejects escaping paths, unknown file types, a missing `tool.json`
or `__init__.py`, and a `tool.json` without `id`, `name` and `version`.
`id`, `name` and `version` are always shown; the tool card falls back to
`NAME` only when `tool.json` has no name.

`tool.json` may carry `data`, a relative folder path such as `"beispiel/data"`.
Its contents survive a package update; a `data` folder shipped inside the
package only seeds a fresh install and never replaces local data.

## The module

```python
NAME = "My Tool"           # optional, shown in the window
BETA = False               # optional, marks the tool as beta

def check() -> tuple[bool, str]: ...
def start(progress=None, cancelled=None) -> dict: ...  # both optional
def preview() -> dict: ...        # optional
def ui() -> dict | list: ...      # optional, native tool window
def ui_event(key: str, values: dict) -> dict: ...  # optional, ui events
def run_action(key: str) -> dict: ...  # optional, for the buttons of the last result
```

Every one of them is optional except `start`. A tool may ship helpers in
subfolders (`logic/`, `ui/`, ...) and imports them relatively:

```python
from .logic.rules import sort_files
```

The host imports the tool as a package and never puts the folder on
`sys.path` - two tools may share a folder name like `logic`. An absolute
`from logic.rules import ...` fails with `ModuleNotFoundError`.

## check()

Returns `(ok, reason)`. `ok=False` only disables the run button; the
window shows `reason` as it is. A raised exception counts as a failure
and is shown without a traceback. If `check` is missing the tool counts
as ready.

## start()

Returns a dict:

```python
{
    "text": "Finished 12 items.",    # required, non-empty
    "actions": [("Undo", "run-42")], # optional, (label, key) pairs
    "data": {"moved": 12},           # optional, free for your own use
    "error": False,                  # optional
}
```

Rules the host enforces:

- `text` must be a string with content, otherwise the result is an error.
- `actions` must be a list of pairs. Anything else - plain strings,
  dicts, triples - is dropped silently.
- `data` must be a dict, otherwise it is replaced by `{}`.
- A crash becomes `error.crashed` with the last traceback line; the
  result also carries the whole traceback in `trace`, and the host logs
  it with `logging.exception`.

When the user presses an action button the host calls
`run_action(key)` with the key from that pair and replaces the result
with whatever comes back. The same dict rules apply.

## Progress and cancellation

Optional, for tools that take a while. `start()` may declare either or
both callbacks by name:

```python
def start(progress=None, cancelled=None) -> dict:
    files = list_files()
    for i, item in enumerate(files, 1):
        if cancelled and cancelled():
            return {"text": f"Cancelled after {i - 1} of {len(files)}.",
                    "data": {"cancelled": True}}
        handle(item)
        if progress:
            progress(i, len(files))
    return {"text": f"Finished {len(files)} items."}
```

The contract:

- `progress(done, total)` - one call per step, `done` counting up to
  `total`. Both are non-negative whole numbers. The console prints
  `  <id> <done>/<total>` on stderr (never stdout, so `--json` stays
  readable); the window shows `<done> of <total>` as the run button
  tooltip, and both get every step live.
- `cancelled()` - returns `True` once the user pressed Cancel, `False`
  before. The host never interrupts code: the tool asks between items
  and returns a normal result dict. The window Cancel button calls
  `cancel_tool()`, which only asks; a tool that ignores the callback
  simply runs to the end. There is no Cancel in the console.
- A tool that declares neither is started exactly as before. The host
  passes the callbacks only when the signature names them, so `start()`
  with or without a `**kwargs` catch-all behaves the same way.
- `progress` is called at most once per item; throttling is not needed
  for the window because each step is a single cheap `evaluate_js` call.
- The calls happen on the same thread as `start()`; `cancelled()` may be
  called from there any number of times.
- Do not raise from inside `progress()` - the host treats an exception
  there as a crash of the run, same as anywhere else in `start()`.

## preview()

Optional. Called before a run to show what would happen:

```python
{"files": [{"name": "a.pdf", "target": "Docs", "reason": "", "size": 1200}],
 "checked": 1, "moved": 1, "skipped": 0}
```

`reason` is shown when the file will not be touched. Missing or broken
`preview` only empties the panel, it never blocks a run.

## ui() and ui_event()

Optional. `ui()` returns a component tree; the host validates it and renders
native Scrinium components. Tools never send HTML or JavaScript. The tree is a
dict (`{"type": ..., "children": [...]}`) or a list of components; a list is
wrapped in a column. Every component can carry `id`, `at` (grid placement),
`hidden` and a `color` token (`primary`, `secondary`, `success`, `warning`,
`danger`, `muted`) or hex colour. Display strings come from `say()`.

Components:

| type | keys |
| --- | --- |
| `heading`, `text`, `label`, `code`, `badge`, `divider` | `text`, `size` (`sm`/`md`/`lg`), `level` for heading, `tone` for badge |
| `button` | `label`, `action`, `variant` (`primary`/`secondary`/`danger`/`ghost`), `size`, `disabled`, `loading`, `icon`, `width`, `height` |
| `input` | `id`, `label`, `value`, `placeholder`, `multiline`, `min`, `max`, `step`, `disabled`, `action` |
| `path` | like `input`, plus a folder picker button |
| `switch`, `checkbox` | `id`, `label`, `value`, `disabled`, `action` |
| `select` | `id`, `label`, `value`, `options`, `disabled`, `action` |
| `slider` | `id`, `label`, `value`, `min`, `max`, `step`, `disabled`, `action`, `live` |
| `table` | `columns` (strings), `rows` (lists of strings) |
| `chart` | `kind` (`line`/`bar`/`sparkline`/`pie` with `labels` and `values`, or `gauge` with `value`, `min`, `max`, `label`), `title`, `height`, `unit`, `threshold` |
| `grid`, `row`, `col`, `section` | `children`; `section` also takes `title` |

`grid` uses twelve columns and a dict's `at=[column, row, width, height]`
places it there; without `at` children fill the row. `section` is a card.

Controls with an `action` call `ui_event(key, values)`, where `values` holds
the current values of all controls with an `id`. The result may contain:

```python
{
    "ok": True,
    "text": "Sorted 12 files.",     # optional, shown in the tool log
    "ui": {...},                    # optional, full replacement tree
    "updates": {"status": {"text": "done", "disabled": True}},
    "reload": True,                 # optional, re-read ui() instead of patching
}
```

`updates` patches components by `id` in place: `text`, `label`, `title`,
`value`, `disabled`, `loading`, `hidden`, `options`, `data` (for charts),
`rows` and `columns` (for tables), `tone`, `color`. A patch never rerenders
components whose `id` is missing from `updates`. `reload: True` asks the host
to call `ui()` again and replace the tree; a `ui` in the same result only
applies when the tool has no `ui()` to re-read. If a tool has no `ui()` or
returns `None`, the default result and preview panel stays. If `ui_event` is
missing, the host calls `run_action(key)` instead.

## Texts

The code is english, the display is not. Every tool carries its own pair
of language files inside the package:

```
language/en.py    TEXTS = {"example.name": "Example Tool", "example.done": "{count} sorted"}
language/de.py    TEXTS = {"example.name": "Beispielwerkzeug", "example.done": "{count} sortiert"}
```

The host merges them at load, so the tool itself asks:

```python
def say(key: str, **tokens) -> str:
    from scrinium import texts
    return texts.say(key, **tokens)

say("example.done", count=12)
```

Rules: keys are lowercase and prefixed with the tool id; `en.py` and
`de.py` carry the same keys; german lives only inside `de.py`, code,
identifiers and keys stay english. The tool name shown in the window is
`<id>.name` from the language file, and falls back to `NAME` in
`__init__.py`. A tool without `language/` still runs, it just has no
translation of its own.

## The catalogue

`SCR_index` is a json catalog of tool repos:

```json
{"tools": [{"id": "example", "name": "Example Tool",
            "repo": "owner/repo", "asset": "example.tool",
            "version": "1.2.0", "author": "owner",
            "description": "What it does.",
            "sha256": "<64 hex digits>", "tag": "v1.2.0"}]}
```

`sha256` and `tag` are optional. A row that names them pins the install:
Scrinium reads the release `tag` instead of `releases/latest`, and it
verifies the downloaded bytes against `sha256` before unpacking. Rows
without them keep the old behaviour. A `sha256` that is not 64 hex digits,
or a `tag` that is not a plain tag name, drops the row.

Install accepts the id, the full `owner/repo` or only the repo name, in
any case. The host downloads `asset` and unpacks it into
`<config dir>/tools/`. Packages are checked for escaping paths, for
`tool.json`, `__init__.py` and for the fields `id`, `name` and `version`
in `tool.json` before anything is written. The manifest `id` must equal
the catalogue `id` of the row, so a row can never install another tool.
Before anything is unpacked the window shows name, version, author, id,
source and the trust warning, and replacing an installed tool has to be
confirmed (`--confirm` on `scrinium catalog install`).

The catalogue is read online first; the copy under `<config dir>/cache/catalog.json`
is only a fallback for an unreachable network. A cached package is reused for
the exact version the row lists (`<id>-<version>.tool`, or `<id>.tool` whose
manifest carries that version); an older package of the same tool is never
substituted. An installed tool whose version differs from its row shows
`update: true` in the window and gets an Update button that calls
`settings_catalog_update(id)`, returning `old` and `new`. In the console,
`scrinium catalog upgrade [id]` does the same and prints `old -> new`.

## Checklist for a new tool

- a repo that ships `<id>.tool` as its release asset
- `tool.json` with `id`, `name` and `version`
- `NAME` set, `start()` returning a dict with a non-empty english `text`
- `language/en.py` and `language/de.py` with the same `<id>.*` keys
- every visible text as `<id>.*` key, german only in `de.py`
- `preview()` if a dry run makes sense
- `ui()` for controls instead of the default result panel, with `ui_event()` for actions
- a test that runs `start()` against a temp folder
