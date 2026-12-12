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


check("list shows all 57 countries", w.listw.count() == 57)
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

w.single.setChecked(False)
pick("us"); t.click(app, w, w.btn_start)
check("one-at-a-time off: Greece and US both active", w.active == {"gr", "us"}, w.active)
pick("us"); t.click(app, w, w.btn_stop)
check("Stop US leaves Greece running", w.active == {"gr"}, w.active)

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
t.finish()
