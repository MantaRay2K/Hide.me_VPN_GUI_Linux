"""OpenStreetMap map pieces for the online map under the globe (2.4). No Qt Test and no Qt SVG here.

The pieces ("tiles", 256 x 256 pixels, PNG) come from config.OSM_TILE_URL. This follows OpenStreetMap's tile usage policy:
the program says who it is in the User-Agent, never asks for more than the few pieces the map needs, keeps at most two
requests running, keeps what it got on disk for a week (so a restart, or the same place again, costs nothing) and the map
shows "(c) OpenStreetMap contributors". Pieces are only asked for while the online map is chosen and visible.

The work runs in background threads; the answer comes back through a signal (the same way as ipinfo.py). The log file says
only that pieces were asked for, never where."""
import math
import os
import threading
import time
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QImage, qRgba

from data_hm_vpn import config

TILE = 256
ZOOM = 7                 # about 360 km across the map: the place and the country round it
TIMEOUT = 8              # seconds for one piece
MAX_BYTES = 600_000      # a piece is never bigger than this
FRESH_DAYS = 7           # a piece on disk younger than this is used without asking again
KEEP_FILES = 300         # the cache folder never holds more pieces than this (the oldest go first)
PARALLEL = 2             # OpenStreetMap allows two at a time
PNG = b"\x89PNG\r\n\x1a\n"
MAX_LAT = 85.0511

_limit = threading.Semaphore(PARALLEL)
_clean = threading.Lock()


def user_agent():
    """Who is asking: OpenStreetMap wants the program named, never a browser's or a library's default."""
    return f"hideme-vpn-gui/{config.__version__} (+{config.REPO_URL})"


def cache_dir():
    return Path(config.USER_DIR) / "tilecache"


def position(lat, lon, zoom):
    """The spot in the world map of that zoom, in pieces (x to the east, y to the south; 1.0 is one whole piece)."""
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    n = 1 << zoom
    x = ((lon + 180.0) % 360.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def layout(lat, lon, zoom, width, height):
    """The pieces that cover a map of width x height pixels with the place in its centre:
    [(piece x, piece y, left, top)], where left/top is where the piece is drawn in the map."""
    n = 1 << zoom
    fx, fy = position(lat, lon, zoom)
    left, top = fx * TILE - width / 2, fy * TILE - height / 2
    out = []
    for ty in range(math.floor(top / TILE), math.floor((top + height - 1) / TILE) + 1):
        if not 0 <= ty < n:
            continue
        for tx in range(math.floor(left / TILE), math.floor((left + width - 1) / TILE) + 1):
            out.append((tx % n, ty, tx * TILE - left, ty * TILE - top))
    return out


# The dark map: "invert, then turn the hues back by 180 degrees" (the trick that web pages use), then the navy of the globe
# is screened in, so the land is dark navy, the water teal, parks green and the text light. OpenStreetMap's pieces are 8-bit
# palette images, so only the (up to) 256 palette colours are changed, not the pixels: that costs nothing.
HUE_BACK = ((-0.574, 1.430, 0.144), (0.426, 0.430, 0.144), (0.426, 1.430, -0.856))      # hue-rotate(180deg)
DIM = 0.95
NAVY = (12, 30, 52)


def dark_color(argb):
    """One palette colour, dark."""
    inverted = (255 - ((argb >> 16) & 255), 255 - ((argb >> 8) & 255), 255 - (argb & 255))
    out = []
    for row, navy in zip(HUE_BACK, NAVY):
        c = max(0.0, min(255.0, sum(k * v for k, v in zip(row, inverted)))) * DIM
        out.append(int(max(0.0, min(255.0, 255 - (255 - c) * (255 - navy) / 255))))
    return qRgba(out[0], out[1], out[2], (argb >> 24) & 255)


def darken(image):
    """A dark copy of a piece (the piece itself is not changed). A piece that is not a palette image is made one first."""
    out = QImage(image)
    if out.format() != QImage.Format.Format_Indexed8:
        out = out.convertToFormat(QImage.Format.Format_Indexed8)
    out.setColorTable([dark_color(c) for c in out.colorTable()])
    return out


def valid(data):
    return isinstance(data, bytes) and data.startswith(PNG) and len(data) <= MAX_BYTES


class TileFetcher(QObject):
    """Asks for pieces. got(gen, zoom, x, y, data): data is the PNG as bytes, or None when the piece could not be had."""

    got = pyqtSignal(int, int, int, int, object)

    def request(self, gen, zoom, x, y):
        threading.Thread(target=self.work, args=(gen, zoom, x, y), daemon=True).start()

    def work(self, gen, zoom, x, y):
        """In a background thread."""
        with _limit:
            data = self.fetch(zoom, x, y)
        try:
            self.got.emit(gen, zoom, x, y, data)
        except RuntimeError:        # the window is already gone
            pass

    @staticmethod
    def fetch(zoom, x, y):
        """The piece from the disk if it is fresh, else from the server (and saved), else an old one from the disk, else None."""
        path = cache_dir() / f"{zoom}-{x}-{y}.png"
        old = None
        try:
            old = path.read_bytes() if path.is_file() else None
            if valid(old) and time.time() - path.stat().st_mtime < FRESH_DAYS * 86400:
                return old
        except OSError:
            old = None
        try:
            url = config.OSM_TILE_URL.format(z=zoom, x=x, y=y)
            req = urllib.request.Request(url, headers={"User-Agent": user_agent()})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as answer:
                data = answer.read(MAX_BYTES + 1)
            if valid(data):
                TileFetcher.save(path, data)
                return data
        except Exception:       # noqa: BLE001 - no network, a blocked server, a bad answer: the map falls back
            pass
        return old if valid(old) else None

    @staticmethod
    def save(path, data):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
            TileFetcher.tidy(path.parent)
        except OSError:
            pass

    @staticmethod
    def tidy(folder):
        """Never more than KEEP_FILES pieces on disk: the oldest are deleted."""
        with _clean:
            files = sorted(folder.glob("*.png"), key=lambda f: f.stat().st_mtime)
            for old in files[:max(0, len(files) - KEEP_FILES)]:
                try:
                    old.unlink()
                except OSError:
                    pass
