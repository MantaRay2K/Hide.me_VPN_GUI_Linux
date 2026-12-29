"""The IP address block (2.3): the public IPv4 and IPv6 address, in both windows, under the connection status.

Connected, it is the exit address of the VPN; not connected, it is the real address. The two addresses come from the
address service that hide.me's own "IP check" page uses (config.IP_V4_URL / IP_V6_URL): over https, the answer is only
the address as plain text. That service answers IPv4 only on one name and IPv6 only on the other, so a computer
without IPv6 simply gets "not available" for that line.

The lookups run in background threads (the window never waits for the network) and start
  - at the start of the program and about two seconds after every connect or disconnect (the tunnel needs a moment),
  - when the refresh button is pressed.
An answer that arrives after a newer lookup began is thrown away. The eye button hides both addresses behind stars
(for screenshots) and is remembered. Settings > General has a switch that turns the whole block, and every request, off.
The log file says only that the check ran, never the addresses (people attach log files to bug reports).
No Qt Test and no Qt SVG here: the buttons are painted by hand."""
import ipaddress
import math
import threading
import urllib.request

from PyQt6.QtCore import QPointF, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QToolButton, QToolTip, QVBoxLayout, QWidget

from data_hm_vpn import config, logfile
from data_hm_vpn.i18n import t

FAMILIES = ("v4", "v6")
DELAY_MS = 2000          # after a connect / disconnect (and at the start) until the lookup begins
TIMEOUT = 6              # seconds for one request
MAX_ANSWER = 200         # bytes read: an address is never longer than 39 characters
MASK = {"v4": "***.***.***.***", "v6": "****:****:****:****:****:****:****:****"}
SHOW_KEY, HIDE_KEY = "show_ip", "hide_ip"      # settings.ini: the block is shown (default on) / the addresses are hidden (default off)


def wanted(settings):
    """The option \"Show IP address\" in Settings: on by default."""
    return settings.value(SHOW_KEY, True, type=bool)


def set_wanted(settings, on):
    settings.setValue(SHOW_KEY, bool(on))


def addresses_hidden(settings):
    return settings.value(HIDE_KEY, False, type=bool)


def parse_address(text, family):
    """The address in the service's answer, or None if the answer is not an address of that family."""
    try:
        ip = ipaddress.ip_address((text or "").strip())
    except ValueError:
        return None
    return str(ip) if ip.version == (4 if family == "v4" else 6) else None


def fetch_address(url, family):
    """Ask the service for the address; None when there is no answer (no such address family on this computer,
    no network, the service is down). Never raises."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"hideme-vpn-gui/{config.__version__}"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as answer:
            return parse_address(answer.read(MAX_ANSWER).decode("ascii", "replace"), family)
    except Exception:       # noqa: BLE001 - whatever goes wrong, the line just says \"not available\"
        return None


# --------------------------------------------------------------------------------------------------------------
# The two small painted buttons (the colours come from the palette on every paint, so a light <-> dark switch needs no work)
# --------------------------------------------------------------------------------------------------------------
def paint_glyph(p, kind, rect, color):
    """kind: \"eye\" (addresses shown), \"eye_off\" (hidden, with a slash) or \"refresh\" (a round arrow)."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    c, w = rect.center(), rect.width() * 0.5
    if kind in ("eye", "eye_off"):
        h = rect.height() * 0.3
        lid = QPainterPath(QPointF(c.x() - w, c.y()))
        lid.quadTo(QPointF(c.x(), c.y() - 2 * h), QPointF(c.x() + w, c.y()))
        lid.quadTo(QPointF(c.x(), c.y() + 2 * h), QPointF(c.x() - w, c.y()))
        p.drawPath(lid)
        p.drawEllipse(c, w * 0.32, w * 0.32)
        if kind == "eye_off":
            p.drawLine(QPointF(c.x() - w * 0.75, c.y() + h * 1.5), QPointF(c.x() + w * 0.75, c.y() - h * 1.5))
        return
    r = w * 0.72
    p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 40 * 16, 280 * 16)     # most of a circle, open at the right
    end = math.radians(-40)                                                       # where the arc ends
    tip = QPointF(c.x() + r * math.cos(end), c.y() - r * math.sin(end))
    way = math.atan2(-math.cos(end), -math.sin(end))                              # the way the arc is running there (counter-clockwise, y down)
    for turn in (2.6, -2.6):                                                       # the two strokes of the arrow head, swept back from it
        p.drawLine(tip, QPointF(tip.x() + 4 * math.cos(way + turn), tip.y() + 4 * math.sin(way + turn)))


class GlyphButton(QToolButton):
    """A small flat button with a painted picture. Tab reaches it; the keyboard works like on any button."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.setAutoRaise(True)
        self.setFixedSize(24, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def set_kind(self, kind):
        self.kind = kind
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        text = self.palette().color(QPalette.ColorRole.Text)
        if self.underMouse() or self.hasFocus():
            back = QColor(text)
            back.setAlpha(36)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(back)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 4, 4)
        text.setAlpha(200 if self.isEnabled() else 90)
        paint_glyph(p, self.kind, QRectF(self.rect()).adjusted(4, 3, -4, -3), text)


class AddressLabel(QLabel):
    """The address; a click asks the panel to copy it."""
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


# --------------------------------------------------------------------------------------------------------------
# The block
# --------------------------------------------------------------------------------------------------------------
class IpPanel(QWidget):
    """Two lines (IPv4, IPv6) with the refresh and the eye buttons at the right end of the first line."""

    found = pyqtSignal(int, str, object)       # (lookup number, family, address or None); sent from the background threads

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.hidden = addresses_hidden(settings)
        self.connected = False
        self.known = None                 # the connected places at the last change (None: not told yet)
        self.gen = 0                      # the number of the newest lookup: older answers are dropped
        self.pending = 0                  # answers still missing from the newest lookup
        self.state = dict.fromkeys(FAMILIES, "idle")      # idle | checking | ok | none
        self.address = dict.fromkeys(FAMILIES)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)
        self.names, self.values = {}, {}
        for fam in FAMILIES:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            self.names[fam] = QLabel()
            self.names[fam].setForegroundRole(QPalette.ColorRole.PlaceholderText)
            self.values[fam] = AddressLabel()
            self.values[fam].clicked.connect(lambda f=fam: self.copy(f))
            row.addWidget(self.names[fam])
            row.addWidget(self.values[fam], 1)
            if fam == "v4":
                self.btn_refresh, self.btn_eye = GlyphButton("refresh"), GlyphButton("eye")
                self.btn_refresh.clicked.connect(self.refresh_now)
                self.btn_eye.clicked.connect(self.toggle_hidden)
                row.addWidget(self.btn_refresh)
                row.addWidget(self.btn_eye)
            outer.addLayout(row)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY_MS)
        self.timer.timeout.connect(self.lookup)
        self.found.connect(self.got)
        self.setVisible(wanted(settings))
        self.retranslate()

    # ---- texts and painting --------------------------------------------------------------------------------
    def retranslate(self):
        which = "vpn" if self.connected else "real"
        width = 0
        for fam in FAMILIES:
            self.names[fam].setText(t(f"ip.{fam}_{which}"))
        for fam in FAMILIES:        # the name column is as wide as the longer of the two names, in any language
            width = max(width, self.names[fam].fontMetrics().horizontalAdvance(t(f"ip.{fam}_vpn")),
                        self.names[fam].fontMetrics().horizontalAdvance(t(f"ip.{fam}_real")))
        for fam in FAMILIES:
            self.names[fam].setMinimumWidth(width + 4)
        self.btn_refresh.setToolTip(t("ip.refresh_tip"))
        self.btn_refresh.setAccessibleName(t("ip.refresh_tip"))
        self.render()

    def render(self):
        for fam in FAMILIES:
            state, label = self.state[fam], self.values[fam]
            shown = state == "ok"
            if shown:
                text = MASK[fam] if self.hidden else self.address[fam]
            else:
                text = {"checking": t("ip.checking"), "none": t("ip.none")}.get(state, "")
            label.setText(text)
            label.setForegroundRole(QPalette.ColorRole.Text if shown else QPalette.ColorRole.PlaceholderText)
            copyable = shown and not self.hidden
            label.setCursor(Qt.CursorShape.PointingHandCursor if copyable else Qt.CursorShape.ArrowCursor)
            label.setToolTip(t("ip.copy_tip") if copyable else "")
        self.btn_eye.set_kind("eye_off" if self.hidden else "eye")
        tip = t("ip.show_tip") if self.hidden else t("ip.hide_tip")
        self.btn_eye.setToolTip(tip)
        self.btn_eye.setAccessibleName(tip)

    # ---- what the window tells the block ---------------------------------------------------------------------
    def changed(self, active):
        """The places that are connected (a set; empty = not connected) are told after every look at the services.
        Only a real change counts (and the first call, at the start): the old addresses go at once, new ones come soon."""
        key = frozenset(active)
        if key == self.known:
            return
        self.known = key
        self.restart()

    def restart(self):
        self.connected = bool(self.known)
        self.gen += 1
        self.pending = 0
        self.timer.stop()
        if not wanted(self.settings):
            return
        for fam in FAMILIES:
            self.state[fam], self.address[fam] = "checking", None
        self.retranslate()
        self.timer.start()

    def set_option(self, on):
        """The switch in Settings: the block and every request come or go."""
        set_wanted(self.settings, on)
        self.setVisible(bool(on))
        logfile.event("option", f"Show IP address: {logfile.onoff(on)}")
        if on:
            self.restart()
        else:
            self.gen += 1                 # an answer still on its way is dropped
            self.pending = 0
            self.timer.stop()

    # ---- the lookup --------------------------------------------------------------------------------------------
    def lookup(self):
        if not wanted(self.settings):
            return
        self.gen += 1
        self.pending = len(FAMILIES)
        for fam in FAMILIES:
            self.state[fam] = "checking"
        self.render()
        for fam, url in (("v4", config.IP_V4_URL), ("v6", config.IP_V6_URL)):
            threading.Thread(target=self.work, args=(self.gen, fam, url), daemon=True).start()

    def work(self, gen, fam, url):
        """In a background thread."""
        answer = fetch_address(url, fam)
        try:
            self.found.emit(gen, fam, answer)
        except RuntimeError:        # the window is already gone
            pass

    def got(self, gen, fam, answer):
        if gen != self.gen:
            return
        self.address[fam] = answer
        self.state[fam] = "ok" if answer else "none"
        self.pending -= 1
        self.render()
        if self.pending == 0:
            logfile.event("ip", "IP address check ("
                          + ("VPN connected" if self.connected else "not connected") + "): "
                          + ", ".join(f"IP{fam} " + ("found" if self.address[fam] else "not available") for fam in FAMILIES))

    def refresh_now(self):
        if self.pending:
            return
        self.timer.stop()
        self.lookup()

    # ---- the buttons and the click on an address ---------------------------------------------------------------
    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.settings.setValue(HIDE_KEY, self.hidden)
        self.render()

    def copy(self, fam):
        if self.state[fam] != "ok" or self.hidden:
            return
        QApplication.clipboard().setText(self.address[fam])
        QToolTip.showText(self.values[fam].mapToGlobal(self.values[fam].rect().center()), t("ip.copied"), self.values[fam])
