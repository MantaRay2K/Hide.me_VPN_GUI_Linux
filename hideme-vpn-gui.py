#!/usr/bin/python3
"""hide.me VPN GUI

A small Qt front-end for the systemd units installed by the hide.me Linux CLI
client (hide.me@<location>.service).

Built by MantaRay2K with Claude AI assist. License: GPL-3.0.

    python3 hideme-vpn-gui.py              run the app
    python3 hideme-vpn-gui.py --install    add it to the application menu
    python3 hideme-vpn-gui.py --uninstall  remove it again
    python3 hideme-vpn-gui.py --version    print the version
    sudo python3 hideme-vpn-gui.py --install-polkit    own message and icon in the password window
    sudo python3 hideme-vpn-gui.py --uninstall-polkit  remove them again

Requires PyQt6:  sudo dnf install python3-pyqt6
(The AppImage build bundles Python and PyQt6, so it needs nothing.)
"""

import glob
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # find data_hm_vpn/ however we are loaded
from data_hm_vpn import config, launcher, polkit  # noqa: E402
from data_hm_vpn.config import (  # noqa: E402
    API_URL, APP_ID, APP_TITLE, AUTHOR, BAR_FILE, CACHE_FILE, CREDIT, FADE_MS, LICENSE_NAME, LICENSE_URL, REPO_URL,
    SPLASH_FILE, SPLASH_MS, SPLASH_WIDTH, USER_DIR, __version__,
)
from data_hm_vpn.launcher import clean_env, desktop_file_installed  # noqa: E402
from data_hm_vpn.polkit import privileged, self_command  # noqa: E402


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

if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] in ("--version", "-V"):
        print(f"{APP_TITLE} {__version__}")
        sys.exit(0)
    if sys.argv[1] == "--install":
        launcher.install_launcher()
        sys.exit(0)
    if sys.argv[1] == "--uninstall":
        launcher.uninstall_launcher()
        sys.exit(0)
    if sys.argv[1] == "--install-polkit":
        sys.exit(polkit.install_polkit())
    if sys.argv[1] == "--uninstall-polkit":
        sys.exit(polkit.uninstall_polkit())

try:
    from PyQt6.QtCore import (QUrl, 
        QEvent, QObject, QPoint, QProcess, QProcessEnvironment, QRectF,
        QElapsedTimer, QSettings, QSize, Qt, QTimer, pyqtSignal,
    )
    from PyQt6.QtGui import (QDesktopServices, 
        QAction, QActionGroup, QBrush, QColor, QFontMetrics, QGuiApplication, 
        QPainter,
        QPalette, QPixmap,
    )
    from PyQt6.QtWidgets import (
        QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QStyle, QStyledItemDelegate, QToolButton,
        QToolTip, QVBoxLayout, QWidget,
    )
except ImportError:
    sys.exit("PyQt6 is not installed. Install it with:\n  sudo dnf install python3-pyqt6")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
# The app uses the last two; the tests also reach the first two through this module.
from data_hm_vpn.flags import FLAG_PNG_B64, flag_emoji, flag_pixmap, make_flag_icon  # noqa: E402
from data_hm_vpn import theme  # noqa: E402,F401  (the tests reach theme.* through this module)
from data_hm_vpn.marks import MARKS_MAX, RECENT_MAX, SERVICE_TAGS, Marks, parse_recent  # noqa: E402  (SERVICE_TAGS: only the tests use it)
from data_hm_vpn import countries, overlays, updatecheck  # noqa: E402,F401  (the tests reach these through this module)
from data_hm_vpn.countries import COUNTRIES, name_of  # noqa: E402
from data_hm_vpn.overlays import AboutOverlay, ConnectingOverlay, FavoritesFullOverlay, UpdateOverlay, make_job  # noqa: E402
from data_hm_vpn.widgets import ChipStrip, LinkLabel  # noqa: E402
from data_hm_vpn.theme import (  # noqa: E402
    MARK_AREA, app_icon, appearance_icon, dark_palette, dot_pixmap, draw_mark, info_icon, light_palette, lock_pixmap,
    mark_icon, mark_layout, system_scheme,
)


def app_settings():
    """settings.ini in USER_DIR. The first time, bring over what 1.0 saved in ~/.config."""
    path = USER_DIR / "settings.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    if not path.exists():
        old = QSettings(APP_ID, APP_ID)
        for key in old.allKeys():
            settings.setValue(key, old.value(key))
        settings.sync()
    return settings


def unit_of(code):
    return f"hide.me@{code}.service"


def code_of_unit(unit):
    found = re.fullmatch(r"hide\.me@(.+)\.service", unit or "")
    return found.group(1) if found else None


def active_locations():
    """Codes of hide.me@<code> units that are active/activating right now."""
    try:
        out = subprocess.run(
            ["systemctl", "list-units", "hide.me@*", "--plain", "--no-legend", "--no-pager"],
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
    names = [Path(p).name for p in glob.glob(str(config.UNIT_DIR / "*.wants" / "hide.me@*.service"))]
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
# Appearance: Light / Dark / System (applies the palettes from data_hm_vpn/theme.py)
# --------------------------------------------------------------------------
class Appearance:
    """Applies Light / Dark / System and remembers the choice.

    Light and Dark use Qt's Fusion style with our own palettes. System follows
    the desktop: with a native Qt style (e.g. Breeze) it simply restores it;
    with plain Fusion (AppImage) it picks light or dark from the
    desktop's preference."""

    MODES = ("light", "dark", "system")

    def __init__(self, app):
        self.app = app
        self.native_style = app.style().objectName()
        self.native_palette = QPalette(app.palette())
        self.settings = app_settings()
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

    def _fill(self, index, icon, parts, prefix=False):
        row = self.rows[index]
        lay = row.layout()
        while lay.count():
            item = lay.takeAt(0)
            old = item.widget()
            if old is not None:  # detach right away so nothing stale lingers on screen
                old.hide()
                old.setParent(None)
                old.deleteLater()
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
        """Replace the connection line only; the start-at-boot line stays visible."""
        self._fill(0, None, [text])
        self._text = "\n".join([text, *self._text.split("\n")[1:]])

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
            icon = dot_pixmap(True, green)
            parts = self._parts("Starts at boot:", by_name(enabled))
        else:
            icon = dot_pixmap(False, red)
            parts = ["Starts at boot:", f'<span style="color:{red.name()}">Disabled</span>']
        self._fill(1, icon, parts, prefix=True)
        lines.append("Starts at boot: " + (label(enabled) if enabled else "Disabled"))
        self._text = "\n".join(lines)


class CountryDelegate(QStyledItemDelegate):
    """Draws a country row (flag + text, as usual) and the three marks at its right end."""

    def __init__(self, view, marks):
        super().__init__(view)
        self.marks = marks

    @staticmethod
    def text_room(width, decoration):
        return max(20, width - MARK_AREA - decoration - 14)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)  # keep long text off the marks
        room = self.text_room(option.rect.width(), option.decorationSize.width())
        option.text = QFontMetrics(option.font).elidedText(option.text, Qt.TextElideMode.ElideRight, room)

    def mark_at(self, row, pos):
        """Which mark ('discord', 'reddit', 'star') is at `pos` in a row, or None."""
        for tag, box in mark_layout(row).items():
            if box.contains(pos):
                return tag
        return None

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        code = index.data(Qt.ItemDataRole.UserRole)
        pal = option.palette
        dark = pal.color(QPalette.ColorRole.Base).lightness() < 128
        boxes = mark_layout(option.rect)
        hover = getattr(option.widget, "hover", None)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & QStyle.StateFlag.State_Selected:
            # on the blue selected row, each group sits on a plate so grey and colours stay readable
            plate = pal.color(QPalette.ColorRole.Base)
            plate.setAlpha(238)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(plate)
            for group in (boxes["discord"].united(boxes["reddit"]), boxes["star"]):
                painter.drawRoundedRect(QRectF(group).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        for tag, box in boxes.items():
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            if hover == (code, tag):
                glow = pal.color(QPalette.ColorRole.Highlight)
                glow.setAlpha(60)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                painter.drawRoundedRect(QRectF(box).adjusted(1, 1, -1, -1), 6, 6)
            draw_mark(painter, tag, box, on, dark)
        painter.restore()


class CountryList(QListWidget):
    """The country list. A click on a mark toggles it and nothing else; right-click opens the menu."""

    markClicked = pyqtSignal(str, str)       # country code, 'discord' / 'reddit' / 'star'
    menuRequested = pyqtSignal(str, QPoint)  # country code, where to show the menu

    def __init__(self, marks):
        super().__init__()
        self.hover = None                    # (code, tag) under the mouse
        self.delegate = CountryDelegate(self, marks)
        self.setItemDelegate(self.delegate)
        self.viewport().setMouseTracking(True)

    def mark_under(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid():
            return None, None
        return idx.data(Qt.ItemDataRole.UserRole), self.delegate.mark_at(self.visualRect(idx), pos)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()  # the menu is about the row clicked; the selection stays where it is
            return
        if event.button() == Qt.MouseButton.LeftButton:
            code, tag = self.mark_under(event.position().toPoint())
            if tag:
                event.accept()
                self.markClicked.emit(code, tag)
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.mark_under(event.position().toPoint())[1]:
            self.mousePressEvent(event)  # a fast second click toggles again
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        code, tag = self.mark_under(event.position().toPoint())
        now = (code, tag) if tag else None
        if now != self.hover:
            self.hover = now
            self.viewport().update()
            if now:
                self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self.hover:
            self.hover = None
            self.viewport().update()
            self.viewport().unsetCursor()
        super().leaveEvent(event)

    def contextMenuEvent(self, event):
        if event.reason() == event.Reason.Keyboard:  # the Menu key: the current row
            idx = self.currentIndex()
            if idx.isValid():
                where = self.viewport().mapToGlobal(self.visualRect(idx).center())
                self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), where)
            return
        idx = self.indexAt(event.pos())
        if idx.isValid():
            self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), event.globalPos())

    def tip_for(self, code, tag):
        on = self.delegate.marks.is_favorite(code) if tag == "star" else self.delegate.marks.has_tag(code, tag)
        if tag == "star":
            return "Favorite (click to remove)" if on else "Add to favorites"
        service, where = tag.capitalize(), name_of(code)
        if on:
            return f"{service} works with {where} (click to turn off)"
        return f"Mark: {service} works with {where}"

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            pos = event.pos()
            code, tag = self.mark_under(pos)
            text = self.tip_for(code, tag) if tag else ""
            idx = self.indexAt(pos)
            if not tag and idx.isValid():  # long rows are shortened: the tooltip has the whole text
                full = idx.data(Qt.ItemDataRole.DisplayRole) or ""
                room = self.delegate.text_room(self.visualRect(idx).width(), self.iconSize().width())
                if QFontMetrics(self.font()).horizontalAdvance(full) > room:
                    text = full
            if text:
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)


class Window(QWidget):
    def __init__(self, appearance=None):
        super().__init__()
        self.appearance = appearance or Appearance(QApplication.instance())
        self.appearance.apply()
        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.setWindowIcon(app_icon())
        self.resize(460, 700)

        self.codes = load_codes()
        self.marks = Marks(USER_DIR / "marks.json")
        self.recent = parse_recent(self.appearance.settings.value("recent", ""))
        self.icons = {}
        self.active, self.enabled = set(), set()
        self.proc = None
        self.busy = False
        self.shown = False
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

        self.info_btn = QToolButton()
        self.info_btn.setIconSize(self.theme_btn.iconSize())
        self.info_btn.setFixedSize(self.theme_btn.size())
        self.info_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.info_btn.setAccessibleName("About")
        self.info_btn.setToolTip(f"About {APP_TITLE}")

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.search, 1)
        top.addWidget(self.info_btn)
        top.addWidget(self.theme_btn)
        root.addLayout(top)

        self.chips = ChipStrip()
        self.chips.picked.connect(self.pick_from_chip)
        self.chips.tabChanged.connect(lambda _tab: self.refresh_chips())
        root.addWidget(self.chips)

        self.listw = CountryList(self.marks)
        self.listw.markClicked.connect(self.toggle_mark)
        self.listw.menuRequested.connect(self.show_mark_menu)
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
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        self.btn_start.clicked.connect(self.do_start)
        self.btn_stop.clicked.connect(self.do_stop)
        self.btn_enable.clicked.connect(self.do_enable)
        self.btn_disable.clicked.connect(self.do_disable)

        # Information, not a setting: the hide.me client can't run a second tunnel properly.
        self.single_note = QLabel("Only one location at a time")
        self.single_note.setToolTip(
            "Start: stops any other running hide.me location first.\n"
            "Enable: disables any other location that starts at boot."
        )
        grid.addWidget(self.single_note, 2, 0)

        self.splash_box = QCheckBox("Show splash screen at start")
        self.splash_box.setChecked(splash_wanted())
        self.splash_box.toggled.connect(lambda on: self.appearance.settings.setValue("splash", on))
        grid.addWidget(self.splash_box, 2, 1)  # under "Disable at boot"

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
        left = LinkLabel(f"v{__version__}", "", lambda _url: self.updates.open())
        right = LinkLabel(LICENSE_NAME, LICENSE_URL, self.open_url)
        before, _, after = CREDIT.partition(AUTHOR)
        by, assist = QLabel(before.strip()), QLabel(after.strip())
        author = LinkLabel(AUTHOR, REPO_URL, self.open_url)
        for lab in (left, by, author, assist, right):
            lab.setFont(small)
            if isinstance(lab, LinkLabel):  # blue and underlined, like a web link
                font = lab.font()
                font.setUnderline(True)
                lab.setFont(font)
                lab.setForegroundRole(QPalette.ColorRole.Link)
            else:
                lab.setForegroundRole(QPalette.ColorRole.PlaceholderText)
                lab.setToolTip(f"{APP_TITLE} v{__version__}: unofficial, not affiliated with hide.me")
        left.setToolTip("Check for updates")
        mid = QHBoxLayout()
        mid.setSpacing(by.fontMetrics().horizontalAdvance(" "))
        mid.addStretch(1)
        for lab in (by, author, assist):
            mid.addWidget(lab)
        mid.addStretch(1)
        foot.addWidget(left, 1, Qt.AlignmentFlag.AlignLeft)  # only the text is clickable
        foot.addLayout(mid, 3)
        foot.addWidget(right, 1, Qt.AlignmentFlag.AlignRight)
        root.addLayout(foot)

        self.about = AboutOverlay(self, self.open_url, self.do_polkit)
        self.info_btn.clicked.connect(self.about.open)
        self.updates = UpdateOverlay(self, self.open_url)
        self.favfull = FavoritesFullOverlay(self)
        self.favfull.chosen.connect(self.swap_favorite)
        self.favfull.fill("xx", ["aa", "bb", "cc", "dd", "ee"])  # sample, to size the panel
        self.connecting = ConnectingOverlay(self)
        self.connecting.fallback = self.listw
        # never let the window get so short that the About or favorites panel is cut off
        self.setMinimumHeight(max(self.minimumSizeHint().height(),
                                  self.about.card.heightForWidth(self.about.card.width()) + 12,
                                  self.favfull.card.heightForWidth(self.favfull.card.width()) + 12,
                                  self.connecting.tallest() + 12))

        self.fill_list()
        self.refresh_chips()
        if self.marks.problem:
            self.log("✗ " + self.marks.problem)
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

    def showEvent(self, event):
        super().showEvent(event)
        if not self.shown:  # first time only: don't move the list while it is being browsed
            self.shown = True
            QTimer.singleShot(0, self.center_current)  # once the list has its real height

    def center_current(self):
        item = self.listw.currentItem()
        if item:
            self.listw.scrollToItem(item, QListWidget.ScrollHint.PositionAtCenter)

    # ---- appearance --------------------------------------------------------
    def update_theme_button(self):
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        self.theme_btn.setIcon(appearance_icon(self.appearance.mode, color))
        self.info_btn.setIcon(info_icon(color))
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

    def select_code(self, code, center=False):
        hint = QListWidget.ScrollHint.PositionAtCenter if center else QListWidget.ScrollHint.EnsureVisible
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                self.listw.setCurrentItem(it)
                self.listw.scrollToItem(it, hint)
                return

    # ---- favorites, service marks, recent ----------------------------------------
    def toggle_mark(self, code, mark):
        """Flip one mark of a country: 'discord', 'reddit' or 'star' (favorite)."""
        if mark == "star":
            if self.marks.is_favorite(code):
                self.marks.remove_favorite(code)
            elif self.marks.full():
                self.favfull.open_for(code, self.marks.favorites)  # swap one out instead
                return
            else:
                self.marks.add_favorite(code)
        else:
            self.marks.toggle_tag(code, mark)
        self.marks_changed()

    def swap_favorite(self, old, new):
        self.marks.replace_favorite(old, new)
        self.marks_changed()

    def marks_changed(self):
        if self.marks.error:
            self.log(f"✗ Could not save favorites and marks: {self.marks.error}")
        self.listw.viewport().update()
        self.refresh_chips()

    def build_mark_menu(self, code):
        menu = QMenu(self)
        head = menu.addAction(self.icon_for(code), name_of(code))
        head.setEnabled(False)
        menu.addSeparator()
        dark = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
        for tag, text in (("discord", "Discord works here"), ("reddit", "Reddit works here"),
                          ("star", "Favorite")):
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            act = menu.addAction(mark_icon(tag, True, dark), text)
            act.setCheckable(True)
            act.setChecked(on)
            act.setData(tag)
            act.triggered.connect(lambda _checked=False, c=code, t=tag: self.toggle_mark(c, t))
        return menu

    def popup_menu(self, menu, pos):
        menu.exec(pos)

    def show_mark_menu(self, code, pos):
        self.popup_menu(self.build_mark_menu(code), pos)

    def refresh_chips(self):
        if self.chips.tab == "favorites":
            codes = self.marks.favorites[:MARKS_MAX]
            count = f"{len(self.marks.favorites)}/{MARKS_MAX}" if codes else ""
        else:
            codes, count = self.recent, ""
        self.chips.show_codes(codes, set(self.codes), count)

    def pick_from_chip(self, code):
        """A chip was clicked: select that country, centred. Start still does the connecting."""
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                if it.isHidden():
                    self.search.clear()  # the search was hiding it
                self.select_code(code, center=True)
                return

    def record_recent(self, code):
        if not code:
            return
        self.recent = ([code] + [c for c in self.recent if c != code])[:RECENT_MAX]
        self.appearance.settings.setValue("recent", " ".join(self.recent))
        self.appearance.settings.sync()
        self.refresh_chips()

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
            self.update_buttons()
        if select and self.listw.currentItem() is None:
            for pool in (self.active, self.enabled):
                for code in sorted(pool):
                    self.select_code(code)
                    if self.current_code():
                        return

    def update_buttons(self, *_):
        code = self.current_code()
        for b in (self.btn_start, self.btn_enable):
            b.setEnabled(bool(code) and not self.busy)
        # Stop acts on whatever is connected, not on the selected country.
        self.btn_stop.setEnabled(bool(self.active) and not self.busy)
        running = " ".join(unit_of(c) for c in sorted(self.active))
        self.btn_stop.setToolTip(f"systemctl stop {running}" if running else "Nothing is connected")
        # Disable acts on whatever starts at boot, not on the selected country.
        self.btn_disable.setEnabled(bool(self.enabled) and not self.busy)
        boot = " ".join(unit_of(c) for c in sorted(self.enabled))
        self.btn_disable.setToolTip(f"systemctl disable {boot}" if boot else "Nothing starts at boot")
        if code:
            u = unit_of(code)
            self.btn_start.setToolTip(f"systemctl start {u}")
            self.btn_enable.setToolTip(f"systemctl enable {u}")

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
        script = START_SINGLE.replace("@UNIT@", u)
        self.run(privileged("start", [code], ["/bin/sh", "-c", script]),
                 f"start {u} (stopping other locations first)", u, make_job("start", [code]))

    def do_stop(self):
        codes = sorted(active_locations())
        units = [unit_of(c) for c in codes]
        if units:
            self.run(privileged("stop", codes, ["systemctl", "stop", *units]),
                     "systemctl stop " + " ".join(units), job=make_job("stop", codes))
        else:
            self.refresh_state(force=True)

    def do_enable(self):
        code = self.current_code()
        if not code:
            return
        u = unit_of(code)
        script = ENABLE_SINGLE.replace("@UNIT@", u).replace("@DIR@", shlex.quote(str(config.UNIT_DIR)))
        self.run(privileged("enable", [code], ["/bin/sh", "-c", script]),
                 f"enable {u} (disabling other locations first)", job=make_job("enable", [code]))

    def do_disable(self):
        codes = sorted(enabled_locations())
        units = [unit_of(c) for c in codes]
        if units:
            self.run(privileged("disable", codes, ["systemctl", "disable", *units]),
                     "systemctl disable " + " ".join(units), job=make_job("disable", codes))
        else:
            self.refresh_state(force=True)

    def do_polkit(self, action):
        """Install or remove the custom password window. This one run still uses the standard password window."""
        flag = "--install-polkit" if action == "install" else "--uninstall-polkit"
        self.run([*self_command(), flag], f"{action} the custom password message ({flag})",
                 job=make_job("polkit_install" if action == "install" else "polkit_remove"))

    def run(self, args, title, start_unit=None, job=None):
        if self.proc:
            return
        self.log(f"$ {title}")
        self.connecting.begin(job or make_job("other", label=title))  # before set_busy: it remembers who had the keyboard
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
        p.start("pkexec", args)

    def on_process_error(self, err):
        if err == QProcess.ProcessError.FailedToStart:
            self.log("✗ Could not run pkexec (is polkit installed?)")
            self.proc = None
            self.set_busy(False)
            self.refresh_state(force=True)
            self.connecting.fail("Is polkit installed?", "Could not run pkexec, the password helper.")

    def on_finished(self, code, start_unit):
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        if out:
            self.log(out)
        failure = None  # (what the panel says, what it adds) when the command did not work
        if code == 0:
            self.log("✓ Done")
            self.record_recent(code_of_unit(start_unit))
        elif code in (126, 127):
            self.log("✗ Authentication was cancelled or failed")
            failure = (out or "The command was not run.", "Authentication was cancelled or failed.")
        else:
            self.log(f"✗ Failed (exit code {code})")
            hint = ""
            if "not found" in out.lower() or "not-found" in out.lower():
                hint = "Is the hide.me CLI client installed? (github.com/eventure/hide.client.linux)\n"
                self.log("  " + hint.strip())
            elif start_unit:
                self.log_journal(start_unit)
            failure = (hint + (out or f"Exit code {code}"), None)
        self.set_busy(False)
        self.refresh_state(force=True)
        self.about.refresh_password()
        if failure:
            self.connecting.fail(*failure)
        else:
            self.connecting.succeed()

    def log_journal(self, unit):
        try:
            tail = subprocess.run(
                ["journalctl", "-u", unit, "-n", "10", "--no-pager", "-o", "cat"],
                capture_output=True, text=True, timeout=5, env=clean_env(),
            ).stdout.strip()
        except Exception:
            return
        if tail:
            self.log("— last log lines —\n" + tail)

    # ---- links -----------------------------------------------------------
    def open_url(self, url):
        """Open a web page in the default browser."""
        self.log(f"Opening {url}")
        try:  # clean_env: the AppImage's libraries must not leak into the browser
            subprocess.Popen(["xdg-open", url], env=clean_env(), start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            if not QDesktopServices.openUrl(QUrl(url)):
                self.log("✗ Could not open a browser. Copy the address above.")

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
        self.refresh_chips()
        self.log(f"✓ List updated: {len(codes)} locations (cache: {CACHE_FILE})")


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


def main():
    installed = desktop_file_installed()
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
        app.setDesktopFileName(APP_ID)
    app.setWindowIcon(app_icon())
    splash = make_splash()
    if splash:
        splash.show()
        app.processEvents()  # paint it before building the main window
    win = Window()

    def open_window():
        win.show()
        if splash:
            splash.close()

    if splash:
        splash.done.connect(open_window)
        splash.start()  # after Window() is built, so the bar doesn't jump
    else:
        open_window()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
