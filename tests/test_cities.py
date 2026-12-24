"""City / state servers: the table, the + / - box, the rows, search, connected state, favorites and the globe."""
import re

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import countries, layouts, locations  # noqa: E402
from data_hm_vpn.flags import flag_pixmap  # noqa: E402

app = QApplication([])
layouts.keep_on_screen = lambda w: None
t.reset_fake_state()
gui.config.USER_DIR.mkdir(parents=True, exist_ok=True)


def press(widget, key):
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(widget, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier))


# ---- the table ---------------------------------------------------------------------------------
check("41 city servers in 11 countries", sum(len(c) for c in countries.CITIES.values()) == 41 and len(countries.CITIES) == 11)
check("the countries are all real hide.me countries", all(c in countries.COUNTRIES for c in countries.CITIES))
check("a city name never clashes with a country code, and every one is a valid server name",
      not set(countries.CITY_NAMES) & set(countries.COUNTRIES) and all(locations.CODE_RE.match(c) for c in countries.CITY_NAMES))
check("the US has 16 city servers, Canada 4, Finland 2", [len(countries.cities_of(c)) for c in ("us", "ca", "fi")] == [16, 4, 2])
check("parent_of: a city gives its country, a country itself, Great Britain is uk",
      countries.parent_of("miami") == "us" and countries.parent_of("de") == "de" and countries.parent_of("london") == "uk"
      and countries.parent_of("washington-dc") == "us")
check("cities come in the order of their names", [countries.name_of(c) for c in countries.cities_of("de")] == ["Berlin", "Frankfurt #1", "Frankfurt #2"]
      and countries.cities_of("us")[0] == "atlanta" and countries.cities_of("us")[-1] == "washington-dc")
check("names: the US ones carry their state", countries.name_of("miami") == "Miami, Florida" and countries.name_of("illinois") == "Chicago, Illinois")
check("the log's place() works for a city", countries.place("miami") == "Miami, Florida (miami)")
check("the unit of a city server is hide.me@<name>.service and back",
      locations.unit_of("miami") == "hide.me@miami.service" and locations.code_of_unit("hide.me@washington-dc.service") == "washington-dc")
check("a city fits a search by its name, not by its country", countries.matches("florida", "miami") and countries.matches("mia", "miami")
      and not countries.matches("france", "paris"))
f_us, f_city = flag_pixmap("us", 24, 18), flag_pixmap("miami", 24, 18)
check("a city has the flag of its country", f_city is not None and f_us.toImage() == f_city.toImage())

# ---- the list ----------------------------------------------------------------------------------
w = gui.Window()
w.show()
t.pump(app)
lw = w.listw


def rows(visible_only=True):
    return [lw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(lw.count()) if not (visible_only and lw.item(i).isHidden())]


def row_rect(code):
    for i in range(lw.count()):
        if lw.item(i).data(Qt.ItemDataRole.UserRole) == code:
            return lw.visualRect(lw.indexFromItem(lw.item(i)))


check("the list holds 57 countries and 41 cities, only the countries show", len(rows(False)) == 98 and len(rows()) == 57)
check("every city row sits right after its country", rows(False)[rows(False).index("us") + 1] == "atlanta"
      and rows(False)[rows(False).index("us") + 16] == "washington-dc")
check("nothing is open at the start", w.expanded == set() and "atlanta" not in rows())

w.toggle_mark("us", "expand")
t.pump(app)
check("the + / - box opens a country: its 16 cities show under it, in order",
      rows()[rows().index("us") + 1:rows().index("us") + 17] == list(countries.cities_of("us")) and len(rows()) == 57 + 16)
check("the open state is saved", str(w.appearance.settings.value("expanded")) == "us")
w.toggle_mark("us", "expand")
check("and closes it again", "atlanta" not in rows() and w.expanded == set() and str(w.appearance.settings.value("expanded")) == "")
w.toggle_mark("xx", "expand")
check("a country without city servers has no box (nothing happens)", w.expanded == set())

# mouse: the box is in the left strip of the country row
w.toggle_mark("us", "expand")
t.pump(app)
us = row_rect("us")
check("a click in the left strip is the + / - box", lw.mark_under(QPoint(us.left() + 10, us.center().y())) == ("us", "expand"))
check("a click on the flag or the name is not", lw.mark_under(QPoint(us.left() + 60, us.center().y())) == ("us", None))
pl = row_rect("pl")
check("a country without cities has no box", lw.mark_under(QPoint(pl.left() + 10, pl.center().y())) == ("pl", None))
miami = row_rect("miami")
check("a city row has no box, but its three marks", lw.mark_under(QPoint(miami.left() + 10, miami.center().y()))[1] is None
      and lw.mark_under(QPoint(miami.right() - 12, miami.center().y()))[1] is not None)
check("tooltips: Hide / Show the city servers", "Hide the city servers" in lw.tip_for("us", "expand")
      and "Show the city servers" in lw.tip_for("de", "expand"), lw.tip_for("us", "expand"))
check("the rows can be painted (open country, selected city)", not lw.viewport().grab().isNull())
w.select_code("miami")
check("a city can be selected like a country", w.current_code() == "miami")
check("the Start button works for it", w.btn_start.isEnabled())
lw.viewport().grab()

# keyboard
w.select_code("us")
press(lw, Qt.Key.Key_Left)
check("Left closes an open country", "us" not in w.expanded and "atlanta" not in rows())
press(lw, Qt.Key.Key_Right)
check("Right opens it", "us" in w.expanded and "atlanta" in rows())
w.select_code("seattle")
press(lw, Qt.Key.Key_Left)
check("Left on a city closes its country and goes back to it", "us" not in w.expanded and w.current_code() == "us", (w.expanded, w.current_code()))

# a picked city opens its country
w.select_code("paris")
check("selecting a city (a chip, a Recent entry) opens its country", "fr" in w.expanded and w.current_code() == "paris" and "paris" in rows())
w.toggle_mark("fr", "expand")

# search
w.search.setText("florida")
check("search finds a city and shows it under its country, even closed", rows() == ["us", "miami"], rows())
w.search.setText("texas")
check("search by state: both Texas cities", rows() == ["us", "dallas", "houston"], rows())
w.search.setText("france")
check("a country search keeps the cities closed", rows() == ["fr"], rows())
w.search.setText("")
check("an empty search is back to the list as it was", len(rows()) == 57 + sum(len(countries.cities_of(c)) for c in w.expanded))

# connected, starts at boot
w.expanded.clear(); w.apply_filter()
w.active, w.enabled = {"miami"}, {"paris"}
w.paint_items()
text = {rc: lw.item(i).text() for i in range(lw.count()) for rc in [lw.item(i).data(Qt.ItemDataRole.UserRole)]}
check("a closed country shows that one of its cities is connected / starts at boot",
      "connected" in text["us"].lower() and "boot" in text["fr"].lower(), (text["us"], text["fr"]))
check("the city row says it too", "connected" in text["miami"].lower() and "boot" in text["paris"].lower())
check("other countries are not marked", "connected" not in text["de"].lower())
w.status.set_state(w.active, w.enabled, gui.QColor("#4cc37a"), gui.QColor("#ff6b6b"))
check("the status area takes a city code", not w.status.grab().isNull())
w.active, w.enabled = set(), set()
w.paint_items()

# favorites and recent
w.toggle_mark("berlin", "star")
w.record_recent("miami")
t.pump(app)
check("a city can be a favorite", w.marks.is_favorite("berlin") and "berlin" in w.marks.favorites)
check("a city can be in Recent", w.recent[0] == "miami")
w.chips.tabs["favorites"].click()
check("its chip is shown (with the flag of the country)", any(b.code == "berlin" for b in w.chips.buttons))
w.chips.tabs["recent"].click()
btn = [b for b in w.chips.buttons if b.code == "miami"][0]
btn.click()
check("a click on a city chip selects the city and opens its country", w.current_code() == "miami" and "us" in w.expanded)
w.toggle_mark("miami", "discord")
check("Discord and Reddit marks work for a city", w.marks.has_tag("miami", "discord"))

# the list is remembered
w2 = gui.Window()
check("a new window opens the countries that were open", "us" in w2.expanded and "miami" in [
    w2.listw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(w2.listw.count()) if not w2.listw.item(i).isHidden()])
w2.deleteLater()

# the globe knows countries only
layouts.switch(w)
t.pump(app, 0.4)
p = w.globe_panel
p.real_state({"miami", "fr"})
check("a connected city server shows on the globe as its country", p.active == {"us", "fr"}, p.active)
p.real_selected("paris")
check("a selected city is its country on the globe", p.sel == "fr")

# every row of a full list has a flag
check("every row has an icon", all(not lw.item(i).icon().isNull() for i in range(lw.count())))
t.finish()
