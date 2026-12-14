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
check(f"window title is 'hide.me VPN GUI v{ver}'", w.windowTitle() == f"hide.me VPN GUI v{ver}", w.windowTitle())
foot = [l.text() for l in w.findChildren(QLabel)]
check("footer shows version", f"v{ver}" in foot)
check("footer shows the credit", {"Built by", "MantaRay2K", "with Claude AI assist"} <= set(foot))
check("footer shows the license", "GPL-3.0" in foot)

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
t.finish()
