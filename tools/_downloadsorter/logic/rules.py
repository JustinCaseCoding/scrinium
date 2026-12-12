from __future__ import annotations
import os
import sys
import time
from dataclasses import dataclass, field
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

@dataclass(frozen=True)
class Category:
    name: str
    folder: str
    exts: tuple

CATEGORIES: tuple = (
    Category("Bilder", "Bilder",
             ("jpg", "jpeg", "png", "gif", "bmp", "webp", "svg", "tif", "tiff",
              "heic", "avif", "ico", "raw", "cr2", "nef", "arw", "dng")),
    Category("Videos", "Videos",
             ("mp4", "mkv", "avi", "mov", "wmv", "flv", "webm", "mpeg", "mpg",
              "m4v", "3gp", "vob", "mts", "m2ts")),
    Category("Musik", "Musik",
             ("mp3", "wav", "flac", "aac", "ogg", "m4a", "opus", "wma", "alac")),
    Category("Dokumente", "Dokumente",
             ("pdf", "doc", "docx", "odt", "rtf", "txt", "md", "xls", "xlsx",
              "ppt", "pptx", "csv", "pages")),
    Category("Archive", "Archive",
             ("zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "cab")),
    Category("Programme", "Programme",
             ("exe", "msi", "bat", "cmd", "ps1", "apk", "deb", "rpm", "jar")),
    Category("Code", "Code",
             ("py", "js", "ts", "html", "css", "json", "yaml", "yml", "toml",
              "c", "cpp", "h", "java", "go", "rs", "php", "rb", "sh")),
    Category("Schriften", "Schriften",
             ("ttf", "otf", "woff", "woff2", "eot")),
)

EXT_TO_CATEGORY: dict = {}
for _cat in CATEGORIES:
    for _ext in _cat.exts:
        EXT_TO_CATEGORY.setdefault(_ext, _cat)

INCOMPLETE = (".crdownload", ".part", ".partial", ".tmp", ".download", ".opdownload")
PROTECTED = ("desktop.ini", "thumbs.db", ".ds_store")

@dataclass
class FilePlan:
    src: str
    dst: str
    category: str
    size: int
    renamed: bool = False

@dataclass
class Plan:
    folder: str
    files: list = field(default_factory=list)
    skipped: list = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.files)

    @property
    def bytes(self) -> int:
        return sum(d.size for d in self.files)

@dataclass
class Run:
    run_id: str
    when: float
    moved: list = field(default_factory=list)
    error: str = ""


def settings():
    try:
        from scrinium import settings as settings_mod
        return settings_mod.Settings.load()
    except Exception:
        @dataclass
        class _Defaults:
            downloads_folder: str = os.path.join(os.path.expanduser("~"), "Downloads")
            downloads_min_age: int = 30
            downloads_on_new_files: bool = True
        return _Defaults()


def category_for(filename: str):
    if filename.lower() in PROTECTED:
        return None
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext:
        return EXT_TO_CATEGORY.get(ext)
    if "screenshot" in filename.lower() or "bildschirmfoto" in filename.lower():
        return CATEGORIES[0]
    return None


def is_incomplete(filename: str) -> bool:
    low = filename.lower()
    return any(low.endswith(u) for u in INCOMPLETE)


def is_too_new(path: str, min_age: int) -> tuple:
    try:
        age = time.time() - os.path.getmtime(path)
    except OSError:
        return False, "nicht lesbar"
    if age < min_age:
        return False, f"zu neu ({int(age)}s)"
    return True, ""


def check_folder(folder: str) -> tuple:
    if not folder:
        return False, "kein Ordner eingestellt"
    if not os.path.isdir(folder):
        return False, f"Ordner nicht gefunden: {folder}"
    if not os.access(folder, os.W_OK):
        return False, f"Kein Schreibzugriff: {folder}"
    return True, ""


def plan_folder(folder: str, cfg=None) -> Plan | None:
    cfg = cfg or settings()
    min_age = getattr(cfg, "downloads_min_age", 30)
    plan = Plan(folder=folder)
    if not folder or not os.path.isdir(folder):
        return plan
    try:
        names = sorted(os.listdir(folder))
    except OSError as exc:
        plan.skipped.append(("(folder)", str(exc)))
        return plan
    taken: set = set()
    for name in names:
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        if is_incomplete(name):
            plan.skipped.append((name, "Download laeuft noch"))
            continue
        ok, why = is_too_new(path, min_age)
        if not ok:
            plan.skipped.append((name, why))
            continue
        cat = category_for(name)
        if cat is None:
            plan.skipped.append((name, "keine Kategorie"))
            continue
        dst = os.path.join(folder, cat.folder, name)
        renamed = False
        if os.path.exists(dst):
            dst, renamed = _free_name(dst)
        key = os.path.normcase(os.path.abspath(dst))
        if key in taken:
            dst, renamed = _free_name(dst, _start=2)
        taken.add(os.path.normcase(os.path.abspath(dst)))
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
        plan.files.append(FilePlan(
            src=os.path.abspath(path),
            dst=os.path.abspath(dst),
            category=cat.name,
            size=size,
            renamed=renamed,
        ))
    return plan


def _free_name(path: str, _start: int = 1) -> tuple:
    stem, ext = os.path.splitext(path)
    i = _start
    while os.path.exists(f"{stem}_{i:02d}{ext}"):
        i += 1
    return f"{stem}_{i:02d}{ext}", True


def apply_plan(plan: Plan) -> Run:
    run = Run(run_id=_run_id(), when=time.time())
    if plan is None or not plan.files:
        return run
    for item in plan.files:
        try:
            os.makedirs(os.path.dirname(item.dst), exist_ok=True)
            os.replace(item.src, item.dst)
            run.moved.append((item.src, item.dst))
        except Exception as exc:
            run.error = str(exc)
    _save_run(run)
    return run


def _run_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def _history_file() -> str:
    from scrinium import settings as settings_mod
    folder = settings_mod.config_dir()
    return os.path.join(folder, "laeufe.json")


def _save_run(run: Run) -> None:
    import json
    filename = _history_file()
    runs = list_runs(500)
    runs.append({
        "run_id": run.run_id,
        "when": run.when,
        "moved": [[q, t] for q, t in run.moved],
        "error": run.error,
    })
    try:
        with open(filename, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(runs[-500:], fh, indent=1, ensure_ascii=False)
    except OSError:
        pass


def list_runs(limit: int = 20) -> list:
    import json
    try:
        with open(_history_file(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return list(reversed(data[-limit:]))
    except (OSError, ValueError):
        pass
    return []


def last_run() -> Run | None:
    runs = list_runs(1)
    if not runs:
        return None
    rec = runs[0]
    return Run(run_id=rec.get("run_id", ""), when=rec.get("wann", 0) or rec.get("when", 0),
               moved=[tuple(x) for x in rec.get("moved", [])],
               error=rec.get("error") or rec.get("fehler", ""))


def undo_run(run_id: str) -> tuple:
    import shutil
    for rec in list_runs(1000):
        if rec.get("run_id") != run_id:
            continue
        count = 0
        errors = []
        empty_dirs = set()
        for src, dst in reversed(rec.get("moved", [])):
            if not os.path.exists(dst):
                errors.append(f"nicht mehr da: {os.path.basename(dst)}")
                continue
            try:
                os.makedirs(os.path.dirname(src), exist_ok=True)
                back = src
                if os.path.exists(src):
                    stem, ext = os.path.splitext(src)
                    i = 1
                    while os.path.exists(back):
                        back = f"{stem}_zurueck{i:02d}{ext}"
                        i += 1
                shutil.move(dst, back)
                empty_dirs.add(os.path.dirname(dst))
                count += 1
            except Exception as exc:
                errors.append(f"{os.path.basename(dst)}: {exc}")
        for folder in empty_dirs:
            try:
                if os.path.isdir(folder) and not os.listdir(folder):
                    os.rmdir(folder)
            except OSError:
                pass
        _mark_run(run_id)
        return count, errors
    return 0, [f"Unbekannter Run: {run_id}"]


def _mark_run(run_id: str) -> None:
    import json
    filename = _history_file()
    try:
        with open(filename, "r", encoding="utf-8") as fh:
            runs = json.load(fh)
        for rec in runs:
            if rec.get("run_id") == run_id:
                rec["undo"] = True
        with open(filename, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(runs, fh, indent=1, ensure_ascii=False)
    except (OSError, ValueError):
        pass