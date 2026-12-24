"""The start-up splash picture with its loading bar, and the same picture (without the bar) for the full window."""

from PyQt6.QtCore import QElapsedTimer, QPointF, QSize, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QBitmap, QGuiApplication, QPainter, QPixmap, QRegion
from PyQt6.QtWidgets import QSizePolicy, QWidget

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


class SplashPicture(QWidget):
    """The splash picture (no loading bar) in the free space of the full window, under the globe.

    It is scaled to fit inside the space, never bigger than the picture itself, with a gap above (to the globe) and
    at the sides. Its bottom touches the bottom of the widget (= the bottom of the log next to it) and its horizontal
    centre is the centre of the widget (= the centre of the globe above it).
    """

    GAP = 12    # pixels kept free above and at the sides

    def __init__(self, parent=None):
        super().__init__(parent)
        self.source = self.trimmed(QPixmap(str(SPLASH_FILE)))
        self.cache = (None, None)       # (size asked for, scaled picture)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(0)

    @staticmethod
    def trimmed(pixmap):
        """The picture without its transparent edge, so that its visible bottom touches the bottom of the widget."""
        if pixmap.isNull():
            return pixmap
        mask = pixmap.toImage().createAlphaMask(Qt.ImageConversionFlag.ThresholdAlphaDither | Qt.ImageConversionFlag.ThresholdDither)
        box = QRegion(QBitmap.fromImage(mask)).boundingRect()
        return pixmap.copy(box) if not box.isEmpty() else pixmap

    def target_rect(self):
        """Where the picture goes, in device-independent pixels: (x, y, width, height)."""
        if self.source.isNull():
            return None
        room_w, room_h = self.width() - 2 * self.GAP, self.height() - self.GAP
        if room_w < 8 or room_h < 8:
            return None
        ratio = self.source.width() / self.source.height()
        w, h = (room_w, room_w / ratio) if room_w / ratio <= room_h else (room_h * ratio, room_h)
        w, h = min(w, self.source.width()), min(h, self.source.height())    # never bigger than the picture
        return (self.width() - w) / 2, self.height() - h, w, h

    def paintEvent(self, event):
        rect = self.target_rect()
        if rect is None:
            return
        x, y, w, h = rect
        dpr = self.devicePixelRatioF()
        want = (round(w * dpr), round(h * dpr))
        if self.cache[0] != want:
            scaled = self.source.scaled(*want, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
            self.cache = (want, scaled)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QPointF(x, y), self.cache[1])
        p.end()
