"""The IP address block (2.3): the public IPv4 and IPv6 address and the place, in both windows, under the connection status.

Connected, it is the exit address of the VPN and its place; not connected, it is the real address and the real place.
The two addresses come from the address service that hide.me's own "IP check" page uses (config.IP_V4_URL / IP_V6_URL):
over https, the answer is only the address as plain text. That service answers IPv4 only on one name and IPv6 only on the
other, so a computer without IPv6 simply gets "not available" for that line. The place (city and country, with the flag)
comes from hide.me's address API (config.IP_PLACE_URL), a small JSON answer that also holds the address it saw; if one of the
two address services does not answer, that address is taken from there when it has the right kind.

The lookups run in background threads (the window never waits for the network) and start
  - at the start of the program and about two seconds after every connect or disconnect (the tunnel needs a moment),
  - when the refresh button is pressed.
An answer that arrives after a newer lookup began is thrown away. The eye button hides the addresses, the place and its
flag behind stars (for screenshots) and is remembered. Settings > General has a switch that turns the whole block, and every
request, off. The log file says only that the check ran, never the addresses or the place (people attach log files to bug
reports). No Qt Test and no Qt SVG here: the buttons are painted by hand."""
import ipaddress
import json
import math
import re
import threading
import urllib.request

from PyQt6.QtCore import QPointF, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QSizePolicy, QToolButton, QToolTip, QVBoxLayout, QWidget

from data_hm_vpn import config, coordline, logfile, warntest
from data_hm_vpn.flags import flag_pixmap
from data_hm_vpn.i18n import t

FAMILIES = ("v4", "v6")
ROWS = ("v4", "v6", "place")
FLAG_SIZE = (20, 15)
DELAY_MS = 2000          # after a connect / disconnect (and at the start) until the lookup begins
TIMEOUT = 6              # seconds for one request
MAX_ANSWER = 200         # bytes read: an address is never longer than 39 characters
MAX_PLACE_ANSWER = 4000  # bytes read of the place answer
MASK = {"v4": "***.***.***.***", "v6": "****:****:****:****:****:****:****:****", "place": "******, ******"}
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


def flag_code(country_code):
    """hide.me's address API says "GB"; the location codes of this program say "uk"."""
    code = (country_code or "").lower()
    return "uk" if code == "gb" else code


def parse_place(text):
    """The answer of the address API as a dict (place, country, lat, lon, ip, isp, connected: True / False / None), or None when it is no such answer."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    place = data.get("locality")
    place = re.sub(r"[\x00-\x1f\x7f]", "", place).strip()[:80] if isinstance(place, str) else ""
    country = data.get("country_code")
    country = country.lower() if isinstance(country, str) and re.fullmatch(r"[A-Za-z]{2}", country) else ""
    if not place and not country:
        return None
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None   # noqa: E731
    ip = data.get("ip")
    isp = data.get("isp")
    answer = data.get("connected")
    return dict(place=place or country.upper(), country=country, lat=num(data.get("lat")), lon=num(data.get("long")),
                ip=ip if isinstance(ip, str) else "", isp=re.sub(r"[\x00-\x1f\x7f]", "", isp).strip()[:80] if isinstance(isp, str) else "",
                connected=answer if isinstance(answer, bool) else None)      # True / False: hide.me says so; None: the answer does not say


def fetch_place(url):
    """Ask the address API for the place; None when there is no usable answer. Never raises."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"hideme-vpn-gui/{config.__version__}", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as answer:
            return parse_place(answer.read(MAX_PLACE_ANSWER).decode("utf-8", "replace"))
    except Exception:       # noqa: BLE001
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


WARN_COLOR = QColor("#d27a00")      # amber, readable on light and on dark
RETRY_MS = 4000                      # a connection is hardly up 2 s after Start: a "not through hide.me" answer is asked for once more first


class ElideLabel(QLabel):
    """A line that is cut with "..." at its right end when there is no room (it never makes the window wider)."""

    def __init__(self):
        super().__init__()
        self.full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def set_full(self, text):
        self.full = text
        self.fit()

    def fit(self):
        super().setText(self.fontMetrics().elidedText(self.full, Qt.TextElideMode.ElideRight, max(0, self.width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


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
    """Three lines (IPv4, IPv6, place) with the refresh and the eye buttons at the right end of the first line."""

    found = pyqtSignal(int, str, object)       # (lookup number, "v4" / "v6" / "place", the answer or None); sent from the background threads
    placeChanged = pyqtSignal()                # the place, or whether it may be shown, changed: the map under the globe listens

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.hidden = addresses_hidden(settings)
        self.connected = False
        self.known = None                 # the connected places at the last change (None: not told yet)
        self.gen = 0                      # the number of the newest lookup: older answers are dropped
        self.pending = 0                  # answers still missing from the newest lookup
        self.state = dict.fromkeys(ROWS, "idle")      # idle | checking | ok | none
        self.address = dict.fromkeys(FAMILIES)
        self.place = None                 # the parsed answer of the address API
        self.warn = False                 # the VPN is shown as connected but hide.me's address API says "connected: false" (confirmed by a second look)
        self.retried = False              # the second look has been made (or asked for by the refresh button)
        self.simulated = False            # the test button is showing a made-up "connected: false" (warntest.py)
        self.answers = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)
        self.names, self.values = {}, {}
        self.flag = QLabel()
        self.flag.setFixedSize(*FLAG_SIZE)
        self.flag.hide()
        self.isp_label = ElideLabel()               # the provider (ISP) after the place, in grey; the eye hides it
        self.isp_label.setForegroundRole(QPalette.ColorRole.PlaceholderText)      # (always there, empty when there is no provider: it takes the spare room of the line)
        for row_id in ROWS:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            self.names[row_id] = QLabel()
            self.names[row_id].setForegroundRole(QPalette.ColorRole.PlaceholderText)
            self.values[row_id] = AddressLabel()
            self.values[row_id].clicked.connect(lambda r=row_id: self.copy(r))
            row.addWidget(self.names[row_id])
            if row_id == "place":
                row.addWidget(self.flag)
                row.setSpacing(6)
                row.insertSpacing(1, 2)
            if row_id == "place":
                row.addWidget(self.values[row_id])
                row.addWidget(self.isp_label, 1)
            else:
                row.addWidget(self.values[row_id], 1)
            if row_id == "v4":
                self.btn_refresh, self.btn_eye = GlyphButton("refresh"), GlyphButton("eye")
                self.btn_refresh.clicked.connect(self.refresh_now)
                self.btn_eye.clicked.connect(self.toggle_hidden)
                row.addWidget(self.btn_refresh)
                row.addWidget(self.btn_eye)
            outer.addLayout(row)
        row = QHBoxLayout()                          # the coordinates line (2.5): a fourth line that is not one of the lookups
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.coord_name = QLabel()
        self.coord_name.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.coord_value = AddressLabel()
        self.coord_value.clicked.connect(self.copy_coords)
        row.addWidget(self.coord_name)
        row.addWidget(self.coord_value, 1)
        self.btn_test = None
        if warntest.enabled():                       # the temporary test button (see warntest.py)
            self.btn_test = QToolButton()
            self.btn_test.setText("Test")
            self.btn_test.setAutoRaise(True)
            self.btn_test.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_test.setToolTip("Test: show the 'not through hide.me' warning (press again, or refresh, to go back)")
            self.btn_test.clicked.connect(self.simulate_warning)
            row.addWidget(self.btn_test)
        outer.addLayout(row)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(DELAY_MS)
        self.timer.timeout.connect(self.lookup)
        self.retry_timer = QTimer(self)
        self.retry_timer.setSingleShot(True)
        self.retry_timer.setInterval(RETRY_MS)
        self.retry_timer.timeout.connect(self.lookup)
        self.found.connect(self.got)
        self.setVisible(wanted(settings))
        self.retranslate()

    # ---- texts and painting --------------------------------------------------------------------------------
    def retranslate(self):
        which = "vpn" if self.connected else "real"
        keys = {"v4": "ip.v4_", "v6": "ip.v6_", "place": "ip.place_"}
        width = 0
        for row_id in ROWS:
            self.names[row_id].setText(t(keys[row_id] + which))
            for kind in ("vpn", "real"):        # the name column is as wide as the longest name, in any language
                width = max(width, self.names[row_id].fontMetrics().horizontalAdvance(t(keys[row_id] + kind)))
        self.coord_name.setText(t("ip.coords_" + which))
        for kind in ("vpn", "real"):
            width = max(width, self.coord_name.fontMetrics().horizontalAdvance(t("ip.coords_" + kind)))
        for row_id in ROWS:
            self.names[row_id].setMinimumWidth(width + 4)
        self.coord_name.setMinimumWidth(width + 4)
        self.btn_refresh.setToolTip(t("ip.refresh_tip"))
        self.btn_refresh.setAccessibleName(t("ip.refresh_tip"))
        self.render()

    def render(self):
        for row_id in ROWS:
            state, label = self.state[row_id], self.values[row_id]
            shown = state == "ok"
            warn = shown and row_id == "place" and self.warn
            if shown:
                text = MASK[row_id] if self.hidden else (self.place["place"] if row_id == "place" else self.address[row_id])
                if warn:
                    text += f"  ({t('ip.warn_short')})"
            else:
                text = {"checking": t("ip.checking"), "none": t("ip.none")}.get(state, "")
            label.setText(text)
            label.setForegroundRole(QPalette.ColorRole.Text if shown else QPalette.ColorRole.PlaceholderText)
            amber = QPalette()                      # only the text colour is ours; the rest follows the theme
            amber.setColor(QPalette.ColorRole.Text, WARN_COLOR)
            label.setPalette(amber if warn else QPalette())
            copyable = shown and not self.hidden
            label.setCursor(Qt.CursorShape.PointingHandCursor if copyable else Qt.CursorShape.ArrowCursor)
            tip = self.tip_for(row_id)
            label.setToolTip(tip)
            if row_id == "place":
                self.names[row_id].setToolTip(tip)
                self.flag.setToolTip(tip)
                self.isp_label.setToolTip(tip)
        isp = self.place["isp"] if self.state["place"] == "ok" and not self.hidden and self.place else ""
        self.isp_label.set_full(f"\u00b7  {isp}" if isp else "")
        pixmap = None
        if self.state["place"] == "ok" and not self.hidden:     # a hidden place has no flag: it would tell the country
            pixmap = flag_pixmap(flag_code(self.place["country"]), *FLAG_SIZE) if self.place["country"] else None
        if pixmap is not None:
            self.flag.setPixmap(pixmap)
        self.flag.setVisible(pixmap is not None)
        text, copyable = coordline.line_text(self.state["place"], self.place, self.hidden)
        self.coord_value.setText(text)
        self.coord_value.setForegroundRole(QPalette.ColorRole.Text if copyable else QPalette.ColorRole.PlaceholderText)
        self.coord_value.setCursor(Qt.CursorShape.PointingHandCursor if copyable else Qt.CursorShape.ArrowCursor)
        self.coord_value.setToolTip(t("ip.coords_tip") if copyable else "")
        self.coord_name.setToolTip(self.coord_value.toolTip())
        self.btn_eye.set_kind("eye_off" if self.hidden else "eye")
        tip = t("ip.show_tip") if self.hidden else t("ip.hide_tip")
        self.btn_eye.setToolTip(tip)
        self.btn_eye.setAccessibleName(tip)

    def tip_for(self, row_id):
        """The tooltip of a line: for the place the warning (if any), the provider (ISP), and how to copy it. The provider is
        hidden with the addresses (the eye); the warning is no secret."""
        shown = self.state[row_id] == "ok"
        lines = []
        if shown and row_id == "place" and self.warn:
            lines.append(t("ip.warn_tip"))
        if shown and not self.hidden:
            if row_id == "place" and self.place["isp"]:
                lines.append(t("ip.isp", isp=self.place["isp"]))
            lines.append(t("ip.copy_tip"))
        return "\n".join(lines)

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
        self.simulated = False
        self.gen += 1
        self.pending = 0
        self.timer.stop()
        self.retry_timer.stop()
        self.warn = self.retried = False
        if not wanted(self.settings):
            self.placeChanged.emit()
            return
        for row_id in ROWS:
            self.state[row_id] = "checking"
        self.address, self.place = dict.fromkeys(FAMILIES), None
        self.retranslate()
        self.timer.start()
        self.placeChanged.emit()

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
            self.retry_timer.stop()
            self.warn = self.retried = False
            self.placeChanged.emit()

    # ---- the lookup --------------------------------------------------------------------------------------------
    def lookup(self):
        if not wanted(self.settings):
            return
        if self.simulated:                # a real lookup (refresh button, a connect, a disconnect) ends the test
            self.simulated = False
            self.connected = bool(self.known)
            self.warn = self.retried = False
            self.retranslate()
        self.gen += 1
        self.pending = len(ROWS)
        self.answers = {}
        for row_id in ROWS:
            self.state[row_id] = "checking"
        self.render()
        self.placeChanged.emit()
        for row_id, url in (("v4", config.IP_V4_URL), ("v6", config.IP_V6_URL), ("place", config.IP_PLACE_URL)):
            threading.Thread(target=self.work, args=(self.gen, row_id, url), daemon=True).start()

    def work(self, gen, row_id, url):
        """In a background thread."""
        answer = fetch_place(url) if row_id == "place" else fetch_address(url, row_id)
        try:
            self.found.emit(gen, row_id, answer)
        except RuntimeError:        # the window is already gone
            pass

    def got(self, gen, row_id, answer):
        if gen != self.gen:
            return
        self.answers[row_id] = answer
        self.pending -= 1
        if row_id == "place":
            self.place = answer
        else:
            self.address[row_id] = answer
        if answer:
            self.state[row_id] = "ok"           # a missing answer stays "checking" until the last one is in (a fall-back may fill it)
        if self.pending == 0:
            self.finish()
        else:
            self.render()

    def finish(self):
        """All three answers are in. An address that its own service did not give is taken from the address API when
        that saw an address of the same kind."""
        seen = parse_address((self.place or {}).get("ip"), "v4") or parse_address((self.place or {}).get("ip"), "v6")
        for fam in FAMILIES:
            if not self.address[fam] and seen and parse_address(seen, fam):
                self.address[fam] = seen
            self.state[fam] = "ok" if self.address[fam] else "none"
        self.state["place"] = "ok" if self.place else "none"
        self.update_warning()
        self.render()
        self.placeChanged.emit()
        logfile.event("ip", "IP address check (" + ("VPN connected" if self.connected else "not connected") + "): "
                      + ", ".join(f"IP{fam} " + ("found" if self.address[fam] else "not available") for fam in FAMILIES)
                      + ", place " + ("found" if self.place else "not available"))

    def update_warning(self):
        """The VPN is shown as connected but the address API says "connected: false": hide.me does not see this connection.
        Two seconds after Start that is normal (the routes are not up yet), so the first such answer only starts a second look;
        the warning shows when the second one says the same (or when the refresh button asked for the look)."""
        bad = bool(self.connected and self.place and self.place.get("connected") is False)
        if bad and not self.retried:
            self.retried, self.warn = True, False
            self.retry_timer.start()
            return
        if not bad:
            self.retried = False
        was, self.warn = self.warn, bad
        if bad and not was:
            logfile.warn("ip", "hide.me's address check does not see the connection as hide.me, although the VPN is shown as connected")

    def refresh_now(self):
        if self.pending:
            return
        self.timer.stop()
        self.retry_timer.stop()
        self.retried = True               # the person asked: no more waiting before a warning
        self.lookup()

    def map_state(self):
        """What the map under the globe may show: (status, place). status is "off" (the block is switched off in Settings),
        "hidden" (the eye button: a map would tell the place), "checking", "none" (no answer) or "ok" (place is the answer)."""
        if not wanted(self.settings):
            return "off", None
        if self.hidden:
            return "hidden", None
        state = self.state["place"]
        return (state if state in ("checking", "none", "ok") else "checking"), (self.place if state == "ok" else None)

    # ---- the buttons and the click on an address ---------------------------------------------------------------
    def toggle_hidden(self):
        self.hidden = not self.hidden
        self.settings.setValue(HIDE_KEY, self.hidden)
        self.render()
        self.placeChanged.emit()

    def copy(self, row_id):
        if self.state[row_id] != "ok" or self.hidden:
            return
        QApplication.clipboard().setText(self.place["place"] if row_id == "place" else self.address[row_id])
        QToolTip.showText(self.values[row_id].mapToGlobal(self.values[row_id].rect().center()), t("ip.copied"), self.values[row_id])

    def copy_coords(self):
        """A click on the coordinates: the two numbers only (\"44.8125, 20.4612\") go to the clipboard."""
        text = coordline.clipboard_text(self.place) if self.state["place"] == "ok" and not self.hidden else ""
        if not text:
            return
        QApplication.clipboard().setText(text)
        QToolTip.showText(self.coord_value.mapToGlobal(self.coord_value.rect().center()), t("ip.copied"), self.coord_value)

    def simulate_warning(self):
        """TEST (warntest.py): act as if the VPN were connected and hide.me's address API had said \"connected: false\", so that
        the amber warning can be seen. A second press goes back to the real data; so does a real lookup."""
        if self.simulated:
            self.restart()
            return
        if not wanted(self.settings):
            return
        self.timer.stop()
        self.retry_timer.stop()
        self.gen += 1                     # an answer still on its way is dropped
        self.pending = 0
        self.simulated = True
        self.connected = True
        self.place = warntest.fake_answer(self.place)
        self.state["place"] = "ok"
        self.retried = True
        self.warn = True
        self.retranslate()                # (it draws too)
        self.placeChanged.emit()
        logfile.event("ip", "TEST: the not-through-hide.me warning is shown on purpose (test button)")
