"""Window title, footer, and the status area (lock icons + flags)."""
import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication, QLabel

app = QApplication([])
t.reset_fake_state()


def pix_labels(row):
    return [l for l in row.findChildren(QLabel) if l.pixmap() is not None and not l.pixmap().isNull()]


def text_labels(row):
    return [l.text() for l in row.findChildren(QLabel) if l.text()]


def dominant(pm):
    img, r, g = pm.toImage(), 0, 0
    for x in range(img.width()):
        for y in range(img.height()):
            c = img.pixelColor(x, y)
            if c.alpha() > 200:
                r, g = r + c.red(), g + c.green()
    return "green" if g > r else "red"


w = gui.Window(); w.show()
ver = gui.__version__
check(f"window title is 'Hide.me VPN GUI v{ver}'", w.windowTitle() == f"Hide.me VPN GUI v{ver}", w.windowTitle())
foot = [l.text() for l in w.findChildren(QLabel)]
check("footer shows version", f"v{ver}" in foot)
check("footer shows the credit", {"Developed by", "MantaRay2K", "with Claude AI assist"} <= set(foot))
check("footer shows the license", "GPL-3.0" in foot)


def foot_offset(win):
    """How far (pixels) the middle wording (from 'Developed by' to 'assist') is from the window's centre."""
    by, assist = win.credit_labels[0], win.credit_labels[1]
    left = by.mapTo(win, by.rect().topLeft()).x()
    right = assist.mapTo(win, assist.rect().topRight()).x()
    return (left + right) / 2 - win.width() / 2


app.processEvents()
for label, mode, width in (("compact 500", gui.layouts.COMPACT, 500), ("compact 640", gui.layouts.COMPACT, 640), ("full 1000", gui.layouts.FULL, 1000)):
    gui.layouts.switch(w, mode)
    w.resize(width, 700)
    for _ in range(3):
        app.processEvents()
    check(f"footer: the middle wording is centred ({label})", abs(foot_offset(w)) <= 1.5, foot_offset(w))
gui.layouts.switch(w, gui.layouts.COMPACT)
w.resize(500, 700)
app.processEvents()

r0, r1 = w.status.rows
w.active, w.enabled = set(), set(); w.update_status()
check("not connected: red open lock + text",
      len(pix_labels(r0)) == 1 and dominant(pix_labels(r0)[0].pixmap()) == "red" and "Not connected" in text_labels(r0))
check("not connected: boot row says Disabled", not r1.isHidden() and any("Disabled" in s for s in text_labels(r1)))

w.active, w.enabled = {"pl"}, {"pl"}; w.update_status()
check("connected: green closed lock + flag + country",
      len(pix_labels(r0)) == 2 and dominant(pix_labels(r0)[0].pixmap()) == "green" and "Poland (pl)" in text_labels(r0))
check("boot row: flag + country", not r1.isHidden() and len(pix_labels(r1)) == 2
      and "Poland (pl)" in text_labels(r1) and "Starts at boot:" in text_labels(r1))
check("plain-text summary", w.status.text() == "Connected: Poland (pl)\nStarts at boot: Poland (pl)", w.status.text())

w.active, w.enabled = {"de"}, {"pl", "fr"}; w.update_status()
check("several boot locations: a flag each, comma-separated",
      len(pix_labels(r1)) == 3 and any(s.endswith(",") for s in text_labels(r1)))

w.busy = True; w.status.show_text("Working…")
check("busy: plain text, no icons", not pix_labels(r0) and "Working…" in text_labels(r0))
w.busy = False

w.active = set(); w.update_status(); w.set_appearance("dark"); app.processEvents()
img = pix_labels(r0)[0].pixmap().toImage()
px = next(img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height()) if img.pixelColor(x, y).alpha() > 200)
check("dark theme uses the lighter red", px.name() == "#ff6b6b", px.name())
w.set_appearance("system")
# About box
from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtCore import QPointF
from PyQt6.QtGui import QKeyEvent, QMouseEvent


def click(widget, pos=None):  # own helpers: the AppImage leaves PyQt6.QtTest out
    pos = QPointF(widget.rect().center() if pos is None else pos)
    for kind, held in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                       (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        app.sendEvent(widget, QMouseEvent(kind, pos, widget.mapToGlobal(pos), Qt.MouseButton.LeftButton,
                                          held, Qt.KeyboardModifier.NoModifier))


def press(widget, key):
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(widget, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier))

from PyQt6.QtWidgets import QApplication

w.show(); t.pump(app)
check("info button matches the appearance button", w.info_btn.size() == w.theme_btn.size())
_x = lambda b: b.mapTo(w, b.rect().topLeft()).x()   # the buttons sit in their own block now: compare in window coordinates
check("info button sits between search and appearance",
      w.search.geometry().right() < _x(w.info_btn) < _x(w.theme_btn))
check("the window-switch button is the last of the small buttons",
      _x(w.theme_btn) < _x(w.mode_btn) and w.mode_btn.size() == w.theme_btn.size())
check("About starts hidden", not w.about.isVisible())
w.info_btn.click(); t.pump(app)
card = w.about.card.geometry()
check("info button opens About", w.about.isVisible())
check("About covers the window", w.about.geometry() == w.rect())
check("About panel is centred", (card.center() - w.rect().center()).manhattanLength() <= 4, (card, w.rect()))
check("About panel fits its text", card.height() >= w.about.card.layout().heightForWidth(card.width()), card)
click(w.about, card.topLeft() + QPoint(5, 5))
check("a click inside keeps it open", w.about.isVisible())
click(w.about, QPoint(4, 4))
check("a click outside closes it", not w.about.isVisible())
w.info_btn.click(); press(w.about, Qt.Key.Key_Escape)
check("Esc closes it", not w.about.isVisible())
w.info_btn.click(); w.resize(520, 760); t.pump(app)
check("About follows a window resize", w.about.geometry() == w.rect())
w.resize(1, 1); t.pump(app); w.about.open(); t.pump(app); w.grab()
check("About fits the smallest window", w.rect().contains(w.about.card.geometry()),
      (w.about.card.geometry(), w.rect()))
about_opened, popen = [], gui.subprocess.Popen
gui.subprocess.Popen = lambda args, **kw: about_opened.append(args[-1])
w.about.btn_github.click(); w.about.btn_license.click()
gui.subprocess.Popen = popen
check("About buttons open the repository and the license",
      about_opened == [gui.REPO_URL, gui.LICENSE_URL], about_opened)
w.about.btn_close.click()
check("About's Close closes it", not w.about.isVisible())
w.about.open(); w.resize(500, 700); t.pump(app)
w.activateWindow(); t.pump(app); w.about.setFocus()
for _ in range(3):
    press(QApplication.focusWidget() or w.about, Qt.Key.Key_Tab)
    check("Tab stays inside About", QApplication.focusWidget() in w.about.stops, QApplication.focusWidget())
app.sendEvent(w, QEvent(QEvent.Type.WindowDeactivate))
check("switching to another app closes it", not w.about.isVisible())
# Update window, opened by the version number. A local server stands in for GitHub.
import http.server
import os
import threading
import time

reply = {"tag": ""}


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        if self.path == "/releases/latest":
            self.send_response(302)
            self.send_header("Location", f"/releases/tag/{reply['tag']}" if reply["tag"] else "/releases")
        else:
            self.send_response(200)
        self.end_headers()

    do_GET = do_HEAD

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeGitHub)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.environ["no_proxy"] = "127.0.0.1"
gui.config.LATEST_URL = f"http://127.0.0.1:{server.server_port}/releases/latest"
version_label = next(l for l in w.findChildren(QLabel) if l.text() == f"v{ver}")
up = w.updates


def ask(tag):
    up.dismiss()
    reply["tag"] = tag
    click(version_label)
    end = time.time() + 5
    while up.checking and time.time() < end:
        t.pump(app, 0.05)
    return up.pill.kind


opened, real_popen = [], gui.subprocess.Popen
major, minor = gui.updatecheck.version_tuple(ver)[:2]
check("version tags compare as numbers", gui.updatecheck.version_tuple("v1.10") > gui.updatecheck.version_tuple("v1.9")
      and gui.updatecheck.version_tuple("v1.0_stable") == (1, 0) and gui.updatecheck.version_tuple("nightly") == ())
check("same release -> up to date", ask(f"v{ver}") == "current", up.pill.text)
check("clicking the version opens the window", up.isVisible())
check("newer release -> update available, with its number",
      ask(f"v{major}.{minor + 1}") == "update" and f"v{major}.{minor + 1}" in up.pill.text, up.pill.text)
check("older release -> this copy is newer", ask("v0.9") == "newer", up.pill.text)
check("no release -> says it couldn't check", ask("") == "error", up.pill.text)
gui.config.LATEST_URL = "http://127.0.0.1:9/releases/latest"
check("no connection -> says it couldn't check", ask(f"v{ver}") == "error", up.pill.text)
for width, height in ((500, 700), (w.minimumSizeHint().width(), w.minimumSizeHint().height())):
    w.resize(width, height); t.pump(app); w.grab()
    check(f"update panel fits a {width}x{height} window", w.rect().contains(up.card.geometry()),
          (up.card.geometry(), w.rect()))
check("Close is centred under the other two", up.btn_close.y() > up.btn_releases.geometry().bottom()
      and abs(up.btn_close.geometry().center().x() - up.card.width() / 2) <= 2)
gui.subprocess.Popen = lambda args, **kw: opened.append(args[-1])
up.btn_releases.click(); up.btn_github.click()
gui.subprocess.Popen = real_popen
check("buttons open Releases and the repository", opened == [gui.config.RELEASES_URL, gui.REPO_URL], opened)
up.btn_close.click()
check("Close closes it", not up.isVisible())
ask(f"v{ver}"); click(up, QPoint(4, 4))
check("a click outside closes it too", not up.isVisible())
server.shutdown()
t.finish()
