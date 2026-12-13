
from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field

from . import categories as cat_mod
from . import i18n

TEMP_SUFFIXES = (
    ".crdownload", ".part", ".partial", ".tmp", ".temp", ".download",
    ".!ut", ".opdownload", ".filepart", ".bkp", ".downloads",
)
TEMP_PREFIXES = (".~", "~$")
CHROME_TMP_PREFIX = ".com.google.chrome."
EDGE_TMP_RE = re.compile(r"^[A-Za-z0-9]{20,}(\s|$)")
INCOMPLETE_RE = re.compile(r"\.(crdownload|part|partial|download|tmp[a-z0-9]{0,4})$", re.I)

NEVER_MOVE_STEMS = {
    "desktop", "start menu", "startmenu", "public desktop",
}
NEVER_MOVE_NAMES = {
    "desktop.ini", "thumbs.db", ".ds_store", "thumbs.db:encryptable",
    "$recycle.bin", "system volume information",
}
NEVER_MOVE_EXT = {
    "lnk", "url", "tmp", "log", "ini", "dat", "db", "lock", "sys", "dll",
}


@dataclass(frozen=True)
class Rule:

    kind: str
    value: str
    target: str
    case_sensitive: bool = False

    def describe(self, lang: str = "en") -> str:
        if self.kind == "ext":
            return f"*.{self.value} → {self.target}"
        if self.kind == "extglob":
            return f"{self.value} → {self.target}"
        return i18n.t("rule.name_to", value=_bold(self.value), target=self.target)

    def matches(self, filename: str) -> bool:
        name = filename if self.case_sensitive else filename.lower()
        val = self.value if self.case_sensitive else self.value.lower()
        if self.kind == "ext":
            return name.endswith("." + val)
        if self.kind == "extglob":
            return fnmatch.fnmatch(name, val.lower())
        return fnmatch.fnmatch(name, val.lower())


def _bold(text: str) -> str:
    return f"»{text}«"


@dataclass
class Classification:

    category: str | None
    reason: str = ""
    source: str = "builtin"
    skip: bool = False
    stable: bool = True
    age_s: float = 0.0


def suffix_of(name: str) -> str:
    low = name.lower()
    for suf in TEMP_SUFFIXES:
        if low.endswith(suf) and len(low) > len(suf):
            return suf
    return ""


def looks_temporary(name: str) -> bool:
    low = name.lower()
    if suffix_of(low):
        return True
    for pre in TEMP_PREFIXES:
        if low.startswith(pre):
            return True
    if low.startswith(CHROME_TMP_PREFIX):
        return True
    if INCOMPLETE_RE.search(low):
        return True
    if not os.path.splitext(low)[1] and EDGE_TMP_RE.match(low):
        return True
    return False


def looks_locked(name: str) -> bool:
    low = name.lower()
    return low.startswith(("~$", ".~")) or low.endswith(".lock")


def is_protected(name: str) -> bool:
    low = name.lower()
    if low in NEVER_MOVE_NAMES:
        return True
    stem = os.path.splitext(low)[0].strip()
    if stem in NEVER_MOVE_STEMS:
        return True
    ext = os.path.splitext(low)[1].lstrip(".")
    if ext in ("lnk", "url", "sys", "dll", "ini", "dat"):
        return True
    return False


def is_stable(path: str, now_ts: float, min_age_s: float,
              lang: str = "en") -> tuple[bool, str]:
    tr = i18n.T(lang)
    name = os.path.basename(path)
    if looks_temporary(name):
        return False, tr("rule.incomplete")
    if looks_locked(name):
        return False, tr("rule.locked")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return False, tr("rule.not_readable")
    age = max(0.0, now_ts - mtime)
    if age < min_age_s:
        return False, tr("rule.too_new", age=int(age), min=int(min_age_s))
    return True, tr("rule.settled", age=int(age))


def normalize_ext(value: str) -> str:
    v = str(value or "").strip().lower().lstrip("*").lstrip(".").strip()
    return v


@dataclass
class Resolver:

    rules: list[Rule] = field(default_factory=list)
    custom_ext: dict[str, str] = field(default_factory=dict)
    disabled: set[str] = field(default_factory=set)
    use_patterns: bool = True
    lang: str = "en"
    _glob: list[Rule] = field(default_factory=list, repr=False)
    _plain: list[Rule] = field(default_factory=list, repr=False)

    @classmethod
    def from_config(cls, cfg: dict, lang: str = "en") -> "Resolver":
        rules: list[Rule] = []
        for entry in cfg.get("rules", []) or []:
            try:
                kind = entry.get("kind") or "pattern"
                value = str(entry.get("value") or "").strip()
                target = str(entry.get("target") or "").strip()
            except AttributeError:
                continue
            if not value or not target:
                continue
            if kind == "ext":
                value = normalize_ext(value)
                if not value:
                    continue
            rules.append(Rule(kind, value, target, bool(entry.get("case"))))

        custom_ext: dict[str, str] = {}
        for entry in cfg.get("custom_ext", []) or []:
            try:
                ext = normalize_ext(entry.get("ext"))
                target = str(entry.get("to") or "").strip()
            except AttributeError:
                continue
            if ext and target:
                custom_ext[ext] = target

        disabled = {str(k) for k in (cfg.get("disabled_categories") or [])}
        return cls(
            rules=rules,
            custom_ext=custom_ext,
            disabled=disabled,
            use_patterns=bool(cfg.get("use_patterns", True)),
            lang=lang,
        )

    def __post_init__(self) -> None:
        self._glob = [r for r in self.rules if r.kind == "pattern"]
        self._plain = [r for r in self.rules if r.kind == "extglob"]
        for r in self.rules:
            if r.kind == "ext":
                self._plain.insert(0, r)

    def is_enabled(self, key: str) -> bool:
        return key not in self.disabled

    def category_of(self, filename: str) -> tuple[str | None, str, str, bool]:
        tr = i18n.T(self.lang)
        if self.use_patterns:
            for rule in self._glob:
                if rule.matches(filename):
                    if rule.target == "!skip":
                        return None, "pattern", tr("rule.custom_rule", value=rule.value), True
                    return (rule.target, "pattern",
                            tr("rule.name_matches", value=rule.value), False)
        for rule in self._plain:
            if rule.matches(filename):
                if rule.target == "!skip":
                    return None, "ext", tr("rule.rule_ext", value=rule.value), True
                return (rule.target, "ext",
                        tr("rule.own_extension", value=rule.value), False)

        ext = os.path.splitext(filename)[1].lstrip(".").lower()
        if ext and ext in self.custom_ext:
            target = self.custom_ext[ext]
            if target == "!skip":
                return None, "custom_ext", tr("rule.own_extension", value=ext), True
            return (target, "custom_ext",
                    tr("rule.own_extension", value=ext), False)

        if ext:
            key = cat_mod.EXT_MAP.get(ext)
            if key:
                if not self.is_enabled(key):
                    return (None, "builtin",
                            tr("rule.label_off",
                               label=cat_mod.label(key, self.lang)), False)
                return key, "builtin", tr("rule.extension", ext=ext), False

        low = filename.lower()
        for cat in cat_mod.CATEGORIES:
            for hint in cat.name_hints:
                if hint in low and self.is_enabled(cat.key):
                    return cat.key, "hint", tr("rule.name_contains", hint=hint), False
        return None, "none", tr("rule.no_rule"), False

    def classify(self, filename: str) -> Classification:
        if is_protected(filename):
            return Classification(None, i18n.T(self.lang)("rule.protected"),
                                  "protected", skip=True)
        key, source, reason, skip = self.category_of(filename)
        if skip:
            return Classification(None, reason, source, skip=True)
        if key and not self.is_enabled(key):
            return Classification(None, reason, source, skip=True)
        return Classification(key, reason, source)
