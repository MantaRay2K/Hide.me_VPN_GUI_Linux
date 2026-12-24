"""The Globe settings window: a small panel that floats over the main window and can be dragged away from the globe.

It is a child of the main window (drawn inside it, like the other panels), because on Wayland an app cannot place or
move its own windows. It opens over the left half (the list), never over the globe, and you can drag it by its title.
English only on purpose: the globe settings are never translated.
Tabs: Test mode, then the prototype's Look, Zoom and motion, Colors and Arc and timing (globetabs.py).
"""
import logging

from PyQt6.QtCore import QPoint, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QTabWidget, QToolButton, QVBoxLayout, QWidget

from data_hm_vpn import logfile
from data_hm_vpn.globetabs import OptionPages

TITLE = "Globe settings"


class TitleBar(QWidget):
    """The strip you drag the window by, with its close button."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.grab_at = None
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setFixedHeight(34)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 6, 0)
        title = QLabel(TITLE)
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.close_btn = QToolButton()
        self.close_btn.setText("✕")
        self.close_btn.setAutoRaise(True)
        self.close_btn.setToolTip("Close")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(window.dismiss)
        row.addWidget(title, 1)
        row.addWidget(self.close_btn)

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
        self.tabs.setDocumentMode(False)
        self.tabs.setUsesScrollButtons(False)       # every tab title is always there: the window is made wide enough
        self.tabs.addTab(panel.test_page, "Test mode")
        self.pages = OptionPages(panel)
        for title, page in self.pages.pages():
            self.tabs.addTab(page, title)
        self.bar = TitleBar(self)
        box = QVBoxLayout(self)
        box.setContentsMargins(1, 1, 1, 10)
        box.setSpacing(0)
        box.addWidget(self.bar)
        body = QVBoxLayout()
        body.setContentsMargins(12, 4, 12, 0)
        body.addWidget(self.tabs)
        box.addLayout(body)
        self.setFixedWidth(max(self.WIDTH, self.tabs.tabBar().sizeHint().width() + 24 + 30))
        self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(self.palette().color(QPalette.ColorRole.Mid), 1))
        p.setBrush(self.palette().color(QPalette.ColorRole.Window))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        line = QColor(self.palette().color(QPalette.ColorRole.Mid))
        p.setPen(line)
        p.drawLine(1, self.bar.height(), self.width() - 2, self.bar.height())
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
        self.pages.sync_all()                     # the globe may have changed some of them (the light look follows the app)
        self.adjustSize()
        first = not getattr(self, "placed", False)
        if first:
            area = self.parentWidget().rect()
            x = max(0, (area.width() // 2 - self.width()) // 2)          # centred over the left half
            y = min(60, max(0, area.height() - self.height()))
            self.move_to(QPoint(x, y))
            if keep_clear is not None and self.geometry().intersects(keep_clear):
                self.move_to(QPoint(max(0, keep_clear.left() - self.width() - 6), self.y()))
            self.placed = True
        else:
            self.move_to(self.pos())
        self.raise_()
        self.show()
        self.setFocus()
        logfile.event("ui", "Globe settings window opened")

    def dismiss(self):
        if self.isVisible():
            self.hide()
            logfile.event("ui", "Globe settings window closed", logging.INFO)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(event)
