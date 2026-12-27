"""The Globe Advanced Settings window: a panel that floats over the main window and can be dragged away from the globe.

It is a child of the main window (drawn inside it, like the other panels), because on Wayland an app cannot place or
move its own windows. It opens over the left half (the list), never over the globe, and you drag it by its picture header.
English only on purpose: the globe settings are never translated.
Tabs: Test mode, then the prototype's Look, Zoom and motion, Colors and Arc and timing (globetabs.py).
"""
import logging

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QRadialGradient
from PyQt6.QtWidgets import QTabWidget, QToolButton, QVBoxLayout, QWidget

from data_hm_vpn import logfile
from data_hm_vpn.globetabs import OptionPages
from data_hm_vpn.theme import cog_path
from data_hm_vpn.widgets import Banner

TITLE = "Globe Advanced Settings"
NEON = "#35d8f0"          # the globe's neon blue

TAB_STYLE = f"""
QTabWidget::pane {{ border: 1px solid {NEON}; border-radius: 4px; top: -1px; }}
QTabBar::tab {{ border: 1px solid {NEON}; border-bottom: none; border-top-left-radius: 5px; border-top-right-radius: 5px;
               padding: 5px 11px; margin-right: 2px; margin-top: 3px; background: palette(button); }}
QTabBar::tab:selected {{ background: palette(window); font-weight: bold; margin-top: 0px; }}
"""


class GlobeBanner(Banner):
    """The picture header: a globe and a cog, the title below them. Drag the window by it; the cross closes it."""

    HEIGHT = 150

    def __init__(self, window):
        self.window_ = window
        self.grab_at = None
        super().__init__()
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.close_btn = QToolButton(self)
        self.close_btn.setText("✕")
        self.close_btn.setAutoRaise(True)
        self.close_btn.setToolTip("Close")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setStyleSheet("QToolButton { color: #cfe9f5; font-size: 15px; padding: 2px 6px; }"
                                     "QToolButton:hover { color: white; background: #ffffff30; border-radius: 4px; }")
        self.close_btn.clicked.connect(window.dismiss)

    def retranslate(self):
        self.setAccessibleName(TITLE)

    def resizeEvent(self, event):
        self.close_btn.move(self.width() - self.close_btn.sizeHint().width() - 8, 8)
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        mid = self.width() / 2
        self.paint_globe(p, mid - 46, 52, 35)
        self.paint_cog(p, mid + 46, 52, 35)
        self.paint_neon(p, self.lettering(TITLE.upper(), 20, 128, spacing=2))
        self.paint_edge(p)
        p.end()

    def paint_globe(self, p, cx, cy, r):
        """A little wire-frame globe with a neon rim."""
        disc = QPainterPath()
        disc.addEllipse(QPointF(cx, cy), r, r)
        for width, alpha in ((12, 22), (7, 40), (3, 75)):
            glow = QColor(self.CYAN)
            glow.setAlpha(alpha)
            p.strokePath(disc, QPen(glow, width))
        sea = QRadialGradient(cx - r * 0.35, cy - r * 0.4, r * 1.5)
        sea.setColorAt(0, QColor("#3b7ea3"))
        sea.setColorAt(1, QColor("#0a2a45"))
        p.fillPath(disc, QBrush(sea))
        p.save()
        p.setClipPath(disc)
        grid = QColor(self.CYAN)
        grid.setAlpha(170)
        p.setPen(QPen(grid, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in (0.34, 0.68):                       # meridians
            p.drawEllipse(QPointF(cx, cy), r * k, r)
        p.drawLine(QPointF(cx, cy - r), QPointF(cx, cy + r))
        p.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))           # equator
        for lat in (-0.5, 0.5):                      # parallels
            half = r * (1 - lat * lat) ** 0.5
            p.drawEllipse(QPointF(cx, cy + r * lat), half, half * 0.16)
        p.restore()
        p.setPen(QPen(QColor(self.CYAN), 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r, r)

    def paint_cog(self, p, cx, cy, r):
        """The same chrome cog as the Settings banner, a little smaller."""
        cog = cog_path(cx, cy, r)
        for width, alpha in ((12, 22), (7, 40), (3.5, 70)):
            glow = QColor(self.CYAN)
            glow.setAlpha(alpha)
            p.strokePath(cog, QPen(glow, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chrome = QLinearGradient(0, cy - r, 0, cy + r)
        chrome.setColorAt(0, QColor("#ffffff"))
        chrome.setColorAt(1, QColor("#8fa9c0"))
        p.fillPath(cog, chrome)
        ring = QColor(self.CYAN)
        hole = r * 0.36 * 0.45
        for width, alpha in ((7, 30), (4, 70), (1.6, 255)):
            ring.setAlpha(alpha)
            p.setPen(QPen(ring, width))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), hole, hole)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.grab_at = event.position().toPoint()
        event.accept()

    def mouseMoveEvent(self, event):
        if self.grab_at is not None:
            self.window_.move_to(self.window_.pos() + event.position().toPoint() - self.grab_at)
        event.accept()

    def mouseReleaseEvent(self, event):
        self.grab_at = None
        event.accept()


class GlobeSettingsWindow(QWidget):
    WIDTH = 440

    def __init__(self, parent, panel):
        super().__init__(parent)
        self.panel = panel
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(TAB_STYLE)
        self.tabs.setUsesScrollButtons(False)       # every tab title is always there: the window is made wide enough
        self.tabs.addTab(panel.test_page, "Test mode")
        self.pages = OptionPages(panel)
        for title, page in self.pages.pages():
            self.tabs.addTab(page, title)
        self.bar = GlobeBanner(self)
        box = QVBoxLayout(self)
        box.setContentsMargins(1, 1, 1, 10)
        box.setSpacing(0)
        box.addWidget(self.bar)
        body = QVBoxLayout()
        body.setContentsMargins(12, 10, 12, 0)
        body.addWidget(self.tabs)
        box.addLayout(body)
        self.setFixedWidth(max(self.WIDTH, self.tabs.tabBar().sizeHint().width() + 24 + 30))
        self.hide()

    def changeEvent(self, event):
        """Light <-> dark. A style sheet remembers the colours it worked out when the window was first shown, so after a
        switch the parts it covers (the tabs and everything on them) kept the old mode. It is put on again, but a moment
        later: the window hears about the new colours before its children do."""
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and hasattr(self, "tabs") \
                and self.palette().cacheKey() != getattr(self, "styled_for", None) and not getattr(self, "restyle_due", False):
            self.restyle_due = True
            QTimer.singleShot(0, self.restyle)

    def restyle(self):
        self.restyle_due = False
        self.styled_for = self.palette().cacheKey()
        self.tabs.setStyleSheet("")                  # forget the old colours ...
        self.tabs.setStyleSheet(TAB_STYLE)           # ... and work them out again

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(self.palette().color(QPalette.ColorRole.Mid), 1))
        p.setBrush(self.palette().color(QPalette.ColorRole.Window))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.end()

    # ---- placing -----------------------------------------------------------------------------------------------------
    def move_to(self, pos):
        """Moves the window, but never out of the main window."""
        area = self.parentWidget().rect()
        x = max(0, min(pos.x(), area.width() - self.width()))
        y = max(0, min(pos.y(), area.height() - self.height()))
        self.move(x, y)

    def open(self, keep_clear=None):
        """Show it. `keep_clear` is the rectangle of the globe (in the main window): the window goes where it does not cover it."""
        self.pages.sync_all()                     # the globe may have changed some of them
        self.adjustSize()
        first = not getattr(self, "placed", False)
        if first:
            area = self.parentWidget().rect()
            x = max(0, (area.width() // 2 - self.width()) // 2)          # centred over the left half
            y = max(0, min(10, area.height() - self.height()))
            self.move_to(QPoint(x, y))
            if keep_clear is not None and self.geometry().intersects(keep_clear):
                self.move_to(QPoint(max(0, keep_clear.left() - self.width() - 6), self.y()))
            self.placed = True
        else:
            self.move_to(self.pos())
        self.raise_()
        self.show()
        self.setFocus()
        logfile.event("ui", "Globe Advanced Settings window opened")

    def dismiss(self):
        if self.isVisible():
            self.hide()
            logfile.event("ui", "Globe Advanced Settings window closed", logging.INFO)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(event)
