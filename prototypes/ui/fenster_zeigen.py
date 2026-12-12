"""Starts Scrinium's window on monitor 2 so you can look at it.

Only start by hand, never from a test:

    .venv/Scripts/python.exe prototypes/ui/fenster_zeigen.py

Monitor 1 is the screen you work on - nothing opens there. Without a
second monitor the script does not even start, so nothing pops up on
your main monitor.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(_HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

for _key in ("PYTHONPATH", "PYTHONHOME"):
    os.environ.pop(_key, None)

WIDTH, HEIGHT = 1100, 880


def main():
    from scrinium import monitors as M
    from scrinium import window as W

    for i, m in enumerate(sorted(M.alle_monitore(),
                                 key=lambda a: a["work"][0]), 1):
        x, y, r, u = m["work"]
        label = "PRIMÄR (dein Arbeitsmonitor)" if m["primary"] else "sekundär"
        print(f"Monitor {i} [{label}]: ({x}, {y}) bis ({r}, {u}) "
              f"= {r - x} x {u - y}")

    x, y = M.start_auf_zweiten_monitor(WIDTH, HEIGHT)
    if (x, y) == (0, 0):
        print()
        print("Kein zweiter Monitor (oder zu klein für das Fenster).")
        print("Es wird NICHTS geöffnet - damit auf deinem Hauptmonitor")
        print("nichts aufpoppt. Auf Monitor 2 laeuft es nur mit einem")
        print("Fenster dieser Größe.")
        return 1

    print()
    print(f"Fenster: ({x}, {y}), {WIDTH} x {HEIGHT} auf Monitor 2.")
    print("Schliessen zum Beenden.")
    return W.start(x=x, y=y, width=WIDTH, height=HEIGHT, focus=False)


if __name__ == "__main__":
    sys.exit(main())
