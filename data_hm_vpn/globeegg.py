"""The Easter egg: a hidden extra for both globes (the software and the 3D one).

It is drawn by plain QPainter code in two transparent layers over the globe, so one copy of the code serves both. `attach(view)`
plugs the layers into a globe as `view.ufo` and `view.hint`; the globe calls `view.hint.check()` when the zoom changes and
`view.maybe_ufo(pos)` when the mouse is released. Nothing here is loaded before the full window and its globe are used.
Find out what it does by exploring."""
import math
from time import perf_counter

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (QBrush, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPainterPathStroker, QPen,
                         QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QWidget

from data_hm_vpn.globelook import ease, rgb

# ---- the Easter egg ----------------------------------------------------------------------------------------------------
def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def window(t, t0, t1, fade=0.18):
    """1 between t0 and t1, fading in and out over `fade` seconds."""
    return clamp01((t - t0) / fade) * clamp01((t1 - t) / fade)


# Star Trek-like capital letters: wide, squared, with cut corners. Drawn as strokes on a 4 x 5 grid (y points down).
TREK_GLYPHS = {
    "E": [[(4, 0), (0, 0), (0, 5), (4, 5)], [(0, 2.5), (3.2, 2.5)]],
    "X": [[(0, 0), (4, 5)], [(4, 0), (0, 5)]],
    "P": [[(0, 5), (0, 0), (3, 0), (4, 1), (4, 1.6), (3, 2.5), (0, 2.5)]],
    "L": [[(0, 0), (0, 5), (4, 5)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 4), (3, 5), (1, 5), (0, 4), (0, 1), (1, 0)]],
    "R": [[(0, 5), (0, 0), (3, 0), (4, 1), (4, 1.6), (3, 2.5), (0, 2.5)], [(2, 2.5), (4, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 5)]],
    "H": [[(0, 0), (0, 5)], [(4, 0), (4, 5)], [(0, 2.5), (4, 2.5)]],
    "S": [[(4, 0), (1, 0), (0, 1), (0, 1.6), (1, 2.5), (3, 2.5), (4, 3.4), (4, 4), (3, 5), (0, 5)]],
    "A": [[(0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 5)], [(0, 2.8), (4, 2.8)]],
    "C": [[(4, 0), (1, 0), (0, 1), (0, 4), (1, 5), (4, 5)]],
    "N": [[(0, 5), (0, 0), (4, 5), (4, 0)]],
    "D": [[(0, 0), (0, 5), (2.8, 5), (4, 4), (4, 1), (2.8, 0), (0, 0)]],
    "B": [[(0, 0), (0, 5), (3, 5), (4, 4.2), (4, 3.3), (3, 2.5), (0, 2.5)], [(0, 0), (3, 0), (4, 0.8), (4, 1.7), (3, 2.5)]],
    "Y": [[(0, 0), (2, 2.5), (4, 0)], [(2, 2.5), (2, 5)]],
}
_TREK_PATHS = {}


def trek_path(ch):
    """The letter as a filled shape (stroked once, on the 4 x 5 grid)."""
    if ch not in _TREK_PATHS:
        line = QPainterPath()
        for poly in TREK_GLYPHS[ch]:
            line.moveTo(*poly[0])
            for pt in poly[1:]:
                line.lineTo(*pt)
        stroker = QPainterPathStroker()
        stroker.setWidth(0.95)
        stroker.setCapStyle(Qt.PenCapStyle.FlatCap)
        stroker.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        _TREK_PATHS[ch] = stroker.createStroke(line).simplified()
    return _TREK_PATHS[ch]


class TrekHint(QWidget):
    """A clue for the Easter egg: when the globe is zoomed all the way out, EXPLORE THE SPACE AND BEYOND flies in from the
    middle of the view to the bottom, in Star Trek style lettering, with a light sweep. It flies past and fades when you zoom in."""
    TEXT = "EXPLORE THE SPACE AND BEYOND"
    FLY, SWEEP = 2.4, 1.0

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.t, self.on, self.fade = 0.0, False, 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.last = perf_counter()
        self.hide()

    def check(self):
        want = self.view.zoom <= self.view.ZMIN * 1.08 and not self.view.ufo.running
        if want == self.on:
            return
        self.on = want
        if want:
            self.t = 0.0
            self.setGeometry(self.view.rect())
            self.show()
            self.raise_()
        self.last = perf_counter()
        if not self.timer.isActive():
            self.timer.start(16)

    def showEvent(self, e):
        super().showEvent(e)
        if (self.on or self.fade > 0) and not self.timer.isActive():
            self.last = perf_counter()               # the globe was hidden on the way: go on where it stopped
            self.timer.start(16)

    def tick(self):
        now = perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        if not self.view.isVisible():
            self.timer.stop()                         # the globe is hidden: nothing runs
            return
        if self.on:
            self.t += dt
            self.fade = min(1.0, self.fade + dt / 0.25)
            if self.t > self.FLY + self.SWEEP:
                self.timer.stop()                         # arrived: nothing moves any more, no CPU
        else:
            self.fade = max(0.0, self.fade - dt / 0.4)
            if self.fade <= 0:
                self.timer.stop()
                self.hide()
                return
        self.update()

    def paintEvent(self, _event):
        if self.fade <= 0:
            return
        w, h = self.width(), self.height()
        gap, space = 1.25, 2.6                            # between letters, and the width of a space
        k = 1 - (1 - clamp01(self.t / self.FLY)) ** 3      # the flight: fast at first, then slowing to a stop
        q = 1.0 - self.fade if not self.on else 0.0       # while leaving: flies past the viewer
        tracking = 1.0 + 1.3 * (1 - k) ** 2                 # the letters start far apart
        letters, x = [], 0.0
        for ch in self.TEXT:
            if ch == " ":
                x += space * tracking
                continue
            letters.append((ch, x))
            x += (4 + gap) * tracking
        width_units = x - gap * tracking
        final = min(0.80 * w, 780.0) / (4 * 24 + gap * 23 + space * 4)          # pixels per unit when it has arrived
        sc = final * (0.05 + 0.95 * k) * (1 + 0.5 * q)
        ycen_final = h - max(20.0, 0.045 * h) - 2.5 * final
        ycen = h * 0.5 + (ycen_final - h * 0.5) * k
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(self.fade * clamp01(self.t / 0.5 + q))
        p.translate((w - width_units * sc) / 2, ycen - 2.5 * sc)
        p.scale(sc, sc)
        whole = QPainterPath()
        for ch, lx in letters:
            whole.addPath(trek_path(ch).translated(lx, 0))
        glow = QPen(rgb("#6fc4ff", 70), 0.9)
        glow.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.strokePath(whole, glow)
        g = QLinearGradient(0, 0, 0, 5)
        g.setColorAt(0.0, rgb("#f4fbff"))
        g.setColorAt(0.5, rgb("#a9cdea"))
        g.setColorAt(1.0, rgb("#5f8fbd"))
        p.fillPath(whole, QBrush(g))
        p.setPen(QPen(rgb("#dff2ff", 150), 0.07))
        p.drawPath(whole)
        s = (self.t - self.FLY) / self.SWEEP                # a light sweep over the letters once they have arrived
        if 0 <= s <= 1:
            cxs = -8 + (width_units + 16) * s
            sw = QLinearGradient(cxs - 6, 0, cxs + 6, 0)
            sw.setColorAt(0, rgb("#ffffff", 0))
            sw.setColorAt(0.5, rgb("#ffffff", 235))
            sw.setColorAt(1, rgb("#ffffff", 0))
            p.fillPath(whole, QBrush(sw))
        p.end()


# ---- Mulder and Scully (simple cartoon figures: costume, hair and badge, not likenesses) --------------------------------
AGENTS = {
    "mulder": dict(skin="#f1c8a4", hair="#4a3222", coat="#1d2027", coat_dark="#353a45", trousers="#2c2f38", shoe="#101114", rim="#7d879a",
                   width=19.0, hem=23.0, hem_y=-44.0, hands=((-23, -60), (23, -60))),
    "scully": dict(skin="#f6d5bc", hair="#c4561e", coat="#1b1e26", coat_dark="#353945", trousers="#1f222a", shoe="#101114", rim="#7d879a",
                   width=19.0, hem=22.0, hem_y=-56.0, hands=((-22, -60), (22, -60))),
}


def two_link(S, T, l1, l2, bend):
    """Two-bone arm: the elbow for a shoulder S and a hand target T (the hand stops short if T is out of reach)."""
    dx, dy = T[0] - S[0], T[1] - S[1]
    d = max(1e-6, math.hypot(dx, dy))
    reach = l1 + l2 - 0.01
    if d > reach:
        T = (S[0] + dx / d * reach, S[1] + dy / d * reach)
        d = reach
    ux, uy = dx / d, dy / d
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - a * a))
    return (S[0] + ux * a - uy * h * bend, S[1] + uy * a + ux * h * bend), T


def lerp2(a, b, k):
    return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)


def draw_agent(p, who, x, y, s, flip, phase, amp, look, hands, dip=0.0, brow=0.0, palm=0.0, finger=None):
    """One agent standing on (x, y), s pixels per unit (the figure is about 150 units tall). flip 1 = faces left, -1 = faces
    right (in between = turning round). look -1..1 turns only the head. hands = two hand targets (local units)."""
    A = AGENTS[who]
    mulder = who == "mulder"
    p.save()
    p.translate(x, y)
    p.scale(s * (flip if abs(flip) > 0.04 else 0.04), s)
    ink = QPen(rgb("#14181c", 235), 1.5)
    ink.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(ink)
    p.translate(0, -abs(math.sin(phase)) * 2.4 * amp)                    # a little bounce when walking
    sw = math.sin(phase) * amp * 0.45
    for sign, ang in ((-1, sw), (1, -sw)):                                # legs
        p.save()
        p.translate(sign * 8.5, -62)
        p.rotate(math.degrees(ang))
        p.setPen(QPen(rgb(A["rim"], 200), 1.2))
        p.setBrush(rgb(A["trousers"]))
        p.drawRoundedRect(QRectF(-5.5, -2, 11, 63), 4, 4)
        p.setPen(ink)
        p.setBrush(rgb(A["shoe"]))
        p.drawEllipse(QPointF(-3.5, 60.5), 8.5, 4.2)
        p.restore()
    p.setBrush(rgb(A["skin"]))                                            # neck
    p.drawRect(QRectF(-4.2, -126, 8.4, 11))
    w, hem, hy = A["width"], A["hem"], A["hem_y"]                         # coat / jacket
    body = QPainterPath()
    body.moveTo(-w + 3, -118)
    body.lineTo(w - 3, -118)
    body.quadTo(w + 1, -118, w + 1, -110)
    body.lineTo(hem, hy)
    body.lineTo(-hem, hy)
    body.lineTo(-w - 1, -110)
    body.quadTo(-w - 1, -118, -w + 3, -118)
    p.setBrush(rgb(A["coat"]))
    p.setPen(QPen(rgb(A["rim"], 215), 1.3))
    p.drawPath(body)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(rgb("#f4f4ef"))                                            # white shirt in the V
    p.drawPolygon(QPolygonF([QPointF(-6.5, -119), QPointF(6.5, -119), QPointF(0, -99)]))
    if mulder:
        p.setBrush(rgb("#8a2231"))                                        # tie
        p.drawPolygon(QPolygonF([QPointF(-2.3, -118), QPointF(2.3, -118), QPointF(1.8, -112.5), QPointF(-1.8, -112.5)]))
        p.drawPolygon(QPolygonF([QPointF(-1.8, -112), QPointF(1.8, -112), QPointF(3, -102), QPointF(0, -97), QPointF(-3, -102)]))
    p.setBrush(rgb(A["coat_dark"]))                                       # lapels, and the popped collar of the trench coat
    p.drawPolygon(QPolygonF([QPointF(-6.5, -119), QPointF(-17, -118), QPointF(-14, -94), QPointF(-3.5, -100)]))
    p.drawPolygon(QPolygonF([QPointF(6.5, -119), QPointF(17, -118), QPointF(14, -94), QPointF(3.5, -100)]))
    if mulder:
        p.drawPolygon(QPolygonF([QPointF(-6, -126), QPointF(-18, -119), QPointF(-9, -112)]))
        p.drawPolygon(QPolygonF([QPointF(6, -126), QPointF(18, -119), QPointF(9, -112)]))
        p.setBrush(rgb("#4b505c"))                                        # belt, with a buckle
        p.drawRect(QRectF(-hem + 4, -86, 2 * hem - 8, 5))
        p.setBrush(rgb("#b9bfcc"))
        p.drawRect(QRectF(-3, -86.5, 6, 6))
        p.setBrush(rgb("#4b505c"))
        for bx in (-9, 9):
            p.drawEllipse(QPointF(bx, -102), 1.3, 1.3)
            p.drawEllipse(QPointF(bx, -94), 1.3, 1.3)
    else:
        p.setBrush(rgb("#555a68"))
        p.drawEllipse(QPointF(0, -84), 1.5, 1.5)
        p.drawEllipse(QPointF(0, -72), 1.5, 1.5)
    # the FBI name tag, pinned to the chest (the letters stay the right way round when the figure faces right)
    p.save()
    p.translate(-8.5, -101)
    if flip < 0:
        p.scale(-1, 1)
    p.setPen(QPen(rgb("#10192e"), 0.9))
    p.setBrush(rgb("#f7f9fc"))
    p.drawRoundedRect(QRectF(-11, -6, 22, 12), 1.8, 1.8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(rgb("#1d3f8f"))
    p.drawRect(QRectF(-10.4, -5.4, 20.8, 2.0))
    tagfont = QFont("sans")
    tagfont.setPixelSize(9)
    tagfont.setWeight(QFont.Weight.Black)
    p.setFont(tagfont)
    p.setPen(rgb("#10286b"))
    p.drawText(QRectF(-11, -3.6, 22, 9.6), Qt.AlignmentFlag.AlignCenter, "FBI")
    p.restore()
    # the head
    p.save()
    p.translate(0, -136 + dip * 5.5)
    p.rotate(-dip * 7)
    hair = rgb(A["hair"])
    if not mulder:                                                         # the ginger bob, behind the face
        p.setPen(ink)
        p.setBrush(hair)
        p.drawRoundedRect(QRectF(-17.5, -16.5, 35, 35), 14, 14)
    p.setPen(ink)
    p.setBrush(rgb(A["skin"]))
    p.drawEllipse(QPointF(0, 0), 14.2, 15.4)
    cap = QPainterPath()
    cap.addEllipse(QPointF(0, -0.8), 15.4, 16.6)
    fringe = QPolygonF([QPointF(-20, -22), QPointF(20, -22), QPointF(20, -5), QPointF(10, -9), QPointF(3, -5.5),
                        QPointF(-5, -9), QPointF(-12, -4.5), QPointF(-20, -8)]) if mulder else \
        QPolygonF([QPointF(-20, -22), QPointF(20, -22), QPointF(20, -7), QPointF(8, -9), QPointF(-2, -6.5), QPointF(-20, -2)])
    clip = QPainterPath()
    clip.addPolygon(fringe)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(hair)
    p.drawPath(cap.intersected(clip))
    p.drawRoundedRect(QRectF(-15.4, -9, 4.8, 14 if mulder else 24), 2, 2)       # hair at the sides
    p.drawRoundedRect(QRectF(10.6, -9, 4.8, 14 if mulder else 24), 2, 2)
    ex = look * 5.2                                                        # the face turns with `look`
    p.setBrush(rgb("#16191d"))
    for sgn in (-1, 1):
        p.drawEllipse(QPointF(ex + sgn * 4.6, -0.5), 1.7, 2.3)
    p.setPen(QPen(rgb("#2a1a10" if mulder else "#7a3410"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for sgn in (-1, 1):
        lift = brow * 2.8 if sgn == 1 else 0.0
        p.drawLine(QPointF(ex + sgn * 4.6 - 2.8, -5.6 - lift * 0.5), QPointF(ex + sgn * 4.6 + 2.8, -6.2 - lift))
    if abs(look) > 0.3:
        p.setPen(ink)
        p.setBrush(rgb(A["skin"]))
        p.drawPolygon(QPolygonF([QPointF(look * 12.6, 0.5), QPointF(look * (13.6 + 3.6 * abs(look)), 5.2), QPointF(look * 11.2, 6.4)]))
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgb("#d9a98a"))
        p.drawEllipse(QPointF(ex, 4.4), 1.6, 1.3)
    p.setPen(QPen(rgb("#7a3a30"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if mulder:
        p.drawLine(QPointF(ex - 3.2, 9.4), QPointF(ex + 3.2, 9.4))
    else:
        p.drawLine(QPointF(ex - 3.2, 9.8), QPointF(ex + 3.4, 8.6))
    p.restore()
    # the arms (drawn last so a hand can be in front of the face)
    for idx, (sx, bend) in enumerate(((-w + 1.5, 1), (w - 1.5, -1))):
        S = (sx, -115)
        E, T = two_link(S, hands[idx], 26.0, 32.0, bend)
        for width, col in ((12.0, "#14181c"), (9.6, A["coat"])):
            pen = QPen(rgb(col), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPolyline(QPolygonF([QPointF(*S), QPointF(*E), QPointF(*T)]))
        p.setPen(ink)
        p.setBrush(rgb(A["skin"]))
        r = 4.8 + (3.4 * palm if idx == 1 else 0.0)
        if idx == 0 and finger:                                            # the pointing finger
            fx, fy = finger
            p.setPen(QPen(rgb("#14181c"), 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(*T), QPointF(T[0] + fx * 9, T[1] + fy * 9))
            p.setPen(QPen(rgb(A["skin"]), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(*T), QPointF(T[0] + fx * 9, T[1] + fy * 9))
            p.setPen(ink)
        p.drawEllipse(QPointF(*T), r, r * (1.12 if idx == 1 and palm > 0 else 1.0))
    p.restore()


def draw_alien(p, a, rise, t):
    """A little grey alien, local origin = the middle of the saucer. Clipped so that it comes up out of the dome."""
    if rise <= 0.01:
        return
    p.save()
    p.setClipRect(QRectF(-3 * a, -4 * a, 6 * a, 4 * a - 0.12 * a))
    hy = -0.80 * a * rise
    ink = QPen(rgb("#2b3438"), max(1.0, 0.025 * a))
    skin = QLinearGradient(QPointF(0, hy - 0.35 * a), QPointF(0, hy + 0.3 * a))
    skin.setColorAt(0, rgb("#c3cdd1"))
    skin.setColorAt(1, rgb("#8e9aa0"))
    p.setPen(ink)
    p.setBrush(rgb("#97a3a9"))
    p.drawRoundedRect(QRectF(-0.04 * a, hy + 0.22 * a, 0.08 * a, 0.24 * a), 2, 2)                   # neck
    p.drawEllipse(QPointF(0, hy + 0.56 * a), 0.19 * a, 0.14 * a)                                    # shoulders
    p.setPen(QPen(rgb("#97a3a9"), 0.055 * a, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    wave = math.sin(t * 9.0) * 0.45                                                                  # the waving arm
    S = QPointF(0.15 * a, hy + 0.52 * a)
    E = QPointF(0.34 * a, hy + 0.36 * a)
    Hd = QPointF(E.x() + math.sin(wave) * 0.20 * a, E.y() - math.cos(wave) * 0.20 * a)
    p.drawPolyline(QPolygonF([S, E, Hd]))
    p.drawLine(QPointF(-0.15 * a, hy + 0.52 * a), QPointF(-0.22 * a, hy + 0.74 * a))
    p.setPen(QPen(rgb("#2b3438"), max(1.0, 0.02 * a), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for i in (-1, 0, 1):                                                                              # three fingers
        ang = wave + i * 0.45
        p.drawLine(Hd, QPointF(Hd.x() + math.sin(ang) * 0.075 * a, Hd.y() - math.cos(ang) * 0.075 * a))
    p.setPen(ink)
    p.setBrush(skin)
    head = QPainterPath()
    head.addEllipse(QPointF(0, hy - 0.04 * a), 0.25 * a, 0.33 * a)
    head.addEllipse(QPointF(0, hy + 0.17 * a), 0.15 * a, 0.14 * a)
    p.drawPath(head.simplified())
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(rgb("#070a0c"))
    for sgn in (-1, 1):                                                                               # big black almond eyes
        p.save()
        p.translate(sgn * 0.115 * a, hy + 0.02 * a)
        p.rotate(sgn * -24)
        p.drawEllipse(QPointF(0, 0), 0.105 * a, 0.052 * a)
        p.restore()
    p.setBrush(rgb("#ffffff", 190))
    for sgn in (-1, 1):
        p.drawEllipse(QPointF(sgn * 0.14 * a, hy - 0.005 * a), 0.014 * a, 0.01 * a)
    p.setBrush(rgb("#3b464b"))
    p.drawEllipse(QPointF(-0.02 * a, hy + 0.13 * a), 0.008 * a, 0.012 * a)
    p.drawEllipse(QPointF(0.02 * a, hy + 0.13 * a), 0.008 * a, 0.012 * a)
    p.setPen(QPen(rgb("#3b464b"), max(0.8, 0.014 * a), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-0.035 * a, hy + 0.21 * a), QPointF(0.035 * a, hy + 0.21 * a))
    p.restore()


class UfoShow(QWidget):
    """Zoom all the way out and click in space: a flying saucer drops by (from the left) and stops over the middle of the globe.
    Two FBI agents walk in from the right, a grey alien waves hello, the agent points at the saucer, the other looks the other
    way, the saucer takes a photo, beams up a cow, takes a photo again and flies off. Drawn over the globe by plain QPainter
    code, for both globes. paint_at(p, t) draws the picture at time t (so it can be tested without a clock)."""
    T_IN = 1.9                                    # the saucer has arrived and hovers
    T_WALK0, T_WALK1 = 2.2, 4.5                   # the agents walk in
    T_ALIEN0, T_ALIEN1 = 4.9, 6.9                 # the alien comes up, waves ("Hi!!!") and goes back in
    T_POINT0, T_POINT1 = 7.2, 10.2                # Mulder points at the saucer and speaks
    T_LOOK0, T_LOOK1 = 10.5, 16.3                 # Scully looks away to the right, and back
    T_FLASH, T_BEAM0, T_COW0, T_COW1, T_BEAM1, T_FLASH2, T_OUT = 11.3, 11.8, 12.2, 14.5, 15.0, 15.4, 15.9
    T_GONE = T_OUT + 1.25                         # the saucer has left the picture
    T_SPEAK0, T_SPEAK1 = 16.5, 20.0               # Scully speaks
    T_FACE0, T_FACE1 = 19.9, 21.9                 # Mulder's facepalm
    T_TURN0, T_LEAVE0, LEAVE_DUR, LEAVE_LAG = 22.2, 22.5, 2.0, 0.2
    DURATION = T_LEAVE0 + LEAVE_LAG + LEAVE_DUR + 0.1
    MULDER_LINES = ("Look Scully!", "A U.F.O.! Proof that", "aliens exist!")
    SCULLY_LINES = ("Where, Mulder?", "All I heard was", "a cow photo shoot", "in the field!")

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.t, self.running, self.dir = 0.0, False, 1
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.last = perf_counter()
        self.hide()

    def start(self):
        if self.running:
            return
        self.dir = 1                                          # the saucer comes from the left, the agents from the right
        self.t, self.running = 0.0, True
        self.setGeometry(self.view.rect())
        self.show()
        self.raise_()
        self.last = perf_counter()
        self.timer.start(16)
        if hasattr(self.view, "hint"):
            self.view.hint.check()

    def tick(self):
        now = perf_counter()
        self.t += min(0.05, now - self.last)
        self.last = now
        if self.t >= self.DURATION or not self.view.isVisible():       # over, or the globe was hidden: the show ends
            self.running = False
            self.timer.stop()
            self.hide()
            if hasattr(self.view, "hint"):
                self.view.hint.check()
            return
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_at(p, self.t)
        p.end()

    # -- the show ------------------------------------------------------------------------------------------------------------
    def paint_at(self, p, t):
        cx, cy, R = self.view.geom()
        w = self.width()
        a = 0.30 * R                                          # half the width of the saucer
        d = self.dir
        hover = QPointF(cx, cy - 0.36 * R)
        start = QPointF(cx - d * (w / 2 + 2 * a), cy - 0.95 * R)
        end = QPointF(cx + d * (w / 2 + 3 * a), cy - 1.25 * R)
        scale, tilt = 1.0, 0.0
        if t < self.T_IN:                                     # flying in
            k = clamp01(t / self.T_IN)
            e = 1 - (1 - k) ** 3
            pos = QPointF(start.x() + (hover.x() - start.x()) * e,
                          start.y() + (hover.y() - start.y()) * e + math.sin(t * 5.0) * 0.03 * R * (1 - k))
            tilt = d * 0.22 * (1 - e)
        elif t < self.T_OUT:                                  # hovering
            pos = QPointF(hover.x() + math.sin(t * 2.0) * 0.006 * R, hover.y() + math.sin(t * 3.1) * 0.012 * R)
            tilt = math.sin(t * 2.3) * 0.035
        else:                                                 # off it goes, faster and faster
            k = clamp01((t - self.T_OUT) / (self.T_GONE - self.T_OUT))
            e = k * k * k
            pos = QPointF(hover.x() + (end.x() - hover.x()) * e, hover.y() + (end.y() - hover.y()) * e)
            tilt = d * 0.32 * min(1.0, k * 3)
            scale = 1.0 - 0.45 * e
        beam = clamp01((t - self.T_BEAM0) / 0.35) * clamp01((self.T_BEAM1 - t) / 0.4)
        ground = QPointF(cx, cy + 0.24 * R)                   # where the cow stands
        q = ease((t - self.T_COW0) / (self.T_COW1 - self.T_COW0))
        if beam > 0:
            self.draw_beam(p, pos, a * scale, ground, beam, t)
        if t > 1.1 and t < self.T_COW1 - 0.02:
            alpha = clamp01((t - 1.1) / 0.4)
            top = QPointF(pos.x(), pos.y() + 0.12 * a)
            cow = QPointF(ground.x() + (top.x() - ground.x()) * q, ground.y() + (top.y() - ground.y()) * q)
            s = R / 380.0 * (1 - 0.78 * q)
            self.draw_cow(p, cow, s, math.sin(t * 2.6) * 0.30 * q + 0.2 * q, math.sin(t * 13) * q, alpha)
            if self.T_COW0 + 0.15 < t < self.T_COW0 + 1.6:
                self.draw_moo(p, QPointF(cow.x() + 0.11 * R, cow.y() - 0.10 * R), R, clamp01((t - self.T_COW0 - 0.15) / 0.2)
                              * clamp01((self.T_COW0 + 1.6 - t) / 0.3))
        bubbles = self.draw_agents(p, t, cx, cy, R, w, pos, a)
        rise = smooth((t - self.T_ALIEN0) / 0.45) * (1 - smooth((t - self.T_ALIEN1 + 0.45) / 0.45))
        if t < self.T_GONE:
            self.draw_ufo(p, pos, a * scale, tilt, t, rise)
        # the photos: a little warning light, then the flash
        lens = QPointF(pos.x(), pos.y() + 0.30 * a * scale)
        for tf in (self.T_FLASH, self.T_FLASH2):
            self.draw_flash(p, t, tf, lens, cx, cy, R, a * scale)
        # sparkles when the cow arrives
        if self.T_COW1 <= t < self.T_COW1 + 0.6:
            f = (t - self.T_COW1) / 0.6
            top = QPointF(pos.x(), pos.y() + 0.12 * a)
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(8):
                ang = i * math.pi / 4 + 0.3
                r = (0.05 + 0.22 * f) * R
                p.setBrush(rgb("#fff6a8" if i % 2 else "#a8fff0", int(255 * (1 - f))))
                p.drawEllipse(QPointF(top.x() + math.cos(ang) * r, top.y() + math.sin(ang) * r * 0.6), 3.2 * (1 - f) + 1, 3.2 * (1 - f) + 1)
        if rise > 0.5:                                        # the alien says hello
            hy = -0.80 * a * scale * rise
            bubbles.append((QPointF(pos.x(), pos.y() + hy - 0.40 * a * scale), ("Hi!!!",), window(t, self.T_ALIEN0 + 0.5, self.T_ALIEN1 - 0.5), None))
        for anchor, lines, alpha, min_left in bubbles:
            self.draw_bubble(p, anchor, lines, R, alpha, min_left)

    def draw_flash(self, p, t, tf, lens, cx, cy, R, a):
        if tf - 0.4 < t < tf:
            f = (t - (tf - 0.4)) / 0.4
            g = QRadialGradient(lens, 0.16 * a)
            g.setColorAt(0, rgb("#ffffff", int(255 * f)))
            g.setColorAt(1, rgb("#fff3a0", 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(lens, 0.16 * a, 0.16 * a)
        if tf <= t < tf + 0.45:
            f = 1 - (t - tf) / 0.45
            g = QRadialGradient(cx, cy, R * 1.5)
            g.setColorAt(0, rgb("#ffffff", int(235 * f)))
            g.setColorAt(0.6, rgb("#fff6c8", int(120 * f)))
            g.setColorAt(1, rgb("#fff6c8", 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), R * 1.5, R * 1.5)
            p.setPen(QPen(rgb("#ffffff", int(255 * f)), 3.0))
            for dx, dy in ((1, 0), (0, 1), (0.7, 0.7), (0.7, -0.7)):
                r = a * 0.55 * (0.4 + f)
                p.drawLine(QPointF(lens.x() - dx * r, lens.y() - dy * r), QPointF(lens.x() + dx * r, lens.y() + dy * r))

    # -- the agents ----------------------------------------------------------------------------------------------------------
    def agent_x(self, t, target, start, end, delay):
        if t < self.T_LEAVE0 + delay:                          # walking in: slowing down to a stop
            k = clamp01((t - self.T_WALK0) / (self.T_WALK1 - self.T_WALK0))
            return start + (target - start) * (1 - (1 - k) ** 2)
        k = clamp01((t - self.T_LEAVE0 - delay) / self.LEAVE_DUR)       # walking out: speeding up
        return target + (end - target) * k * k

    def draw_agents(self, p, t, cx, cy, R, w, ufo_pos, a):
        """Draws Mulder and Scully; returns the speech bubbles (anchor, lines, alpha, min_left) to draw on top."""
        if t < self.T_WALK0 or t > self.T_LEAVE0 + self.LEAVE_LAG + self.LEAVE_DUR:
            return []
        s = R / 380.0 * 1.5
        feet = cy + 0.24 * R + 49 * R / 380.0                  # the cow's feet: same level
        stride = 0.17 * R
        off = w + 0.45 * R
        out = []
        who_list = (("mulder", cx + 0.64 * R, 0.0, 0.0), ("scully", cx + 0.94 * R, 0.30 * R, 0.0))
        for who, target, extra, _ in who_list:
            delay = self.LEAVE_LAG if who == "mulder" else 0.0
            x = self.agent_x(t, target, off + extra, w + 0.45 * R, delay)
            x2, x1 = self.agent_x(t + 0.03, target, off + extra, w + 0.45 * R, delay), self.agent_x(t - 0.03, target, off + extra, w + 0.45 * R, delay)
            speed = abs(x2 - x1) / 0.06
            amp = clamp01(speed / (0.35 * R))
            ref = off + extra if t < self.T_LEAVE0 + delay else target
            phase = math.pi * abs(x - ref) / stride + (0.0 if who == "mulder" else 0.9)
            if t < self.T_TURN0:
                flip = 1.0
            else:
                flip = math.cos(math.pi * clamp01((t - self.T_TURN0) / 0.25))
            look, dip, brow, palm, finger = -1.0, 0.0, 0.0, 0.0, None
            hands = [AGENTS[who]["hands"][0], AGENTS[who]["hands"][1]]
            sway = math.sin(phase) * amp * 5.0
            hands[0] = (hands[0][0], hands[0][1] + sway)
            hands[1] = (hands[1][0], hands[1][1] - sway)
            if who == "mulder":
                pa = smooth((t - self.T_POINT0) / 0.35) * (1 - smooth((t - self.T_POINT1) / 0.35))
                if pa > 0:                                     # points at the saucer
                    sx0 = AGENTS["mulder"]["width"] - 1.5
                    sh = (x - sx0 * s, feet - 115 * s)
                    dx, dy = ufo_pos.x() - sh[0], ufo_pos.y() - sh[1]
                    n = math.hypot(dx, dy) or 1.0
                    tgt = (-sx0 + dx / n * 62, -115 + dy / n * 62)      # further than the arm reaches: it ends up straight
                    hands[0] = lerp2(hands[0], tgt, pa)
                    if pa > 0.6:
                        finger = (dx / n, dy / n)
                fp = smooth((t - self.T_FACE0) / 0.4) * (1 - smooth((t - self.T_FACE1) / 0.4))
                if fp > 0:                                     # facepalm
                    dip, palm = fp, fp
                    hands[1] = lerp2(hands[1], (-1.0, -134 + fp * 5.5), fp)
                out.append((QPointF(x, feet - 156 * s), self.MULDER_LINES, window(t, self.T_POINT0 + 0.2, self.T_POINT1), cx + a * 1.05 + 8))
            else:
                look = -1 + 2 * smooth((t - self.T_LOOK0) / 0.35) * (1 - smooth((t - self.T_LOOK1) / 0.35)) \
                    if self.T_LOOK0 <= t else -1.0
                if self.T_SPEAK0 - 0.3 < t < self.T_SPEAK1 + 0.3:
                    brow = smooth((t - self.T_SPEAK0 + 0.3) / 0.3) * (1 - smooth((t - self.T_SPEAK1) / 0.3))
                out.append((QPointF(x, feet - 156 * s), self.SCULLY_LINES, window(t, self.T_SPEAK0, self.T_SPEAK1), cx + a * 1.05 + 8))
            draw_agent(p, who, x, feet, s, flip, phase, amp, look, hands, dip, brow, palm, finger)
        return out

    def draw_bubble(self, p, anchor, lines, R, alpha, min_left=None):
        """A speech bubble above `anchor`, with a tail pointing at it."""
        if alpha <= 0:
            return
        f = QFont("sans")
        f.setPixelSize(max(12, int(R * 0.072)))
        fm = QFontMetricsF(f)
        pad = 7.0
        bw = max(fm.horizontalAdvance(s) for s in lines) + 2 * pad
        bh = fm.height() * len(lines) + 2 * pad - 3
        left = anchor.x() - 0.25 * bw
        if min_left is not None:
            left = max(left, min_left)
        left = max(6.0, min(self.width() - bw - 6.0, left))
        bottom = anchor.y() - max(10.0, 0.06 * R)
        rect = QRectF(left, max(6.0, bottom - bh), bw, bh)
        rect.moveBottom(max(rect.bottom(), 6.0 + bh)) if rect.bottom() < 6.0 + bh else None
        bx = max(rect.left() + 10, min(rect.right() - 26, anchor.x() - 6))
        p.save()
        p.setOpacity(alpha)
        p.setFont(f)
        p.setPen(QPen(rgb("#222a30"), 1.4))
        p.setBrush(rgb("#ffffff"))
        p.drawPolygon(QPolygonF([QPointF(bx, rect.bottom() - 1), QPointF(bx + 14, rect.bottom() - 1), QPointF(anchor.x(), anchor.y())]))
        p.drawRoundedRect(rect, 8, 8)
        p.setPen(QPen(rgb("#ffffff"), 2.4))
        p.drawLine(QPointF(bx + 1.5, rect.bottom()), QPointF(bx + 12.5, rect.bottom()))
        p.setPen(rgb("#222a30"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "\n".join(lines))
        p.restore()

    def draw_beam(self, p, ufo, a, ground, alpha, t):
        top = QPointF(ufo.x(), ufo.y() + 0.22 * a)
        bottom_y = ground.y() + 0.10 * a
        g = QLinearGradient(top, QPointF(top.x(), bottom_y))
        g.setColorAt(0, rgb("#d6fff4", int(170 * alpha)))
        g.setColorAt(1, rgb("#8ff7de", int(45 * alpha)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawPolygon(QPolygonF([QPointF(top.x() - 0.2 * a, top.y()), QPointF(top.x() + 0.2 * a, top.y()),
                                 QPointF(top.x() + 0.62 * a, bottom_y), QPointF(top.x() - 0.62 * a, bottom_y)]))
        for k in range(4):                                    # light rings travelling up the beam
            f = 1 - ((t * 0.8 + k / 4) % 1.0)
            y = top.y() + (bottom_y - top.y()) * f
            half = (0.2 + 0.42 * f) * a
            p.setBrush(rgb("#ffffff", int(70 * alpha * (0.4 + 0.6 * f))))
            p.drawEllipse(QPointF(top.x(), y), half, half * 0.16)
        spot = QRadialGradient(QPointF(top.x(), bottom_y), 0.7 * a)
        spot.setColorAt(0, rgb("#d6fff4", int(150 * alpha)))
        spot.setColorAt(1, rgb("#8ff7de", 0))
        p.setBrush(spot)
        p.drawEllipse(QPointF(top.x(), bottom_y), 0.7 * a, 0.16 * a)

    def draw_ufo(self, p, pos, a, tilt, t, alien=0.0):
        p.save()
        p.translate(pos)
        p.rotate(math.degrees(tilt))
        glow = QRadialGradient(QPointF(0, 0), 1.5 * a)
        glow.setColorAt(0, rgb("#7fe9ff", 60))
        glow.setColorAt(1, rgb("#7fe9ff", 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(0, 0), 1.5 * a, 1.0 * a)
        draw_alien(p, a, alien, t)                            # inside the dome (the glass is drawn over it)
        # the dome
        dome = QPainterPath()
        dome.addEllipse(QPointF(0, -0.12 * a), 0.40 * a, 0.40 * a)
        clip = QPainterPath()
        clip.addRect(QRectF(-a, -a, 2 * a, a * 0.86))
        dome = dome.intersected(clip)
        g = QLinearGradient(QPointF(0, -0.5 * a), QPointF(0, 0))
        g.setColorAt(0, rgb("#d9fbff", 210 if alien < 0.05 else 120))
        g.setColorAt(1, rgb("#52c9e6", 190 if alien < 0.05 else 110))
        p.setBrush(g)
        p.setPen(QPen(rgb("#e9fdff", 200), 1.1))
        p.drawPath(dome)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgb("#ffffff", 120))
        p.drawEllipse(QPointF(-0.17 * a, -0.30 * a), 0.07 * a, 0.035 * a)
        # the saucer itself: a lower hull and a flatter upper hull
        hull = QLinearGradient(QPointF(0, -0.2 * a), QPointF(0, 0.3 * a))
        hull.setColorAt(0, rgb("#e3ecf3"))
        hull.setColorAt(0.5, rgb("#93a8b8"))
        hull.setColorAt(1, rgb("#3d5262"))
        p.setBrush(hull)
        p.setPen(QPen(rgb("#1c2c38", 200), 1.1))
        p.drawEllipse(QPointF(0, 0), a, 0.26 * a)
        p.setBrush(rgb("#b9cad7"))
        p.setPen(QPen(rgb("#1c2c38", 120), 0.9))
        p.drawEllipse(QPointF(0, -0.045 * a), 0.62 * a, 0.13 * a)
        # blinking lights around the rim
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(7):
            ang = math.radians(25 + i * 21.7)
            on = 0.5 + 0.5 * math.sin(t * 11 + i * 1.3)
            col = ("#ffb02e", "#ff5fd2", "#35d8f0", "#35e08a")[i % 4]
            x, y = math.cos(ang) * 0.80 * a, 0.075 * a + math.sin(ang) * 0.10 * a
            halo = QRadialGradient(QPointF(x, y), 0.09 * a)
            halo.setColorAt(0, rgb(col, int(150 * on)))
            halo.setColorAt(1, rgb(col, 0))
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), 0.09 * a, 0.09 * a)
            p.setBrush(rgb(col, int(110 + 145 * on)))
            p.drawEllipse(QPointF(x, y), 0.035 * a, 0.035 * a)
        p.restore()

    def draw_cow(self, p, pos, s, tilt, legs, alpha):
        """A cartoon cow, about 100 units long; s is pixels per unit; legs swings its legs (-1 .. 1)."""
        p.save()
        p.translate(pos)
        p.rotate(math.degrees(tilt))
        p.scale(s, s)
        p.setOpacity(alpha)
        ink = QPen(rgb("#222a30"), 1.6)
        white, black, pink = rgb("#fbfbf7"), rgb("#23282c"), rgb("#f6a5b5")
        p.setPen(ink)
        p.setBrush(Qt.BrushStyle.NoBrush)
        tail = QPainterPath(QPointF(-48, -12))
        tail.cubicTo(-64, -10, -62, 8, -66, 16)
        p.drawPath(tail)
        p.setBrush(black)
        p.drawEllipse(QPointF(-66, 19), 3.5, 6)
        for x, ph in ((-34, 0.0), (-18, 1.0), (18, 0.0), (34, 1.0)):       # legs, swinging from the hip
            p.save()
            p.translate(x, 20)
            p.rotate(math.degrees(legs * 0.55 * (1 if ph else -1)))
            p.setBrush(white)
            p.drawRoundedRect(QRectF(-4.5, 0, 9, 29), 3, 3)
            p.setBrush(black)
            p.drawRect(QRectF(-4.5, 23, 9, 6))
            p.restore()
        p.setBrush(white)
        p.drawRoundedRect(QRectF(-50, -28, 100, 52), 18, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(black)
        p.drawEllipse(QRectF(-34, -22, 26, 20))
        p.drawEllipse(QRectF(4, -8, 30, 24))
        p.drawEllipse(QRectF(16, -26, 18, 12))
        p.setBrush(pink)
        p.drawEllipse(QRectF(-6, 18, 17, 12))
        p.setPen(ink)
        p.setBrush(white)
        p.drawRoundedRect(QRectF(42, -42, 34, 32), 11, 11)             # head
        p.setBrush(rgb("#f4efe0"))
        p.drawPolygon(QPolygonF([QPointF(48, -42), QPointF(45, -54), QPointF(54, -43)]))      # horns
        p.drawPolygon(QPolygonF([QPointF(66, -42), QPointF(69, -54), QPointF(60, -43)]))
        p.setBrush(black)
        p.drawEllipse(QRectF(39, -40, 12, 8))                           # ear
        p.setBrush(pink)
        p.drawRoundedRect(QRectF(60, -24, 18, 14), 6, 6)                # snout
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(black)
        p.drawEllipse(QPointF(66, -17), 1.6, 2.2)
        p.drawEllipse(QPointF(72, -17), 1.6, 2.2)
        p.drawEllipse(QPointF(57, -33), 2.6, 3.0)                       # eye (surprised)
        p.setBrush(rgb("#ffffff"))
        p.drawEllipse(QPointF(56.2, -34), 0.9, 0.9)
        p.restore()

    def draw_moo(self, p, pos, R, alpha):
        if alpha <= 0:
            return
        f = QFont("sans")
        f.setPixelSize(max(11, int(R * 0.075)))
        f.setBold(True)
        p.save()
        p.setOpacity(alpha)
        p.setFont(f)
        fm = QFontMetricsF(f)
        w, h = fm.horizontalAdvance("Moo!") + 14, fm.height() + 6
        rect = QRectF(pos.x(), pos.y() - h, w, h)
        p.setPen(QPen(rgb("#222a30"), 1.4))
        p.setBrush(rgb("#ffffff"))
        p.drawRoundedRect(rect, 8, 8)
        p.drawPolygon(QPolygonF([QPointF(rect.left() + 8, rect.bottom() - 1), QPointF(rect.left() + 22, rect.bottom() - 1),
                                 QPointF(rect.left() - 4, rect.bottom() + 9)]))
        p.setPen(rgb("#222a30"))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Moo!")
        p.restore()


def attach(view):
    """Plugs the Easter egg into a globe (`GlobeView` or `Globe3D`). Safe to call twice."""
    if view.ufo is None:
        view.ufo = UfoShow(view)
    if view.hint is None:
        view.hint = TrekHint(view)
    raise_layers = getattr(view, "raise_layers", None)
    if raise_layers:
        raise_layers()                               # the 3D globe: the layers must fly over the Qt Quick picture
