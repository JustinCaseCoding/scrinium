"""The shared command registry every tool UI, console line and palette reads.

A tool declares its commands in one place: ``COMMANDS = {"run": (fn, help)}``.
Scrinium adds the commands every tool has (preview, run, undo, history). A
button, the console input and the command palette all resolve to the same
entry, so no command exists without a name and every named command has one
entry. Dangerous commands (launch, delete, overwrite) are marked and need an
inline confirmation before they run.
"""

from __future__ import annotations

from dataclasses import dataclass, field

COMMAND_LIMIT = 64
NAME_LIMIT = 64
HELP_LIMIT = 200
ARG_LIMIT = 24

DANGEROUS_WORDS = ("launch", "delete", "remove", "drop", "overwrite",
                   "truncate", "purge", "reset", "uninstall")

BUILTIN_HELP = {
    "run": ("Run the tool", "Werkzeug starten"),
    "preview": ("Show what would happen", "Zeigen, was passieren würde"),
    "rules": ("List the rules", "Die Regeln auflisten"),
    "history": ("Show the last results", "Die letzten Ergebnisse zeigen"),
    "undo": ("Undo the last run", "Den letzten Lauf rückgängig machen"),
    "help": ("List the commands", "Die Befehle auflisten"),
}


@dataclass
class Command:
    """One entry of the registry: what it is called, how it runs, if it is risky."""

    name: str
    label: str = ""
    help_en: str = ""
    help_de: str = ""
    args: list = field(default_factory=list)
    dangerous: bool = False
    source: str = "tool"
    macro: list = field(default_factory=list)

    def help(self, lang: str = "en") -> str:
        if lang == "de":
            return self.help_de or self.help_en
        return self.help_en or self.help_de

    def as_dict(self, lang: str = "en") -> dict:
        return {"name": self.name, "label": self.label or self.name,
                "help": self.help(lang), "args": list(self.args),
                "dangerous": self.dangerous, "source": self.source}


def clean_name(value) -> str:
    word = str(value or "").strip()
    if not word or len(word) > NAME_LIMIT:
        return ""
    if not word.replace("_", "").replace("-", "").isalnum():
        return ""
    return word


def is_dangerous(name: str, label: str = "") -> bool:
    """True when a command name or label promises to change files in place."""
    text = (str(name or "") + " " + str(label or "")).lower()
    return any(word in text for word in DANGEROUS_WORDS)


def _help_pair(spec) -> tuple[str, str]:
    """A help string, or an (english, german) pair, from one declaration."""
    if isinstance(spec, (list, tuple)):
        parts = [str(item)[:HELP_LIMIT] for item in list(spec)[:2]]
        if not parts:
            return "", ""
        return parts[0], parts[1] if len(parts) > 1 else parts[0]
    text = str(spec or "")[:HELP_LIMIT]
    return text, text


def _args(spec) -> list:
    if not isinstance(spec, (list, tuple)):
        return []
    rows = []
    for item in list(spec)[:ARG_LIMIT]:
        if isinstance(item, dict):
            value = str(item.get("value", "")).strip()
            label = str(item.get("label", value)).strip()
        else:
            value = str(item).strip()
            label = value
        if value and len(value) <= 80:
            rows.append({"value": value[:80], "label": label[:80]})
    return rows


def _declared(module) -> dict:
    """The tool's own COMMANDS table as name -> spec."""
    table = getattr(module, "COMMANDS", None)
    if not isinstance(table, dict):
        return {}
    rows = {}
    for name, spec in list(table.items())[:COMMAND_LIMIT]:
        key = clean_name(name)
        if key:
            rows[key] = spec
    return rows


def declared_macros(module) -> dict:
    """The tool's own MACROS table as name -> list of steps.

    A macro is a sequence of commands: ``{"publish": [{"name": "preview"},
    {"name": "run", "only_on_success": True}]}``. A step is a name, a dict
    with name and optional args/only_on_success, or a tuple of
    ``(name, args)``. Each step is written to the tool's console in order.
    """
    table = getattr(module, "MACROS", None)
    if not isinstance(table, dict):
        return {}
    rows = {}
    for name, steps in list(table.items())[:COMMAND_LIMIT]:
        key = clean_name(name)
        if not key:
            continue
        cleaned = _macro_steps(steps)
        if cleaned:
            rows[key] = cleaned
    return rows


def _macro_steps(steps) -> list[dict]:
    if not isinstance(steps, (list, tuple)):
        return []
    rows = []
    for step in list(steps)[:24]:
        if isinstance(step, str):
            name = clean_name(step)
            if name:
                rows.append({"name": name, "args": [], "only_on_success": True})
            continue
        if isinstance(step, (list, tuple)) and step:
            name = clean_name(step[0])
            args = [str(a) for a in (step[1] if len(step) > 1 and isinstance(step[1], (list, tuple)) else [])][:24]
            if name:
                rows.append({"name": name, "args": args, "only_on_success": True})
            continue
        if isinstance(step, dict):
            name = clean_name(step.get("name"))
            if not name:
                continue
            rows.append({"name": name,
                         "args": [str(a) for a in (step.get("args") or [])][:24],
                         "only_on_success": step.get("only_on_success", True) is not False})
    return rows


def _entry_from(name: str, spec, module, lang: str) -> Command | None:
    fn = None
    help_en = help_de = ""
    args: list = []
    label = ""
    dangerous = None
    if isinstance(spec, (list, tuple)) and spec:
        fn = spec[0]
        if len(spec) > 1:
            help_en, help_de = _help_pair(spec[1])
        if len(spec) > 2:
            args = _args(spec[2])
        if len(spec) > 3 and isinstance(spec[3], dict):
            extra = spec[3]
            label = str(extra.get("label") or "")
            if "dangerous" in extra:
                dangerous = bool(extra.get("dangerous"))
    elif isinstance(spec, dict):
        fn = spec.get("fn") or spec.get("action") or spec.get("call")
        help_en, help_de = _help_pair(spec.get("help") or spec.get("help_en") or "")
        args = _args(spec.get("args") or spec.get("suggestions"))
        label = str(spec.get("label") or "")
        if "dangerous" in spec:
            dangerous = bool(spec.get("dangerous"))
    else:
        fn = spec
    if not callable(fn):
        # a command may still be reachable through ui_event/run_action
        if getattr(module, "ui_event", None) is None \
                and getattr(module, "run_action", None) is None:
            return None
    elif not label:
        doc = (getattr(fn, "__doc__", "") or "").strip().splitlines()
        if doc:
            help_en = help_en or doc[0][:HELP_LIMIT]
    if not help_en:
        pair = BUILTIN_HELP.get(name)
        if pair:
            help_en, help_de = pair
    risky = dangerous if dangerous is not None else is_dangerous(name, label)
    return Command(name=name, label=label or name, help_en=help_en,
                   help_de=help_de, args=args, dangerous=risky, source="tool")


def for_tool(tool, lang: str = "en") -> list[dict]:
    """Every command one tool offers: its own plus the shared built-ins."""
    module = getattr(tool, "module", None)
    if module is None:
        return []
    own = _declared(module)
    seen = set(own)
    rows: list[Command] = []
    for name, spec in own.items():
        entry = _entry_from(name, spec, module, "tool")
        if entry is not None:
            rows.append(entry)
    for name, steps in declared_macros(module).items():
        if name in seen:
            continue
        seen.add(name)
        entry = Command(name=name, label=name,
                        help_en=f"Run {len(steps)} commands in order",
                        help_de=f"{len(steps)} Befehle nacheinander ausführen",
                        args=[], dangerous=False, source="tool")
        entry.macro = steps
        rows.append(entry)
    for name, pair in BUILTIN_HELP.items():
        if name in seen:
            continue
        if name == "run" and not callable(getattr(module, "start", None)):
            continue
        if name == "preview" and not callable(getattr(module, "preview", None)):
            continue
        if name == "undo" and not callable(getattr(module, "run_action", None)):
            continue
        rows.append(Command(name=name, label=name, help_en=pair[0],
                            help_de=pair[1], dangerous=is_dangerous(name),
                            source="scrinium"))
    out = []
    for entry in rows:
        row = entry.as_dict(lang)
        if getattr(entry, "macro", None):
            row["macro"] = list(entry.macro)
        out.append(row)
    return out
