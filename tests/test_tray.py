"""The option "Close button hides to the system tray": off by default, saved, the window can never be lost."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import layouts, trayicon  # noqa: E402
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon  # noqa: E402

app = QApplication([])
trayicon.available = lambda: True          # the offscreen test screen has no tray: pretend it has one
TRIGGER = QSystemTrayIcon.ActivationReason.Trigger


def window():
    w = gui.Window()
    w.show()
    t.pump(app, 0.05)
    return w


seen = []          # every line the program writes to its log file


def _spy(name):
    original = getattr(gui.logfile, name)
    setattr(gui.logfile, name, lambda *args, **kw: (seen.append(str(args[-1])), original(*args, **kw))[1])


_spy("event")
_spy("warn")


def lines(w):
    return "\n".join(seen)


# --- off by default ------------------------------------------------------------------------------------------
w = window()
sp = w.settings_panel
check("the option is in the Settings panel with a text and a tooltip",
      sp.tray_label.text() == "Close button hides to the system tray" and bool(sp.tray_switch.toolTip()))
check("it is off by default, nothing is saved, and no tray icon is made (it costs nothing)",
      not sp.tray_switch.isChecked() and w.appearance.settings.value("close_to_tray") is None and w.tray.icon is None)
check("it is the last of the switches and has a place in the Tab order", sp.tray_switch in sp.stops)
check("off: the program quits when the last window closes", QApplication.quitOnLastWindowClosed())
check("off: the close button closes the window as always", w.close() is True and not w.isVisible())

# --- turning it on -----------------------------------------------------------------------------------------------
w = window()
w.settings_panel.tray_switch.setChecked(True)
check("turning it on saves it", trayicon.wanted(w.appearance.settings) is True)
check("the tray icon is made and shown", w.tray.in_use() and w.tray.icon.isVisible())
check("hiding the window must not end the program", not QApplication.quitOnLastWindowClosed())
check("the log says so", "Close button hides to the system tray: on" in lines(w))
check("the tray menu has Open window and Quit", (w.tray.act_open.text(), w.tray.act_quit.text()) == ("Open window", "Quit"))

check("the close button now only hides the window (the close is refused)", w.close() is False and not w.isVisible())
check("the log says the window went to the tray", "Window hidden to the system tray" in lines(w))
w.tray.clicked(TRIGGER)
t.pump(app, 0.05)
check("a click on the tray icon brings the window back", w.isVisible())
w.tray.clicked(QSystemTrayIcon.ActivationReason.MiddleClick)
check("other clicks do nothing", w.isVisible())
w.hide()
w.tray.act_open.trigger()
check("Open window in the menu brings it back too", w.isVisible())

# the dot on the icon and the tooltip follow the connection
t.reset_fake_state()
w.refresh_state(force=True)
check("not connected: red dot, tooltip says not connected", not w.tray.connected and "Not connected" in w.tray.icon.toolTip())
t.set_active("rs")
w.refresh_state(force=True)
check("connected: green dot, tooltip says where", w.tray.connected and "Serbia" in w.tray.icon.toolTip(), w.tray.icon.toolTip())
for size in trayicon.SIZES:
    on, off = trayicon.draw_icon(size, True), trayicon.draw_icon(size, False)
    spot = int(size - size * trayicon.DOT - 1)          # the middle of the dot
    a, b = on.toImage().pixelColor(spot, spot), off.toImage().pixelColor(spot, spot)
    check(f"{size}px: real pixels (no screen scaling) and a green dot when connected, red when not",
          on.devicePixelRatio() == 1.0 and on.width() == size and a.green() > a.red() and b.red() > b.green(), (a.name(), b.name()))
check("the icon holds every size, for the connected and the not connected state",
      len(trayicon.make_icon(True).availableSizes()) == len(trayicon.SIZES))
check("the tooltip of the setting is three lines", w.settings_panel.tray_switch.toolTip().count("\n") == 2)

# a language change redraws the menu
w.apply_language("en")
check("a language change keeps the menu texts", w.tray.act_quit.text() == "Quit")

# the tray's Quit really quits; so does a closing desktop session
w.tray.really_quit = True
check("after Quit the close is accepted", w.close() is True)
w.tray.really_quit = False
w.show()
w.tray.session_ending = lambda: True
check("a desktop that is logging out is never kept waiting", w.close() is True)
del w.tray.session_ending

# --- the full window: the globe must stop while the window is hidden -----------------------------------------------
w = window()
t.click(app, w, w.mode_btn)
t.pump(app, 0.2)
check("the full window has its globe running", w.layout_mode == layouts.FULL and w.globe_panel.view.timer.isActive())
w.close()
t.pump(app, 0.1)
check("hidden to the tray: the globe timer stops (no CPU)", not w.isVisible() and not w.globe_panel.view.timer.isActive())
w.tray.clicked(TRIGGER)
t.pump(app, 0.2)
check("brought back: the globe runs again", w.isVisible() and w.globe_panel.view.timer.isActive())

# --- a saved "on" survives a new start; and no tray means the X closes as usual -----------------------------------------
w = window()
check("a new window starts with it on, and the icon is there", w.settings_panel.tray_switch.isChecked() and w.tray.in_use())
w.settings_panel.tray_switch.setChecked(False)
check("turning it off hides the icon and the program quits with its last window again",
      not w.tray.in_use() and QApplication.quitOnLastWindowClosed() and trayicon.wanted(w.appearance.settings) is False)
check("off again: the close button closes", w.close() is True)

w = window()
w.settings_panel.tray_switch.setChecked(True)
trayicon.available = lambda: False          # the desktop's tray goes away (e.g. the panel restarts)
w.tray.apply()
check("without a tray the X closes the window, it can never be lost", w.close() is True and "No system tray found" in lines(w))
w = window()
check("without a tray the switch is greyed out and says why", not w.settings_panel.tray_switch.isEnabled()
      and "No system tray" in w.settings_panel.tray_switch.toolTip())
check("a saved choice is kept (shown on) while the tray is missing", w.settings_panel.tray_switch.isChecked())

# --- the option "Minimize button hides to the system tray" ----------------------------------------------------------
trayicon.available = lambda: True
t.reset_fake_state()
w = window()
sp = w.settings_panel
for key in (trayicon.KEY, trayicon.KEY_MINIMIZE):
    w.appearance.settings.remove(key)
w.tray.apply()
w.settings_panel.refresh()
check("the minimize option is in Settings, with a text and a tooltip, off by default and not saved",
      sp.min_label.text() == "Minimize button hides to the system tray" and bool(sp.min_switch.toolTip()) and not sp.min_switch.isChecked()
      and w.appearance.settings.value(trayicon.KEY_MINIMIZE) is None)
w.showMinimized()
t.pump(app, 0.1)
check("off: the minimize button works as usual (the window is minimized, not hidden to a tray)", w.isMinimized() and not w.tray.in_use())
w.showNormal()
t.pump(app, 0.1)

sp.min_switch.setChecked(True)
check("turning it on saves it, and makes the tray icon (the close option is still off)",
      trayicon.minimize_wanted(w.appearance.settings) is True and trayicon.wanted(w.appearance.settings) is False and w.tray.in_use())
check("the log says so", "Minimize button hides to the system tray: on" in lines(w))
check("the program keeps running without a window", not QApplication.quitOnLastWindowClosed())
w.showMinimized()
t.pump(app, 0.2)
check("on: minimizing hides the window to the tray (and it is no longer 'minimized')", not w.isVisible() and not w.isMinimized())
check("the log says the window went to the tray", "Window minimized to the system tray" in lines(w))
w.tray.clicked(TRIGGER)
t.pump(app, 0.1)
check("a click on the tray icon brings it back as a normal window", w.isVisible() and not w.isMinimized())
check("the close button still closes (only the minimize option is on)", w.close() is True)

w = window()
sp = w.settings_panel
sp.tray_switch.setChecked(True)
sp.min_switch.setChecked(True)
sp.tray_switch.setChecked(False)
check("turning the close option off keeps the tray for the minimize option", w.tray.in_use())
sp.min_switch.setChecked(False)
check("both off: the tray icon goes", not w.tray.in_use() and QApplication.quitOnLastWindowClosed())

trayicon.available = lambda: False          # no tray on this desktop
w = window()
w.appearance.settings.setValue(trayicon.KEY_MINIMIZE, True)
w.tray.apply()
w.showMinimized()
t.pump(app, 0.2)
check("without a tray the minimize button works as usual, the window is never lost", w.isVisible() or w.isMinimized())
w = window()
check("without a tray the minimize switch is greyed out and says why", not w.settings_panel.min_switch.isEnabled()
      and "No system tray" in w.settings_panel.min_switch.toolTip())

t.finish()
