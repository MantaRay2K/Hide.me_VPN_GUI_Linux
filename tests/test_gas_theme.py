"""Globe Advanced Settings (GAS): after it has been opened once, switching light <-> dark must still change all of it."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import layouts  # noqa: E402
from PyQt6.QtCore import QPoint  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])


def full_window():
    w = gui.Window()
    w.show()
    t.pump(app, 0.1)
    if w.layout_mode != layouts.FULL:          # (the layout of the last window is remembered)
        t.click(app, w, w.mode_btn)
        t.pump(app, 0.3)
    return w


def open_gas(w):
    w.open_globe_settings()
    t.pump(app, 0.3)
    return w.globe_settings


def looks(gas):
    """What a theme can change: the tab bar, a spot inside the tab pane and one on the banner's side."""
    bar = gas.tabs.tabBar()
    pane = gas.grab().toImage().pixelColor(gas.tabs.mapTo(gas, QPoint(10, bar.height() + 10)))
    return bar.grab().toImage(), pane.name()


for first, second in (("light", "dark"), ("dark", "light")):
    w = full_window()
    w.appearance.set_mode(first)
    t.pump(app, 0.2)
    open_gas(w).dismiss()                       # opened once ...
    w.appearance.set_mode(second)               # ... then the mode changes
    t.pump(app, 0.3)
    switched = looks(open_gas(w))
    w.close()
    w2 = full_window()                          # a window that was in the second mode from the start
    fresh = looks(open_gas(w2))
    check(f"opened once in {first}, then switched to {second}: the tabs look like in a fresh {second} window",
          switched[0] == fresh[0], "tab bar differs")
    check(f"... and so does the inside of the tab pane ({second})", switched[1] == fresh[1], (switched[1], fresh[1]))
    w2.close()
t.finish()
