"""The connecting panel: it opens when a command that needs the password starts, stays open until the
command has finished, closes itself after a success and stays on an error. Every scenario uses its
own temp data folder."""
import sys
import tempfile
import time
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtCore import QEvent, QPoint, QPointF, QProcess, Qt
from PyQt6.QtGui import QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QApplication

app = QApplication([])
check("tests don't use QtTest (the AppImage leaves it out)", "PyQt6.QtTest" not in sys.modules)


def fresh():
    gui.config.USER_DIR = Path(tempfile.mkdtemp(prefix="hm-connecting-"))
    t.reset_fake_state()
    for name in ("slow", "fail_start", "fail_notfound", "cancel_pkexec"):
        t.flag(name, False)


def click(widget, pos=None, button=Qt.MouseButton.LeftButton):  # own helpers: the AppImage leaves QtTest out
    pos = QPointF(widget.rect().center() if pos is None else pos)
    for kind, held in ((QEvent.Type.MouseButtonPress, button), (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        app.sendEvent(widget, QMouseEvent(kind, pos, widget.mapToGlobal(pos), button, held, Qt.KeyboardModifier.NoModifier))


def press(widget, key):
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(widget, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier))


def new_window():
    w = gui.Window()
    w.resize(460, 700)
    w.show()
    t.pump(app, 0.1)
    return w


def run_and_wait(w, button):
    """Click a button, then wait for its command to finish (the panel stays up, so it can be looked at)."""
    button.click()
    return t.wait_idle(app, w)


def wait_closed(pan, seconds=4):
    end = time.time() + seconds
    while pan.isVisible() and time.time() < end:
        t.pump(app, 0.05)
    return not pan.isVisible()


def ring_pixels(pan):
    """The banner as an image, and the colours on the ring around the flag."""
    t.pump(app, 0.05)
    img = pan.banner.grab().toImage()
    cx, cy, r = img.width() / 2, 56, 45
    import math
    around = [img.pixelColor(round(cx + r * math.cos(math.radians(a))), round(cy - r * math.sin(math.radians(a))))
              for a in range(0, 360, 5)]
    return img, around


PL, RS = gui.name_of("pl"), gui.name_of("rs")

# ---- Start: opens at once, stays until the command is done -------------------------------------
fresh()
t.flag("slow")                       # the fake `systemctl start` takes a second
w = new_window()
pan = w.connecting
w.select_code("pl")
check("the panel starts closed", not pan.isVisible() and pan.state == "idle")
w.btn_start.setFocus()
w.btn_start.click()
check("Start opens it at once", pan.isVisible() and pan.state == "working" and w.busy)
check("it covers the window", pan.geometry() == w.rect())
check("it says what is happening", pan.message.text() == f"Connecting to {PL}…", pan.message.text())
check("it shows the country flag", pan.banner.flag is not None and pan.banner.code == "pl")
check("the banner is named for screen readers", "Connecting" in pan.banner.accessibleName() and "PL" in pan.banner.accessibleName())
check("Close can't be used while it works", not pan.btn_close.isEnabled())

phase = pan.banner.phase()
t.pump(app, 0.25)
check("the progress animation runs", pan.spin.isActive() and pan.banner.phase() != phase, (phase, pan.banner.phase()))
img, ring = ring_pixels(pan)
amber = [c for c in ring if c.red() > 200 and c.green() > 100 and c.blue() < 150]
check("the comet is amber while connecting", len(amber) >= 3, len(amber))

press(pan, Qt.Key.Key_Escape)
check("Esc doesn't close it while it works", pan.isVisible())
click(pan, QPoint(4, 4))
check("a click outside doesn't either", pan.isVisible())
pan.btn_close.click()
check("Close does nothing while it works", pan.isVisible())
app.sendEvent(w, QEvent(QEvent.Type.WindowDeactivate))  # what the password prompt does to the window
check("switching to the password prompt doesn't close it", pan.isVisible())
check("the command is still running", w.busy)
check("the window buttons are off while it works", not w.btn_start.isEnabled() and not w.btn_stop.isEnabled())

check("the command finishes", t.wait_idle(app, w))
t0 = time.time()
check("the panel stays to show the result", pan.isVisible() and pan.state == "done")
check("it says it worked", pan.message.text() == f"Connected to {PL}.", pan.message.text())
check("the title changes too", pan.banner.title == "Connected" and pan.banner.state == "done")
check("the animation has stopped", not pan.spin.isActive())
check("Close can be used now", pan.btn_close.isEnabled())
img, ring = ring_pixels(pan)
check("the ring is green when it worked", all(c.green() > 150 and c.red() < 120 for c in ring[:1] + ring[18:19] + ring[36:37]),
      [c.name() for c in ring[:1]])
t.pump(app, 0.6)
check("the result is still there after half a second", pan.isVisible())
check("it closes by itself", wait_closed(pan))
shown = time.time() - t0
check("after 1 to 2 seconds", 1.2 <= shown <= 2.2, f"{shown:.2f}s")
log = w.logw.toPlainText()
check("the log still shows the command and its result", "$ start" in log and "✓ Done" in log, log)
check("Recent is still recorded after a successful Start", w.recent[:1] == ["pl"], w.recent)
check("the status area is up to date", "pl" in w.active)
check("the buttons are back", w.btn_stop.isEnabled() and not w.busy)
check("the keyboard goes back to the Start button", w.focusWidget() is w.btn_start, w.focusWidget())
w.close()

# ---- the other commands: Stop, Enable, Disable --------------------------------------------------
fresh()
w = new_window()
pan = w.connecting
t.set_active("rs")
w.refresh_state(force=True)
w.btn_stop.setFocus()
w.btn_stop.click()
check("Stop opens it at once", pan.isVisible() and pan.state == "working")
check("it names the country being left", pan.message.text() == f"Disconnecting from {RS}…" and pan.banner.code == "rs", pan.message.text())
check("Stop finishes", t.wait_idle(app, w))
check("it says it is disconnected", pan.state == "done" and pan.message.text() == f"Disconnected from {RS}.", pan.message.text())
press(pan, Qt.Key.Key_Escape)
check("Esc closes a result early", not pan.isVisible() and not pan.close_timer.isActive())
check("the keyboard goes to the list when Stop is now off", not w.btn_stop.isEnabled() and w.focusWidget() is w.listw, w.focusWidget())
check("Stop does not touch Recent", w.recent == [])

t.set_active("rs", "de")
w.refresh_state(force=True)
w.btn_stop.click()
check("two connections: no single flag, a general number", pan.banner.code is None and pan.banner.number == "VPN" and "2 locations" in pan.message.text(), pan.message.text())
t.wait_idle(app, w)
pan.btn_close.click()
check("Close closes a result", not pan.isVisible())

w.select_code("pl")
w.btn_enable.click()
check("Enable opens it", pan.isVisible() and pan.message.text() == f"Setting {PL} to start at boot…", pan.message.text())
t.wait_idle(app, w)
check("it says Poland will start at boot", pan.state == "done" and pan.message.text() == f"{PL} will start at boot.", pan.message.text())
click(pan, QPoint(4, 4))
check("a click outside closes a result", not pan.isVisible())
check("Poland is enabled", "pl" in w.enabled)

w.btn_disable.click()
check("Disable opens it, with the flag of the one that starts at boot", pan.isVisible() and pan.banner.code == "pl" and "Turning off" in pan.message.text())
t.wait_idle(app, w)
check("it says start at boot is off", pan.state == "done" and pan.message.text() == "Start at boot is off.", pan.message.text())
check("nothing is enabled now", not w.enabled)
wait_closed(pan)
w.close()

# ---- errors stay open ----------------------------------------------------------------------------
fresh()
t.flag("fail_start")
w = new_window()
pan = w.connecting
w.select_code("pl")
click_ok = run_and_wait(w, w.btn_start)
check("a failing Start finishes", click_ok)
check("the panel stays open on an error", pan.isVisible() and pan.state == "error")
check("it says what failed", pan.message.text() == f"Could not connect to {PL}.", pan.message.text())
check("it shows the error text", "failed" in pan.detail.text().lower() and "hide.me@pl.service" in pan.detail.text(), pan.detail.text())
check("it points to the log", not pan.note.isHidden())
check("the banner is red with the title", pan.banner.state == "error" and pan.banner.title == "Connection failed")
img, ring = ring_pixels(pan)
check("the ring is red", all(c.red() > 200 and c.green() < 120 for c in ring[:1] + ring[18:19] + ring[36:37]), [c.name() for c in ring[:1]])
check("Close is ready and has the keyboard", pan.btn_close.isEnabled() and pan.btn_close.hasFocus() or pan.focusWidget() is pan.btn_close)
t.pump(app, 2.5)
check("it is still open after 2.5 seconds", pan.isVisible())
app.sendEvent(w, QEvent(QEvent.Type.WindowDeactivate))
check("switching to another window doesn't close it", pan.isVisible())
check("the log has the failure", "✗ Failed (exit code 1)" in w.logw.toPlainText())
check("Recent is not recorded after a failure", w.recent == [])
check("the window buttons work again behind it", not w.busy and w.btn_start.isEnabled())
press(pan, Qt.Key.Key_Escape)
check("Esc closes an error", not pan.isVisible())

run_and_wait(w, w.btn_start)
check("a second failure opens it again", pan.isVisible() and pan.state == "error")
click(pan, pan.card.geometry().center())
check("a click inside it keeps it open", pan.isVisible())
click(pan, QPoint(4, 4))
check("a click outside closes an error", not pan.isVisible())

run_and_wait(w, w.btn_start)
press(pan.btn_close, Qt.Key.Key_Return)
check("Enter on Close closes it", not pan.isVisible())
run_and_wait(w, w.btn_start)
pan.btn_close.click()
check("Close closes an error", not pan.isVisible())
t.flag("fail_start", False)
w.close()

fresh()
t.flag("fail_notfound")
w = new_window()
pan = w.connecting
w.select_code("pl")
run_and_wait(w, w.btn_start)
check("a missing CLI program is explained", pan.state == "error" and "program hide.me CLI installed" in pan.detail.text(), pan.detail.text())
pan.btn_close.click()
t.flag("fail_notfound", False)

t.flag("cancel_pkexec")
run_and_wait(w, w.btn_start)
check("a cancelled password is an error too", pan.state == "error" and pan.message.text() == "Authentication was cancelled or failed.", pan.message.text())
check("and it shows what pkexec said", "Not authorized" in pan.detail.text(), pan.detail.text())
t.pump(app, 0.3)
check("it stays open", pan.isVisible())
pan.btn_close.click()
t.flag("cancel_pkexec", False)

pan.begin(gui.make_job("start", ["pl"]))
w.proc = None
w.on_process_error(QProcess.ProcessError.FailedToStart)
check("pkexec that can't start shows an error", pan.state == "error" and "pkexec" in pan.message.text() and "polkit" in pan.detail.text(), pan.message.text())
pan.btn_close.click()
check("and it can be closed", not pan.isVisible())

# ---- details of the panel itself -------------------------------------------------------------------
pan.begin(gui.make_job("start", ["pl"]))
pan.fail("a very long line of error text " * 30 + "\n" + "\n".join(f"line {i}" for i in range(20)))
check("a long error is cut short", len(pan.detail.text()) <= gui.overlays.ERROR_CHARS and pan.detail.text().count("\n") < gui.overlays.ERROR_LINES, len(pan.detail.text()))
check("the full text is not lost, the log has it", pan.state == "error")
w.resize(1, 1)
t.pump(app, 0.1)
check("the panel fits the smallest window, even with a long error", w.rect().contains(pan.card.geometry()), (pan.card.geometry(), w.rect()))
w.resize(460, 700)
t.pump(app, 0.1)
pan.btn_close.click()

pan.succeed()
check("a success starts the close timer", pan.close_timer.isActive())
pan.begin(gui.make_job("stop", ["pl"]))
check("a new command cancels it", not pan.close_timer.isActive() and pan.state == "working" and pan.isVisible())
pan.succeed()
pan.dismiss()
check("closing a result stops the timer", not pan.close_timer.isActive() and not pan.isVisible())

pan.begin(gui.make_job("start", ["xx"]))
t.pump(app, 0.1)
check("a country without a flag image shows the app icon and doesn't fail", pan.banner.flag is None and not pan.banner.grab().isNull())
pan.fail("x")
pan.btn_close.click()
pan.begin(gui.make_job("other", label="systemctl something"))
check("any other command gets a general panel", pan.message.text() == "systemctl something…" and pan.banner.number == "VPN", pan.message.text())
pan.succeed()
check("with general words", pan.message.text() == "Done." and pan.banner.title == "Done")
pan.dismiss()

check("the window is tall enough for the longest panel", w.minimumHeight() >= pan.tallest() + 12, (w.minimumHeight(), pan.tallest()))
w.close()
t.finish()
