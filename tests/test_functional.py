"""Button logic: start, switch, enable, disable, stop, one-location-at-a-time, search filter."""
import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication

app = QApplication([])
t.reset_fake_state()
w = gui.Window()


def pick(code):
    w.select_code(code)
    return w.current_code() == code


def visible():
    return [w.listw.item(i).text() for i in range(w.listw.count()) if not w.listw.item(i).isHidden()]


check("list has the 57 countries and their 41 city servers, the cities hidden in closed countries", w.listw.count() == 57 + 41
      and sum(not w.listw.item(i).isHidden() for i in range(w.listw.count())) == 57)
check("starts disconnected", w.active == set() and w.enabled == set())

pick("pl"); t.click(app, w, w.btn_start)
check("Start Poland -> Poland active", w.active == {"pl"}, w.active)
pick("gr"); t.click(app, w, w.btn_start)
check("Start Greece (one-at-a-time) stops Poland", w.active == {"gr"}, w.active)
pick("gr"); t.click(app, w, w.btn_enable)
check("Enable Greece -> starts at boot", w.enabled == {"gr"}, w.enabled)
pick("hu"); t.click(app, w, w.btn_enable)
check("Enable Hungary (one-at-a-time) disables Greece", w.enabled == {"hu"}, w.enabled)
pick("hu"); t.click(app, w, w.btn_disable)
check("Disable Hungary -> nothing at boot", w.enabled == set(), w.enabled)

check("the 'only one location at a time' note and tick box are gone from the main window",
      not hasattr(w, "single_note") and not hasattr(w, "single"))
pick("us"); t.click(app, w, w.btn_stop)  # Greece is running, US is selected
check("Stop disconnects whatever is connected", w.active == set(), w.active)
check("Stop is greyed out when nothing is connected", not w.btn_stop.isEnabled())
t.set_active("de", "fr"); w.refresh_state(force=True)
w.listw.setCurrentItem(None)
check("Stop works with no location selected", w.btn_stop.isEnabled() and not w.btn_start.isEnabled())
t.click(app, w, w.btn_stop)
check("Stop disconnects every running location", w.active == set(), w.active)

w.search.setText("kor")
check("search 'kor' -> South Korea only", visible() == ["South Korea   (kr)"], visible())
w.search.setText("uk")
check("search 'uk' -> Ukraine and United Kingdom", len(visible()) == 2 and any("(uk)" in v for v in visible()), visible())
w.search.setText("")
check("clearing the search shows everything", len(visible()) == 57)

# external changes (made from a terminal) are picked up
t.reset_fake_state(); t.set_active("fr"); t.set_enabled("fr")
w.refresh_state(force=True)
check("status picks up changes made outside the app", w.active == {"fr"} and w.enabled == {"fr"})
check("list item is tagged", "connected, starts at boot" in next(
    w.listw.item(i).text() for i in range(w.listw.count()) if w.listw.item(i).data(gui.Qt.ItemDataRole.UserRole) == "fr"))

# at start the connected country is in view, not half hidden at the bottom of the list
for code in ("al", "pl", "us"):
    t.reset_fake_state(); t.set_active(code)
    w2 = gui.Window(); w2.show(); t.pump(app)
    row, view = w2.listw.visualItemRect(w2.listw.currentItem()), w2.listw.viewport().rect()
    check(f"{code}: connected country is fully visible at start",
          row.top() >= view.top() and row.bottom() <= view.bottom(), (row, view))
    w2.close()

# ... and that holds for any height of the list (the log and the list share the window height; 2.4 made the list taller)
bad = []
for height in (580, 640, 700):
    for code in ("pl", "us", "vn"):
        t.reset_fake_state(); t.set_active(code)
        w2 = gui.Window(); w2.resize(500, height); w2.show(); t.pump(app)
        row, view = w2.listw.visualItemRect(w2.listw.currentItem()), w2.listw.viewport().rect()
        if not (row.top() >= view.top() and row.bottom() <= view.bottom()):
            bad.append((height, code, row, view))
        w2.close()
check("the connected country is fully visible at start in windows of other heights too", not bad, bad[:3])
t.finish()
