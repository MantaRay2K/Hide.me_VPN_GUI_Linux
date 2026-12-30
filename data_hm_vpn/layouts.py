"""Window layouts: where every widget of the main window goes.

The widgets are made once by the window. This module only arranges them, so a layout is easy to change or to add:
write a function like compact() or full(), list its widgets in the `placed` list and add it to ARRANGE.

compact: 500x700, one column: the search bar with the four small buttons, Favorites / Recent, the list, the status,
the buttons and the log.   full: 1000x700 = the same column on the left and a second 500x700 area on the right: the globe
(a square, its top level with the search bar) and under it the splash picture. The footer runs under both halves,
so the picture's bottom and the log's bottom line up.
"""
import logging

from PyQt6 import sip
from PyQt6.QtCore import QSize
from PyQt6.QtWidgets import QHBoxLayout, QStyle, QVBoxLayout, QWidget

from data_hm_vpn import globedata, logfile

COMPACT, FULL = "compact", "full"
SIZES = {COMPACT: (500, 700), FULL: (1000, 700)}      # the first size of each mode; later the size you left it at
MIN_WIDTH = {COMPACT: 460, FULL: 920}                 # narrowest the window can be made (the Settings panel needs about 450)


def block(layout, margins=(0, 0, 0, 0)):
    """A layout inside a plain widget, so that it can be moved between layouts as one piece."""
    holder = QWidget()
    if margins is not None:
        layout.setContentsMargins(*margins)
    holder.setLayout(layout)
    return holder


def saved_mode(settings):
    """The window mode it was left in."""
    return FULL if settings.value("layout", COMPACT) == FULL else COMPACT


START_CHOICES = ("full", "compact", "last")     # "Window Layout at startup": always full, always compact, or as it was left
START_KEY = "layout_start"


def start_choice(settings):
    value = str(settings.value(START_KEY, "last"))
    return value if value in START_CHOICES else "last"


def start_mode(settings):
    """The mode a new window starts in."""
    choice = start_choice(settings)
    return FULL if choice == "full" else COMPACT if choice == "compact" else saved_mode(settings)


class RightPane(QWidget):
    """The right half of the full window: the globe, a square as wide as the pane, at the top; under it the splash picture
    in the space that is left: the splash picture, or (2.4) the map of the place instead of it. (Done by hand: a layout
    cannot make a widget square.)"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.globe = self.picture = self.map = None

    def adopt(self, globe, picture, map_widget):
        self.globe, self.picture, self.map = globe, picture, map_widget
        for part in (globe, picture, map_widget):
            part.setParent(self)
        map_widget.hide()
        self.arrange()

    def show_map(self, on):
        """The map takes the place of the splash picture (and gives it back)."""
        if self.map is None:
            return
        self.map.setVisible(bool(on))
        self.picture.setVisible(not on)

    def side(self):
        return max(1, min(self.width(), self.height()))

    def arrange(self):
        if self.globe is None:
            return
        side = self.side()
        self.globe.setGeometry(0, 0, side, side)
        below = (0, side, self.width(), max(0, self.height() - side))
        self.picture.setGeometry(*below)
        self.map.setGeometry(*below)

    def resizeEvent(self, event):
        self.arrange()
        super().resizeEvent(event)

    def minimumSizeHint(self):
        return QSize(300, 300)

    def sizeHint(self):
        return QSize(500, 700)


def margin(w):
    return w.style().pixelMetric(QStyle.PixelMetric.PM_LayoutLeftMargin)


def spacing(w):
    """The gap between rows, written down for every layout: a nested layout would otherwise take its parent's spacing."""
    gap = w.style().pixelMetric(QStyle.PixelMetric.PM_LayoutVerticalSpacing)
    return gap if gap >= 0 else 6


def column(w, placed):
    """The compact window's column (without the footer): this is the left half of the full window too."""
    col = QVBoxLayout()
    col.setSpacing(spacing(w))
    top = QHBoxLayout()
    top.setSpacing(6)
    for widget, stretch in ((w.search, 1), (w.icons_block, 0)):
        top.addWidget(widget, stretch)
        placed.append(widget)
    col.addLayout(top)
    for widget, stretch in ((w.chips, 0), (w.listw, 1), (w.status_block, 0), (w.btn_block, 0), (w.btn_update, 0),
                            (w.logw, 0)):
        col.addWidget(widget, stretch)
        placed.append(widget)
    col.setContentsMargins(0, 0, 0, 0)
    return col


def footer(w, root, placed):
    for widget in (w.foot_line, w.foot_block):
        root.addWidget(widget)
        placed.append(widget)


def compact(w, placed):
    root = QVBoxLayout()
    m = margin(w)
    root.setContentsMargins(m, m, m, m)
    root.setSpacing(spacing(w))
    root.addLayout(column(w, placed), 1)
    footer(w, root, placed)
    return root


def full(w, placed):
    root = QVBoxLayout()
    m = margin(w)
    root.setContentsMargins(m, m, m, m)
    root.setSpacing(spacing(w))
    body = QHBoxLayout()
    body.setSpacing(2 * m)             # two halves of 500 pixels, each with its own margin: the left one is the compact window
    body.addLayout(column(w, placed), 1)
    body.addWidget(w.right_pane, 1)
    placed.extend((w.right_pane, w.globe_panel, w.splash_pic, w.place_map))      # the globe and the picture live inside the right pane
    root.addLayout(body, 1)
    footer(w, root, placed)
    return root


ARRANGE = {COMPACT: compact, FULL: full}


def managed(w):
    widgets = [w.search, w.icons_block, w.chips, w.listw, w.status_block, w.btn_block, w.btn_update, w.logw, w.foot_line,
               w.foot_block]
    return widgets + ([w.right_pane] if w.globe_panel else [])


def ensure_panel(w):
    """The globe panel is made the first time the full window is used, so the compact window never loads the globe."""
    if w.globe_panel is not None:
        return True
    if not globedata.available():
        return False
    from data_hm_vpn.globepanel import GlobePanel
    from data_hm_vpn.placemap import PlaceMap
    from data_hm_vpn.splash import SplashPicture
    panel = GlobePanel(w.appearance.settings)
    panel.countryClicked.connect(w.pick_from_chip)
    if hasattr(w, "settings_panel"):                   # (at start-up in the full window the Settings panel comes later)
        panel.engineNote.connect(w.settings_panel.refresh_engine_note)
    panel.real_selected(w.current_code() if hasattr(w, "listw") else None)
    panel.real_state(w.active, animate=False)
    w.globe_panel = panel
    w.splash_pic = SplashPicture()
    w.right_pane = RightPane()
    w.place_map = PlaceMap(w.appearance.settings)
    w.right_pane.adopt(panel, w.splash_pic, w.place_map)
    w.update_map()
    return True


def drop_layout(old):
    """Deletes a layout and leaves its widgets where they are (children of the window, nothing is moved).

    The old way parked the widgets on a throw-away widget for a moment. A 3D globe (a QQuickWidget) that leaves its window
    and comes back makes Qt Quick 3D crash (Qt 6.11: "Assertion '__n < this->size()' failed" or a segmentation fault),
    so a widget must never be moved out of the window while the layouts are changed."""
    def empty(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.layout() is not None:
                empty(item.layout())
    empty(old)
    sip.delete(old)


def apply(w, mode):
    """Arranges the window in `mode` (the widgets are moved, nothing is made again)."""
    if mode == FULL and not ensure_panel(w):
        mode = COMPACT
    old = w.layout()
    if old is not None:
        drop_layout(old)
    placed = []
    new = ARRANGE[mode](w, placed)
    w.setLayout(new)
    for widget in managed(w):
        if any(widget is p for p in placed):
            widget.show()
        else:
            widget.setParent(w)                # not in this layout: keep it, out of sight
            widget.hide()
    w.layout_mode = mode
    return mode


def keep_on_screen(w):
    geo = w.screen().availableGeometry() if w.screen() else None
    if geo is None:
        return
    w.resize(min(w.width(), geo.width()), min(w.height(), geo.height()))
    frame = w.frameGeometry()
    x = min(max(frame.x(), geo.x()), geo.right() - frame.width() + 1)
    y = min(max(frame.y(), geo.y()), geo.bottom() - frame.height() + 1)
    w.move(x, y)


def switch(w, mode=None):
    """To the other mode (or to `mode`). Returns the mode now in use."""
    target = mode or (FULL if w.layout_mode == COMPACT else COMPACT)
    if target == w.layout_mode:
        return target
    if target == FULL and not globedata.available():
        w.log("✗ The globe map data (data_hm_vpn/globe.bin) is missing, so there is no full window")
        logfile.event("ui", "Full window not possible: globe.bin missing or damaged", logging.WARNING)
        return w.layout_mode
    w.sizes[w.layout_mode] = (w.width(), w.height())
    if target == COMPACT and w.globe_settings is not None:
        w.globe_settings.dismiss()             # the globe settings need the globe
    w.setMinimumSize(0, 0)
    now = apply(w, target)
    w.update_minimum_height()
    w.resize(*w.sizes.get(now, SIZES[now]))
    if w.isVisible():
        keep_on_screen(w)
    w.appearance.settings.setValue("layout", now)
    w.appearance.settings.sync()
    logfile.event("ui", f"Window layout: {now}")
    w.update_theme_button()
    w.refresh_chips()
    return now
