"""The update window (2.5): `UpdateJob` runs the update engine (updater.py) in a second thread, `UpdateProgressOverlay` shows it.

The window is a classic pop-up over the main window: the banner "Updating..." with the new version in neon, the splash screen's
loading bar filling with the real progress (but never faster than MIN_MS, so that it can be seen even when the download is
quick), then the bar fades out and the word COMPLETED fades in where it was. A failed or cancelled update says so and that nothing
was changed. While it runs nothing closes the window except its Cancel button.
"""
import threading
from pathlib import Path

from PyQt6.QtCore import QElapsedTimer, QObject, QRect, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PyQt6.QtWidgets import QLabel, QPushButton, QWidget

from data_hm_vpn import logfile, updater
from data_hm_vpn.config import BAR_FILE
from data_hm_vpn.i18n import t
from data_hm_vpn.overlays import Overlay, shorten
from data_hm_vpn.splash import BAR_CHANNEL, BAR_EMPTY, BAR_FULL
from data_hm_vpn.theme import app_icon
from data_hm_vpn.widgets import Banner

MIN_MS = 2000        # the bar takes at least this long
FADE_MS = 500        # the bar fades out
LETTERS_MS = 600     # COMPLETED fades in
def step_at(shown):
    """Which step the bar is at (the words follow the bar, which is never ahead of the real progress)."""
    if shown < updater.DOWNLOAD_SHARE:
        return "download"
    return "check" if shown < updater.CHECK_SHARE else "run" if shown < updater.RUN_SHARE else "install"


STEP_KEYS = {"download": "update.step_download", "check": "update.step_check", "run": "update.step_run", "install": "update.step_install"}


class UpdateJob(QObject):
    """The update in the background. `progress` says how far (0 to 1) and which step; `done` says how it ended."""

    progress = pyqtSignal(float, str)
    done = pyqtSignal(str, str, str, str)       # "ok", "cancelled" or "failed"; the error text; the new file; "installed" or "portable"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cancel_flag = updater.Cancel()

    def start(self, tag):
        self.cancel_flag = flag = updater.Cancel()

        def work():
            try:
                path, kind = updater.run_update(tag, flag, lambda fraction, step: self.progress.emit(fraction, step))
            except updater.Cancelled:
                self.done.emit("cancelled", "", "", "")
            except Exception as exc:      # (network, a cut-off answer, disk, a file that does not fit: whatever it is, the window must end)
                self.done.emit("failed", str(exc) or exc.__class__.__name__, "", "")
            else:
                self.done.emit("ok", "", str(path), kind)
        threading.Thread(target=work, daemon=True).start()

    def cancel(self):
        self.cancel_flag.set()


class UpdateBanner(Banner):
    """The banner of the update window: the app icon, "Updating..." and the new version in neon."""

    version = ""        # the new version, set by the window

    def words(self):
        return t("update.working"), f"v{self.version}" if self.version else ""

    def retranslate(self):
        self.setAccessibleName(" ".join(self.words()))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        app_icon().paint(p, QRect((self.width() - 92) // 2, 10, 92, 92))
        self.paint_words(p, *self.words())
        self.paint_edge(p)
        p.end()


class BarArea(QWidget):
    """The splash screen's loading bar on a dark strip; later the word COMPLETED in its place."""

    HEIGHT = 64
    CYAN, MAGENTA = Banner.CYAN, Banner.MAGENTA
    lettering = Banner.lettering         # (the banner's neon lettering, used here for the same look)
    paint_neon = Banner.paint_neon

    def __init__(self):
        super().__init__()
        self.setFixedHeight(self.HEIGHT)
        picture = QPixmap(str(BAR_FILE))
        self.crops = None if picture.isNull() else (picture.copy(*BAR_EMPTY), picture.copy(*BAR_FULL))
        self.scaled = None               # (device width, empty, full): made again when the width changes
        self.value = 0.0                 # how full the bar is, 0 to 1
        self.bar_opacity = 1.0
        self.word = ""
        self.word_opacity = 0.0

    def set_value(self, value):
        self.value = min(1.0, max(0.0, value))
        self.update()

    def show_bar(self, opacity=1.0):
        self.bar_opacity, self.word, self.word_opacity = opacity, "", 0.0
        self.update()

    def show_word(self, word, opacity):
        self.bar_opacity, self.word, self.word_opacity = 0.0, word, opacity
        self.update()

    def pictures(self, device_width):
        if self.crops is None:
            return None
        if self.scaled is None or self.scaled[0] != device_width:
            self.scaled = (device_width, *(c.scaledToWidth(device_width, Qt.TransformationMode.SmoothTransformation) for c in self.crops))
        return self.scaled[1:]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        sea = QLinearGradient(0, 0, 0, h)
        sea.setColorAt(0, QColor("#0d2740"))
        sea.setColorAt(1, QColor("#050f1c"))
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 8, 8)
        p.fillPath(shape, sea)
        edge = QColor(self.CYAN)
        edge.setAlpha(90)
        p.setPen(QPen(edge, 1))
        p.drawPath(shape)
        if self.bar_opacity > 0:
            self.paint_bar(p)
        if self.word and self.word_opacity > 0:
            p.setOpacity(self.word_opacity)
            self.paint_neon(p, self.lettering(self.word, 30, h // 2 + 11, spacing=4))
        p.end()

    def paint_bar(self, p):
        dpr = self.devicePixelRatioF()
        pictures = self.pictures(round((self.width() - 16) * dpr))
        if pictures is None:
            return
        empty, full = pictures
        p.save()
        p.scale(1 / dpr, 1 / dpr)                       # (from here on: device pixels, so the bar is not scaled twice)
        p.setOpacity(self.bar_opacity)
        x, y = (round(self.width() * dpr) - empty.width()) // 2, (round(self.height() * dpr) - empty.height()) // 2
        p.drawPixmap(x, y, empty)
        cx, cy, cw, ch = (round(v * empty.width() / BAR_EMPTY[2]) for v in BAR_CHANNEL)
        filled = round(cw * self.value)
        if filled:
            p.drawPixmap(x + cx, y + cy, full, cx, cy, filled, ch)
        p.restore()


class UpdateProgressOverlay(Overlay):
    """"Updating...": the loading bar, then COMPLETED. Opened by the Update button of the version window."""

    NAME = "Update progress window"          # for the log file

    report = pyqtSignal(str)                 # one English line for the log window
    updated = pyqtSignal(str, str)           # the update worked: "installed" or "portable", the new file

    def __init__(self, parent):
        super().__init__(parent)
        self.phase = "idle"                  # idle, working, fading, completed or stopped (failed or cancelled)
        self.tag, self.version = "", ""
        self.outcome = ""                    # "" while it runs, then ok / cancelled / failed
        self.real = 0.0                      # the engine's progress, 0 to 1
        self.step = "download"
        self.kind, self.new_file = "", ""
        self.error = ""
        self.cancelling = False              # Cancel was pressed, the engine is stopping
        self.job = UpdateJob(self)
        self.job.progress.connect(self.on_progress)
        self.job.done.connect(self.on_done)
        self.clock = QElapsedTimer()
        self.mark = 0                        # when the current phase began (ms on the clock)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

        self.banner = UpdateBanner()
        body = self.banner_layout(self.banner)
        self.status = QLabel()
        bold = self.status.font()
        bold.setBold(True)
        self.status.setFont(bold)
        self.bar = BarArea()
        self.note = QLabel()
        self.note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.note.setMinimumHeight(3 * self.note.fontMetrics().lineSpacing())     # (the panel keeps its height while the words change)
        for lab in (self.status, self.note):
            lab.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            lab.setWordWrap(True)
        body.addWidget(self.status)
        body.addWidget(self.bar)
        body.addWidget(self.note)
        body.addSpacing(4)
        self.btn_close = QPushButton()
        self.btn_close.setMinimumWidth(130)
        self.btn_close.setMinimumHeight(32)
        self.btn_close.setAutoDefault(True)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.close_or_cancel)
        body.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignHCenter)
        self.stops = [self.btn_close]
        self.retranslate()

    # --- what the window says -------------------------------------------------------------------------------------------
    def retranslate(self):
        super().retranslate()
        self.banner.version = self.version
        self.banner.retranslate()
        self.banner.update()
        if self.phase == "working":
            self.status.setText(t(STEP_KEYS[self.step], version=self.version))
            self.note.setText("")
            self.btn_close.setText(t("update.cancel"))
        else:
            self.btn_close.setText(t("button.close"))
            if self.phase in ("fading", "completed"):
                self.status.setText(t("update.done"))
                self.note.setText(self.done_note() if self.phase == "completed" else "")
            elif self.phase == "stopped":
                self.status.setText(t("update.cancelled" if self.outcome == "cancelled" else "update.failed"))
                self.note.setText(shorten(self.error))
            else:
                self.status.setText("")
                self.note.setText("")
        if self.bar.word:
            self.bar.show_word(t("update.completed").upper(), self.bar.word_opacity)

    def done_note(self):
        if self.kind == "installed":
            return t("update.done_installed", version=self.version)
        return t("update.done_portable", name=Path(self.new_file).name)

    # --- running it -----------------------------------------------------------------------------------------------------
    def open_for(self, tag):
        """Open the window and start the update to release `tag`."""
        if self.phase == "working":
            self.open()
            return
        self.tag, self.version = tag, updater.version_text(tag)
        self.phase, self.outcome, self.real, self.step, self.error = "working", "", 0.0, "download", ""
        self.cancelling = False
        self.kind = self.new_file = ""
        self.keep_open = True                # (the window stays open when the desktop switches to another window)
        self.bar.set_value(0.0)
        self.bar.show_bar()
        self.clock.start()
        self.mark = 0
        self.timer.start(16)
        self.open()
        self.btn_close.setFocus()
        self.report.emit(f"Update to v{self.version}: started")
        logfile.event("update", f"Update to v{self.version} started")
        self.job.start(tag)

    def on_progress(self, fraction, step):
        self.real = fraction                 # (the words come from the bar: see tick)

    def on_done(self, outcome, error, path, kind):
        self.outcome, self.error, self.new_file, self.kind = outcome, error, path, kind
        if outcome == "ok":
            self.real = 1.0                  # (the bar goes on to the end, taking at least MIN_MS in all)
            self.report.emit(f"✓ Updated to v{self.version}: " + ("the installed copy is replaced" if kind == "installed" else "the new file is saved next to this one"))
            logfile.event("update", f"Update to v{self.version} done ({kind})")
            self.btn_close.setEnabled(False)       # (done: there is nothing left to cancel; the button comes back with COMPLETED)
            self.updated.emit(kind, path)
            return
        self.phase = "stopped"
        self.keep_open = False
        self.timer.stop()
        self.bar.show_bar(0.35)
        if outcome == "cancelled":
            self.report.emit(f"Update to v{self.version}: cancelled, nothing was changed")
            logfile.event("update", f"Update to v{self.version} cancelled")
        else:
            self.report.emit(f"✗ Update to v{self.version} failed: {error}")
            logfile.error("update", f"Update to v{self.version} failed: {error}")
        self.btn_close.setEnabled(True)
        self.retranslate()

    def tick(self):
        now = self.clock.elapsed()
        if self.phase == "working":
            shown = min(self.real, now / MIN_MS)
            self.bar.set_value(shown)
            if step_at(shown) != self.step and not self.cancelling:
                self.step = step_at(shown)
                self.status.setText(t(STEP_KEYS[self.step], version=self.version))
            if self.outcome == "ok" and now >= MIN_MS:
                self.phase, self.mark = "fading", now
                self.status.setText(t("update.done"))
        elif self.phase == "fading":
            share = min(1.0, (now - self.mark) / FADE_MS)
            self.bar.show_bar(1.0 - share)
            if share >= 1.0:
                self.phase, self.mark = "completed", now
                self.keep_open = False
                self.btn_close.setEnabled(True)
                self.btn_close.setText(t("button.close"))
                self.note.setText(self.done_note())
        elif self.phase == "completed":
            share = min(1.0, (now - self.mark) / LETTERS_MS)
            self.bar.show_word(t("update.completed").upper(), share)
            if share >= 1.0:
                self.timer.stop()

    def close_or_cancel(self):
        if self.phase == "working":
            self.job.cancel()
            self.cancelling = True
            self.btn_close.setEnabled(False)
            self.status.setText(t("update.cancelling"))
            return
        self.dismiss()

    def dismiss(self):
        if self.phase in ("working", "fading"):
            return                           # nothing closes it while it runs (Esc, a click outside); Cancel does
        self.timer.stop()
        super().dismiss()
