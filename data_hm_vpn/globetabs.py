"""The settings tabs of the Globe settings window, ported from the lab v1.3 prototype: Look, Zoom and motion, Colors, Arc and
timing. Every control knows its option (a key of globecfg.DEFAULTS); a change goes to the globe panel (`set_option`), which
draws it and saves it a moment later. "Reset to defaults" is on every tab.

English only on purpose (the globe settings are never translated, never in the locale files). No QtTest, no QtSvg.
"""
from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QToolButton,
                             QVBoxLayout, QWidget, QWidgetAction)

from data_hm_vpn import globedata
from data_hm_vpn.globelook import ARC_PRESETS, ICONS, icon_image, make_palette


class PaletteButton(QToolButton):
    """A small color button. Clicking it opens a grid of 112 colors (no true-color picker, on purpose)."""
    changed = pyqtSignal(str)

    def __init__(self, color):
        super().__init__()
        self.setFixedSize(56, 22)
        self.setToolTip("Click to choose a color")
        menu = QMenu(self)
        action = QWidgetAction(menu)
        box = QWidget()
        grid = QGridLayout(box)
        grid.setContentsMargins(6, 6, 6, 6)
        grid.setSpacing(2)
        for i, c in enumerate(make_palette()):
            b = QToolButton()
            b.setFixedSize(17, 17)
            b.setStyleSheet(f"QToolButton {{ background: {c}; border: 1px solid #00000055; }}"
                            "QToolButton:hover { border: 2px solid white; }")
            b.clicked.connect(lambda _=False, col=c: self.pick(col))
            grid.addWidget(b, i // 16, i % 16)
        action.setDefaultWidget(box)
        menu.addAction(action)
        self.menu = menu
        self.setMenu(menu)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.set_color(color)

    def pick(self, color):
        self.menu.close()
        self.set_color(color)
        self.changed.emit(color)

    def set_color(self, color):
        self.color = color
        self.setStyleSheet(f"QToolButton {{ background: {color}; border: 1px solid #888; border-radius: 3px; }}"
                           "QToolButton::menu-indicator { image: none; }")


def round_dots(n):
    return round(n, -3) if n >= 10000 else round(n, -2)


class OptionPages:
    """Makes the four pages; `pages()` -> [(tab title, widget)]."""

    def __init__(self, panel):
        self.panel = panel
        self.reg = {}          # option key -> (kind, widget, scale, value label)

    @property
    def view(self):
        return self.panel.view          # the panel may swap the 2D and the 3D globe

    def pages(self):
        return [("Look", self.tab_look()), ("Zoom and motion", self.tab_zoom()), ("Colors", self.tab_colors()),
                ("Arc and timing", self.tab_arc())]

    # ---- the pages -----------------------------------------------------------------------------------------------------
    def page(self):
        w, side = QWidget(), QVBoxLayout()
        w.setLayout(side)
        return w, side

    def reset_button(self, side, keys):
        b = QPushButton("Reset to defaults")
        b.clicked.connect(lambda: self.reset_keys(keys))
        side.addStretch(1)
        side.addWidget(b)

    def tab_look(self):
        w, side = self.page()
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        side.addLayout(grid)
        self.slider(grid, 0, "Dot size", "dot_size", 40, 300, 100)
        self.slider(grid, 1, "Marker size", "marker_size", 50, 300, 100)
        self.slider(grid, 2, "Glow", "glow", 0, 100, 100)
        self.slider(grid, 3, "Idle spin (deg/s)", "spin", 0, 30, 1)
        grid.addWidget(QLabel("Home icon"), 4, 0)
        grid.addWidget(self.icon_box("home_icon"), 4, 1, 1, 2)
        grid.addWidget(QLabel("Exit icon"), 5, 0)
        grid.addWidget(self.icon_box("exit_icon"), 5, 1, 1, 2)
        keys = ["dot_size", "marker_size", "glow", "spin", "home_icon", "exit_icon"]
        for label, key in (("Borders", "borders"), ("Coastline", "coast"), ("Atmosphere", "atmos"), ("Country pins", "pins"),
                           ("Names of home and exit", "labels"), ("Names of ALL countries that can connect", "all_names"),
                           ("Light globe (space stays dark)", "light"), ("Show speed", "fps")):
            side.addWidget(self.check(label, key))
            keys.append(key)
        self.reset_button(side, keys)
        return w

    def tab_zoom(self):
        w, side = self.page()
        side.addWidget(QLabel("Dot detail (the most dots used when zooming in)"))
        box = QComboBox()
        for lvl, name in ((2, "High"), (1, "Medium"), (0, "Low")):
            box.addItem(f"{name} - {round_dots(globedata.count(lvl)):,} dots", lvl)
        box.currentIndexChanged.connect(lambda: self.set_option("detail_max", box.currentData()))
        self.reg["detail_max"] = ("combo", box, 1, None)
        self.sync_widget("detail_max")
        side.addWidget(box)
        note = QLabel("Slower computer? Choose Medium or Low. Coastline and border detail do not change.")
        note.setWordWrap(True)
        side.addWidget(note)
        side.addSpacing(8)
        side.addWidget(self.check("Auto zoom when connecting", "auto_zoom"))
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        side.addLayout(grid)
        self.slider(grid, 0, "Auto zoom fit (%)", "fit", 50, 95, 1)
        self.slider(grid, 1, "No auto zoom above (deg)", "zoom_limit", 5, 180, 1)
        side.addSpacing(8)
        side.addWidget(self.check("Glide after letting go of the globe", "glide"))
        grid2 = QGridLayout()
        grid2.setColumnStretch(1, 1)
        side.addLayout(grid2)
        self.slider(grid2, 0, "Glide strength (%)", "glide_strength", 0, 100, 1)
        self.reset_button(side, ["detail_max", "auto_zoom", "fit", "zoom_limit", "glide", "glide_strength"])
        return w

    def tab_colors(self):
        w, side = self.page()
        grid = QGridLayout()
        side.addLayout(grid)
        keys = []
        for r, (label, key) in enumerate((("Other countries (dots)", "land"), ("Countries that can connect", "hideme"),
                                          ("Home country (dots, border)", "home"), ("Connecting (exit country)", "connecting"),
                                          ("Connected (exit country)", "connected"),
                                          ("Home marker", "home_marker"), ("Exit marker", "exit_marker"))):
            grid.addWidget(QLabel(label), r, 0)
            b = PaletteButton("#888888")
            b.changed.connect(lambda c, k="c_" + key: self.set_option(k, c))
            grid.addWidget(b, r, 1)
            self.reg["c_" + key] = ("color", b, 1, None)
            self.sync_widget("c_" + key)
            keys.append("c_" + key)
        note = QLabel("The palette has 112 colors: 16 hues in 6 shades, and 16 grays. Reset goes back to the splash colors. "
                      "A marker you have not colored follows its country (the exit marker also changes while connecting). "
                      "The expanding rings around the exit always show the connecting / connected color.")
        note.setWordWrap(True)
        side.addWidget(note)
        self.reset_button(side, keys)
        return w

    def tab_arc(self):
        w, side = self.page()
        side.addWidget(QLabel("Arc colors"))
        self.arc_box = QComboBox()
        for name in ARC_PRESETS:
            self.arc_box.addItem(name, name)
        self.arc_box.currentIndexChanged.connect(lambda: self.set_option("arc_preset", self.arc_box.currentData()))
        self.reg["arc_preset"] = ("combo", self.arc_box, 1, None)
        self.sync_widget("arc_preset")
        side.addWidget(self.arc_box)
        row = QHBoxLayout()
        row.addWidget(QLabel("Custom: start"))
        self.arc_a, self.arc_b = PaletteButton("#35d8f0"), PaletteButton("#ff5fd2")
        self.arc_a.changed.connect(lambda c: self.set_custom_arc("arc_custom_a", c))
        self.arc_b.changed.connect(lambda c: self.set_custom_arc("arc_custom_b", c))
        self.reg["arc_custom_a"] = ("color", self.arc_a, 1, None)
        self.reg["arc_custom_b"] = ("color", self.arc_b, 1, None)
        self.sync_widget("arc_custom_a")
        self.sync_widget("arc_custom_b")
        row.addWidget(self.arc_a)
        row.addWidget(QLabel("end"))
        row.addWidget(self.arc_b)
        row.addStretch(1)
        side.addLayout(row)
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        side.addLayout(grid)
        self.slider(grid, 0, "Color change at (%)", "arc_mid", 0, 100, 1)
        self.slider(grid, 1, "Arc time (s)", "arc_dur", 3, 40, 10)
        self.slider(grid, 2, "Turn and zoom time (s)", "turn_dur", 3, 40, 10)
        self.slider(grid, 3, "Handshake wait (s)", "handshake", 0, 30, 10)
        self.slider(grid, 4, "Arc view tilt (deg)", "tilt", 0, 60, 1)
        self.reset_button(side, ["arc_preset", "arc_custom_a", "arc_custom_b", "arc_mid", "arc_dur", "turn_dur", "handshake", "tilt"])
        return w

    # ---- controls that know their option ------------------------------------------------------------------------------
    def slider(self, grid, row, label, key, lo, hi, scale):
        grid.addWidget(QLabel(label), row, 0)
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        val = QLabel("")
        val.setMinimumWidth(34)
        self.reg[key] = ("slider", s, scale, val)
        self.sync_widget(key)
        s.valueChanged.connect(lambda v, k=key, sc=scale: self.set_option(k, v / sc))
        grid.addWidget(s, row, 1)
        grid.addWidget(val, row, 2)

    def check(self, label, key):
        c = QCheckBox(label)
        self.reg[key] = ("check", c, 1, None)
        self.sync_widget(key)
        c.toggled.connect(lambda on, k=key: self.set_option(k, on))
        return c

    def icon_box(self, key):
        box = QComboBox()
        box.setIconSize(QSize(22, 22))
        text = box.palette().color(box.palette().ColorRole.Text).name()
        for kind in ICONS:
            img, _ = icon_image(kind, text, 44)
            box.addItem(QIcon(QPixmap.fromImage(img)), kind, kind)
        box.setMaxVisibleItems(16)
        self.reg[key] = ("combo", box, 1, None)
        self.sync_widget(key)
        box.currentIndexChanged.connect(lambda _=0, k=key, b=box: self.set_option(k, b.currentData()))
        return box

    def sync_widget(self, key):
        """Shows the value the globe has for this option in its control (without sending a change)."""
        kind, w, scale, val = self.reg[key]
        v = self.view.cfg[key]
        w.blockSignals(True)
        if kind == "slider":
            w.setValue(round(v * scale))
            val.setText(f"{v:g}")
        elif kind == "check":
            w.setChecked(bool(v))
        elif kind == "combo":
            w.setCurrentIndex(max(0, w.findData(v)))
        elif kind == "color":
            if key.endswith("_marker"):
                w.set_color(self.view.marker_color(key[2:-7]))
            else:
                w.set_color(self.view.col(key[2:]) if key.startswith("c_") else v)
        w.blockSignals(False)

    def sync_all(self):
        for key in self.reg:
            self.sync_widget(key)

    # ---- actions ----------------------------------------------------------------------------------------------------------
    def set_option(self, key, value):
        self.panel.set_option(key, value)
        kind, w, scale, val = self.reg[key]
        if kind == "slider":
            val.setText(f"{self.view.cfg[key]:g}")
        if key.startswith(("c_", "arc_")) or key == "light":
            self.sync_colors()

    def sync_colors(self):
        """A marker with no color of its own follows its country: its button shows the color that is in use now."""
        for key in ("c_home_marker", "c_exit_marker", "c_land", "c_hideme", "c_home", "c_connecting", "c_connected"):
            if key in self.reg:
                self.sync_widget(key)

    def set_custom_arc(self, key, color):
        self.panel.set_option(key, color)
        self.arc_box.setCurrentIndex(self.arc_box.findData("Custom"))      # this also applies the preset
        self.panel.set_option("arc_preset", "Custom")

    def reset_keys(self, keys):
        self.panel.reset_options(keys)
        for key in keys:
            if key in self.reg:
                self.sync_widget(key)
