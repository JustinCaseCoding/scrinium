# Tool api

Scrinium is a host. A tool is a `.tool` package - a zip with `tool.json` and
an `__init__.py` - installed into the config directory. The host loads the
module, asks it `check()`, calls `start()` and shows what comes back.

Nothing beyond `start()` is required. The host package is importable from a
tool, and two helpers are meant for it: `scrinium.texts` (and the `scrinium.i18n`
module behind it) for display strings, and `scrinium.package` for packing a
folder. The rest of `scrinium` is host internals: a tool may import it, but no
guarantee is made that those modules keep their names or functions. Only the
hooks listed on this page and the two helpers are documented contracts.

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
SETTINGS = {               # optional, declared settings
    "limit": (int, 3, "how many at most"),
}
COMMANDS = {               # optional, own commands for `scrinium tool`
    "clean": (clean, "drop the cache"),
}

def check() -> tuple[bool, str]: ...
def start() -> dict: ...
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

## SETTINGS

Optional. A dict of settings the tool declares, so the host can show them and
cast values without running any code:

```python
SETTINGS = {
    "folder": (str, "~/Downloads", "folder to look at"),
    "limit": (int, 100, "how many files per run"),
    "dry": (bool, False, "only preview"),
}
```

Each value is a `(type, default, help)` tuple; `str`, `int`, `float` and `bool`
are supported. A bare value is read as `(str, value, "")`.

The host stores the values in `<config dir>/tools/<id>.json`, written
atomically, one file per tool. `scrinium tool <id>` prints the declared
settings with their values and types, `scrinium tool <id> limit=500` writes
one value without running anything, and `scrinium run <id>` passes the saved
values as keyword arguments to `start()` when that function takes them. The
window does the same, so a saved setting applies in both places. A setting
the tool did not declare is refused instead of being ignored, and a value in
the file that does not fit the declared type falls back to the default.

## COMMANDS

Optional. A dict of commands the tool offers on its own, for
`scrinium tool <id> <command>`:

```python
COMMANDS = {
    "clean": (clean, "drop the cache"),
}
```

Each value is a `(function, help)` tuple; a bare callable is accepted too and
gets an empty help text. `scrinium tool <id>` lists them without calling
them; an unknown command is refused with the list of commands the tool does
have. The call itself goes through the same runner as `start()`, which looks
the command up by name on the module: the command must therefore be a
module-level function of that name (or bound to it), not an anonymous
function inside the dict. Words after the command name are passed as
positional arguments, `key=value` pairs are cast to the declared `SETTINGS`
types and passed as keyword arguments, and a keyword the function's signature
does not accept is refused. The function's result follows the same dict rules
as `start()`. `scrinium run <id> action=<key>` does not call a declared
command; it calls `run_action(key)`.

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
| `chart` | `kind` (`line`/`bar`/`sparkline`/`pie` with `labels` and `values`, or `gauge` with `value`, `min`, `max`, `label`), `title`, `height`, `unit`, `threshold`, `click` |
| `rulelist` | `title`, `items` (`ext` and `folder` pairs, a list or a mapping), `action` |
| `markdown` | `text` (plain text, rendered as monospace blocks; never HTML) |
| `grid`, `row`, `col`, `section` | `children`; `section` also takes `title` |

A `rulelist` shows one row per extension -> folder pair with an add and a
remove control. Both buttons call `action` with `values`: `rule_ext`,
`rule_folder`, `rule_index` (on remove) and `rule_id` (the node id). Patch the
rows with `updates: {rules: {"items": [...]}}`.

A `chart` with `click` sends the clicked point to that event: `values` carries
`chart_label`, `chart_value`, `chart_index` and `chart_id`. Points above
`threshold` are marked; hovering a point shows a tooltip.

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
`rows` and `columns` (for tables), `items` (for a rule list), `threshold`
(for a chart), `tone`, `color`. A patch never rerenders
components whose `id` is missing from `updates`. `reload: True` asks the host
to call `ui()` again and replace the tree; a `ui` in the same result only
applies when the tool has no `ui()` to re-read. If a tool has no `ui()` or
returns `None`, the default result and preview panel stays. If `ui_event` is
missing, the host calls `run_action(key)` instead.

## MACROS

Optional. A dict of named sequences of commands a tool offers as one button,
one console line and one palette entry:

```python
MACROS = {
    "publish": [{"name": "preview"}, {"name": "run"}],
    "tidy": ["clean"],
}
```

A step is a command name, a `(name, args)` tuple or a dict with `name`,
optional `args` and `only_on_success` (default `True`). Each step is written
to the tool's console; the macro stops at the first failing step unless it is
marked `only_on_success: False`. A macro cannot call itself and runs on the
same enabled check as any other command. A `button` whose `action` names a
macro runs it too.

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
