"""Compact and full window (layouts.py), the window-switch button, the globe panel and its Test mode."""
import sys
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtCore import QPoint  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import globedata, layouts  # noqa: E402
from data_hm_vpn.i18n import t as tr  # noqa: E402

app = QApplication([])
layouts.keep_on_screen = lambda w: None      # the offscreen "screen" is only 800x600: do not squeeze the window into it
t.reset_fake_state()
gui.config.USER_DIR.mkdir(parents=True, exist_ok=True)

check("the globe is not loaded by a compact window yet", "data_hm_vpn.globesoft" not in sys.modules)
w = gui.Window()
w.show()
t.pump(app)
settings = w.appearance.settings
check("starts compact", w.layout_mode == layouts.COMPACT and w.globe_panel is None)
check("the compact window did not load the globe", "data_hm_vpn.globesoft" not in sys.modules and "data_hm_vpn.globepanel" not in sys.modules
      and "data_hm_vpn.globeegg" not in sys.modules)
check("compact size", (w.width(), w.height()) == (500, max(700, w.minimumHeight())), (w.width(), w.height()))


def pos_of(widget):
    return widget.mapTo(w, QPoint(0, 0))


def x_of(widget):
    return pos_of(widget).x()


def globe_rect():
    from PyQt6.QtCore import QRect
    return QRect(pos_of(w.globe_panel), w.globe_panel.size())


def shown():
    return {name: getattr(w, name).isVisible() for name in
            ("search", "icons_block", "chips", "listw", "status_block", "btn_block", "btn_update", "logw", "foot_line", "foot_block")}


s = shown()
check("compact: every part is visible", all(s.values()), s)
check("compact: the four small buttons are About, Settings, Appearance and Window size, in this order, and there is no language button",
      not hasattr(w, "lang_btn") and w.info_btn.isVisible() and w.settings_btn.isVisible() and w.theme_btn.isVisible() and w.mode_btn.isVisible()
      and x_of(w.info_btn) < x_of(w.settings_btn) < x_of(w.theme_btn) < x_of(w.mode_btn))
check("compact: the 'Show splash', 'Check for updates' and 'only one location' options are not on the window any more",
      not any(hasattr(w, n) for n in ("splash_box", "updates_box", "single_note")))
check("compact: the log got the freed space", w.logw.height() == gui.LOG_HEIGHT and 100 < w.logw.height() < 150, w.logw.height())
check("the window-switch button is there and offers the full window", w.mode_btn.isVisible() and w.mode_btn.toolTip() == tr("main.window_to_full"))
tabs_before = w.chips.tab
compact_list_width, compact_list_height = w.listw.width(), w.listw.height()

w.select_code("fr")
w.search.setText("")
t.click(app, w, w.mode_btn)
t.pump(app)
s = shown()
check("a click on the button gives the full window", w.layout_mode == layouts.FULL and w.globe_panel is not None)
check("full: the same tabbed strip and every other part visible, and the globe and the splash picture",
      all(s.values()) and w.globe_panel.isVisible() and w.splash_pic.isVisible(), s)
check("full: the button now offers the compact window", w.mode_btn.toolTip() == tr("main.window_to_compact"))
check("full: 1000 x 700", (w.width(), w.height()) == (1000, max(700, w.minimumHeight())), (w.width(), w.height()))
check("full: the left half is the compact window (same list width and height)",
      abs(w.listw.width() - compact_list_width) <= 1 and abs(w.listw.height() - compact_list_height) <= 1, (w.listw.width(), compact_list_width))
check("full: the globe is on the right of the list", x_of(w.globe_panel) > x_of(w.listw) + w.listw.width() - 2)
check("full: the globe is a square", w.globe_panel.width() == w.globe_panel.height() and w.globe_panel.width() > 440, (w.globe_panel.width(), w.globe_panel.height()))
check("full: the globe's top is level with the search bar and the small buttons",
      pos_of(w.globe_panel).y() == pos_of(w.search).y() == pos_of(w.icons_block).y(), (pos_of(w.globe_panel).y(), pos_of(w.search).y()))
check("full: the footer runs under both columns", pos_of(w.foot_block).y() > pos_of(w.listw).y() + w.listw.height() - 2)
globe_bottom = pos_of(w.globe_panel).y() + w.globe_panel.height()
check("full: the splash picture is under the globe, with a gap", w.splash_pic.target_rect() is not None
      and pos_of(w.splash_pic).y() + w.splash_pic.target_rect()[1] >= globe_bottom + 10, (w.splash_pic.target_rect(), globe_bottom))
sx, sy, sw, sh = w.splash_pic.target_rect()
check("full: the picture's bottom is the log's bottom", round(pos_of(w.splash_pic).y() + sy + sh) == pos_of(w.logw).y() + w.logw.height(),
      (pos_of(w.splash_pic).y() + sy + sh, pos_of(w.logw).y() + w.logw.height()))
check("full: the picture's horizontal centre is the globe's centre",
      abs((pos_of(w.splash_pic).x() + sx + sw / 2) - (x_of(w.globe_panel) + w.globe_panel.width() / 2)) <= 1)
check("full: the picture fits inside its space and keeps its shape", sw <= w.splash_pic.width() and sh <= w.splash_pic.height()
      and abs(sw / sh - 1274 / 686) < 0.01, (sw, sh))
check("the selected country is still selected", w.current_code() == "fr")
check("the setting is saved", str(settings.value("layout")) == "full")
check("the full window has a bigger minimum width", w.minimumWidth() >= 920, w.minimumWidth())

# the Favorites / Recent strip is the compact one
w.marks.favorites = ["gr", "pl"]
w.recent = ["us", "de", "jp"]
w.refresh_chips()
check("the strip shows the favorites", w.chips.tab == "favorites" and [b.code for b in w.chips.buttons] == ["gr", "pl"] and w.chips.count.text() == "2/5")
w.chips.tabs["recent"].click()
check("and the recent countries on its second tab", [b.code for b in w.chips.buttons] == ["us", "de", "jp"])
w.chips.buttons[1].click()
check("a chip in the full window selects that country", w.current_code() == "de")
w.chips.tabs["favorites"].click()

# the Settings panel and the Globe settings window
sp = w.settings_panel
sp.open(); t.pump(app)
check("Settings in full mode: the Globe settings button is enabled and there is no hint", sp.btn_globe.isEnabled() and not sp.globe_hint.isVisible())
check("the Settings panel fits the window", w.rect().contains(sp.card.geometry()))
sp.btn_globe.click(); t.pump(app)
gs = w.globe_settings
check("the Globe settings button closes Settings and opens the Globe settings window", not sp.isVisible() and gs is not None and gs.isVisible())
check("the Globe settings window does not cover the globe", not gs.geometry().intersects(globe_rect()), (gs.geometry(), globe_rect()))
check("the Globe settings window holds the Test mode tab", gs.tabs.tabText(0) == "Test mode" and w.globe_panel.test_page.window() is w
      and gs.tabs.widget(0) is w.globe_panel.test_page)
gs.move_to(QPoint(5000, 5000))
check("it can be moved, but never out of the window", gs.isVisible() and w.rect().contains(gs.geometry()), gs.geometry())
gs.move_to(QPoint(-50, -50))
check("... in any direction", gs.pos() == QPoint(0, 0))
start = gs.pos()
gs.bar.mousePressEvent(__import__("PyQt6.QtGui", fromlist=["QMouseEvent"]).QMouseEvent(
    __import__("PyQt6.QtCore", fromlist=["QEvent"]).QEvent.Type.MouseButtonPress, gs.bar.rect().center().toPointF(),
    gs.bar.mapToGlobal(gs.bar.rect().center()).toPointF(), gui.Qt.MouseButton.LeftButton, gui.Qt.MouseButton.LeftButton, gui.Qt.KeyboardModifier.NoModifier))
gs.bar.mouseMoveEvent(__import__("PyQt6.QtGui", fromlist=["QMouseEvent"]).QMouseEvent(
    __import__("PyQt6.QtCore", fromlist=["QEvent"]).QEvent.Type.MouseMove, (gs.bar.rect().center() + QPoint(40, 30)).toPointF(),
    gs.bar.mapToGlobal(gs.bar.rect().center() + QPoint(40, 30)).toPointF(), gui.Qt.MouseButton.NoButton, gui.Qt.MouseButton.LeftButton, gui.Qt.KeyboardModifier.NoModifier))
check("dragging the title bar moves the window", gs.pos() == start + QPoint(40, 30), gs.pos())
gs.bar.grab_at = None
gs.bar.close_btn.click()
check("the close button closes it", not gs.isVisible())
w.open_globe_settings(); t.pump(app)
check("it opens again where it was left (inside the window)", gs.isVisible() and w.rect().contains(gs.geometry()))

# the settings tabs of the prototype
gp, pg = w.globe_panel, gs.pages
check("the tabs are Test mode, Look, Zoom and motion, Colors and Arc and timing, all titles visible without scroll arrows",
      [gs.tabs.tabText(i) for i in range(gs.tabs.count())] == ["Test mode", "Look", "Zoom and motion", "Colors", "Arc and timing"]
      and gs.tabs.tabBar().sizeHint().width() <= gs.tabs.width() and not gs.tabs.usesScrollButtons())
check("the window fits in the left half of the full window", gs.width() <= pos_of(w.right_pane).x(), (gs.width(), pos_of(w.right_pane).x()))
kind, slider, scale, label = pg.reg["dot_size"]
check("the sliders show the saved values", slider.value() == 100 and label.text() == "1")
slider.setValue(200)
check("a slider changes the globe at once and its value label", gp.view.cfg["dot_size"] == 2.0 and label.text() == "2")
gp.flush_options()
check("... and is saved", float(settings.value("globe/dot_size")) == 2.0)
pg.reg["borders"][1].setChecked(False)
check("a check box changes the globe", gp.view.cfg["borders"] is False)
gp.flush_options()
check("... and is saved (only what differs from the default)", settings.value("globe/borders") is not None and settings.value("globe/coast") is None)
pg.reset_keys(["dot_size", "borders"])
check("Reset to defaults brings back the values, the controls and the saved file",
      gp.view.cfg["dot_size"] == 1.0 and gp.view.cfg["borders"] is True and slider.value() == 100 and pg.reg["borders"][1].isChecked()
      and settings.value("globe/dot_size") is None and settings.value("globe/borders") is None)
pg.reg["c_land"][1].pick("#ff0000")
check("a palette color changes the globe", gp.view.cfg["c_land"] == "#ff0000" and gp.view.col("land") == "#ff0000")
gp.flush_options()
check("... and is saved", settings.value("globe/c_land") == "#ff0000")
pg.arc_a.pick("#112233")
check("a custom arc color switches the arc to Custom", gp.view.cfg["arc_preset"] == "Custom" and gp.view.cfg["arc_custom_a"] == "#112233"
      and pg.arc_box.currentData() == "Custom")
pg.reset_keys(["c_land", "arc_preset", "arc_custom_a", "arc_custom_b"])
check("Reset on the Colors and Arc tabs", gp.view.cfg["c_land"] is None and gp.view.cfg["arc_preset"] == "Splash neon" and pg.arc_box.currentData() == "Splash neon")
pg.reg["light"][1].setChecked(not pg.reg["light"][1].isChecked())
gp.flush_options()
check("the light globe is the user's choice and is saved", settings.value("globe/light") is not None and gp.view.cfg["light"] is True)
pg.reset_keys(["light"])
check("Reset puts the dark globe back (and removes the saved choice)", gp.view.cfg["light"] is False and settings.value("globe/light") is None
      and not pg.reg["light"][1].isChecked())
check("the dot detail choices show their dots", [pg.reg["detail_max"][1].itemText(i).split(" - ")[0] for i in range(3)] == ["High", "Medium", "Low"]
      and "dots" in pg.reg["detail_max"][1].itemText(0))
gp.set_option("spin", 99)
check("an out-of-range value is cut to the limit", gp.view.cfg["spin"] == 30.0)
gp.reset_options(["spin"])

check("the window is called Globe Advanced Settings, with a picture header and neon-blue tabs",
      gs.bar.accessibleName() == "Globe Advanced Settings" and gs.bar.height() == 150 and "35d8f0" in gs.tabs.styleSheet())
check("the window fits in the main window", w.rect().contains(gs.geometry()), (gs.geometry(), w.rect()))
check("the Settings button is called Globe Advanced Settings", sp.btn_globe.text() == "Globe Advanced Settings")

# the globe engine and the start country, in the Settings panel
sp.open(); t.pump(app)
check("Globe Engine Type: Auto, 2D Software, 3D Hardware, 2D Software by default (the safe choice)",
      [sp.engine_box.itemText(i) for i in range(3)] == ["Auto", "2D Software", "3D Hardware"] and sp.engine_box.currentData() == "2d"
      and sp.engine_label.text() == "Globe Engine Type")
sp.engine_box.activated.emit(2)
check("choosing 3D Hardware saves it", str(settings.value("globe/engine")) == "3d" and gui.globecfg.load(settings)["engine"] == "3d")
sp.engine_box.activated.emit(1)
check("choosing 2D Software again removes the saved value", settings.value("globe/engine") is None)
settings.setValue("globe/engine", "nonsense")
check("a damaged engine value means 2D Software", gui.globecfg.load(settings)["engine"] == "2d")
settings.remove("globe/engine")
check("Select your country for globe start point: every country with map data, with a flag, by name",
      sp.home_box.count() == len(gui.globedata.codes()) and not sp.home_box.itemIcon(0).isNull()
      and [sp.home_box.itemText(i) for i in range(sp.home_box.count())] == sorted(sp.home_box.itemText(i) for i in range(sp.home_box.count()))
      and sp.home_label.text() == "Select your country for globe start point")
check("it shows the country of the locale when nothing is saved", sp.home_box.currentData() == gp.real_home() == w.globe_home())
idx = sp.home_box.findData("jp")
sp.home_box.activated.emit(idx)
check("choosing a country saves it and moves the globe's start point", str(settings.value("globe/home")) == "jp" and gp.real_home() == "jp"
      and gp.view.home == "jp", (settings.value("globe/home"), gp.view.home))
sp.refresh()
check("... and the list shows it the next time", sp.home_box.currentData() == "jp")
sp.dismiss()
settings.remove("globe/home")
gp.option_saved("home", "")
check("without a saved choice the locale decides again", gp.real_home() == w.globe_home())

# many switches: nothing lost or broken
w.search.setText("ger")
t.pump(app)
for _ in range(6):
    layouts.switch(w)
    t.pump(app, 0.05)
check("six switches later: full again, everything where it should be", w.layout_mode == layouts.FULL and shown()["chips"] and w.globe_panel.isVisible())
check("the Globe settings window closed when the window went compact", not gs.isVisible())
names = ("search", "listw", "logw", "btn_start", "btn_stop", "btn_enable", "btn_disable", "cli_line", "status",
         "btn_update", "about", "updates", "settings_panel", "connecting", "favfull", "clipanel")
check("every widget still belongs to the window", all(getattr(w, n).window() is w for n in names), [n for n in names if getattr(w, n).window() is not w])
check("the search text survived the switches", w.search.text() == "ger")
w.search.setText("")
layouts.switch(w)
t.pump(app)
check("back to compact: the old size", w.layout_mode == layouts.COMPACT and (w.width(), w.height()) == (500, max(700, w.minimumHeight())), (w.width(), w.height()))
check("back to compact: the strip is still there and on its old tab", shown()["chips"] and w.chips.tab == tabs_before)
check("the globe panel is kept (and idle with nothing to show)", w.globe_panel is not None and not w.globe_panel.isVisible() and not w.splash_pic.isVisible())
check("the tabbed strip still works in compact", w.chips.tabs["recent"].isEnabled())
check("compact is saved again", str(settings.value("layout")) == "compact")
sp.open(); t.pump(app)
sp.tabs.setCurrentIndex(1); t.pump(app)       # the Globe tab
check("Settings in compact mode: the Globe settings button is greyed out and a hint says why",
      not sp.btn_globe.isEnabled() and sp.globe_hint.isVisible() and sp.globe_hint.text() == tr("settings.globe_hint"))
sp.btn_globe.click(); t.pump(app)
check("pressing the greyed-out button does nothing", sp.isVisible() and not gs.isVisible())
sp.dismiss()
w.open_globe_settings()
check("and the window cannot be opened in compact mode either", not gs.isVisible())

# the "Window Layout at startup" option
sp.open(); t.pump(app)
check("the option is in the Settings panel with its three choices, 'Save on exit' being the default",
      [sp.layout_box.itemText(i) for i in range(3)] == ["Full", "Compact", "Save on exit"] and sp.layout_box.currentData() == "last"
      and sp.layout_label.text() == "Window Layout at startup")
sp.layout_picked(0)
check("choosing Full saves it", layouts.start_choice(settings) == "full" and str(settings.value("layout_start")) == "full")
w.search.clear(); layouts.switch(w, layouts.COMPACT) if w.layout_mode == layouts.FULL else None
w5 = gui.Window()
check("Full: a new window starts full, even if it was left compact", w5.layout_mode == layouts.FULL and w5.globe_panel is not None)
w5.deleteLater()
sp.layout_picked(1)
layouts.switch(w, layouts.FULL)
w5 = gui.Window()
check("Compact: a new window starts compact, even if it was left full", w5.layout_mode == layouts.COMPACT and w5.globe_panel is None)
w5.deleteLater()
sp.layout_picked(2)
w5 = gui.Window()
check("Save on exit: a new window starts as it was left (full)", w5.layout_mode == layouts.FULL)
w5.deleteLater()
layouts.switch(w, layouts.COMPACT)
w5 = gui.Window()
check("... and compact when it was left compact", w5.layout_mode == layouts.COMPACT)
w5.deleteLater()
settings.setValue("layout_start", "nonsense")
check("a damaged value means Save on exit", layouts.start_choice(settings) == "last")
settings.remove("layout_start")
sp.dismiss()

# a new window starts in the mode that was saved
layouts.switch(w)
w2 = gui.Window()
check("a new window starts full when full was saved", w2.layout_mode == layouts.FULL and w2.globe_panel is not None)
w2.deleteLater()
layouts.switch(w)

# the map file is missing: no full window, a line in the log, no crash
real = globedata.FILE
globedata.FILE = Path("/nonexistent/globe.bin")
globedata.reset()
w.log_before = w.logw.toPlainText()
check("without the map data the switch stays compact", layouts.switch(w) == layouts.COMPACT and "globe map data" in w.logw.toPlainText())
globedata.FILE = real
globedata.reset()

# ---------------------------------------------------------------- the globe panel
from data_hm_vpn.globepanel import home_from_locale  # noqa: E402  (imported here: the compact window must not need it)

check("home from the computer's language", [home_from_locale(x, ["gr", "uk", "us", "br", "de"]) for x in
      ("el_GR.UTF-8", "en_GB", "en_US.UTF-8", "pt_BR@euro", "C", "", None, "ru_RU", "en-US")] == ["gr", "uk", "us", "br", "de", "de", "de", "de", "us"])
layouts.switch(w)
t.pump(app)
p = w.globe_panel
v = p.view
check("Test mode is off at first, its controls are greyed out",
      not p.test_mode and not any(x.isEnabled() for x in (p.home_box, p.exit_box, p.connect_btn, p.disconnect_btn, p.auto)))
check("real home is the country of the computer's language", v.home == p.real_home() and p.home_box.currentData() == v.home)
check("the real home also works for a saved choice", (setattr(p, "cfg", dict(p.cfg, home="jp")) or p.real_home()) == "jp")
p.cfg["home"] = ""
w.select_code("pl")
check("real exit = the country selected in the list", v.exit == "pl" and p.exit_box.currentData() == "pl")
v.picked.emit("jp")
check("a click on the globe selects the country in the list (Test mode off)", w.current_code() == "jp" and v.exit == "jp")

# the real connection drives the arc
w.select_code("gr")
t.click(app, w, w.btn_start)
t.pump(app)
check("a real start is connected on the globe too", w.active == {"gr"} and v.exit == "gr" and v.state in ("connecting", "connected"), (w.active, v.state))
for _ in range(100):
    v.advance(0.05)
check("... and ends connected, not waiting", v.state == "connected" and not v.hold)
t.click(app, w, w.btn_stop)
t.pump(app)
for _ in range(60):
    v.advance(0.05)
check("a real stop takes the arc away", w.active == set() and v.state == "idle")

# the panel's own rules, one by one
p.real_start("fr")
for _ in range(100):
    v.advance(0.05)
check("while the command runs the arc waits at its end", v.state == "connecting" and v.hold and v.progress == 1.0, (v.state, v.hold, v.progress))
p.real_start_done(True)
for _ in range(10):
    v.advance(0.05)
check("when it worked, the globe is connected", v.state == "connected" and not v.hold)
p.real_stop()
for _ in range(60):
    v.advance(0.05)
p.real_start("de")
p.real_start_done(False)
for _ in range(100):
    v.advance(0.05)
check("when it failed, the arc goes away again", v.state == "idle" and not v.hold)
p.real_state({"us"})
for _ in range(100):
    v.advance(0.05)
check("a connection made outside the app shows too", v.state == "connected" and v.exit == "us")
p.real_state(set())
for _ in range(60):
    v.advance(0.05)
check("... and disappears when it ends", v.state == "idle")
p.real_state({"fr"}, animate=False)
check("opening the window while connected shows it connected at once", v.state == "connected" and v.exit == "fr" and v.progress == 1.0)
p.real_state(set())
for _ in range(60):
    v.advance(0.05)

# ---------------------------------------------------------------- Test mode
p.test_box.setChecked(True)
check("Test mode on: the controls work", all(x.isEnabled() for x in (p.home_box, p.exit_box, p.connect_btn, p.disconnect_btn, p.auto)))
check("Test mode is remembered", str(settings.value("globe/test_mode")).lower() == "true")
p.home_box.setCurrentIndex(p.home_box.findData("jp"))
p.exit_box.setCurrentIndex(p.exit_box.findData("br"))
check("home and exit follow the boxes", v.home == "jp" and v.exit == "br")
v.picked.emit("au")
check("a click on the globe picks the exit", p.exit_box.currentData() == "au" and v.exit == "au")
p.connect_btn.click()
for _ in range(80):
    v.advance(0.05)
check("Connect runs the arc", v.state == "connected" and v.exit == "au")
p.real_state({"fr"})
w.select_code("gr")
check("the real connection and selection are ignored in Test mode", v.exit == "au" and v.state == "connected" and v.home == "jp")
p.disconnect_btn.click()
for _ in range(60):
    v.advance(0.05)
check("Disconnect takes it away", v.state == "idle")
p.auto.setChecked(True)
check("Auto demo starts an arc and a timer", p.auto_timer.isActive() and v.state in ("connecting", "connected") and v.exit != v.home and p.auto.text() == "Auto demo: on")
p.auto.setChecked(False)
check("Auto demo stops", not p.auto_timer.isActive())
p.test_box.setChecked(False)
for _ in range(80):
    v.advance(0.05)
check("Test mode off: the real values are back", v.home == p.real_home() and v.exit == "fr" and v.state == "connected", (v.home, v.exit, v.state))
check("Test mode off is remembered, controls greyed out again", settings.value("globe/test_mode") is None and not p.home_box.isEnabled())
p.real_state(set())

# the globe is dark in every look of the app; the light globe is the user's choice
w.appearance.set_mode("dark")
t.pump(app)
check("dark app: dark globe", v.cfg["light"] is False)
w.appearance.set_mode("light")
t.pump(app)
check("light app: the globe is still dark", v.cfg["light"] is False)
w.appearance.set_mode("system")
t.pump(app)
check("a new globe panel is dark too", gui.globecfg.load(settings)["light"] is False)

for name in ("layouts", "globepanel"):
    src = (t.REPO / "data_hm_vpn" / f"{name}.py").read_text()
    check(f"{name}.py needs neither QtTest nor QtSvg", "QtTest" not in src and "QtSvg" not in src)
t.finish()
