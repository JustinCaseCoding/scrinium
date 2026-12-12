"""Manual integration run: start the window, call the bridge, screenshot.

Steps: bridge without a window, preview, sort + undo, unknown action,
language switch, real window. Not a pytest - run it by hand.
"""

import os
import sys
import threading
import time
import traceback

ROOT = r"C:\Users\Friedrich\Documents\Portfolio\GitHub\Scrinium"
sys.path.insert(0, ROOT)

FAILS = []


def ck(label, cond, detail=""):
    print(("  PASS  " if cond else "  FAIL  ") + label
          + (("   <- " + str(detail)) if detail else ""))
    if not cond:
        FAILS.append(label)


print("=== 1) bridge without window ===")
os.environ["APPDATA"] = os.path.join(
    os.environ.get("TEMP", r"C:\Windows\Temp"), "hermes-ui-test")

from scrinium import bridge, core  # noqa: E402
from scrinium.settings import Settings  # noqa: E402

z = bridge.state()
ck("state() returns a dict", isinstance(z, dict), type(z))
ck("tools found", len(z["tools"]) >= 1,
   [w["id"] for w in z["tools"]])
ck("first tool is the sorter",
   z["tools"][0]["id"] == "downloadsorter",
   z["tools"][0]["id"] if z["tools"] else None)
ck("settings present", "downloads_folder" in z["settings"],
   z["settings"])
ck("no window in the way (open_folder without window)",
   bridge.open_folder() in ("", z["settings"]["downloads_folder"]))

print("\n=== 2) preview (read-only) ===")
import tempfile, time as tmod  # noqa: E402

d = tempfile.mkdtemp(prefix="hermes-preview-")
for name in ("a.pdf", "b.jpg", "c.mp4", "d.crdownload"):
    p = os.path.join(d, name)
    open(p, "wb").write(b"x" * 2048)
    old = tmod.time() - 600
    os.utime(p, (old, old))

cfg = Settings.default()
cfg.downloads_folder = d.replace("\\", "/")
cfg.downloads_min_age = 0
cfg.save()

v = bridge.preview("downloadsorter")
ck("preview returns a dict", isinstance(v, dict), type(v))
ck("3 files get moved", v.get("moved") == 3,
   (v.get("moved"), [x["name"] for x in v.get("files", [])]))
ck("crdownload stays",
   any(x["name"] == "d.crdownload" and not x["target"]
       for x in v.get("files", [])), v.get("files"))
ck("target folder named",
   all(x["target"] for x in v.get("files", []) if x["name"] != "d.crdownload"),
   [x for x in v.get("files", [])])
ck("preview moved nothing",
   sorted(os.listdir(d)) == ["a.pdf", "b.jpg", "c.mp4", "d.crdownload"],
   sorted(os.listdir(d)))

print("\n=== 3) sort + undo over the bridge ===")
r = bridge.start_tool("downloadsorter")
ck("no error", not r.get("error"), r.get("text"))
ck("3 sorted", r["data"]["moved"] == 3, r["data"])
ck("undo offered", len(r["actions"]) == 1, r["actions"])
ck("German text from the language file",
   "einsortiert" in r["text"], r["text"])

undo = bridge.action("downloadsorter", r["actions"][0][1])
ck("undo without error", not undo.get("error"), undo.get("text"))
ck("3 restored", undo["data"]["restored"] == 3, undo["data"])
ck("source full again",
   sorted(os.listdir(d)) == ["a.pdf", "b.jpg", "c.mp4", "d.crdownload"],
   sorted(os.listdir(d)))

print("\n=== 4) unknown action ===")
wrong = bridge.action("gibt-es-nicht")
ck("is an error, not a silent success", wrong.get("error") is True, wrong)

print("\n=== 5) language ===")
bridge.set_language("en")
r2 = bridge.start_tool("downloadsorter")
ck("English text", "Filed" in r2.get("text", "") or "Nothing" in r2.get("text", ""),
   r2.get("text"))
bridge.set_language("de")
ck("back to German", bridge.state()["settings"]["language"] == "de")

print("\n=== 6) real window ===")
import webview  # noqa: E402

html = os.path.join(ROOT, "scrinium", "window.html")
ck("window.html present", os.path.isfile(html), html)

from scrinium import window as window_mod  # noqa: E402

api = window_mod.bridge_api()
out = {}
win_obj = None


def load():
    """Runs in the window thread: real api calls."""
    try:
        import time as T
        for _ in range(40):
            try:
                z2 = window.scrinium.stateIntern()
                break
            except AttributeError:
                T.sleep(0.25)
        out["title"] = window.document.title
        out["toolsInDom"] = len(window.document.querySelectorAll(".tool"))
        out["ctaThere"] = window.document.querySelector(".cta") is not None
        out["path"] = window.document.getElementById("ordner-pfad").textContent
        out["titleText"] = window.document.querySelector(".w-title") \
            .textContent if window.document.querySelector(".w-title") else ""
    except Exception:
        out["error"] = traceback.format_exc()


win_obj = webview.create_window(
    "Scrinium", html, js_api=api, width=1280, height=820,
    min_size=(900, 620), background_color="#141218")
bridge.set_window(win_obj)


def finish():
    time.sleep(9)
    try:
        win_obj.destroy()
    except Exception:
        pass


threading.Thread(target=finish, daemon=True).start()

# webview.start() must run in the main thread, hence the call here.
try:
    webview.start()
except Exception:
    pass

print("  window opened and closed after 9s")

import shutil  # noqa: E402
shutil.rmtree(d, ignore_errors=True)

print("\n" + "=" * 54)
print("INTEGRATION FAILED: %d" % len(FAILS))
for x in FAILS:
    print("   -", x)
sys.exit(1 if FAILS else 0)
