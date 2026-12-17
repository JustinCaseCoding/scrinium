
from __future__ import annotations

import argparse
import glob
import os
import shutil
import sys
import tempfile

def app_exe() -> str:
    from scrinium import PORTABLE_NAME

    return PORTABLE_NAME + ".exe"


def installer_name() -> str:
    from scrinium import INSTALLER_NAME

    return INSTALLER_NAME


HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False)
                                        else __file__))
DEFAULT_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                           "Programs", "Scrinium")


def log(msg: str) -> None:
    try:
        sys.stdout.write(msg + "\n")
        sys.stdout.flush()
    except Exception:
        pass


def running_exes() -> list[str]:
    if os.name != "nt":
        return []
    found = []
    try:
        import subprocess

        out = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {app_exe()}", "/FO", "CSV", "/NH"],
            capture_output=True, timeout=15,
        ).stdout.decode("cp1252", "replace")
        for line in out.splitlines():
            if app_exe() not in line:
                continue
            parts = [p.strip().strip('"') for p in line.split(",")]
            if len(parts) > 1 and parts[1].isdigit():
                found.append(parts[1])
    except Exception:
        pass
    return found


def install(source_exe: str, target_dir: str = DEFAULT_DIR,
            launch: bool = True, quiet: bool = False,
            cleanup_payload: bool = False) -> int:
    source_exe = os.path.abspath(source_exe)
    if not os.path.isfile(source_exe):
        log(f"ERROR: installer payload missing: {source_exe}")
        return 1

    target_dir = os.path.abspath(target_dir)
    try:
        os.makedirs(target_dir, exist_ok=True)
    except OSError as exc:
        log(f"ERROR: cannot create {target_dir}: {exc}")
        return 1

    dest = os.path.join(target_dir, app_exe())
    same = os.path.normcase(source_exe) == os.path.normcase(dest)

    if same:
        if not quiet:
            log(f"Already installed: {dest}")
    else:
        backup = dest + ".old"
        if os.path.exists(dest):
            for p in running_exes():
                log(f"  close Scrinium (PID {p}) to finish updating")
            try:
                if os.path.exists(backup):
                    os.unlink(backup)
                os.replace(dest, backup)
            except OSError as exc:
                log(f"ERROR: cannot replace {dest}: {exc}")
                return 1
        try:
            shutil.copy2(source_exe, dest)
        except OSError as exc:
            log(f"ERROR: copy failed: {exc}")
            return 1
        if not os.path.exists(backup) or not running_exes():
            try:
                os.unlink(backup)
            except OSError:
                pass
        if not quiet:
            log(f"Installed: {dest}")

    try:
        from scrinium import platform_win as P

        P.set_autostart(True, exe=dest)
        if not quiet:
            log("Autostart registered.")
    except Exception as exc:
        log(f"note: autostart not set ({exc})")

    try:
        from scrinium import settings as S

        cfg = S.Settings.load()
        cfg.save()
        if not quiet:
            log(f"Config ready: {S.config_path()}")
    except Exception as exc:
        log(f"ERROR: config init failed: {exc}")
        return 1

    if launch:
        try:
            os.startfile(dest)
            if not quiet:
                log("Launched Scrinium.")
        except Exception as exc:
            log(f"note: could not launch ({exc})")

    if cleanup_payload and not same and not getattr(sys, "frozen", False):
        try:
            os.unlink(source_exe)
        except OSError:
            pass
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog=installer_name(),
                                description="Install or update Scrinium.")
    p.add_argument("--dir", default=DEFAULT_DIR, help="install directory")
    p.add_argument("--no-launch", action="store_true", help="do not start Scrinium")
    p.add_argument("--silent", action="store_true", help="no output")
    p.add_argument("--check", action="store_true", help="only check for updates")
    p.add_argument("--version", action="store_true", help="print version")
    args = p.parse_args(argv)

    if args.version:
        from scrinium import VERSION

        log(f"{installer_name()} {VERSION}")
        return 0

    quiet = args.silent

    if args.check:
        try:
            from scrinium.updater import check_for_update

            info = check_for_update()
        except Exception as exc:
            log(f"ERROR: update check failed: {exc}")
            return 1
        if info.get("available"):
            log(f"Update available: {info['version']} (current {info['current']})")
            log(info.get("url", ""))
            return 2
        log(f"Scrinium {info['current']} is up to date.")
        return 3

    candidates = [HERE, os.path.dirname(HERE), tempfile.gettempdir()]
    payload = None
    for base in candidates:
        for cand in sorted(glob.glob(os.path.join(base, "scrinium_*.exe"))):
            name = os.path.basename(cand).lower()
            if "installer" in name or "setup" in name:
                continue
            payload = cand
            break
        if payload is None and os.path.isfile(os.path.join(base, "Scrinium.exe")):
            payload = os.path.join(base, "Scrinium.exe")
        if payload:
            break
    if payload is None:
        log(f"ERROR: {app_exe()} payload not found next to the installer.")
        return 1

    return install(payload, args.dir, launch=not args.no_launch, quiet=quiet)


if __name__ == "__main__":
    sys.exit(main())