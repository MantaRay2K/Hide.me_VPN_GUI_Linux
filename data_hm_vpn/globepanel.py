"""The globe panel of the full window: the software globe with the zoom level on it (the window makes it square).

The Test mode controls (Home, Exit, Connect, Disconnect, Auto demo) are not on the window any more: they are built here
as `test_page`, which the Globe settings window shows in its Test mode tab.

Test mode ON: you choose Home and Exit yourself, press Connect / Disconnect or let Auto demo do it, and a click on the
globe picks the exit (like the lab prototype). Test mode OFF: those controls are greyed out and the real values are
used: Home = the country of the computer's locale (or the saved choice), Exit = the selected country, and the arc
follows the real connection (the window tells the panel through the real_* methods).
The texts here are English only on purpose (globe settings are never translated).
"""
import random

from PyQt6.QtCore import QLocale, QSize, QTimer, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from data_hm_vpn import globecfg
from data_hm_vpn.globesoft import GlobeView

FALLBACK_HOME = "de"
AUTO_MS = 7000


def home_from_locale(locale_name, codes, fallback=FALLBACK_HOME):
    """'el_GR.UTF-8' -> 'gr'. hide.me says 'uk' for Great Britain. A country without a hide.me location gives the fallback."""
    name = (locale_name or "").split(".")[0].split("@")[0]
    parts = name.replace("-", "_").split("_")
    code = parts[1].lower() if len(parts) > 1 else ""
    code = "uk" if code == "gb" else code
    return code if code in codes else fallback


class GlobePanel(QWidget):
    countryClicked = pyqtSignal(str)       # a country was clicked on the globe while Test mode is off

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.cfg = globecfg.load(settings)
        self.view = GlobeView(self.cfg)
        self.codes = self.view.codes
        self.sel = None                    # the country selected in the list
        self.active = set()                # the countries really connected
        self.starting = False              # a real start command is running

        self.view.setParent(self)
        self.dark = True                   # the app's look, told by follow_theme
        self.changed = set()               # options changed in the Globe settings window and not saved yet
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.flush_options)

        self.test_box = QCheckBox("Test mode")
        self.test_box.setToolTip("On: you choose Home and Exit and press Connect. Off: the real home and the real connection are shown.")
        self.home_box, self.exit_box = QComboBox(), QComboBox()
        for box in (self.home_box, self.exit_box):
            for name, code in sorted((self.view.loc[c][0], c) for c in self.codes):
                box.addItem(name, code)
            box.setMaxVisibleItems(18)
        self.connect_btn = QPushButton("Connect")
        self.disconnect_btn = QPushButton("Disconnect")
        self.auto = QPushButton("Auto demo: off")
        self.auto.setCheckable(True)
        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self.auto_step)

        # the Test mode tab of the Globe settings window
        self.test_page = QWidget()
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.addWidget(QLabel("Home"), 0, 0)
        grid.addWidget(self.home_box, 0, 1)
        grid.addWidget(QLabel("Exit"), 1, 0)
        grid.addWidget(self.exit_box, 1, 1)
        grid.setColumnStretch(1, 1)
        buttons = QHBoxLayout()
        for widget in (self.connect_btn, self.disconnect_btn, self.auto):
            buttons.addWidget(widget)
        note = QLabel("Test mode lets you try the globe: pick any Home and Exit and press Connect. "
                      "With Test mode off the globe shows your real home and your real connection.")
        note.setWordWrap(True)
        note.setForegroundRole(note.palette().ColorRole.PlaceholderText)
        page = QVBoxLayout(self.test_page)
        page.addWidget(self.test_box)
        page.addWidget(note)
        page.addLayout(grid)
        page.addLayout(buttons)
        page.addStretch(1)

        self.test_box.setChecked(bool(self.cfg["test_mode"]))
        self.view.picked.connect(self.on_picked)
        self.test_box.toggled.connect(self.set_test_mode)
        self.home_box.currentIndexChanged.connect(self.home_chosen)
        self.exit_box.currentIndexChanged.connect(self.exit_chosen)
        self.connect_btn.clicked.connect(lambda: self.view.connect_(self.exit_box.currentData()))
        self.disconnect_btn.clicked.connect(self.view.disconnect_)
        self.auto.toggled.connect(self.toggle_auto)
        self.apply_mode(first=True)

    def sizeHint(self):
        return QSize(300, 300)

    def minimumSizeHint(self):
        return QSize(160, 160)

    def resizeEvent(self, event):
        self.view.setGeometry(self.rect())
        super().resizeEvent(event)

    # ---- real values ------------------------------------------------------------------------------------------------
    @property
    def test_mode(self):
        return self.test_box.isChecked()

    def real_home(self):
        saved = self.cfg.get("home") or ""
        return saved if saved in self.codes else home_from_locale(QLocale.system().name(), self.codes)

    def set_test_mode(self, on):
        if on:
            self.settings.setValue("globe/test_mode", True)
        else:
            self.settings.remove("globe/test_mode")
        self.settings.sync()
        self.apply_mode()

    def apply_mode(self, first=False):
        on = self.test_mode
        for widget in (self.home_box, self.exit_box, self.connect_btn, self.disconnect_btn, self.auto):
            widget.setEnabled(on)
        if not on:
            self.auto.setChecked(False)
            self.view.set_hold(False)
            self.show_real(animate=not first)
        else:
            self.sync_boxes()

    def sync_boxes(self):
        for box, code in ((self.home_box, self.view.home), (self.exit_box, self.view.exit)):
            box.blockSignals(True)
            box.setCurrentIndex(max(0, box.findData(code)))
            box.blockSignals(False)

    def show_real(self, animate=True):
        """Home, exit and the connection of the globe from the real values."""
        self.view.set_home(self.real_home())
        active = sorted(c for c in self.active if c in self.codes)
        if active:
            if self.view.state == "idle" or self.view.exit != active[0]:
                if animate:
                    self.view.connect_(active[0])
                else:
                    self.view.snap_connected(active[0])
        else:
            if self.view.state != "idle":
                self.view.disconnect_()
            if self.sel in self.codes:
                self.view.set_exit(self.sel)
        self.sync_boxes()

    def follow_theme(self, dark):
        """The globe's own look follows the app (Light / Dark) unless the user chose one in the globe settings."""
        self.dark = dark
        self.view.set_option("light", not dark)

    # ---- the options of the Globe settings window (saved in settings.ini a moment after the last change) ----------------
    def set_option(self, key, value):
        self.view.set_option(key, value)
        self.changed.add(key)
        self.save_timer.start(600)

    def reset_options(self, keys):
        """Back to the defaults for `keys` (the light look goes back to following the app)."""
        defaults = globecfg.defaults()
        defaults["light"] = not self.dark
        self.view.set_options({key: defaults[key] for key in keys})
        self.changed.update(keys)
        self.flush_options()

    def flush_options(self):
        self.save_timer.stop()
        keys, self.changed = self.changed - {"light"}, set()      # the light look follows the app: it is not saved
        if keys:
            globecfg.save_keys(self.settings, self.view.cfg, keys)
            self.settings.sync()

    # ---- what the window tells us (all of them do nothing in Test mode) ---------------------------------------------
    def real_selected(self, code):
        self.sel = code
        if not self.test_mode and code in self.codes and self.view.state == "idle" and not self.starting:
            self.view.set_exit(code)
            self.sync_boxes()

    def real_start(self, code):
        self.sel = code
        self.starting = True
        if not self.test_mode and code in self.codes:
            self.view.set_hold(True)          # wait at the end of the arc until the command is done
            self.view.connect_(code)
            self.sync_boxes()

    def real_start_done(self, ok):
        self.starting = False
        if self.test_mode:
            return
        self.view.set_hold(False)
        if not ok:
            self.view.disconnect_()

    def real_stop(self):
        if not self.test_mode:
            self.view.set_hold(False)
            self.view.disconnect_()

    def real_state(self, active, animate=True):
        """The connected countries as the system reports them (also changes made outside the app)."""
        self.active = set(active)
        if not self.test_mode and not self.starting:
            self.show_real(animate=animate)

    # ---- test mode actions ----------------------------------------------------------------------------------------
    def home_chosen(self, _index):
        if self.test_mode:
            self.view.set_home(self.home_box.currentData())

    def exit_chosen(self, _index):
        if self.test_mode:
            self.view.set_exit(self.exit_box.currentData())

    def on_picked(self, code):
        if self.test_mode:
            self.exit_box.setCurrentIndex(max(0, self.exit_box.findData(code)))    # also sets the exit
        else:
            self.countryClicked.emit(code)

    def toggle_auto(self, on):
        self.auto.setText("Auto demo: on" if on else "Auto demo: off")
        if on:
            self.auto_step()
            self.auto_timer.start(AUTO_MS)
        else:
            self.auto_timer.stop()

    def auto_step(self):
        choices = [c for c in self.codes if c != self.view.home]
        code = random.choice(choices)
        self.exit_box.blockSignals(True)
        self.exit_box.setCurrentIndex(self.exit_box.findData(code))
        self.exit_box.blockSignals(False)
        self.view.connect_(code)
