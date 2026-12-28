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

# --- the minimize option was removed (Wayland never reports a minimize) ------------------------------------------------
trayicon.available = lambda: True
t.reset_fake_state()
w = window()
sp = w.settings_panel
check("there is no minimize option any more (Settings, module, saved value)", not hasattr(sp, "min_switch") and not hasattr(trayicon, "minimize_wanted")
      and not any("inimize" in lbl.text() for lbl in sp.findChildren(type(sp.tray_label))))
w.appearance.settings.remove(trayicon.KEY)
w.appearance.settings.setValue("minimize_to_tray", True)       # an old settings file: it is simply ignored
w.tray.apply()
check("... an old saved value changes nothing (no tray icon, the window minimizes as usual)", not w.tray.in_use())
w.showMinimized()
t.pump(app, 0.1)
check("... the minimize button works as usual", w.isMinimized())
w.showNormal()
t.pump(app, 0.1)

# --- the tray menu: Open window, Start / Stop, Quit ---------------------------------------------------------------
import time  # noqa: E402

t.reset_fake_state()
w = window()
w.appearance.settings.remove("recent")
w.recent = []
w.settings_panel.tray_switch.setChecked(True)
tray = w.tray
acts = [a.text() for a in tray.menu.actions() if not a.isSeparator()]
check("the menu has Open window, Start and Quit, in this order", acts[0] == "Open window" and acts[2] == "Quit" and len(acts) == 3, acts)
check("never connected from the window: Start says so and is greyed out", tray.act_toggle.text().startswith("Start (") and not tray.act_toggle.isEnabled(), tray.act_toggle.text())
before = len(w.active)
w.tray_toggle()
check("... and pressing it does nothing", len(w.active) == before)
code = sorted(w.known_codes())[0]
w.record_recent(code)
tray.refresh_menu()
check("after a connection in the window: Start names the place that was connected last",
      tray.act_toggle.text() == "Start: " + gui.name_of(code) and tray.act_toggle.isEnabled(), tray.act_toggle.text())
other = sorted(w.known_codes())[1]
w.record_recent(other)
w.record_recent(code)
check("the place is the top of the Recent list (the last one connected)", w.last_place() == code)
w.recent = ["zz", other]
check("a place the list does not have (any more) is skipped", w.last_place() == other)
w.recent = [code]

calls = []
w.start_code = lambda c: calls.append(("start", c))
w.do_stop = lambda: calls.append(("stop",))
w.tray_toggle()
check("Start from the tray starts that place, and selects it in the list", calls == [("start", code)] and w.current_code() == code, calls)
w.busy = True
tray.refresh_menu()
w.tray_toggle()
check("while a command is running the item is greyed out and does nothing", not tray.act_toggle.isEnabled() and calls == [("start", code)])
w.busy = False
w.active = {code}
tray.refresh_menu()
check("connected: the item says Stop", tray.act_toggle.text() == "Stop" and tray.act_toggle.isEnabled())
w.tray_toggle()
check("Stop from the tray stops the VPN", calls[-1] == ("stop",))
check("the Start / Stop choices are in the log", "Start from the tray menu" in lines(w) and "Stop from the tray menu" in lines(w))
del w.start_code, w.do_stop
w.active = set()

# --- a real Start and Stop through the tray menu (fake systemd, fake polkit) ----------------------------------------
t.reset_fake_state()
w = window()
w.settings_panel.tray_switch.setChecked(True)
code = sorted(w.known_codes())[0]
w.record_recent(code)
w.tray_toggle()
t.wait_idle(app, w)
t.pump(app, 0.3)
check("Start from the tray really connects (the place connected last)", code in w.active and w.tray.act_toggle.text() == "Stop", (w.active, w.tray.act_toggle.text()))
w.tray_toggle()
t.wait_idle(app, w)
t.pump(app, 0.3)
check("Stop from the tray really disconnects", not w.active and w.tray.act_toggle.text().startswith("Start: "), (w.active, w.tray.act_toggle.text()))

# --- the tooltip: status and how long the VPN has been connected -------------------------------------------------------
tray = w.tray
tray.set_state(False, "Not connected")
tray.set_since(None)
check("not connected: the tooltip has the status and no time, and the clock does not run", tray.icon.toolTip() == "hide.me VPN\nNot connected" and not tray.ticker.isActive(), tray.icon.toolTip())
tray.set_state(True, "Connected to Serbia")
tray.set_since(time.time() - 3725)
check("connected: the tooltip adds the connection time", tray.icon.toolTip().endswith("Connection time: 01:02:05") and "Connected to Serbia" in tray.icon.toolTip(), tray.icon.toolTip())
check("... and a timer keeps it up to date", tray.ticker.isActive() and tray.ticker.interval() == 1000)
tray.set_since(time.time() - 90000)
check("after a day it shows the days too", "Connection time: 1d 01:00:00" in tray.icon.toolTip(), tray.icon.toolTip())
tray.set_since(None)
check("a start that is not known: no time (and no timer)", "Connection time" not in tray.icon.toolTip() and not tray.ticker.isActive())
tray.set_since(time.time() - 5)
tray.set_state(False, "Not connected")
check("disconnected: the time and the timer are gone", "Connection time" not in tray.icon.toolTip() and not tray.ticker.isActive())
tray.set_state(True, "Connected to Serbia")
check("connected again with a known start: the time is back", "Connection time: 00:00:0" in tray.icon.toolTip() and tray.ticker.isActive())
w.settings_panel.tray_switch.setChecked(False)
check("when the tray option is turned off the timer stops", not tray.ticker.isActive())

trayicon.available = lambda: False          # no tray on this desktop
w = window()
w.showMinimized()
t.pump(app, 0.2)
check("without a tray the window is never lost", w.isVisible() or w.isMinimized())

t.finish()
