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
check("the compact window did not load the globe", "data_hm_vpn.globesoft" not in sys.modules and "data_hm_vpn.globepanel" not in sys.modules)
check("compact size", (w.width(), w.height()) == (460, max(700, w.minimumHeight())), (w.width(), w.height()))


def x_of(widget):
    return widget.mapTo(w, QPoint(0, 0)).x()


def shown():
    return {name: getattr(w, name).isVisible() for name in
            ("search", "icons_block", "chips", "chips_fav", "chips_rec", "listw", "status_block", "btn_block", "btn_update", "logw", "foot_line", "foot_block")}


s = shown()
check("compact: one tabbed strip, not the two rows", s["chips"] and not s["chips_fav"] and not s["chips_rec"] and all(v for k, v in s.items() if not k.startswith("chips_")))
check("the window-switch button is there and offers the full window", w.mode_btn.isVisible() and w.mode_btn.toolTip() == tr("main.window_to_full"))
tabs_before = w.chips.tab

w.select_code("fr")
w.search.setText("")
t.click(app, w, w.mode_btn)
t.pump(app)
s = shown()
check("a click on the button gives the full window", w.layout_mode == layouts.FULL and w.globe_panel is not None)
check("full: both rows, every other part visible", not s["chips"] and s["chips_fav"] and s["chips_rec"] and all(v for k, v in s.items() if k != "chips") and w.globe_panel.isVisible(), s)
check("full: the button now offers the compact window", w.mode_btn.toolTip() == tr("main.window_to_compact"))
check("full: wide window", w.width() >= 832, w.width())
check("full: the globe is on the right of the list", x_of(w.globe_panel) > x_of(w.listw) + w.listw.width() - 2)
check("full: the small buttons are above the globe, at the right",
      w.icons_block.mapTo(w, QPoint(0, 0)).y() < w.globe_panel.mapTo(w, QPoint(0, 0)).y() and x_of(w.icons_block) > x_of(w.globe_panel))
check("full: the footer runs under both columns", w.foot_block.mapTo(w, QPoint(0, 0)).y() > w.listw.mapTo(w, QPoint(0, 0)).y() + w.listw.height() - 2)
check("the selected country is still selected", w.current_code() == "fr")
check("the setting is saved", str(settings.value("layout")) == "full")
check("the full window has a bigger minimum width", w.minimumWidth() > 460 or w.minimumSizeHint().width() > 460)

# strips: both rows show the data
w.marks.favorites = ["gr", "pl"]
w.recent = ["us", "de", "jp"]
w.refresh_chips()
check("the Favorites row shows the favorites", [b.code for b in w.chips_fav.buttons] == ["gr", "pl"] and w.chips_fav.count.text() == "2/5")
check("the Recent row shows the recent countries", [b.code for b in w.chips_rec.buttons] == ["us", "de", "jp"])
check("each row has only its own heading", set(w.chips_fav.tabs) == {"favorites"} and set(w.chips_rec.tabs) == {"recent"}
      and w.chips_fav.tab == "favorites" and w.chips_rec.tab == "recent")
w.chips_rec.buttons[1].click()
check("a chip in the full window selects that country", w.current_code() == "de")

# many switches: nothing lost or broken
w.search.setText("ger")
t.pump(app)
for _ in range(6):
    layouts.switch(w)
    t.pump(app, 0.05)
check("six switches later: full again, everything where it should be", w.layout_mode == layouts.FULL and shown()["chips_fav"] and not shown()["chips"])
names = ("search", "listw", "logw", "btn_start", "btn_stop", "btn_enable", "btn_disable", "cli_line", "status", "splash_box", "updates_box",
         "btn_update", "single_note", "about", "updates", "connecting", "favfull", "clipanel")
check("every widget still belongs to the window", all(getattr(w, n).window() is w for n in names), [n for n in names if getattr(w, n).window() is not w])
check("the search text survived the switches", w.search.text() == "ger")
w.search.setText("")
layouts.switch(w)
t.pump(app)
check("back to compact: the old size", w.layout_mode == layouts.COMPACT and (w.width(), w.height()) == (460, max(700, w.minimumHeight())), (w.width(), w.height()))
check("back to compact: the one tabbed strip again", shown()["chips"] and not shown()["chips_fav"] and not shown()["chips_rec"] and w.chips.tab == tabs_before)
check("the globe panel is kept (and idle with nothing to show)", w.globe_panel is not None and not w.globe_panel.isVisible())
check("the tabbed strip still works in compact", w.chips.tabs["recent"].isEnabled())
check("compact is saved again", str(settings.value("layout")) == "compact")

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

# the globe follows the light / dark look of the app
w.appearance.set_mode("dark")
t.pump(app)
check("dark app: dark globe", v.cfg["light"] is False)
w.appearance.set_mode("light")
t.pump(app)
check("light app: light globe", v.cfg["light"] is True)

for name in ("layouts", "globepanel"):
    src = (t.REPO / "data_hm_vpn" / f"{name}.py").read_text()
    check(f"{name}.py needs neither QtTest nor QtSvg", "QtTest" not in src and "QtSvg" not in src)
t.finish()
