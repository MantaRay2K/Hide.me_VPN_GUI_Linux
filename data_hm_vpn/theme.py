"""Looks: Light/Dark palettes, the small painted icons and the marks in the country list."""
import math
import re
import shutil
import subprocess

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap, QPolygonF

from data_hm_vpn.config import ICON_FILE
from data_hm_vpn.launcher import clean_env
from data_hm_vpn.mark_shapes import SHAPES


def lock_pixmap(closed, color, size=20, dpr=2):
    """A padlock: closed (secured) or open (not secured), drawn in `color`."""
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    shackle = QPainterPath()
    if closed:
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 6.2)
        shackle.arcTo(QRectF(6.8, 3.0, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 9.5)
    else:  # lifted, with the right leg free
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 4.0)
        shackle.arcTo(QRectF(6.8, 0.8, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 5.6)
    pen = QPen(color, 2.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shackle)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(4.0, 9.0, 12.0, 9.0), 2.2, 2.2)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)  # punch the keyhole
    p.drawEllipse(QPointF(10, 12.5), 1.5, 1.5)
    p.drawRect(QRectF(9.4, 12.8, 1.2, 2.8))
    p.end()
    return pm


def dot_pixmap(filled, color, size=20, dpr=2):
    """Start-at-boot marker: a solid dot (enabled) or a ring (disabled), sized like the lock."""
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen if filled else QPen(color, 2.0))
    p.setBrush(color if filled else Qt.BrushStyle.NoBrush)
    radius = 5.5 if filled else 4.5
    p.drawEllipse(QPointF(size / 2, size / 2), radius, radius)
    p.end()
    return pm


# --------------------------------------------------------------------------
# Appearance: Light / Dark / System
# --------------------------------------------------------------------------
# Ask the desktop (xdg-desktop-portal) whether it prefers a dark or light look.
# 1 = dark, 2 = light, 0 = no preference.
PORTAL_QUERIES = [
    ["busctl", "--user", "--timeout=2", "call", "org.freedesktop.portal.Desktop",
     "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", method,
     "ss", "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
] + [
    ["gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.portal.Desktop",
     "--object-path", "/org/freedesktop/portal/desktop",
     "--method", f"org.freedesktop.portal.Settings.{method}",
     "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
]


def portal_scheme():
    for cmd in PORTAL_QUERIES:
        if not shutil.which(cmd[0]):
            continue
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=3,
                                 env=clean_env()).stdout
        except Exception:
            continue
        m = re.search(r"(?:\bu|uint32)\s+(\d)\b", out)
        if m:
            return {"1": "dark", "2": "light"}.get(m.group(1))
    return None


def system_scheme():
    """'dark', 'light' or None (unknown): Qt's own idea first, then the portal."""
    try:
        cs = QGuiApplication.styleHints().colorScheme()
        if cs == Qt.ColorScheme.Dark:
            return "dark"
        if cs == Qt.ColorScheme.Light:
            return "light"
    except AttributeError:  # older Qt
        pass
    return portal_scheme()


def _make_palette(colors, disabled_text):
    pal, role = QPalette(), QPalette.ColorRole
    for name, value in colors.items():
        pal.setColor(getattr(role, name), QColor(value))
    for name in ("WindowText", "Text", "ButtonText"):
        pal.setColor(QPalette.ColorGroup.Disabled, getattr(role, name), QColor(disabled_text))
    return pal


def light_palette():
    return _make_palette({
        "Window": "#efefef", "WindowText": "#1f1f1f", "Base": "#ffffff", "AlternateBase": "#f6f6f6",
        "Text": "#1f1f1f", "Button": "#efefef", "ButtonText": "#1f1f1f", "ToolTipBase": "#ffffdc",
        "ToolTipText": "#000000", "Highlight": "#308cc6", "HighlightedText": "#ffffff",
        "PlaceholderText": "#707070", "Link": "#1a5fb4", "BrightText": "#ffffff",
        "Light": "#ffffff", "Midlight": "#cacaca", "Mid": "#b8b8b8", "Dark": "#9f9f9f",
        "Shadow": "#767676",
    }, "#9a9a9a")


def dark_palette():
    return _make_palette({
        "Window": "#2b2d31", "WindowText": "#e6e6e6", "Base": "#1e1f22", "AlternateBase": "#26282c",
        "Text": "#e6e6e6", "Button": "#383a40", "ButtonText": "#e6e6e6", "ToolTipBase": "#383a40",
        "ToolTipText": "#e6e6e6", "Highlight": "#2a6df4", "HighlightedText": "#ffffff",
        "PlaceholderText": "#8a8d93", "Link": "#6ea8ff", "BrightText": "#ffffff",
        "Light": "#4a4d54", "Midlight": "#41444a", "Mid": "#2f3136", "Dark": "#1a1b1e",
        "Shadow": "#000000",
    }, "#7a7d83")


def info_icon(color):
    """A circled "i" in `color`, drawn to match the appearance icons."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(QPointF(10, 10), 7.2, 7.2)
    pen.setWidthF(2.0)
    p.setPen(pen)
    p.drawPoint(QPointF(10, 6.6))
    p.drawLine(QPointF(10, 9.6), QPointF(10, 13.6))
    p.end()
    return QIcon(pm)


def cog_path(cx, cy, radius, teeth=8):
    """A cog (toothed rim with a round hole) as one shape, centred on cx, cy; `radius` is the tip of the teeth."""
    path = QPainterPath()
    step = 2 * math.pi / teeth
    root, hole = radius * 0.76, radius * 0.36
    points = []
    for i in range(teeth):
        a = i * step
        for turn, r in ((-0.30, root), (-0.17, radius), (0.17, radius), (0.30, root)):
            points.append(QPointF(cx + r * math.cos(a + turn * step), cy + r * math.sin(a + turn * step)))
    path.addPolygon(QPolygonF(points + [points[0]]))
    path.addEllipse(QPointF(cx, cy), hole, hole)
    path.setFillRule(Qt.FillRule.OddEvenFill)
    return path


def cog_icon(color):
    """The settings button: a cog outline in `color`, drawn like the other icons."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.5)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawPath(cog_path(10, 10, 8.4))
    p.end()
    return QIcon(pm)


def layout_icon(to_full, color):
    """The window-switch button: a wide window with a divider (switch to the full window) or a narrow window (back to compact)."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.6)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    if to_full:
        p.drawRoundedRect(QRectF(2.2, 4.2, 15.6, 11.6), 2, 2)
        p.drawLine(QPointF(8.2, 4.6), QPointF(8.2, 15.4))
    else:
        p.drawRoundedRect(QRectF(5.2, 2.2, 9.6, 15.6), 2, 2)
        p.drawLine(QPointF(5.6, 6.4), QPointF(14.4, 6.4))
    p.end()
    return QIcon(pm)


def language_icon(color):
    """A globe (circle, meridian, equator and two parallels) in `color`, drawn like the other icons."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(QPointF(10, 10), 7.2, 7.2)
    p.drawEllipse(QPointF(10, 10), 3.2, 7.2)
    p.drawLine(QPointF(2.8, 10), QPointF(17.2, 10))
    p.drawLine(QPointF(4.2, 6.2), QPointF(15.8, 6.2))
    p.drawLine(QPointF(4.2, 13.8), QPointF(15.8, 13.8))
    p.end()
    return QIcon(pm)


def appearance_icon(mode, color):
    """Sun (light), crescent moon (dark) or half-filled circle (system), in `color`."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    c = QPointF(10, 10)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if mode == "light":
        p.setPen(pen)
        p.drawEllipse(c, 3.6, 3.6)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(10 + 6.2 * math.cos(a), 10 + 6.2 * math.sin(a)),
                       QPointF(10 + 8.6 * math.cos(a), 10 + 8.6 * math.sin(a)))
    elif mode == "dark":
        moon = QPainterPath()
        moon.addEllipse(c, 7.2, 7.2)
        bite = QPainterPath()
        bite.addEllipse(QPointF(13.4, 7.4), 6.2, 6.2)
        p.fillPath(moon.subtracted(bite), color)
    else:  # system
        p.setPen(pen)
        p.drawEllipse(c, 7, 7)
        half = QPainterPath()
        half.moveTo(10, 3)
        half.arcTo(QRectF(3, 3, 14, 14), 90, 180)
        half.closeSubpath()
        p.fillPath(half, color)
    p.end()
    return QIcon(pm)


# ---- the marks in the country list: Discord, Reddit, favorite star ---------------------------
MARK_BOX = 24          # clickable square of one mark
MARK_GLYPH = 18        # size of the drawing inside it
MARK_EDGE = 8          # space right of the star
MARK_GAP = 14          # clear gap between the Discord + Reddit group and the star
MARK_AREA = MARK_EDGE + 3 * MARK_BOX + MARK_GAP
MARK_ON = {"discord": ("#5865f2", "#5865f2"), "reddit": ("#ff4500", "#ff4500"),
           "star": ("#e09a00", "#f5b301")}       # (light theme, dark theme)
MARK_OFF = ("#9aa0a8", "#6b707a")                # faded grey, seen on white and on near-black
_mark_paths = {}


def mark_path(tag):
    """A mark's outline in a 24x24 box. Discord and Reddit come from Simple Icons (CC0)."""
    if tag not in _mark_paths:
        path = QPainterPath()
        if tag == "star":
            for i in range(10):
                a = math.radians(-90 + 36 * i)
                r = 9.6 if i % 2 == 0 else 4.4
                point = QPointF(12 + r * math.cos(a), 12.6 + r * math.sin(a))
                path.moveTo(point) if i == 0 else path.lineTo(point)
            path.closeSubpath()
        else:
            nums, cmd = [], ""
            for tok in re.findall(r"[MLCZ]|-?\d*\.?\d+", SHAPES[tag]):
                if tok in "MLCZ":
                    cmd = tok
                    if cmd == "Z":
                        path.closeSubpath()
                    continue
                nums.append(float(tok))
                need = {"M": 2, "L": 2, "C": 6}[cmd]
                if len(nums) == need:
                    if cmd == "M":
                        path.moveTo(*nums)
                    elif cmd == "L":
                        path.lineTo(*nums)
                    else:
                        path.cubicTo(*nums)
                    nums = []
        path.setFillRule(Qt.FillRule.WindingFill)
        _mark_paths[tag] = path
    return _mark_paths[tag]


def draw_mark(p, tag, box, on, dark):
    """Paint one mark centred in `box`: full colour when on, faded grey when off."""
    color = QColor(MARK_ON[tag][dark] if on else MARK_OFF[dark])
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(QRectF(box).center())
    p.scale(MARK_GLYPH / 24, MARK_GLYPH / 24)
    p.translate(-12, -12)
    p.setBrush(color)
    if tag == "star":  # a round-cornered stroke in the same colour softens the points
        p.setPen(QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    else:
        p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(mark_path(tag))
    p.restore()


def mark_icon(tag, on, dark, size=18, dpr=2):
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_mark(p, tag, QRectF(0, 0, size, size), on, dark)
    p.end()
    return QIcon(pm)


def mark_layout(row):
    """Boxes of the marks in a list row: [Discord][Reddit]   [star], at the far right."""
    y = row.top() + (row.height() - MARK_BOX) // 2
    star = QRect(row.right() + 1 - MARK_EDGE - MARK_BOX, y, MARK_BOX, MARK_BOX)
    reddit = QRect(star.left() - MARK_GAP - MARK_BOX, y, MARK_BOX, MARK_BOX)
    discord = QRect(reddit.left() - MARK_BOX, y, MARK_BOX, MARK_BOX)
    return {"discord": discord, "reddit": reddit, "star": star}


def app_icon():
    if ICON_FILE.exists():
        return QIcon(str(ICON_FILE))
    return QIcon.fromTheme("network-vpn")
