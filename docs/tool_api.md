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

## The module

```python
NAME = "My Tool"           # optional, shown in the window
BETA = False               # optional, marks the tool as beta

def check() -> tuple[bool, str]: ...
def start() -> dict: ...
def preview() -> dict: ...        # optional
def run_action(key: str) -> dict: ...  # optional, for the buttons of the last result
```

Every one of them is optional except `start`. A tool may ship helpers in
subfolders (`logic/`, `ui/`, ...); the host puts the tool folder on
`sys.path` before importing, so `from logic.rules import ...` works.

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
- A crash becomes `error.crashed` with the last traceback line.

When the user presses an action button the host calls
`run_action(key)` with the key from that pair and replaces the result
with whatever comes back. The same dict rules apply.

## preview()

Optional. Called before a run to show what would happen:

```python
{"files": [{"name": "a.pdf", "target": "Docs", "reason": "", "size": 1200}],
 "checked": 1, "moved": 1, "skipped": 0}
```

`reason` is shown when the file will not be touched. Missing or broken
`preview` only empties the panel, it never blocks a run.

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
            "repo": "owner/repo", "asset": "example.tool"}]}
```

Install accepts the id, the full `owner/repo` or only the repo name, in
any case. The host reads the latest release of `repo`, downloads `asset`
and unpacks it into `<config dir>/tools/`. Packages are checked for
escaping paths, for `tool.json`, `__init__.py` and for the fields `id`,
`name` and `version` in `tool.json` before anything is written.

## Checklist for a new tool

- a repo that ships `<id>.tool` as its release asset
- `tool.json` with `id`, `name` and `version`
- `NAME` set, `start()` returning a dict with a non-empty english `text`
- `language/en.py` and `language/de.py` with the same `<id>.*` keys
- every visible text as `<id>.*` key, german only in `de.py`
- `preview()` if a dry run makes sense
- a test that runs `start()` against a temp folder
