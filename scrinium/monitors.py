
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

from . import i18n

LOG = logging.getLogger(__name__)


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _metrics(index: int) -> int:
    user32 = ctypes.windll.user32
    user32.GetSystemMetrics.restype = ctypes.c_int
    return user32.GetSystemMetrics(index)


SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CMONITORS = 80

MONITOR_DEFAULTTONEAREST = 2
MONITORINFOF_PRIMARY = 1


def monitor_count() -> int:
    try:
        return int(_metrics(SM_CMONITORS))
    except Exception:
        LOG.exception("monitor count unavailable")
        return 1


def all_monitors() -> list[dict]:
    if not hasattr(ctypes, "windll"):
        return []
    user32 = ctypes.windll.user32
    try:
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
        user32.GetMonitorInfoW.restype = wintypes.BOOL
    except Exception:
        LOG.exception("monitor prototypes not set")
        return []

    try:
        vx, vy = _metrics(SM_XVIRTUALSCREEN), _metrics(SM_YVIRTUALSCREEN)
        vb, vh = _metrics(SM_CXVIRTUALSCREEN), _metrics(SM_CYVIRTUALSCREEN)
    except Exception:
        LOG.exception("virtual screen size unavailable")
        return []
    if vb <= 0 or vh <= 0:
        return []

    found: dict[int, dict] = {}
    failed = False
    step = 40
    y = vy
    while y < vy + vh:
        x = vx
        while x < vx + vb:
            try:
                hmon = user32.MonitorFromPoint(
                    wintypes.POINT(x, y), MONITOR_DEFAULTTONEAREST)
            except Exception:
                # log once: a broken monitor probe repeats on every point
                if not failed:
                    LOG.exception("monitor probe failed, keeping what was found")
                    failed = True
                x += step
                continue
            if hmon:
                key = int(hmon)
                if key not in found:
                    info = _MonitorInfo()
                    info.cbSize = ctypes.sizeof(_MonitorInfo)
                    if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
                        found[key] = {
                            "work": (info.rcWork.left, info.rcWork.top,
                                     info.rcWork.right, info.rcWork.bottom),
                            "monitor": (info.rcMonitor.left,
                                        info.rcMonitor.top,
                                        info.rcMonitor.right,
                                        info.rcMonitor.bottom),
                            "primary": bool(info.dwFlags & MONITORINFOF_PRIMARY),
                        }
            x += step
        y += step

    return list(found.values())


def second_monitor_slot() -> tuple[int, int]:
    screens = all_monitors()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        return (0, 0)

    best = max(secondary,
               key=lambda m: (m["work"][2] - m["work"][0])
                             * (m["work"][3] - m["work"][1]))
    x, y, r, b = best["work"]
    return (x + 60, y + 60)


def fits_on_second(width: int, height: int) -> bool:
    screens = all_monitors()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        return False
    best = max(secondary,
               key=lambda m: (m["work"][2] - m["work"][0])
                             * (m["work"][3] - m["work"][1]))
    x, y, r, b = best["work"]
    return (x + 60 + width <= r) and (y + 60 + height <= b)


def start_on_second_monitor(width: int, height: int) -> tuple[int, int]:
    slot = second_monitor_slot()
    if slot == (0, 0):
        return (0, 0)
    x, y = slot
    if not fits_on_second(width, height):
        return (0, 0)
    return (x, y)


if __name__ == "__main__":
    screens = all_monitors()
    print(i18n.t("monitor.count", count=len(screens)))
    for i, m in enumerate(screens, 1):
        x, y, r, b = m["work"]
        role = i18n.t("monitor.primary" if m["primary"]
                      else "monitor.secondary")
        print(f"{role}: ({x}, {y}) - ({r}, {b}) = {r - x} x {b - y}")
    print(f"probe window 1280x820 -> {start_on_second_monitor(1280, 820)}")
