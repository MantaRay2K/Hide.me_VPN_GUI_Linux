"""The start-up splash picture with its loading bar."""

from PyQt6.QtCore import QElapsedTimer, QSize, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from data_hm_vpn.config import BAR_FILE, FADE_MS, SPLASH_FILE, SPLASH_MS, SPLASH_WIDTH
from data_hm_vpn.settings import app_settings


def splash_wanted():
    return app_settings().value("splash", True, type=bool)


# Where things are inside loading_bar.png (empty bar on top, full bar below).
BAR_EMPTY = (72, 125, 1104, 174)    # x, y, width, height


BAR_FULL = (72, 535, 1104, 174)


BAR_CHANNEL = (52, 47, 1000, 81)    # the part that fills, relative to one bar


BAR_SIZE = 0.40                     # bar width, as a share of the splash width


BAR_FROM_BOTTOM = 1 / 6             # bar centre, as a share of the splash height


class Splash(QWidget):
    """The start-up picture: the loading bar fills for SPLASH_MS, everything
    fades out over FADE_MS, then `done` is emitted. Clicks do nothing.

    The fade is painted, because Wayland ignores window opacity."""

    done = pyqtSignal()

    def __init__(self, picture, bar, size):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(size)
        self.picture = picture  # in device pixels
        self.bar = None
        if not bar.isNull():
            width = round(picture.width() * BAR_SIZE)
            self.bar = [bar.copy(*part).scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
                        for part in (BAR_EMPTY, BAR_FULL)]
        self.elapsed = 0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def start(self):
        self.clock.start()
        self.timer.start(16)

    def tick(self):
        self.elapsed = self.clock.elapsed()
        self.update()
        if self.elapsed >= SPLASH_MS + FADE_MS:
            self.timer.stop()
            self.done.emit()

    def progress(self):
        return min(1.0, self.elapsed / SPLASH_MS)

    def opacity(self):
        return 1.0 - min(1.0, max(0, self.elapsed - SPLASH_MS) / FADE_MS)

    def compose(self):
        """Picture plus bar as one image, so that they fade as one."""
        frame = self.picture.copy()
        if self.bar:
            empty, full = self.bar
            x = (frame.width() - empty.width()) // 2
            y = round(frame.height() * (1 - BAR_FROM_BOTTOM) - empty.height() / 2)
            cx, cy, cw, ch = (round(v * empty.width() / BAR_EMPTY[2]) for v in BAR_CHANNEL)
            filled = round(cw * self.progress())
            p = QPainter(frame)
            p.drawPixmap(x, y, empty)
            if filled:
                p.drawPixmap(x + cx, y + cy, full, cx, cy, filled, ch)
            p.end()
        return frame

    def paintEvent(self, event):
        p = QPainter(self)
        p.setOpacity(self.opacity())
        p.drawPixmap(self.rect(), self.compose())
        p.end()


def make_splash():
    """The splash window, or None if it is switched off or splash.png can't be read."""
    if not splash_wanted():
        return None
    pm = QPixmap(str(SPLASH_FILE))
    if pm.isNull():
        return None
    screen = QGuiApplication.primaryScreen()
    dpr = screen.devicePixelRatio()
    width = min(SPLASH_WIDTH, int(screen.availableGeometry().width() * 0.8))
    pm = pm.scaledToWidth(round(width * dpr), Qt.TransformationMode.SmoothTransformation)
    splash = Splash(pm, QPixmap(str(BAR_FILE)), QSize(width, round(pm.height() / dpr)))
    splash.move(screen.availableGeometry().center() - splash.rect().center())
    return splash
