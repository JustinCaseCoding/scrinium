"""`scrinium run`: start one tool or every enabled one."""

from __future__ import annotations

import json
import logging
import sys
from . import parsers
from .. import runner
from .. import settings as settings_mod

from ..i18n import t
from .output import _plural, err_out, out
from .shared import _one_line, _resolve_installed, _tool_id, own_entries

LOG = logging.getLogger(__name__)


def _progress_line(tool_id: str, done, total) -> None:
    """One step on stderr, so --json on stdout stays machine readable."""
    try:
        sys.stderr.write(f"  {tool_id} {done}/{total}\n")
        sys.stderr.flush()
    except Exception:
        LOG.exception("console progress output failed")


def _ask_disabled(tool_id: str) -> bool:
    if not sys.stdin.isatty():
        return False
    print(t("console.disabled_question", id=tool_id), end=" ", flush=True)
    try:
        answer = input().strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer in ("y", "yes", "j", "ja")



def run_main(argv: list[str]) -> int:
    p = parsers.parser(
        prog="scrinium run",
        description="Run one tool or every enabled tool.",
        epilog="run dry            show what every enabled tool would do\n"
               "        run <id>           run one tool\n"
               "        run dry <id>       preview one tool",
    )
    p.add_argument("words", nargs="*", metavar="[dry] [ID] [action=KEY]")
    p.add_argument("--force", action="store_true",
                   help="run a disabled tool without asking")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    dry = False
    tool_id = ""
    pairs: dict = {}
    for word in args.words:
        word = str(word)
        if word in ("dry", "--dry", "--dry-run"):
            dry = True
            continue
        if "=" in word:
            key, _sep, raw = word.partition("=")
            pairs[key.strip()] = raw
            continue
        if tool_id:
            err_out(t("console.one_tool_at_a_time", first=tool_id, second=word))
            return 2
        tool_id = word

    cfg = settings_mod.Settings.load()

    if tool_id:
        entry = _resolve_installed(cfg, tool_id)
        if entry is None:
            err_out(t("console.not_installed", id=tool_id))
            return 2
        picks = [entry]
        if not cfg.tool_is_enabled(_tool_id(entry)) and not args.force:
            if args.as_json:
                out(json.dumps({"dry": dry, "error": "disabled", "id": tool_id},
                               indent=2, ensure_ascii=False))
                return 2
            if not _ask_disabled(tool_id):
                err_out(t("console.disabled_refused", id=tool_id))
                err_out(t("console.force_hint"))
                return 2
    else:
        picks = [e for e in own_entries(cfg) if cfg.tool_is_enabled(_tool_id(e))]
        if not picks:
            err_out(t("console.no_enabled_tools"))
            err_out(t("console.see_catalog"))
            return 1

    plan = []
    problems = []
    for entry in picks:
        name = _tool_id(entry)
        tool = runner.load(name)
        if tool is None:
            problems.append({"id": name, "error": "tool folder is gone"})
            continue
        pending = dict(pairs)
        action, call_args = "start", []
        if "action" in pending:
            action, call_args = "run_action", [str(pending.pop("action"))]
        elif dry and runner.supports(tool, "preview"):
            action = "preview"
        if dry and action == "run_action":
            problems.append({"id": name, "error": "dry mode does not execute actions"})
            continue
        if dry and action == "start" and not runner.supports(tool, "preview"):
            continue
        if not runner.supports(tool, action):
            problems.append({"id": name, "error": f"tool has no {action}()"})
            continue
        schema = runner.declared_settings(tool)
        typed, _words, bad = runner.parse_words(
            [f"{k}={v}" for k, v in pending.items()], schema)
        if bad:
            key, item = sorted(bad.items())[0]
            problems.append({"id": name,
                             "error": t("console.value_kind", key=key,
                                        kind=item["kind"], value=item["value"])})
            continue
        pending = typed
        kwargs = {}
        start = action == "start"
        if start or runner.takes_kwargs(tool, action):
            if start:
                kwargs = runner.start_kwargs(tool, name)
            else:
                kwargs = runner.call_kwargs(tool, name)
            kwargs.update({k: pending.pop(k) for k in list(pending)
                           if k in schema})
        if pending:
            problems.append({"id": name,
                             "error": "unknown setting: "
                                      + ", ".join(sorted(pending))})
            continue
        plan.append((name, tool, action, call_args, kwargs))

    if problems:
        if args.as_json:
            out(json.dumps({"dry": dry, "error": "bad_request",
                            "problems": problems},
                           indent=2, ensure_ascii=False))
        else:
            for item in problems:
                err_out(t("console.run_error", id=item["id"], error=item["error"]))
        return 2

    results = []
    code = 0
    if not args.as_json:
        head = t("console.run_dry_head" if dry else "console.run_head")
        out(t("console.run_count", head=head, count=_plural(len(plan))))
        out()

    for name, tool, action, call_args, kwargs in plan:
        if args.as_json:
            result = runner.call(tool, action, call_args, kwargs, dry=dry)
        else:
            def progress(done, total, _name=name):
                _progress_line(_name, done, total)

            result = runner.call(tool, action, call_args, kwargs, dry=dry,
                                 progress=progress)
        good = bool(result.get("ok"))
        text = _one_line(runner.describe(result))
        pairs_out = [{"label": label, "key": key}
                     for label, key in runner.actions(result)]
        results.append({"id": name, "action": action, "ok": good,
                        "text": text, "actions": pairs_out})
        if isinstance(result.get("trace"), str) and result["trace"]:
            results[-1]["trace"] = result["trace"]
        if not good and code == 0:
            code = 1
        if not args.as_json:
            status_word = t("console.status_ok" if good else "console.status_failed")
            out(f"  {name:<20} {status_word:<8} {text}")
            for item in pairs_out:
                out(f"  {'':<20} {'':<8} [{item['key']}] {item['label']}")

    if args.as_json:
        out(json.dumps({"dry": dry, "tools": results},
                       indent=2, ensure_ascii=False))
    return code
