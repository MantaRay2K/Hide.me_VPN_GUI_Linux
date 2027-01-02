"""2.5: the coordinates line of the IP block (click copies the two numbers), the buttons moving down (the update button left the
main window), the VPN tab with the update button, and the temporary Test button for the "not through hide.me" warning.
The address services are files, never the network."""
import os

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, coordline, ipinfo, layouts, warntest  # noqa: E402
from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QPalette  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

os.environ["HIDEME_WARN_TEST"] = "1"            # the Test button is hidden by default since the visual test: ask for it
app = QApplication([])
tr = gui.i18n.t
V4, V6, PLACE = t.ROOT / "c_v4.txt", t.ROOT / "c_v6.txt", t.ROOT / "c_place.json"
V4.write_text("149.102.244.1\n")
V6.write_text("2a02:6ea0:ce17:0:55e::1")
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = V4.as_uri(), V6.as_uri(), PLACE.as_uri()
seen = []
_event, _warn = gui.logfile.event, gui.logfile.warn
gui.logfile.event = lambda *a, **k: (seen.append(("event", str(a[1]))), _event(*a, **k))[1]
gui.logfile.warn = lambda *a, **k: (seen.append(("warn", str(a[1]))), _warn(*a, **k))[1]


def answer(lat='52.2333', lon='21.0167', connected="true"):
    extra = ('"lat":%s,' % lat if lat is not None else "") + ('"long":%s,' % lon if lon is not None else "")
    PLACE.write_text('{"locality":"Warsaw, Poland","country_code":"PL",%s"ip":"149.102.244.1","isp":"Example","connected":%s}' % (extra, connected))


# --- the pure part ---------------------------------------------------------------------------------------------------
check("coordline: the numbers get four decimals, comma and space, nothing else", coordline.clipboard_text(dict(lat=52.2333, lon=21.0167)) == "52.2333, 21.0167")
check("coordline: south and west keep their minus", coordline.clipboard_text(dict(lat=-34.6037, lon=-58.3816)) == "-34.6037, -58.3816")
check("coordline: no \"-0.0000\"", coordline.clipboard_text(dict(lat=-0.00001, lon=0.0)) == "0.0000, 0.0000", coordline.clipboard_text(dict(lat=-0.00001, lon=0.0)))
check("coordline: a missing number, a place without numbers and numbers off the globe give nothing",
      not coordline.pair(dict(lat=None, lon=3.0)) and not coordline.pair(None) and not coordline.pair(dict(lat=91.0, lon=0.0))
      and not coordline.pair(dict(lat=0.0, lon=181.0)) and not coordline.pair(dict(lat=float("nan"), lon=0.0)))
check("coordline: the poles and the date line are fine", coordline.pair(dict(lat=90.0, lon=-180.0)) == (90.0, -180.0))

# --- the line in the block -------------------------------------------------------------------------------------------
answer()
w = gui.Window()
w.show()
t.pump(app, 0.05)
p = w.ip_panel
w.timer.stop()


def look(active, wait=0.3):
    p.changed(active)
    p.timer.stop()
    p.lookup()
    t.pump(app, wait)


look(set())
check("not connected: \"Real coordinates\" with the two numbers", p.coord_name.text() == "Real coordinates" and p.coord_value.text() == "Lat 52.2333  \u00b7  Long 21.0167",
      (p.coord_name.text(), p.coord_value.text()))
check("it is a line of the block, in the compact window", w.layout_mode == layouts.COMPACT and p.coord_value.isVisible() and p.isAncestorOf(p.coord_value))
check("the names of the four lines are in one column", len({p.names[r].minimumWidth() for r in ipinfo.ROWS} | {p.coord_name.minimumWidth()}) == 1)
check("its tooltip says how to copy", "OpenStreetMap" in p.coord_value.toolTip(), p.coord_value.toolTip())
QApplication.clipboard().setText("before")
p.coord_value.clicked.emit()
check("a click copies the two numbers and nothing else", QApplication.clipboard().text() == "52.2333, 21.0167", QApplication.clipboard().text())
p.btn_eye.click()
t.pump(app, 0.05)
check("the eye hides them", p.coord_value.text() == coordline.MASK and "Lat" not in p.coord_value.text() and not p.coord_value.toolTip(), p.coord_value.text())
QApplication.clipboard().setText("before")
p.coord_value.clicked.emit()
check("hidden: a click copies nothing", QApplication.clipboard().text() == "before")
p.btn_eye.click()
t.pump(app, 0.05)
look({"pl"})
check("connected: \"VPN coordinates\"", p.coord_name.text() == "VPN coordinates", p.coord_name.text())
answer(lat=None, lon=None)
look(set())
check("an answer without numbers: \"not available\", no copying", p.coord_value.text() == tr("ip.none") and p.coord_value.cursor().shape() != Qt.CursorShape.PointingHandCursor, p.coord_value.text())
QApplication.clipboard().setText("before")
p.coord_value.clicked.emit()
check("... and a click copies nothing", QApplication.clipboard().text() == "before")
PLACE.write_text("not json")
look(set())
check("no answer at all: \"not available\"", p.coord_value.text() == tr("ip.none"), p.coord_value.text())
answer()
look(set())

# --- the buttons moved down ------------------------------------------------------------------------------------------
check("the main window has no update button any more (it is in Settings > VPN)", not hasattr(w, "btn_update") and w.settings_panel.btn_update.window() is w)
check("the buttons sit right above the log", 0 <= w.logw.geometry().top() - w.btn_block.geometry().bottom() <= 12, (w.btn_block.geometry(), w.logw.geometry()))
check("the IP block (with the coordinates) is above the buttons", p.geometry().bottom() < w.btn_block.geometry().top() + 1)
layouts.switch(w, layouts.FULL)
w.resize(*layouts.SIZES[layouts.FULL])
t.pump(app, 0.2)
check("full window: the same line, and the buttons are above the log", p.coord_value.isVisible() and 0 <= w.logw.geometry().top() - w.btn_block.geometry().bottom() <= 12)
layouts.switch(w, layouts.COMPACT)
t.pump(app, 0.1)
w.settings_panel.ip_switch.setChecked(False)
t.pump(app, 0.05)
check("the IP address option off: the coordinates line goes with the block", not p.coord_value.isVisible() and not p.isVisible())
w.settings_panel.ip_switch.setChecked(True)
t.pump(app, 0.3)

# --- Settings > VPN ---------------------------------------------------------------------------------------------------
sp = w.settings_panel
calls = []
sp.actions["update_list"] = lambda: calls.append(1)
sp.open()
sp.tabs.setCurrentIndex(1)
t.pump(app, 0.1)
check("the VPN tab says what comes at v3.0", sp.vpn_soon.text() == "Complete VPN Options coming at v3.0" and sp.vpn_soon.isVisible(), sp.vpn_soon.text())
check("the update button has its old text", sp.btn_update.text() == tr("main.update_list") == "Update list from Hide.me")
sp.btn_update.click()
check("a click on it asks the window to update the list", calls == [1])
sp.dismiss()
w.do_update_list()
check("updating: the button is greyed out and the line says so", not sp.btn_update.isEnabled() and sp.list_note.text() == tr("settings.list_busy"), sp.list_note.text())
w.on_list_fetched([], "no network")
check("a failed update: the button is back, the line says it failed", sp.btn_update.isEnabled() and sp.list_note.text() == tr("settings.list_failed"), sp.list_note.text())
codes = [c for c in gui.countries.CODES][:20] if hasattr(gui, "countries") and hasattr(gui.countries, "CODES") else [f"x{i}" for i in range(20)]
w.on_list_fetched(codes, None)
check("a good update: the line says how many locations", sp.list_note.text() == tr("settings.list_done", n=len(codes)) and str(len(codes)) in sp.list_note.text(), sp.list_note.text())
w.set_busy(True)
check("while the window is busy the update button is greyed out", not sp.btn_update.isEnabled())
w.set_busy(False)
check("... and back when it is done", sp.btn_update.isEnabled())

# --- the Test button -------------------------------------------------------------------------------------------------------
check("the test button is there when asked for (HIDEME_WARN_TEST=1)", warntest.enabled() and p.btn_test is not None)


def amber():
    return p.values["place"].palette().color(QPalette.ColorRole.Text).name() == ipinfo.WARN_COLOR.name()


look(set())
seen.clear()
check("before the test: not connected, no warning", not p.warn and not amber() and p.names["place"].text() == "Real location")
p.btn_test.click()
t.pump(app, 0.05)
check("the test shows the warning: amber, \"not through Hide.me\", as a VPN location",
      p.warn and amber() and "not through Hide.me" in p.values["place"].text() and p.names["place"].text() == "VPN location", (p.values["place"].text(), p.warn))
check("... with the coordinates of that place", p.coord_name.text() == "VPN coordinates" and "52.2333" in p.coord_value.text(), p.coord_value.text())
check("... the tooltip explains the warning", tr("ip.warn_tip").splitlines()[0] in p.values["place"].toolTip())
check("the log file says that it was a test, and writes no real warning",
      any(k == "event" and "TEST" in m for k, m in seen) and not any(k == "warn" for k, m in seen), seen)
p.btn_test.click()
t.pump(app, 0.4)
check("pressing it again goes back to the real data", not p.warn and not amber() and p.names["place"].text() == "Real location" and not p.simulated, p.values["place"].text())
p.btn_test.click()
t.pump(app, 0.05)
p.btn_refresh.click()
t.pump(app, 0.4)
check("the refresh button also ends the test", not p.warn and not amber() and not p.simulated and p.names["place"].text() == "Real location", p.values["place"].text())
p.btn_test.click()
t.pump(app, 0.05)
look({"pl"})
check("a connect during the test brings real data too", not p.simulated and p.names["place"].text() == "VPN location" and not p.warn, p.values["place"].text())
look(set())

# no place known yet: the test makes one up
p.place, p.state["place"] = None, "none"
p.simulate_warning()
check("with no known place the test makes one up", p.warn and p.place["place"] == "Test place" and "44.8125" in p.coord_value.text(), p.coord_value.text())
p.simulate_warning()
t.pump(app, 0.3)

# --- hiding it -------------------------------------------------------------------------------------------------------------------
os.environ.pop("HIDEME_WARN_TEST")
check("after the visual test the button is hidden by default (warntest.SHOW_BUTTON is False)", warntest.SHOW_BUTTON is False and not warntest.enabled())
w3 = gui.Window()
check("... so a new window has no test button", w3.ip_panel.btn_test is None)
warntest.SHOW_BUTTON = True
w4 = gui.Window()
check("with SHOW_BUTTON = True it is back", warntest.enabled() and w4.ip_panel.btn_test is not None)
os.environ["HIDEME_WARN_TEST"] = "0"
w2 = gui.Window()
check("HIDEME_WARN_TEST=0 hides it even then", not warntest.enabled() and w2.ip_panel.btn_test is None)
warntest.SHOW_BUTTON = False
os.environ["HIDEME_WARN_TEST"] = "1"
w5 = gui.Window()
check("HIDEME_WARN_TEST=1 brings it back without editing a file", warntest.enabled() and w5.ip_panel.btn_test is not None)

t.finish()
