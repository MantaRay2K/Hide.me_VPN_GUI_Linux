"""The Easter egg (globeegg.py): it plugs into both globes, draws without errors at every moment, starts only where it should, and
stops when the globe is hidden. With OpenGL (run it under `xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_globeegg.py`) it is
also drawn over the 3D globe. Nothing is said here about what the egg shows."""
import sys
import tempfile
import time
from pathlib import Path

import common as t
from common import check

sys.path.insert(0, str(t.REPO))
from PyQt6.QtCore import QPointF, QSettings  # noqa: E402
from PyQt6.QtGui import QImage, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import globecfg, globeegg, globeprobe, globepanel  # noqa: E402
from data_hm_vpn.globesoft import GlobeView  # noqa: E402

app = QApplication.instance() or QApplication([])
tmp = Path(tempfile.mkdtemp(prefix="hm-globeegg-"))


def pump(seconds, until=None):
    end = time.time() + seconds
    while time.time() < end and not (until and until()):
        app.processEvents()
        time.sleep(0.01)
    return bool(until and until())


source = Path(globeegg.__file__).read_text(encoding="utf-8")
check("the module needs neither QtTest nor QtSvg", "QtTest" not in source and "QtSvg" not in source)

# ---------------------------------------------------------------- plugging in
view = GlobeView(globecfg.defaults())
check("a bare globe has no egg", view.ufo is None and view.hint is None)
view.resize(420, 420)
globeegg.attach(view)
ufo, hint = view.ufo, view.hint
check("attach gives the globe both layers", isinstance(ufo, globeegg.UfoShow) and isinstance(hint, globeegg.TrekHint))
globeegg.attach(view)
check("attaching twice changes nothing", view.ufo is ufo and view.hint is hint)

# ---------------------------------------------------------------- every moment can be drawn
ufo.setGeometry(view.rect())
bad, filled = [], 0
steps = [i * 0.25 for i in range(int(ufo.DURATION / 0.25) + 2)]
for tt in steps:
    img = QImage(420, 420, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    painter = QPainter(img)
    try:
        ufo.paint_at(painter, tt)
    except Exception as error:                       # any error at any moment is a failure
        bad.append((tt, repr(error)))
    painter.end()
    if any(img.pixelColor(x, y).alpha() for x in range(0, 420, 6) for y in range(0, 420, 6)):
        filled += 1
check("every moment of the show draws without an error", not bad, bad[:3])
check("... and most moments have something in them", filled > len(steps) * 0.7, (filled, len(steps)))
img = QImage(420, 420, QImage.Format.Format_ARGB32_Premultiplied)
img.fill(0)
painter = QPainter(img)
ufo.paint_at(painter, ufo.DURATION + 1.0)
painter.end()
check("after the end nothing is left on the picture", not any(img.pixelColor(x, y).alpha() for x in range(0, 420, 6) for y in range(0, 420, 6)))

# ---------------------------------------------------------------- where it starts
view.show()
cx, cy, R = view.geom()
far = QPointF(cx + R * 1.6, cy)
view.zoom = 1.0
view.maybe_ufo(far)
check("a click in space does nothing while zoomed in", not ufo.running)
view.zoom = view.ZMIN
view.maybe_ufo(QPointF(cx, cy))
check("a click on the earth does nothing", not ufo.running)
view.maybe_ufo(far)
check("zoomed all the way out, a click in space starts it", ufo.running and ufo.t == 0.0 and ufo.isVisible())
ufo.t = ufo.DURATION - 0.01
pump(0.3, lambda: not ufo.running)
check("it ends by itself and goes away", not ufo.running and not ufo.isVisible() and not ufo.timer.isActive())

# ---------------------------------------------------------------- the clue
view.zoom = view.ZMIN
hint.check()
check("zoomed all the way out the clue starts", hint.on and hint.timer.isActive() and hint.isVisible())
view.zoom = 1.0
hint.check()
pump(2.5, lambda: not hint.isVisible())
check("zoom in and it fades and goes away", not hint.on and not hint.isVisible() and not hint.timer.isActive())
view.zoom = view.ZMIN
hint.check()
pump(0.1)
img = hint.grab().toImage()
check("the clue can be drawn", not img.isNull())
view.zoom = 1.0
hint.check()
pump(2.5, lambda: not hint.isVisible())

# ---------------------------------------------------------------- nothing runs while the globe is hidden
view.zoom = view.ZMIN
view.maybe_ufo(far)
view.hide()
pump(0.3, lambda: not ufo.running)
check("hiding the globe ends the show", not ufo.running and not ufo.timer.isActive())
hint.check()
view.hint.on = True
view.hint.t = 0.0
view.hint.timer.start(16)
pump(0.2, lambda: not view.hint.timer.isActive())
check("hiding the globe stops the clue's timer", not view.hint.timer.isActive())
view.show()
pump(0.1, lambda: view.hint.timer.isActive())
check("... and showing it again goes on", view.hint.timer.isActive())
view.zoom = 1.0
view.hint.check()
pump(2.5, lambda: not view.hint.isVisible())

# ---------------------------------------------------------------- the globe panel gives it to both globes
s = QSettings(str(tmp / "panel.ini"), QSettings.Format.IniFormat)
panel = globepanel.GlobePanel(s)
panel.resize(400, 400)
check("the globe in the panel has the egg", panel.view.ufo is not None and panel.view.hint is not None)
panel.swap_view("2d")
check("... and so has a globe that swaps in", panel.view.ufo is not None and panel.view.hint is not None and panel.view.ufo.parent() is panel.view)

if app.platformName() in ("offscreen", "minimal"):
    print("note: no OpenGL on this test platform, so the egg over the 3D globe is NOT tested")
else:
    s3 = QSettings(str(tmp / "3d.ini"), QSettings.Format.IniFormat)
    s3.setValue("globe/engine", "3d")
    try:
        from data_hm_vpn import globe3d
        globeprobe.remember(s3, "ok", globe3d.choose_format() or "qt3d")
        p3 = globepanel.GlobePanel(s3)
    except ImportError as error:
        p3 = None
        print(f"note: Qt Quick 3D is missing here ({error}); the egg over the 3D globe is NOT tested")
    if p3 is not None:
        p3.resize(400, 400)
        p3.show()
        pump(12, lambda: p3.running != "3d" or p3.view.frames_total > 3)
        if p3.running != "3d":
            print("note: the 3D globe cannot run here, so the egg over it is NOT tested")
        else:
            v = p3.view
            check("the 3D globe has the egg, above the Qt Quick picture", v.ufo is not None and v.hint is not None
                  and v.children().index(v.ufo) > v.children().index(v.qw))
            before = p3.windowHandle().screen().grabWindow(p3.winId()).toImage()
            v.zoom = v.ZMIN
            v.maybe_ufo(QPointF(v.geom()[0] + v.geom()[2] * 1.6, v.geom()[1]))
            v.ufo.timer.stop()
            v.ufo.t = 8.0
            v.ufo.update()
            pump(0.6)
            after = p3.windowHandle().screen().grabWindow(p3.winId()).toImage()
            changed = sum(1 for x in range(0, 400, 4) for y in range(0, 400, 4) if before.pixel(x, y) != after.pixel(x, y))
            check("the egg is drawn over the 3D globe", changed > 150, changed)
        p3.hide()
panel.hide()
t.finish()
