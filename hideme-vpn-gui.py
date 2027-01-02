#!/usr/bin/python3
"""Hide.me VPN GUI

A small Qt front-end for the systemd units installed by the Hide.me Linux CLI
client (hide.me@<location>.service).

Developed by MantaRay2K with Claude AI assist. License: GPL-3.0.

    python3 hideme-vpn-gui.py              run the app
    python3 hideme-vpn-gui.py --install    add it to the application menu
    python3 hideme-vpn-gui.py --uninstall  remove it again
    python3 hideme-vpn-gui.py --version    print the version
    sudo python3 hideme-vpn-gui.py --install-polkit    own message and icon in the password window
    sudo python3 hideme-vpn-gui.py --uninstall-polkit  remove them again

Requires PyQt6:  sudo dnf install python3-pyqt6
(The AppImage build bundles Python and PyQt6, so it needs nothing.)
"""

import json
import logging
import os
import shlex
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # find data_hm_vpn/ however we are loaded
from data_hm_vpn import config, launcher, polkit  # noqa: E402
from data_hm_vpn.config import APP_TITLE, __version__  # noqa: E402


if __name__ == "__main__" and os.environ.get(config.GLOBE_PROBE_ENV) == "1":
    # The 3D check (globeprobe.py) started this program as its second process. In an AppImage the only way to start
    # Python is the AppImage itself, which runs the whole app: so here it does the check and nothing else, never the app.
    from data_hm_vpn import globeprobe  # noqa: E402
    sys.exit(globeprobe.child_main())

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
    from PyQt6.QtCore import QEvent, QLocale, QPoint, QProcess, QRect, QProcessEnvironment, QSize, QTimer, QUrl, Qt
    from PyQt6.QtGui import QAction, QActionGroup, QBrush, QColor, QDesktopServices, QGuiApplication, QPalette
    from PyQt6.QtWidgets import (
        QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget,
    )
except ImportError:
    sys.exit("PyQt6 is not installed. Install it with:\n  sudo dnf install python3-pyqt6")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
from data_hm_vpn.flags import FLAG_PNG_B64, flag_emoji, flag_pixmap, make_flag_icon  # noqa: E402  (the app uses make_flag_icon; the tests the rest)
from data_hm_vpn import appinstall, autostart, autoupdate, clicheck, cliinstall, conntimer, countries, countrylist, globecfg, globedata, i18n, ipinfo, language, layouts, locations, logfile, overlays, placemap, settings, theme, trayicon, updatecheck, widgets  # noqa: E402,F401  (the tests reach these through this module)
from data_hm_vpn.config import APP_ID, AUTHOR, CREDIT, LICENSE_NAME, LICENSE_URL, REPO_URL  # noqa: E402
from data_hm_vpn.countries import name_of, place, places  # noqa: E402
from data_hm_vpn.countrylist import CountryList  # noqa: E402
from data_hm_vpn.launcher import clean_env, desktop_file_installed  # noqa: E402
from data_hm_vpn.i18n import t  # noqa: E402
from data_hm_vpn.installpanel import ChooseSettingsOverlay, InstallJob, UninstallOverlay  # noqa: E402
from data_hm_vpn.updatepanel import UpdateProgressOverlay  # noqa: E402
from data_hm_vpn.locations import (  # noqa: E402
    ENABLE_SINGLE, Fetcher, START_SINGLE, active_locations, code_of_unit, enabled_locations, load_codes, unit_of,
)
from data_hm_vpn.marks import MARKS_MAX, Marks, RECENT_MAX, SERVICE_TAGS, parse_recent  # noqa: E402
from data_hm_vpn.overlays import AboutOverlay, ConnectingOverlay, FavoritesFullOverlay, SettingsOverlay, UpdateOverlay, make_job  # noqa: E402
from data_hm_vpn.polkit import privileged, self_command  # noqa: E402
from data_hm_vpn.settings import Appearance  # noqa: E402
from data_hm_vpn.splash import make_splash, splash_wanted  # noqa: E402
from data_hm_vpn.theme import app_icon, appearance_icon, cog_icon, info_icon, layout_icon, mark_icon  # noqa: E402
from data_hm_vpn.widgets import ChipStrip, LinkLabel, StatusPanel  # noqa: E402


LOG_HEIGHT = 118   # pixels: the log window (176 until 2.3, when the IP lines took room from the country list; the list gets the rest)


class Window(QWidget):
    def __init__(self, appearance=None):
        super().__init__()
        self.appearance = appearance or Appearance(QApplication.instance())
        self.appearance.apply()
        language.start(self.appearance.settings)   # before any text is made
        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.setWindowIcon(app_icon())
        self.layout_mode = layouts.start_mode(self.appearance.settings)   # compact or full (the "Window Layout at startup" option); the first size of each is in layouts.SIZES
        self.sizes = {}            # the size each mode was left at, while the app runs
        self.globe_panel = None    # made the first time the full window is used
        self.splash_pic = None     # the splash picture under the globe: made together with the globe panel
        self.place_map = None      # the map of the place that can take the picture's place (2.4): made with the globe panel too
        self.right_pane = None     # the right half of the full window: holds the globe and the picture
        self.globe_settings = None # the Globe settings window: made the first time it is opened
        self.resize(*layouts.SIZES[self.layout_mode])

        self.codes = load_codes()
        self.marks = Marks(config.USER_DIR / "marks.json")
        self.recent = parse_recent(self.appearance.settings.value("recent", ""))
        self.expanded = set()      # countries whose city servers are shown: never remembered, every start is all closed
        self.appearance.settings.remove("expanded")        # (an older version saved them)
        self.icons = {}
        self.active, self.enabled = set(), set()
        self.logged_state = None   # what the log file last said about running / starts-at-boot
        self.proc = None
        self.proc_title = ""   # what the running command is, for the log file
        self.busy = False
        self.shown = False
        self.fetcher = Fetcher()
        self.fetcher.done.connect(self.on_list_fetched)

        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.apply_filter)

        self.theme_btn = QToolButton()
        self.theme_btn.setIconSize(QSize(20, 20))
        self.theme_btn.setFixedSize(self.search.sizeHint().height(), self.search.sizeHint().height())
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.show_appearance_menu)

        self.info_btn = QToolButton()
        self.info_btn.setIconSize(self.theme_btn.iconSize())
        self.info_btn.setFixedSize(self.theme_btn.size())
        self.info_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.settings_btn = QToolButton()   # the cog: language, start-up switches, globe settings
        self.settings_btn.setIconSize(self.theme_btn.iconSize())
        self.settings_btn.setFixedSize(self.theme_btn.size())
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mode_btn = QToolButton()   # compact window <-> full window with the globe
        self.mode_btn.setIconSize(self.theme_btn.iconSize())
        self.mode_btn.setFixedSize(self.theme_btn.size())
        self.mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_btn.clicked.connect(lambda: layouts.switch(self))

        icons = QHBoxLayout()   # the small buttons at the top
        icons.setSpacing(6)
        for button in (self.info_btn, self.settings_btn, self.theme_btn, self.mode_btn):
            icons.addWidget(button)
        self.icons_block = layouts.block(icons)

        self.chips = ChipStrip()   # Favorites and Recent as two tabs (the same in the compact and the full window)
        self.chips.picked.connect(self.pick_from_chip)
        self.chips.tabChanged.connect(lambda _tab: self.refresh_chips())

        self.listw = CountryList(self.marks)
        self.listw.markClicked.connect(self.toggle_mark)
        self.listw.expanded = self.expanded
        self.listw.menuRequested.connect(self.show_mark_menu)
        self.listw.setIconSize(QSize(36, 28))
        self.listw.setUniformItemSizes(True)
        self.listw.currentItemChanged.connect(self.update_buttons)

        status_box = QVBoxLayout()
        status_box.setSpacing(3)
        self.cli_line = clicheck.CliLine()     # the Hide.me CLI check, above the connection status
        status_box.addWidget(self.cli_line)
        self.status = StatusPanel()
        status_box.addWidget(self.status)
        self.ip_panel = ipinfo.IpPanel(self.appearance.settings)      # IPv4 / IPv6 (exit address or real address), both windows
        status_box.addWidget(self.ip_panel)
        self.ip_panel.placeChanged.connect(self.update_map)
        self.conn = conntimer.Tracker()        # when the VPN went active (from systemd): the running time next to "Connected"
        self.status_block = layouts.block(status_box)

        grid = QGridLayout()
        self.btn_start = QPushButton()
        self.btn_stop = QPushButton()
        self.btn_enable = QPushButton()
        self.btn_disable = QPushButton()
        grid.addWidget(self.btn_start, 0, 0)
        grid.addWidget(self.btn_stop, 0, 1)
        grid.addWidget(self.btn_enable, 1, 0)
        grid.addWidget(self.btn_disable, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.btn_block = layouts.block(grid)
        self.btn_start.clicked.connect(self.do_start)
        self.btn_stop.clicked.connect(self.do_stop)
        self.btn_enable.clicked.connect(self.do_enable)
        self.btn_disable.clicked.connect(self.do_disable)

        self.logw = QPlainTextEdit()
        self.logw.setReadOnly(True)
        self.logw.setFixedHeight(LOG_HEIGHT)   # the space the two options and the note used to take went to the log

        # footer / status bar: version, credit, license
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        self.foot_line = line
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
        self.credit_labels = []   # their tooltip is set in retranslate()
        for lab in (left, by, author, assist, right):
            lab.setFont(small)
            if isinstance(lab, LinkLabel):  # blue and underlined, like a web link
                font = lab.font()
                font.setUnderline(True)
                lab.setFont(font)
                lab.setForegroundRole(QPalette.ColorRole.Link)
            else:
                lab.setForegroundRole(QPalette.ColorRole.PlaceholderText)
                self.credit_labels.append(lab)
        self.version_link = left
        mid = QHBoxLayout()
        mid.setSpacing(by.fontMetrics().horizontalAdvance(" "))
        mid.addStretch(1)
        for lab in (by, author, assist):
            mid.addWidget(lab)
        mid.addStretch(1)
        # Two side cells of the same stretch and a middle of its own width: whatever the font, the middle wording sits exactly in the centre
        # (before, the middle had a share of 3 and the sides could be squeezed unevenly by the wording's width)
        left_cell, right_cell = QHBoxLayout(), QHBoxLayout()
        left_cell.setContentsMargins(0, 0, 0, 0)
        right_cell.setContentsMargins(0, 0, 0, 0)
        left_cell.addWidget(left)                             # only the text is clickable
        left_cell.addStretch(1)
        right_cell.addStretch(1)
        right_cell.addWidget(right)
        foot.addLayout(left_cell, 1)
        foot.addLayout(mid, 0)
        foot.addLayout(right_cell, 1)
        self.foot_block = layouts.block(foot, None)
        layouts.apply(self, self.layout_mode)   # where everything goes: data_hm_vpn/layouts.py

        self.about = AboutOverlay(self, self.open_url)
        self.info_btn.clicked.connect(self.about.open)
        self.tray = trayicon.TrayController(self, self.appearance.settings)   # the icon is only made when the option is on
        self.settings_panel = SettingsOverlay(
            self, dict(language=self.apply_language, splash=self.set_splash, updates=self.set_updates_at_start,
                       layout=self.set_layout_start, password=self.do_polkit, cli=self.do_cli_install, update_list=self.do_update_list, app=self.do_app_toggle, tray=self.set_tray, ip=self.set_ip_option, autostart=self.set_autostart, autostart_hidden=self.set_autostart_hidden,
                       autoupdate=self.set_auto_update,
                       engine=lambda code: self.set_globe_option("engine", code), home=lambda code: self.set_globe_option("home", code),
                       map_show=self.set_map_show, map_type=self.set_map_type, map_dark=self.set_map_dark),
            dict(splash=splash_wanted, updates=lambda: updatecheck.wanted(self.appearance.settings) or autoupdate.active(self.appearance.settings),
                 autoupdate=lambda: autoupdate.active(self.appearance.settings), autoupdate_ok=autoupdate.available,
                 layout=lambda: layouts.start_choice(self.appearance.settings), full=lambda: self.layout_mode == layouts.FULL,
                 cli_installed=clicheck.cli_installed,
                 tray=self.tray.wanted, tray_ok=trayicon.available, ip=lambda: ipinfo.wanted(self.appearance.settings), autostart=autostart.is_on, autostart_hidden=lambda: autostart.hidden_wanted(self.appearance.settings),
                 engine=lambda: self.globe_saved("engine"), home=self.globe_home, homes=self.globe_home_choices,
                 engine_note=self.globe_engine_note, map_show=lambda: placemap.wanted(self.appearance.settings),
                 map_type=lambda: placemap.map_type(self.appearance.settings), map_dark=lambda: placemap.dark(self.appearance.settings)))
        self.settings_panel.globeRequested.connect(self.open_globe_settings)
        if self.globe_panel is not None:
            self.globe_panel.engineNote.connect(self.settings_panel.refresh_engine_note)
        self.settings_btn.clicked.connect(self.settings_panel.open)
        self.updates = UpdateOverlay(self, self.open_url)
        self.updates.report.connect(self.log)
        self.update_panel = UpdateProgressOverlay(self)      # "Updating..." with the loading bar (the Update button of the version window)
        self.update_panel.report.connect(self.log)
        self.update_panel.updated.connect(self.on_updated)
        self.auto_update = autoupdate.AutoUpdate(self.appearance.settings, busy=lambda: self.update_panel.phase == "working", parent=self)
        self.auto_update.report.connect(self.log)      # the silent update of the installed copy (Settings > General > Auto update)
        self.auto_update.updated.connect(self.on_auto_updated)
        self.auto_update.ask_the_usual_way.connect(lambda: self.updates.check_quietly(self.no_panel_open))
        self.updates.update_requested.connect(self.start_update)
        self.uninstall_panel = UninstallOverlay(self)        # "keep or delete your settings?" before an uninstall (Settings > Installs)
        self.uninstall_panel.chosen.connect(self.do_app_uninstall)
        self.choose_panel = ChooseSettingsOverlay(self)      # "which settings?" when an install finds two different sets
        self.choose_panel.chosen.connect(self.start_install)
        self.install_job = InstallJob(self)
        self.install_job.done.connect(self.on_app_job_done)
        self.app_closes = False
        self.favfull = FavoritesFullOverlay(self)
        self.favfull.chosen.connect(self.swap_favorite)
        self.connecting = ConnectingOverlay(self)
        self.connecting.fallback = self.listw
        self.clipanel = clicheck.CliMissingOverlay(self, self.open_url)
        self.retranslate()

        self.fill_list()
        self.refresh_chips()
        if self.marks.problem:
            self.log("✗ " + self.marks.problem)
        self.refresh_state(force=True, select=True)
        self.update_buttons()
        self.update_theme_button()
        if autostart.refresh(self.autostart_hidden()):
            self.log("Auto start at boot: the entry now starts " + autostart.command(self.autostart_hidden()))
        self.log_settings()
        self.tray.apply()          # the tray icon, when the option is on

        self.cli_term = None                   # the terminal that runs the Hide.me CLI installer (Settings, Installs)
        self.cli_timer = QTimer(self)
        self.cli_timer.setInterval(1000)
        self.cli_timer.timeout.connect(self.cli_term_check)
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

    def retranslate(self):
        """Put the fixed texts of the window and its panels in the current language."""
        self.search.setPlaceholderText(t("main.search"))
        self.tray.retranslate()
        self.ip_panel.retranslate()
        self.theme_btn.setAccessibleName(t("main.appearance"))
        self.settings_btn.setAccessibleName(t("main.settings"))
        self.settings_btn.setToolTip(t("main.settings"))
        self.info_btn.setAccessibleName(t("main.about"))
        self.mode_btn.setAccessibleName(t("main.window_mode"))
        self.info_btn.setToolTip(t("main.about_tip", title=APP_TITLE))
        self.btn_start.setText(t("main.start"))
        self.btn_stop.setText(t("main.stop"))
        self.btn_enable.setText(t("main.enable"))
        self.btn_disable.setText(t("main.disable"))
        self.version_link.setToolTip(t("main.check_updates"))
        for lab in self.credit_labels:
            lab.setToolTip(t("main.footer_tip", title=APP_TITLE, version=__version__))
        self.chips.retranslate()
        for panel in (self.about, self.updates, self.settings_panel, self.connecting, self.clipanel):
            panel.retranslate()
        self.cli_line.retranslate()
        self.update_minimum_height()

    def update_minimum_height(self):
        """Never let the window get so short that the About or favorites panel is cut off."""
        self.favfull.retranslate()
        self.setMinimumWidth(layouts.MIN_WIDTH[self.layout_mode])
        for panel in (self.about, self.updates, self.update_panel, self.settings_panel, self.favfull, self.connecting, self.clipanel):
            panel.fit_width()   # long translations can make a panel wider than 330 pixels
        self.favfull.fill("xx", ["aa", "bb", "cc", "dd", "ee"])  # sample, to size the panel
        self.setMinimumHeight(max(self.minimumSizeHint().height(),
                                  self.about.card.heightForWidth(self.about.card.width()) + 12,
                                  self.settings_panel.card.heightForWidth(self.settings_panel.card.width()) + 12,
                                  self.favfull.card.heightForWidth(self.favfull.card.width()) + 12,
                                  self.clipanel.card.heightForWidth(self.clipanel.card.width()) + 12,
                                  self.connecting.tallest() + 12))

    def showEvent(self, event):
        super().showEvent(event)
        if not self.shown:  # first time only: don't move the list while it is being browsed
            self.shown = True
            QTimer.singleShot(0, self.center_current)  # once the list has its real height
            installed = clicheck.cli_installed()
            logfile.event("ui", "Main window shown")
            (logfile.event if installed else logfile.warn)(
                "state", "Hide.me CLI program: " + ("installed" if installed else "NOT installed"))
            self.cli_line.begin(installed)  # "Checking ..." for a moment, then the answer
        else:   # shown again after being hidden to the tray: look at the VPN and its running time right now
            self.conn.ask_again()
            QTimer.singleShot(0, self.refresh_state)

    def closeEvent(self, event):
        if not self.tray.on_close(event):   # the option "close button hides to the system tray" may keep the program running
            super().closeEvent(event)

    def log_settings(self):
        """The log file's picture of the settings at start."""
        s = self.appearance.settings
        logfile.event("option", f"Language: {i18n.current()}; appearance: {self.appearance.mode}; "
                      f"splash screen: {logfile.onoff(splash_wanted())}; "
                      f"check for updates at start: {logfile.onoff(updatecheck.wanted(s))}; "
                      f"auto update: {logfile.onoff(autoupdate.active(s))}; "
                      f"close button hides to the system tray: {logfile.onoff(trayicon.wanted(s))}; "
                      f"auto start at boot: {logfile.onoff(autostart.is_on())}")
        tags = {tag: sorted(c for c in self.marks.tags if self.marks.has_tag(c, tag)) for tag in SERVICE_TAGS}
        logfile.event("marks", "Favorites: {}; Recent: {}; ".format(" ".join(self.marks.favorites) or "none",
                                                                   " ".join(self.recent) or "none")
                      + "; ".join(f"{tag}: {' '.join(codes) or 'none'}" for tag, codes in tags.items()))

    def note_closing(self):
        logfile.event("state", f"Closing the window. Hide.me keeps running in the background: connected: "
                      f"{places(self.active)}; starts at boot: {places(self.enabled)}")

    def set_splash(self, on):
        self.appearance.settings.setValue("splash", on)
        logfile.event("option", f"Splash screen at start: {logfile.onoff(on)}")

    def set_ip_option(self, on):
        self.ip_panel.set_option(on)

    def set_autostart(self, on):
        """The switch "Auto start at boot": the entry in the desktop's autostart folder (data_hm_vpn/autostart.py)."""
        try:
            autostart.enable(self.autostart_hidden()) if on else autostart.disable()
        except OSError as error:
            self.log(f"✗ Could not change the auto start entry: {error}")
            logfile.error("option", f"Auto start at boot could not be changed: {error}")
            self.settings_panel.refresh()                 # the switch goes back to what is really there
            return
        logfile.event("option", f"Auto start at boot: {logfile.onoff(on)}")
        self.log("Auto start at boot: " + ("on (" + autostart.command(self.autostart_hidden()) + ")" if on else "off"))

    def autostart_hidden(self):
        return autostart.hidden_wanted(self.appearance.settings)

    def set_autostart_hidden(self, on):
        """The switch "Auto start hidden in the system tray": the entry's command line gets (or loses) --hidden."""
        autostart.set_hidden_wanted(self.appearance.settings, on)
        logfile.event("option", f"Auto start hidden in the system tray: {logfile.onoff(on)}")
        self.log("Auto start hidden in the system tray: " + ("on" if on else "off"))
        try:
            autostart.refresh(on)
        except OSError as error:
            self.log(f"✗ Could not change the auto start entry: {error}")

    def start_hidden(self):
        """Started with --hidden (by the auto start entry): stay in the tray, no window, when the tray icon is there.
        Without a tray icon the window opens as usual: a program nobody can reach is worse than a window at login."""
        if self.tray.in_use():
            self.log("Started hidden in the system tray (click the tray icon to open the window)")
            logfile.event("start", "Started hidden in the system tray")
            return True
        self.log("--hidden ignored: there is no tray icon (switch on the tray option), the window opens")
        logfile.event("start", "--hidden ignored: no tray icon")
        return False

    # ---- the map of the place under the globe (full window only; data_hm_vpn/placemap.py) ----------------------------------
    def update_map(self):
        """The map takes the place of the splash picture when it is on in Settings, the addresses are not hidden (the eye)
        and a place is known; the last place stays under a veil while a new lookup runs."""
        if self.place_map is None or getattr(self, "right_pane", None) is None:
            return
        status, place = self.ip_panel.map_state()
        if status in ("ok", "checking", "none"):
            self.place_map.set_state(place, self.ip_panel.connected, status)
        show = placemap.wanted(self.appearance.settings) and status in ("ok", "checking") and self.place_map.has_place()
        self.right_pane.show_map(show)

    def set_map_show(self, on):
        placemap.set_wanted(self.appearance.settings, on)
        logfile.event("option", f"Map under the globe: {logfile.onoff(on)}")
        self.update_map()

    def set_map_dark(self, on):
        placemap.set_dark(self.appearance.settings, on)
        logfile.event("option", f"Dark map (OpenStreetMap): {logfile.onoff(on)}")
        if self.place_map is not None:
            self.place_map.set_dark(on)

    def set_map_type(self, kind):
        placemap.set_map_type(self.appearance.settings, kind)
        logfile.event("option", f"Map type: {'OpenStreetMap (online)' if kind == 'osm' else 'offline'}")
        if self.place_map is not None:
            self.place_map.set_type(kind)

    def set_tray(self, on):
        trayicon.set_wanted(self.appearance.settings, on)
        shown = self.tray.apply()
        logfile.event("option", f"Close button hides to the system tray: {logfile.onoff(on)}"
                      + ("" if shown or not on else " (no system tray found on this desktop)"))

    def set_updates_at_start(self, on):
        updatecheck.set_wanted(self.appearance.settings, on)
        logfile.event("option", f"Check for updates at start: {logfile.onoff(on)}")

    def set_auto_update(self, on):
        """The switch "Auto update" (only for the installed copy): it also turns the check at start on; switching on looks at once."""
        autoupdate.set_wanted(self.appearance.settings, on)
        self.appearance.settings.sync()
        logfile.event("option", f"Auto update: {logfile.onoff(on)}" + (" (check for updates at start: on)" if on else ""))
        self.log("Auto update: " + ("on" if on else "off"))
        self.auto_update.switched(on)

    def set_layout_start(self, choice):
        old = layouts.start_choice(self.appearance.settings)
        if choice not in layouts.START_CHOICES or choice == old:
            return
        self.appearance.settings.setValue(layouts.START_KEY, choice)
        self.appearance.settings.sync()
        logfile.event("option", f"Window layout at start: {old} -> {choice}")

    # ---- the two globe options of the Settings panel (saved in [globe]; the globe may not exist yet) --------------------------
    def globe_saved(self, key):
        return globecfg.load(self.appearance.settings)[key]

    def globe_engine_note(self):
        """The line under "Globe Engine Type": what the chosen globe does on this computer."""
        if self.globe_panel is not None:
            return self.globe_panel.engine_note()
        from data_hm_vpn import globeprobe      # small, but the compact window loads no globe code until it is needed
        return globeprobe.note(self.appearance.settings, self.globe_saved("engine"), "2d")

    def globe_home_choices(self):
        """[(code, name)] of the countries the globe can start from: the ones with map data (the Hide.me countries); [] without it."""
        if not globedata.available():
            return []
        return sorted(((c, globedata.location(c)[0]) for c in globedata.codes() if globedata.location(c)), key=lambda x: x[1])

    def globe_home(self):
        """The saved start country, or the country of the computer's locale (the same as the globe uses)."""
        codes = globedata.codes() if globedata.available() else []
        saved = self.globe_saved("home")
        return saved if saved in codes else globecfg.home_from_locale(QLocale.system().name(), codes)

    def set_globe_option(self, key, value):
        store = self.appearance.settings
        old = self.globe_saved(key)
        value = globecfg.clean(key, value)
        if value == old:
            return
        globecfg.save_keys(store, {key: value}, [key])
        store.sync()
        logfile.event("option", f"Globe {'start country' if key == 'home' else 'engine'}: {old or 'from the locale'} -> {value}")
        if self.globe_panel is not None:
            self.globe_panel.option_saved(key, value)

    def check_updates_at_start(self):
        """Called once by main() after the window is shown: with the option on, ask GitHub quietly. With Auto update on (installed
        copy) the silent update asks and does the rest; the version window only opens by itself for a release that failed before."""
        if autoupdate.active(self.appearance.settings):
            self.auto_update.start(fallback=True)
        elif updatecheck.wanted(self.appearance.settings):
            self.updates.check_quietly(self.no_panel_open)

    def no_panel_open(self):
        return not any(p.isVisible() for p in (self.about, self.update_panel, self.settings_panel, self.favfull, self.connecting, self.clipanel))

    def center_current(self):
        self.listw.start_following()

    # ---- appearance --------------------------------------------------------
    def update_theme_button(self):
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        self.theme_btn.setIcon(appearance_icon(self.appearance.mode, color))
        self.info_btn.setIcon(info_icon(color))
        self.theme_btn.setToolTip(t("theme.tooltip", mode=t(f"theme.{self.appearance.mode}")))
        self.settings_btn.setIcon(cog_icon(color))
        compact = self.layout_mode == layouts.COMPACT
        self.mode_btn.setIcon(layout_icon(compact, color))
        self.mode_btn.setToolTip(t("main.window_to_full" if compact else "main.window_to_compact"))
        green, red = self.lock_colors()
        dark = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
        self.cli_line.set_colors(green, red, QColor("#ffb02e") if dark else QColor("#e08a00"))

    def show_appearance_menu(self):
        menu = QMenu(self)
        group = QActionGroup(menu)
        group.setExclusive(True)
        color = self.palette().color(QPalette.ColorRole.WindowText)
        for mode in Appearance.MODES:
            act = QAction(appearance_icon(mode, color), t(f"theme.{mode}"), menu)
            act.setCheckable(True)
            act.setChecked(mode == self.appearance.mode)
            act.triggered.connect(lambda _checked=False, m=mode: self.set_appearance(m))
            group.addAction(act)
            menu.addAction(act)
        x = self.theme_btn.width() - menu.sizeHint().width()
        menu.exec(self.theme_btn.mapToGlobal(QPoint(x, self.theme_btn.height())))

    def set_appearance(self, mode):
        logfile.event("option", f"Appearance: {self.appearance.mode} -> {mode}")
        self.appearance.set_mode(mode)
        self.update_theme_button()
        self.paint_items()

    # ---- language and the globe settings -----------------------------------
    def open_globe_settings(self):
        """The cog panel's Globe settings button (full window only): a small window that can be dragged off the globe."""
        if self.layout_mode != layouts.FULL or self.globe_panel is None:
            return
        if self.globe_settings is None:
            from data_hm_vpn.globesettings import GlobeSettingsWindow
            self.globe_settings = GlobeSettingsWindow(self, self.globe_panel)
        globe = self.globe_panel
        self.globe_settings.open(QRect(globe.mapTo(self, QPoint(0, 0)), globe.size()))   # in the window's own coordinates

    def apply_language(self, code):
        """Switch language now: save it and redraw every text, like the Light / Dark change."""
        before = i18n.current()
        language.choose(self.appearance.settings, code)
        logfile.event("option", f"Language: {before} -> {i18n.current()} ({language.available().get(i18n.current(), '')})")
        self.retranslate()
        self.fill_list()                # country names changed: new texts and a new order
        self.center_current()
        self.refresh_chips()
        self.update_buttons()
        self.update_theme_button()
        if self.busy:
            self.status.show_text(t("main.working"))
        else:
            self.update_status()        # draws the status lines again in the new language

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

    def known_codes(self):
        """Every location the list can show: the countries and the city servers of those countries."""
        return set(self.codes) | {city for code in self.codes for city in countries.cities_of(code)}

    def fill_list(self):
        keep = self.current_code()
        self.listw.clear()
        for country in sorted(self.codes, key=countries.sort_key):
            for code in (country, *countries.cities_of(country)):      # a country, then its city servers
                it = QListWidgetItem(self.icon_for(code), "")
                it.setData(Qt.ItemDataRole.UserRole, code)
                self.listw.addItem(it)
        self.paint_items()
        self.apply_filter()
        if keep:
            self.select_code(keep)

    def toggle_expand(self, country):
        """The + / - box of a country: show or hide its city servers (for this session only). The country gets the
        selection and stays where it was on the screen, so that the list does not jump away from it."""
        if not countries.cities_of(country):
            return
        item = self.item_of(country)
        before = self.listw.visualRect(self.listw.indexFromItem(item)).top() if item and not item.isHidden() else None
        if country in self.expanded:
            self.expanded.discard(country)
        else:
            self.expanded.add(country)
        logfile.event("ui", f"City servers of {place(country)}: {'shown' if country in self.expanded else 'hidden'}")
        self.apply_filter()
        if item is not None:
            self.listw.doItemsLayout()                     # (the list lays itself out a moment later: do it now)
            self.listw.setAutoScroll(False)                # selecting must not scroll by itself
            self.listw.setCurrentItem(item)
            self.listw.setAutoScroll(True)
            if before is not None:
                self.keep_row_at(item, before)
        self.listw.viewport().update()

    def item_of(self, code):
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                return it
        return None

    def keep_row_at(self, item, top):
        """Scroll so that `item` is `top` pixels from the top of the list again (as far as the list is long enough)."""
        rect = self.listw.visualRect(self.listw.indexFromItem(item))
        if not rect.height() or rect.top() == top:
            return
        bar = self.listw.verticalScrollBar()
        if self.listw.verticalScrollMode() == QListWidget.ScrollMode.ScrollPerItem:
            bar.setValue(bar.value() + round((rect.top() - top) / rect.height()))      # one step is one row
        else:
            bar.setValue(bar.value() + rect.top() - top)

    def select_code(self, code, center=False):
        owner = countries.parent_of(code)
        if owner != code and owner not in self.expanded and not self.search.text().strip():
            self.expanded.add(owner)         # a city that is picked (a chip, the Recent list) opens its country
            self.apply_filter()
        hint = QListWidget.ScrollHint.PositionAtCenter if center else QListWidget.ScrollHint.EnsureVisible
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                self.listw.setCurrentItem(it)
                self.listw.scrollToItem(it, hint)
                return

    # ---- favorites, service marks, recent ----------------------------------------
    def toggle_mark(self, code, mark):
        """Flip one mark of a country: 'discord', 'reddit' or 'star' (favorite); 'expand' is the + / - box."""
        if mark == "expand":
            self.toggle_expand(code)
            return
        if mark == "star":
            if self.marks.is_favorite(code):
                self.marks.remove_favorite(code)
                what = "Favorite removed"
            elif self.marks.full():
                logfile.event("marks", f"Favorites are full ({MARKS_MAX}): asked which one {place(code)} should replace")
                self.favfull.open_for(code, self.marks.favorites)  # swap one out instead
                return
            else:
                self.marks.add_favorite(code)
                what = "Favorite added"
            logfile.event("marks", f"{what}: {place(code)} (favorites now: {' '.join(self.marks.favorites) or 'none'})")
        else:
            self.marks.toggle_tag(code, mark)
            logfile.event("marks", f"{mark.capitalize()} mark {logfile.onoff(self.marks.has_tag(code, mark))}: {place(code)}")
        self.marks_changed()

    def swap_favorite(self, old, new):
        self.marks.replace_favorite(old, new)
        logfile.event("marks", f"Favorite swapped: {place(old)} -> {place(new)} "
                      f"(favorites now: {' '.join(self.marks.favorites) or 'none'})")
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
        for tag in ("discord", "reddit", "star"):
            text = t(f"menu.{tag}")
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            act = menu.addAction(mark_icon(tag, True, dark), text)
            act.setCheckable(True)
            act.setChecked(on)
            act.setData(tag)
            act.triggered.connect(lambda _checked=False, c=code, g=tag: self.toggle_mark(c, g))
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
        self.chips.show_codes(codes, self.known_codes(), count)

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
        logfile.event("marks", f"Recent list: {place(code)} first (now: {' '.join(self.recent)})")
        self.refresh_chips()

    def paint_items(self):
        # a country whose city server is connected (or starts at boot) shows it too, so a closed country does not hide it
        via_active = {countries.parent_of(c) for c in self.active}
        via_enabled = {countries.parent_of(c) for c in self.enabled}
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            connected = code in self.active or code in via_active
            tags = []
            if connected:
                tags.append(t("row.connected"))
            if code in self.enabled or code in via_enabled:
                tags.append(t("row.boot"))
            text = f"{name_of(code)}   ({code})"
            if tags:
                text += "   — " + ", ".join(tags)
            it.setText(text)
            f = it.font()
            f.setBold(connected)
            it.setFont(f)
            dark_bg = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
            green = QColor("#4cc37a") if dark_bg else QColor("#2e9e4f")
            it.setForeground(QBrush(green) if connected else QBrush())

    def apply_filter(self):
        """Countries show when they (or one of their city servers) fit the search; a city server shows when its
        country is open, or whatever the search says when something is typed."""
        query = self.search.text()
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            if countries.is_city(code):
                it.setHidden(not (countries.matches(query, code) if query.strip() else countries.parent_of(code) in self.expanded))
            else:
                it.setHidden(not (countries.matches(query, code) or (query.strip() and any(
                    countries.matches(query, city) for city in countries.cities_of(code)))))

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
        self.tray.set_state(bool(self.active), self.status.text())

    def note_state(self):
        """One log line whenever what runs or starts at boot differs from the last line (also changes made outside)."""
        now = (frozenset(self.active), frozenset(self.enabled))
        if now == self.logged_state:
            return
        first, self.logged_state = self.logged_state is None, now
        logfile.event("state", ("State at start" if first else "State changed")
                      + f": connected: {places(self.active)}; starts at boot: {places(self.enabled)}")

    def refresh_state(self, force=False, select=False):
        if self.busy:
            return
        active, enabled = active_locations(), enabled_locations()
        self.ip_panel.changed(active)       # at the start and when the VPN goes up or down: the addresses are asked again
        if self.conn.update(active, visible=self.isVisible()):
            self.status.set_since(self.conn.start())
            self.tray.set_since(self.conn.start())
        if force or (active, enabled) != (self.active, self.enabled):
            self.active, self.enabled = active, enabled
            if self.globe_panel:
                self.globe_panel.real_state(active)
            self.note_state()
            self.paint_items()
            self.update_status()
            self.update_buttons()
        if select and self.listw.currentItem() is None:
            # at the start the countries are all closed, except those of the city servers that are connected right now
            self.expanded.update(countries.parent_of(c) for c in self.active if countries.is_city(c))
            self.apply_filter()
            for code in sorted(self.active):
                self.select_code(code)
                if self.current_code():
                    return
            for code in sorted(self.enabled):              # starts at boot: its row is selected, a closed country stays closed
                self.select_code(countries.parent_of(code))
                if self.current_code():
                    return

    def update_buttons(self, *_):
        code = self.current_code()
        if self.globe_panel:
            self.globe_panel.real_selected(code)
        for b in (self.btn_start, self.btn_enable):
            b.setEnabled(bool(code) and not self.busy)
        # Stop acts on whatever is connected, not on the selected country.
        self.btn_stop.setEnabled(bool(self.active) and not self.busy)
        running = " ".join(unit_of(c) for c in sorted(self.active))
        self.btn_stop.setToolTip(f"systemctl stop {running}" if running else t("tip.stop_none"))
        # Disable acts on whatever starts at boot, not on the selected country.
        self.btn_disable.setEnabled(bool(self.enabled) and not self.busy)
        boot = " ".join(unit_of(c) for c in sorted(self.enabled))
        self.btn_disable.setToolTip(f"systemctl disable {boot}" if boot else t("tip.disable_none"))
        if code:
            u = unit_of(code)
            self.btn_start.setToolTip(f"systemctl start {u}")
            self.btn_enable.setToolTip(f"systemctl enable {u}")

    def set_busy(self, busy):
        self.busy = busy
        self.settings_panel.btn_update.setEnabled(not busy)       # (the button lives in Settings > VPN since 2.5)
        self.update_buttons()
        if busy:
            self.status.show_text(t("main.working"))

    # ---- actions ---------------------------------------------------------
    def log(self, text):
        self.logw.appendPlainText(text)
        logfile.window_line(text)

    def cli_ready(self):
        """Look again whether the Hide.me CLI is installed (it may have been installed since the start).
        If not, say so in the window and return False."""
        installed = clicheck.cli_installed()
        if installed != (self.cli_line.state == "installed") or self.cli_line.state == "checking":
            self.cli_line.set_result(installed)
        if not installed:
            self.log("✗ The Hide.me CLI program is not installed (hide.me@.service not found)")
            self.clipanel.open()
        return installed

    def do_start(self):
        self.start_code(self.current_code())

    def last_place(self):
        """The place that was connected last (the top of the Recent list), if the list still has it."""
        known = self.known_codes()
        return next((c for c in self.recent if c in known), None)

    def tray_menu_state(self):
        """For the tray menu: (is the VPN on, is a command running, the name of the place Start would connect to)."""
        code = self.last_place()
        return bool(self.active), self.busy, name_of(code) if code else None

    def tray_toggle(self):
        """The tray menu's Start / Stop. Start connects to the place that was connected last."""
        if self.busy:
            return
        if self.active:
            logfile.event("service", "Stop from the tray menu")
            self.do_stop()
            return
        code = self.last_place()
        if not code:
            return
        logfile.event("service", f"Start from the tray menu: {place(code)}")
        if not clicheck.cli_installed():
            self.tray.show_window()                # the window has to say that the program is missing
        self.select_code(code)
        self.start_code(code)

    def start_code(self, code):
        if not code or not self.cli_ready():
            return
        u = unit_of(code)
        others = self.active - {code}
        logfile.event("service", f"Start requested: {place(code)}"
                      + (f"; stops first: {places(others)}" if others else ""))
        script = START_SINGLE.replace("@UNIT@", u)
        if self.globe_panel:
            self.globe_panel.real_start(code)
        self.run(privileged("start", [code], ["/bin/sh", "-c", script]),
                 f"start {u} (stopping other locations first)", u, make_job("start", [code]))

    def do_stop(self):
        codes = sorted(active_locations())
        units = [unit_of(c) for c in codes]
        logfile.event("service", f"Stop requested: connected: {places(codes)}")
        if self.globe_panel and codes:
            self.globe_panel.real_stop()
        if units:
            self.run(privileged("stop", codes, ["systemctl", "stop", *units]),
                     "systemctl stop " + " ".join(units), job=make_job("stop", codes))
        else:
            self.refresh_state(force=True)

    def do_enable(self):
        code = self.current_code()
        if not code or not self.cli_ready():
            return
        u = unit_of(code)
        others = self.enabled - {code}
        logfile.event("service", f"Enable at boot requested: {place(code)}"
                      + (f"; disables first: {places(others)}" if others else ""))
        script = ENABLE_SINGLE.replace("@UNIT@", u).replace("@DIR@", shlex.quote(str(config.UNIT_DIR)))
        self.run(privileged("enable", [code], ["/bin/sh", "-c", script]),
                 f"enable {u} (disabling other locations first)", job=make_job("enable", [code]))

    def do_disable(self):
        codes = sorted(enabled_locations())
        units = [unit_of(c) for c in codes]
        logfile.event("service", f"Disable at boot requested: starts at boot: {places(codes)}")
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

    def do_cli_install(self):
        """The Install button in Settings: a terminal runs the install command from Hide.me's website (its installer asks for
        the password and for the Hide.me login, which can only be typed in a terminal)."""
        if self.cli_term is not None:
            return
        args = cliinstall.command()
        if args is None:
            self.log("✗ No terminal program was found, so the Hide.me CLI program cannot be installed from here")
            self.settings_panel.dismiss()
            self.clipanel.open()                   # the command, to copy into a terminal by hand
            return
        self.log(f"$ {clicheck.CLI_INSTALL_COMMAND}   (in {Path(args[0]).name})")
        logfile.event("service", f"Installing the Hide.me CLI program in a terminal: {Path(args[0]).name}")
        try:
            self.cli_term = subprocess.Popen(args, env=clean_env(), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            self.log(f"✗ Could not open the terminal: {error}")
            self.cli_term = None
            return
        self.settings_panel.btn_cli.setEnabled(False)
        self.cli_timer.start()

    # ---- Hide.me VPN itself in the application launcher (Settings > Installs; data_hm_vpn/appinstall.py, installpanel.py) --------------
    def do_app_toggle(self):
        """The Install / Uninstall button: install at once; for an uninstall first ask whether to keep the settings."""
        state = appinstall.state()
        self.appearance.settings.sync()                # the settings on disk are up to date (they are copied, or exported)
        if state == "installed":
            self.uninstall_panel.open_for(appinstall.running_installed_copy())
        elif state == "missing":
            if appinstall.settings_differ(config.USER_DIR, appinstall.installed_data_dir()):
                self.choose_panel.open()               # two different sets of settings: the user chooses (-> start_install)
            else:
                self.start_install(False)

    def start_install(self, use_this_copys_settings):
        if appinstall.state() == "missing":
            self.settings_panel.set_app_busy(t("settings.app_installing"))
            self.log("Installing Hide.me VPN GUI to the system (application launcher) …")
            logfile.event("service", "Installing Hide.me VPN GUI into the application launcher")
            self.install_job.start("install", overwrite_settings=use_this_copys_settings)

    def do_app_uninstall(self, delete_settings):
        self.app_closes = appinstall.running_installed_copy()
        self.settings_panel.set_app_busy(t("settings.app_removing"))
        self.log("Removing Hide.me VPN GUI from the system" + (" and deleting its settings" if delete_settings else " (settings are kept)") + " …")
        logfile.event("service", f"Uninstalling Hide.me VPN GUI from the application launcher; settings: {'deleted' if delete_settings else 'kept'}")
        self.install_job.start("uninstall", delete_settings, self.app_closes)

    def on_app_job_done(self, action, error):
        self.settings_panel.set_app_busy("", error)
        if error:
            self.log(f"✗ Could not {action} Hide.me VPN GUI: {error}")
            logfile.error("service", f"The {action} into the application launcher failed: {error}")
            return
        self.log("✓ Hide.me VPN GUI is installed: look for it in the Internet section of your application launcher" if action == "install"
                 else "✓ Hide.me VPN GUI is removed from the application launcher")
        logfile.event("service", f"Application launcher: {action} done")
        autostart.refresh(self.autostart_hidden())      # (an entry that is on starts the installed copy from now on)
        if action == "uninstall" and self.app_closes:
            self.log("This copy was the installed one: closing now")
            QTimer.singleShot(1500, self.quit_after_uninstall)

    def quit_after_uninstall(self):
        QApplication.quit()

    def start_update(self, tag):
        """The Update button of the version window: close it and open the update window, which does the update."""
        self.updates.dismiss()
        if self.auto_update.working:
            self.log("Auto update is working in the background; try the Update button again in a moment")
            return
        self.update_panel.open_for(tag)

    def on_auto_updated(self, version, kind, path):
        """The silent update worked: the log says so (auto_update.report); the tray icon, when it is in use, says so too."""
        self.tray.notify(t("tray.updated", version=version))

    def on_updated(self, kind, path):
        """An update worked. A portable file saved a new file: an auto start entry that started the old file now starts the new one."""
        if autostart.refresh(self.autostart_hidden(), appimage=path if kind == "portable" else None):
            self.log("Auto start at boot: the entry now starts " + autostart.command(self.autostart_hidden(), appimage=path if kind == "portable" else None))

    def cli_term_check(self):
        """Every second: is the terminal that runs the installer still open? When it is closed, look again for the program."""
        if self.cli_term is not None and self.cli_term.poll() is None:
            return
        self.cli_timer.stop()
        self.cli_term = None
        installed = clicheck.cli_installed()
        self.cli_line.set_result(installed)
        self.settings_panel.btn_cli.setEnabled(True)
        self.settings_panel.refresh_cli()
        logfile.event("service", f"The installer terminal was closed; Hide.me CLI program installed: {installed}")
        self.log("✓ The Hide.me CLI program is installed" if installed else "The terminal was closed and the Hide.me CLI program is still not installed")

    def run(self, args, title, start_unit=None, job=None):
        if self.proc:
            return
        self.log(f"$ {title}")
        self.proc_title = title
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
            self.connecting.fail(t("error.pkexec_detail"), t("error.pkexec_message"))

    def on_finished(self, code, start_unit):
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        logfile.event("service", f"Finished with exit code {code}: {self.proc_title}",
                      logging.INFO if code == 0 else logging.ERROR)
        if out:
            self.log(out)
        failure = None  # (what the panel says, what it adds) when the command did not work
        if code == 0:
            self.log("✓ Done")
            self.record_recent(code_of_unit(start_unit))
        elif code in (126, 127):
            self.log("✗ Authentication was cancelled or failed")
            failure = (out or t("error.not_run"), t("error.auth_failed"))
        else:
            self.log(f"✗ Failed (exit code {code})")
            hint = ""
            if "not found" in out.lower() or "not-found" in out.lower():
                hint = t("error.cli_missing") + "\n"
                self.log("  Is the Hide.me CLI program installed? (github.com/eventure/hide.client.linux)")
            elif start_unit:
                self.log_journal(start_unit)
            failure = (hint + (out or t("error.exit_code", code=code)), None)
        self.set_busy(False)
        if self.globe_panel and start_unit:
            self.globe_panel.real_start_done(failure is None)
        self.refresh_state(force=True)
        self.settings_panel.refresh_password()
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
        self.settings_panel.btn_update.setEnabled(False)
        self.settings_panel.show_list_state(("busy", 0))
        self.log("Fetching location list from Hide.me…")
        self.fetcher.start()

    def on_list_fetched(self, codes, error):
        self.settings_panel.btn_update.setEnabled(not self.busy)
        if error or len(codes) < 15:
            self.settings_panel.show_list_state(("failed", 0))
            self.log(f"✗ Could not update the list ({error or 'too few locations returned'}). "
                     "Keeping the current list.")
            return
        try:
            config.CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            config.CACHE_FILE.write_text(json.dumps(codes))
        except OSError:
            pass
        self.codes = codes
        self.fill_list()
        self.refresh_chips()
        self.settings_panel.show_list_state(("done", len(codes)))
        self.log(f"✓ List updated: {len(codes)} locations (cache: {config.CACHE_FILE})")


def main():
    installed = desktop_file_installed()
    if not installed:
        # Without a menu entry, Qt's registration with the desktop portal prints
        # a harmless "App info not found" warning. Run with --install to fix it
        # properly; until then, keep that one message out of the terminal.
        rules = os.environ.get("QT_LOGGING_RULES", "")
        os.environ["QT_LOGGING_RULES"] = (rules + ";" if rules else "") + "qt.qpa.services=false"
    hidden_start = "--hidden" in sys.argv[1:]       # (the auto start entry, with "start hidden in the tray")
    app = QApplication(sys.argv)
    logfile.install_excepthook()
    logfile.started(__version__, config.USER_DIR)
    app.setApplicationName("Hide.me VPN")
    app.setApplicationVersion(__version__)
    if installed:
        app.setDesktopFileName(APP_ID)
    app.setWindowIcon(app_icon())
    splash = None if hidden_start else make_splash()      # (no splash when it starts hidden)
    if splash:
        splash.show()
        app.processEvents()  # paint it before building the main window
    win = Window()
    app.aboutToQuit.connect(lambda: (win.auto_update.stop(), win.note_closing(), logfile.stopped()))

    def open_window():
        if not (hidden_start and win.start_hidden()):
            win.show()
        win.check_updates_at_start()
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
