"""The map of the place under the globe (2.4), in the full window, in the space where the splash picture used to be.

It shows where the address API (hide.me/api/ip, read by ipinfo.py) puts the address: the exit place while the VPN is
connected (pin in green, like the exit on the globe), your real place when it is not (pin in the globe's home colour).
Two kinds, chosen in Settings > Globe+Map:
  - offline (default): drawn here from the data inside the program (globe.bin: land dots, coastline, borders), always
    dark like the globe above it. Nothing is downloaded.
  - OpenStreetMap: map pieces from the internet (maptiles.py). If no piece can be had, the offline map is drawn instead.
The map is static (no timer), and nothing is built while it is not on screen. The splash picture shows instead when the
map is off in Settings, when the eye button hides the addresses (a map would tell the place), or when no place is known.
No Qt Test and no Qt SVG here."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QFontMetrics, QImage, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QSizePolicy, QWidget

from data_hm_vpn import config, coordline, globedata, logfile, maptiles
from data_hm_vpn.flags import flag_pixmap
from data_hm_vpn.globelook import AMBER, DARK, GREEN, rgb
from data_hm_vpn.i18n import t

SHOW_KEY, TYPE_KEY, DARK_KEY = "map/show", "map/type", "map/dark"   # settings.ini [map]: shown (default on) / "offline" (default) or "osm" / dark (default on)
TYPES = ("offline", "osm")
GAP = 8                  # pixels between the globe and the map
K = 26.0                 # offline map: pixels per degree of latitude (a map about 700 km high; the dots are 10 pixels apart)
DOT_LEVEL = 2            # the finest land dots of globe.bin (0.4 degrees apart)
CREDIT = "\u00a9 OpenStreetMap contributors"


def wanted(settings):
    return settings.value(SHOW_KEY, True, type=bool)


def set_wanted(settings, on):
    settings.setValue(SHOW_KEY, bool(on))


def map_type(settings):
    kind = settings.value(TYPE_KEY, "offline", type=str)
    return kind if kind in TYPES else "offline"


def set_map_type(settings, kind):
    settings.setValue(TYPE_KEY, kind if kind in TYPES else "offline")


def dark(settings):
    """The online map is made dark (the offline map always is)."""
    return settings.value(DARK_KEY, True, type=bool)


def set_dark(settings, on):
    settings.setValue(DARK_KEY, bool(on))


def spot(place):
    """(lat, lon) of a place answer; the country's main city when the answer has no coordinates; None when neither is there."""
    lat, lon = place.get("lat"), place.get("lon")
    if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    code = place.get("country") or ""
    if code == "gb":
        code = "uk"
    hub = globedata.location(code) if code and globedata.available() else None
    return (hub[1], hub[2]) if hub else None


def build_scene(lat, lon, code, width, height):
    """The offline map as shapes in map pixels: land dots, dots of the place's own country, coast lines, border lines."""
    kx = K * max(0.25, math.cos(math.radians(lat)))
    cx, cy = width / 2, height / 2
    half_lat, half_lon = cy / K + 1.0, cx / kx + 1.0

    def dlon(lo):
        return (lo - lon + 180.0) % 360.0 - 180.0

    def px(la, lo):
        return QPointF(cx + dlon(lo) * kx, cy - (la - lat) * K)

    def near(la, lo):
        return abs(la - lat) <= half_lat and abs(dlon(lo)) <= half_lon

    spots, owners = globedata.dots(DOT_LEVEL)
    mine = (globedata.codes().index(code) + 1) if code in globedata.codes() else -1
    land, own = QPolygonF(), QPolygonF()
    for (la, lo), owner in zip(spots, owners):
        if near(la, lo):
            (own if owner == mine else land).append(px(la, lo))

    def lines(source):
        out = []
        for line in source:
            if any(near(la, lo) for la, lo in line):
                out.append(QPolygonF([px(la, lo) for la, lo in line]))
        return out

    return dict(land=land, own=own, coast=lines(globedata.coast(1)), borders=lines(globedata.borders(1)))


class PlaceMap(QWidget):
    """The map. set_state() tells it the place; it builds nothing until it is shown."""

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.kind = map_type(settings)
        self.place = None            # the place answer (dict of ipinfo.parse_place) or None
        self.vpn = False             # the VPN is connected: the place is the exit
        self.checking = False        # a new lookup is running: the map shows the last place under a veil
        self.scene, self.scene_key = None, None
        self.fetcher = None
        self.gen = 0                 # the number of the newest set of pieces asked for
        self.dark = dark(settings)   # the online map is made dark
        self.raw = {}                # (x, y) -> QImage of the pieces as they came (the dark ones are made from these)
        self.tiles = {}              # (x, y) -> QPixmap of the set that is on screen
        self.waiting = 0             # pieces of that set still on their way
        self.failed = False          # no piece could be had: the offline map is drawn instead
        self.tile_key = None
        self.credit_rect = QRectF()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(0)
        self.setMouseTracking(True)

    # ---- what the window tells the map -------------------------------------------------------------------------
    def has_place(self):
        return self.place is not None and spot(self.place) is not None

    def set_state(self, place, vpn, status):
        """status: "ok" (place is the new answer), "checking" (keep the last place under a veil), "none" (no place)."""
        if status == "ok" and place:
            self.place = place
        elif status == "none":
            self.place = None
        self.vpn = bool(vpn)
        self.checking = status == "checking"
        self.sync()
        self.update()

    def set_dark(self, on):
        """The pieces on screen are made dark or light again at once; nothing is downloaded."""
        if bool(on) != self.dark:
            self.dark = bool(on)
            self.tiles = {key: self.pixmap(image) for key, image in self.raw.items()}
            self.update()

    def pixmap(self, image):
        return QPixmap.fromImage(maptiles.darken(image) if self.dark else image)

    def set_type(self, kind):
        kind = kind if kind in TYPES else "offline"
        if kind != self.kind:
            self.kind = kind
            self.failed = False
            self.sync()
            self.update()

    # ---- the pieces of the online map ---------------------------------------------------------------------------
    def map_rect(self):
        return QRectF(0, GAP, self.width(), max(0, self.height() - GAP))

    def sync(self):
        """Asks for the pieces the online map needs now (only while it is chosen and on screen, and only once per view)."""
        if self.kind != "osm" or not self.isVisible() or not self.has_place() or self.checking:
            return
        lat, lon = spot(self.place)
        rect = self.map_rect()
        key = (round(lat, 3), round(lon, 3), int(rect.width()), int(rect.height()))
        if key == self.tile_key:
            return
        self.tile_key, self.failed = key, False
        self.gen += 1
        self.raw, self.tiles = {}, {}
        pieces = maptiles.layout(lat, lon, maptiles.ZOOM, int(rect.width()), int(rect.height()))
        self.waiting = len(pieces)
        if self.fetcher is None:
            self.fetcher = maptiles.TileFetcher(self)
            self.fetcher.got.connect(self.tile_arrived)
        logfile.event("map", f"OpenStreetMap map pieces asked for: {len(pieces)}")
        for tx, ty, _x, _y in pieces:
            self.fetcher.request(self.gen, maptiles.ZOOM, tx, ty)

    def tile_arrived(self, gen, zoom, x, y, data):
        if gen != self.gen:
            return
        self.waiting -= 1
        image = QImage()
        if data and image.loadFromData(data):
            self.raw[(x, y)] = image
            self.tiles[(x, y)] = self.pixmap(image)
        if self.waiting == 0 and not self.tiles:
            self.failed = True
            logfile.event("map", "No OpenStreetMap map piece could be had: the offline map is shown")
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sync()

    # ---- painting ------------------------------------------------------------------------------------------------
    def paintEvent(self, event):
        rect = self.map_rect()
        if rect.height() < 20 or not self.has_place():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipRect(rect)
        p.translate(rect.topLeft())
        w, h = rect.width(), rect.height()
        lat, lon = spot(self.place)
        online = self.kind == "osm" and not self.failed
        if online:
            self.paint_tiles(p, lat, lon, w, h)
        else:
            self.paint_offline(p, lat, lon, w, h)
        pin = QColor(GREEN if self.vpn else DARK["home"])
        self.paint_pin(p, w / 2, h / 2, pin)
        self.paint_label(p, w, h, w / 2, h / 2, pin)
        if self.checking:
            p.fillRect(QRectF(0, 0, w, h), rgb("#000c1b", 120))
            self.paint_note(p, t("ip.checking"), 6, 6)
        elif self.kind == "osm" and self.failed:
            self.paint_note(p, t("map.osm_failed"), 6, 6)
        if online:
            self.paint_credit(p, w, h)
        else:
            self.credit_rect = QRectF()
        p.setClipping(False)
        p.setPen(QPen(rgb(DARK["rim"], 90), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))

    def paint_offline(self, p, lat, lon, w, h):
        key = (round(lat, 3), round(lon, 3), int(w), int(h), (self.place.get("country") or ""))
        if key != self.scene_key:
            code = "uk" if key[4] == "gb" else key[4]
            self.scene, self.scene_key = build_scene(lat, lon, code, w, h), key
        sky = QLinearGradient(0, 0, 0, h)
        sky.setColorAt(0, QColor(DARK["ocean_hi"]))
        sky.setColorAt(1, QColor(DARK["ocean_lo"]))
        p.fillRect(QRectF(0, 0, w, h), sky)
        s = self.scene
        p.setPen(QPen(rgb(DARK["rim"], 120), 1.0))
        for line in s["borders"]:
            p.drawPolyline(line)
        p.setPen(QPen(rgb(DARK["rim"], 190), 1.2))
        for line in s["coast"]:
            p.drawPolyline(line)
        dots = QPen(rgb(DARK["land_hideme"], 200), 3.2)
        dots.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(dots)
        p.drawPoints(s["land"])
        mark = QPen(rgb(GREEN if self.vpn else DARK["home"], 235), 3.8)
        mark.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(mark)
        p.drawPoints(s["own"])

    def paint_tiles(self, p, lat, lon, w, h):
        p.fillRect(QRectF(0, 0, w, h), QColor("#0c1e34" if self.dark else "#cfd8dc"))      # (what a piece that has not come yet shows)
        for tx, ty, left, top in maptiles.layout(lat, lon, maptiles.ZOOM, int(w), int(h)):
            pixmap = self.tiles.get((tx, ty))
            if pixmap is not None:
                p.drawPixmap(QPointF(left, top), pixmap)

    def paint_pin(self, p, x, y, color):
        glow = QRadialGradient(QPointF(x, y), 22)
        glow.setColorAt(0, rgb(color.name(), 150))
        glow.setColorAt(1, rgb(color.name(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(x, y), 22, 22)
        p.setBrush(rgb("#000c1b", 210))
        p.setPen(QPen(color, 2))
        p.drawEllipse(QPointF(x, y), 6.5, 6.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(x, y), 3.2, 3.2)

    def small_font(self, bold=False, shrink=1.0):
        font = QFont(self.font())
        if font.pointSizeF() > 0:
            font.setPointSizeF(max(7.0, font.pointSizeF() - shrink))
        font.setBold(bold)
        return font

    def coord_text(self):
        """The second line of the plate: \"lat: 52.2333  long: 21.0167\", English like the globe's words. Empty when the answer has no
        coordinates of its own (the pin may then sit on the country's main city, and those numbers would be made up)."""
        both = coordline.pair(self.place)
        return f"lat: {coordline.number(both[0])}   long: {coordline.number(both[1])}" if both else ""

    def paint_label(self, p, w, h, x, y, color):
        """The plate beside the pin: the flag and the place name, and under the name the coordinates (lat: and long:)."""
        name = self.place.get("place") or ""
        coords = self.coord_text()
        flag = flag_pixmap("uk" if self.place.get("country") == "gb" else self.place.get("country") or "", 20, 15)
        font = self.small_font(bold=True, shrink=0.0)
        small = self.small_font(shrink=1.5)
        fm = QFontMetrics(font)
        text_w = max(fm.horizontalAdvance(name), QFontMetrics(small).horizontalAdvance(coords) if coords else 0)
        plate_w = text_w + 18 + (26 if flag is not None else 0)
        plate_h = 40 if coords else 24
        left = x + 14
        if left + plate_w > w - 6:
            left = x - 14 - plate_w
        top = max(4.0, min(h - plate_h - 4, y - plate_h / 2))
        p.setPen(QPen(rgb(color.name(), 200), 1))
        p.setBrush(rgb("#000c1b", 205))
        p.drawRoundedRect(QRectF(left, top, plate_w, plate_h), 6, 6)
        tx = left + 9
        row_h = 24 if coords else plate_h                  # the flag and the name sit in the top row
        if flag is not None:
            p.drawPixmap(QPointF(tx, top + (row_h - 15) / 2), flag)
            tx += 26
        p.setFont(font)
        p.setPen(QColor(DARK["text"]))
        p.drawText(QRectF(tx, top, text_w + 4, row_h), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), name)
        if coords:
            p.setFont(small)
            p.setPen(QColor("#8fc8ee"))
            p.drawText(QRectF(tx, top + 19, text_w + 4, 16), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), coords)

    def paint_note(self, p, text, x, y):
        font = self.small_font()
        fm = QFontMetrics(font)
        rect = QRectF(x, y, fm.horizontalAdvance(text) + 14, 20)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgb("#000c1b", 200))
        p.drawRoundedRect(rect, 5, 5)
        p.setFont(font)
        p.setPen(QColor(AMBER))
        p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)

    def paint_credit(self, p, w, h):
        font = self.small_font(shrink=2.0)
        fm = QFontMetrics(font)
        rect = QRectF(w - fm.horizontalAdvance(CREDIT) - 12, h - 17, fm.horizontalAdvance(CREDIT) + 10, 16)
        self.credit_rect = rect.translated(0, GAP)         # in widget pixels, for the click
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgb("#000c1b", 200) if self.dark else QColor(255, 255, 255, 205))
        p.drawRoundedRect(rect, 3, 3)
        p.setFont(font)
        p.setPen(QColor("#8fc8ee" if self.dark else "#0b4a73"))
        p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), CREDIT)

    # ---- the link in the corner of the online map ----------------------------------------------------------------
    def mouseMoveEvent(self, event):
        over = self.credit_rect.contains(event.position())
        self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.credit_rect.contains(event.position()):
            QDesktopServices.openUrl(QUrl(config.OSM_COPYRIGHT_URL))
        super().mousePressEvent(event)
