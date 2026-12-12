
from __future__ import annotations

import os
import subprocess
import sys
import threading

from . import bridge

ERROR_HTML = """<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>Scrinium</title>
<style>
  body { font-family: "Segoe UI", system-ui, sans-serif; background: #141218;
         color: #e6e1e5; display: grid; place-items: center; height: 100vh;
         margin: 0; padding: 2rem; box-sizing: border-box; }
  .karte { max-width: 620px; text-align: center; }
  h1 { font-size: 30px; margin: 0 0 1rem; }
  p { font-size: 18px; line-height: 1.6; color: #cac4d0; margin: 0 0 1rem; }
  code { background: #2b2930; padding: .3rem .6rem; border-radius: 6px;
         font-size: 16px; color: #a8c7fa; }
  .klein { font-size: 15px; color: #938f99; margin-top: 1.5rem; }
</style></head><body><div class="karte">
  <h1>Scrinium braucht eine Komponente</h1>
  <p>Scrinium nutzt die Windows-Webansicht, um seine Oberflaeche zu zeichnen.
     Auf diesem Rechner fehlt sie.</p>
  <p>Du kannst sie kostenlos nachinstallieren:<br>
     <code>Scrinium startet danach ohne Neustart</code></p>
  <p class="klein">Die Sortierfunktion running auch ohne Fenster:<br>
     <code>Scrinium.exe --sortieren</code></p>
</div></body></html>"""


def _html_path() -> str:
    kandidaten = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "window.html"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "scrinium", "window.html"),
    ]
    if getattr(sys, "frozen", False):
        kandidaten.insert(0, os.path.join(os.path.dirname(sys.executable),
                                          "scrinium", "window.html"))
    for path in kandidaten:
        if os.path.isfile(path):
            return path
    return kandidaten[0]


def webview2_present():
    import glob
    muster = [
        r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
        r"C:\Program Files\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
    ]
    for m in muster:
        if glob.glob(m):
            return True
    return False


def _mittig(breite: int, hoehe: int) -> tuple:
    try:
        import ctypes

        user32 = ctypes.windll.user32
        user32.GetSystemMetrics.restype = ctypes.c_int
        bild_b = user32.GetSystemMetrics(0)
        bild_h = user32.GetSystemMetrics(1)
        return (max(0, (bild_b - breite) // 2),
                max(0, (bild_h - hoehe) // 2))
    except Exception:
        return (100, 100)


def starten(x: int | None = None, y: int | None = None,
            breite: int = 1280, hoehe: int = 820,
            fokus: bool = True) -> int:
    if sys.platform == "win32" and not webview2_present():
        print("Scrinium: Windows-Webansicht fehlt.")
        print("  Oberflaeche: nicht verfuegbar.")
        print("  Sortieren:    'Scrinium.exe --sortieren' funktioniert trotzdem.")
        return 2

    try:
        import webview
    except ImportError as e:
        print(f"Scrinium: pywebview fehlt ({e}).")
        return 3

    html = _html_path()
    if not os.path.isfile(html):
        html_pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "_fehlt.html")
        with open(html_pfad, "w", encoding="utf-8") as fh:
            fh.write(ERROR_HTML)
        html = html_pfad

    api = bridge_api()

    if x is None or y is None:
        x, y = _mittig(breite, hoehe)

    fenster = webview.create_window(
        "Scrinium", html,
        js_api=api,
        width=breite, height=hoehe,
        x=int(x), y=int(y),
        min_size=(900, 620),
        background_color=_hintergrundfarbe(),
        text_select=False,
        focus=bool(fokus),
    )
    bridge.set_window(fenster)

    try:
        webview.start(_nach_start)
    except Exception as e:
        print(f"Scrinium: Fenster konnte nicht starten ({e}).")
        return 4
    return 0


def _hintergrundfarbe() -> str:
    """Window colour for the corners: matched to the system theme."""
    try:
        ergebnis = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True, text=True, timeout=3)
        if "prefer-dark" not in ergebnis.stdout:
            return "#FDF8FD"
    except Exception:
        pass
    return "#141218"


def _kinder(widget):
    """All child widgets, through containers too. Images cannot have any."""
    for kind in getattr(widget, "get_children", lambda: [])():
        yield kind
        yield from _kinder(kind)


def runde_fenster():
    """Round corners: the webview turns transparent, the window gets the radius."""
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception:
        return False

    anbieter = Gtk.CssProvider()
    anbieter.load_from_data(b"window { border-radius: 16px; }")
    gemacht = False
    for oben in Gtk.Window.list_toplevels():
        bildschirm = oben.get_screen()
        if not bildschirm.is_composited():
            continue
        try:
            optisch = bildschirm.get_rgba_visual()
            if optisch is not None:
                oben.set_visual(optisch)
            oben.set_app_paintable(True)
            Gtk.StyleContext.add_provider(
                oben.get_style_context(), anbieter,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            for kind in _kinder(oben):
                if hasattr(kind, "set_background_color"):
                    kind.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        except Exception:
            continue
        gemacht = True
    # one shot is enough: returning True re-adds the idle handler forever
    # and spins the main loop at 100 %.
    return False


def runde_fenster_spaeter():
    """Call from the api thread: pushes the rounding into the main loop."""
    try:
        from gi.repository import GLib
    except Exception:
        return
    GLib.idle_add(runde_fenster)


def _nach_start():
    runde_fenster_spaeter()


def bridge_api():
    class Api:
        def state(self):
            return bridge.state()

        def start_tool(self, wid):
            return bridge.start_tool(wid)

        def toggle_tool(self, wid, an):
            return bridge.toggle_tool(wid, bool(an))

        def set_language(self, language):
            return bridge.set_language(language)

        def set_downloads_folder(self, path):
            return bridge.set_downloads_folder(path)

        def choose_folder(self):
            return bridge.choose_folder()

        def open_folder(self):
            return bridge.open_folder()

        def open_settings(self):
            return bridge.open_settings()

        def settings_read(self):
            return bridge.settings_lesen()

        def settings_set_language(self, sprache):
            return bridge.settings_sprache_setzen(sprache)

        def settings_set_downloads(self, pfad):
            return bridge.settings_downloads_setzen(pfad)

        def settings_set_min_age(self, sekunden):
            return bridge.settings_min_age_setzen(sekunden)

        def settings_add_rule(self, art, wert, ziel):
            return bridge.settings_regel_hinzufuegen(art, wert, ziel)

        def settings_remove_rule(self, art, wert):
            return bridge.settings_regel_entfernen(art, wert)

        def settings_add_tool(self, pfad):
            return bridge.settings_werkzeug_hinzufuegen(pfad)

        def settings_remove_tool(self, pfad):
            return bridge.settings_werkzeug_entfernen(pfad)

        def settings_pick_folder(self):
            return bridge.choose_folder(auswahl=True)

        def settings_pick_tool_folder(self):
            return bridge.choose_tool_folder()

        def settings_install_tool_package(self):
            pfad = bridge.choose_tool_package()
            if not pfad:
                return {'ok': False, 'meldung': '', 'abgebrochen': True}
            return bridge.werkzeug_paket_installieren(pfad)

        def settings_catalog_read(self):
            return bridge.catalog_read()

        def settings_catalog_install(self, ident):
            return bridge.catalog_install(str(ident))

        def settings_set_auto(self, an):
            return bridge.settings_auto_setzen(bool(an))

        def close_settings(self):
            return bridge.fenster_schliessen()

        def preview(self, wid):
            return bridge.preview(wid)

        def action(self, wid, kennung):
            return bridge.action(wid, kennung)

    return Api()


if __name__ == "__main__":
    sys.exit(starten())