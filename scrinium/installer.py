from __future__ import annotations

import argparse
import glob
import logging
import os
import shutil
import subprocess
import sys
import tempfile

LOG = logging.getLogger(__name__)

MESSAGE_TITLE = "Scrinium"
_MESSAGES: list[str] = []
_CREATE_NO_WINDOW = 0x08000000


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
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Scrinium"


def log(msg: str) -> None:
    _MESSAGES.append(msg)
    try:
        sys.stdout.write(msg + "\n")
        sys.stdout.flush()
    except Exception:
        LOG.exception("installer message not printed")


def _message_box(text: str, error: bool = False, confirm: bool = False) -> bool:
    """A dialog for the windowed build, where print() goes nowhere."""
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return True
    try:
        import ctypes

        if confirm:
            flags = 0x00000001 | 0x00000030  # MB_OKCANCEL | MB_ICONWARNING
        elif error:
            flags = 0x00000010  # MB_ICONERROR
        else:
            flags = 0x00000040  # MB_ICONINFORMATION
        answer = ctypes.windll.user32.MessageBoxW(None, text, MESSAGE_TITLE, flags)
        return answer == 1
    except Exception:
        return True


def _show_summary(rc: int, quiet: bool) -> None:
    if quiet or not _MESSAGES:
        return
    _message_box("\n".join(_MESSAGES), error=rc != 0)


def start_menu_link() -> str:
    appdata = os.environ.get("APPDATA") or ""
    if not appdata:
        return ""
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs",
                        "Scrinium.lnk")


def _ps(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def create_start_menu_link(target: str) -> str:
    if os.name != "nt":
        return ""
    link = start_menu_link()
    if not link:
        return ""
    try:
        os.makedirs(os.path.dirname(link), exist_ok=True)
        script = (
            "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(" + _ps(link) + "); "
            "$s.TargetPath = " + _ps(target) + "; "
            "$s.WorkingDirectory = " + _ps(os.path.dirname(target)) + "; "
            "$s.IconLocation = " + _ps(target + ",0") + "; "
            "$s.Description = 'Scrinium'; "
            "$s.Save()"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=30, creationflags=_CREATE_NO_WINDOW)
    except Exception:
        return ""
    return link if os.path.isfile(link) else ""


def register_uninstall(target_dir: str) -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg

        from scrinium import VERSION

        target_dir = os.path.abspath(target_dir)
        exe = os.path.join(target_dir, app_exe())
        values = (
            ("DisplayName", "Scrinium"),
            ("DisplayVersion", VERSION),
            ("Publisher", "JustinCaseCoding"),
            ("InstallLocation", target_dir),
            ("DisplayIcon", exe),
            ("UninstallString", f'"{exe}" --uninstall'),
        )
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            for name, value in values:
                winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
            winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        return True
    except Exception:
        return False


def remove_uninstall_entry() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg

        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
        return True
    except Exception:
        return False


def running_exes() -> list[str]:
    if os.name != "nt":
        return []
    found = []
    try:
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
        LOG.exception("running processes not listed")
    return found


def current_install_dir() -> str:
    """The folder the running exe lives in; the config folder is not it."""
    frozen = getattr(sys, "frozen", False)
    if frozen:
        return os.path.dirname(os.path.abspath(sys.executable))
    if os.name == "nt":
        found = _install_dir_from_registry()
        if found:
            return found
    return DEFAULT_DIR


def _install_dir_from_registry() -> str:
    if os.name != "nt":
        return ""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            value, _ = winreg.QueryValueEx(key, "InstallLocation")
    except (OSError, ImportError):
        return ""
    return str(value or "")


def install(source_exe: str, target_dir: str = DEFAULT_DIR,
            launch: bool = True, quiet: bool = False,
            cleanup_payload: bool = False, autostart: bool = False) -> int:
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
            pids = running_exes()
            if pids and not quiet and getattr(sys, "frozen", False):
                while pids:
                    answer = _message_box(
                        "Scrinium is running (PID " + ", ".join(pids) + ").\n"
                        "Close it, then click OK to finish the update.",
                        confirm=True)
                    if not answer:
                        return 1
                    pids = running_exes()
            for p in pids:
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

    if autostart:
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

    link = create_start_menu_link(dest)
    if link and not quiet:
        log("Start menu entry created.")
    elif os.name == "nt" and not quiet:
        log("note: start menu entry not created.")

    if register_uninstall(target_dir) and not quiet:
        log("Uninstall entry registered.")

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


def _schedule_removal(target_dir: str) -> None:
    """A running exe cannot delete itself: retry from a detached batch."""
    batch = os.path.join(tempfile.gettempdir(),
                         f"scrinium_remove_{os.getpid()}.cmd")
    folder = target_dir.replace('"', "")
    lines = [
        "@echo off",
        "for /L %%i in (1,1,90) do (",
        f'  if exist "{folder}" (',
        "    ping -n 2 127.0.0.1 >nul",
        f'    rmdir /s /q "{folder}" >nul 2>&1',
        "  )",
        ")",
        'del "%~f0" >nul 2>&1',
    ]
    encoding = "mbcs" if os.name == "nt" else "utf-8"
    with open(batch, "w", encoding=encoding, newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")
    flags = _CREATE_NO_WINDOW
    try:
        subprocess.Popen(["cmd.exe", "/d", "/c", batch], creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True)
    except OSError as exc:
        log(f"ERROR: cannot schedule removal: {exc}")


def uninstall(target_dir: str = DEFAULT_DIR, quiet: bool = False) -> int:
    target_dir = os.path.abspath(target_dir)
    ok = True
    try:
        from scrinium import platform_win as P

        P.set_autostart(False)
    except Exception as exc:
        log(f"note: autostart not removed ({exc})")
    link = start_menu_link()
    if link and os.path.isfile(link):
        try:
            os.unlink(link)
        except OSError as exc:
            log(f"ERROR: cannot remove {link}: {exc}")
            ok = False
    remove_uninstall_entry()
    schedule = False
    if os.path.isdir(target_dir):
        running_from_dir = os.path.normcase(HERE) == os.path.normcase(target_dir)
        if running_from_dir and os.name == "nt":
            schedule = True
        else:
            try:
                shutil.rmtree(target_dir)
            except Exception as exc:
                log(f"ERROR: cannot remove {target_dir}: {exc}")
                ok = False
    log("Scrinium removed." if ok else "Scrinium removed with notes.")
    if not quiet:
        _show_summary(0 if ok else 1, quiet)
    if schedule:
        _schedule_removal(target_dir)
    return 0 if ok else 1


def find_payload() -> str | None:
    candidates = [HERE, os.path.dirname(HERE), tempfile.gettempdir()]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, meipass)
    for base in candidates:
        for cand in sorted(glob.glob(os.path.join(base, "scrinium_*.exe"))):
            name = os.path.basename(cand).lower()
            if "installer" in name or "setup" in name:
                continue
            return cand
        legacy = os.path.join(base, "Scrinium.exe")
        if os.path.isfile(legacy):
            return legacy
    return None


def main(argv: list[str] | None = None) -> int:
    _MESSAGES.clear()
    p = argparse.ArgumentParser(prog=installer_name(),
                                description="Install or update Scrinium.")
    p.add_argument("--dir", default=DEFAULT_DIR, help="install directory")
    p.add_argument("--no-launch", action="store_true", help="do not start Scrinium")
    p.add_argument("--autostart", action="store_true",
                   help="start Scrinium at Windows logon")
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
            from scrinium.settings import config_dir
            from scrinium.updater import check_for_update

            info = check_for_update(config_dir())
        except Exception as exc:
            log(f"ERROR: update check failed: {exc}")
            return 1
        if info.get("available"):
            log(f"Update available: {info['version']} (current {info['current']})")
            log(info.get("url", ""))
            return 2
        log(f"Scrinium {info['current']} is up to date.")
        return 3

    payload = find_payload()
    if payload is None:
        log(f"ERROR: {app_exe()} payload not found next to the installer.")
        _show_summary(1, quiet)
        return 1

    rc = install(payload, args.dir, launch=not args.no_launch, quiet=quiet,
                 autostart=args.autostart)
    _show_summary(rc, quiet)
    return rc


if __name__ == "__main__":
    sys.exit(main())
