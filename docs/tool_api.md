# Tool api

Scrinium is a host. A tool is one folder with an `__init__.py`; the host
loads it, asks it `check()`, calls `start()` and shows what comes back.
Nothing else is required, and nothing else is allowed: no imports from
the host beyond `scrinium.texts`.

## Where a tool lives

| place | who puts it there |
| --- | --- |
| `tools/<id>/` | bundled with Scrinium |
| `<config dir>/tools/<id>/` | installed from the catalogue, or added by hand |

The folder name is the id, case does not matter. A leading underscore is
dropped, so `tools/_downloadsorter` has the id `downloadsorter`.

## The module

```python
NAME = "Download Sorter"   # optional, shown in the window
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
    "text": "Sorted 12 files.",      # required, non-empty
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

The code is english, the display is not. A tool asks the host:

```python
def say(key: str, **tokens) -> str:
    from scrinium import texts
    return texts.say(key, **tokens)

say("downloadsorter.done", count=12)
```

Every key lives in `scrinium/language/en.py` and `de.py`, prefixed with
the tool id, and both files carry the same keys - a test enforces it.
German exists only inside `de.py`; identifiers, keys and comments in the
code stay english and lowercase.

## The catalogue

`SCR_index` is a json catalog of tool repos:

```json
{"tools": [{"id": "downloadsorter", "name": "Download Sorter",
            "repo": "owner/repo", "asset": "tool.zip"}]}
```

Install accepts the id, the full `owner/repo` or only the repo name, in
any case. The host reads the latest release of `repo`, downloads `asset`
and unpacks it into `<config dir>/tools/`. Packages are checked for
escaping paths, for `tool.json`, `__init__.py` and for the fields `id`,
`name` and `version` in `tool.json` before anything is written.

## Checklist for a new tool

- folder `tools/_<id>/` with `__init__.py` and `tool.json`
- `NAME` set, `start()` returning a dict with a non-empty english `text`
- keys `<id>.*` in both language files, no german anywhere else
- `preview()` if a dry run makes sense
- a test that runs `start()` against a temp folder
