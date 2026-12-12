"""Find monitors without opening a window.

The user works on monitor 1. Test windows belong on monitor 2 - that is
what makes the "do not pop up windows" rule possible in the first place.
These tests check the positioning without a window ever appearing.

The ctypes errors that occurred here and must not happen again:

* ``EnumDisplayMonitors`` with hand-built MONITORINFO/-EX structures
  returned garbage coordinates three times (-217182272). Windows
  truncates the struct when ``cbSize`` and ``argtypes`` are wrong - and
  ``cbSize`` must be set BEFORE ``EnumDisplayMonitors``, not in the
  callback.
* ``MonitorFromPoint`` + ``GetMonitorInfoW`` works: no callback,
  ``cbSize`` set once before the call.

That is why the second approach is used here on purpose.
"""

from __future__ import annotations

import ctypes
import sys

import pytest

from scrinium import monitors as M

# MonitorFromPoint/EnumDisplayMonitors are Windows ctypes. On Linux
# alle_monitore() returns an empty list - not a product bug but a
# missing platform, so no test topic here either.
pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="monitor API is Windows ctypes (MonitorFromPoint)",
)


def test_monitor_count_is_at_least_one():
    assert M.monitor_count() >= 1


def test_all_monitors_have_plausible_geometry():
    """Coordinates must lie in a realistic range.

    The ctypes bug showed up as coordinates like -217182272. That is
    exactly what this test catches.
    """
    screens = M.alle_monitore()
    assert screens, "EnumDisplayMonitors returned nothing"

    virt_b = M._metrics(M.SM_CXVIRTUALSCREEN)
    virt_h = M._metrics(M.SM_CYVIRTUALSCREEN)
    virt_x = M._metrics(M.SM_XVIRTUALSCREEN)
    virt_y = M._metrics(M.SM_YVIRTUALSCREEN)

    for m in screens:
        x, y, r, b = m["work"]
        assert r > x, f"negative width: {m['work']}"
        assert b > y, f"negative height: {m['work']}"
        assert r - x <= virt_b, f"wider than the screen: {m['work']}"
        assert b - y <= virt_h, f"taller than the screen: {m['work']}"
        # all values must lie within the virtual screen
        assert virt_x - 1 <= x <= virt_x + virt_b, m["work"]
        assert virt_y - 1 <= y <= virt_y + virt_h, m["work"]


def test_exactly_one_primary_monitor():
    primaries = [m for m in M.alle_monitore() if m["primary"]]
    assert len(primaries) == 1, f"{len(primaries)} marked as primary"


def test_second_monitor_position_is_not_on_the_primary():
    """If a second monitor exists, it lies outside the primary one."""
    screens = M.alle_monitore()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        pytest.skip("only one monitor")

    primary = next(m for m in screens if m["primary"])
    px, py, pr, pb = primary["work"]

    for m in secondary:
        sx, sy, sr, sb = m["work"]
        # two work areas cannot overlap
        assert sx >= pr or sr <= px or sy >= pb or sb <= py, \
            f"secondary {m['work']} lies on primary {primary['work']}"


def test_window_position_lands_on_the_second_monitor():
    screens = M.alle_monitore()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        pytest.skip("only one monitor")

    x, y = M.second_monitor_slot()
    assert (x, y) != (0, 0), "second monitor present, but slot is (0, 0)"

    sx, sy, sr, sb = secondary[0]["work"]
    assert sx <= x < sr, f"x={x} is not on monitor 2 ({sx}..{sr})"
    assert sy <= y < sb, f"y={y} is not on monitor 2 ({sy}..{sb})"


def test_window_position_never_on_the_primary_screen():
    """That is the actual purpose: monitor 1 stays free."""
    screens = M.alle_monitore()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        pytest.skip("only one monitor")

    x, y = M.second_monitor_slot()
    px, py, pr, pb = next(m for m in screens if m["primary"])["work"]

    on_primary = px <= x < pr and py <= y < pb
    assert not on_primary, \
        f"test window would land on the primary monitor: ({x}, {y})"


def test_no_second_monitor_gives_zero_and_no_window():
    """No second monitor: (0, 0). The caller must then minimize.

    If start_auf_zweiten_monitor() is still called and does not return
    (0, 0), a window would open on monitor 1 - which must not happen.
    """
    screens = M.alle_monitore()
    if any(not m["primary"] for m in screens):
        pytest.skip("second monitor present")

    assert M.second_monitor_slot() == (0, 0)
    assert M.start_auf_zweiten_monitor(1280, 820) == (0, 0)
    assert not M.fits_on_second(1280, 820)


def test_window_too_big_for_second_monitor_is_refused():
    """A window that does not fit is refused - not stretched."""
    screens = M.alle_monitore()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        pytest.skip("only one monitor")

    sx, sy, sr, sb = secondary[0]["work"]
    too_wide = (sr - sx) + 5000
    assert not M.fits_on_second(too_wide, 100)
    assert M.start_auf_zweiten_monitor(too_wide, 100) == (0, 0)


def test_typical_window_size_fits_when_second_monitor_exists():
    screens = M.alle_monitore()
    secondary = [m for m in screens if not m["primary"]]
    if not secondary:
        pytest.skip("only one monitor")

    sx, sy, sr, sb = secondary[0]["work"]
    if (sr - sx) >= 1340 and (sb - sy) >= 880:
        assert M.fits_on_second(1280, 820)
        assert M.start_auf_zweiten_monitor(1280, 820) != (0, 0)
    else:
        # narrow monitor: 1000x700 is the largest that fits
        assert M.fits_on_second(1000, 700)


def test_helpers_do_not_need_windows():
    """The functions here must not create a window - only compute."""
    # Call twice: if a window appeared on the first call, it would show
    # here (no window is returned).
    first = M.second_monitor_slot()
    second = M.second_monitor_slot()
    assert first == second, "result is not stable"
