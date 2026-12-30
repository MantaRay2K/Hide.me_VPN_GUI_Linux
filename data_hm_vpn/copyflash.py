"""Click-to-copy words with a visible answer (2.5): a short flash on the words and a "Copied" message at the mouse.

The addresses, the place and the coordinates of the IP block are copied with one click. Before 2.5 the only answer was a small
message that Qt closed again at once: it was shown when the mouse button went down, and the button coming up closes any message.
Now the click counts when the button comes up (like a button), and then
  - the words flash: a highlight behind the text that fades out (painted by hand; Wayland ignores window opacity), and
  - the message "Copied" appears next to the mouse for a moment.
No Qt Test and no Qt SVG here.
"""
from PyQt6.QtCore import QEasingCurve, QRect, QRectF, Qt, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QPainter, QPalette
from PyQt6.QtWidgets import QLabel, QToolTip

FLASH_MS = 900           # the highlight fades out in this time
MESSAGE_MS = 1500        # the "Copied" message stays this long (or until the mouse is clicked or a key is pressed)
STRENGTH = 0.55          # how strong the highlight is at the start (0 to 1)


class CopyLabel(QLabel):
    """A label whose text is copied by a click: `clicked` is sent when the left button comes up over the label."""
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.glow = 0.0                                  # 1 at the click, 0 when the flash is over
        self.fade = QVariantAnimation(self)
        self.fade.setStartValue(1.0)
        self.fade.setEndValue(0.0)
        self.fade.setDuration(FLASH_MS)
        self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.fade.valueChanged.connect(self.set_glow)

    def set_glow(self, value):
        self.glow = float(value)
        self.update()

    # ---- the click ---------------------------------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()                               # the label keeps the mouse until the button comes up
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            event.accept()
            self.clicked.emit()
            return
        super().mouseReleaseEvent(event)

    # ---- the answer ----------------------------------------------------------------------------------------------
    def confirm(self, message):
        """The text was copied: flash the words and show `message` next to the mouse."""
        self.fade.stop()
        self.set_glow(1.0)                               # (the animation's first step comes later)
        self.fade.start()
        QToolTip.showText(QCursor.pos(), message, self, QRect(), MESSAGE_MS)

    def paintEvent(self, event):
        if self.glow > 0.0 and self.text():
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            color = QColor(self.palette().color(QPalette.ColorRole.Highlight))
            color.setAlphaF(min(1.0, STRENGTH * self.glow))
            width = self.fontMetrics().horizontalAdvance(self.text())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(self.contentsRect().left() - 3, 1, width + 6, self.height() - 2), 3, 3)
            p.end()
        super().paintEvent(event)
