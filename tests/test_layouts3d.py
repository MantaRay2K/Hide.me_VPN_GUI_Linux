"""Going back and forth between the compact and the full window (layouts.switch) with the globe in it.

Bug found 2026-12-28: with the 3D Hardware globe (or Auto), changing the window size a little, going compact and going back to
full (or switching dark/light in between) crashed the app ("Assertion '__n < this->size()' failed" in Qt Quick 3D, or a
segmentation fault). Cause: `layouts.apply` parked the widgets of the old layout on a throw-away widget, so the 3D globe (a
QQuickWidget) left its window and came back. The first part below runs everywhere: no widget may ever change its parent while
the window is switched. The second part needs OpenGL (`xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_layouts3d.py`)."""
import time

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtCore import QEvent, QObject  # noqa: E402
from PyQt6.QtGui import QGuiApplication  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import globedata, globeprobe, layouts  # noqa: E402

app = QApplication([])
layouts.keep_on_screen = lambda w: None
t.reset_fake_state()
gui.config.USER_DIR.mkdir(parents=True, exist_ok=True)


class Spy(QObject):
    """Writes down every time a widget gets another parent."""

    def __init__(self, widget, window):
        super().__init__(widget)
        self.window, self.moves, self.widget = window, [], widget
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ParentChange and obj.parentWidget() is not self.window:
            self.moves.append(obj.parentWidget())
        return False


check("the globe map data exists for this test", globedata.available())
w = gui.Window()
settings = w.appearance.settings
if QGuiApplication.platformName() != "offscreen":
    from data_hm_vpn import globe3d  # noqa: E402
    settings.setValue("globe/engine", "3d")
    globeprobe.remember(settings, "ok", globe3d.choose_format() or "qt3d")
w.show()
t.pump(app)
layouts.switch(w, layouts.FULL)
t.pump(app, 0.5)
pane = w.right_pane
check("the full window has its globe pane", pane is not None and pane.parentWidget() is w and w.layout_mode == layouts.FULL)
spies = [Spy(x, w) for x in layouts.managed(w)]
for i in range(4):
    layouts.switch(w, layouts.COMPACT)
    t.pump(app, 0.1)
    w.set_appearance("light" if i % 2 == 0 else "dark")
    w.resize(w.width() + 1, w.height())
    t.pump(app, 0.1)
    layouts.switch(w, layouts.FULL)
    t.pump(app, 0.1)
check("eight window switches: no widget was ever moved to another parent", all(not s.moves for s in spies), [(type(s.widget).__name__, s.moves) for s in spies if s.moves])
check("... the globe pane is still a child of the window and shown", pane.parentWidget() is w and pane.isVisible() and w.layout_mode == layouts.FULL)
layouts.switch(w, layouts.COMPACT)
t.pump(app, 0.1)
check("compact: the globe pane is hidden, still a child of the window", not pane.isVisible() and pane.parentWidget() is w)
check("the window has exactly one layout and the same widgets are in it", w.layout() is not None and w.layout().parentWidget() is w)

# ---------------------------------------------------------------- the real 3D globe (needs OpenGL)
panel = w.globe_panel
layouts.switch(w, layouts.FULL)
t.pump(app, 0.3)
if QGuiApplication.platformName() == "offscreen":
    print("note: this platform has no OpenGL, so the 3D globe part is NOT tested (run it under xvfb-run with QT_QPA_PLATFORM=xcb)")
else:
    end = time.time() + 20
    while time.time() < end and not (panel.running == "3d" and panel.view.frames_total > 2):
        t.pump(app, 0.1)
    if panel.running != "3d" or panel.view.frames_total <= 2:
        print("note: the 3D globe did not start here (no usable OpenGL), so the 3D part is NOT tested")
    else:
        check("the 3D globe is on screen and draws", panel.running == "3d" and panel.view.frames_total > 2)
        alive = True
        for i in range(6):
            frames = panel.view.frames_total
            layouts.switch(w, layouts.COMPACT)
            t.pump(app, 0.2)
            if i % 3 == 0:
                w.set_appearance("light")
            elif i % 3 == 1:
                w.set_appearance("dark")
            if i % 2 == 0:
                w.resize(w.width() + 1, w.height() + 1)      # a size that is not the one it was left at
            t.pump(app, 0.2)
            layouts.switch(w, layouts.FULL)
            end = time.time() + 8
            while time.time() < end and panel.view.frames_total <= frames + 1:
                t.pump(app, 0.1)
            alive = alive and panel.running == "3d" and panel.view.frames_total > frames + 1
        check("six rounds of compact, dark/light, a new size and full: the app lives and the 3D globe draws again every time", alive,
              (panel.running, panel.view.frames_total))
        w.set_appearance("light")
        t.pump(app, 0.5)
        w.set_appearance("dark")
        t.pump(app, 0.5)
        check("dark / light in the full window works too", panel.running == "3d")
        layouts.switch(w, layouts.COMPACT)
        t.pump(app, 0.2)
        before = panel.view.frames_total
        t.pump(app, 0.8)
        check("the compact window costs nothing: the 3D globe draws no frames while hidden", panel.view.frames_total - before <= 1, panel.view.frames_total - before)
t.finish()
