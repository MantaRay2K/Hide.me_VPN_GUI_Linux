"""Window layouts: where every widget of the main window goes.

The widgets are made once by the window. This module only arranges them, so a layout is easy to change or to add:
write a function like compact() or full(), list its widgets in the `placed` list and add it to ARRANGE.

compact: today's window, one column.   full: about 1000x700; left = search, Favorites, Recent and the whole list;
right = the window buttons, the globe, then the status, buttons, options and log. The footer runs under both.
"""
import logging

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from data_hm_vpn import globedata, logfile

COMPACT, FULL = "compact", "full"
SIZES = {COMPACT: (460, 700), FULL: (1000, 700)}      # the first size of each mode; later the size you left it at


def block(layout, margins=(0, 0, 0, 0)):
    """A layout inside a plain widget, so that it can be moved between layouts as one piece."""
    holder = QWidget()
    if margins is not None:
        layout.setContentsMargins(*margins)
    holder.setLayout(layout)
    return holder


def saved_mode(settings):
    return FULL if settings.value("layout", COMPACT) == FULL else COMPACT


def compact(w, placed):
    root = QVBoxLayout()
    top = QHBoxLayout()
    top.setSpacing(6)
    for widget, stretch in ((w.search, 1), (w.icons_block, 0)):
        top.addWidget(widget, stretch)
        placed.append(widget)
    root.addLayout(top)
    for widget, stretch in ((w.chips, 0), (w.listw, 1), (w.status_block, 0), (w.btn_block, 0), (w.btn_update, 0),
                            (w.logw, 0), (w.foot_line, 0), (w.foot_block, 0)):
        root.addWidget(widget, stretch)
        placed.append(widget)
    return root


def full(w, placed):
    root = QVBoxLayout()
    left, right = QVBoxLayout(), QVBoxLayout()
    for widget, stretch in ((w.search, 0), (w.chips_fav, 0), (w.chips_rec, 0), (w.listw, 1)):
        left.addWidget(widget, stretch)
        placed.append(widget)
    icons = QHBoxLayout()
    icons.addStretch(1)
    icons.addWidget(w.icons_block)
    placed.append(w.icons_block)
    right.addLayout(icons)
    for widget, stretch in ((w.globe_panel, 1), (w.status_block, 0), (w.btn_block, 0), (w.btn_update, 0), (w.logw, 0)):
        right.addWidget(widget, stretch)
        placed.append(widget)
    body = QHBoxLayout()
    body.addLayout(left, 4)
    body.addLayout(right, 6)
    root.addLayout(body, 1)
    for widget in (w.foot_line, w.foot_block):
        root.addWidget(widget)
        placed.append(widget)
    return root


ARRANGE = {COMPACT: compact, FULL: full}


def managed(w):
    widgets = [w.search, w.icons_block, w.chips, w.chips_fav, w.chips_rec, w.listw, w.status_block, w.btn_block,
               w.btn_update, w.logw, w.foot_line, w.foot_block]
    return widgets + ([w.globe_panel] if w.globe_panel else [])


def ensure_panel(w):
    """The globe panel is made the first time the full window is used, so the compact window never loads the globe."""
    if w.globe_panel is not None:
        return True
    if not globedata.available():
        return False
    from data_hm_vpn.globepanel import GlobePanel
    panel = GlobePanel(w.appearance.settings)
    panel.countryClicked.connect(w.pick_from_chip)
    panel.follow_theme(w.palette().color(w.backgroundRole()).lightness() < 128)
    panel.real_selected(w.current_code() if hasattr(w, "listw") else None)
    panel.real_state(w.active, animate=False)
    w.globe_panel = panel
    return True


def apply(w, mode):
    """Arranges the window in `mode` (the widgets are moved, nothing is made again)."""
    if mode == FULL and not ensure_panel(w):
        mode = COMPACT
    old = w.layout()
    trash = QWidget()                          # takes the old layout; it must live until the new one is in place
    if old is not None:
        trash.setLayout(old)
    placed = []
    new = ARRANGE[mode](w, placed)
    w.setLayout(new)
    for widget in managed(w):
        if any(widget is p for p in placed):
            widget.show()
        else:
            widget.setParent(w)                # not in this layout: keep it, out of sight
            widget.hide()
    trash.deleteLater()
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
