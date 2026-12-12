#!/usr/bin/python3
"""hide.me VPN GUI

A small Qt front-end for the systemd units installed by the hide.me Linux CLI
client (hide.me@<location>.service).

Built by MantaRay2K with Claude AI assist. License: GPL-3.0.

    python3 hideme-vpn-gui.py              run the app
    python3 hideme-vpn-gui.py --install    add it to the application menu
    python3 hideme-vpn-gui.py --uninstall  remove it again
    python3 hideme-vpn-gui.py --version    print the version

Requires PyQt6:  sudo dnf install python3-pyqt6
(The AppImage build bundles Python and PyQt6, so it needs nothing.)
"""

import base64
import glob
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

__version__ = "1.0"
APP_ID = "hideme-vpn-gui"
APP_TITLE = "hide.me VPN GUI"
CREDIT = "Built by MantaRay2K with Claude AI assist"
LICENSE_NAME = "GPL-3.0"
UNIT_DIR = Path("/etc/systemd/system")
CACHE_FILE = Path.home() / ".cache" / APP_ID / "locations.json"
API_URL = "https://api.hide.me/v1/network/free/en"
ICON_FILE = Path(__file__).with_name(f"{APP_ID}.png")  # present in the AppImage/Flatpak
FLATPAK_ID = os.environ.get("FLATPAK_ID")               # set inside a Flatpak sandbox
IN_FLATPAK = Path("/.flatpak-info").exists()
# Inside a Flatpak the sandbox cannot see the host's systemd or polkit, so
# host commands go through flatpak-spawn (needs --talk-name=org.freedesktop.Flatpak).
HOST = ["flatpak-spawn", "--host"] if IN_FLATPAK else []

# --------------------------------------------------------------------------
# Locations: short code used after "hide.me@"  ->  display name.
# Built from public data on hide.me's network (57 countries). Use the
# "Update list" button to refresh it from hide.me, or edit it by hand.
# --------------------------------------------------------------------------
COUNTRIES = {
    "al": "Albania", "ar": "Argentina", "au": "Australia", "at": "Austria",
    "bd": "Bangladesh", "be": "Belgium", "br": "Brazil", "bg": "Bulgaria",
    "kh": "Cambodia", "ca": "Canada", "cl": "Chile", "co": "Colombia",
    "hr": "Croatia", "cz": "Czechia", "dk": "Denmark", "eg": "Egypt",
    "fi": "Finland", "fr": "France", "de": "Germany", "gr": "Greece",
    "hk": "Hong Kong", "hu": "Hungary", "is": "Iceland", "id": "Indonesia",
    "ie": "Ireland", "it": "Italy", "jp": "Japan", "lt": "Lithuania",
    "lu": "Luxembourg", "my": "Malaysia", "mx": "Mexico", "md": "Moldova",
    "nl": "Netherlands", "nz": "New Zealand", "no": "Norway", "pe": "Peru",
    "ph": "Philippines", "pl": "Poland", "pt": "Portugal", "ro": "Romania",
    "sa": "Saudi Arabia", "rs": "Serbia", "sg": "Singapore", "sk": "Slovakia",
    "za": "South Africa", "kr": "South Korea", "es": "Spain", "se": "Sweden",
    "ch": "Switzerland", "tw": "Taiwan", "th": "Thailand", "tr": "Turkey",
    "ua": "Ukraine", "ae": "United Arab Emirates", "uk": "United Kingdom",
    "us": "United States", "vn": "Vietnam",
}
FLAG_ISO = {"uk": "gb"}  # hide.me says "uk", flags use ISO "gb"

CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
HOST_RE = re.compile(r"^(?:free-)?([a-z]{2})(?:-v[46])?\.hideservers\.net$", re.I)

START_SINGLE = r"""
for u in $(systemctl list-units 'hide.me@*' --plain --no-legend --no-pager | awk '$3=="active"||$3=="activating"{print $1}'); do
  [ "$u" = "@UNIT@" ] || systemctl stop "$u"
done
systemctl start @UNIT@
"""
ENABLE_SINGLE = r"""
for u in $(find @DIR@ -mindepth 2 -maxdepth 2 -name 'hide.me@?*.service' -printf '%f\n' | sort -u); do
  [ "$u" = "@UNIT@" ] || systemctl disable "$u"
done
systemctl enable @UNIT@
"""

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=hide.me VPN
GenericName=VPN Control
Comment=Start, stop and enable hide.me VPN locations
Exec="{exec}"
Icon={icon}
Terminal=false
Categories=Network;Security;
StartupWMClass={app_id}
"""


def clean_env():
    """Environment for system tools (systemctl, pkexec, ...): drop anything an
    AppImage/bundled Python may have set that could confuse host binaries."""
    env = dict(os.environ)
    for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH"):
        env.pop(key, None)
    return env


def desktop_file_installed():
    """True if hideme-vpn-gui.desktop is in a standard applications folder."""
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    roots = [data_home] + [Path(d) for d in data_dirs.split(":") if d]
    return any((r / "applications" / f"{APP_ID}.desktop").is_file() for r in roots)


# --------------------------------------------------------------------------
# Install / uninstall launcher (runs before Qt is imported)
# --------------------------------------------------------------------------
def install_launcher():
    if IN_FLATPAK:
        print("Not needed: the Flatpak installs its own menu entry.")
        return
    home = Path.home()
    bin_dir = home / ".local" / "bin"
    app_dir = home / ".local" / "share" / "applications"
    icon_dir = home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    for d in (bin_dir, app_dir):
        d.mkdir(parents=True, exist_ok=True)

    appimage = os.environ.get("APPIMAGE")  # set by the AppImage runtime
    if appimage:
        source, target = Path(appimage), bin_dir / f"{APP_ID}.AppImage"
    else:
        source, target = Path(__file__).resolve(), bin_dir / APP_ID
    if source.resolve() != target.resolve():
        shutil.copy2(source, target)
    target.chmod(0o755)

    icon = "network-vpn"
    if ICON_FILE.exists():
        icon_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ICON_FILE, icon_dir / f"{APP_ID}.png")
        icon = APP_ID
    (app_dir / f"{APP_ID}.desktop").write_text(
        DESKTOP_ENTRY.format(exec=target, app_id=APP_ID, icon=icon)
    )
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(app_dir)], check=False, env=clean_env())
    print(f"Installed. Look for “hide.me VPN” in your application menu.\n  {target}")


def uninstall_launcher():
    home = Path.home()
    for p in (
        home / ".local" / "bin" / APP_ID,
        home / ".local" / "bin" / f"{APP_ID}.AppImage",
        home / ".local" / "share" / "applications" / f"{APP_ID}.desktop",
        home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
    ):
        p.unlink(missing_ok=True)
    print("Removed.")


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] in ("--version", "-V"):
        print(f"{APP_TITLE} {__version__}")
        sys.exit(0)
    if sys.argv[1] == "--install":
        install_launcher()
        sys.exit(0)
    if sys.argv[1] == "--uninstall":
        uninstall_launcher()
        sys.exit(0)

try:
    from PyQt6.QtCore import (
        QEvent, QObject, QPoint, QPointF, QProcess, QProcessEnvironment, QRect, QRectF,
        QSettings, QSize, Qt, QTimer, pyqtSignal,
    )
    from PyQt6.QtGui import (
        QAction, QActionGroup, QBrush, QColor, QFont, QGuiApplication, QIcon, QPainter,
        QPainterPath, QPalette, QPen, QPixmap,
    )
    from PyQt6.QtWidgets import (
        QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget,
    )
except ImportError:
    sys.exit("PyQt6 is not installed. Install it with:\n  sudo dnf install python3-pyqt6")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def app_icon():
    if ICON_FILE.exists():
        return QIcon(str(ICON_FILE))
    return QIcon.fromTheme("network-vpn")


def name_of(code):
    return COUNTRIES.get(code, code.upper())


def unit_of(code):
    return f"hide.me@{code}.service"


def flag_emoji(code):
    iso = FLAG_ISO.get(code, code)
    if len(iso) == 2 and iso.isalpha():
        return "".join(chr(0x1F1E6 + ord(c) - ord("a")) for c in iso.lower())
    return "🏳"


def flag_pixmap(code, w=36, h=27):
    """Rounded flag image from the embedded PNGs, or None if there isn't one."""
    data = FLAG_PNG_B64.get(code)
    if not data:
        return None
    src = QPixmap()
    if not src.loadFromData(base64.b64decode(data), "PNG"):
        return None
    dpr = 2
    pm = QPixmap(w * dpr, h * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 3 if w >= 30 else 2, 3 if w >= 30 else 2)
    p.setClipPath(path)
    p.drawPixmap(QRectF(0, 0, w, h), src, QRectF(src.rect()))
    p.setClipping(False)
    p.setPen(QPen(QColor(0, 0, 0, 60), 1))
    p.drawPath(path)
    p.end()
    return pm


def make_flag_icon(code):
    """List icon: the embedded flag, or (for unknown codes) the system emoji font."""
    pm = flag_pixmap(code)
    if pm:
        return QIcon(pm)
    w, h, dpr = 36, 28, 2
    pm = QPixmap(w * dpr, h * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    font = QFont()
    font.setFamilies(["Noto Color Emoji", "Twemoji", "Apple Color Emoji", "Emoji One"])
    font.setPixelSize(24)
    p.setFont(font)
    p.drawText(QRect(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, flag_emoji(code))
    p.end()
    return QIcon(pm)


def lock_pixmap(closed, color, size=20, dpr=2):
    """A padlock: closed (secured) or open (not secured), drawn in `color`."""
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    shackle = QPainterPath()
    if closed:
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 6.2)
        shackle.arcTo(QRectF(6.8, 3.0, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 9.5)
    else:  # lifted, with the right leg free
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 4.0)
        shackle.arcTo(QRectF(6.8, 0.8, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 5.6)
    pen = QPen(color, 2.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shackle)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(4.0, 9.0, 12.0, 9.0), 2.2, 2.2)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)  # punch the keyhole
    p.drawEllipse(QPointF(10, 12.5), 1.5, 1.5)
    p.drawRect(QRectF(9.4, 12.8, 1.2, 2.8))
    p.end()
    return pm


def active_locations():
    """Codes of hide.me@<code> units that are active/activating right now."""
    try:
        out = subprocess.run(
            HOST + ["systemctl", "list-units", "hide.me@*", "--plain", "--no-legend", "--no-pager"],
            capture_output=True, text=True, timeout=5, env=clean_env(),
        ).stdout
    except Exception:
        return set()
    found = set()
    for line in out.splitlines():
        parts = line.split(None, 4)
        m = re.match(r"^hide\.me@([a-z0-9-]+)\.service$", parts[0]) if parts else None
        if m and len(parts) > 2 and parts[2] in ("active", "activating", "reloading"):
            found.add(m.group(1))
    return found


def enabled_locations():
    """Codes of hide.me@<code> units enabled at boot (symlinks in *.wants)."""
    if IN_FLATPAK:  # the sandbox has its own /etc, so ask the host
        try:
            out = subprocess.run(
                HOST + ["find", str(UNIT_DIR), "-mindepth", "2", "-maxdepth", "2",
                        "-name", "hide.me@?*.service", "-printf", "%f\\n"],
                capture_output=True, text=True, timeout=5, env=clean_env(),
            ).stdout
        except Exception:
            return set()
        names = out.splitlines()
    else:
        names = [Path(p).name for p in glob.glob(str(UNIT_DIR / "*.wants" / "hide.me@*.service"))]
    found = set()
    for name in names:
        m = re.match(r"^hide\.me@([a-z0-9-]+)\.service$", name)
        if m:
            found.add(m.group(1))
    return found


def find_codes(node, out=None):
    """Collect <cc>-v4.hideservers.net style hostnames from any JSON shape."""
    out = set() if out is None else out
    if isinstance(node, str):
        m = HOST_RE.match(node.strip())
        if m:
            out.add(m.group(1).lower())
    elif isinstance(node, dict):
        for k, v in node.items():
            find_codes(k, out)
            find_codes(v, out)
    elif isinstance(node, list):
        for v in node:
            find_codes(v, out)
    return out


def load_codes():
    try:
        codes = json.loads(CACHE_FILE.read_text())
        codes = [c for c in codes if isinstance(c, str) and CODE_RE.match(c)]
        if len(codes) >= 15:
            return codes
    except Exception:
        pass
    return list(COUNTRIES)


# --------------------------------------------------------------------------
# Appearance: Light / Dark / System
# --------------------------------------------------------------------------
# Ask the desktop (xdg-desktop-portal) whether it prefers a dark or light look.
# 1 = dark, 2 = light, 0 = no preference.
PORTAL_QUERIES = [
    ["busctl", "--user", "--timeout=2", "call", "org.freedesktop.portal.Desktop",
     "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", method,
     "ss", "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
] + [
    ["gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.portal.Desktop",
     "--object-path", "/org/freedesktop/portal/desktop",
     "--method", f"org.freedesktop.portal.Settings.{method}",
     "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
]


def portal_scheme():
    for cmd in PORTAL_QUERIES:
        if not shutil.which(cmd[0]):
            continue
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=3,
                                 env=clean_env()).stdout
        except Exception:
            continue
        m = re.search(r"(?:\bu|uint32)\s+(\d)\b", out)
        if m:
            return {"1": "dark", "2": "light"}.get(m.group(1))
    return None


def system_scheme():
    """'dark', 'light' or None (unknown): Qt's own idea first, then the portal."""
    try:
        cs = QGuiApplication.styleHints().colorScheme()
        if cs == Qt.ColorScheme.Dark:
            return "dark"
        if cs == Qt.ColorScheme.Light:
            return "light"
    except AttributeError:  # older Qt
        pass
    return portal_scheme()


def _make_palette(colors, disabled_text):
    pal, role = QPalette(), QPalette.ColorRole
    for name, value in colors.items():
        pal.setColor(getattr(role, name), QColor(value))
    for name in ("WindowText", "Text", "ButtonText"):
        pal.setColor(QPalette.ColorGroup.Disabled, getattr(role, name), QColor(disabled_text))
    return pal


def light_palette():
    return _make_palette({
        "Window": "#efefef", "WindowText": "#1f1f1f", "Base": "#ffffff", "AlternateBase": "#f6f6f6",
        "Text": "#1f1f1f", "Button": "#efefef", "ButtonText": "#1f1f1f", "ToolTipBase": "#ffffdc",
        "ToolTipText": "#000000", "Highlight": "#308cc6", "HighlightedText": "#ffffff",
        "PlaceholderText": "#707070", "Link": "#1a5fb4", "BrightText": "#ffffff",
        "Light": "#ffffff", "Midlight": "#cacaca", "Mid": "#b8b8b8", "Dark": "#9f9f9f",
        "Shadow": "#767676",
    }, "#9a9a9a")


def dark_palette():
    return _make_palette({
        "Window": "#2b2d31", "WindowText": "#e6e6e6", "Base": "#1e1f22", "AlternateBase": "#26282c",
        "Text": "#e6e6e6", "Button": "#383a40", "ButtonText": "#e6e6e6", "ToolTipBase": "#383a40",
        "ToolTipText": "#e6e6e6", "Highlight": "#2a6df4", "HighlightedText": "#ffffff",
        "PlaceholderText": "#8a8d93", "Link": "#6ea8ff", "BrightText": "#ffffff",
        "Light": "#4a4d54", "Midlight": "#41444a", "Mid": "#2f3136", "Dark": "#1a1b1e",
        "Shadow": "#000000",
    }, "#7a7d83")


def appearance_icon(mode, color):
    """Sun (light), crescent moon (dark) or half-filled circle (system), in `color`."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    c = QPointF(10, 10)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if mode == "light":
        p.setPen(pen)
        p.drawEllipse(c, 3.6, 3.6)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(10 + 6.2 * math.cos(a), 10 + 6.2 * math.sin(a)),
                       QPointF(10 + 8.6 * math.cos(a), 10 + 8.6 * math.sin(a)))
    elif mode == "dark":
        moon = QPainterPath()
        moon.addEllipse(c, 7.2, 7.2)
        bite = QPainterPath()
        bite.addEllipse(QPointF(13.4, 7.4), 6.2, 6.2)
        p.fillPath(moon.subtracted(bite), color)
    else:  # system
        p.setPen(pen)
        p.drawEllipse(c, 7, 7)
        half = QPainterPath()
        half.moveTo(10, 3)
        half.arcTo(QRectF(3, 3, 14, 14), 90, 180)
        half.closeSubpath()
        p.fillPath(half, color)
    p.end()
    return QIcon(pm)


class Appearance:
    """Applies Light / Dark / System and remembers the choice.

    Light and Dark use Qt's Fusion style with our own palettes. System follows
    the desktop: with a native Qt style (e.g. Breeze) it simply restores it;
    with plain Fusion (AppImage/Flatpak) it picks light or dark from the
    desktop's preference."""

    MODES = ("light", "dark", "system")

    def __init__(self, app):
        self.app = app
        self.native_style = app.style().objectName()
        self.native_palette = QPalette(app.palette())
        self.settings = QSettings(APP_ID, APP_ID)
        saved = self.settings.value("appearance", "system")
        self.mode = saved if saved in self.MODES else "system"
        self._applied = None

    def set_mode(self, mode):
        self.mode = mode
        self.settings.setValue("appearance", mode)
        self.apply()

    def apply(self):
        native = self.mode == "system" and self.native_style.lower() != "fusion"
        key = ("native",) if native else ("fusion", self.mode if self.mode != "system"
                                          else (system_scheme() or "light"))
        if key == self._applied:
            return
        self._applied = key
        if native:
            if not self.app.setStyle(self.native_style):
                self.app.setStyle("Fusion")
            self.app.setPalette(self.native_palette)
        else:
            if self.app.style().objectName().lower() != "fusion":
                self.app.setStyle("Fusion")
            self.app.setPalette(dark_palette() if key[1] == "dark" else light_palette())


class Fetcher(QObject):
    done = pyqtSignal(list, str)  # codes, error message

    def start(self):
        def work():
            try:
                req = urllib.request.Request(API_URL, headers={"User-Agent": APP_ID})
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = json.load(r)
                codes = sorted(find_codes(data))
                self.done.emit(codes, "" if codes else "no locations found in the response")
            except Exception as e:  # network, JSON, ...
                self.done.emit([], str(e))

        threading.Thread(target=work, daemon=True).start()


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
        for _ in range(2):
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(self.SPACING)
            outer.addWidget(row)
            self.rows.append(row)
        self._text = ""

    def text(self):
        return self._text

    @staticmethod
    def _parts(prefix, codes):
        parts = [prefix]
        for i, code in enumerate(codes):
            parts.append(("flag", code))
            parts.append(f"{name_of(code)} ({code})" + ("," if i < len(codes) - 1 else ""))
        return parts

    def _fill(self, index, icon, parts, indent=False, prefix=False):
        row = self.rows[index]
        lay = row.layout()
        while lay.count():
            item = lay.takeAt(0)
            old = item.widget()
            if old is not None:  # detach right away so nothing stale lingers on screen
                old.hide()
                old.setParent(None)
                old.deleteLater()
        if indent:
            lay.addSpacing(self.ICON + self.SPACING)  # line up with the text above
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
                    fm = self.fontMetrics()
                    lab.setMinimumWidth(max(fm.horizontalAdvance("Connected:"),
                                            fm.horizontalAdvance("Starts at boot:")))
            lay.addWidget(lab)
        lay.addStretch(1)
        row.setVisible(icon is not None or bool(parts))

    def show_text(self, text):
        self._fill(0, None, [text])
        self._fill(1, None, [])
        self._text = text

    def set_state(self, active, enabled, green, red):
        by_name = lambda codes: sorted(codes, key=name_of)
        label = lambda codes: ", ".join(f"{name_of(c)} ({c})" for c in by_name(codes))
        if active:
            self._fill(0, lock_pixmap(True, green), self._parts("Connected:", by_name(active)), prefix=True)
            lines = ["Connected: " + label(active)]
        else:
            self._fill(0, lock_pixmap(False, red), ["Not connected"])
            lines = ["Not connected"]
        if enabled:
            self._fill(1, None, self._parts("Starts at boot:", by_name(enabled)), indent=True, prefix=True)
            lines.append("Starts at boot: " + label(enabled))
        else:
            self._fill(1, None, [])
        self._text = "\n".join(lines)


class Window(QWidget):
    def __init__(self, appearance=None):
        super().__init__()
        self.appearance = appearance or Appearance(QApplication.instance())
        self.appearance.apply()
        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.setWindowIcon(app_icon())
        self.resize(460, 700)

        self.codes = load_codes()
        self.icons = {}
        self.active, self.enabled = set(), set()
        self.proc = None
        self.busy = False
        self.fetcher = Fetcher()
        self.fetcher.done.connect(self.on_list_fetched)

        root = QVBoxLayout(self)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search country or code…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.apply_filter)

        self.theme_btn = QToolButton()
        self.theme_btn.setIconSize(QSize(20, 20))
        self.theme_btn.setFixedSize(self.search.sizeHint().height(), self.search.sizeHint().height())
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setAccessibleName("Appearance")
        self.theme_btn.clicked.connect(self.show_appearance_menu)

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.search, 1)
        top.addWidget(self.theme_btn)
        root.addLayout(top)

        self.listw = QListWidget()
        self.listw.setIconSize(QSize(36, 28))
        self.listw.setUniformItemSizes(True)
        self.listw.currentItemChanged.connect(self.update_buttons)
        root.addWidget(self.listw, 1)

        self.status = StatusPanel()
        root.addWidget(self.status)

        grid = QGridLayout()
        self.btn_start = QPushButton("Start")
        self.btn_stop = QPushButton("Stop")
        self.btn_enable = QPushButton("Enable at boot")
        self.btn_disable = QPushButton("Disable at boot")
        grid.addWidget(self.btn_start, 0, 0)
        grid.addWidget(self.btn_stop, 0, 1)
        grid.addWidget(self.btn_enable, 1, 0)
        grid.addWidget(self.btn_disable, 1, 1)
        root.addLayout(grid)
        self.btn_start.clicked.connect(self.do_start)
        self.btn_stop.clicked.connect(self.do_stop)
        self.btn_enable.clicked.connect(self.do_enable)
        self.btn_disable.clicked.connect(self.do_disable)

        self.single = QCheckBox("Only one location at a time")
        self.single.setChecked(True)
        self.single.setToolTip(
            "Start: stops any other running hide.me location first.\n"
            "Enable: disables any other location that starts at boot."
        )
        root.addWidget(self.single)

        self.btn_update = QPushButton("Update list from hide.me")
        self.btn_update.clicked.connect(self.do_update_list)
        root.addWidget(self.btn_update)

        self.logw = QPlainTextEdit()
        self.logw.setReadOnly(True)
        self.logw.setMaximumHeight(120)
        root.addWidget(self.logw)

        # footer / status bar: version, credit, license
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(line)
        foot = QHBoxLayout()
        foot.setContentsMargins(2, 0, 2, 0)
        small = self.font()
        if small.pointSizeF() > 0:
            small.setPointSizeF(max(7.0, small.pointSizeF() - 1.5))
        left, mid, right = QLabel(f"v{__version__}"), QLabel(CREDIT), QLabel(LICENSE_NAME)
        mid.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for lab in (left, mid, right):
            lab.setFont(small)
            lab.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        mid.setToolTip(f"{APP_TITLE} v{__version__}: unofficial, not affiliated with hide.me")
        foot.addWidget(left, 1)
        foot.addWidget(mid, 3)
        foot.addWidget(right, 1)
        root.addLayout(foot)

        self.fill_list()
        self.refresh_state(force=True, select=True)
        self.update_buttons()
        self.update_theme_button()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_state)
        self.timer.start(4000)

        # In "System" mode, notice when the desktop switches between light and dark.
        self.theme_timer = QTimer(self)
        self.theme_timer.timeout.connect(self.appearance.apply)
        self.theme_timer.start(8000)
        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(
                lambda *_: self.appearance.apply())
        except AttributeError:
            pass

    # ---- appearance --------------------------------------------------------
    def update_theme_button(self):
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        self.theme_btn.setIcon(appearance_icon(self.appearance.mode, color))
        self.theme_btn.setToolTip(f"Appearance: {self.appearance.mode.capitalize()}")

    def show_appearance_menu(self):
        menu = QMenu(self)
        group = QActionGroup(menu)
        group.setExclusive(True)
        color = self.palette().color(QPalette.ColorRole.WindowText)
        for mode in Appearance.MODES:
            act = QAction(appearance_icon(mode, color), mode.capitalize(), menu)
            act.setCheckable(True)
            act.setChecked(mode == self.appearance.mode)
            act.triggered.connect(lambda _checked=False, m=mode: self.set_appearance(m))
            group.addAction(act)
            menu.addAction(act)
        x = self.theme_btn.width() - menu.sizeHint().width()
        menu.exec(self.theme_btn.mapToGlobal(QPoint(x, self.theme_btn.height())))

    def set_appearance(self, mode):
        self.appearance.set_mode(mode)
        self.update_theme_button()
        self.paint_items()

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            if hasattr(self, "theme_btn") and hasattr(self, "listw") and hasattr(self, "status"):
                self.update_theme_button()
                self.paint_items()
                self.update_status()
        super().changeEvent(event)

    # ---- list ------------------------------------------------------------
    def icon_for(self, code):
        if code not in self.icons:
            self.icons[code] = make_flag_icon(code)
        return self.icons[code]

    def current_code(self):
        it = self.listw.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def fill_list(self):
        keep = self.current_code()
        self.listw.clear()
        for code in sorted(self.codes, key=lambda c: name_of(c).lower()):
            it = QListWidgetItem(self.icon_for(code), "")
            it.setData(Qt.ItemDataRole.UserRole, code)
            self.listw.addItem(it)
        self.paint_items()
        self.apply_filter()
        if keep:
            self.select_code(keep)

    def select_code(self, code):
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                self.listw.setCurrentItem(it)
                self.listw.scrollToItem(it)
                return

    def paint_items(self):
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            tags = []
            if code in self.active:
                tags.append("connected")
            if code in self.enabled:
                tags.append("starts at boot")
            text = f"{name_of(code)}   ({code})"
            if tags:
                text += "   — " + ", ".join(tags)
            it.setText(text)
            f = it.font()
            f.setBold(code in self.active)
            it.setFont(f)
            dark_bg = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
            green = QColor("#4cc37a") if dark_bg else QColor("#2e9e4f")
            it.setForeground(QBrush(green) if code in self.active else QBrush())

    def apply_filter(self):
        q = self.search.text().strip().lower()
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            it.setHidden(bool(q) and q not in code and q not in name_of(code).lower())

    # ---- state -----------------------------------------------------------
    def lock_colors(self):
        """(connected green, not-connected red), readable on the current background."""
        dark = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
        return (QColor("#4cc37a"), QColor("#ff6b6b")) if dark else (QColor("#2e9e4f"), QColor("#d03a3a"))

    def update_status(self):
        if self.busy:
            return
        green, red = self.lock_colors()
        self.status.set_state(self.active, self.enabled, green, red)

    def refresh_state(self, force=False, select=False):
        if self.busy:
            return
        active, enabled = active_locations(), enabled_locations()
        if force or (active, enabled) != (self.active, self.enabled):
            self.active, self.enabled = active, enabled
            self.paint_items()
            self.update_status()
        if select and self.listw.currentItem() is None:
            for pool in (self.active, self.enabled):
                for code in sorted(pool):
                    self.select_code(code)
                    if self.current_code():
                        return

    def update_buttons(self, *_):
        code = self.current_code()
        for b in (self.btn_start, self.btn_stop, self.btn_enable, self.btn_disable):
            b.setEnabled(bool(code) and not self.busy)
        if code:
            u = unit_of(code)
            self.btn_start.setToolTip(f"systemctl start {u}")
            self.btn_stop.setToolTip(f"systemctl stop {u}")
            self.btn_enable.setToolTip(f"systemctl enable {u}")
            self.btn_disable.setToolTip(f"systemctl disable {u}")

    def set_busy(self, busy):
        self.busy = busy
        self.btn_update.setEnabled(not busy)
        self.update_buttons()
        if busy:
            self.status.show_text("Working… (connecting can take a few seconds)")

    # ---- actions ---------------------------------------------------------
    def log(self, text):
        self.logw.appendPlainText(text)

    def do_start(self):
        code = self.current_code()
        if not code:
            return
        u = unit_of(code)
        if self.single.isChecked():
            script = START_SINGLE.replace("@UNIT@", u)
            self.run(["/bin/sh", "-c", script], f"start {u} (stopping other locations first)", u)
        else:
            self.run(["systemctl", "start", u], f"systemctl start {u}", u)

    def do_stop(self):
        code = self.current_code()
        if code:
            u = unit_of(code)
            self.run(["systemctl", "stop", u], f"systemctl stop {u}")

    def do_enable(self):
        code = self.current_code()
        if not code:
            return
        u = unit_of(code)
        if self.single.isChecked():
            script = ENABLE_SINGLE.replace("@UNIT@", u).replace("@DIR@", shlex.quote(str(UNIT_DIR)))
            self.run(["/bin/sh", "-c", script], f"enable {u} (disabling other locations first)")
        else:
            self.run(["systemctl", "enable", u], f"systemctl enable {u}")

    def do_disable(self):
        code = self.current_code()
        if code:
            u = unit_of(code)
            self.run(["systemctl", "disable", u], f"systemctl disable {u}")

    def run(self, args, title, start_unit=None):
        if self.proc:
            return
        self.log(f"$ {title}")
        self.set_busy(True)
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment()
        for k, v in clean_env().items():
            env.insert(k, v)
        p.setProcessEnvironment(env)
        p.finished.connect(lambda code, _st: self.on_finished(code, start_unit))
        p.errorOccurred.connect(self.on_process_error)
        self.proc = p
        if IN_FLATPAK:
            p.start("flatpak-spawn", ["--host", "pkexec", *args])
        else:
            p.start("pkexec", args)

    def on_process_error(self, err):
        if err == QProcess.ProcessError.FailedToStart:
            self.log("✗ Could not run pkexec (is polkit installed?)" + (" via flatpak-spawn" if IN_FLATPAK else ""))
            self.proc = None
            self.set_busy(False)
            self.refresh_state(force=True)

    def on_finished(self, code, start_unit):
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        if out:
            self.log(out)
        if code == 0:
            self.log("✓ Done")
        elif code in (126, 127):
            self.log("✗ Authentication was cancelled or failed")
        else:
            self.log(f"✗ Failed (exit code {code})")
            if "not found" in out.lower() or "not-found" in out.lower():
                self.log("  Is the hide.me CLI client installed? "
                         "(github.com/eventure/hide.client.linux)")
            elif start_unit:
                self.log_journal(start_unit)
        self.set_busy(False)
        self.refresh_state(force=True)

    def log_journal(self, unit):
        try:
            tail = subprocess.run(
                HOST + ["journalctl", "-u", unit, "-n", "10", "--no-pager", "-o", "cat"],
                capture_output=True, text=True, timeout=5, env=clean_env(),
            ).stdout.strip()
        except Exception:
            return
        if tail:
            self.log("— last log lines —\n" + tail)

    # ---- online list -----------------------------------------------------
    def do_update_list(self):
        self.btn_update.setEnabled(False)
        self.log("Fetching location list from hide.me…")
        self.fetcher.start()

    def on_list_fetched(self, codes, error):
        self.btn_update.setEnabled(not self.busy)
        if error or len(codes) < 15:
            self.log(f"✗ Could not update the list ({error or 'too few locations returned'}). "
                     "Keeping the current list.")
            return
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(codes))
        except OSError:
            pass
        self.codes = codes
        self.fill_list()
        self.log(f"✓ List updated: {len(codes)} locations (cache: {CACHE_FILE})")


def main():
    installed = bool(FLATPAK_ID) or desktop_file_installed()
    if not installed:
        # Without a menu entry, Qt's registration with the desktop portal prints
        # a harmless "App info not found" warning. Run with --install to fix it
        # properly; until then, keep that one message out of the terminal.
        rules = os.environ.get("QT_LOGGING_RULES", "")
        os.environ["QT_LOGGING_RULES"] = (rules + ";" if rules else "") + "qt.qpa.services=false"
    app = QApplication(sys.argv)
    app.setApplicationName("hide.me VPN")
    app.setApplicationVersion(__version__)
    if installed:
        app.setDesktopFileName(FLATPAK_ID or APP_ID)
    app.setWindowIcon(app_icon())
    win = Window()
    win.show()
    sys.exit(app.exec())


# --------------------------------------------------------------------------
# Embedded flag images (72x54 PNG, base64). Generated; do not edit by hand.
# Artwork: flag-icons by Panayiotis Lipiridis, MIT License
# https://github.com/lipis/flag-icons  (see THIRD_PARTY_LICENSES.md)
# --------------------------------------------------------------------------
FLAG_PNG_B64 = {
    "ae": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAFVBMVEX///8AhD3WS2KXLTLIEC6XDCMAAAFX5rbeAAAANUlEQVR42mN0YUCAtw8YsAImBiLAqKJRRdRUxILMef9+NJxGFQ0SRYzIZaaQwGg4jSoaJIoAZAYEwkOYGwIAAAAASUVORK5CYII=",
    "al": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX/AAD+AAD9AAD8AAD6AAD2AAD0AADvAADtAADrAADoAADmAADiAADeAADaAADWAADTAADQAADNAADIAADFAADCAAC9AAC8AAC0AACvAACrAAClAAChAACeAACZAACPAACKAACEAAB5AAFzAAFwAAFrAAFlAAFgAAFYAAFUAAFSAAFPAAFLAAFEAAFAAAE7AAE2AAEzAAEwAAErAAEnAAEiAAEdAAEYAAESAAENAAEKAAEIAAEFAAEDAAEBAAEAAAELQrAeAAACcklEQVR42u2W23KiQBCGWxFRwkEJEhBQRCAKghlEjmq//1sFQm3thdmqnTJ38b9gBor+aqanDwPw1FO/SMN+mDsa28/GmqP0M4aGs4rb301lf3XPl6CFMsH17F73igkwilcUIAPfRzBdeXmNGPMALzFiXXjrKYze0aBZko8nS1rOnOSCjTsYug1eE2e+lKwT+gMKzniqHUrEfM3Oc6wEocJ8Pl7niOVBm3IUILO0eWaHiBmoiGmKqELWvu5G/Kq0KECjPeKtNcQUoOzGEuCEvcIRBUiaTRXJb61qRevNtdemffqSws9kCpB+3bln/Ebn7e6m05yaHfr65p6z0YPQpuGItqhF13vQLdJEW6IAqVUT6tE9KNLDplZpljQAmdy+8RGRB0MazoKktWvec0y3ScmCAiSEwYzP7kEZPwsigaaKDBgjXd6DlqnBDGnqiFnXRDkc3XNyu/SICyZn93hQSN2YNCmiq4yXcr4TbI496LgJHJ9LPUbVaVJk/GYdM8ErzFj9c3ZqYhWekB2tN5rslxvMBHkvc2KGpwKxOGEmcu0HIcOGJteAf+1cOt9WmLAeojdOsPLm3aZfeRrO2CfdBuw2/UU4IB5AbItul2Uc8ccUca0Zimeuwji4rGHReum2AOcSxOHK9JSl9v+xPbE265iQNxbkoVF1rq4MZtYeASHJemNNKfbmlCpw4Xa4+yB5B8rJx47ZhhNQS4eqQepfLmVBtRf9iha2Cl+98oWqrv2Ng33xVd82RTh7qHVzphi03WQXiObksUvAJI8lRCnOp/CgXtgujlgBHhbXpQgHPyAD6e4N/1YU/dCti+fhqad+qz4BaXV+DscTqTUAAAAASUVORK5CYII=",
    "ar": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/Pz7+PL79vP69O/68+768+z68un48ev58eX48Oj47+X37eX27OXw38rq1rzt067u06fs0q3q0K/t0aXp0Kzqz6jqzaPnzKLny6LqzJfoy5fnypvnypfmypvmyJjnyJTlyJfnx5Tlx5PlxI/jvX7jvHnguHbftHHesWrdrmb0sQ7vrQ7xrw3vrA50rN/bq1/ZqV3aqFzWpVrVolLopQ7moxHnog3RmUHemw7XlB3blQ7KkUDTjhbTjhXGhi6F4YI2AAABAUlEQVR42u3VW3KCMBgFYC5FQAyU26REA0wyyMXSokCKiLL/XXUFfUkcHzo5C/iezvl/5ftJUSQkIQlJ6N9BL4wDTFMVVjQrTF0vivU3MccGCMMsIRk1bBFnY5AAV/W5oH4ONAFIp37Z9cs6NMcAWfyOGmPaTDNj96nDOOSHzCgvhsdn237NfQUzhxvaesllZdfb7cqWOnMBN7RzD/XCTuN4Yus58Uz+Kqaw7Of2Z2zvQ0EifkgJ97ibHozNU0OzWKDeFno/NsO69F3pU11kICD3aXGpShQQQ2gktkFy8nGAewRssbFt9BB6bhpamvD+VXO7c155tuQXkZCEJCShP/ILzRH0e/i2CB8AAAAASUVORK5CYII=",
    "at": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX////IEC5cagsYAAAAF0lEQVR42mP8zwAFTAxDhTUUAeMQDGcAGAMCRVle2ggAAAAASUVORK5CYII=",
    "au": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/v78/P3+9Pb19vrt7/To6/Hx5evo4enh5e3Z3unV2ubR1+T61Nv509r50tn5y9TJ0N/AyNq+xtn1n6/1nq67xNeuuM+jrsmeqsaQn76JmLmCkraAkLTyhJnuX3ruXnl6i7FrfqhZbp1NY5VGXZJEW5A/V43sS2noKk7oKU02T4gwSoUqRYElQH4hPXwfO3sbOHkZNncWM3UPLXEJKG4HJm0GJWwFJGsEJGsDI2oCImoBIWnmFz7lCTLkACs0QOkVAAACmklEQVR42t2XW3eiMBSFDy1Y8TaDtooKbcFbKypeQETS8v//1SQCkTss4WnOk7LgS3Zy9g7AxzNAY4m8kuHLxfUFsn9h0fx0f19RiQJ33QVgZDsNZEt/1u53F0qBPvCIADA4JkGHwduvS2ZcCjR49W6+yYuAPFlkkFIgW+6tqbwQKJBFZReBEFo2qbw7iMqiG1EMQkcqTwxAIpV1TH/OTgMhKg8C0EuRLCUVFJLng95zZe3U3dNmvomCYuWDohUHOUN8sWNFQX+j9UNAP7GLcZAhYtDIiHV2iYpxzlKfwTOamFVBCF0YgbkgVB20l53psQ4QbgrHqgOU1tmP7Fq0tMf7KFQnZztEhkE7e9EAeP503+8gYr9msWHnrT4zEqzAaxLuC2y375fQjLrYfr3iCBngW+e+1w7kD0mN5t39ZIbEfmH3z5IYY0zG5GYOAfmyyEP3PDoOYvL0xYk9aXoMZG5VgLZ2wiAqqxdLSJmJyLsKLHAxo95Wtz/veJkdyEpk9pLKuxmMiJhcE6Ct4e0/UFnJU4TKI+6SOjjneClz8e+y0s41X57neabN5XX2W7hfEietJ89bbckWrfzwL1cYYkej47p7CJR0hzrSL3WAZk8wMusAOQ1+UYs0c3/Wc0HOQ9gkaLOsCTQd1wOyG5xZFbSUttjNt5zSlXkF0FWAtjICGCr4x7mKtA1D835VbY0mAadwwZ18kBaAtCKQmgeyFDYAscolh6KvDPaw2maBtE74UBQ22SAb5zfbtjJApjoZCZw/ofZwrBiZoOsU3yOaeQ2plVkiW2rh7W3FXrRiGQPA897RmVtcC4xci6jA6zse1ALOWbxMt7mgaWuPN4WXCkAXGznnXJB8uL3ZKZXdb2d8IDySRw/Wfwz6B1p9DyDVxP7iAAAAAElFTkSuQmCC",
    "bd": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAnFBMVEX0KkHxK0HvK0LrLULsLEHpLULpLUHkLkLdMELcMEPaMULYMUPUM0PTMkLFNkTEN0OzO0WyPEStPUWsPUWIRkeHRkeASEd6Skh6SkdvTUluTUhmUEhlT0lWVElXU0lTVElUU0lCWEtBWUpAWUs+Wks9Wko6W0s5W0s0XUszXUwxXUswXUwiYUwhYUwWZE0MZ00LZ00CaU4Bak4Aak6RP3idAAAA9klEQVR42u3WaQ6CQAwF4AoKCAoKgrgLbqCCDnP/u2n8Y1xwCqkYE94BvoSl7QNOFKihGvoqxCLPNjVJM20vYuWh1NXhHt1Ny0GnoQKPUYanEtDegNcYh8LQsgnvIi8KQhPIy7QQFDZyocaqAHRUIT9qgod68Cl9NBTA5wRIiJkCyGQ4aAui7HDQQAi5KCjrCKFuhoGOIE6CgdYIaIOB5ghohoFGCGhcKUT2aGQvm+zzk/2QZCNCN7TCNWIxosUWVr5qeUK1/PmK6BzRHUjOFzLNyeb8QFQirrXGf641Lf/806J1G+DYc6y21LYcL87qelxDfwZdAFVYPU7YayI4AAAAAElFTkSuQmCC",
    "be": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX/2QzzGDAAAAFQZJ0LAAAAJUlEQVR42u3IQRUAIAgFsElHCGlKAtjA93fcuWBAg/JIpVJ/1gIsHQHBOlrjOwAAAABJRU5ErkJggg==",
    "bg": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8Alm7WJhJCjUAzAAAAHUlEQVR42mNgGAXUB4yhGEJMDKNCFAqxjIYqDYQAuu0A9PdgTNAAAAAASUVORK5CYII=",
    "br": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX7/fv45QnR5Nq938LZ3C3w4A7p4A3i3g/35Qn25Ar14gvy5Avt4QzE1aXM0RvX2BXG1Re6yL62sjvUyiS+xiej1Kihz6uTy5moyiCYxSR/u0iIwCibq8yjqV+Eq5pktDNUrjdJqzpCqTw6pj4yo0EsoUInn0QjnkUinkWHmMV7jsCLk2dvhLxvf3tid6lVbahabX9OZ6lLY6BBXKU+WZ86VaU1Uqc3UpozT6IxTqQvTaQtS6MtSqQsSqMsSqIrSaP4bcP4AAACuUlEQVR42u2XaZOiMBCGAwxe4xaXLFjiOp4zUTxYBG/z///VGkkkkYjoWPtp3g9TpQNPdXfydrfg60UCP6BXgHq6238BaNR6l6R66/O7oK4unaX3vgUataoS0Xtr9DzoQ5MY6d0nQcNmVeJUbY6eAfHhJNI+HgYN3Qp5WbUaZsNSkw+V5vAxUKdMKOZ0jbCOi3byVbnzAGjgJpiauUSp1pMkLHdQFNQpkYosEK+ldf6+1CkE6pMrKFlLdK21mfxL4Jlr0GerTjkrlNWRkLKeAdcGpSetLpBIK0sSewZkDEo0QWItqmLPAIFBsd4ghB6E/iy6JplizwCRQU8ybNtRbCxgwAADDjSk9KEa4xkgdoQqy4Zh/FbkE8gBjgLDOaQhWULPALFBGySAfeh7hizbjm3MKKjNPnjxDBAbdILg5UW08z3ZsRUjSD5O+UeJZwBnUAYUclXe+oZjO158VSQp9QxIDcpqSgm0xHvoG4oj+9gomaexZwBzlwWg2NumRF9RFG8jANVbSWo9XcqmRl6f47+zmGIVxwgzqen9S7Gp3y9q4xoHNC8Y0ExxUH+yeaXHTztQevwoNHYkqjHajClproBf2UqzF5IveW3pbUIUJZHsg8OecIJdIL9lz56zyLDJXoIJjiEOk9cjmiOCccCUqOIOhaZlr6WG86IJ+T4FBRFjWm6mgBuDlZxbDPHx73cojKMoDoJx2kaq/EAB4lFPG9uBxhJv4s02itLGpnWLtlqNb7XbCIVzdGzc2gQKNf/NqdhjiKI5bf6C3SRvHJVp2w7js0e2f60bnf/egKxyA3LVVnNWpfsjOynVjo7sUufBJeLSMmuaZTY0Vbo5Gp9Za25tEPmLFjvlpJz1ocDqxzeqnHDuLqNM97y9YhVbj+n1zFn6im7++HrWmqMX/IQYuPmL8c/PrP8O+gfgGQcNkkciggAAAABJRU5ErkJggg==",
    "ca": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////v7//f3//fz+/Pv++/v++vr++Pf99PT98/P98/L88vH87+787u377ez76un76Of65OP54+H54N743dv429n32Nb31NL20c71zsv1ysfzwb7xuLTxtbDvsKvvrajuqqXup6Ltop3rmpTniYLnhn7lfHTkeHDibGPfYFbfXVPeWk/eWE7eVkvcUUbcTkPbST7bRzzaRjvaRDnZQTbZQTXZPTHXNinXNSnXNCjXMyfWMiXWMSTWLyLVLSDVKx4XcO8+AAABTUlEQVR42u3WW2+CMBgG4A4HiA4migqKGxJABTcYeB7y/f9/NYiMRDaS9XCzhF4Q+jY8aZseQFArO/Snsqt/h1qohf4b1GUECT7PBrLAYgLxMSQ8LdTtIPSah3mXRJkGGoXzx488TMRFotFA3AVuXxzhxFHN0bbKfbrJ9qrcIYfUCULLKl8gNFawoadiMa/2KjKqXEPq3i2a+jjQ6Bo4LkDYl7IyPnFKBKnjBtkAa2hvt8pGiL/nWiqjCG+O7LK2vZQvh9IBDw/SoanYrKAlFmQljdDhBQeSg0bIV7CGJq4bHE/AXNmc+xuT2QRbxM5+OMc50V4z01pTPCbc/cb1vj8y8TES3rW8E59H8hngEq5XqbeJ8mGee6TQ1NSLRTP8zB8Pz7o5pLzXNODYXJATkNhAOgzYQAaM2EAzmLKB5jBjA/G9TvsP2UItRAt9AWG4H52txvG7AAAAAElFTkSuQmCC",
    "ch": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAElBMVEX/////4OD/Hx//EBD/Dg7/AABT09pCAAAAeElEQVR42u3VwQnCUBCE4e/lWYAJpAE7EBvQIiw7YAXGApTYQIw3BQ160XfaPc3Cf5qBmbT3/SoB/QxavPznA/LuMzQMyGFmiVimHq4wHaFZvkNj95C3DtptmPnXWPIGLidUa2hmoLSC8SnDzCIlVtcz/ZRiWwpDd6QTEWsZe6OqAAAAAElFTkSuQmCC",
    "cl": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAqFBMVEX////+/v/8/f73+fz2+Pzs8Pjo7ffc5PPU3vDR2+/O2e7H1OvC0OqvweOtv+Kgtd6UrNqNpteEn9SAnNN5l9B0k85rjMtihchhhMhghMhcgMZUesNJcr9HcL8/arw5ZborWrUpWbQlVrMkVbMjVLIiU7IhU7IfUbEdULAbTq8ZTK8WSq4USa0QRawKQakJQKkIP6kHPqgGPqgFPagDO6cBOqYAOabVKx7pC9gIAAAAoUlEQVR42u3Uxw7CQAwEUAOhE3ovoUMIJYGQ8P9/hrSKcuMAY8SBmYtlH560trQSv468FUK/gkItqKsEnXJnHWgkYx3IljoKhUfv4K4ssZbrzXZ3+xy6dzLpJNuLkKfN8smg4IA7cqumr3nwsuemd/CrtU3fwqGylKYVKUYotJfGJQ6askCh4cCUSR+F/KRe+UP+EfRQCiFChAgRIkTom9AT13otigAze3IAAAAASUVORK5CYII=",
    "co": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAADFBMVEX/zQAAMIfIEC5kIFot44xnAAAAIElEQVR42mNgGAUjGjCGYggxMQx/Icb/GEIsq0dkSAAAkWgCNg0Zx8sAAAAASUVORK5CYII=",
    "cz": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAIVBMVEX////r8PSwwdRfgqglVIkRRX7XFBrGGCKVJDtTNV0iQXZaBKOaAAAA3klEQVR42o3QuQ0CMRCF4cdoIUaiASRigjUxVdAD5UILlLAlEOxle443m/jQL/vzYgT/5HZNRIfHmUeQkohwGRMRKEsAUJYAoCwBQFlzRFhLFLNkHUsiCllbFLH2KGBJNS2JyGfVkctqIo8l7aokIofVRTarj0yWqI2SiCyWjgyWEWnWYDzm9J7oScf7xK97/rjp9eWvGz78P2mQEWmQjgyQiixQH5mgPjJBXWSD2sgBNZEHaiIPVEcuqIp80B4FoD0KQFsUgdYoBC1RDFqiGDRHBARAKAiAUBAAoSAAf6RzI+xj5AsGAAAAAElFTkSuQmCC",
    "de": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX/zgDdAAAAAAF8p4/pAAAAHUlEQVR42mNcxYAOmBhGhSgUYgwdDQnqC40CWgAATA0BRtmSiz8AAAAASUVORK5CYII=",
    "dk": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAADFBMVEX////++vv33uLIEC7l5sWoAAAAPElEQVR42mP8z8DAwPCfifsLAwwwMWCAUaFBJcSymoGBgeE/w+/VDAMHGFcxMDAw/A9nW4IQGk1MQ08IAACZDFi49pXIAAAAAElFTkSuQmCC",
    "eg": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/fn9+/b9+/X8+vT8+vP8+vL8+fH7+O769+z59un59ef49OX59OP48+P48uL48eH48d/38Nz279j17dX07NL069Dz6szz6czz6sry6Mjy58fy5sXw5cPv5cLw5cHv473u5Lnu4rnu4bnu4Lzs37Hr3rDq26rn1p7m1Jrl0pfjzYrhyoHex3zav2fUtlPUtFDSsknSskjSsUjSsUfSsUbRsUbSsEbPrD3NqjXNqDPMqDPGnBXAkwHOESYAAAH4FtyAAAABBklEQVR42u3TSXqCQBAFYMAQFAizRKZAQAY7DXaHUZF4/1vFG7goVn79VrX6F1X1uL+VwjGIQQxi0MtBz7Ovcm6V2MnH2yrQxra2YGSn7gTZ91ThMUAcHieCHPiHQBYSzAMgoScny9UN16xIL0DW05HfZnlXloaSbgOAxLFt60VUlprSEXI6aeoouYnKjdB2kgDQdu7oGYtKfabdDIH0eaDY000PPyAV8tTzMH65CLlxP8wWADpcR+T4TeM7aLy6ACi6lFoYT1MUauUlAkBxGRdVjnFelFkJgXgjSIvjMUuz770BqQin+dnPJyoMdApVWP0l03bSxLH0p190XykMYhCDGPRy0D8zbZNbtSndigAAAABJRU5ErkJggg==",
    "es": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEXOwZXtwA7xvwDOvYncujftvAHouQTwvgDvvQDuvQDuuwDsvADVsSzZsBLnswLbsgbUnFDgogPTg3nUiwbCtqvGqLOytrXCq0C9ozC1mo6vmz68mwmunRq6jmjAjhy9jQu8ew+xcgmkfxendAiIgSppgHPOag22biK1Zg62WSO4VCG0UCipYzmpawmoUhWWYRpOX2u7SxOySxKzQxmnSR2aRB+xOxWvNhitKhmcNCmWIyOrFRmqFRuqFRmpFRmgFBgSw6f+AAABgElEQVR42u3WWW6DMBAGYJYGHJBBhKW4LIGQVYDBQCAkTXr/W9VEvUANrVqJ/21ePs3Ylm3ufaJwMzRDM/Q70H6icMJE+XFInQjS/Qkgmeeh+wYhz4+DeKh7kudrOoRwFAQjcro14Q2TvbcYBVWXa43xFXddOKIjultrjPMkjnMcK3TB2CDlGBsC8NbbJN9s1ktZjiKDCVp6nmYQUlVtINK8KJ6ns43muqp564rujmx7ZYuy77JBgHMk854kyQNRxxaB6EC2NRKRad63yZZCNKIRICYIkDol3aPYFB+ZZa8sRE6n2mCAZBI4kfkoynNZ9pZt0Y6cymAbLSDhuWmuZVlmNGbKNpq8vwRaiPMY045IG6VK0NcaC3QUHWmA4qZvj3WXKqJzYIEEifuCcE/yigwQZDyQrxJ8QmnUXqKM1mwH0vV9H6R5nGeoJW0HIa1lFuhtt9sJIDwECKEgg89aYYEWYDHcZUDioTRc/ypQl3/lOfo+NNmTPf+PZmiG/hf0CR90AbiRid7FAAAAAElFTkSuQmCC",
    "fi": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAIVBMVEX///++ytq9ydm8yNi7yNifsciHnbp2j7B1jq9UdJ0AL2yanY1bAAAASUlEQVR42mNkgAHGlRB62wIGdMDEQAQYVTTIFTEOQ9+xhKIrN/2KoYhx1WgqGFXECE8qzEEQ+vUBTEVwFvPyIVocMo6mghGrCADz9wjtSgD3gAAAAABJRU5ErkJggg==",
    "fr": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8AJlTOESZuWvarAAAAJUlEQVR42u3IQRUAIAgFsElHSmJJAtjA93fcaXDBgPJIpVJ/1gJ6hwIWCy99sQAAAABJRU5ErkJggg==",
    "gr": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX///8NXq8/S46OAAAAP0lEQVR42sWNsRHAIBCAMP5e7r+NA+hh5dnGTxEqGg7sTVUfNm8tgBk3xbEC1JFrsbdBrg2gmvx+oHh7+/+7AGy3EKRzKndAAAAAAElFTkSuQmCC",
    "hk": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////v7//f3//P3/+/v/+vr++fn+9/j+9PX+8fL+7e/96uz96Or95ef94eT83+H83eD82t3819r81dj70dX7z9P7zND6yMz6xsv6w8j6wMX6v8T5usD5tbv4rrX4pa33oKj3m6P2l6D2k5z1iZP0fYj0doLzc37zbnvza3jyaXXyZHHyYW7xXGrxWWbxU2HwTFvwSFjvRVTvPk7uOUnuNUbuL0DtLD7tKjztJzntIzXsHzLsHjDsHTDsHC/sGy798iJDAAAB+ElEQVR42u3WbZuxQBQH8D9a0iLWU4qIUBJ6kCLm+3+rPcW9727XVt6teYOuq9+cmTnnGLAXDbyhN/RnoYtj7F4AnZdNdMLikNcEsCq+NK9BDtaFoWsncaAUhkxA4CooB0WhLqAeKSq7IHSiZQ3tHuDkhP6dkgPU+zVAvLLzfm06UUbIE7wfSC4BvB1qfLLp3PSYCbJRlcfDscXCMvpAy3XTJEjGxzoLtHu8NY0HUDAIjwJK7TbfFehZ2cwA+YlCS4JpUUQHNmmMpM9m10kn4A6/h2LaX+hTQGKTkcC8YS8NcKZWkw8pw6nNko1Zl1Hyo7EaW5qx1fl7jC1jr/m/h440dUekd6e3y9bz4+SRnEaTpPg1Q0KuktnHIuW1E55v9lxSN7G1mG+vmTM7lRrjvqzokcNmchttJ1+J7L7ueaNF0cy/CK0uqructXbQtYURslhV1kyBVEI9yFu0Z9tcLTuV4Zz18TGirc8J7Zrp6qSKFlao6IDaORfk1lKn1cHSApq9z6fd5AmkAv0eL1NvcxfAglF/M3NBDXBmJFJYA2bQ8eni0z+B/0MHWpY4oYKvOiyo39vBPjN0DezWo5dwG/q9Scu1dMoM3Zb8w+ndo3AH9H2S5/hP+kTku6r101qG4LyX3EY2dHAvgYzFi+5Hwfvq94beUIHxDRZWZQYwbf69AAAAAElFTkSuQmCC",
    "hr": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////v7/+/v/9/f/8/P/7+//3Nz/zMz/xcX/s7P/rq7/qqr/p6f/pqb/paX/o6P/n5+sqbBir9s7pd8po+H0gIP7eHq+g5eZk5WXiR3/dnb/aWn/XFz/W1vIbovTWW4ulLIDktoAk90Aktxpg0OGcI50YZIshZlRY7X/TEzuTFH7MDH9ICH/FxfiQ0qWM2Y/OZMkG4gXF5YXF5X/FBT/Dw//Cwv/CAj/Bgb/AwP/AQH/AADmBROkCTtfDkcfFYy5aVk2AAAByUlEQVR42u3Ua2+bMBQGYNaMkGSXYOyEGQWnOBcIUC4nkBuB/P9/NdNuU9oqdLjRNFU5H3htCz1Y9hFKcaVSbtDHgw71Iwj+DGWhbMHywsfYLzZsmclBO9PfbxcAnklmM2J6AIvt3jf3rSGTO8aiLI+HJZ3PqXdKAX4Y9y5rC4XEnfPl7lhW3iNEq3SNOaUkbAkx7lLHAYDU467LPUppirnjcNYSeiB8NnPi47GIxT54Mqd0GZkGIVnbM0KOQ3BcllVS7yhJ0xQFVRWh1ocdEMPg9wCJZ4jyEgCM0eippdr1kcE5RlH4qw8PYYQw50iiIX0UvVyKkH8Zulj62LKsnqZpIiwRPRFjXWlf3x/Edz6LgWjmvQi1vsuvHwMK8zzvqqqa5XkmoiumoRRUP3ZiG3eKcicir+fS0Pa/gzbXgCar1epLv98XsRIxEDGRvn716cDf30fXgL5dCxpYtm3rw+FwYtsTEbqYWgMJqPfp+fVvHhcloI72GtI6EpCiP++jGhrKOEq3+xKqVy4WXK5pcP4b6RTBtOHlJmjNgnMoYGtJCE7Tc2ja5DRDAPHgN9SPm998A4JTzEbj8YjFa3gf9Nd1g27QDfo30E8bDjhPwyx2HAAAAABJRU5ErkJggg==",
    "hu": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///9HcFDOKTneodBNAAAAHUlEQVR42mNcxYAOmBhGhSgUGgW0AIyho+mL+kIAq64BRsss2JQAAAAASUVORK5CYII=",
    "id": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX////nABGT3zWpAAAAE0lEQVR42mP8zwAFTAyjrFGADABvfwE1cIGPcQAAAABJRU5ErkJggg==",
    "ie": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX/////iD4Wm2IiVfo3AAAAJUlEQVR42u3IQRUAIAgFsElHCGlKAtjA93fcuWBAg/JIpVJ/1gIsHQHBOlrjOwAAAABJRU5ErkJggg==",
    "is": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8AOJfXKCgvuabiAAAANElEQVR42mMMZWBgYHid9a3UgQEKmBgwwKgQnYSgYNUCUjUyrhoyTmWBJDkGBtHRJDcIhABimAiRrYQ1vQAAAABJRU5ErkJggg==",
    "it": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8AkkbOKzc+FDngAAAAJUlEQVR42u3IQRUAIAgFsElHSmJJAtjA93fcaXDBgPJIpVJ/1gJ6hwIWCy99sQAAAABJRU5ErkJggg==",
    "jp": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAllBMVEX////++/z++vv89ff89Pb88/X45ur45er45On44+j34ufyzNXxy9TxytPxyNLlnK3lm63kmavkmKrkl6njlqnhjqLhi5/giZ7ceJDbd4/bdY3adI3VXnrUXXrUXHnUW3jUWnfORGXOQ2TNQGLLOFvKNlnKNVnKNFjJM1fDG0PDGkLDGULCGEHCF0C/CjW+CDS+BzO8AC3hNQJHAAAA9UlEQVR42u3WVxKCMBCAYWJDVASCFSsIiIBl7385Rx+cUUmyi3mT/wDfkIQUw2hq+sdMZ7EOo83SNX9ROrMUXh3n3ZoM4yW8dZ60ag0qga+yPt0Z5VBRYVOd4QUquxKl3gkEFaTlYzEISxgBckCSh3fauQwqO2hoCtJmaCiWQyl6yUCRpWOqH3EktFBBARJaq6AdEgpV0AEJRbqgjQraI6GlClohIVcF+dizUdcPqW2L6Nu02o4R+XRzylGbiJ2MdLmZwsGVxKvNvlY7tzH1YrOLyu8hO4Ir2zJqxLzPR4Rf6xGh71nzzOLBNoq2AR80j86mv+wO9aSoW+hhyn4AAAAASUVORK5CYII=",
    "kh": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEXx8fHv7+/s6uri4uLf39/d3NzZ2NjW1tbV1NTT0tLR0dHR0NDOzs7MzMzLy8vKysrJycnIyMjHx8fGxsbGxcXExMTBwcHBv7++vr69vLy7u7u5ubm5t7i3t7e0tLS0rq+xqaqwr6+srKzKoKfHnaTDnaStpaempqasoKLCl5+/j5e2lpydkpTHipXCf4mnhIrRVWnJYXKlYGvERFmjRFMDLqHgACXJIj7HFzTZBSjFByffACXeACXbACTKACJxF2MIJlygAAACB0lEQVR42u3WS5NjUBgG4HTiHhx3TpCgI8QtjUwTh5n//69GyFTNohfMqKmaKu/C92485bNwbL4tlM0KrdAK/Rvox0LZfC6UKVDbLgO193u7CFQnSb0E1JaeV7Z/AT26cX6PbTN+9e4xH2rTHI2bQQNa424oT9vZUAVPzVh4y+aqoTYnWM2FUCHJ5bBhqRpQKIedSlUq0DwI1REPsv7uti4Sep8Udb/TIxP4qEazoPrO4hTdINQVtkyzklt0CDUMhTP3eg7U3Yo9zhK3LE1D6FG0Z4ZpmiUki++LWzcHShIgQ8oLOAlaCTQT6wC4wCWhyCfhLOgaXg7H8GJpuns0TetguZpmBeHRvITXOdBnoygYw6oKz2sESZAkrvNAVlgGU8Rm1stuoLGjVP2g6VAkcYJibU3TdIXaGfpMyD0yin0K+pgiy6lG4AWBayvM0Z0FVZkTeF5wCh3n4nqe554ujhP2rhs4WTUd6nLfj2U1Pj/jx5Ic+0ONVTE++3k3FWrL6/u7Lyj99ZkrAL+awvv99cuPyldQl263W1qQ8e0QEgBibLgMqH6cu2kQynYYhvGCTGNDWADYsTESz/Vjl6FJUBVxfQxB1rkhBgDw1WRgPGdUTYLyzVsfUlR3b0MIUcbHhqki8ZybfNoTfTyTR9HHK7+3fJjVH50iEw/IxY7s9f9ohVbo/4J+AsXP+2Lp4LUeAAAAAElFTkSuQmCC",
    "kr": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/v79/f38/Pz7+/v6+vr6+fn29/j09PXy8vLx8fHt7e3p6enn5+fl5eXk4ODe3t7b29vY2Njg09TP0NLTysvou7+6yt6/vsC3t7eduNrHrbKmpqamn6CulZeMoLmIjJKCgoJnfJi3cHh2dndtbHNnZ2dgYGFaWltRUVIpVZEaSIMAR6DPNkLNLjq4MUaFOF9MQlVCQkM/QFM6OjslP3QwMDEpKSogICEYGBkTExQRERIODg8JCQoDAwQAAAHKESlFAAACfklEQVR42u2W2XKqQBCGZYuiiKIoQmK5kCMoCDqFqHHp93+roIZNZkaoOlW5yX9lAf7V33RPd9dqf/ot1Rfdch8qC4H6fgbnVhkf6QIz2vvBFT576GVQCur+g6tK/uBtD/tGAHuWpdmw3AGQeICQp4BdB1OA0ZgWlBJ86ADTEZDh1BvYBRadM1hkIxtObQsuEZwtEsDCO9ihieBIOfH2CZatI6CGLn3ydDAAnXZGHwA3uLF8xMNlwOzMY74/jNTn0ifMEk7SAw6XuRhMzIIxQ3Pt3bU2hyncl90Uj6TM4cD6ppeR2YmfdySbmDk+KIAxQy+vdRKUlWQOFUpOmD6BMaZX0HsC98icOOVw9yfMgWF8PG+YZm6sQ0CoEkHvpmDvOB9v3UkzJ+vkO9ILk4z5WCPPTOAChVZsfO/nh+4R1I/Lji/XuOYkI7Nip1yRjNZsJSNtl/+7v3UcZ7fJspWT4eYOe+s+tPPTCiinibvN+GzcWKvqRpmQUh/X3VQ0MlzX8TE+rlPRSLv9abvxfX/juDn51Q677pLkc9UKaU4yKlmQrJJlwyk+IoWh+XRR0o1WeJ8VE19aJJPDGWXaCCGkQaaNjAhBtVCusRk4HyPX2FATF874eYZMij6T51Y7LlxhFhWnmkGKJxnbC1gyZcaRljvxlRY/l+UleZH4GZBhPTf5taSe5lpmQFqNaAO6DciAJ4xsW1KfRnZdMyJpwtPIVuVlNNUuPcISoYp22SXCqkdryex/rDXiqE1Ya0ouWhFY24ZzBLbgXq5+IWXRVMP7dkRb/WK4PUedWYJwIGYsBxeor3qEiogZS+EuUpl2I79Y2GtvllqucakWX/vTb+kb5Z7DjsQXmawAAAAASUVORK5CYII=",
    "lt": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAD1BMVEX9uRPqsxcAakTBJy2zLC+KxvpPAAAALElEQVR42mNgGAWjgM6AUZAIRSzEKGJiGFU0qojOiliUiFH0fjQwRxXRWREAOEYBg9Fu/coAAAAASUVORK5CYII=",
    "lu": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8Aod7tKTlP5IXBAAAAHUlEQVR42mNcxYAOmBhGhSgUGgW0AIyho+mL+kIAq64BRsss2JQAAAAASUVORK5CYII=",
    "md": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//wD+/gDv6wPk2AT/0gDS0hH+0QD6zwD2ywL0xQDrxALlvATOvhTcpQTJpQmwrzWuojnWlQa4lRasjCXFgxqnfDunezulfyjYcAbDch3UYAejeTmtbCKThnWTeWaafiibczKSbySNZymIZDCKWy58b5CFYi95bCl8XkJ1Vik0fhQBhhNXWaAAYWuiTSFiTWVWTf9WTfRNT2sATKAARq7gPwPqLAD5FgDgGQj1CQDMCS/4AwD/AAD9AACqIiItQGeVL72vAAACwUlEQVR42u3We2+qMBQAcJQKCAJSLg+pjwIrWtBF5gV87/t/qx1w239LrEtuchOPJlQTfjnnFNpKf38I9EMcfwjpCT2hfwDJ+m8hw4K7dLkv6xbGlvrJ6FgUeqfUREjV5TDyPEJcpXOGC3oVhFa+T6EqJYwibwbjYesoAYyuQtC7D+HCrXIYEhgutBay2uGrEPTGqc+Trtma6/sEd5UFnBL+IpZRlvKMt11REIaEuspQ3P0rllHqp2lymymLkuA2a0HqZ+mLYGnZLSMITEig3TLi4hlxmvIEGwAYASEUHiTVsGJOMy6aEUl5PJlM/jiTLrrrlBNxKOM8PkPsT+dDDZcLjKP2X+FmZ2kA91bVudLV8FyHIEUPNLudNYD2zuniSJLcXJzqAWj3DUUhJNXrOTAyhaHdbrP5gkKADvvqAIjxDZn3QZsCPl/QwQzruq6qOjLqLyia3AftiqLYvS076HS4VH2pjfBwON2gpGfcWdpms9nluQfQatAnbudIIyoPVtMO6lcCPSpyyIhuS7Yd36BBuV5v5y0UR3fP2gaKW5IWgmD2QJL6o1k77iB8FIHyZb5sIQYpySPJlstHIKDyosgAYra9no9taW6XJSs7yI1FHkhIKYf1iJW2Xdo9Wxr11zZblx5A+EUQIuky1lhZbmfQJHu8Lrds5KZ+7Aq+a9kSuqQmHivZqN+zZiWbY4RTH4u+tHmeFwsz8WNtzMY2mxHPT5CZPQBBdXp1nWrIJDPmYW2avJoodhei0DLPLaeph0hzCURgoBB+qZb4ehQbuG4cWPq9JCHcd4dq1YSavMgEoZUe7veVqsCmFtP26+rDpglNRXTN3iGnafYqhj3NJT7FlAZK1TQROoqt2e9wPjKrECmG2W34gWFoAFVDdLw+cNAatScQAzIKrO5YM/zd0U/Bnxvtr8+QuvU8Hj+h/w36AFZ/fcWCD6QvAAAAAElFTkSuQmCC",
    "mx": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX///////3+/f39/fr9+/n6+fT++Oj67+H19/Ly8+3y6eLr69zc5dPn3tPf3cnb3Mjb17rp08PY1bjlzI3O1sTR0rXOzq7Nx7C72tyb2efZwLXTtZLIw7DHtq+6u5qxtJHOqm/QoX+6qYTDoG6/lm6xh2evflCjr5eionKZnXRTp65UmptYlIeYgWubemSdbkV9fGSJalMshYcAaEeVYTmCYk6CUi91WEVqUDp5TS54SClsRipoOyFbQDBXNyLOESaSGQXSAAABGklEQVR42u3U2XKCQBAFUGQRhmUwArIvorKEAEJQwqb//1dJqvLKy4xvmfsBp7qquy/1uRJqJc+VUAQiEIEI9B8hWqRfAdFCUncVpDEhmXWPcT0+JgcTCrQo+Zno8ZgdPAhqmntpxmmeBxYD2vJCYJ6SZRq6+xhjQOzO2ztJvdy7YRxvyBDNbVQj0qqh68341jQUgwiF8psYaCe3+Vp6xStLOUOFJD7Vj1p06Zel9yV/FyJCvEK3he9YwKzK/grBnkeEQA4Fuy3a4prlVqoYJUDdmnqgoG0Vv2kLxjggr5+DGbDfo+gjtmUhhBz6HXFZsLXS8zmzgRFKOC+yUcLc0xW9/GMwakRQJd8VDfCSYmNI+ROIQAQiEAb0Dc6RXCK32WyMAAAAAElFTkSuQmCC",
    "my": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////43Nzyvb3/zAD5xwL0wwXxuLjpuwnitQzfsg3ZrQ/UqRHLoxXCmxi9lxq6lRzqlJTnhITibGzdVVWzjx+uiyCqhyKigSWWeCqJbi+AZzN9ZDR4YDZ2XjdtVzvaSEjULCzTJCTQFBRlUT7NBQVdSkFbSUJRQEZLPEhIOkpDNks9MU43LFAqIlUnH1cjHFgeGFoaFVwUEF4TD14SDmwRDl8PDGAKCGIIBmPMAAAMAGAEA2QDAmUCAmUBAWYAAGYj7rntAAABhklEQVR42t2V23KCMBBAaVeqAkovchOxF4sgoCJWxYLk//+qQcA605cF6dRyHhiSmZxJdjcb5hPBHgFDEFyf6BUBSsRg+BVRFCzXl4uSmcICdAZD/4foAcFJtJYAeDPdkL9Lh1WztuoADA/5YE7IlCTzKqKdADA5LRz7sULMRRWRDiAn2e/GJYv+kvcFEjpxNvWIIBOFbYBTjB15yUmsqNlSUDprFoD4HVuLpQEDrrsqn36DRjpftDBklYcUSVHMTUmReh7qlc4eRZy5y2deEGQiDWBceHy9Cxn9woTP2hhALY42nXnC0aN5trUpKfIAukU1klgeCC1oKdy0Qh31AOzizhl22J50dCUcOfnUHYJcZNMtbbPfbUhmo6AfiREJ4vK3n4Zb3BZHMaNEI3O3Uhs50ArgvXxAje7xW6kfWbSce4bj2m6a9Oi8jbwjOOuQsaMOetLI+w/PUW2iv3uOLhJ9ILhFwOxr4gpFzzXBNJinmmhyHd3XRJPr6K0mmlxHNzXR4DL6AoRvDt3UyLHAAAAAAElFTkSuQmCC",
    "nl": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX///8hRouuHChfbmbQAAAAHUlEQVR42mNcxYAOmBhGhSgUGgW0AIyho+mL+kIAq64BRsss2JQAAAAASUVORK5CYII=",
    "no": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAFVBMVEX////78PLuw8yfq8Fjd5oAIFu6DC9kpOkxAAAAd0lEQVR42mNMY4CBXY+DGBhuX0phwABMDESAUUWjiganIpY9cOYHBgYGBob/e7AouodgMzMwMDD8v0emdYzGSGxFBoZ3H7C5SQmVLyQ0rEL8HjFBcBYpxBUZGN5eINs6RGC++wyzE0ORC6KkgyhyGc0to4qGlSIAtscXZGWbyKcAAAAASUVORK5CYII=",
    "nz": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/v799fby6/Do6/Ho4+rn4un219z21tv11tv11dr0ztTOwdC+xtm9xtjqpbDeqrbooa3Ds8WircjIm62cmreMmbqBkbWAkLTcjJvbeYjcaXzcaHvbYHCIhKd1gqppd6FVaZhGXZJEW5DaWWrYVmvYTV7VQFPRN1DTNkvRNlDRKkDNJkEzTIYrRYEnQoAfO3sbOHgZNncXNHYRL3INK3AHJm0FJGsEJGsCImoBIWnPHTTNGC/KGDXMFi7IEC6Tx6z7AAAB0klEQVR42u2V23KCMBBA10trbUEdoQheALVKvSEiWsQL//9XBU0iAVpwzEwf6o6+MHCyJ9ndQKcIUB56l5Bh5AcxAhk9GDx1/WPdyxHgTysABdlNA7mt16n/WYFcoE6wIgDwdhK04utHP8w4Fwi/fNajQBetcJFcIFeuToleBIS1iHYWyPOGz0TvClpRmeYDeTb5SMAgAWvVbC8/yCN6gEGlm7QIKKKHQMpNWmdQLBCIjpTvVgnQGx3zEDSPPUxy1kKysnNEEqS3vxiAtkLb2Pc4k0FG2vzU3LBQ0zuKyGSPJGsrOSxObYf+DOqIxIau7EEZoNj1lSsobL/n7Mq2JarXWgWAl6C9SpGMKkH7VTN6zXE0xXFcDFrxOINr94cZhu3HR7tfjx25129M9kprh0BI61ivReaRzafoiXo8JdOYaXhCYq1qbELKBVpv8a6ORVWmW0NrSgKe2dGVqZk9JHqXV9XRYa8s6YyW5x86fqSVvEWIHjabGctf5hHWSrvXkB7qVa4vSj+DqA1N3LQXPVQyQdKLrFF7fzxAD9BfggaMQGaTEUj9WDMALbje5DBuaPdntBX3J8VkoaYavTaTPWr2LY5FRjsrmJ7Wo0UeoP8A+gb8xBim6mmDfAAAAABJRU5ErkJggg==",
    "pe": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX////ZECM/P77iAAAAHUlEQVR42mP8z8DAyMDwn4GBiQEGRlmjLAYGBgYAoigCayfrwvwAAAAASUVORK5CYII=",
    "ph": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX///////3//vz//vr//vn+/fn//fT//PH//O//++v/+uv59/n/99f+9cr+8sD+8bn37PDj6fX+8LL+76z+7aX+7J7+6pj+6pX+6pT+6ZH+6Iz954f95oP95n/95X395Xv95Xr95Hn95HX942/94mvi2eX94Wf94GT931393FD92kP81Sv80x/80hv80hr80Rj80Rf80Rbmws3qmqOlueB6l9LicHySbJw7ZrwgUbNzQn8DO6kAOKjTJzrPFCnOESYcz8x/AAACPUlEQVR42q2X63KiQBBGW0RRo5gYFBUBQSIqUQNkLa1d7Pd/qwWBYbw7wFfl5Qecss9MNyP8Hv6VEgDuz99yQAAfZaDglK99KSA+fBVWFYFmjW4b3grWF4EW3061sCoAwfxxnXZhVQCVlvQ9GFRj6/lVRXfXVSDJrep0dx2ofOwL7KPz/O5LAgGXQxXcDrsquBdWVVeAeoOoOhQBcaZdyVXfJUg1bYWq73VUdhNfbYbvxsTUw48GzzMOmAy0Gc1D0lCZjMP+s/uuwKYqkyOt+waAaBg9gIm0HvJsqghIsCVH7kF7ueyAKDt9q8W2FbKrhclgNbU3rrtd6CtZa56twXNV9NWi6iYxe9cNeGBY/nkKWlxiePGZquTCijIdd9vrFPTT6Y50tZpiPnuz4TNVSV/MLF2ZLl2SpaHolpV2S8txV5/1x/URkKZoNEgbq7PZFcgL8F5IafqIKm3bEW+U9r5DfAaKY92X3YG33RFfBHW1+8tf8QPE10ANVV5pdljdJtqQ0/MN6T3BUKCoRQZUi8ypFnko5xLE9df9cICIWtK0o6xp/SMygNIxMo7HiETGiB8gMoG402DTFXN6Gmzcq3JuLX8YxbQntJwj5gRVjDmXfq/5r/6cGyDqceQxYG6AyCjbIZYAYpDzCMT5AWIJII8dk4Dq51Uh5gTV6KMfsxwCig6jcnoY9QPEvCBB36bHYy83Ji4tObC/562KgKxm+Bei5hfBxCC+YFXUPvraIZYAKiaHgDg/wBJSXE6S/6xHp9svV9QmAAAAAElFTkSuQmCC",
    "pl": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX////cFDzQkLT4AAAAFUlEQVR42mNgGAUIwPgfxmJiGGUBACqYATVml8JXAAAAAElFTkSuQmCC",
    "pt": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////7+/v4+Pnu7fTj3uj5+QDq6gDf3gHi1GTa2ADQ0wDVxFXTzwDRyADWwADVuAC5t3O+xQTCywC8wgCxugCbswDfo2fYqQDZlQ2hrgeSrwDGmQDhglDbgwDCggXYbDDRcAB/mpWIqQB8owBdiGholwBEhAA/eVQzeykicgrdZgAAZgDuU0jxPy7vKg30Hhf0GA/zDgT8AwDyBQHfYBvfThTgNxHiJgd5VFUWUXUBYwAAYQD/AAD8AAD5AAD0AACGS+nPAAAB2klEQVR42u3WW4+iMBgGYECQlGM4KwhUEKKloMgikZP//19tZ2bndrPUvZrwXTS9IE/K1/IWpvhLncd/L2aFVmiFfg7Un5v5feiSOY6pe2H7egu6+ECyUzPY6aKG7vRQJplpPwwGml7dTvQqWigR9+eP2sclqV+6VtFBGZBbWF2vV9iSoYUHXa9pIEcyZRg9xrGKIHkCRnGgGPVyqAeCIHew+15RhzAM1GA5lEkKkOcJcyzH8yzLk2kQevq8GEokaSvPI2aZzfPIMDyZvkYkdkuhwfRzS55rAnFfUI27Vy2GiyFp7xsyimKWYTiGQCjCqhdqi6FcsrL8BIP4+OSfRzJEQdyhUFFfSyHTTrJT98DfEJm2KDSspdAAHN8mzS5ZnuE5luenEWs0r0aa3ffn23jjvnbNHcdDODfLm1345lD0+F65n7vGlfXkCh7F9he5mPiW2wahy/KbDTmMpSEIqrb8QBYm8LM83sGxxPhWh9AVFEGg+ESKRDWdNMV/lnA77HRL2TY0MZJuScpKbtlM8xXLihYoANEFmy/6/SXPTrIbt13z0JSWNmpTQKK2Hyw0f0StVtGHf26LwE5I+GsiCO/vXUepbauq7qHm/Qty+C8X5Po3skIr9MOh3+yb/+aBsxhDAAAAAElFTkSuQmCC",
    "ro": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AgMAAAAZqzdlAAAACVBMVEX80RYAK3/OESaisLVAAAAAJUlEQVR42u3IQRUAIAgFsElHSmJJAtjA93fcaXDBgPJIpVJ/1gJ6hwIWCy99sQAAAABJRU5ErkJggg==",
    "rs": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////9/f37+/v6+fn29PTx7+/v6urq6enu5OTl5eTj4eHs2trj3d3l1dXd3Nvc2dnc1dXfz8/Uzs3excXRxMXjvr/jt7jRurvVq6rOr2XXnZ/WlZfRmU6+mm3GljDSjn3IkC3OgYTOg0K7jHK9jDG4gXm2gi3HdmfKcGbIZGfFZTXIW1/DVl/GWE3DUUfDRUS4dUi5dC+8ZlKsc0eNaVCyWVW3ST6KWmZqWHdiV3cMQHbGOz3GNjzEOz7ENjy5OjyvJLTQAAACgElEQVR42u3VW3OiMBQHcOQqIMr9YmyaKCAJWkzVtN0ifP9vtdG37eyDE/uys/0PQyYvv8k55AxK/01R/kNo4N8Ecca/BxpP4+PQ8LJrTu9vO3J5COq2m83xUBc1OzxtdhdZqKueitXQ96hgfU+L8olIQtuSrwvR5/IKsYLSpxdJaPVJi7rva8j6oSzEppODLgc6loy3rKaEIzayrWyzOatq0ee6Ll/LY71ho/RXOzIGGUKIlQyxu6/lX6ARQgQFVCIIYf3APRpOENFV+QEhheXpkZt9hGUJ0e2Bdw+c8uvPVLtrGrJr290Ok9vu/dcd+Qqdezx9QavMBV3q5JBir+3loFZLBkqf1fziaOt11+nuRQp6SwQ0UqYbWM0ZHy7GBMtBuqmKMR1cNVGAWJcTI5KCKt2wzK7vzImmpH3fqJZpSEEgdOZW0AULsc5Bq9uL+UzuRLE9nxsVITgTr9x2fC+ThJw4Ds9gCVS8bLDvx24sCVn+IjvjK4TbKnR8WSi0HWt2g7aAAMe2JUt7C2e+n1Vp6k6iNAWhbYeBHGSKAyW5pk0UTdOWgSF9Iks3/IQ3GKjk2iPDdHO5WQttw8/Pza3ZpMoMIwByUDYzAlzhXEBgG1e66UvOWupbWRZs90BtRWVg6ljNhxSUexEO4ggDneDAD4BnkfugL0nTjBw2S5wtYofgfLXPk8ZUJOK+vlLxWxx8Mayg5wjtKZZxlAlBkNN+XDi2Ew2fdI3oUgpSEoo4/MRz2545HYUc7XU5aIJFPShyLGs2e0aI8lSRjLHn9eh6iyBKlrQegCKd6Z42nucGnjftKFDlIUUHLcijyItAmyiPxcybljQg0ZSf/OTfzG/jaCyBgi4OgAAAAABJRU5ErkJggg==",
    "sa": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////7/Pv4+vn09/Xw9fLv9PHs8u7p8Ozm7unk7Ofg6uTd5+Ha5d7X49zU4dnQ39bM29LG2M3F1svB1Mi90cW6z8K3zb+wyLmrxLWmwbChvqybuaeXt6OUtaGPsZyIrZaAp498pIt5ooh2oIZynYNvm4BrmHxolnpkk3ZgkHJej3Fcjm9Yi2tUiGhQhWRKgV9EfVk+eVU7dlE5dVA1c0wwb0gtbUUpakImaD8kZz0fYzkcYTcaXzQYXjMXXjIWXTFHHQoEAAACcUlEQVR42u3VW4+iMBQA4CIgDoIIKljuIHdBQG4K6Pn//2qdzUyyb8zuTrLZhPPQNH342nNO0yL4pkAzNEMz9BfQHUboAZ5/ADVuH2UqOAOAdinPg+u7lrPKInAfcdvC2DRd2b/46RMl1cb1LdYHOIZ5xUYRxvsDRV6sgvYwdG+mpjiNcp+C7lUi0quQ3mkQy6lvE00l50rLcErdUPaiG9cKqW6VjT4FtSdjx29zSYtiubzKIk7OzJV2bEqLs7dMeB2Y4j0llr0p6Caq2+2Sl0wL7vJ4wDbBYCTZT573s2VDg8F6RLofdXOyRvsTh/aCkmGA8VlUjlc2uWP03iIH/rq6YRVIiQf3+IX2F3s71wv2Eto+cpkh3XYMFRUsN+7O+/xZRZsNDak4CQ0qa1iCQKIFWtR8xuVQG4i43t8k7xgYQS3Hok+cS3YSMk+NY62X67VTtRBaur1DFM66li5WuncyL7fjIeRW9WoSGiHQ0z7WRVD72zZwCXaBXqGRgLF71l47HYODoDGT0L2RcO0wlgJXk5dG/PYsl4hTygW0uhOpmdDsEsXbTKbWZanCItpjPTiTYhuRrLVz++ExMvCQM+ssrTmiPA05NwUl5nUZ+g6r3DCFInNxqTm067SgSG7yYTi4Rm/GUfvEeAq6SmAskOCXatgbSMhfbYz0skmGghbu4BPlez8cga2+8owMw8fk8fhltX4f+p/L12Kcn9oZ+h+h8eNHHO9t3bS3/vOGp5ffhCKSIJcMRaDPIEh6xXICtz4ocvA7qXWpYzsnP4zTLM8vWZpEYeCdnONew9zyG2qUy+rxIH5XsZ/zPZqhGfqH0A/r6G967iPwbwAAAABJRU5ErkJggg==",
    "se": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAFVBMVEX+ywDBriOXmjuFkkZohFc0anUAUpMsIZq6AAAATUlEQVR42mNMY4CC/7MZGBgY1BwYMAETAxFgVNGooiGsiOUePCMwMDAwMLy7xzAKBh4wusCjZS8DAwODiAG2uFNCVSSkNJrGRxWNQEUAqqIKwLsaV5cAAAAASUVORK5CYII=",
    "sg": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////f3//P3/+vr++Pn+8/T+8PH+7u/96Or94uX82t381tn709f70tX7yMz6w8f6wcb5vsL5tbv5s7n4sLb4q7H4pq33o6r3naT2mKD2lZ32kpr2kJn1iZL1ho/1hY71hI70gov0eoT0d4HzdX/zcn3zb3rza3byZHDxXWnxW2jxV2TxVWLxU2DwUl/wT1zvR1XvQE7vPEvuN0buNkXuNUTuNEPuMkLuMUHuMUDtLz7tLT3tLDvtKzvtKjrtKTnitpUmAAABL0lEQVR42u2V23KCMBCGt3hooR6pMpRaikcU5aBiRSjJ+79Vd6N3vTJw0zH/MJPNXnzz72YTgNckeAhQ6JidnneuCgq7ANAPKSyqgDwNQJsyCstJBdAX2oG5CJfjth3JgnboB6xrJu/Bh7Qj6k/rm/OfjHNmzhxMnWVAWyrMxmCzRFjBcwwtJgF6J9CGX2xDt1KRDoZPA/9+UJ9AWEvahOSWd2Ak4ahDLcI19hbrW36ytSVBjRL7LD4hxhm7H2RSaXuxz05i2csd/yeBFmLvX5dhIQU60DwOyI/13Bqd+O4V9JXUQI7JEl3YrKkdyGLjTW6yjy8IMi6cR+sgwP3sOC3lLm3cpuLyGh622EBSN6nhhcxdHYfJilj1p7ZM5q7rp+p39AekpKSkpKSk9B/0C5envUHCaljSAAAAAElFTkSuQmCC",
    "sk": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////7+Prz8/jy7PH66Or65Ofj5/H94uP82dr7zM7Z2+jB0+j7xsj7w8b6u776ubz6tbj5qa34pKj4oaX4n6PGr8Sct9mCpM98oM34m5/3lpr3k5f3kJT2jZL2iY32g4j1fIH1d3zge4iAmcXzYGbyUVdzYZJkjsQ+dLZaYZpBUpMRUqQLTqLxSVDxREvxQEjxQEfwNj7vKjPvJi7vIyzuICjuHifuHSbuHCXRL0LmHiqMMltcPHVHQoIhSpcTTZ/pf1iGAAABjElEQVR42u3T2XKCMBQG4NDihlqVpUVwwRlAK9G6FDwoxfd/qxI0FZe2JPamM/wXkMPM+YyHgFCRIkX+dcT+jbQ4oCYc8zYYjuja5oDatHmGUIeuHQ5Ips0rhAYZlDkKbQYR2XQ5z9OJzzLupo3VznBUQaZlNNJ6IeFfcwHpRtp4+h2V1MsyO2Qe/krlqSOiVrsmyLxQnzSuV8mlgRYA/pITeiFv6t0HCiUoeYMP7NAw6RsJNcXsVZDaM1qlGsHYoWfr8iATyBf4oGRHspHsSDG7rQqBNsI9M2pmZsQ+7LH6dbKPUHoc2A/kpH0LsuvMkCcGtFurz+nS1JkhXHcOvUGEcRweoeqEHdJl2EbRLtiRIt6GURTCLMesryDvcfmR3KJ9WpHbPnwac0BY1y6fvEoeD+TV3fMHsZRjQjcgPClPs+Ve03EuCK7ilDJSrMkbyJMbEDiie3LUALghWFS1OHVc0cq3n28gWCtld4+nWtUBuAtKvtOGpImWD3dDsLGNFcAfQKwpoAIqoB/zCRcWAKpzoc1UAAAAAElFTkSuQmCC",
    "th": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2BAMAAACW68LFAAAAElBMVEX09fjet8C8vMdkYnotKkqlGTGftJdBAAAANElEQVR42mMMZSAMmBhGFRGjiFGQYRRQCzAaE6GIRXA0ZY4qonc2VxrNndTL5qMVEPUUAQBWdAFrVshxewAAAABJRU5ErkJggg==",
    "tr": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////f3++vr+9/j+9PX+8fH96+z95+j84eP7293619n5yMv4wcT3ur72tLj2r7P1qq/1qa70o6j0oKX0n6T0mqDzlpzzk5nyipDxiI7xgojweoHvdn3vcnnuanLuZ2/tZG3tYmvtX2fsW2PsWWLrU1zrT1jqS1XqSVPqQ0zpPEboOUToN0LoMz7nLjrnKjXmIy7lHCnkGyjlGiblGSblFyTkEyDkEh7kER3kDxzkDxvjDhvjDRrjDBnjCxjjChdA1y2bAAABEUlEQVR42u3WewuCMBAA8FVDepdY2sPKsqdm0vvtvv+3Ss4KS4mpoyA28J/t+DHP7U5EGA3EIQ5x6MfQZqK1O7pxSQYdu8U0giFIRgJomEO+UbVjQkf5LmRlbTLTWwVhGgs6lDwmP3rM2GI/BuRIwKQUf5rHs+hQ19uP+jq7WEaFtgI49ff5hfuso0AtL837QOSKkMqVHnKyAPWCkTtCsEoPzcHBu9BgnDbJYSRZNJAKUDks9ESwu4JRk2pHCkCNsNDlANYKZyqoCsGdQNxaK2e8c2GT70LMXo1Zsik+f8366oH8fEWcX1xaZmXkWdjkpIWNWallV/wD7UiM244YNkho2dO+27LNK/+t4RCH/hO6AS4keChvFDwHAAAAAElFTkSuQmCC",
    "tw": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+/v/9/f719fvn5/Xj4/Pg4PLd3fHc3PDb2/Da2vDY2O/Q0OvKyunHx+i/v+S7u+Ourt6fn9eVldOQkNGLi8+IiM6Fhcx/f8p4eMd3d8d3d8Z2dsZ1dcZ0dMVqasFnZ8BlZb9bW7tYWLpXV7lUVLhSUrdRUbdPT7ZNTbVLS7RISLNGRrJDQ7E+Pq83N6wxMaoiIqMeHqEeHqAdHaEcHKEbG6AaGqAWFp4REZwKCpkICJgHB5j/AAB/AEsAAJWxsYRAAAAA/klEQVR42u2V1w7CMAxFzd4tlKUwwoZSyh6lLP//X5ECRfCCICliKFeKlKcj27nXAXxSh/1jwW+ALA9AO3bsgnsTANElop50LgsxUCe6wqxvjTQh2Jrtj1kZRaeQEwBZ5gYxlR/Vip1+oo84NXkrIgG1NM4AU7BtauHIjLs1AmUVzjKCd5xXZ1RvXjgQb834hz1t1DUXBJPCcMsHmqQBisoVZAAEypuPVuSocTOjpYAh6e2rMY/zgqhfJa6PhlooZvE623Cd3T07eyCUtcg8rfSIUNZO6Wd+dtJPRNNfZX7uOfuosviSDenZzv6nf23vkSRIgiRIgiRIgiTonaAjxVGBx96p7hQAAAAASUVORK5CYII=",
    "ua": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2AQMAAABeC021AAAABlBMVEX/1wAAV7hKNkFnAAAAE0lEQVR42mP8zwAFTAyjrFGADABvfwE1cIGPcQAAAABJRU5ErkJggg==",
    "uk": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAS1BMVEX////99fb29/r219zW2+fV2ub21tuhrcigrMfqpbDqpK/pnqrcaXzcaHtidaLSPFXRN1DRNlBhdaEtR4MsRoIMK28BIWnKGDXIEC75bcSTAAABhElEQVR42u3X63KCMBAF4AWxxaK1Um7v/6TNhQaSPSdgx5l2Ou4vNXrkY4bsRs6F+Kr7ISnzYTOFaszb9Bv9qxQXuzieZLod5qSquzfos5KXm137MBkuzVfZ3hf0XsrbaJecKrzQvHzQmmXLXRrmZYMilq3ivEqNebmgmOV+KaeR8HhQyrIxXSUHwqNBiiXHToa+ZjwWpFlGYddawsNBgGX/2K0RHgxCrOE7iPBQEGQtQZingwhrHYR4OoiwoiDA00GEFQchXhp0oU9BFAR4SRBhqSDN00FsI5R8pffox/UbQU22rkvQNf9NmR5Uz6Bn0N8Ketgj8o+3kXQmnIcdu83DoNAe0q02mQl9+e6Fryi0h4pu/qYd+5q7F6GF9kDaUcya+wi+R4gnhGW61xG1bMoTwirwEFFTnhAWG2vakvCEsOig1RGeEFZm9MM8IazcMAp5QljZ8RjxhLA2BnbNY6ytI4TmEdbmoSblMdaOY1bMY6w9B7+Ix1i7jqJrHmPtPBwvvC8kdeF8M7a2UQAAAABJRU5ErkJggg==",
    "us": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//////v77+/zy8/b67/D57u/46urp6/D25OXv5uno4OTj5eva3OPKz9rAxtO2vczksLPjq66zsL+iqr2XobaMl66Cjqd7iKJ0gZ1wfpvReHzIdHrPcXbNbHHEaXC9PURreZdkcpFcbIxWZohRYoRLXIBJWn9HWX1GWH1DVntAUng/UXg9UHY5THQ2SXExRW4vQmwpPmgoPWi1PEUnPGcmOmYjOGQiN2MhNmMfNWEeNGEeM2AdMmAbMV4aMF4ZL12m0fmLAAACgElEQVR42t1VXW/aQBDcQFu3wR8JxhjapjFfJiYGOxSMAZv7//8qt7N5yEPlXCU/RIwlj4SO0c7O7pmUKf4+NoL0kSUOXp5AhxS0eQElNWhpJDSgCR92ac5k0Uq/19TJNMVk7zSNKTARGtGaFQZ0YPKsC5Pt8Lvq+KiLIhOhQj9xqYq6VLqm4lhpuhwKpelYFaqe44S6/d4IQg+eqMs9mZFbaopowD/2aYraaIEzXWoGDlU2LLxYQzix0LTQymC5V5oKTdW5Pql6pk762cagVQaaH9XpclZTIyFfUrMlNXpLjSS1rqSmvf762QgtFDnPrDB0dnDi8uhcPHgt3YApdiZGA8lt3oMmFyH1jo5T48nm1EhSc0o4QTmepNZ9S81I6OjDQt4fQdZHLVEfgzrsS7X3zWChMQ6eIlAmThaychMRGRul5lEkS/av1IgTGLHXj4UmAVIbB1j4MKg4tQCjWQTwugymhpNdRxmHXoWlEGups9B2VEmP7hohQgnRFqnZ71JzJbXO/6RWhmh4HiKuZDxjmo6QWhTuDYViZ4WZ9PC/sc9dzoNhzvdkH7ElztLshlzKrmWSGudUEB1Zj6walnXr/zw0QgstVihlHiO12RypzeCumIPSNDZMLXWHrJLYE272oic96qHSkTg3EyoIN3VOHpadMES+3OU2vBoKlUmM1NaoYZ0nWLkMTYtTSe3Hl0bwfdTBbgwtqPgOb9na7WfwGnA5sxuj+ygQCy7txQE3uyZiryXZWBEKTYTSHSw851tQitRS7F+xAW32qekN2cK3/9YUXz9odku4+YRCDy2BHlvCJxS6awnXPEf3LeGa5+h3S7jmOfrWEq55jtoSegXGH6Kq+VkvPQAAAABJRU5ErkJggg==",
    "vn": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX//wD//gD+/AD++wH++gH++AH+9gH98QL75AT64QT53gT52wX42AX41Qb30Ab2yAj1wwj0vAnztQryswrysArwrAvwqAzwpwzwpgzwpQzwpAzvng3unA3umg3tlg7tlA7skg/skA/sjQ/rjA/rhhDqgRHpfhHpehLodxLncxPncRPmbxPkYBXiVBfhUBfhThjhTBjgSRjgRxnfRRnfQhneOxrdNRvcMxvcMhvcLxzbLRzbLBzbKxzbKB3aJh3aJR1ISxdsAAABLElEQVR42u3WXVOCQBQG4DdSlEySsgA/U0nNr9IkUWv9//8q2qYJNCnOnumiYW/gZp+Bd985gB3TQgZl0F9BggsaMkELQ/BAPTzyQCY6LJAPlFmgPoAlB1QJIY8BWmkhZDJAo9DBia8OXb5D6CtDL7qEKjRo0ut2btutVrNRv5IOtBvbdhzHdd1abfF7aGvj6CpMUr3avX7EKS9TZjQvfetcb1OHva4eMvkh5dTEILfnGA/E458ZMcdakXsUXESculAoZBRqKDQ70KIJKTzROJbRnA7FG9AlQ68FCZyPivJqkqHpR5k3u2dL3vlUqBlu1mWZhaf9MJQSoTOg9JnwtJg8lJKgJ6C6/prdFk4DGuTlB9HqiLvcmAY5+1/qWZsGbQ77kP36ZVAG/RvoDfgtcVxEUb4RAAAAAElFTkSuQmCC",
    "za": "iVBORw0KGgoAAAANSUhEUgAAAEgAAAA2CAMAAABTGy/EAAAAwFBMVEX////+///+/v7//Pz++/v7/fz2+fnw9/Tr8vLq6OrO5dvD39T52dbwuz/+vSTwuir+ux/9uRf5uRz/uRXzp2LukYrB3tO93NDiukey1siix7+3tWXRtkfcuECmqsGokWOihkWXfUKJupSEq2hsr45rpnFhoWtLn3k8lWkykWYojGAdh1kWg1YNf1AJfU0Fe0sDekkBeUiQeD8AeEflVUrhOy/hOS1PVJ08OUw4LxwsJRcHE40DDXABAQEADIoAAAFcYNYiAAABqklEQVR42rXXiVLCMBCA4QXlst4drReMVFQoN1EZ6dC8/1vZNKVKk6abLe4D/PPBtOkGWDZ+HeI5/fgiDfyGWNAWpaObz6ohtnygo/ZCjI0S1DEBlQvFqBoNlQ8xNmyRUDBVSst7IKCgO1RK7J2AAvfqZaaU5vYocF1Xi2paokQoRs2V0syzQ0H/XKS6o6oo4Js7UbrWoKaOBQo45xL1FKioQQP99olQhlqoqBMsKglx/lwZlYb491mCel0qpQkOtQvFqMsyFDKUodTSWKLMw/9MihqrKXkMo0Mp6uJNLQUdqxDfStSjDuUYJxcyocyjhDLUpGqIiNKFSChtiIL639ChftqB/mzDM2kVOtADuTW8t55xdC+t9iTpEI4RzdnmNyyOkU3ZaYsMlX2U6r3QNLvQ7otUyGmvI+MAlhNFiJDhA+mgOGloJTmaPWLQxHGSkORoN5tbLEeEViVrDYojQpKj2f48C04aKl79akhOEtJxFnIZba0jfKh4PQY8R4QKF3YbjggVXCGgF0bVQvJS07TjqCF5zQIvjKqF5MXPnpMLBWTOfsinc+L5AU9dw3ae6pFTAAAAAElFTkSuQmCC",
}


if __name__ == "__main__":
    main()
