"""The Settings window in three tabs: General | Globe+Map | Installs. What is on which tab, the keyboard, the height, light <-> dark."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import layouts, trayicon  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication([])
trayicon.available = lambda: True


def window():
    w = gui.Window()
    w.show()
    t.pump(app, 0.1)
    if w.layout_mode == layouts.FULL:        # (the layout of the last window is remembered) these tests use the compact one
        t.click(app, w, w.mode_btn)
        t.pump(app, 0.3)
    return w


w = window()
sp = w.settings_panel
sp.open()
t.pump(app, 0.2)
tabs = sp.tabs
check("four tabs: General, VPN, Globe+Map, Installs", [tabs.tabText(i) for i in range(tabs.count())] == ["General", "VPN", "Globe+Map", "Installs"],
      [tabs.tabText(i) for i in range(tabs.count())])
on = lambda i, *widgets: all(tabs.widget(i).isAncestorOf(x) for x in widgets)   # noqa: E731
check("General: language, splash, updates, layout, the tray option, the IP address option, auto start at boot and auto start hidden",
      on(0, sp.lang_box, sp.splash_switch, sp.updates_switch, sp.layout_box, sp.tray_switch, sp.ip_switch, sp.auto_switch, sp.hidden_switch,
         sp.lang_label, sp.splash_label, sp.updates_label, sp.layout_label, sp.tray_label, sp.ip_label, sp.auto_label, sp.hidden_label))
check("VPN: the update-list button (first, at the top), its state line and the text that says the options come at v3.0",
      on(1, sp.btn_update, sp.list_note, sp.vpn_soon))
tabs.setCurrentIndex(1)
t.pump(app, 0.1)
check("... the button is above the text, and the text is centred (horizontally and vertically in the page)",
      sp.btn_update.geometry().bottom() < sp.vpn_soon.geometry().top() and sp.btn_update.geometry().top() < 40
      and abs(sp.vpn_soon.geometry().center().x() - tabs.widget(1).width() / 2) <= 4, (sp.btn_update.geometry(), sp.vpn_soon.geometry(), tabs.widget(1).size()))
tabs.setCurrentIndex(0)
t.pump(app, 0.05)
check("Globe: the Globe Advanced Settings button with its hint, the engine type and the start country (English only)",
      on(2, sp.btn_globe, sp.globe_hint, sp.engine_box, sp.engine_label, sp.engine_note, sp.home_box, sp.home_label))
check("Installs: the password message and its button", on(3, sp.password_line, sp.btn_password))
check("Close is below the tabs, not in one", not any(tabs.widget(i).isAncestorOf(sp.btn_close) for i in range(4)) and sp.card.isAncestorOf(sp.btn_close))
check("it opens on General", tabs.currentIndex() == 0)
check("the Globe tab title is English only: not in the locale files", all("Globe" not in v for k, v in gui.i18n.STRINGS["en"].items() if k.startswith("settings.tab")) if hasattr(gui.i18n, "STRINGS") else True)

tabs.setCurrentIndex(3)
sp.dismiss()
sp.open()
t.pump(app, 0.1)
check("it opens on General again, even when it was left on another tab", tabs.currentIndex() == 0)

# the keyboard
sp.auto_switch.setFocus()
sp.focusNextPrevChild(True)
check("Tab from the last General control goes to Close (what is on a hidden tab is skipped)", app.focusWidget() is sp.btn_close, app.focusWidget())
sp.focusNextPrevChild(False)
check("Shift+Tab goes back", app.focusWidget() is sp.auto_switch, app.focusWidget())
sp.tabs.tabBar().setFocus()
sp.focusNextPrevChild(True)
check("Tab from the tab bar goes into the page", app.focusWidget() is sp.lang_box, app.focusWidget())
tabs.setCurrentIndex(1)
t.pump(app, 0.05)
sp.tabs.tabBar().setFocus()
sp.focusNextPrevChild(True)
check("on the VPN tab Tab goes to the update button", app.focusWidget() is sp.btn_update, app.focusWidget())
tabs.setCurrentIndex(2)
t.pump(app, 0.05)
sp.tabs.tabBar().setFocus()
sp.focusNextPrevChild(True)
check("on the Globe tab (compact: its button is greyed out) Tab goes to the first usable control", app.focusWidget() is sp.engine_box, app.focusWidget())

# nothing cut off on any tab, and the window stays within its size
bad = []
for i in range(tabs.count()):
    tabs.setCurrentIndex(i)
    t.pump(app, 0.05)
    for lab in tabs.widget(i).findChildren(QLabel):
        if lab.isVisible() and lab.wordWrap() and lab.height() < lab.heightForWidth(lab.width()):
            bad.append((tabs.tabText(i), lab.text()[:30]))
check("no wrapped text is cut off on any tab", not bad, bad)
check("the window is not taller than its 700 pixels because of the Settings", w.minimumHeight() <= 700, w.minimumHeight())
sp.dismiss()

# light <-> dark: opened once, then the mode changes (the style sheet of the tabs must follow, like in the GAS window)
def tabs_look(win):
    win.settings_panel.open()
    t.pump(app, 0.3)
    return win.settings_panel.tabs.tabBar().grab().toImage()


for first, second in (("light", "dark"), ("dark", "light")):
    w1 = window()
    w1.appearance.set_mode(first)
    t.pump(app, 0.2)
    tabs_look(w1)
    w1.settings_panel.dismiss()                   # opened once ...
    w1.appearance.set_mode(second)                # ... the mode changes while it is closed
    t.pump(app, 0.3)
    closed = tabs_look(w1)
    w1.settings_panel.dismiss()
    w1.close()
    w2 = window()
    fresh = tabs_look(w2)
    check(f"opened once in {first}, switched to {second} while closed: the tabs look like in a fresh {second} window", closed == fresh)
    w2.settings_panel.dismiss()
    w2.appearance.set_mode(first)
    t.pump(app, 0.2)
    tabs_look(w2)                                 # open, and switch while it is open
    w2.appearance.set_mode(second)
    t.pump(app, 0.4)
    live = w2.settings_panel.tabs.tabBar().grab().toImage()
    check(f"switched to {second} while the Settings window is open: the tabs follow at once", live == fresh)
    w2.close()
t.finish()
