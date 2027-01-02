"""The map of the place under the globe (2.4): maptiles.py (tile maths, disk cache) and placemap.py (the widget, both kinds),
its Settings options (tab Globe+Map), when it shows instead of the splash picture, and that the log never holds a place.
The address service and OpenStreetMap are files, never the network (see tests/common.py)."""
import os
import time

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, layouts, maptiles, placemap  # noqa: E402
from PyQt6.QtGui import QColor, QImage  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
seen = []                                   # every line the program writes to its log file
_original = gui.logfile.event
gui.logfile.event = lambda *args, **kw: (seen.append(str(args[-1])), _original(*args, **kw))[1]

V4, V6 = t.ROOT / "m_v4.txt", t.ROOT / "m_v6.txt"
V4.write_text("149.102.244.1\n")
V6.write_text("2a02:6ea0:ce17:0:55e::1")


def place_file(name, city, code, lat, lon, connected):
    f = t.ROOT / name
    f.write_text('{"locality":"%s","country_code":"%s","lat":%s,"long":%s,"ip":"149.102.244.1","isp":"X","connected":%s}'
                 % (city, code, lat, lon, "true" if connected else "false"))
    return f.as_uri()


BELGRADE = place_file("m_rs.json", "Belgrade, Serbia", "RS", 44.8, 20.46, True)
WARSAW = place_file("m_pl.json", "Warsaw, Poland", "PL", 52.23, 21.01, False)
NOCOORD = place_file("m_nc.json", "Somewhere, Poland", "PL", "null", "null", False)
NONE = config.IP_V4_URL                     # the file that does not exist
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = V4.as_uri(), V6.as_uri(), BELGRADE

# --- the tile maths ---------------------------------------------------------------------------------------------
check("the whole world at zoom 0 is one piece: (0, 0) is its middle", maptiles.position(0, 0, 0) == (0.5, 0.5))
check("the date line wraps and the poles are cut off at 85 degrees", maptiles.position(0, -180, 1) == (0.0, 1.0)
      and 0 <= maptiles.position(90, 0, 3)[1] < 0.01 and maptiles.position(-90, 0, 3)[1] > 7.99)
W, H = 482, 164
pieces = maptiles.layout(44.8, 20.46, maptiles.ZOOM, W, H)
check("the map is covered by at most six pieces", 1 <= len(pieces) <= 6, len(pieces))
check("the pieces cover the whole map", min(p[2] for p in pieces) <= 0 and max(p[2] for p in pieces) + 256 >= W
      and min(p[3] for p in pieces) <= 0 and max(p[3] for p in pieces) + 256 >= H)
fx, fy = maptiles.position(44.8, 20.46, maptiles.ZOOM)
check("the place is in the middle of the map", any(p[0] == int(fx) and p[1] == int(fy)
      and abs(p[2] + (fx - int(fx)) * 256 - W / 2) < 0.01 and abs(p[3] + (fy - int(fy)) * 256 - H / 2) < 0.01 for p in pieces))
edge = maptiles.layout(84.9, 179.9, 5, W, H)
check("near the pole and the date line every piece number is inside the world", edge and all(0 <= x < 32 and 0 <= y < 32 for x, y, _l, _t in edge), edge)
check("a PNG is a piece; a web page, an empty answer and a huge file are not",
      maptiles.valid(maptiles.PNG + b"x") and not maptiles.valid(b"<html>") and not maptiles.valid(None)
      and not maptiles.valid(maptiles.PNG + b"x" * maptiles.MAX_BYTES))
check("the program names itself to OpenStreetMap, with its address", maptiles.user_agent().startswith("hideme-vpn-gui/" + config.__version__)
      and config.REPO_URL in maptiles.user_agent())

# --- the dark map pieces ----------------------------------------------------------------------------------------------
from PyQt6.QtGui import QPainter  # noqa: E402


def luminance(argb):
    return 0.3 * ((argb >> 16) & 255) + 0.59 * ((argb >> 8) & 255) + 0.11 * (argb & 255)


osm = {"land": 0xFFF2EFE9, "water": 0xFFAAD3DF, "park": 0xFFCDEBB0, "text": 0xFF000000, "road": 0xFFFFFFFF}
palette_image = QImage(8, 8, QImage.Format.Format_Indexed8)
palette_image.setColorTable(list(osm.values()) + [0x00FFFFFF])           # the last colour is see-through
palette_image.fill(0)
night = maptiles.darken(palette_image)
table = night.colorTable()
check("a dark piece is a palette image with the same number of colours", night.format() == QImage.Format.Format_Indexed8 and len(table) == 6, len(table))
check("the piece itself is not changed", palette_image.colorTable()[0] == osm["land"])
check("land and water become dark, text becomes light", luminance(table[0]) < 60 and luminance(table[1]) < 90 and luminance(table[3]) > 150,
      [hex(c) for c in table])
check("the hues stay: water is blue, a park is green", (table[1] & 255) > ((table[1] >> 16) & 255) and ((table[2] >> 8) & 255) > ((table[2] >> 16) & 255)
      and ((table[2] >> 8) & 255) > (table[2] & 255), [hex(c) for c in table])
check("water is lighter than land (as on a map), a white road is darker than the land", luminance(table[1]) > luminance(table[0]) > luminance(table[4]))
check("see-through stays see-through", (table[5] >> 24) == 0)
full = QImage(4, 4, QImage.Format.Format_RGB32)
full.fill(QColor("#aad3df"))
check("a full-colour piece is darkened too", maptiles.darken(full).format() == QImage.Format.Format_Indexed8
      and luminance(maptiles.darken(full).pixel(0, 0)) < 90)

# --- the disk cache -----------------------------------------------------------------------------------------------
TILES = t.ROOT / "tiles"
IMG = QImage(256, 256, QImage.Format.Format_RGB32)


def make_tiles(lat, lon):
    """A tile file (a plain colour that depends on its place in the world) for the pieces round the place."""
    fx, fy = maptiles.position(lat, lon, maptiles.ZOOM)
    for x in range(int(fx) - 3, int(fx) + 4):
        for y in range(int(fy) - 2, int(fy) + 3):
            folder = TILES / str(maptiles.ZOOM) / str(x)
            folder.mkdir(parents=True, exist_ok=True)
            IMG.fill(tile_color(x, y))
            IMG.save(str(folder / f"{y}.png"), "PNG")


def tile_color(x, y):
    return QColor(30 + (x * 53) % 200, 30 + (y * 71) % 200, 160)


config.OSM_TILE_URL = "file://" + str(TILES) + "/{z}/{x}/{y}.png"
make_tiles(44.8, 20.46)
make_tiles(52.23, 21.01)
cache = maptiles.cache_dir()
check("the cache folder is in the data folder, not in the program's own", str(cache).startswith(str(config.USER_DIR)) and cache.name == "tilecache")
x0, y0 = int(fx), int(fy)
data = maptiles.TileFetcher.fetch(maptiles.ZOOM, x0, y0)
check("a piece is fetched and valid", maptiles.valid(data))
check("and kept on disk", (cache / f"{maptiles.ZOOM}-{x0}-{y0}.png").read_bytes() == data)
src = TILES / str(maptiles.ZOOM) / str(x0) / f"{y0}.png"
src.rename(str(src) + ".away")
check("a fresh piece on disk is used without asking again", maptiles.TileFetcher.fetch(maptiles.ZOOM, x0, y0) == data)
old = time.time() - 9 * 86400
os.utime(cache / f"{maptiles.ZOOM}-{x0}-{y0}.png", (old, old))
check("an old piece is still used when the server does not answer", maptiles.TileFetcher.fetch(maptiles.ZOOM, x0, y0) == data)
(cache / f"{maptiles.ZOOM}-{x0}-{y0}.png").unlink()
check("no server, no piece on disk: None, no exception", maptiles.TileFetcher.fetch(maptiles.ZOOM, x0, y0) is None)
os.rename(str(src) + ".away", src)
src.write_bytes(b"<html>not a picture</html>")
check("a bad answer is no piece and is not kept", maptiles.TileFetcher.fetch(maptiles.ZOOM, x0, y0) is None
      and not (cache / f"{maptiles.ZOOM}-{x0}-{y0}.png").exists())
IMG.fill(tile_color(x0, y0))
IMG.save(str(src), "PNG")
maptiles.KEEP_FILES = 5
for i in range(12):
    f = cache / f"9-{i}-0.png"
    f.write_bytes(maptiles.PNG)
    os.utime(f, (1000 + i, 1000 + i))
maptiles.TileFetcher.tidy(cache)
left = sorted(p.name for p in cache.glob("*.png"))
check("the cache keeps only the newest pieces", len(left) == 5 and "9-11-0.png" in left and "9-0-0.png" not in left, left)
maptiles.KEEP_FILES = 300
for f in cache.glob("*.png"):
    f.unlink()

# --- the settings and the place ------------------------------------------------------------------------------------
w = gui.Window()
w.show()
t.pump(app, 0.05)
check("the compact window has no map (and so no globe code)", w.place_map is None and w.layout_mode == layouts.COMPACT)
st = w.appearance.settings
check("the map is on by default and offline", placemap.wanted(st) and placemap.map_type(st) == "offline")
st.setValue("map/type", "nonsense")
check("an unknown kind in settings.ini means offline", placemap.map_type(st) == "offline")
check("a place needs coordinates, or its country's main city stands in", placemap.spot(dict(lat=1.5, lon=2.5, country="pl")) == (1.5, 2.5)
      and placemap.spot(dict(lat=None, lon=None, country="pl")) == (52.23, 21.01) and placemap.spot(dict(lat=None, lon=None, country="zz")) is None
      and placemap.spot(dict(lat=99, lon=0, country="zz")) is None)

# --- the full window ----------------------------------------------------------------------------------------------------
w.ip_panel.lookup()
layouts.switch(w, layouts.FULL)
w.resize(*layouts.SIZES[layouts.FULL])
t.pump(app, 1.5)
m, pane = w.place_map, w.right_pane
check("full window: the map is made with the globe and sits where the splash picture is", m is not None and pane.map is m and m.geometry() == w.splash_pic.geometry())
check("a place is known: the map shows and the splash picture does not", m.isVisible() and not w.splash_pic.isVisible() and m.has_place())
check("the list of countries got the room the log gave up", w.logw.height() == gui.LOG_HEIGHT and w.listw.height() >= 200, (w.listw.height(), w.logw.height()))
check("the map is high enough to be a map", m.map_rect().height() >= 150, m.map_rect().height())
img = m.grab().toImage()
check("the offline map is painted (not one colour)", len({img.pixel(x, y) for x in range(0, 480, 24) for y in range(20, 160, 14)}) > 4)
check("offline: no map piece is asked for and there is no credit link", m.gen == 0 and m.credit_rect.isEmpty() and not m.failed)

# the plate beside the pin also has the coordinates: "lat:" and "long:" (2.5 release)
check("the plate's second line has lat: and long:", m.coord_text() == "lat: 44.8000   long: 20.4600", m.coord_text())
saved_place = m.place
m.place = dict(saved_place, lat=None, lon=None)
check("a place without its own coordinates: no second line (the pin's spot would be the country's main city)", m.coord_text() == "")
m.place = dict(saved_place, lat=-0.00001, lon=-12.5)
check("a tiny negative number is not written as -0.0000", m.coord_text() == "lat: 0.0000   long: -12.5000", m.coord_text())
m.place = saved_place
plate = [0]


def plate_height(place):
    """Height in pixels of the painted plate: the rows of the pin's colour at the plate's left edge."""
    m.place = place
    image = QImage(480, 200, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = gui.placemap.QPainter(image)
    m.paint_label(painter, 480, 200, 100, 100, QColor("#33dd66"))
    painter.end()
    col = 114 + 40                                  # inside the plate, right of the pin: the plate's dark fill is not transparent
    return sum(1 for yy in range(200) if image.pixelColor(col, yy).alpha() > 150)


tall, short = plate_height(saved_place), plate_height(dict(saved_place, lat=None, lon=None))
check("the plate with coordinates is taller than the one without", tall > short + 8, (tall, short))
m.place = saved_place

# the eye, the Settings switch, the IP option
w.ip_panel.btn_eye.click()
check("the eye hides the map: the splash picture shows (a map would tell the place)", not m.isVisible() and w.splash_pic.isVisible())
w.ip_panel.btn_eye.click()
check("the eye open again: the map is back", m.isVisible() and not w.splash_pic.isVisible())
sp = w.settings_panel
sp.open()
sp.tabs.setCurrentIndex(2)
t.pump(app, 0.1)
check("Settings: the tab is called Globe+Map and has the switch, the kind and the note", sp.tabs.tabText(2) == "Globe+Map" and sp.map_switch.isVisible()
      and sp.map_box.isVisible() and sp.map_note.isVisible())
check("the switch shows the saved state and the kind offline", sp.map_switch.isChecked() and sp.map_box.currentData() == "offline" and sp.map_box.isEnabled())
check("the note names the pros and cons of the offline map", "Offline" in sp.map_note.text() and "pros" in sp.map_note.text() and "Cons" in sp.map_note.text(), sp.map_note.text())
sp.map_switch.click()
check("switched off: saved, the kind is greyed out, the splash picture is back", not placemap.wanted(st) and not sp.map_box.isEnabled()
      and not m.isVisible() and w.splash_pic.isVisible())
sp.map_switch.click()
check("switched on again: the map is back", placemap.wanted(st) and sp.map_box.isEnabled() and m.isVisible() and not w.splash_pic.isVisible())
sp.ip_switch.click()
check("the IP block off: no place, so the splash picture shows, and the note says why", not m.isVisible() and w.splash_pic.isVisible()
      and "General" in sp.map_note.text(), sp.map_note.text())
sp.ip_switch.click()
w.ip_panel.lookup()
t.pump(app, 0.8)
check("the IP block on again: the map is back", m.isVisible() and not sp.map_note.text().count("General"))
check("the card still fits in the window (the new rows did not make it too tall)", sp.card.height() <= w.height(), (sp.card.height(), w.height()))
sp.dismiss()

# a lookup that runs: the last place stays, under a veil
w.ip_panel.lookup()
check("while a lookup runs the map keeps the last place, under a veil", m.isVisible() and m.checking and m.has_place())
t.pump(app, 1.0)
check("then the veil is gone", not m.checking)
config.IP_PLACE_URL = NONE
w.ip_panel.lookup()
t.pump(app, 0.8)
check("no place answer: the map is forgotten and the splash picture shows", not m.has_place() and not m.isVisible() and w.splash_pic.isVisible())
config.IP_PLACE_URL = NOCOORD
w.ip_panel.lookup()
t.pump(app, 0.8)
check("an answer without coordinates uses its country's main city", m.isVisible() and m.has_place() and placemap.spot(m.place) == (52.23, 21.01))
config.IP_PLACE_URL = WARSAW
w.ip_panel.lookup()
t.pump(app, 0.8)
check("connected or not decides the pin (and the dots of the country)", m.has_place() and m.place["country"] == "pl")

# --- the online map -------------------------------------------------------------------------------------------------------
gen = m.gen
w.set_map_type("osm")
t.pump(app, 1.5)
check("OpenStreetMap chosen: pieces were asked for once and all arrived", m.gen == gen + 1 and not m.failed and m.waiting == 0 and len(m.tiles) >= 2,
      (m.gen, m.failed, m.waiting, len(m.tiles)))
check("the pieces are kept on disk", len(list(cache.glob("*.png"))) == len(m.tiles))
mx, my, left, top = [p for p in maptiles.layout(52.23, 21.01, maptiles.ZOOM, int(m.map_rect().width()), int(m.map_rect().height())) if p[2] <= 5 < p[2] + 256 and p[3] <= 5 < p[3] + 256][0]
img = m.grab().toImage()
px = QColor(img.pixel(5, placemap.GAP + 5)).rgb()
check("the dark map is the default and is painted from the darkened pieces", placemap.dark(st) and m.dark
      and px == QColor(maptiles.dark_color(tile_color(mx, my).rgb())).rgb() and px != tile_color(mx, my).rgb(), QColor(px).name())
gen = m.gen
m.set_dark(False)
img = m.grab().toImage()
check("switched to light: the pieces as they came, and nothing is asked for again", QColor(img.pixel(5, placemap.GAP + 5)).rgb() == tile_color(mx, my).rgb() and m.gen == gen)
m.set_dark(True)
check("and dark again", QColor(m.grab().toImage().pixel(5, placemap.GAP + 5)).rgb() == px and m.gen == gen)
check("the credit is on the map, and clicking it is possible", not m.credit_rect.isEmpty() and m.credit_rect.right() <= m.width())
check("the log says that pieces were asked for, without the place", any(s.startswith("OpenStreetMap map pieces asked for") for s in seen)
      and not any("Warsaw" in s or "52.2" in s or "21.0" in s or "Belgrade" in s or "44.8" in s for s in seen))
m.tile_arrived(m.gen - 1, maptiles.ZOOM, 1, 1, maptiles.PNG)
check("a piece of an older view is dropped", (1, 1) not in m.tiles)
gen = m.gen
w.ip_panel.btn_eye.click()
config.IP_PLACE_URL = BELGRADE
w.ip_panel.lookup()
t.pump(app, 0.8)
check("hidden (the eye): the map is not on screen, so nothing is asked for", not m.isVisible() and m.gen == gen)
w.ip_panel.btn_eye.click()
t.pump(app, 0.8)
check("shown again: the new place's pieces are asked for", m.isVisible() and m.gen == gen + 1 and len(m.tiles) >= 2)

# no piece can be had: the offline map takes over
for f in cache.glob("*.png"):
    f.unlink()
config.OSM_TILE_URL = "file://" + str(t.ROOT / "nowhere") + "/{z}/{x}/{y}.png"
config.IP_PLACE_URL = WARSAW
w.ip_panel.lookup()
t.pump(app, 0.8)
check("no piece can be had: the map says so and shows the offline map", m.failed and not m.tiles and m.credit_rect.isEmpty())
check("and the log says it, without the place", any(s.startswith("No OpenStreetMap map piece") for s in seen))
w.set_map_type("offline")
check("back to offline: the setting is saved", placemap.map_type(st) == "offline")

# --- the Settings kind box ----------------------------------------------------------------------------------------------
sp.open()
sp.tabs.setCurrentIndex(2)
sp.map_box.setCurrentIndex(1)
sp.map_box.activated.emit(1)
check("the kind box: OpenStreetMap is saved and its note warns about the internet", placemap.map_type(st) == "osm" and m.kind == "osm"
      and "OpenStreetMap" in sp.map_note.text() and "internet" in sp.map_note.text(), sp.map_note.text())
check("the dark switch is the last option of the tab and is on by default", sp.map_dark_switch.isVisible() and sp.map_dark_switch.isChecked()
      and sp.map_dark_label.y() > max(sp.map_note.y(), sp.map_box.y(), sp.map_switch.y()), (sp.map_dark_label.y(), sp.map_note.y()))
check("it is usable with the OpenStreetMap map", sp.map_dark_switch.isEnabled() and sp.map_dark_label.isEnabled())
sp.map_dark_switch.click()
check("switched off: saved and the map follows", not placemap.dark(st) and not m.dark and not sp.map_dark_switch.isChecked())
sp.map_dark_switch.click()
check("switched on again", placemap.dark(st) and m.dark)
sp.map_switch.click()
check("the map off: the dark switch is greyed out", not sp.map_dark_switch.isEnabled())
sp.map_switch.click()
sp.map_box.setCurrentIndex(0)
sp.map_box.activated.emit(0)
check("and back: offline", placemap.map_type(st) == "offline" and m.kind == "offline")
check("with the offline map (always dark) the dark switch is greyed out, but keeps its state", not sp.map_dark_switch.isEnabled() and sp.map_dark_switch.isChecked())

# --- back to the compact window and a new start ----------------------------------------------------------------------------
layouts.switch(w, layouts.COMPACT)
config.IP_PLACE_URL = BELGRADE
w.ip_panel.lookup()
t.pump(app, 0.8)
check("the compact window keeps working while the map is out of sight", w.ip_panel.map_state()[0] == "ok" and not m.isVisible())
w.close()
t.finish()
