"""Re-render the WIKI pictures from the real app (2.5). Use via tests/render_wiki_images.sh [output dir].
Every wiki picture is DARK, never light, and is made at 2x (QWidget.render into a pixmap with a device pixel ratio of 2).
Fake data like tests/render_screenshots.py: connected to Serbia, Poland starts at boot, made-up documentation addresses (203.0.113.x, 2001:db8::).
The AppImage-only parts (Install to the system, Update now) are shown by pretending that the app runs from a file in the fake Downloads folder.

  step1 step2 step3 status-on status-off   the three first steps and the lock lines (Home page, Every button)
  buttons                                  the compact window with numbers 1 to 12 (Every button)
  cities                                   the United States opened with its cities
  ip-block                                 the addresses, place and coordinates (Address and map)
  globe, map                               the full window with numbers, and the map under the globe
  settings, settings-vpn, settings-globemap, settings-installs      the four tabs of Settings
  uninstall                                the window that asks what to do with your settings
  update, update-now, update-progress      the version window (up to date / newer release) and the update window
(globe-advanced.png and globe-colors.png, the Globe Advanced Settings pictures, are not made here: that window did not change.)"""
import json
import os
import sys
import tempfile
from pathlib import Path

import common as t

home = Path(os.environ["HOME"])
fake_app = home / "Downloads" / "hideme-vpn-gui-2.5-x86_64.AppImage"
fake_app.parent.mkdir(parents=True, exist_ok=True)
fake_app.write_text("#!/bin/sh\n")
os.environ["APPIMAGE"] = str(fake_app)                       # "the app runs from an AppImage" (Settings > Installs, Update now)
release = Path(tempfile.mkdtemp(prefix="hm-wiki-release-"))
os.environ["HIDEME_UPDATE_TEST_DIR"] = str(release)          # a fake GitHub release: no network

gui = t.load_gui()
out = Path(sys.argv[1]) if len(sys.argv) > 1 else t.ROOT / "wiki_images"
out.mkdir(parents=True, exist_ok=True)

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QRegion  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import updater  # noqa: E402

app = QApplication([])
app.setWindowIcon(gui.app_icon())
SCALE = 2
BACKDROP = QColor(43, 45, 49)          # behind the small crops
STAGE = QColor(20, 24, 28)             # behind the numbered pictures
ORANGE = QColor(245, 130, 32)

t.reset_fake_state(); t.set_active("rs"); t.set_enabled("pl")
(gui.config.USER_DIR / "marks.json").write_text(json.dumps({"version": 1, "favorites": ["rs", "pl", "de"],
    "tags": {"rs": ["discord", "reddit"], "pl": ["reddit"], "de": ["discord"]}}), encoding="utf-8")
settings = gui.settings.app_settings()
settings.setValue("recent", "rs pl de")
settings.setValue("globe/home", "ca")
(t.ROOT / "wiki_v4.txt").write_text("203.0.113.42\n")
(t.ROOT / "wiki_v6.txt").write_text("2001:db8:7a3::42")
(t.ROOT / "wiki_place.json").write_text('{"locality":"Belgrade, Serbia","country_code":"RS","lat":44.8125,"long":20.4612,'
                                        '"ip":"203.0.113.42","isp":"Example Network Ltd","connected":true}')
gui.config.IP_V4_URL, gui.config.IP_V6_URL = (t.ROOT / "wiki_v4.txt").as_uri(), (t.ROOT / "wiki_v6.txt").as_uri()
gui.config.IP_PLACE_URL = (t.ROOT / "wiki_place.json").as_uri()


def set_release(tag, size=0):
    """A fake GitHub release: latest.txt, a small script as the new AppImage and its .sha256 file."""
    import hashlib
    for item in release.iterdir():
        item.unlink()
    version = tag.lstrip("v")
    name = updater.asset_name(version)
    program = f"#!/bin/sh\necho 'Hide.me VPN GUI {version}'\n" + "#" * size
    (release / name).write_text(program)
    (release / (name + ".sha256")).write_text(hashlib.sha256(program.encode()).hexdigest() + f"  {name}\n")
    (release / "latest.txt").write_text(tag + "\n")


def wait(cond, seconds=8):
    import time
    end = time.time() + seconds
    while time.time() < end and not cond():
        app.processEvents()
        time.sleep(0.01)
    return cond()


def scroll_to(code, hint):
    for i in range(w.listw.count()):
        item = w.listw.item(i)
        if item.data(Qt.ItemDataRole.UserRole) == code:
            w.listw.scrollToItem(item, hint)
            return


set_release("v2.5")
w = gui.Window()
w.set_appearance("dark")
w.resize(500, 700)
w.show()
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
t.pump(app, 2.5)
w.logw.setPlainText("$ systemctl start hide.me@rs.service\n✓ Done")     # what the log shows after a Start


def render(widget, rect=None, fill=BACKDROP):
    """The widget (or a part of it, in its own coordinates) as a pixmap at 2x."""
    r = QRect(rect) if rect is not None else widget.rect()
    pm = QPixmap(r.width() * SCALE, r.height() * SCALE)
    pm.setDevicePixelRatio(SCALE)
    pm.fill(fill)
    widget.render(pm, QPoint(0, 0), QRegion(r))
    return pm


def save(pm, name):
    app.processEvents()
    pm.save(str(out / f"{name}.png"))
    print("wrote", out / f"{name}.png", pm.width(), "x", pm.height())


def box_of(widget, window):
    return QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())


def settle():
    for _ in range(3):
        app.processEvents()


def numbered(window, items, margin=(32, 30, 14, 12)):
    """The whole window on a dark stage, orange boxes around the parts and a number by each: items = [(number, rect, side)],
    side is "left" (the number sits left of the box) or "top"."""
    left, top, right, bottom = margin
    shot = render(window)
    stage = QPixmap((window.width() + left + right) * SCALE, (window.height() + top + bottom) * SCALE)
    stage.setDevicePixelRatio(SCALE)
    stage.fill(STAGE)
    p = QPainter(stage)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    p.drawPixmap(QPointF(left, top), shot)
    font = QFont(app.font())
    font.setBold(True)
    font.setPixelSize(13)
    p.setFont(font)
    for number, rect, side in items:
        box = QRectF(rect.adjusted(-2, -2, 2, 2)).translated(left, top)
        p.setPen(QPen(ORANGE, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(box, 5, 5)
        centre = QPointF(box.left() - 15, box.top() + 11) if side == "left" else QPointF(box.center().x(), box.top() - 14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ORANGE)
        p.drawEllipse(centre, 12, 12)
        p.setPen(QColor("white"))
        p.drawText(QRectF(centre.x() - 12, centre.y() - 12, 24, 24), int(Qt.AlignmentFlag.AlignCenter), str(number))
    p.end()
    return stage


# --- the compact window: the three steps, the lock lines, the numbered picture ------------------------------------------------------
window_rect = QRect(0, 0, w.width(), w.height())
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
settle()
lst = box_of(w.listw, w)
save(render(w, QRect(lst.left(), lst.top(), lst.width(), 221)), "step1")
start_row = box_of(w.btn_start, w).united(box_of(w.btn_stop, w)).adjusted(-3, -3, 3, 3)
save(render(w, start_row), "step2")
stat = box_of(w.cli_line, w).united(box_of(w.status, w)).adjusted(0, -2, 0, 2)      # the three lines: the CLI check, connected, starts at boot
save(render(w, stat), "step3")
save(render(w, stat), "status-on")
ip_rect = box_of(w.ip_panel, w).adjusted(0, -2, 0, 2)
save(render(w, ip_rect), "ip-block")

numbers = [
    (1, box_of(w.search, w), "left"), (2, box_of(w.info_btn, w), "top"), (3, box_of(w.settings_btn, w), "top"),
    (4, box_of(w.theme_btn, w), "top"), (5, box_of(w.mode_btn, w), "top"), (6, box_of(w.chips, w), "left"),
    (7, box_of(w.listw, w), "left"), (8, stat.adjusted(0, 2, 0, -2), "left"), (9, box_of(w.ip_panel, w), "left"),
    (10, box_of(w.btn_block, w), "left"), (11, box_of(w.logw, w), "left"), (12, box_of(w.foot_block, w), "left"),
]
save(numbered(w, numbers), "buttons")

w.toggle_expand("us")
settle()
scroll_to("us", w.listw.ScrollHint.PositionAtTop)
settle()
save(render(w, QRect(lst.left(), lst.top(), lst.width(), 221)), "cities")
w.toggle_expand("us")
w.select_code("rs")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)

# the lock lines when nothing is connected
t.set_active(); t.set_enabled()
w.refresh_state(force=True, select=False)
settle()
save(render(w, stat), "status-off")
t.set_active("rs"); t.set_enabled("pl")
w.refresh_state(force=True, select=True)
w.select_code("rs")
settle()

# --- the windows that open over the window (compact window, they are cut out of it with a little of the dimmed window around) -------------
def panel_picture(panel, name, margin=7):
    panel.open()
    t.pump(app, 0.4)
    settle()
    card = panel.card.geometry().adjusted(-margin, -margin, margin, margin)
    save(render(w, card), name)
    return panel


sp = w.settings_panel
sp.open()
t.pump(app, 0.4)
for index, name in enumerate(("settings", "settings-vpn", "settings-globemap", "settings-installs")):
    sp.tabs.setCurrentIndex(index)
    settle()
    save(render(w, sp.card.geometry().adjusted(-7, -7, 7, 7)), name)
sp.dismiss()

# the uninstall question
w.uninstall_panel.open_for(False)
t.pump(app, 0.4)
save(render(w, w.uninstall_panel.card.geometry().adjusted(-7, -7, 7, 7)), "uninstall")
w.uninstall_panel.dismiss()

# the version window: up to date, then a newer release with the Update now button
up = w.updates
up.open()
wait(lambda: not up.checking)
settle()
save(render(w, up.card.geometry().adjusted(-7, -7, 7, 7)), "update")
up.dismiss()
set_release("v2.6")
up.open()
wait(lambda: not up.checking)
settle()
save(render(w, up.card.geometry().adjusted(-7, -7, 7, 7)), "update-now")
up.dismiss()

# --- the full window: the numbered picture and the map ---------------------------------------------------------------------------------
gui.layouts.switch(w, gui.layouts.FULL)
t.pump(app, 0.5)
w.resize(*gui.layouts.SIZES[gui.layouts.FULL])
t.pump(app, 0.5)
w.refresh_state(force=True, select=True)
w.select_code("rs")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
view = w.globe_panel.view
for _ in range(200):
    view.advance(0.05)
t.pump(app, 0.5)
w.logw.setPlainText("$ systemctl start hide.me@rs.service\n✓ Done")
globe_box = box_of(w.globe_panel, w)
zoom = QRect(globe_box.left() + 8, globe_box.top() + 8, 70, 28)
map_box = box_of(w.place_map, w)
# (the globe is zoomed and turned so that both countries fit, so its middle is not the middle of the panel: these offsets were measured)
sphere = QRect(0, 0, 350, 350)                                       # the globe itself
sphere.moveCenter(globe_box.center() + QPoint(15, -18))
arc_box = QRect(0, 0, 230, 40)                                       # from the home marker to the exit marker
arc_box.moveCenter(globe_box.center() + QPoint(0, -16))
items = [
    (1, zoom, "left"), (2, sphere, "top"), (3, arc_box, "left"), (4, map_box, "left"),
    (5, box_of(w.mode_btn, w), "top"), (6, box_of(w.listw, w), "left"),
]
save(numbered(w, items, margin=(32, 30, 14, 12)), "globe")
save(render(w, map_box.adjusted(-2, -2, 2, 2)), "map")

# the full window's Settings, to be sure that the Globe+Map tab has its buttons enabled (the compact window greys Globe Advanced Settings out)
sp.open()
t.pump(app, 0.4)
sp.tabs.setCurrentIndex(2)
settle()
save(render(w, sp.card.geometry().adjusted(-7, -7, 7, 7)), "settings-globemap")
sp.dismiss()

# the update window with the loading bar, a little while after Update now was pressed
set_release("v2.6", size=100_000)
w.start_update("v2.6")
t.pump(app, 1.0)
settle()
panel = w.update_panel
save(render(w, panel.card.geometry().adjusted(-7, -7, 7, 7)), "update-progress")
wait(lambda: panel.phase in ("completed", "stopped"), 12)
os._exit(0)
