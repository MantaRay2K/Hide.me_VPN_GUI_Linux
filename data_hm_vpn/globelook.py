"""Colors, marker shapes and the 3D math of the globe (used by the software globe and later by the 3D globe)."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform

D2R = math.pi / 180
GLIDE_BOOST = math.sqrt(2.0)       # the glide goes twice as far at every slider position (faster start AND slower slowing down)


# ---- colors, taken from the splash screen globe -------------------------------------------------------------------
def rgb(text, alpha=255):
    c = QColor(text)
    c.setAlpha(alpha)
    return c


# The globe has two looks. Space (background, stars, halo) is always the dark one.
DARK = dict(space0="#04283f", space1="#000c1b", ocean_hi="#0b4a73", ocean="#052847", ocean_lo="#021d2e",
            rim="#35d8f0", land="#1f6a86", land_hideme="#7cb6cc", land_exit="#c9f6ff", home="#ef7aee",
            text="#cfeef7")
LIGHT = dict(ocean_hi="#e6f1f8", ocean="#c4d9e8", ocean_lo="#9dbad1", rim="#4aa3d8", land="#7f9fb4",
             land_hideme="#1f6f95", land_exit="#08486b", home="#c0399f", text="#15384a")
SPACE = DARK
LIGHT_GLOBE = {**DARK, **LIGHT}
AMBER, GREEN = "#ffb02e", "#35e08a"


def make_palette():
    """112 colors: 6 shades of 16 hues, plus a row of 16 grays."""
    cols = []
    for lightness in (0.26, 0.38, 0.50, 0.62, 0.74, 0.86):
        for k in range(16):
            cols.append(QColor.fromHslF(k / 16, 0.85, lightness).name())
    for k in range(16):
        g = round(255 * k / 15)
        cols.append(QColor(g, g, g).name())
    return cols


# classic color duets for the arc: name -> (start, end)
ARC_PRESETS = {
    "Splash neon": ("#35d8f0", "#ff5fd2"),
    "Sunset": ("#ff9a3c", "#e0245e"),
    "Ocean": ("#00c6ff", "#0072ff"),
    "Fire": ("#f9d423", "#ff4e50"),
    "Aurora": ("#00f260", "#0575e6"),
    "Candy": ("#ff9a9e", "#a18cd1"),
    "Royal": ("#f7c948", "#7b2ff7"),
    "Matrix": ("#00ff6a", "#d8ffe8"),
    "Ice": ("#ffffff", "#34c7ff"),
    "Traffic light": ("#ffb02e", "#35e08a"),
    "Custom": None,
}


# ---- the shapes for the home and exit markers --------------------------------------------------------------------------
ICONS = ["Dot", "Ring", "Target", "Triangle", "Triangle down", "Box", "Diamond", "Hexagon", "X", "Plus", "Star",
         "Location pin", "Push pin", "Flag"]


def icon_shape(kind):
    """-> (path in a box from -1 to 1 with y pointing down, (anchor_x, anchor_y), stroke_only).
    The anchor is the spot of the icon that sits exactly on the place (the tip of a pin, the foot of a flag)."""
    path, anchor, stroke = QPainterPath(), (0.0, 0.0), False
    path.setFillRule(Qt.FillRule.OddEvenFill)
    if kind == "Dot":
        path.addEllipse(QPointF(0, 0), 0.8, 0.8)
    elif kind == "Ring":
        path.addEllipse(QPointF(0, 0), 0.72, 0.72)
        stroke = True
    elif kind == "Target":
        path.addEllipse(QPointF(0, 0), 0.92, 0.92)
        path.addEllipse(QPointF(0, 0), 0.62, 0.62)
        path.addEllipse(QPointF(0, 0), 0.3, 0.3)
    elif kind == "Triangle":
        path.addPolygon(QPolygonF([QPointF(0, -0.95), QPointF(0.88, 0.7), QPointF(-0.88, 0.7)]))
    elif kind == "Triangle down":
        path.addPolygon(QPolygonF([QPointF(0, 0.95), QPointF(0.88, -0.7), QPointF(-0.88, -0.7)]))
    elif kind == "Box":
        path.addRect(QRectF(-0.75, -0.75, 1.5, 1.5))
    elif kind == "Diamond":
        path.addPolygon(QPolygonF([QPointF(0, -1), QPointF(0.8, 0), QPointF(0, 1), QPointF(-0.8, 0)]))
    elif kind == "Hexagon":
        path.addPolygon(QPolygonF([QPointF(0.92 * math.cos(math.radians(60 * i)), 0.92 * math.sin(math.radians(60 * i))) for i in range(6)]))
    elif kind in ("Plus", "X"):
        w, h = 0.3, 0.95
        pts = [(-w, -h), (w, -h), (w, -w), (h, -w), (h, w), (w, w), (w, h), (-w, h), (-w, w), (-h, w), (-h, -w), (-w, -w)]
        path.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))
        if kind == "X":
            path = QTransform().rotate(45).map(path)
    elif kind == "Star":
        path.addPolygon(QPolygonF([QPointF((1.0 if i % 2 == 0 else 0.42) * math.sin(math.radians(36 * i)),
                                           -(1.0 if i % 2 == 0 else 0.42) * math.cos(math.radians(36 * i))) for i in range(10)]))
    elif kind == "Location pin":
        path.moveTo(0, 1.0)
        path.cubicTo(-0.30, 0.55, -0.68, 0.12, -0.68, -0.35)
        path.arcTo(QRectF(-0.68, -1.03, 1.36, 1.36), 180, -180)
        path.cubicTo(0.68, 0.12, 0.30, 0.55, 0, 1.0)
        path.closeSubpath()
        path.addEllipse(QPointF(0, -0.35), 0.27, 0.27)
        anchor = (0.0, 1.0)
    elif kind == "Push pin":
        path.addEllipse(QPointF(0, -0.55), 0.45, 0.45)
        path.addRoundedRect(QRectF(-0.34, -0.14, 0.68, 0.24), 0.08, 0.08)
        path.addPolygon(QPolygonF([QPointF(-0.07, 0.08), QPointF(0.07, 0.08), QPointF(0, 1.0)]))
        path.setFillRule(Qt.FillRule.WindingFill)
        anchor = (0.0, 1.0)
    elif kind == "Flag":
        path.addRect(QRectF(-0.62, -1.0, 0.15, 2.0))
        path.addPolygon(QPolygonF([QPointF(-0.47, -1.0), QPointF(0.95, -0.55), QPointF(-0.47, -0.1)]))
        path.setFillRule(Qt.FillRule.WindingFill)
        anchor = (-0.55, 1.0)
    return path, anchor, stroke


def draw_icon(p, kind, x, y, half, color, outline="#ffffff"):
    """Draws the icon so that its anchor is at (x, y); `half` is half the size in pixels."""
    path, (ax, ay), stroke = icon_shape(kind)
    p.save()
    p.translate(x - ax * half, y - ay * half)
    p.scale(half, half)
    if kind == "Dot":                                    # a white rim and the color inside: as wide as the other icons
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgb(outline))
        p.drawEllipse(QPointF(0, 0), 0.74, 0.74)
        p.setBrush(rgb(color))
        p.drawEllipse(QPointF(0, 0), 0.54, 0.54)
        p.restore()
        return
    if stroke:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rgb(outline, 200), 0.50 + 2.4 / half))
        p.drawPath(path)
        p.setPen(QPen(rgb(color), 0.50))
    else:
        p.setBrush(rgb(color))
        p.setPen(QPen(rgb(outline, 235), 1.4 / half))
    p.drawPath(path)
    p.restore()


def icon_image(kind, color, px=128):
    """-> (QImage, (anchor_x, anchor_y) as fractions of the image): the icon as a picture, for the 3D version and for menus."""
    img = QImage(px, px, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    half = px * 0.40
    _, (ax, ay), _ = icon_shape(kind)
    draw_icon(p, kind, px / 2 + ax * half, px / 2 + ay * half, half, color)      # the middle of the icon in the middle of the picture
    p.end()
    return img, (0.5 + ax * 0.40, 0.5 + ay * 0.40)


# ---- the math (no Qt) --------------------------------------------------------------------------------------------------
def unit(lat, lon):
    la, lo = lat * D2R, lon * D2R
    c = math.cos(la)
    return (c * math.sin(lo), math.sin(la), c * math.cos(lo))


def view_matrix(lat0, lon0):
    """Rows X, Y, Z: turns a world point into screen space with (lat0, lon0) in the middle, facing us."""
    la, lo = lat0 * D2R, lon0 * D2R
    sa, ca, sl, cl = math.sin(la), math.cos(la), math.sin(lo), math.cos(lo)
    return ((cl, 0.0, -sl), (-sa * sl, ca, -sa * cl), (ca * sl, sa, ca * cl))


def to_latlon(v):
    x, y, z = v
    return math.asin(max(-1.0, min(1.0, y))) / D2R, math.atan2(x, z) / D2R


def angle_between(a, b):
    return math.acos(max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])))


def slerp(a, b, t):
    om = angle_between(a, b)
    if om < 1e-6:
        return a
    s = math.sin(om)
    k1, k2 = math.sin((1 - t) * om) / s, math.sin(t * om) / s
    return (k1 * a[0] + k2 * b[0], k1 * a[1] + k2 * b[1], k1 * a[2] + k2 * b[2])


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mix(c1, c2, t):
    a, b = QColor(c1), QColor(c2)
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


def lerp_lon(a, b, t):
    d = (b - a + 180) % 360 - 180        # the short way round
    return a + d * t
