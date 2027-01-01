"""System tray: an icon that shows whether the VPN is on, and the option "close button hides to the tray".

With the option on, the window's X only hides the window; the program keeps running and the tray icon brings the
window back (click). Its menu opens the window, starts the VPN (the place that was connected last) or stops it, and
quits the program; hovering over the icon shows the status and how long the VPN has been connected. The tray is only
made when the option is on and the desktop has a tray, so nobody else pays anything for it. If the tray is not there
when the window is closed, the X simply closes the program as before, so the window can never be lost.

(A "minimize button hides to the tray" option was tried in 2.2 and removed: on Wayland the desktop never tells a
program that its window was minimized, so it cannot work there.)"""
import time

from PyQt6.QtCore import QObject, QPointF, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from data_hm_vpn import logfile
from data_hm_vpn.conntimer import format_elapsed
from data_hm_vpn.i18n import t
from data_hm_vpn.theme import app_icon

KEY = "close_to_tray"
SIZES = (16, 22, 24, 32, 48, 64, 96)    # the sizes a tray asks for
DOT = 0.26                              # the dot's radius as a part of the icon size


def available():
    """Does this desktop have a system tray (on KDE: the StatusNotifier service)?"""
    return QSystemTrayIcon.isSystemTrayAvailable()


def wanted(settings):
    """The "Close button hides to the system tray" option. Off until the user turns it on."""
    return settings.value(KEY, False, type=bool)


def set_wanted(settings, on):
    settings.setValue(KEY, bool(on))


def draw_icon(size, connected):
    """The program's icon at exactly size x size real pixels (never scaled by the screen) with a dot at the
    bottom right: green = connected, red = not connected."""
    pm = QPixmap(size, size)             # device pixel ratio 1: a screen with scaling must not move the dot out of the picture
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    app_icon().paint(p, 0, 0, size, size)
    r = size * DOT
    c = size - r - 1
    p.setPen(QPen(QColor("#1b1b1b"), max(1.0, size / 24)))
    p.setBrush(QColor("#2fd16b") if connected else QColor("#ff4a4a"))
    p.drawEllipse(QPointF(c, c), r, r)
    p.end()
    return pm


def make_icon(connected):
    """One picture per common tray size, so the tray never has to scale it (a scaled dot gets blurry)."""
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(draw_icon(size, connected))
    return icon


class TrayController(QObject):
    def __init__(self, window, settings):
        super().__init__(window)
        self.window, self.settings = window, settings
        self.really_quit = False       # set by the tray's Quit: then the close really closes
        self.icon = None               # made only when it is needed
        self.menu = None
        self.connected, self.tip = False, ""
        self.since = None              # when the connection started (seconds since the epoch), for the time in the tooltip
        self.ticker = QTimer(self)     # once a second: the connection time in the tooltip (runs only while it has something to show)
        self.ticker.setInterval(1000)
        self.ticker.timeout.connect(self.refresh_tip)

    def wanted(self):
        return wanted(self.settings)

    def in_use(self):
        return self.icon is not None and self.icon.isVisible()

    def apply(self):
        """Make the tray match the option: icon shown when it is on (and the desktop has a tray), gone when off."""
        on = self.wanted() and available()
        QApplication.setQuitOnLastWindowClosed(not on)   # hiding the last window must not end the program
        if on:
            if self.icon is None:
                self._make()
            self.refresh()           # Qt refuses to show a tray icon that has no picture yet
            self.icon.show()
            self.refresh_tip()       # starts the once-a-second time in the tooltip when connected
        elif self.icon is not None:
            self.icon.hide()
            self.ticker.stop()
        return on

    def _make(self):
        self.icon = QSystemTrayIcon(self)
        self.menu = QMenu()
        self.act_open = QAction(self.menu)
        self.act_open.triggered.connect(self.show_window)
        self.act_quit = QAction(self.menu)
        self.act_quit.triggered.connect(self.quit)
        self.act_toggle = QAction(self.menu)             # Start (the place connected last) or Stop
        self.act_toggle.triggered.connect(self.window.tray_toggle)
        self.menu.addAction(self.act_open)
        self.menu.addAction(self.act_toggle)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)
        self.menu.aboutToShow.connect(self.refresh_menu)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self.clicked)
        self.retranslate()

    def notify(self, text):
        """A message from the tray icon (only when the icon is in use; the log window says it too)."""
        if self.in_use():
            self.icon.showMessage("Hide.me VPN GUI", text, QSystemTrayIcon.MessageIcon.Information, 10000)

    def retranslate(self):
        if self.icon is not None:
            self.act_open.setText(t("tray.open"))
            self.act_quit.setText(t("tray.quit"))
            self.refresh_menu()

    def refresh_menu(self):
        """Start (with the place it will connect to) or Stop, according to what the VPN does now."""
        if self.icon is None:
            return
        active, busy, place = self.window.tray_menu_state()
        if active:
            self.act_toggle.setText(t("tray.stop"))
        elif place:
            self.act_toggle.setText(t("tray.start", place=place))
        else:
            self.act_toggle.setText(t("tray.start_none"))
        self.act_toggle.setEnabled(not busy and (active or bool(place)))

    def set_state(self, connected, tip):
        """Called with every status change: the dot colour and the tooltip (the status lines)."""
        self.connected, self.tip = bool(connected), tip
        self.refresh()

    def set_since(self, epoch):
        """When the connection started (None: not known / not connected): the tooltip adds how long it has been on."""
        self.since = epoch
        self.refresh_tip()

    def tooltip(self):
        text = "hide.me VPN\n" + self.tip if self.tip else "hide.me VPN"
        if self.connected and self.since is not None:
            text += "\n" + t("status.time") + " " + format_elapsed(time.time() - self.since)
        return text

    def refresh_tip(self):
        """The tooltip with the current connection time; the once-a-second timer runs only while there is a time to show."""
        if self.icon is None:
            return
        self.icon.setToolTip(self.tooltip())
        if self.connected and self.since is not None and self.icon.isVisible():
            if not self.ticker.isActive():
                self.ticker.start()
        else:
            self.ticker.stop()

    def refresh(self):
        if self.icon is not None:
            self.icon.setIcon(make_icon(self.connected))
            self.refresh_tip()
            self.refresh_menu()

    def clicked(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            w = self.window
            if w.isVisible() and w.isActiveWindow():
                w.hide()
            else:
                self.show_window()

    def show_window(self):
        w = self.window
        if w.isMinimized():
            w.showNormal()
        else:
            w.show()
        w.raise_()
        w.activateWindow()

    def quit(self):
        self.really_quit = True
        QApplication.quit()

    @staticmethod
    def session_ending():
        """The desktop is logging out: a refused close would stop it."""
        app = QGuiApplication.instance()
        try:
            return bool(app is not None and app.isSavingSession())
        except AttributeError:
            return False

    def on_close(self, event):
        """The window's close. True = it was turned into "hide to the tray" (the event is ignored)."""
        if self.really_quit or self.session_ending() or not self.wanted():
            return False
        self.apply()                 # the tray may not have been there yet at the start
        if not self.in_use():
            logfile.warn("ui", "No system tray found: the close button closes the program as usual")
            return False
        event.ignore()
        self.window.hide()
        logfile.event("ui", "Window hidden to the system tray")
        return True
