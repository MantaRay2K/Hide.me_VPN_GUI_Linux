"""Light / Dark / System appearance. Optional argument: a Qt style to pretend is the desktop's
native one, e.g. `Windows` (stands in for Breeze on Plasma)."""
import os
import sys

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication

app = QApplication([])
if len(sys.argv) > 1 and not app.setStyle(sys.argv[1]):
    print(f"SKIP style {sys.argv[1]!r} not available here")
    print("== 0 passed, 0 failed (skipped)")
    sys.exit(0)
SCHEME = os.environ["FAKE_SCHEME"]


def set_scheme(v):
    open(SCHEME, "w").write(str(v))     # what the (fake) desktop portal reports: 0 none, 1 dark, 2 light


def window_color():
    return app.palette().window().color().name()


orig_style, orig_color = app.style().objectName(), window_color()
native = orig_style.lower() != "fusion"
w = gui.Window()
print(f"# scenario: {'native style ' + orig_style if native else 'Fusion (like the AppImage)'}")

if not native:
    check("fresh install defaults to System", w.appearance.mode == "system")
    set_scheme(0); w.appearance.apply()
    check("System without a preference -> light", window_color() == "#efefef", window_color())
    set_scheme(1); w.appearance.apply()
    check("System follows the portal: dark", window_color() == "#2b2d31", window_color())
    set_scheme(2); w.appearance.apply()
    check("System follows a live change back to light", window_color() == "#efefef", window_color())
    set_scheme(1); w.appearance.apply()
    w.set_appearance("light")
    check("explicit Light overrides a dark desktop", window_color() == "#efefef")
    w.set_appearance("dark")
    check("explicit Dark", window_color() == "#2b2d31")
    set_scheme(2); w.appearance.apply()
    check("explicit Dark ignores desktop changes", window_color() == "#2b2d31")
    w.set_appearance("system")
    check("back to System (desktop = light)", window_color() == "#efefef")
    w.set_appearance("dark")
    again = gui.Window()
    check("choice is remembered across restarts", again.appearance.mode == "dark" and window_color() == "#2b2d31")
    again.set_appearance("system")
else:
    check("System keeps the native style and palette",
          app.style().objectName().lower() == orig_style.lower() and window_color() == orig_color)
    w.set_appearance("dark")
    check("Dark switches to Fusion + dark palette", app.style().objectName().lower() == "fusion" and window_color() == "#2b2d31")
    w.set_appearance("light")
    check("Light -> Fusion + light palette", app.style().objectName().lower() == "fusion" and window_color() == "#efefef")
    w.set_appearance("system")
    check("System restores the native style and original palette",
          app.style().objectName().lower() == orig_style.lower() and window_color() == orig_color)


def icon_bytes(mode):
    img = gui.theme.appearance_icon(mode, gui.QColor("#000000")).pixmap(20, 20).toImage()
    return bytes(img.constBits().asarray(img.sizeInBytes()))


check("sun, moon and system icons are all different", len({icon_bytes(m) for m in ("light", "dark", "system")}) == 3)
w.set_appearance("dark"); a = w.theme_btn.toolTip()
w.set_appearance("light"); b = w.theme_btn.toolTip()
check("button tooltip follows the mode", (a, b) == ("Appearance: Dark", "Appearance: Light"), (a, b))
w.set_appearance("system")
t.finish()
