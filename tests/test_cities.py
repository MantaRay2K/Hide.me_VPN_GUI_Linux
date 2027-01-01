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
check("names: the US ones carry their state, abbreviated", countries.name_of("miami") == "Miami, FL" and countries.name_of("illinois") == "Chicago, IL"
      and countries.name_of("newyorkcity") == "New York City, NY" and countries.name_of("washington-dc") == "Washington, D.C.")
check("... every US name but Washington ends in a two-letter state",
      all(re.search(r", [A-Z]{2}$", name) for code, name in countries.CITIES["us"].items() if code != "washington-dc"))
check("... the other countries' names are as before", countries.name_of("frankfurt1") == "Frankfurt #1" and countries.name_of("paris") == "Paris"
      and countries.name_of("fi2") == "Helsinki #2")
check("every US server has its full state for the search", set(countries.STATE_OF) == set(countries.CITIES["us"]))
check("the log's place() works for a city", countries.place("miami") == "Miami, FL (miami)")
# the short labels (the chips)
check("short labels: one for each of the 41 city servers, all different", set(countries.SHORT) == set(countries.CITY_NAMES) and len(set(countries.SHORT.values())) == 41)
check("... none looks like a country code, all are capitals and digits, at most 4 characters",
      not {v.lower() for v in countries.SHORT.values()} & set(countries.COUNTRIES) and all(re.fullmatch(r"[A-Z]{2,3}[12]?", v) for v in countries.SHORT.values()))
check("... a few of them", [countries.short_label(c) for c in ("losangeles", "newyorkcity", "kansascity", "washington-dc", "calgary", "fi1", "frankfurt2")]
      == ["LA", "NYC", "KC", "DC", "CAL", "HEL1", "FRA2"])
check("... a country has its code", countries.short_label("rs") == "RS" and countries.short_label("uk") == "UK")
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
check("the open state is not remembered (every start is all closed)", not w.appearance.settings.contains("expanded"))
check("the clicked country is the selected one", w.current_code() == "us")
w.toggle_mark("us", "expand")
check("and the box closes it again", "atlanta" not in rows() and w.expanded == set() and w.current_code() == "us")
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
w.search.setText("california")
check("search by the full state still works although the name says CA", rows() == ["us", "losangeles", "sanjose"], rows())
w.search.setText("tx")
check("search by the abbreviation: both Texas cities", rows() == ["us", "dallas", "houston"], rows())
w.search.setText("district of columbia")
check("search by 'district of columbia'", rows() == ["us", "washington-dc"], rows())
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
check("... and says BER, the hover text has the name", [(b.text(), b.toolTip()) for b in w.chips.buttons if b.code == "berlin"] == [("BER", "Berlin")])
widest = max(countries.SHORT.values(), key=lambda x: gui.widgets.ChipButton("rs").fontMetrics().horizontalAdvance(x))
chip = gui.widgets.ChipButton("rs")
chip.setText(widest)
check("the widest short label: five chips fit in the row of the compact window (482 px)", 5 * chip.sizeHint().width() + 4 * 6 <= 482, (widest, chip.sizeHint().width()))
long_one = gui.widgets.ChipButton("saltlakecity")
check("a city chip: short text and the flag, the hover text has the name",
      long_one.text() == "SLC" and long_one.flag is not None and long_one.toolTip() == "Salt Lake City, UT" and long_one.sizeHint().width() <= 80)
w.chips.tabs["recent"].click()
btn = [b for b in w.chips.buttons if b.code == "miami"][0]
btn.click()
check("a click on a city chip selects the city and opens its country", w.current_code() == "miami" and "us" in w.expanded)
w.toggle_mark("miami", "discord")
check("Discord and Reddit marks work for a city", w.marks.has_tag("miami", "discord"))

# nothing is remembered: a new window starts all closed, unless a city server is connected right now
w.appearance.settings.setValue("expanded", "de fr")       # (what an older version saved)
t.reset_fake_state()
w2 = gui.Window()
shown2 = lambda win: [win.listw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(win.listw.count()) if not win.listw.item(i).isHidden()]
check("a new window starts with every country closed", w2.expanded == set() and len(shown2(w2)) == 57 and not w2.appearance.settings.contains("expanded"))
w2.deleteLater()
t.set_active("miami")
w2 = gui.Window()
w2.show()
t.pump(app)
check("started while connected to a city: its country is open and the city is selected",
      w2.expanded == {"us"} and w2.current_code() == "miami" and "miami" in shown2(w2) and "boston" in shown2(w2), (w2.expanded, w2.current_code()))
check("no other country is open", len(shown2(w2)) == 57 + 16)
w2.deleteLater()
t.reset_fake_state()
t.set_active("de")
t.set_enabled("paris")
w2 = gui.Window()
check("started while connected to a country: nothing opens", w2.expanded == set() and w2.current_code() == "de")
w2.deleteLater()
t.reset_fake_state()
t.set_enabled("paris")
w2 = gui.Window()
check("a city that only starts at boot: its country is selected but stays closed", w2.expanded == set() and w2.current_code() == "fr" and "paris" not in shown2(w2))
w2.deleteLater()
t.reset_fake_state()

# the + / - box: centred cross, the clicked country is selected and stays where it is on the screen
w.expanded.clear(); w.apply_filter(); w.search.setText("")
bar = lw.verticalScrollBar()
w.select_code("za")
lw.scrollToItem(w.item_of("ca"), lw.ScrollHint.PositionAtCenter)
t.pump(app)
y_before = row_rect("ca").top()
vis_before = lw.viewport().rect().contains(row_rect("ca").center())
w.toggle_mark("ca", "expand")
t.pump(app)
check("the box selects its country (the old selection was far away)", w.current_code() == "ca", w.current_code())
check("the list does not jump: the country is on the same line after opening", vis_before and row_rect("ca").top() == y_before, (y_before, row_rect("ca").top()))
w.toggle_mark("ca", "expand")
t.pump(app)
check("and after closing", row_rect("ca").top() == y_before, (y_before, row_rect("ca").top()))
w.select_code("pl")
w.toggle_mark("fr", "expand")
t.pump(app)
w.select_code("paris")
w.toggle_mark("fr", "expand")
t.pump(app)
check("closing from the box with a city of it selected: the country is selected", w.current_code() == "fr" and "paris" not in rows())

w.select_code("pl")
lw.scrollToItem(w.item_of("fr"), lw.ScrollHint.PositionAtCenter)
t.pump(app)
img = lw.viewport().grab().toImage()
row = row_rect("fr")
box = lw.delegate.box_of(row)
bg = img.pixelColor(row.left() + 1, row.top() + 1)
ink = [(x, y) for x in range(box.left() + 2, box.right() - 1) for y in range(box.top() + 2, box.bottom() - 1) if abs(img.pixelColor(x, y).lightness() - bg.lightness()) > 40]
xs, ys = [p_[0] for p_ in ink], [p_[1] for p_ in ink]
check("the + sign is in the middle of its box", ink and min(xs) - box.left() == box.right() - max(xs) and min(ys) - box.top() == box.bottom() - max(ys),
      (box, min(xs), max(xs), min(ys), max(ys)))
w.expanded.clear(); w.apply_filter()

# the globe: a city server has its own spot
layouts.switch(w)
t.pump(app, 0.4)
p = w.globe_panel
p.real_state({"miami", "fr"})
check("a connected city server is kept as it is on the globe", p.active == {"miami", "fr"}, p.active)
p.real_selected("paris")
check("a selected city is the exit of the globe", p.sel == "paris")

# every row of a full list has a flag
check("every row has an icon", all(not lw.item(i).icon().isNull() for i in range(lw.count())))
t.finish()
