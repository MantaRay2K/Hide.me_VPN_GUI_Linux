"""The pop-up panels over the window: About, Update, Settings, Favorites-full and Connecting."""

from pathlib import Path

from PyQt6.QtCore import QEvent, QRectF, QSize, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from data_hm_vpn import appinstall, globecfg, i18n, language, logfile, placemap, updater
from data_hm_vpn.flags import flag_pixmap
from data_hm_vpn.config import CREDIT, LICENSE_NAME, LICENSE_URL, RELEASES_URL, REPO_URL, __version__
from data_hm_vpn.countries import name_of
from data_hm_vpn.i18n import t
from data_hm_vpn.marks import MARKS_MAX
from data_hm_vpn.polkit import polkit_state
from data_hm_vpn.styledtabs import StyledTabs
from data_hm_vpn.theme import info_icon
from data_hm_vpn.updatecheck import ReleaseCheck, version_tuple
from data_hm_vpn.widgets import Banner, ChipButton, ProgressBanner, SettingsBanner, StatusPill, ToggleSwitch, WarningBanner


# What the connecting panel says for each command is in the language files: job.<kind>.<field>.
JOB_FIELDS = ("title_working", "title_done", "title_error", "text_working", "text_done", "text_error")


ERROR_LINES, ERROR_CHARS = 4, 160   # how much of a command's error the panel shows (the log has it all)


RESULT_MS = 1500                    # how long a success stays on screen


def make_job(kind, codes=(), label=""):
    """What the connecting panel shows for one command: its words, and the flag when it is about one country."""
    one = codes[0] if len(codes) == 1 else None
    name = name_of(one) if one else (t("connecting.n_locations", n=len(codes)) if codes else label)
    word = {field: t(f"job.{kind}.{field}", name=name) for field in JOB_FIELDS}
    return {"code": one, "number": one.upper() if one else "VPN",
            "titles": {"working": word["title_working"], "done": word["title_done"], "error": word["title_error"]},
            "texts": {"working": word["text_working"], "done": word["text_done"], "error": word["text_error"]}}


def shorten(text):
    """The first few lines of a command's output, short enough for the panel."""
    text = "\n".join([ln.strip() for ln in text.splitlines() if ln.strip()][:ERROR_LINES])
    return text if len(text) <= ERROR_CHARS else text[:ERROR_CHARS - 1].rstrip() + "…"


class Overlay(QWidget):
    """A small panel over the middle of the main window.

    It is drawn inside the window rather than being a window of its own, so it is
    always centred (Wayland does not let an app place its windows). A click outside
    the panel, Esc, or switching to another app closes it.
    """

    WIDTH = 330   # the card's width; a panel with wider rows says its own
    keep_open = False   # True while a file window of this panel is open (that window takes the focus, and the panel must not close)

    def __init__(self, parent):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.before = None  # what had the keyboard before we opened
        self.stops = []     # what Tab moves between
        self.card = QWidget(self)
        self.card.setFixedWidth(self.WIDTH)
        centre = QGridLayout(self)
        centre.addWidget(self.card, 0, 0, Qt.AlignmentFlag.AlignCenter)
        parent.installEventFilter(self)  # follow its size and focus
        self.hide()

    def banner_layout(self, banner=None):
        """Put the banner at the top of the panel; return the layout to fill below it."""
        box = QVBoxLayout(self.card)
        box.setContentsMargins(0, 0, 0, 16)
        box.setSpacing(0)
        box.addWidget(banner if banner is not None else Banner())
        body = QVBoxLayout()
        body.setContentsMargins(20, 14, 20, 0)
        body.setSpacing(8)
        box.addLayout(body)
        return body

    def add_buttons(self, body, *actions):
        """Two (text, action) buttons side by side, and Close centred below them."""
        row = QHBoxLayout()
        buttons = []
        for text, action in actions:
            b = QPushButton(text)
            b.clicked.connect(action)
            row.addWidget(b, 1)
            buttons.append(b)
        body.addLayout(row)
        self.btn_close = QPushButton(t("button.close"))
        self.btn_close.clicked.connect(self.dismiss)
        self.btn_close.setMinimumWidth(130)
        body.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignHCenter)
        self.stops = [*buttons, self.btn_close]
        for b in self.stops:
            b.setMinimumHeight(32)
            b.setAutoDefault(True)  # Enter presses it
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        return buttons

    def retranslate(self):
        """Put the texts in the current language (each panel adds its own; runs every time it opens)."""
        if hasattr(self, "btn_close"):
            self.btn_close.setText(t("button.close"))
        for banner in self.findChildren(Banner):
            banner.retranslate()

    def fit_width(self):
        """The panel's usual width (330 pixels); wider only when the buttons need it (long translations), never wider than the window."""
        layout = self.card.layout()
        if layout is not None:
            layout.invalidate()   # right after a text change Qt still remembers the old sizes
            layout.activate()
        need = layout.minimumSize().width() if layout is not None else 0
        room = max(self.parentWidget().width() - 24, self.WIDTH)
        self.card.setFixedWidth(min(max(self.WIDTH, need), room))

    NAME = "Panel"   # each panel says its own name, for the log file

    def open(self):
        logfile.event("ui", f"{self.NAME} opened")
        self.retranslate()
        self.fit_width()
        self.before = QApplication.focusWidget()
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.setFocus()

    def dismiss(self):
        self.hide()
        if self.before:
            self.before.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        elif (event.type() == QEvent.Type.WindowDeactivate and self.isVisible() and QApplication.activePopupWidget() is None
              and not self.keep_open):
            self.dismiss()      # (an open drop-down list is part of the panel, not another app)
        return False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 140))  # dim the app behind
        p.setPen(QPen(self.palette().color(QPalette.ColorRole.Mid), 1))
        p.setBrush(self.palette().color(QPalette.ColorRole.Window))
        p.drawRoundedRect(QRectF(self.card.geometry()), 10, 10)
        p.end()

    def mousePressEvent(self, event):
        event.accept()  # never let a click reach the buttons underneath
        if not self.card.geometry().contains(event.position().toPoint()):
            self.dismiss()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()

    def focusNextPrevChild(self, forward):  # Tab stays inside the panel
        step = 1 if forward else -1
        current = QApplication.focusWidget()
        i = self.stops.index(current) if current in self.stops else (-1 if forward else 0)
        for _ in range(len(self.stops)):            # (what is hidden or switched off cannot take the keyboard: skip it)
            i = (i + step) % len(self.stops)
            if self.stops[i].isVisible() and self.stops[i].isEnabled():
                self.stops[i].setFocus(Qt.FocusReason.TabFocusReason)
                break
        return True


class AboutOverlay(Overlay):
    """What this program is, who made it, and its license."""

    NAME = "About window"   # for the log file

    def __init__(self, parent, on_open):
        super().__init__(parent)
        body = self.banner_layout()
        self.summary = QLabel()
        self.note = QLabel()
        self.note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        for lab in (self.summary, self.note, QLabel(CREDIT)):
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setWordWrap(True)
            body.addWidget(lab)
        body.addSpacing(4)
        self.btn_github, self.btn_license = self.add_buttons(
            body,
            ("", lambda: on_open(REPO_URL)),
            ("", lambda: on_open(LICENSE_URL)))
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.summary.setText(t("about.summary"))
        self.note.setText(t("about.not_affiliated"))
        self.btn_github.setText(t("button.github"))
        self.btn_license.setText(t("about.license", license=LICENSE_NAME))


class UpdateOverlay(Overlay):
    """Opened by the version number: is there a newer release?"""

    NAME = "Update window"   # for the log file

    report = pyqtSignal(str)   # one English line about every check, for the log window
    update_requested = pyqtSignal(str)   # the Update button: the tag of the release to get (the main window opens the update window)

    def __init__(self, parent, on_open):
        super().__init__(parent)
        self.latest_tag = ""      # the newest release the last check found
        self.checking = False
        self.quiet = False        # True: the check at start, which opens this panel only if there is news
        self.may_open = None      # asked before opening the panel on its own: is the window free?
        self.checker = ReleaseCheck()
        self.checker.done.connect(self.show_result)

        body = self.banner_layout()

        self.pill = StatusPill()
        self.detail = QLabel()
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setWordWrap(True)      # a long translation goes on a second line
        self.detail.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        body.addWidget(self.pill)
        body.addWidget(self.detail)
        body.addSpacing(4)

        self.btn_update = QPushButton()             # only when there is a newer release and this is an AppImage (see show_result)
        self.btn_update.clicked.connect(lambda: self.update_requested.emit(self.latest_tag))
        self.btn_update.setVisible(False)
        body.addWidget(self.btn_update)
        self.btn_releases, self.btn_github = self.add_buttons(
            body,
            ("", lambda: on_open(RELEASES_URL)),
            ("", lambda: on_open(REPO_URL)))
        self.stops.insert(0, self.btn_update)       # (Tab skips it while it is hidden)
        self.btn_update.setMinimumHeight(32)
        self.btn_update.setAutoDefault(True)
        self.btn_update.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.btn_releases.setText(t("update.releases"))
        self.btn_github.setText(t("button.github"))
        self.btn_update.setText(t("update.now"))
        if self.latest_tag and not self.btn_update.isHidden():
            self.detail.setText(t("update.available_detail_now", mine=__version__, latest=updater.version_text(self.latest_tag)))

    def open(self):
        self.quiet = False     # the person asked: show the answer whatever it is
        super().open()
        if not self.checking:  # ask again each time the window is opened
            self.begin()

    def check_quietly(self, may_open=None):
        """At start: ask in the background. The panel opens by itself only if a newer release exists
        (and may_open() says no other panel is in the way); otherwise only the log says what happened."""
        if self.checking:
            return
        self.quiet = True
        self.may_open = may_open
        self.begin()

    def begin(self):
        self.checking = True
        self.btn_update.setVisible(False)
        self.pill.show_state("checking", t("update.checking"))
        self.detail.setText(t("update.asking"))
        self.detail.setToolTip("")
        self.checker.start()

    def show_result(self, tag, error):
        self.checking = False
        quiet, self.quiet = self.quiet, False
        what = "Update check at start" if quiet else "Update check"
        if error:
            self.btn_update.setVisible(False)
            self.pill.show_state("error", t("update.error"))
            self.detail.setText(t("update.error_detail"))
            self.detail.setToolTip(error)
            self.report.emit(f"{what} failed: {error}")
            return
        latest, mine = version_tuple(tag), version_tuple(__version__)
        number = ".".join(map(str, latest))
        news = latest > mine
        self.latest_tag = tag
        done = updater.updated_to()
        waiting = news and done is not None and latest <= done[0]      # an update of this run already put it in place
        can_update = news and updater.can_update() and not waiting
        self.btn_update.setVisible(can_update)
        if waiting:
            self.pill.show_state("current", t("update.waiting", latest=number))
            self.detail.setText(t("update.waiting_installed" if done[1] == "installed" else "update.waiting_portable",
                                  mine=__version__, latest=number, name=Path(done[2]).name))
            self.report.emit(f"{what}: v{number} is already in place, it runs from the next start (you run v{__version__})")
        elif news:
            self.pill.show_state("update", t("update.available", latest=number))
            self.detail.setText(t("update.available_detail_now" if can_update else "update.available_detail", mine=__version__, latest=number))
            self.report.emit(f"{what}: v{number} is available (you have v{__version__})")
        elif latest < mine:
            self.pill.show_state("newer", t("update.newer"))
            self.detail.setText(t("update.latest", latest=number))
            self.report.emit(f"{what}: v{__version__} is newer than the latest release (v{number})")
        else:
            self.pill.show_state("current", t("update.current"))
            self.detail.setText(t("update.latest", latest=number))
            self.report.emit(f"{what}: up to date (latest release v{number})")
        if quiet and news and not self.isVisible():
            if self.may_open is None or self.may_open():
                Overlay.open(self)   # not self.open(): that would ask GitHub a second time
            else:
                self.report.emit("Open the version number (bottom left) to read about the update")


class SettingsOverlay(Overlay):
    """The cog button, in four tabs: General (language and the options), VPN (the hide.me list update; the program's own options
    come at v3.0), Globe+Map (the way to the globe settings and its two options, English only; then the map under the globe) and
    Installs (the custom password message)."""

    NAME = "Settings window"   # for the log file
    WIDTH = 420
    GLOBE_BUTTON = "Globe Advanced Settings"   # English only, like the window it opens and the two globe options below it

    globeRequested = pyqtSignal()

    def __init__(self, parent, actions, state):
        """`actions`: what the window does for each control (language, splash, updates, layout, password);
        `state`: what each control shows when the panel opens (splash, updates, layout, full)."""
        super().__init__(parent)
        self.actions, self.state = actions, state
        self.password_action = "install"
        body = self.banner_layout(SettingsBanner())
        body.setSpacing(9)
        body.setContentsMargins(24, 18, 24, 0)

        self.lang_label, self.splash_label, self.updates_label, self.layout_label = QLabel(), QLabel(), QLabel(), QLabel()
        self.tray_label, self.ip_label, self.auto_label, self.hidden_label = QLabel(), QLabel(), QLabel(), QLabel()
        self.autoupd_label = QLabel()
        self.lang_box, self.layout_box = QComboBox(), QComboBox()
        self.lang_box.setIconSize(QSize(20, 15))
        for box in (self.lang_box, self.layout_box):
            box.setMinimumWidth(150)
            box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_box.activated.connect(self.language_picked)
        for key, text in (("full", "settings.layout_full"), ("compact", "settings.layout_compact"), ("last", "settings.layout_last")):
            self.layout_box.addItem("", key)
        self.layout_box.activated.connect(self.layout_picked)
        self.splash_switch, self.updates_switch = ToggleSwitch(), ToggleSwitch()
        self.splash_switch.toggled.connect(actions["splash"])
        self.updates_switch.toggled.connect(actions["updates"])
        self.autoupd_switch = ToggleSwitch()          # auto update (2.5): only for the installed copy; it keeps the check at start on
        self.autoupd_switch.toggled.connect(actions["autoupdate"])
        self.autoupd_switch.toggled.connect(lambda _on: self.refresh_autoupdate())
        self.tray_switch = ToggleSwitch()
        self.tray_switch.toggled.connect(actions["tray"])
        self.ip_switch = ToggleSwitch()
        self.ip_switch.toggled.connect(actions["ip"])
        self.auto_switch = ToggleSwitch()             # auto start at boot (2.5)
        self.auto_switch.toggled.connect(actions["autostart"])
        self.hidden_switch = ToggleSwitch()           # ... and then without a window, only the tray icon
        self.hidden_switch.toggled.connect(actions["autostart_hidden"])
        self.auto_switch.toggled.connect(lambda _on: self.refresh_hidden_switch())
        self.tray_switch.toggled.connect(lambda _on: self.refresh_hidden_switch())
        self.tabs = StyledTabs()               # General | VPN | Globe+Map | Installs
        general, gen = self.make_page()
        vpn_page, vpn = self.make_page()
        globe_page, glo = self.make_page()
        installs, ins = self.make_page()
        for label, control in ((self.lang_label, self.lang_box), (self.splash_label, self.splash_switch),
                               (self.updates_label, self.updates_switch), (self.autoupd_label, self.autoupd_switch),
                               (self.layout_label, self.layout_box),
                               (self.tray_label, self.tray_switch), (self.ip_label, self.ip_switch), (self.auto_label, self.auto_switch),
                               (self.hidden_label, self.hidden_switch)):
            gen.addLayout(self.row(label, control))
        gen.addStretch(1)

        self.cli_line = QLabel()          # the hide.me CLI program: its state and one button to install it
        self.cli_line.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.cli_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cli_line.setWordWrap(True)
        self.btn_cli = QPushButton()
        self.btn_cli.clicked.connect(lambda: actions["cli"]())
        self.password_line = QLabel()     # the custom password window: its state and one button for it
        self.password_line.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.password_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.password_line.setWordWrap(True)
        self.btn_password = QPushButton()
        self.btn_password.clicked.connect(lambda: actions["password"](self.password_action))
        self.app_line = QLabel()          # hide.me VPN itself in the application launcher (2.5): its state, one button, what it does
        self.app_line.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.app_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.app_line.setWordWrap(True)
        self.btn_app = QPushButton()
        self.btn_app.clicked.connect(lambda: actions["app"]())
        self.app_busy = ""                # the words while the install or the uninstall is running
        self.app_failed = ""              # the error of the last try, shown in the state line
        self.btn_globe = QPushButton(self.GLOBE_BUTTON)
        self.btn_globe.clicked.connect(self.open_globe)
        self.globe_hint = QLabel()
        self.globe_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.globe_hint.setWordWrap(True)
        self.globe_hint.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        small = self.globe_hint.font()
        if small.pointSizeF() > 0:
            small.setPointSizeF(max(7.0, small.pointSizeF() - 1.0))
        self.globe_hint.setFont(small)
        self.engine_note = QLabel()            # what the chosen engine does on this computer (English only)
        self.engine_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.engine_note.setWordWrap(True)
        self.engine_note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.engine_note.setFont(small)
        self.btn_close = QPushButton()
        self.btn_close.clicked.connect(self.dismiss)
        self.btn_close.setMinimumWidth(130)
        # the VPN tab (2.5): the update button moved here from the main window; a short line says how it went (the main window's log is under this panel)
        self.btn_update = QPushButton()
        self.btn_update.clicked.connect(lambda: actions["update_list"]())
        self.list_state = None            # None, or (kind, number): the last thing that happened to the list
        self.list_note = QLabel()
        self.list_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_note.setWordWrap(True)
        self.list_note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.list_note.setFont(small)
        self.vpn_soon = QLabel()
        self.vpn_soon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vpn_soon.setWordWrap(True)
        self.vpn_soon.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        big = self.vpn_soon.font()
        if big.pointSizeF() > 0:
            big.setPointSizeF(big.pointSizeF() + 2.0)
        self.vpn_soon.setFont(big)
        self.app_note = QLabel()           # what the install / uninstall button does (Installs tab)
        self.app_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.app_note.setWordWrap(True)
        self.app_note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.app_note.setFont(small)
        vpn.addWidget(self.btn_update)
        vpn.addWidget(self.list_note)
        vpn.addStretch(1)
        vpn.addWidget(self.vpn_soon)
        vpn.addStretch(1)
        ins.addWidget(self.cli_line)
        ins.addWidget(self.btn_cli)
        ins.addSpacing(10)
        ins.addWidget(self.app_line)
        ins.addWidget(self.btn_app)
        ins.addWidget(self.app_note)
        ins.addSpacing(10)
        ins.addWidget(self.password_line)
        ins.addWidget(self.btn_password)
        ins.addStretch(1)
        # the two globe options (English only, like the globe settings)
        self.engine_label, self.home_label = QLabel("Globe Engine Type"), QLabel("Select your country for globe start point")
        self.engine_box, self.home_box = QComboBox(), QComboBox()
        for code, name in globecfg.ENGINES:
            self.engine_box.addItem(name, code)
        self.home_box.setIconSize(QSize(20, 15))
        self.home_box.setMaxVisibleItems(15)
        for box in (self.engine_box, self.home_box):
            box.setMinimumWidth(150)
            box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.engine_box.activated.connect(lambda i: self.actions["engine"](self.engine_box.itemData(i)))
        self.home_box.activated.connect(lambda i: self.actions["home"](self.home_box.itemData(i)))
        self.engine_label.setAccessibleName("Globe Engine Type")
        self.engine_box.setAccessibleName("Globe Engine Type")
        self.home_box.setAccessibleName("Select your country for globe start point")
        self.globe_rows = [self.engine_label, self.engine_box, self.home_label, self.home_box]
        # the map under the globe: a switch, the kind, and a note with the pros and cons of the kind chosen
        self.map_label, self.map_type_label = QLabel(), QLabel()
        self.map_switch, self.map_box = ToggleSwitch(), QComboBox()
        for kind in placemap.TYPES:
            self.map_box.addItem("", kind)
        self.map_box.setMinimumWidth(150)
        self.map_box.setCursor(Qt.CursorShape.PointingHandCursor)
        self.map_switch.toggled.connect(self.map_switched)
        self.map_box.activated.connect(self.map_type_picked)
        self.ip_switch.toggled.connect(lambda _on: self.refresh_map())     # (the window has already acted: the state is new)
        self.map_dark_label, self.map_dark_switch = QLabel(), ToggleSwitch()      # the last option: the OpenStreetMap pieces made dark
        self.map_dark_switch.toggled.connect(self.map_dark_switched)
        self.map_note = QLabel()
        self.map_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.map_note.setWordWrap(True)
        self.map_note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.map_note.setFont(small)
        self.map_rows = [self.map_label, self.map_switch, self.map_type_label, self.map_box, self.map_note, self.map_dark_label, self.map_dark_switch]
        glo.addWidget(self.btn_globe)
        glo.addWidget(self.globe_hint)
        glo.addLayout(self.row(self.engine_label, self.engine_box))
        glo.addWidget(self.engine_note)
        glo.addLayout(self.row(self.home_label, self.home_box))
        glo.addLayout(self.row(self.map_label, self.map_switch))
        glo.addLayout(self.row(self.map_type_label, self.map_box))
        glo.addWidget(self.map_note)
        glo.addLayout(self.row(self.map_dark_label, self.map_dark_switch))
        glo.addStretch(1)
        for page in (general, vpn_page, globe_page, installs):
            self.tabs.addTab(page, "")          # the titles are set in retranslate
        body.addWidget(self.tabs)
        body.addSpacing(6)
        body.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignHCenter)
        for b in (self.btn_update, self.btn_cli, self.btn_app, self.btn_password, self.btn_globe, self.btn_close):
            b.setMinimumHeight(32)
            b.setAutoDefault(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stops = [self.tabs.tabBar(), self.lang_box, self.splash_switch, self.updates_switch, self.autoupd_switch, self.layout_box, self.tray_switch,
                      self.ip_switch, self.auto_switch, self.hidden_switch, self.btn_update, self.btn_globe, self.engine_box, self.home_box, self.map_switch, self.map_box, self.map_dark_switch, self.btn_cli, self.btn_app, self.btn_password, self.btn_close]
        self.retranslate()
        self.refresh()

    def make_page(self):
        """A tab's page: a column that starts at the top."""
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(12, 14, 12, 12)
        column.setSpacing(9)
        return page, column

    def fit_tabs(self):
        """A tab widget does not know that a text which wraps is taller when the room is narrow, so the tallest page decides
        the height here (nothing is cut off, whatever the language)."""
        width = self.card.width() - 48 - 2          # the card's side margins and the border of the tab pane
        need = max(self.tabs.widget(i).layout().totalHeightForWidth(width) for i in range(self.tabs.count()))
        self.tabs.findChild(QStackedWidget).setMinimumHeight(need)

    def fit_width(self):
        super().fit_width()
        self.fit_tabs()

    def row(self, label, control):
        """A name on the left, its control on the right."""
        label.setWordWrap(True)          # a long translation goes on a second line
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(label, 1)           # no alignment flag: the label may take all the room, so a long text wraps right
        row.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return row

    def retranslate(self):
        super().retranslate()
        self.lang_label.setText(t("settings.language"))
        self.splash_label.setText(t("main.splash"))
        self.updates_label.setText(t("main.updates_at_start"))
        self.layout_label.setText(t("settings.layout"))
        self.tray_label.setText(t("settings.tray"))
        tip = t("settings.tray_tip") if self.state["tray_ok"]() else t("settings.tray_none")
        self.tray_label.setToolTip(tip)
        self.tray_switch.setToolTip(tip)
        self.ip_label.setText(t("settings.ip"))
        self.ip_label.setToolTip(t("settings.ip_tip"))
        self.ip_switch.setToolTip(t("settings.ip_tip"))
        self.auto_label.setText(t("settings.autostart"))
        self.auto_label.setToolTip(t("settings.autostart_tip"))
        self.auto_switch.setToolTip(t("settings.autostart_tip"))
        self.hidden_label.setText(t("settings.autostart_hidden"))
        self.hidden_label.setToolTip(t("settings.autostart_hidden_tip"))
        self.hidden_switch.setToolTip(t("settings.autostart_hidden_tip"))
        self.tabs.setTabText(0, t("settings.tab_general"))
        self.tabs.setTabText(1, t("settings.tab_vpn"))
        self.tabs.setTabText(2, "Globe+Map")           # English only, like the globe settings on that tab
        self.tabs.setTabText(3, t("settings.tab_installs"))
        self.btn_update.setText(t("main.update_list"))
        self.vpn_soon.setText(t("settings.vpn_soon"))
        self.show_list_state(self.list_state)
        self.updates_label.setToolTip(t("main.updates_at_start_tip"))
        self.updates_switch.setToolTip(t("main.updates_at_start_tip"))
        self.autoupd_label.setText(t("settings.autoupdate"))
        tip = t("settings.autoupdate_tip") if self.state["autoupdate_ok"]() else t("settings.autoupdate_need") + "\n" + t("settings.autoupdate_tip")
        self.autoupd_label.setToolTip(tip)
        self.autoupd_switch.setToolTip(tip)
        for i, key in enumerate(("settings.layout_full", "settings.layout_compact", "settings.layout_last")):
            self.layout_box.setItemText(i, t(key))
        self.globe_hint.setText(t("settings.globe_hint"))
        self.map_label.setText(t("settings.map_show"))
        self.map_label.setToolTip(t("settings.map_show_tip"))
        self.map_switch.setToolTip(t("settings.map_show_tip"))
        self.map_type_label.setText(t("settings.map_type"))
        self.map_dark_label.setText(t("settings.map_dark"))
        self.map_dark_label.setToolTip(t("settings.map_dark_tip"))
        self.map_dark_switch.setToolTip(t("settings.map_dark_tip"))
        self.map_dark_switch.setAccessibleName(self.map_dark_label.text())
        for i, key in enumerate(("settings.map_offline", "settings.map_osm")):
            self.map_box.setItemText(i, t(key))
        self.map_switch.setAccessibleName(self.map_label.text())
        self.map_box.setAccessibleName(self.map_type_label.text())
        self.refresh_map_note()
        for control, label in ((self.lang_box, self.lang_label), (self.splash_switch, self.splash_label),
                               (self.updates_switch, self.updates_label), (self.autoupd_switch, self.autoupd_label),
                               (self.layout_box, self.layout_label),
                               (self.tray_switch, self.tray_label), (self.ip_switch, self.ip_label), (self.auto_switch, self.auto_label),
                               (self.hidden_switch, self.hidden_label)):
            control.setAccessibleName(label.text())
        self.btn_cli.setToolTip(t("settings.cli_install_tip"))
        self.refresh_cli()
        self.refresh_app()
        self.refresh_password()

    def refresh_autoupdate(self):
        """Auto update only exists for the installed copy; while it is on, "Check for updates at start" is on and cannot be turned off."""
        ok = bool(self.state["autoupdate_ok"]())
        self.autoupd_switch.setEnabled(ok)
        locked = ok and self.autoupd_switch.isChecked()
        if locked:
            self.updates_switch.blockSignals(True)
            self.updates_switch.setChecked(True)
            self.updates_switch.slid = 1.0
            self.updates_switch.blockSignals(False)
        self.updates_switch.setEnabled(not locked)

    def refresh_hidden_switch(self):
        """"Auto start hidden in the system tray" only makes sense with auto start on and a tray icon to open the window from."""
        self.hidden_switch.setEnabled(self.auto_switch.isChecked() and self.tray_switch.isChecked() and self.state["tray_ok"]())

    def refresh_app(self):
        """Installs tab: is hide.me VPN in the application launcher? One button installs or uninstalls it. Only an AppImage can do it."""
        mode = appinstall.state()
        words = {"script": ("settings.app_script", "", ""),
                 "missing": ("settings.app_missing", "settings.app_install", "settings.app_note_install"),
                 "installed": ("settings.app_installed", "settings.app_uninstall", "settings.app_note_uninstall")}[mode]
        line = self.app_busy or (t("settings.app_failed", error=self.app_failed) if self.app_failed else t(words[0]))
        self.app_line.setText(line)
        self.btn_app.setHidden(mode == "script")
        self.app_note.setHidden(mode == "script")
        self.btn_app.setEnabled(not self.app_busy)
        if mode != "script":
            self.btn_app.setText(t(words[1]))
            self.app_note.setText(t(words[2]))
        self.fit_tabs()

    def set_app_busy(self, words="", error=""):
        """The main window: the install or uninstall is running (`words`), or it ended (with `error`, if it failed)."""
        self.app_busy, self.app_failed = words, error
        self.refresh_app()

    def refresh_cli(self):
        """The line says whether the hide.me CLI program is installed. The button is always there: Install, or (when it is
        installed) Reinstall / update, which runs the same command."""
        installed = self.state["cli_installed"]() if "cli_installed" in self.state else True
        self.cli_line.setText(t("settings.cli_installed" if installed else "settings.cli_missing"))
        self.btn_cli.setText(t("settings.cli_update" if installed else "settings.cli_install"))

    def refresh_engine_note(self):
        text = self.state["engine_note"]() if "engine_note" in self.state else ""
        self.engine_note.setText(text)
        self.engine_note.setVisible(bool(text) and bool(self.state["homes"]()))
        self.fit_tabs()

    def refresh_password(self):
        words = {"none": ("install", t("about.password_standard"), t("about.password_install")),
                 "installed": ("remove", t("about.password_custom"), t("about.password_remove")),
                 "outdated": ("install", t("about.password_outdated"), t("about.password_update"))}
        current = polkit_state()
        self.password_line.setHidden(current not in words)
        self.btn_password.setHidden(current not in words)
        if current in words:
            self.password_action, line, button = words[current]
            self.password_line.setText(line)
            self.btn_password.setText(button)

    def refresh(self):
        """The controls show what is saved right now (the full window decides whether the globe settings can open)."""
        self.lang_box.blockSignals(True)
        self.lang_box.clear()
        for code, name in language.available().items():
            self.lang_box.addItem(language.flag_icon(code), name, code)
        self.lang_box.setCurrentIndex(max(0, self.lang_box.findData(i18n.current())))
        self.lang_box.blockSignals(False)
        self.tray_switch.setEnabled(self.state["tray_ok"]())      # greyed out on a desktop without a system tray
        for switch, on in ((self.splash_switch, self.state["splash"]()), (self.updates_switch, self.state["updates"]()),
                           (self.tray_switch, self.state["tray"]()), (self.ip_switch, self.state["ip"]()), (self.auto_switch, self.state["autostart"]()),
                           (self.hidden_switch, self.state["autostart_hidden"]()), (self.autoupd_switch, self.state["autoupdate"]())):
            switch.blockSignals(True)
            switch.setChecked(on)
            switch.slid = 1.0 if on else 0.0
            switch.blockSignals(False)
        self.refresh_hidden_switch()
        self.refresh_autoupdate()
        self.layout_box.setCurrentIndex(max(0, self.layout_box.findData(self.state["layout"]())))
        self.refresh_cli()
        self.refresh_app()
        self.refresh_password()
        homes = self.state["homes"]()          # without the map data there is no globe: its two options are hidden
        for widget in self.globe_rows:
            widget.setVisible(bool(homes))
        self.engine_box.setCurrentIndex(max(0, self.engine_box.findData(self.state["engine"]())))
        self.refresh_engine_note()
        self.home_box.clear()
        for code, name in homes:
            pixmap = flag_pixmap(code, 20, 15)
            self.home_box.addItem(QIcon(pixmap) if pixmap else QIcon(), name, code)
        self.home_box.setCurrentIndex(max(0, self.home_box.findData(self.state["home"]())))
        full = self.state["full"]()
        self.btn_globe.setEnabled(full)
        self.globe_hint.setVisible(not full)
        for widget in self.map_rows:                    # the map is part of the full window, which needs the map data
            widget.setVisible(bool(homes))
        self.refresh_map()

    def refresh_map(self):
        """The switch and the kind show what is saved; the kind is greyed out while the map is off."""
        if "map_show" not in self.state:
            return
        on = self.state["map_show"]()
        self.map_switch.blockSignals(True)
        self.map_switch.setChecked(on)
        self.map_switch.slid = 1.0 if on else 0.0
        self.map_switch.blockSignals(False)
        self.map_box.setCurrentIndex(max(0, self.map_box.findData(self.state["map_type"]())))
        self.map_box.setEnabled(on)
        self.map_type_label.setEnabled(on)
        dark = self.state["map_dark"]()
        self.map_dark_switch.blockSignals(True)
        self.map_dark_switch.setChecked(dark)
        self.map_dark_switch.slid = 1.0 if dark else 0.0
        self.map_dark_switch.blockSignals(False)
        usable = on and self.state["map_type"]() == "osm"           # the offline map is always dark
        self.map_dark_switch.setEnabled(usable)
        self.map_dark_label.setEnabled(usable)
        self.refresh_map_note()

    def refresh_map_note(self):
        """Under the map options: what the chosen kind is good and bad at (and, if so, that the map needs the IP block)."""
        if "map_type" not in self.state:
            return
        kind = self.state["map_type"]()
        text = t("settings.map_note_osm" if kind == "osm" else "settings.map_note_offline")
        if not self.state["ip"]():
            text += "\n" + t("settings.map_needs_ip", name=t("settings.ip"))
        self.map_note.setText(text)
        self.map_note.setEnabled(self.state["map_show"]())
        self.fit_tabs()

    def map_switched(self, on):
        self.actions["map_show"](on)
        self.refresh_map()

    def map_dark_switched(self, on):
        self.actions["map_dark"](on)
        self.refresh_map()

    def map_type_picked(self, index):
        self.actions["map_type"](self.map_box.itemData(index))
        self.refresh_map()

    def show_list_state(self, state):
        """The line under the update button: state is None, (\"busy\", 0), (\"done\", number of locations) or (\"failed\", 0)."""
        self.list_state = state
        key = {"busy": "settings.list_busy", "done": "settings.list_done", "failed": "settings.list_failed"}.get(state[0]) if state else None
        self.list_note.setText(t(key, n=state[1]) if key else "")

    def open(self):
        self.refresh()
        self.tabs.setCurrentIndex(0)      # it always opens on General
        super().open()
        self.lang_box.setFocus()

    def language_picked(self, index):
        code = self.lang_box.itemData(index)
        if code and code != i18n.current():
            self.actions["language"](code)       # the window redraws every text, this panel too

    def layout_picked(self, index):
        self.actions["layout"](self.layout_box.itemData(index))

    def open_globe(self):
        self.dismiss()
        self.globeRequested.emit()


class FavoritesFullOverlay(Overlay):
    """Shown when a sixth favorite is added: click one of the five to swap it out."""

    NAME = "Favorites-full window"   # for the log file

    chosen = pyqtSignal(str, str)  # (favorite to remove, country to add)

    def __init__(self, parent):
        super().__init__(parent)
        self.new_code = None
        self.chips = []
        body = self.banner_layout(WarningBanner())
        info = QHBoxLayout()
        info.setSpacing(8)
        self.info_sign = QLabel()
        self.info_sign.setFixedSize(20, 20)
        self.message = QLabel()
        self.message.setWordWrap(True)
        info.addWidget(self.info_sign, 0, Qt.AlignmentFlag.AlignTop)
        info.addWidget(self.message, 1)
        body.addLayout(info)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(6)
        self.grid.setVerticalSpacing(6)
        body.addSpacing(2)
        body.addLayout(self.grid)
        body.addSpacing(4)
        self.add_buttons(body)  # only Close

    def fill(self, new_code, favorites):
        self.new_code = new_code
        color = self.palette().color(QPalette.ColorRole.WindowText)
        self.info_sign.setPixmap(info_icon(color).pixmap(20, 20))
        self.message.setText(t("favfull.message", max=MARKS_MAX, new=name_of(new_code)))
        for chip in self.chips:
            chip.setParent(None)
            chip.deleteLater()
        self.chips = []
        for i, code in enumerate(favorites[:MARKS_MAX]):
            chip = ChipButton(code)
            chip.setToolTip(t("favfull.replace", old=name_of(code), new=name_of(new_code)))
            chip.clicked.connect(lambda _c=False, c=code: self.swap(c))
            self.grid.addWidget(chip, i // 3, i % 3, Qt.AlignmentFlag.AlignCenter)
            self.chips.append(chip)
        self.stops = [*self.chips, self.btn_close]

    def open_for(self, new_code, favorites):
        self.fill(new_code, favorites)
        self.open()

    def swap(self, old):
        new = self.new_code
        self.dismiss()
        self.chosen.emit(old, new)


class ConnectingOverlay(Overlay):
    """Opens when a command that needs the password starts and stays until it has finished.

    A success shows for a moment and closes by itself; an error stays until it is closed. While the
    command runs nothing closes it: not Esc, not a click outside, not switching to the password prompt.
    """

    NAME = "Connecting window"   # for the log file

    def __init__(self, parent):
        super().__init__(parent)
        self.state = "idle"  # idle, working, done or error
        self.job = make_job("other")
        self.fallback = None  # what gets the keyboard back if the button that had it is now disabled
        self.banner = ProgressBanner()
        body = self.banner_layout(self.banner)
        self.message = QLabel()
        bold = self.message.font()
        bold.setBold(True)
        self.message.setFont(bold)
        self.detail = QLabel()
        self.detail.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.detail.setMinimumHeight(2 * self.detail.fontMetrics().lineSpacing())
        self.note = QLabel()
        self.note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        for lab in (self.message, self.detail, self.note):
            lab.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            lab.setWordWrap(True)
            body.addWidget(lab)
        self.note.hide()
        body.addSpacing(4)
        self.add_buttons(body)  # only Close
        self.spin = QTimer(self)  # moves the comet
        self.spin.setInterval(33)
        self.spin.timeout.connect(self.banner.update)
        self.close_timer = QTimer(self)  # closes a success
        self.close_timer.setSingleShot(True)
        self.close_timer.timeout.connect(self.close_result)
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.note.setText(t("connecting.log_note"))

    def show_job(self, state, message=None, detail=""):
        self.state = state
        self.banner.show_state(state, self.job["titles"][state], self.job["number"], self.job["code"])
        self.message.setText(message or self.job["texts"][state])
        self.detail.setText(detail)
        self.detail.setToolTip(detail)
        self.note.setVisible(state == "error")
        self.btn_close.setEnabled(state != "working")

    def begin(self, job):
        self.close_timer.stop()
        self.job = job
        self.show_job("working", detail=t("connecting.password_hint"))
        if not self.isVisible():
            self.open()
        self.spin.start()

    def succeed(self):
        self.spin.stop()
        self.show_job("done")
        self.close_timer.start(RESULT_MS)

    def fail(self, detail, message=None):
        self.spin.stop()
        self.close_timer.stop()
        self.show_job("error", message, shorten(detail))
        self.btn_close.setFocus()

    def close_result(self):
        self.state = "idle"
        self.dismiss()

    def dismiss(self):
        if self.state == "working":
            return  # the command is still running
        self.state = "idle"
        self.spin.stop()
        self.close_timer.stop()
        self.hide()
        back = self.before if self.before is not None and self.before.isEnabled() else self.fallback
        if back is not None:
            back.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:  # unlike the other panels, switching windows does not close it
            self.setGeometry(obj.rect())
        return False

    def tallest(self):
        """Height of the card with the most text it can show, so the window can be made tall enough."""
        before = (self.message.text(), self.detail.text(), self.note.isHidden())
        self.message.setText("x")
        self.detail.setText("\n".join("x" for _ in range(ERROR_LINES + 2)))
        self.note.setHidden(False)
        height = self.card.heightForWidth(self.card.width())
        self.message.setText(before[0])
        self.detail.setText(before[1])
        self.note.setHidden(before[2])
        return height
