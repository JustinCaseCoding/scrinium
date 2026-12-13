
from __future__ import annotations

import argparse
import json
import os
import sys


def _force_utf8_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is None:
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


_FOLD = {
    "✓": "OK", "✖": "X", "⚡": "*", "⚙": "", "✅": "OK",
    "📥": "", "🤖": "", "📁": "", "🎨": "", "📋": "", "📂": "",
    "⏭": "-", "↩": "<-", "ⓘ": "i", "🔍": "", "🔁": "",
    "→": "->", "–": "-", "—": "-", "…": "...", "·": "-",
    "•": "*", "»": '"', "«": '"',
}


def _ascii_safe(text: str) -> str:
    for src, dst in _FOLD.items():
        text = text.replace(src, dst)
    return text.encode("cp1252", "replace").decode("cp1252")


def out(text: str = "") -> None:
    line = _ascii_safe(str(text)) + "\n"
    try:
        sys.stdout.write(line)
        sys.stdout.flush()
    except (UnicodeEncodeError, ValueError, OSError):
        try:
            sys.stdout.write(line.encode("ascii", "replace").decode("ascii"))
            sys.stdout.flush()
        except Exception:
            pass


def err_out(text: str = "") -> None:
    try:
        sys.stderr.write(_ascii_safe(str(text)) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


_force_utf8_stdio()

from . import categories as cat_mod
from . import commands
from . import config as cfg_mod
from . import engine, history
from . import rules as rules_mod
from . import i18n
from .util import human_size, ts_iso

MAX_PRINT = 500


def _wanted_lang(argv: list[str], cfg: dict) -> str:
    """Language before the parser runs, so --help shows the right words."""
    for i, word in enumerate(argv):
        if word == "--lang" and i + 1 < len(argv):
            return argv[i + 1]
        if word.startswith("--lang="):
            return word.split("=", 1)[1]
    return str(cfg.get("lang") or "en")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scrinium",
        description=i18n.t("cli.description"),
        epilog=i18n.t("cli.epilog", names=", ".join(commands.NAMES)),
    )
    p.add_argument("--once", action="store_true",
                   help=i18n.t("cli.once"))
    p.add_argument("--dry-run", action="store_true",
                   help=i18n.t("cli.dry_run"))
    p.add_argument("--source", "-s", metavar="DIR",
                   help=i18n.t("cli.source"))
    p.add_argument("--lang", choices=("de", "en"),
                   help=i18n.t("cli.lang"))
    p.add_argument("--min-age", type=int, metavar="SEC",
                   help=i18n.t("cli.min_age"))
    p.add_argument("--recursive", action="store_true",
                   help=i18n.t("cli.recursive"))
    p.add_argument("--collide", choices=engine.COLLIDE_POLICIES,
                   help=i18n.t("cli.collide"))
    p.add_argument("--category", "-c", metavar="KEY", action="append",
                   help=i18n.t("cli.category"))
    p.add_argument("--json", action="store_true", dest="as_json",
                   help=i18n.t("cli.json"))
    p.add_argument("--history", action="store_true",
                   help=i18n.t("cli.history"))
    p.add_argument("--undo", metavar="RUN_ID",
                   help=i18n.t("cli.undo"))
    p.add_argument("--stats", action="store_true",
                   help=i18n.t("cli.stats"))
    p.add_argument("--check-update", action="store_true", dest="check_update",
                   help=i18n.t("cli.check_update"))
    p.add_argument("--version", "-V", action="store_true",
                   help=i18n.t("cli.version"))
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cfg = cfg_mod.load_config()
    lang = _wanted_lang(argv, cfg)
    i18n.set_lang(lang)
    if argv and argv[0] in commands.NAMES:
        return commands.dispatch(argv)
    if argv and not argv[0].startswith("-"):
        err_out(i18n.t("console.unknown_command", name=argv[0]))
        err_out(i18n.t("console.command_hint"))
        return 2
    args = build_parser().parse_args(argv)
    from . import VERSION

    if args.version:
        out(f"Scrinium {VERSION}")
        return 0

    lang = args.lang or lang
    i18n.set_lang(lang)
    T = i18n.T(lang)
    hist = history.History(cfg_mod.cfg_dir())

    if args.history:
        entries = hist.latest(20)
        if args.as_json:
            out(json.dumps([e.to_dict() for e in entries], indent=2,
                             ensure_ascii=False))
            return 0
        if not entries:
            out(T("history_empty"))
            return 0
        out(f"{T('history_runs')}: {len(entries)}")
        for e in entries:
            flag = T("flag_undone") if e.undone else ""
            out(f"  {e.run_id}  {e.when_h}  {e.count:>5} {T('unit_files')}  "
                  f"{e.bytes_h:>9}  {e.trigger}{flag}")
        return 0

    if args.undo:
        n, errs = hist.undo(args.undo)
        if args.as_json:
            out(json.dumps({"restored": n, "errors": errs}, indent=2,
                             ensure_ascii=False))
            return 0 if n else 1
        out(T("history_undo_done", count=n))
        for e in errs:
            err_out(f"  ! {e}")
        return 0 if n else 1

    if args.check_update:
        from . import updater

        info = updater.check_for_update(cfg_mod.cfg_dir(), force=True)
        if args.as_json:
            out(json.dumps(info, indent=2, ensure_ascii=False))
        else:
            out(updater.describe(info, lang))
            if info.get("available") and info.get("url"):
                out(f"  {info['url']}")
        return 0 if not info.get("available") else 2

    if args.stats:
        s = hist.stats()
        if args.as_json:
            out(json.dumps(s, indent=2, ensure_ascii=False))
            return 0
        out(f"Scrinium {VERSION} - {ts_iso()}")
        out(f"  {T('history_runs')}:    {s['runs']}")
        out(f"  {T('history_files')}:   {s['moves']}")
        out(f"  {T('history_volume')}:  {s['bytes_h']}")
        return 0

    source = args.source or cfg.get("dl")
    if not source or not os.path.isdir(source):
        err_out(T("dl_missing", dir=source or "?"))
        return 2

    targets = cfg_mod.target_dirs(cfg, lang, source_dir=source)
    only = set(args.category or []) or None
    if only:
        unknown = [k for k in only if not cat_mod.get(k)]
        if unknown:
            err_out(T("unknown_category", names=", ".join(sorted(unknown))))
            return 2

    resolver = rules_mod.Resolver.from_config(cfg, lang)
    if only:
        resolver.disabled = set(resolver.disabled) | {
            k for k in cat_mod.BY_KEY if k not in only
        }

    min_age = args.min_age if args.min_age is not None else int(cfg.get("min_age_s", 30))
    collide = args.collide or cfg.get("collide", engine.COLLIDE_RENAME)

    plan = engine.plan(
        source, targets, resolver,
        min_age_s=min_age,
        collide=collide,
        lang=lang,
        recursive=args.recursive or bool(cfg.get("recursive")),
    )

    if plan.errors and not plan.moves:
        for e in plan.errors:
            err_out(f"! {e}")
        return 2

    if args.dry_run:
        if args.as_json:
            out(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False))
            return 0
        out(f"[{ts_iso()}] {plan.summary(lang)}")
        _print_plan(plan, lang)
        return 0

    result = engine.apply(plan)
    entry = hist.record(plan, result, "cli")

    if args.as_json:
        out(json.dumps({
            "run_id": entry.run_id,
            "moved": len(result.moved),
            "bytes": result.bytes_moved,
            "failed": [{"file": os.path.basename(s), "error": e}
                       for s, e in result.failed],
            "skipped": len(plan.skipped),
        }, indent=2, ensure_ascii=False))
        return 0 if not result.failed else 1

    out(T("run_id_label", id=entry.run_id))
    out(T("status_done", count=len(result.moved), size=human_size(result.bytes_moved)))
    for item in result.moved[:MAX_PRINT]:
        arrow = f" -> {item.new_name}" if item.renamed else ""
        out(f"  {item.label:<18} {item.name}{arrow}  ({item.size_h})")
    if len(result.moved) > MAX_PRINT:
        out(T("more_files", count=len(result.moved) - MAX_PRINT))
    for src, err in result.failed:
        err_out(f"  ! {os.path.basename(src)}: {err}")
    out(T("undo_hint", id=entry.run_id))
    return 0 if not result.failed else 1


def _print_plan(plan: engine.Plan, lang: str) -> None:
    T = i18n.T(lang)
    for key, count, size in plan.count_by_category:
        out(f"  {cat_mod.label(key, lang):<18} {count:>5}  {human_size(size):>9}")
    out()
    for item in plan.moves[:MAX_PRINT]:
        arrow = f" -> {item.new_name}" if item.renamed else ""
        out(f"  {item.label:<18} {item.name}{arrow}  ({item.size_h})")
    if len(plan.moves) > MAX_PRINT:
        out(T("more_files", count=len(plan.moves) - MAX_PRINT))
    if plan.skipped:
        out(T("plan_skipped_head", count=len(plan.skipped)))
        for s in plan.skipped[:MAX_PRINT]:
            out(f"    {s.name:<45} {s.reason}")
        if len(plan.skipped) > MAX_PRINT:
            out("    " + T("more_files", count=len(plan.skipped) - MAX_PRINT).lstrip())


def _close_stdout() -> None:
    """A closed pipe (scrinium commands | head) must not end in a traceback."""
    try:
        sys.stdout.flush()
    except (BrokenPipeError, ValueError):
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)


def run_cli(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except KeyboardInterrupt:
        return 130
    finally:
        _close_stdout()


if __name__ == "__main__":
    sys.exit(run_cli())