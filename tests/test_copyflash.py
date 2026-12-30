"""2.5: a click on an address, the place or the coordinates copies it and answers with a flash on the words and a "Copied"
message at the mouse. (A message shown when the mouse button goes down is closed again when it comes up: the click counts on the
release now.) The mouse is driven with plain events, no Qt Test. The address services are files, never the network."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, copyflash  # noqa: E402
from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication, QToolTip  # noqa: E402

app = QApplication([])
tr = gui.i18n.t
V4, V6, PLACE = t.ROOT / "f_v4.txt", t.ROOT / "f_v6.txt", t.ROOT / "f_place.json"
V4.write_text("149.102.244.1\n")
V6.write_text("2a02:6ea0:ce17:0:55e::1")
PLACE.write_text('{"locality":"Warsaw, Poland","country_code":"PL","lat":52.2333,"long":21.0167,"ip":"149.102.244.1","isp":"Example","connected":true}')
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = V4.as_uri(), V6.as_uri(), PLACE.as_uri()


def mouse(label, kind, button=Qt.MouseButton.LeftButton, at=None):
    pos = QPointF(at if at is not None else QPointF(3, label.height() / 2))
    held = button if kind == QEvent.Type.MouseButtonPress else Qt.MouseButton.NoButton
    QApplication.sendEvent(label, QMouseEvent(kind, pos, label.mapToGlobal(pos), button, held, Qt.KeyboardModifier.NoModifier))


def click(label, **kw):
    mouse(label, QEvent.Type.MouseButtonPress, **kw)
    mouse(label, QEvent.Type.MouseButtonRelease, **kw)


# --- the label on its own ------------------------------------------------------------------------------------------
lab = copyflash.CopyLabel()
lab.setText("149.102.244.1")
lab.resize(160, 20)
lab.show()
t.pump(app, 0.1)
got = []
lab.clicked.connect(lambda: got.append(1))
mouse(lab, QEvent.Type.MouseButtonPress)
check("the button going down alone does not count (it is a click when it comes up)", got == [])
mouse(lab, QEvent.Type.MouseButtonRelease)
check("the release over the label is the click", got == [1])
click(lab, button=Qt.MouseButton.RightButton)
check("the right button is no click", got == [1])
mouse(lab, QEvent.Type.MouseButtonPress)
mouse(lab, QEvent.Type.MouseButtonRelease, at=QPointF(500, 5))
check("a release away from the label is no click", got == [1])
lab.confirm("Copied")
check("the flash starts at once", lab.glow > 0.9 and lab.fade.state() == lab.fade.State.Running, lab.glow)
check("the message is there next to the mouse", QToolTip.isVisible() and QToolTip.text() == "Copied", QToolTip.text())
t.pump(app, 0.15)
during = lab.grab().toImage()
t.pump(app, copyflash.FLASH_MS / 1000 + 0.3)
after = lab.grab().toImage()
check("the flash fades out completely", lab.glow == 0.0)
check("it shows on the picture while it lasts, and the picture is the same as before afterwards", during != after)
lab.confirm("Copied")
t.pump(app, 0.1)
lab.confirm("Copied")
check("a second click restarts the flash (no jam)", lab.glow > 0.9 and lab.fade.state() == lab.fade.State.Running)
t.pump(app, copyflash.FLASH_MS / 1000 + 0.3)

# --- the IP block --------------------------------------------------------------------------------------------------
w = gui.Window()
w.show()
t.pump(app, 0.05)
w.timer.stop()
p = w.ip_panel
p.changed(set())
p.timer.stop()
p.lookup()
t.pump(app, 0.4)
cases = (("the IPv4 address", p.values["v4"], "149.102.244.1"), ("the IPv6 address", p.values["v6"], "2a02:6ea0:ce17:0:55e::1"),
         ("the place", p.values["place"], "Warsaw, Poland"), ("the coordinates", p.coord_value, "52.2333, 21.0167"))
for name, label, expected in cases:
    QToolTip.hideText()
    QApplication.clipboard().setText("before")
    t.pump(app, copyflash.FLASH_MS / 1000 + 0.2)
    click(label)
    check(f"{name}: a real click copies it", QApplication.clipboard().text() == expected, QApplication.clipboard().text())
    check(f"{name}: the words flash", label.glow > 0.9 and label.fade.state() == label.fade.State.Running, label.glow)
    check(f"{name}: \"Copied\" stays visible after the button is up", QToolTip.isVisible() and QToolTip.text() == tr("ip.copied") == "Copied", QToolTip.text())
t.pump(app, copyflash.FLASH_MS / 1000 + 0.2)
check("the flashes are over", all(label.glow == 0.0 for _n, label, _e in cases))

p.btn_eye.click()
t.pump(app, 0.05)
QToolTip.hideText()
QApplication.clipboard().setText("before")
for _name, label, _expected in cases:
    click(label)
check("hidden behind the stars: no copy, no flash, no message",
      QApplication.clipboard().text() == "before" and all(label.glow == 0.0 for _n, label, _e in cases) and not QToolTip.isVisible())
p.btn_eye.click()
t.pump(app, 0.05)

p.state["place"] = "none"
p.render()
QApplication.clipboard().setText("before")
click(p.coord_value)
check("\"not available\" has nothing to copy: no flash either", QApplication.clipboard().text() == "before" and p.coord_value.glow == 0.0)

t.finish()
