"""Small painted widgets shared by the panels: banners, pills, chips, tabs, links."""
import html
import math
import time

from PyQt6.QtCore import QElapsedTimer, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPalette, QPen,
)
from PyQt6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from data_hm_vpn.config import APP_TITLE, __version__
from data_hm_vpn.conntimer import format_elapsed
from data_hm_vpn.countries import name_of, short_label, sort_key
from data_hm_vpn.flags import flag_pixmap
from data_hm_vpn.i18n import t
from data_hm_vpn.marks import MARKS_MAX
from data_hm_vpn.theme import app_icon, cog_path, dot_pixmap, lock_pixmap


class LinkLabel(QLabel):
    """Footer text that opens a web page: click it, or Tab to it and press Enter."""

    def __init__(self, text, url, on_open):
        super().__init__(text)
        self.url, self.on_open = url, on_open
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(url)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.hasFocus():  # show keyboard users where they are
            p = QPainter(self)
            p.setPen(QPen(self.palette().color(QPalette.ColorRole.Link), 1, Qt.PenStyle.DotLine))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
            p.end()

    def mousePressEvent(self, event):
        event.accept()  # without this Qt never sends the release to a label

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.on_open(self.url)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.on_open(self.url)
        else:
            super().keyPressEvent(event)


class Banner(QWidget):
    """Top of the About and update panels: the icon and neon lettering on the icon's dark blue."""

    CYAN, MAGENTA = QColor("#35e0ff"), QColor("#ff5ad9")
    HEIGHT = 198

    def __init__(self):
        super().__init__()
        self.setFixedHeight(self.HEIGHT)
        self.retranslate()

    def retranslate(self):
        self.setAccessibleName(t("banner.accessible", title=APP_TITLE, version=__version__))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        app_icon().paint(p, QRect((self.width() - 92) // 2, 10, 92, 92))
        self.paint_words(p, APP_TITLE, f"v{__version__}")
        self.paint_edge(p)
        p.end()

    def paint_backdrop(self, p):
        w, h = self.width(), self.height()
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0, 0, w, h + 10), 10, 10)  # round top corners only
        p.setClipPath(shape)
        sea = QLinearGradient(0, 0, 0, h)
        sea.setColorAt(0, QColor("#0d2740"))
        sea.setColorAt(1, QColor("#050f1c"))
        p.fillRect(self.rect(), sea)

        # circuit traces down both sides, and a few bubbles, like the icon (drawn for 198 pixels, scaled to the height)
        k = h / 198
        trace = QColor(self.CYAN)
        trace.setAlpha(55)
        p.setPen(QPen(trace, 1.2))
        for points in (((0, 26), (34, 26), (52, 44), (84, 44)), ((0, 66), (24, 66), (40, 82), (40, 112)),
                       ((0, 128), (58, 128), (70, 116))):
            for mirror in (False, True):
                line = [QPointF(w - x if mirror else x, y * k) for x, y in points]
                for a, b in zip(line, line[1:]):
                    p.drawLine(a, b)
                p.drawEllipse(line[-1], 2, 2)
        trace.setAlpha(110)
        p.setPen(QPen(trace, 1))
        for x, y, r in ((0.17, 96, 5), (0.22, 82, 2.5), (0.82, 90, 4), (0.86, 70, 2), (0.78, 106, 2)):
            p.drawEllipse(QPointF(w * x, y * k), r * k, r * k)

    def paint_words(self, p, title, number_text):
        """The chrome title and, below it, the neon number."""
        chrome = QLinearGradient(0, 110, 0, 130)
        chrome.setColorAt(0, QColor("#ffffff"))
        chrome.setColorAt(1, QColor("#93acc2"))
        p.fillPath(self.lettering(title, 19, 127), chrome)

        self.paint_neon(p, self.lettering(number_text, 46, 179, italic=True))

    def paint_neon(self, p, number):
        """`number` (a text shape) in the neon gradient with a soft glow."""
        box = number.boundingRect()
        neon = QLinearGradient(box.left(), 0, box.right(), 0)
        neon.setColorAt(0, self.CYAN)
        neon.setColorAt(1, self.MAGENTA)
        for width, alpha in ((12, 25), (7, 45), (3, 80)):  # soft glow
            glow = QColor("#7a9cff")
            glow.setAlpha(alpha)
            p.strokePath(number, QPen(glow, width, Qt.PenStyle.SolidLine,
                                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.fillPath(number, neon)

    def paint_edge(self, p):
        w, h = self.width(), self.height()
        edge = QLinearGradient(0, 0, w, 0)
        edge.setColorAt(0, self.CYAN)
        edge.setColorAt(1, self.MAGENTA)
        p.fillRect(QRectF(0, h - 2, w, 2), edge)

    def lettering(self, text, pixels, baseline, italic=False, spacing=0):
        """`text` as a shape, centred across the banner, so it can take a gradient.
        A text too wide for the banner (a long translation) is drawn smaller, down to 10 pixels."""
        room = max(self.width() - 16, 1)
        while True:
            font = QFont(self.font())
            font.setPixelSize(pixels)
            font.setBold(True)
            font.setItalic(italic)
            if spacing:
                font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
            path = QPainterPath()
            path.addText(0, baseline, font, text)
            width = path.boundingRect().width()
            if width <= room or pixels <= 10:
                break
            pixels = max(10, int(pixels * room / width))
        path.translate((self.width() - path.boundingRect().width()) / 2 - path.boundingRect().left(), 0)
        return path


class StatusPill(QWidget):
    """A coloured capsule with a drawn symbol: checking, current, update, newer or error."""

    COLORS = {  # (on a light theme, on a dark theme)
        "checking": ("#6b6f76", "#a0a4ab"), "current": ("#23803e", "#4cc37a"),
        "update": ("#a35f00", "#ffb547"), "newer": ("#1668b3", "#5cc4ff"),
        "error": ("#c22f2f", "#ff6b6b"),
    }

    def __init__(self):
        super().__init__()
        self.setFixedHeight(36)
        self.kind, self.text = "checking", ""

    def show_state(self, kind, text):
        self.kind, self.text = kind, text
        self.setAccessibleName(text)
        self.update()

    def paintEvent(self, event):
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        color = QColor(self.COLORS[self.kind][dark])
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        font = QFont(self.font())
        font.setBold(True)
        p.setFont(font)
        width = min(self.width(), p.fontMetrics().horizontalAdvance(self.text) + 60)
        pill = QRectF((self.width() - width) / 2, 1, width, self.height() - 2)
        fill = QColor(color)
        fill.setAlpha(32)
        p.setPen(QPen(color, 1.2))
        p.setBrush(fill)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)

        c = QPointF(pill.left() + 21, pill.center().y())
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        if self.kind == "checking":
            for dx in (-6, 0, 6):
                p.drawEllipse(c + QPointF(dx, 0), 2, 2)
        else:
            p.drawEllipse(c, 9, 9)
            ink = QPen(self.palette().color(QPalette.ColorRole.Window), 2.2)
            ink.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ink)
            strokes = {
                "current": [(-4, 0, -1, 3), (-1, 3, 4, -3)],                # tick
                "newer": [(-4, 0, -1, 3), (-1, 3, 4, -3)],
                "update": [(0, 4, 0, -4), (0, -4, -3.5, -0.5), (0, -4, 3.5, -0.5)],  # up arrow
                "error": [(0, -4, 0, 1), (0, 4.4, 0, 4.4)],                 # exclamation mark
            }[self.kind]
            for x1, y1, x2, y2 in strokes:
                p.drawLine(c + QPointF(x1, y1), c + QPointF(x2, y2))
        p.setPen(color)
        p.drawText(pill.adjusted(38, 0, -12, 0), Qt.AlignmentFlag.AlignCenter, self.text)
        p.end()


class WarningBanner(Banner):
    """The same banner look with a drawn warning badge instead of the icon."""

    def __init__(self):
        super().__init__()
        self.retranslate()

    def words(self):
        """(the chrome title, the big neon text) of this warning."""
        return t("banner.favorites_full"), f"{MARKS_MAX} / {MARKS_MAX}"

    def retranslate(self):
        self.setAccessibleName(self.words()[0])

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        self.paint_badge(p)
        self.paint_words(p, *self.words())
        self.paint_edge(p)
        p.end()

    def paint_badge(self, p):
        """A glowing amber warning triangle with an exclamation mark."""
        cx = self.width() / 2
        tri = QPainterPath()
        tri.moveTo(cx, 18)
        tri.lineTo(cx + 43, 92)
        tri.lineTo(cx - 43, 92)
        tri.closeSubpath()
        round_join = Qt.PenJoinStyle.RoundJoin
        for width, alpha in ((17, 22), (11, 40)):  # soft glow
            glow = QColor("#ffb02e")
            glow.setAlpha(alpha)
            p.strokePath(tri, QPen(glow, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, round_join))
        amber = QLinearGradient(0, 18, 0, 92)
        amber.setColorAt(0, QColor("#ffd45c"))
        amber.setColorAt(1, QColor("#ff9a1f"))
        p.setBrush(QBrush(amber))
        p.setPen(QPen(QBrush(amber), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, round_join))
        p.drawPath(tri)
        ink = QColor("#2a1a00")
        p.setPen(QPen(ink, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx, 47), QPointF(cx, 67))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        p.drawEllipse(QPointF(cx, 79), 4.6, 4.6)


class SettingsBanner(Banner):
    """The banner of the settings panel: a big chrome cog with a cyan glow and the word SETTINGS in neon."""

    def words(self):
        return t("settings.title").upper()

    def retranslate(self):
        self.setAccessibleName(self.words())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        self.paint_cog(p)
        self.paint_neon(p, self.lettering(self.words(), 34, 174, spacing=4))
        self.paint_edge(p)
        p.end()

    def paint_cog(self, p):
        cx, cy, radius = self.width() / 2, 74, 56
        cog = cog_path(cx, cy, radius)
        for width, alpha in ((16, 22), (10, 40), (5, 70)):  # soft glow
            glow = QColor(self.CYAN)
            glow.setAlpha(alpha)
            p.strokePath(cog, QPen(glow, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chrome = QLinearGradient(0, cy - radius, 0, cy + radius)
        chrome.setColorAt(0, QColor("#ffffff"))
        chrome.setColorAt(1, QColor("#8fa9c0"))
        p.fillPath(cog, chrome)
        hole = radius * 0.36
        ring = QColor(self.CYAN)
        for width, alpha in ((9, 30), (5, 70), (2, 255)):  # a neon ring inside the hole
            ring.setAlpha(alpha)
            p.setPen(QPen(ring, width))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), hole * 0.45, hole * 0.45)


class ToggleSwitch(QAbstractButton):
    """A smartphone-style on/off switch: click it, or Tab to it and press Space."""

    W, H = 46, 26
    ON, OFF = QColor("#2fb86b"), None      # OFF is the palette's own grey

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.slid = 0.0                    # 0 = off ... 1 = on, while the knob moves
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(130)
        self.anim.valueChanged.connect(self.move_knob)
        self.toggled.connect(self.slide)

    def move_knob(self, value):
        self.slid = float(value)
        self.update()

    def slide(self, on):
        end = 1.0 if on else 0.0
        self.anim.stop()
        if not self.isVisible():
            self.move_knob(end)
            return
        self.anim.setStartValue(self.slid)
        self.anim.setEndValue(end)
        self.anim.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        off = self.palette().color(QPalette.ColorRole.Mid)
        track = QColor(*(round(off.getRgb()[i] + (self.ON.getRgb()[i] - off.getRgb()[i]) * self.slid) for i in range(3)))
        body = QRectF(1, 1, self.W - 2, self.H - 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(body, body.height() / 2, body.height() / 2)
        d = self.H - 8
        x = 4 + (self.W - 8 - d) * self.slid
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawEllipse(QRectF(x, 4.8, d, d))              # a soft shadow under the knob
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, 4, d, d))
        if self.hasFocus():                                 # show keyboard users where they are
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(self.palette().color(QPalette.ColorRole.Highlight), 1.5, Qt.PenStyle.DotLine))
            p.drawRoundedRect(body.adjusted(-1, -1, 1, 1), self.H / 2, self.H / 2)
        p.end()


class TabButton(QAbstractButton):
    """A text tab: the open one is bold with an underline."""

    def __init__(self, text):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self):
        bold = QFont(self.font())
        bold.setBold(True)
        return QSize(QFontMetrics(bold).horizontalAdvance(self.text()) + 24, QFontMetrics(bold).height() + 10)

    def paintEvent(self, event):
        p = QPainter(self)
        pal = self.palette()
        font = QFont(self.font())
        font.setBold(self.isChecked())
        p.setFont(font)
        hot = self.isChecked() or self.underMouse() or self.hasFocus()
        p.setPen(pal.color(QPalette.ColorRole.WindowText if hot else QPalette.ColorRole.PlaceholderText))
        p.drawText(self.rect().adjusted(0, 0, 0, -3), Qt.AlignmentFlag.AlignCenter, self.text())
        if self.isChecked():
            p.fillRect(QRectF(8, self.height() - 3, self.width() - 16, 2), pal.color(QPalette.ColorRole.Highlight))
        p.end()


class ChipButton(QAbstractButton):
    """A pill with a flag and the country code (a city server: its short label, e.g. LA). Clicking it picks that place."""

    def __init__(self, code, listed=True):
        super().__init__()
        self.code = code
        self.setText(short_label(code))
        self.flag = flag_pixmap(code, 24, 18)  # None for a code without an embedded flag
        name = name_of(code)
        self.setAccessibleName(name)
        self.setToolTip(name if listed else t("chip.not_listed", name=name))
        self.setEnabled(listed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(28)

    def label_font(self):
        font = QFont(self.font())
        font.setBold(True)
        return font

    def sizeHint(self):
        text = QFontMetrics(self.label_font()).horizontalAdvance(self.text())
        return QSize(10 + (30 if self.flag else 0) + text + 6, 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        if not self.isEnabled():
            p.setOpacity(0.45)
        hot = self.isEnabled() and (self.underMouse() or self.hasFocus())
        box = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
        fill = QColor(pal.color(QPalette.ColorRole.Highlight)) if hot else QColor(pal.color(QPalette.ColorRole.Base))
        if hot:
            fill.setAlpha(80 if self.isDown() else 38)
        p.setBrush(fill)
        p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight if hot else QPalette.ColorRole.Mid), 1.2))
        p.drawRoundedRect(box, box.height() / 2, box.height() / 2)
        x = 10
        if self.flag:
            p.drawPixmap(QPoint(x, (self.height() - 18) // 2), self.flag)
            x += 30
        p.setFont(self.label_font())
        p.setPen(pal.color(QPalette.ColorRole.WindowText))
        p.drawText(QRectF(x, 0, self.width() - x - 4, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
        p.end()


class ChipStrip(QWidget):
    """Two tabs, Favorites and Recent, over a row of up to five country chips."""

    picked = pyqtSignal(str)
    tabChanged = pyqtSignal(str)

    def __init__(self, only=None):
        """`only` = "favorites" or "recent": a strip with just that one heading (the full window shows both strips)."""
        super().__init__()
        self.buttons = []
        self.only = only
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(0)
        self.tabs = {"favorites": TabButton(""), "recent": TabButton("")}
        if only:
            self.tabs = {only: self.tabs[only]}
        for key, tab in self.tabs.items():
            head.addWidget(tab)
            tab.toggled.connect(lambda on, k=key: on and self.tabChanged.emit(k))
        if only:
            only_tab = self.tabs[only]
            only_tab.setChecked(True)
            only_tab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)   # a heading, not a button
            only_tab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        else:
            self.tabs["favorites"].setChecked(True)
        head.addStretch(1)
        self.count = QLabel()
        self.count.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        head.addWidget(self.count)
        box.addLayout(head)
        self.row = QHBoxLayout()
        self.row.setContentsMargins(0, 2, 0, 2)
        self.row.setSpacing(6)
        self.hint = QLabel()
        self.hint.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.hint.setMinimumHeight(28)
        box.addLayout(self.row)
        self.retranslate()

    def retranslate(self):
        for key, tab in self.tabs.items():
            tab.setText(t(f"tab.{key}"))
            tab.updateGeometry()
        if not self.buttons:
            self.hint.setText(t(f"hint.{self.tab}"))

    @property
    def tab(self):
        if self.only:
            return self.only
        return "recent" if self.tabs["recent"].isChecked() else "favorites"

    def show_codes(self, codes, listed, count=""):
        while self.row.count():
            widget = self.row.takeAt(0).widget()
            if widget is self.hint:
                widget.hide()
            elif widget:
                widget.setParent(None)
                widget.deleteLater()
        self.buttons = []
        for code in codes:
            chip = ChipButton(code, code in listed)
            chip.clicked.connect(lambda _c=False, c=code: self.picked.emit(c))
            self.row.addWidget(chip)
            self.buttons.append(chip)
        if not codes:
            self.hint.setText(t(f"hint.{self.tab}"))
            self.row.addWidget(self.hint)
            self.hint.show()
        self.row.addStretch(1)
        self.count.setText(count)


class ProgressBanner(Banner):
    """The banner look with the country flag inside a ring. A comet circles the ring while the command
    runs; then the ring turns green with a tick (it worked) or red with a mark (it did not)."""

    RING = {"working": "#ffb02e", "done": "#2fd27a", "error": "#ff4d4d"}
    SPIN_MS = 1500  # one lap

    def __init__(self):
        super().__init__()
        self.state, self.title, self.number, self.code = "working", "", "VPN", None
        self.flag = None  # None: no flag for this code, so the app icon is drawn
        self.clock = QElapsedTimer()
        self.clock.start()

    def retranslate(self):
        pass   # its accessible name is the title the panel gives it, already in the right language

    def show_state(self, state, title, number, code):
        if code != self.code:
            self.flag = flag_pixmap(code, 64, 48) if code else None
        self.state, self.title, self.number, self.code = state, title, number, code
        self.setAccessibleName(f"{title} {number}")
        self.update()

    def phase(self):
        """How far round the ring the comet is, 0 to 1."""
        return (self.clock.elapsed() % self.SPIN_MS) / self.SPIN_MS

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        self.paint_ring(p)
        self.paint_words(p, self.title, self.number)
        self.paint_edge(p)
        p.end()

    def paint_ring(self, p):
        cx, cy, r = self.width() / 2, 56.0, 45.0
        centre = QPointF(cx, cy)
        color = QColor(self.RING[self.state])
        if self.flag is not None:
            p.drawPixmap(QPoint(round(cx) - 32, round(cy) - 24), self.flag)
        else:
            app_icon().paint(p, QRect(round(cx) - 30, round(cy) - 30, 60, 60))
        p.setBrush(Qt.BrushStyle.NoBrush)
        track = QColor(color)
        track.setAlpha(50)
        p.setPen(QPen(track, 4))
        p.drawEllipse(centre, r, r)
        if self.state == "working":
            self.paint_comet(p, centre, r, color)
            return
        for width, alpha in ((12, 28), (7, 50)):  # soft glow
            glow = QColor(color)
            glow.setAlpha(alpha)
            p.setPen(QPen(glow, width))
            p.drawEllipse(centre, r, r)
        p.setPen(QPen(color, 4))
        p.drawEllipse(centre, r, r)
        self.paint_badge(p, QPointF(cx + 33, cy + 33), color)

    def paint_comet(self, p, centre, r, color):
        head = 90 - 360 * self.phase()  # degrees anticlockwise from 3 o'clock, so it turns clockwise
        for width, strength in ((12, 0.22), (4.5, 1.0)):  # soft glow, then the bright line
            grad = QConicalGradient(centre, head)
            for at, alpha in ((0, 255), (0.3, 120), (0.62, 0), (1, 0)):
                c = QColor(color)
                c.setAlpha(int(alpha * strength))
                grad.setColorAt(at, c)
            p.setPen(QPen(QBrush(grad), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawEllipse(centre, r, r)
        tip = QPointF(centre.x() + r * math.cos(math.radians(head)), centre.y() - r * math.sin(math.radians(head)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color.lighter(160))
        p.drawEllipse(tip, 3.6, 3.6)

    def paint_badge(self, p, c, color):
        """A round tick (it worked) or exclamation mark (it did not) at the flag's lower right."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0a1b2e"))  # a dark rim, so the badge stands out from the ring and the flag
        p.drawEllipse(c, 15, 15)
        p.setBrush(color)
        p.drawEllipse(c, 12, 12)
        ink = QPen(QColor("#06121f"), 2.8)
        ink.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(ink)
        strokes = [(-5, 0, -1.5, 3.5), (-1.5, 3.5, 5, -3.5)] if self.state == "done" else [(0, -5, 0, 1.5), (0, 5.5, 0, 5.5)]
        for x1, y1, x2, y2 in strokes:
            p.drawLine(c + QPointF(x1, y1), c + QPointF(x2, y2))


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class StatusPanel(QWidget):
    """Two-line status: lock icon + connection, and the location that starts at boot.
    Country names are shown with their flag."""

    ICON = 20      # lock size
    SPACING = 6

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)
        self.rows = []
        self.last = None   # the arguments of the last set_state, to draw the lines again in another language
        for _ in range(2):
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(self.SPACING)
            outer.addWidget(row)
            self.rows.append(row)
        self._text = ""
        self.since = None      # when the connection started (seconds since the epoch), None = nothing to show
        self.clock = None      # the label with the running time, at the right end of the connection line
        self.tick = QTimer(self)
        self.tick.setInterval(1000)
        self.tick.timeout.connect(self._tick)

    def text(self):
        return self._text

    # ---- the connection timer (the start comes from conntimer, i.e. from systemd) ----
    def set_since(self, epoch):
        if epoch == self.since:
            return
        self.since = epoch
        if self.last is not None:
            self.set_state(*self.last)       # draws the line again, with or without the clock

    def _add_clock(self):
        """The running time at the right end of the connection line (not part of text(): it is no status)."""
        self.clock = None
        self.tick.stop()
        if self.since is None:
            return
        lab = QLabel()
        lab.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lab.setMinimumWidth(lab.fontMetrics().horizontalAdvance("0000:00:00"))   # no jumping when a digit changes
        lab.setToolTip(t("status.time_tip"))
        self.rows[0].layout().addWidget(lab)
        self.clock = lab
        self._tick()
        if self.isVisible():
            self.tick.start()

    def _tick(self):
        if self.clock is None or self.since is None:
            self.tick.stop()
            return
        elapsed = format_elapsed(time.time() - self.since)
        full = t("status.time") + " " + elapsed
        # "Connection time: 01:02:05"; a very long place name (a city server) leaves no room for the words: only the time then
        lay = self.rows[0].layout()
        parts = [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget() not in (None, self.clock)]
        used = sum(w.sizeHint().width() for w in parts) + lay.spacing() * len(parts)
        room = (self.rows[0].width() if self.rows[0].width() > 100 else self.width()) - used \
            - lay.contentsMargins().left() - lay.contentsMargins().right()
        self.clock.setText(full if self.clock.fontMetrics().horizontalAdvance(full) <= room else elapsed)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.clock is not None:
            self._tick()

    def showEvent(self, event):
        super().showEvent(event)
        if self.clock is not None:           # the clock only runs while it can be seen
            self._tick()
            self.tick.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.tick.stop()

    @staticmethod
    def prefix_width(fm):
        """One width for the words that start the status rows (also the hide.me CLI line above), so what follows lines up."""
        return max(fm.horizontalAdvance(t(key)) for key in ("status.connected", "status.boot", "cli.label"))

    @staticmethod
    def _parts(prefix, codes):
        parts = [prefix]
        for i, code in enumerate(codes):
            parts.append(("flag", code))
            parts.append(f"{name_of(code)} ({code})" + ("," if i < len(codes) - 1 else ""))
        return parts

    def _fill(self, index, icon, parts, prefix=False):
        row = self.rows[index]
        lay = row.layout()
        while lay.count():
            item = lay.takeAt(0)
            old = item.widget()
            if old is not None:  # detach right away so nothing stale lingers on screen
                old.hide()
                old.setParent(None)
                old.deleteLater()
        if icon is not None:
            lab = QLabel()
            lab.setPixmap(icon)
            lay.addWidget(lab)
        for part in parts:
            lab = QLabel()
            if isinstance(part, tuple):
                pm = flag_pixmap(part[1], 20, 15)
                if pm is None:
                    lab.deleteLater()
                    continue
                lab.setPixmap(pm)
            else:
                lab.setText(part)
                if prefix and part is parts[0]:  # same width for both prefixes: flags line up
                    lab.setMinimumWidth(self.prefix_width(self.fontMetrics()))
            lay.addWidget(lab)
        lay.addStretch(1)
        row.setVisible(icon is not None or bool(parts))

    def show_text(self, text):
        """Replace the connection line only; the start-at-boot line stays visible."""
        self._fill(0, None, [text])
        self.clock = None
        self.tick.stop()
        self._text = "\n".join([text, *self._text.split("\n")[1:]])

    def retranslate(self):
        if self.last is not None:
            self.set_state(*self.last)

    def set_state(self, active, enabled, green, red):
        self.last = (active, enabled, green, red)
        by_name = lambda codes: sorted(codes, key=sort_key)
        label = lambda codes: ", ".join(f"{name_of(c)} ({c})" for c in by_name(codes))
        if active:
            self._fill(0, lock_pixmap(True, green), self._parts(t("status.connected"), by_name(active)), prefix=True)
            self._add_clock()
            lines = [t("status.connected") + " " + label(active)]
        else:
            self._fill(0, lock_pixmap(False, red), [t("status.not_connected")])
            self.clock = None
            self.tick.stop()
            lines = [t("status.not_connected")]
        if enabled:
            icon = dot_pixmap(True, green)
            parts = self._parts(t("status.boot"), by_name(enabled))
        else:
            icon = dot_pixmap(False, red)
            parts = [t("status.boot"), f'<span style="color:{red.name()}">{html.escape(t("status.disabled"))}</span>']
        self._fill(1, icon, parts, prefix=True)
        lines.append(t("status.boot") + " " + (label(enabled) if enabled else t("status.disabled")))
        self._text = "\n".join(lines)
