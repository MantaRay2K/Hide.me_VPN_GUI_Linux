"""The software globe: a dotted globe drawn with QPainter only (no OpenGL), the lightest of the two globes.

Use: set_home(code), set_exit(code), connect_(), disconnect_(); signals state_changed, picked (a country was
clicked), hovered. Ported from the approved globe lab prototype v1.3. The Easter egg plugs in through the `ufo` and
`hint` layers (`globeegg.attach`, called by the globe panel)."""
import math
import random
from time import perf_counter

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFont, QFontMetricsF, QPainter, QPen, QPixmap, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QToolTip, QWidget

from data_hm_vpn import globecfg, globedata, globenodes
from data_hm_vpn.countries import english_name, parent_of
from data_hm_vpn.globelook import (AMBER, ARC_PRESETS, D2R, DARK, GLIDE_BOOST, GREEN, LIGHT_GLOBE, SPACE, angle_between, draw_icon,
                                   ease, lerp_lon, mix, rgb, slerp, to_latlon, unit, view_matrix)


# ---- data in levels of detail --------------------------------------------------------------------------------------------
class DotLevel:
    """The land dots of one level of detail, sorted into 6-degree bins so that only the bins in view are looked at."""
    BIN = 6.0

    def __init__(self, level):
        pts, owner = globedata.dots(level)
        self.step = globedata.steps()[level]
        self.pts = pts
        self.vec = [unit(la, lo) for la, lo in pts]
        self.owner = owner
        bins = {}
        for i, (la, lo) in enumerate(pts):
            bins.setdefault((int((la + 90) // self.BIN), int((lo + 180) // self.BIN)), []).append(i)
        self.bins = [(unit(-90 + (k[0] + 0.5) * self.BIN, -180 + (k[1] + 0.5) * self.BIN), idxs) for k, idxs in bins.items()]

    def gather(self, cvec, theta):
        """Lists of dot numbers whose bin is within `theta` radians of the point `cvec`."""
        lim = math.cos(min(math.pi, theta + 0.08))
        cx, cy, cz = cvec
        return [idxs for (bx, by, bz), idxs in self.bins if bx * cx + by * cy + bz * cz >= lim]


class LineSet:
    """Lines cut into short pieces, each with a middle and a radius, so that pieces out of view are skipped."""

    def __init__(self, pieces):
        self.items = []
        for ln in pieces:
            vs = [unit(la, lo) for la, lo in ln]
            sx, sy, sz = (sum(v[i] for v in vs) for i in range(3))
            n = math.sqrt(sx * sx + sy * sy + sz * sz) or 1.0
            c = (sx / n, sy / n, sz / n)
            self.items.append((c, max(angle_between(c, v) for v in vs), vs))


class GlobeView(QWidget):
    """What the app would use later: set_home / set_exit / connect_ / disconnect_, plus the signals below."""
    state_changed = pyqtSignal(str)
    picked = pyqtSignal(str)
    hovered = pyqtSignal(str)
    ZMIN, ZMAX = 0.7, 14.0

    def __init__(self, cfg=None, parent=None):
        super().__init__(parent)
        self.setMinimumSize(120, 120)
        self.setMouseTracking(True)
        self.codes = globedata.codes()
        self.loc = self.make_places()                # code -> (English name, lat, lon): the countries and the city servers
        self._levels = [None, None, None]            # the dot levels are made when they are first needed
        self.node_vec = {c: unit(self.loc[c][1], self.loc[c][2]) for c in self.loc}    # where a marker or the arc ends
        self.pin_vec = self.make_pins()              # the dots that are drawn and can be picked (a place that has the spot of another is left out)
        self.line_cache = {}
        self.cfg = globecfg.defaults()
        if cfg:
            self.cfg.update({k: globecfg.clean(k, x) for k, x in cfg.items() if k in self.cfg})
        self.cfg_rev = 0                             # counts changes of cfg: the cached picture is made again
        self.home, self.exit = "de", "us"
        if self.home not in self.loc or self.exit not in self.loc:
            self.home, self.exit = self.codes[0], self.codes[-1]
        self.state = "idle"                          # idle / connecting / connected / disconnecting
        self.pending = None                          # an exit to connect to once the old arc has gone
        self.hold = False                            # True: wait at the end of the arc until the real connection is up (set_hold)
        self.progress = 0.0                          # how much of the arc is drawn
        self.phase = 0.0                             # seconds since connect started
        self.since_connected = 99.0
        self.clock = 0.0
        self.lat0, self.lon0, self.zoom = 18.0, 10.0, 1.0
        self.pan = (0.0, 0.0)                        # the globe is moved on screen by pan * radius, to keep an arc in the middle
        self.cam = None                              # (from, to, t, duration); from/to = (lat, lon, zoom, pan_x, pan_y)
        self.dragging, self.press_pos, self.moved = False, None, 0.0
        self.drag_samples = []                       # (time, x, y) of the last moments of a drag, to find the speed at release
        self.glide = (0.0, 0.0)                      # screen speed (px per second) of the globe after letting go
        self.hover = ""
        self.frame_ms = []
        self.last_paint = perf_counter()
        self.fps = 0.0
        self._cats = {}
        rng = random.Random(7)                       # its own generator: the app's random numbers stay untouched
        self.stars = [(rng.random(), rng.random(), rng.random()) for _ in range(110)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.last_tick = perf_counter()
        self.recolor()
        self.ufo = None                              # the Easter egg (globeegg.attach) plugs in here
        self.hint = None
        self.timer.start(16)

    def resizeEvent(self, e):
        for layer in (self.ufo, self.hint):
            if layer:
                layer.setGeometry(self.rect())
        super().resizeEvent(e)

    def level(self, i):
        """The dots of level of detail i (0 Low, 1 Medium, 2 High). Made the first time they are needed."""
        if self._levels[i] is None:
            self._levels[i] = DotLevel(i)
        return self._levels[i]

    def set_option(self, key, value):
        """Changes one look option (a key of globecfg.DEFAULTS) and redraws."""
        if key not in self.cfg:
            return
        self.cfg[key] = globecfg.clean(key, value)
        self.cfg_rev += 1
        if key.startswith(("arc_", "c_")) or key in ("tilt", "light"):
            self.recolor()
        self.update()
        self.wake()

    def set_options(self, cfg):
        """Many options at once (e.g. after Reset to defaults or loading the saved ones)."""
        self.cfg.update({k: globecfg.clean(k, x) for k, x in cfg.items() if k in self.cfg})
        self.cfg_rev += 1
        self.recolor()
        self.wake()

    # ---- colors --------------------------------------------------------------------------------------------------------
    @property
    def pal(self):
        """The look of the globe itself (light or dark). Space is always SPACE."""
        return LIGHT_GLOBE if self.cfg["light"] else DARK

    def col(self, key):
        """land / hideme / home / connecting / connected: the user's choice, or the default of the look."""
        chosen = self.cfg.get("c_" + key)
        if chosen:
            return chosen
        return {"connecting": AMBER, "connected": GREEN}.get(key) or self.pal[{"land": "land", "hideme": "land_hideme", "home": "home"}[key]]

    def marker_color(self, role):
        """The color of the home / exit marker: the user's own choice, or (not chosen) the color of the country itself."""
        chosen = self.cfg.get("c_" + role + "_marker")
        if chosen:
            return chosen
        if role == "home":
            return self.col("home")
        return self.state_color() if self.state != "idle" else self.pal["land_exit"]

    def state_color(self):
        if self.state in ("connecting", "disconnecting"):
            return self.col("connecting")
        return self.col("connected") if self.state == "connected" else self.pal["rim"]

    def arc_pair(self):
        preset = ARC_PRESETS.get(self.cfg["arc_preset"])
        return preset or (self.cfg["arc_custom_a"], self.cfg["arc_custom_b"])

    def arc_color(self, t):
        """The arc's color at t (0 = home end, 1 = exit end). arc_mid is where the change from the first to the second color is centred."""
        a, b = self.arc_pair()
        c = self.cfg["arc_mid"] / 100.0
        h = max(0.02, min(c, 1 - c))
        return mix(a, b, ease((t - (c - h)) / (2 * h)))

    # ---- API -----------------------------------------------------------------------------------------------------------
    def recolor(self):
        self._cats = {}
        self.arc_world = self.make_arc()
        self.update()

    def make_places(self):
        """The countries (the hub city of globe.bin, or the node of globenodes) and then the city / state servers."""
        loc = {c: globedata.location(c) for c in self.codes}
        for c, (lat, lon) in globenodes.COUNTRY_POINTS.items():
            if c in loc:
                loc[c] = (loc[c][0], lat, lon)
        for city, (lat, lon) in globenodes.CITY_POINTS.items():
            if parent_of(city) in loc:
                loc[city] = (english_name(city), lat, lon)
        return loc

    def make_pins(self):
        pins, spots = {}, []
        for c in self.loc:                           # countries first, so that a country wins where a city has the same spot
            spot = (self.loc[c][1], self.loc[c][2])
            if all(globenodes.degrees_between(spot, other) > 0.15 for other in spots):
                spots.append(spot)
                pins[c] = self.node_vec[c]
        return pins

    def cats(self, li):
        """Per dot of level li: 0 other land, 1 a hide.me country, 2 the exit, 3 the home."""
        key = (self.home, self.exit)
        have = self._cats.get(li)
        if have is None or have[0] != key:
            home, exit_ = parent_of(self.home), parent_of(self.exit)       # a city server lights up its country
            mp = [0] + [3 if c == home else 2 if c == exit_ else 1 for c in self.codes]
            have = (key, [mp[o] for o in self.level(li).owner])
            self._cats[li] = have
        return have[1]

    def set_home(self, code):
        if code not in self.loc:
            return
        self.home = code
        self.recolor()

    def set_exit(self, code):
        if code == self.exit or code not in self.loc:
            return
        if self.state in ("connecting", "connected"):
            self.connect_(code)                      # switching: the old arc goes first
            return
        self.exit = code
        self.recolor()

    def fit_zoom(self, a, b):
        """The zoom at which the two ends of the arc fill cfg['fit'] percent of the view. Long connections: no zoom."""
        ang = angle_between(a, b)
        if ang < 1e-4:
            return self.ZMAX
        if ang > self.cfg["zoom_limit"] * D2R:
            return 1.0
        # how far from the middle of the arc the two countries reach (the biggest piece of each, not far islands)
        mid = slerp(a, b, 0.5)
        r = ang / 2
        for c in (self.home, self.exit):
            clat, clon, rad = globedata.cap(parent_of(c))
            r = max(r, angle_between(mid, unit(clat, clon)) + rad * D2R)
        z = (self.cfg["fit"] / 100.0) / (0.72 * math.sin(min(r, math.pi / 2)))
        return 1.0 if z < 1.2 else min(self.ZMAX, z)

    def connect_(self, code=None):
        code = code or self.exit
        if code not in self.loc:
            return
        if self.state != "idle" and (code != self.exit or self.state == "disconnecting"):
            self.pending = code
            if self.state != "disconnecting":
                self.set_state("disconnecting")
            return
        if self.state in ("connecting", "connected"):
            return
        self.exit = code
        self.recolor()
        self.phase = 0.0
        self.progress = 0.0
        a, b = self.node_vec[self.home], self.node_vec[self.exit]
        mid0 = mid = slerp(a, b, 0.5) if angle_between(a, b) > 1e-3 else b
        n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
        nl = math.sqrt(sum(c * c for c in n))
        phi = self.cfg["tilt"] * D2R
        if nl > 1e-3 and phi > 0:
            # look at the arc from a little to the side, so that it shows as a rainbow and not as a flat line
            n = tuple(c / nl for c in n)
            sign = 1 if n[1] >= 0 else -1
            mid = tuple(mid[i] * math.cos(phi) + sign * n[i] * math.sin(phi) for i in range(3))
        lat, lon = to_latlon(mid)
        lat = max(-55.0, min(55.0, lat))
        z = self.fit_zoom(a, b) if self.cfg["auto_zoom"] else self.zoom
        # zoomed in, the side view would move the arc away from the middle: move the globe on screen to bring it back
        m = view_matrix(lat, lon)
        X = m[0][0] * mid0[0] + m[0][1] * mid0[1] + m[0][2] * mid0[2]
        Y = m[1][0] * mid0[0] + m[1][1] * mid0[1] + m[1][2] * mid0[2]
        f = ease((z - 1.2) / 1.8)
        self.turn_to(lat, lon, z, (-X * f, Y * f))
        self.set_state("connecting")

    def set_hold(self, on):
        """While on, a connecting arc waits at its end (the real connection is not up yet); off lets it finish."""
        self.hold = bool(on)
        self.wake()

    def snap_connected(self, code):
        """Show `code` as connected at once, without the flight (for a window that opens while already connected)."""
        if code not in self.loc:
            return
        self.hold = False
        if self.state != "idle":
            self.pending = None
            self.state = "idle"
            self.progress = 0.0
        self.connect_(code)
        self.advance(self.cfg["turn_dur"] + self.cfg["arc_dur"] + self.cfg["handshake"] + 2.0)
        self.wake()

    def disconnect_(self):
        self.pending = None
        if self.state in ("connecting", "connected"):
            self.set_state("disconnecting")
            if self.cfg["auto_zoom"]:
                self.turn_to(self.lat0, self.lon0, 1.0, (0.0, 0.0))      # all the way out again

    def set_state(self, state):
        self.state = state
        self.state_changed.emit(state)
        self.wake()

    def turn_to(self, lat, lon, zoom=None, pan=None):
        z = self.zoom if zoom is None else max(self.ZMIN, min(self.ZMAX, zoom))
        pan = self.pan if pan is None else pan
        self.cam = ((self.lat0, self.lon0, self.zoom, *self.pan), (lat, lon, z, *pan), 0.0, max(0.05, self.cfg["turn_dur"]))
        self.wake()

    def wake(self):
        self.last_tick = perf_counter()
        if not self.timer.isActive():
            self.timer.start(16)

    # ---- geometry ------------------------------------------------------------------------------------------------------
    def make_arc(self, n=110):
        a, b = self.node_vec[self.home], self.node_vec[self.exit]
        ang = angle_between(a, b)
        if ang < 1e-3:
            return []
        if ang > math.pi - 1e-3:
            b = unit(self.loc[self.exit][1], self.loc[self.exit][2] + 0.5)
        lift = 0.04 + 0.26 * (ang / math.pi)
        out = []
        for i in range(n + 1):
            t = i / n
            p = slerp(a, b, t)
            r = 1.0 + lift * math.sin(math.pi * t)
            out.append((p[0] * r, p[1] * r, p[2] * r))
        return out

    def lineset(self, key, getter):
        if key not in self.line_cache:
            self.line_cache[key] = LineSet(getter())
        return self.line_cache[key]

    def geom(self):
        w, h = self.width(), self.height()
        R = min(w, h) / 2 * 0.72 * self.zoom
        return w / 2 + self.pan[0] * R, h / 2 + self.pan[1] * R, R

    def project(self, m, v, cx, cy, R):
        X = m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2]
        Y = m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2]
        Z = m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]
        return cx + X * R, cy - Y * R, Z, X, Y

    def dot_level(self):
        """Which dots to use: more detail when zoomed in, but never more than the user allows (Low 0, Medium 1, High 2)."""
        return min(2 if self.zoom >= 5.5 else 1 if self.zoom >= 2.6 else 0, int(self.cfg["detail_max"]))

    def view_cap(self):
        """-> (the point of the globe in the middle of the widget, how far the corners reach from it, in radians)."""
        cx, cy, R = self.geom()
        X, Y = (self.width() / 2 - cx) / R, -(self.height() / 2 - cy) / R
        r2 = X * X + Y * Y
        if r2 >= 0.98:
            return unit(self.lat0, self.lon0), math.pi / 2
        Z = math.sqrt(1 - r2)
        d = math.hypot(self.width() / 2, self.height() / 2)
        theta = math.pi / 2 if d >= R else min(math.pi / 2, math.asin(d / R) / max(0.4, Z))
        return self.unrotate(X, Y, Z), theta

    def world_point(self, pos):
        """The world direction under a screen position (orthographic view), or None outside the globe."""
        cx, cy, R = self.geom()
        X, Y = (pos.x() - cx) / R, -(pos.y() - cy) / R
        if X * X + Y * Y > 1.0:
            return None
        return self.unrotate(X, Y, math.sqrt(1 - X * X - Y * Y))

    def unrotate(self, X, Y, Z):
        m = view_matrix(self.lat0, self.lon0)     # a rotation: the inverse is the transpose
        return (m[0][0] * X + m[1][0] * Y + m[2][0] * Z, m[0][1] * X + m[1][1] * Y + m[2][1] * Z,
                m[0][2] * X + m[1][2] * Y + m[2][2] * Z)

    def pick(self, pos):
        """-> country code under the mouse (a pin or a land dot), or ''"""
        cx, cy, R = self.geom()
        m = view_matrix(self.lat0, self.lon0)
        best, code = 14.0, ""
        for c, v in self.pin_vec.items():
            sx, sy, z, _, _ = self.project(m, v, cx, cy, R)
            d = math.hypot(sx - pos.x(), sy - pos.y())
            if z > 0 and d < best:
                best, code = d, c
        if code:
            return code
        w = self.world_point(pos)
        return self.owner_at(w) if w else ""

    def owner_at(self, w):
        li = self.dot_level()
        lvl = self.level(li)
        bd, bi = (lvl.step * D2R * 1.3) ** 2, -1
        for idxs in lvl.gather(w, 0.02):
            for i in idxs:
                v = lvl.vec[i]
                d = (v[0] - w[0]) ** 2 + (v[1] - w[1]) ** 2 + (v[2] - w[2]) ** 2
                if d < bd:
                    bd, bi = d, i
        o = lvl.owner[bi] if bi >= 0 else 0
        return self.codes[o - 1] if o else ""

    # ---- time -----------------------------------------------------------------------------------------------------------
    def tick(self):
        if not self.isVisible():
            self.timer.stop()                        # hidden: nothing is drawn, no CPU
            return
        now = perf_counter()
        dt = min(0.05, now - self.last_tick)
        self.last_tick = now
        self.advance(dt)
        if self.timer.isActive():
            self.timer.setInterval(16 if self.interactive() else 33)   # slow things (idle spin, the pulse) need only 30 frames a second
        self.update()

    def interactive(self):
        """True while the picture changes fast and must be smooth: dragging, flying, gliding, the arc growing."""
        return bool(self.dragging or self.cam or abs(self.glide[0]) > 8 or abs(self.glide[1]) > 8
                    or self.state in ("connecting", "disconnecting"))

    def showEvent(self, e):
        super().showEvent(e)
        self.wake()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.timer.stop()

    def advance(self, dt):
        """Moves the animation forward by dt seconds (the timer calls this; tests can too)."""
        self.clock += dt
        busy = False
        if self.cam:
            (la, lo, z0, px0, py0), (tla, tlo, z1, px1, py1), t, dur = self.cam
            t += dt
            e = ease(t / dur)
            self.lat0 = la + (tla - la) * e
            self.lon0 = lerp_lon(lo, tlo, e) % 360
            self.zoom = z0 * (z1 / z0) ** e
            self.pan = (px0 + (px1 - px0) * e, py0 + (py1 - py0) * e)
            self.cam = None if t >= dur else (self.cam[0], self.cam[1], t, dur)
            busy = True
        elif not self.dragging and (abs(self.glide[0]) > 8 or abs(self.glide[1]) > 8):
            cx, cy, R = self.geom()
            self.lon0 = (self.lon0 - self.glide[0] * dt / R / D2R) % 360
            self.lat0 = max(-80.0, min(80.0, self.lat0 + self.glide[1] * dt / R / D2R))
            f = math.exp(-(9.0 - 5.5 * self.cfg["glide_strength"] / 100.0) / GLIDE_BOOST * dt)   # a stronger glide slows down more slowly
            self.glide = (self.glide[0] * f, self.glide[1] * f)
            busy = True
        elif self.state == "idle" and not self.dragging and self.cfg["spin"] > 0:
            self.lon0 = (self.lon0 + self.cfg["spin"] * dt) % 360
            busy = True
        arc_dur, delay = max(0.1, self.cfg["arc_dur"]), 0.25
        if self.state == "connecting":
            self.phase += dt
            self.progress = ease((self.phase - delay) / arc_dur)
            if self.phase > delay + arc_dur + self.cfg["handshake"] and not self.hold:
                self.since_connected = 0.0
                self.set_state("connected")
            busy = True
        elif self.state == "connected":
            self.since_connected += dt
            busy = True
        elif self.state == "disconnecting":
            self.progress = max(0.0, self.progress - dt / 0.6)
            if self.progress <= 0:
                self.state = "idle"
                self.state_changed.emit("idle")
                if self.pending:
                    code, self.pending = self.pending, None
                    self.connect_(code)
            busy = True
        if self.hint:
            self.hint.check()
        if not busy and not self.dragging and self.timer.isActive():
            self.timer.stop()                        # nothing moves: no CPU

    # ---- mouse -----------------------------------------------------------------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.dragging, self.press_pos, self.moved = True, e.position(), 0.0
            self.last_pos = e.position()
            self.cam = None
            self.glide = (0.0, 0.0)
            self.drag_samples = [(perf_counter(), e.position().x(), e.position().y())]
            self.wake()

    def mouseMoveEvent(self, e):
        if self.dragging:
            cx, cy, R = self.geom()
            dx, dy = e.position().x() - self.last_pos.x(), e.position().y() - self.last_pos.y()
            self.moved += abs(dx) + abs(dy)
            k = 1 / R / D2R
            self.lon0 = (self.lon0 - dx * k) % 360          # the globe stays exactly where you let go: no gliding
            self.lat0 = max(-80.0, min(80.0, self.lat0 + dy * k))
            self.last_pos = e.position()
            now = perf_counter()
            self.drag_samples = [q for q in self.drag_samples if now - q[0] < 0.12] + [(now, e.position().x(), e.position().y())]
            self.update()
        else:
            code = self.pick(e.position())
            if code != self.hover:
                self.hover = code
                self.hovered.emit(code)
                self.setCursor(Qt.CursorShape.PointingHandCursor if code in self.pin_vec else Qt.CursorShape.ArrowCursor)
                if code:
                    QToolTip.showText(QCursor.pos(), self.loc[code][0], self)
                else:
                    QToolTip.hideText()
                self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.dragging:
            self.dragging = False
            if self.moved < 5:
                code = self.pick(e.position())
                if code:
                    self.picked.emit(code)
                else:
                    self.maybe_ufo(e.position())
            elif self.cfg["glide"]:
                self.start_glide()
            self.wake()

    def start_glide(self):
        """Lets the globe coast on after a drag. The speed is measured over the last 0.1 s only: if the mouse stopped
        before the button was released, there is no glide."""
        now = perf_counter()
        pts = [q for q in self.drag_samples if now - q[0] < 0.10]
        if len(pts) < 2 or now - pts[-1][0] > 0.06 or pts[-1][0] - pts[0][0] < 0.02:
            return
        dt = pts[-1][0] - pts[0][0]
        vx, vy = (pts[-1][1] - pts[0][1]) / dt, (pts[-1][2] - pts[0][2]) / dt
        gain = (0.30 + 0.50 * self.cfg["glide_strength"] / 100.0) * GLIDE_BOOST
        speed = math.hypot(vx, vy)
        cap = 2500.0
        k = gain * (cap / speed if speed > cap else 1.0)
        self.glide = (vx * k, vy * k)

    def maybe_ufo(self, pos):
        """The Easter egg: zoomed all the way out, a click in space (not on the earth)."""
        cx, cy, R = self.geom()
        if self.zoom <= self.ZMIN * 1.08 and math.hypot(pos.x() - cx, pos.y() - cy) > R * 1.02:
            if self.ufo:
                self.ufo.start()

    def wheelEvent(self, e):
        self.cam = None
        self.glide = (0.0, 0.0)
        self.zoom = max(self.ZMIN, min(self.ZMAX, self.zoom * (1.15 if e.angleDelta().y() > 0 else 1 / 1.15)))
        if self.hint:
            self.hint.check()
        self.update()

    # ---- painting --------------------------------------------------------------------------------------------------------
    def moving(self):
        return bool(self.dragging or self.cam or abs(self.glide[0]) > 8 or abs(self.glide[1]) > 8
                    or (self.state == "idle" and self.cfg["spin"] > 0))

    def scene_key(self):
        return (self.width(), self.height(), self.devicePixelRatioF(), round(self.lat0, 3), round(self.lon0, 3),
                round(self.zoom, 4), round(self.pan[0], 4), round(self.pan[1], 4), self.home, self.exit, self.hover, self.state,
                self.progress <= 0, self.cfg_rev)

    def scene_pixmap(self, moving):
        """Everything that does not animate by itself (space, halo, sphere, lines, dots, outlines, rim, pins) is painted
        once into a pixmap and reused until the view changes. A still globe costs almost nothing."""
        key = self.scene_key()
        if key != getattr(self, "_scene_key", None) or getattr(self, "_scene", None) is None:
            dpr = self.devicePixelRatioF()
            pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.paint_scene(q, moving)
            q.end()
            self._scene, self._scene_key = pm, key
        return self._scene

    def background_pixmap(self):
        """Space, stars, halo and the sphere itself: they only change with size, look, glow and zoom."""
        key = (self.width(), self.height(), self.devicePixelRatioF(), self.cfg["light"], self.cfg["glow"], self.cfg["atmos"],
               round(self.zoom, 4), round(self.pan[0], 4), round(self.pan[1], 4))
        if key != getattr(self, "_bg_key", None):
            dpr = self.devicePixelRatioF()
            pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pal, glow = self.pal, self.cfg["glow"]
            cx, cy, R = self.geom()
            w, h = self.width(), self.height()
            bg = QRadialGradient(cx, cy, max(w, h) * 0.75)
            bg.setColorAt(0, rgb(SPACE["space0"]))
            bg.setColorAt(1, rgb(SPACE["space1"]))
            p.fillRect(QRectF(0, 0, w, h), bg)
            p.setPen(Qt.PenStyle.NoPen)
            for sx, sy, sz in self.stars:
                p.setBrush(rgb("#9fe9ff", 50 + int(80 * sz)))
                p.drawEllipse(QPointF(sx * w, sy * h), 0.6 + sz * 0.9, 0.6 + sz * 0.9)
            if self.cfg["atmos"]:
                halo = QRadialGradient(cx, cy, R * 1.42)
                s0 = 1 / 1.42
                halo.setColorAt(0.0, rgb(pal["rim"], 0))
                halo.setColorAt(s0 - 0.01, rgb(pal["rim"], int(150 * glow)))
                halo.setColorAt(s0 + 0.06, rgb(pal["rim"], int(70 * glow)))
                halo.setColorAt(s0 + 0.16, rgb(pal["rim"], int(22 * glow)))
                halo.setColorAt(1.0, rgb(pal["rim"], 0))
                p.setBrush(halo)
                p.drawEllipse(QPointF(cx, cy), R * 1.42, R * 1.42)
            body = QRadialGradient(cx - R * 0.35, cy - R * 0.4, R * 1.55, cx - R * 0.35, cy - R * 0.4)
            body.setColorAt(0.0, rgb(pal["ocean_hi"]))
            body.setColorAt(0.5, rgb(pal["ocean"]))
            body.setColorAt(1.0, rgb(pal["ocean_lo"]))
            p.setBrush(body)
            p.drawEllipse(QPointF(cx, cy), R, R)
            p.end()
            self._bg, self._bg_key = pm, key
        return self._bg

    def paint_scene(self, p, moving):
        cfg, pal = self.cfg, self.pal
        cx, cy, R = self.geom()
        glow = cfg["glow"]
        m = view_matrix(self.lat0, self.lon0)
        cvec, theta = self.view_cap()
        zoom = self.zoom
        p.drawPixmap(0, 0, self.background_pixmap())

        # borders and coastline: coarse lines when zoomed out, fine ones when zoomed in
        hi = 1 if zoom >= 2.6 else 0
        if cfg["coast"]:
            self.draw_lines(p, m, cx, cy, R, self.lineset(("coast", hi), lambda: globedata.coast(hi)), pal["rim"], 70, 0.8,
                            not moving, cvec, theta)
        if cfg["borders"]:
            self.draw_lines(p, m, cx, cy, R, self.lineset(("borders", hi), lambda: globedata.borders(hi)), pal["rim"], 140, 0.9,
                            not moving, cvec, theta)

        # the dots, in groups [category][depth], so that each group is one drawing call
        li = self.dot_level()
        lvl, cats = self.level(li), self.cats(li)
        vec = lvl.vec
        groups = [[[] for _ in range(4)] for _ in range(4)]
        (a0, a1, a2), (b0, b1, b2), (c0, c1, c2) = m
        for idxs in lvl.gather(cvec, theta):
            for i in idxs:
                x, y, z = vec[i]
                Z = c0 * x + c1 * y + c2 * z
                if Z <= 0.0:
                    continue
                k = (Z > 0.2) + (Z > 0.45) + (Z > 0.72)
                groups[cats[i]][k].append(QPointF(cx + (a0 * x + a1 * y + a2 * z) * R, cy - (b0 * x + b1 * y + b2 * z) * R))
        zmul = min(2.4, 1 + 0.45 * math.log2(max(1.0, zoom))) * (1.0, 0.85, 0.7)[li]
        size = cfg["dot_size"] * zmul
        widths = (1.3, 1.9, 2.4, 2.8)
        alphas = (0.28, 0.55, 0.82, 1.0)
        active = self.state != "idle" or self.progress > 0
        colors = (self.col("land"), self.col("hideme"), self.state_color() if active else pal["land_exit"], self.col("home"))
        p.setRenderHint(QPainter.RenderHint.Antialiasing, not moving)
        for cat in (0, 1, 3, 2):
            for k in range(4):
                pts = groups[cat][k]
                if not pts:
                    continue
                poly = QPolygonF(pts)
                if cat >= 2 and glow > 0:
                    pen = QPen(rgb(colors[cat], int(55 * glow * alphas[k])), widths[k] * size * 3.2)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    p.drawPoints(poly)
                pen = QPen(rgb(colors[cat], int(255 * alphas[k])), widths[k] * size * (1.15 if cat else 1.0))
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                p.drawPoints(poly)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # the home and exit country outlines light up (the exit only while there is a connection)
        for code, color, on in ((self.home, self.col("home"), True), (self.exit, self.state_color(), active)):
            if not on:
                continue
            owner = parent_of(code)
            ring = self.lineset("o" + owner, lambda c=owner: globedata.outline(c))
            if not moving:
                self.draw_lines(p, m, cx, cy, R, ring, color, int(70 * glow), 4.0, True, cvec, theta)
            self.draw_lines(p, m, cx, cy, R, ring, color, 235, 1.4, not moving, cvec, theta)

        # inner rim light, so the sphere has an edge
        edge = QRadialGradient(cx, cy, R)
        edge.setColorAt(0.0, rgb(pal["rim"], 0))
        edge.setColorAt(0.84, rgb(pal["rim"], 0))
        edge.setColorAt(1.0, rgb(pal["rim"], int(130 * glow)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(edge)
        p.drawEllipse(QPointF(cx, cy), R, R)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rgb(pal["rim"], int(110 + 90 * glow)), 1.2))
        p.drawEllipse(QPointF(cx, cy), R, R)

        # pins
        if cfg["pins"]:
            p.setPen(Qt.PenStyle.NoPen)
            pin = (1.8 * cfg["marker_size"]) * min(2.2, zoom ** 0.4)
            for c, v in self.pin_vec.items():
                if c in (self.home, self.exit):
                    continue
                sx, sy, z, _, _ = self.project(m, v, cx, cy, R)
                if z > 0.03:
                    big = pin + (2.2 if c == self.hover else 0)
                    p.setBrush(rgb(pal["land_exit"] if c == self.hover else pal["rim"], int(70 + 150 * z)))
                    p.drawEllipse(QPointF(sx, sy), big, big)

    def paintEvent(self, _event):
        t_start = perf_counter()
        p = QPainter(self)
        moving = self.moving()
        p.drawPixmap(0, 0, self.scene_pixmap(moving))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cfg, pal = self.cfg, self.pal
        cx, cy, R = self.geom()
        m = view_matrix(self.lat0, self.lon0)
        self.draw_arc(p, m, cx, cy, R)
        self.draw_marker(p, m, cx, cy, R, self.home, self.marker_color("home"), "home")
        self.draw_marker(p, m, cx, cy, R, self.exit, self.marker_color("exit"), "exit",
                         self.state_color() if self.state != "idle" else pal["land_exit"])
        self.draw_labels(p, self.compute_labels(m, cx, cy, R))
        self.draw_zoom_label(p)

        # frame rate
        t_end = perf_counter()
        self.frame_ms.append((t_end - t_start) * 1000)
        if len(self.frame_ms) > 40:
            self.frame_ms.pop(0)
        dt = t_end - self.last_paint
        self.last_paint = t_end
        if dt > 0:
            self.fps = self.fps * 0.9 + 0.1 / dt if self.fps else 1 / dt
        if cfg["fps"]:
            p.setPen(rgb(SPACE["text"], 170))
            p.setFont(QFont("monospace", 8))
            li = self.dot_level()
            p.drawText(10, self.height() - 10, f"paint {sum(self.frame_ms) / len(self.frame_ms):.1f} ms   {self.fps:.0f} fps while moving   "
                               f"zoom {self.zoom:.1f}x   detail {li} ({len(self.level(li).vec)} dots)")
        p.end()

    ZOOM_MARGIN = 12     # the zoom label keeps this far from the left and top edges

    def zoom_text(self):
        """The zoom as a percentage: the start is 100%, all the way out 70%."""
        return f"{round(self.zoom * 100)}%"

    def draw_zoom_label(self, p):
        """The only information on the globe: the zoom level, top left, in the globe's neon blue on a grey highlight."""
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        text = self.zoom_text()
        box = QFontMetricsF(font).boundingRect(text)
        pad_x, pad_y = 7, 3
        rect = QRectF(self.ZOOM_MARGIN, self.ZOOM_MARGIN, box.width() + 2 * pad_x, box.height() + 2 * pad_y)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(78, 86, 98, 185))          # grey: readable over the dark space and over neon-blue dots alike
        p.drawRoundedRect(rect, 5, 5)
        p.setPen(rgb(SPACE["rim"]))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def draw_lines(self, p, m, cx, cy, R, lineset, color, alpha, width, smooth, cvec, theta):
        p.setRenderHint(QPainter.RenderHint.Antialiasing, smooth)
        pen = QPen(rgb(color, alpha), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        (a0, a1, a2), (b0, b1, b2), (c0, c1, c2) = m
        px, py, pz = cvec
        for (mx, my, mz), radius, vs in lineset.items:
            if mx * px + my * py + mz * pz < math.cos(min(math.pi, theta + radius)):
                continue                                     # this piece is out of view
            run = []
            for x, y, z in vs:
                if c0 * x + c1 * y + c2 * z > 0.02:
                    run.append(QPointF(cx + (a0 * x + a1 * y + a2 * z) * R, cy - (b0 * x + b1 * y + b2 * z) * R))
                elif run:
                    if len(run) > 1:
                        p.drawPolyline(QPolygonF(run))
                    run = []
            if len(run) > 1:
                p.drawPolyline(QPolygonF(run))
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    def arc_xy(self, m, cx, cy, R, v):
        sx, sy, z, X, Y = self.project(m, v, cx, cy, R)
        return QPointF(sx, sy), (z > 0 or X * X + Y * Y > 1.0)

    def draw_arc(self, p, m, cx, cy, R):
        if not self.arc_world or self.progress <= 0.001:
            return
        glow = self.cfg["glow"]
        n = len(self.arc_world) - 1
        head = self.progress * n
        k_end = int(head)
        pulse = (self.clock * 0.42) % 1.0 if self.state == "connected" else None
        pts = [self.arc_xy(m, cx, cy, R, v) for v in self.arc_world[:k_end + 2]]
        for i in range(min(k_end + 1, n)):
            (p1, v1), (p2, v2) = pts[i], pts[i + 1]
            if not (v1 and v2):
                continue
            t = (i + 0.5) / n
            col = self.arc_color(t)
            boost = 1.0 + 1.6 * max(0.0, 1 - (head - i) / (0.16 * n)) if self.state in ("connecting", "disconnecting") else 1.0
            if pulse is not None:
                boost += 1.7 * max(0.0, 1 - abs(t - pulse) / 0.10)
            name = col.name()
            pen = QPen(rgb(name, int(min(255, 50 * glow * boost))), 7.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(p1, p2)
            pen = QPen(rgb(name, int(min(255, 190 + 30 * boost))), 1.6 + 0.7 * (boost - 1))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(p1, p2)
        # the bright head
        if self.state in ("connecting", "disconnecting") and 0 < self.progress < 1 and head <= n:
            i = min(n, k_end)
            frac = head - i
            (p1, v1), (p2, v2) = pts[i], pts[min(i + 1, len(pts) - 1)]
            if v1 and v2:
                pos = QPointF(p1.x() + (p2.x() - p1.x()) * frac, p1.y() + (p2.y() - p1.y()) * frac)
                g = QRadialGradient(pos, 13)
                g.setColorAt(0, rgb("#ffffff", 255))
                g.setColorAt(0.25, rgb(self.arc_color(min(1.0, self.progress)).name(), int(200 * (0.5 + 0.5 * glow))))
                g.setColorAt(1, rgb(self.arc_color(min(1.0, self.progress)).name(), 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(pos, 13, 13)

    def draw_marker(self, p, m, cx, cy, R, code, color, role, ring_color=None):
        sx, sy, z, _, _ = self.project(m, self.node_vec[code], cx, cy, R)
        if z <= 0.02:
            return
        glow, size = self.cfg["glow"], self.cfg["marker_size"]
        pos = QPointF(sx, sy)
        if role == "exit" and self.state != "idle":
            # expanding rings: amber while connecting, a green burst when it connects, then a slow green beat
            if self.state == "connecting" or self.state == "disconnecting":
                rings = [((self.clock * 0.9 + k / 2) % 1.0) for k in range(2)]
            else:
                rings = [(self.clock * 0.42 + 0.5) % 1.0] if self.since_connected > 0.9 else [self.since_connected / 0.9]
            for f in rings:
                p.setPen(QPen(rgb(ring_color or color, int(200 * (1 - f) * (0.4 + 0.6 * glow))), 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(pos, (5 + 24 * f) * size, (5 + 24 * f) * size)
        g = QRadialGradient(pos, 15 * size)
        g.setColorAt(0, rgb(color, int(190 * (0.4 + 0.6 * glow))))
        g.setColorAt(1, rgb(color, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(pos, 15 * size, 15 * size)
        draw_icon(p, self.cfg[role + "_icon"], sx, sy, 7.0 * size, color)

    # ---- names ---------------------------------------------------------------------------------------------------------------
    def label_font(self, bold=False):
        f = QFont("sans")
        f.setPixelSize(int(min(13, 9 + 1.1 * math.log2(max(1.0, self.zoom)))) + (1 if bold else 0))
        f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Medium)
        return f

    def compute_labels(self, m, cx, cy, R):
        """-> [(x, y, text, bold)]: the home and exit names, and (if wanted) the names of all the countries that can connect.
        Names that would sit on top of another one are left out; zoom in to see more of them."""
        cfg = self.cfg
        if not (cfg["labels"] or cfg["all_names"]):
            return []
        placed, out = [], []
        w, h = self.width(), self.height()
        metrics = {True: QFontMetricsF(self.label_font(True)), False: QFontMetricsF(self.label_font(False))}

        def add(code, bold, force=False):
            sx, sy, z, _, _ = self.project(m, self.node_vec[code], cx, cy, R)
            if z <= 0.08:
                return
            fm = metrics[bold]
            tw, th = fm.horizontalAdvance(self.loc[code][0]) + 4, fm.height()
            for dx, dy in ((8, -th - 2), (-8 - tw, -th - 2), (8, 2), (-8 - tw, 2)):
                rect = QRectF(sx + dx, sy + dy, tw, th)
                if rect.left() < 0 or rect.top() < 0 or rect.right() > w or rect.bottom() > h:
                    continue
                if force or not any(rect.intersects(r) for r in placed):
                    placed.append(rect)
                    out.append((rect.x(), rect.y(), self.loc[code][0], bold))
                    return

        if cfg["labels"]:
            add(self.home, True, True)
            add(self.exit, True, True)
        if cfg["all_names"]:
            codes = [c for c in self.codes if c not in (self.home, self.exit)]
            codes.sort(key=lambda c: -self.project(m, self.node_vec[c], cx, cy, R)[2])     # the ones facing us first
            for c in codes:
                add(c, False)
        return out

    def draw_labels(self, p, labels):
        pal = self.pal
        for x, y, text, bold in labels:
            p.setFont(self.label_font(bold))
            rect = QRectF(x, y, 400, 30)
            p.setPen(rgb(pal["ocean_lo"], 200))
            for ox, oy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                p.drawText(rect.translated(ox, oy), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, text)
            p.setPen(rgb(pal["text"], 245 if bold else 215))
            p.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, text)


# ---- the demo window ---------------------------------------------------------------------------------------------------
