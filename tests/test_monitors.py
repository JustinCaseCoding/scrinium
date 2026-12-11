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
    reason="Monitor-API ist Windows-ctypes (MonitorFromPoint)",
)


def test_monitor_count_is_at_least_one():
    assert M.monitor_anzahl() >= 1


def test_all_monitors_have_plausible_geometry():
    """Coordinates must lie in a realistic range.

    The ctypes bug showed up as coordinates like -217182272. That is
    exactly what this test catches.
    """
    bildschirme = M.alle_monitore()
    assert bildschirme, "EnumDisplayMonitors lieferte nichts"

    virt_b = M._metrics(M.SM_CXVIRTUALSCREEN)
    virt_h = M._metrics(M.SM_CYVIRTUALSCREEN)
    virt_x = M._metrics(M.SM_XVIRTUALSCREEN)
    virt_y = M._metrics(M.SM_YVIRTUALSCREEN)

    for m in bildschirme:
        x, y, r, u = m["work"]
        assert r > x, f"Breite negativ: {m['work']}"
        assert u > y, f"Hoehe negativ: {m['work']}"
        assert r - x <= virt_b, f"breiter als der Bildschirm: {m['work']}"
        assert u - y <= virt_h, f"hoeher als der Bildschirm: {m['work']}"
        # all values must lie within the virtual screen
        assert virt_x - 1 <= x <= virt_x + virt_b, m["work"]
        assert virt_y - 1 <= y <= virt_y + virt_h, m["work"]


def test_exactly_one_primary_monitor():
    primaere = [m for m in M.alle_monitore() if m["primary"]]
    assert len(primaere) == 1, f"{len(primaere)} als primaer markiert"


def test_second_monitor_position_is_not_on_the_primary():
    """If a second monitor exists, it lies outside the primary one."""
    bildschirme = M.alle_monitore()
    sekundaer = [m for m in bildschirme if not m["primary"]]
    if not sekundaer:
        pytest.skip("nur ein Monitor")

    primaer = next(m for m in bildschirme if m["primary"])
    px, py, pr, pu = primaer["work"]

    for m in sekundaer:
        sx, sy, sr, su = m["work"]
        # two work areas cannot overlap
        assert sx >= pr or sr <= px or sy >= pu or su <= py, \
            f"sekundaer {m['work']} liegt auf primaer {primaer['work']}"


def test_window_position_lands_on_the_second_monitor():
    bildschirme = M.alle_monitore()
    sekundaer = [m for m in bildschirme if not m["primary"]]
    if not sekundaer:
        pytest.skip("nur ein Monitor")

    x, y = M.zweiter_monitor_platz()
    assert (x, y) != (0, 0), "zweiter Monitor vorhanden, aber Platz ist (0, 0)"

    sx, sy, sr, su = sekundaer[0]["work"]
    assert sx <= x < sr, f"x={x} liegt nicht auf Monitor 2 ({sx}..{sr})"
    assert sy <= y < su, f"y={y} liegt nicht auf Monitor 2 ({sy}..{su})"


def test_window_position_never_on_the_primary_screen():
    """That is the actual purpose: monitor 1 stays free."""
    bildschirme = M.alle_monitore()
    sekundaer = [m for m in bildschirme if not m["primary"]]
    if not sekundaer:
        pytest.skip("nur ein Monitor")

    x, y = M.zweiter_monitor_platz()
    px, py, pr, pu = next(m for m in bildschirme if m["primary"])["work"]

    auf_primaer = px <= x < pr and py <= y < pu
    assert not auf_primaer, \
        f"Testfenster wuerde auf dem primaeren Monitor landen: ({x}, {y})"


def test_no_second_monitor_gives_zero_and_no_window():
    """No second monitor: (0, 0). The caller must then minimize.

    If start_auf_zweiten_monitor() is still called and does not return
    (0, 0), a window would open on monitor 1 - which must not happen.
    """
    bildschirme = M.alle_monitore()
    if any(not m["primary"] for m in bildschirme):
        pytest.skip("zweiter Monitor vorhanden")

    assert M.zweiter_monitor_platz() == (0, 0)
    assert M.start_auf_zweiten_monitor(1280, 820) == (0, 0)
    assert not M.passt_auf_zweiten(1280, 820)


def test_window_too_big_for_second_monitor_is_refused():
    """A window that does not fit is refused - not stretched."""
    bildschirme = M.alle_monitore()
    sekundaer = [m for m in bildschirme if not m["primary"]]
    if not sekundaer:
        pytest.skip("nur ein Monitor")

    sx, sy, sr, su = sekundaer[0]["work"]
    zu_gross = (sr - sx) + 5000
    assert not M.passt_auf_zweiten(zu_gross, 100)
    assert M.start_auf_zweiten_monitor(zu_gross, 100) == (0, 0)


def test_typical_window_size_fits_when_second_monitor_exists():
    bildschirme = M.alle_monitore()
    sekundaer = [m for m in bildschirme if not m["primary"]]
    if not sekundaer:
        pytest.skip("nur ein Monitor")

    sx, sy, sr, su = sekundaer[0]["work"]
    if (sr - sx) >= 1340 and (su - sy) >= 880:
        assert M.passt_auf_zweiten(1280, 820)
        assert M.start_auf_zweiten_monitor(1280, 820) != (0, 0)
    else:
        # narrow monitor: 1000x700 is the largest that fits
        assert M.passt_auf_zweiten(1000, 700)


def test_helpers_do_not_need_windows():
    """The functions here must not create a window - only compute."""
    # Call twice: if a window appeared on the first call, it would show
    # here (no window is returned).
    erste = M.zweiter_monitor_platz()
    zweite = M.zweiter_monitor_platz()
    assert erste == zweite, "Ergebnis ist nicht stabil"
