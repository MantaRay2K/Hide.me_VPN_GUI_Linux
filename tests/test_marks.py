"""Row marks (Discord, Reddit, favorite star), the Favorites / Recent chips, the 5-favorite limit,
and marks.json. Every scenario uses its own temp data folder."""
import json
import sys
import tempfile
from pathlib import Path

import common as t
from common import check
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QFontMetrics

gui = t.load_gui()
from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QColor, QContextMenuEvent, QHelpEvent, QKeyEvent, QMouseEvent
from PyQt6.QtWidgets import QApplication, QToolTip

app = QApplication([])
check("tests don't use QtTest (the AppImage leaves it out)", "PyQt6.QtTest" not in sys.modules)


def fresh():
    gui.config.USER_DIR = Path(tempfile.mkdtemp(prefix="hm-marks-"))
    t.reset_fake_state()
    return gui.config.USER_DIR


def click(widget, pos=None, button=Qt.MouseButton.LeftButton):  # own helpers: the AppImage leaves QtTest out
    pos = QPointF(widget.rect().center() if pos is None else pos)
    for kind, held in ((QEvent.Type.MouseButtonPress, button), (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        app.sendEvent(widget, QMouseEvent(kind, pos, widget.mapToGlobal(pos), button, held, Qt.KeyboardModifier.NoModifier))


def press(widget, key):
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(widget, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier))


def read(path):
    return json.loads(Path(path).read_text())


def new_window():
    w = gui.Window()
    w.resize(500, 700)
    w.show()
    t.pump(app, 0.1)
    return w


# ---- marks.json on its own ---------------------------------------------------------------
d = fresh()
f = d / "marks.json"
m = gui.Marks(f)
check("no file: empty marks, nothing wrong", m.favorites == [] and m.tags == {} and not m.problem and not f.exists())
check("a change is saved at once", m.add_favorite("pl") and read(f) == {"version": 1, "favorites": ["pl"], "tags": {}}, f.read_text())
m.toggle_tag("de", "discord"); m.toggle_tag("nl", "discord"); m.toggle_tag("nl", "reddit")
check("tags are saved per country", read(f)["tags"] == {"de": ["discord"], "nl": ["discord", "reddit"]}, read(f))
m.toggle_tag("de", "discord")
check("turning the last tag off removes the country", "de" not in read(f)["tags"])
check("no temp file is left behind", not list(d.glob("*.tmp")))
for c in ("rs", "de", "fr", "it"):
    m.add_favorite(c)
check("five favorites fit, a sixth is refused", m.full() and not m.add_favorite("es") and len(read(f)["favorites"]) == 5)
check("replacing keeps the place", m.replace_favorite("de", "es") and read(f)["favorites"] == ["pl", "rs", "es", "fr", "it"])
check("a favorite can't be added twice", not m.replace_favorite("pl", "rs") and m.favorites.count("rs") == 1)

f.write_text(json.dumps({"version": 1, "favorites": ["PL", "xx", "pl"], "tags": {"de": ["discord", "twitch"], "xx": ["reddit"]},
                         "future": {"a": [1, 2]}}))
m = gui.Marks(f)
check("codes are tidied, and ones not in the list are kept", m.favorites == ["pl", "xx"] and m.tags["xx"] == ["reddit"])
m.toggle_tag("de", "discord"); m.toggle_tag("de", "reddit")
saved = read(f)
check("unknown tags are kept when saving", saved["tags"]["de"] == ["twitch", "reddit"], saved)
check("unknown keys and unlisted codes are kept", saved["future"] == {"a": [1, 2]} and saved["tags"]["xx"] == ["reddit"] and saved["favorites"] == ["pl", "xx"])

for label, text in (("not JSON", "{oops"), ("not an object", "[1, 2]"), ("favorites of the wrong kind", '{"favorites": "pl"}'),
                    ("tags of the wrong kind", '{"tags": {"de": "discord"}}')):
    d = fresh()
    f = d / "marks.json"
    f.write_text(text)
    m = gui.Marks(f)
    asides = list(d.glob("marks.json.broken-*"))
    check(f"damaged file ({label}): kept aside untouched", len(asides) == 1 and asides[0].read_text() == text and not f.exists())
    check(f"damaged file ({label}): starts empty and says so", m.favorites == [] and m.tags == {} and "damaged" in m.problem)
m.add_favorite("pl")
check("after a damaged file, new marks are saved normally", read(f)["favorites"] == ["pl"] and len(list(d.glob("marks.json.broken-*"))) == 1)

d = fresh()
f = d / "marks.json"
m = gui.Marks(f)
m.add_favorite("pl")
before, real_replace = f.read_text(), gui.os.replace


def broken_replace(*args):
    raise OSError("disk says no")


gui.os.replace = broken_replace
ok = m.toggle_tag("de", "discord")
gui.os.replace = real_replace
check("a failed save reports it, keeps the old file and leaves no temp file",
      not ok and "disk says no" in m.error and f.read_text() == before and not list(d.glob("*.tmp")))
d = fresh()
f = d / "marks.json"
f.write_text("{bad")
gui.os.replace = broken_replace
m = gui.Marks(f)
gui.os.replace = real_replace
check("a damaged file that can't be moved aside is never overwritten",
      m.locked and not m.add_favorite("pl") and f.read_text() == "{bad")

ignore = (t.REPO / ".gitignore")
if ignore.exists():
    lines = ignore.read_text().split()
    check("marks.json (and its damaged-file copies) are in .gitignore",
          "data_hm_vpn/marks.json" in lines and "data_hm_vpn/marks.json.*" in lines)

# ---- the drawn marks -----------------------------------------------------------------------
shape_ok = all(-0.01 <= gui.theme.mark_path(tag).boundingRect().left() and gui.theme.mark_path(tag).boundingRect().right() <= 24.01
               and -0.01 <= gui.theme.mark_path(tag).boundingRect().top() and gui.theme.mark_path(tag).boundingRect().bottom() <= 24.01
               and gui.theme.mark_path(tag).boundingRect().width() > 15 for tag in ("discord", "reddit", "star"))
check("Discord, Reddit and star outlines are drawn inside a 24x24 box", shape_ok)
row = QRect(0, 0, 430, 32)
box = gui.theme.mark_layout(row)
check("marks sit at the far right: Discord and Reddit side by side, then a clear gap, then the star",
      box["discord"].right() + 1 == box["reddit"].left() and box["star"].left() - box["reddit"].right() > 12
      and row.right() - box["star"].right() >= 6 and all(row.contains(b) for b in box.values()), box)

# ---- in the window: clicks, menu, hit-testing --------------------------------------------------
fresh()
w = new_window()
vp = w.listw.viewport()


def row_of(code):
    it = next(w.listw.item(i) for i in range(w.listw.count()) if w.listw.item(i).data(Qt.ItemDataRole.UserRole) == code)
    w.listw.scrollToItem(it)
    t.pump(app, 0.05)
    rect = w.listw.visualRect(w.listw.indexFromItem(it))
    return rect, gui.theme.mark_layout(rect)


def click_mark(code, tag):
    rect, box = row_of(code)
    click(vp, box[tag].center())


def click_name(code):
    rect, _ = row_of(code)
    click(vp, QPoint(rect.left() + 120, rect.center().y()))


w.select_code("pl")
rect, box = row_of("de")
cy, delegate = rect.center().y(), w.listw.delegate
check("each mark's box is hit as itself", all(delegate.mark_at(rect, b.center()) == tag for tag, b in box.items()))
check("the gap, the left side and the right edge hit nothing",
      delegate.mark_at(rect, QPoint(box["reddit"].right() + 7, cy)) is None and delegate.mark_at(rect, QPoint(rect.left() + 100, cy)) is None
      and delegate.mark_at(rect, QPoint(rect.right(), cy)) is None)
w.search.setText("zzz")
check("a row hidden by the search can't be hit", w.listw.mark_under(box["star"].center()) == (None, None))
w.search.clear(); t.pump(app, 0.05)
rect, box = row_of("de")   # the list scrolled while it was empty

click_mark("de", "discord")
check("click Discord: turns on, saved at once", w.marks.has_tag("de", "discord") and read(Path(gui.config.USER_DIR) / "marks.json")["tags"] == {"de": ["discord"]})
check("click on a mark does not select or connect", w.current_code() == "pl" and w.proc is None and w.active == set())
click_mark("de", "discord")
check("click again: turns off", not w.marks.has_tag("de", "discord"))
click_mark("de", "reddit"); click_mark("de", "star")
check("click Reddit and the star", w.marks.has_tag("de", "reddit") and w.marks.is_favorite("de") and w.current_code() == "pl")
check("the chip row shows the new favorite", [c.code for c in w.chips.buttons] == ["de"] and w.chips.count.text() == "1/5")
click_name("de")
check("a click on the country name still selects it", w.current_code() == "de", w.current_code())
click_mark("de", "star")
check("star off again", not w.marks.is_favorite("de") and w.chips.buttons == [])
check("tooltips say what a mark means",
      "Germany" in w.listw.tip_for("de", "reddit") and "Discord" in w.listw.tip_for("de", "discord")
      and w.listw.tip_for("de", "star") == "Add to favorites"
      and "click to turn off" in w.listw.tip_for("de", "reddit"), w.listw.tip_for("de", "reddit"))

rect, box = row_of("de")
spot = box["discord"].center()
app.sendEvent(vp, QMouseEvent(QEvent.Type.MouseMove, QPointF(spot), vp.mapToGlobal(QPointF(spot)), Qt.MouseButton.NoButton,
                              Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
check("the mark under the mouse lights up", w.listw.hover == ("de", "discord"))
app.sendEvent(vp, QHelpEvent(QEvent.Type.ToolTip, spot, vp.mapToGlobal(spot)))
check("hovering a mark shows its tooltip", "Discord" in QToolTip.text() and "Germany" in QToolTip.text(), QToolTip.text())
nowhere = QPoint(rect.left() + 120, rect.center().y())
app.sendEvent(vp, QMouseEvent(QEvent.Type.MouseMove, QPointF(nowhere), vp.mapToGlobal(QPointF(nowhere)), Qt.MouseButton.NoButton,
                              Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
check("and it goes out again", w.listw.hover is None)

# right-click menu
menus = []
w.popup_menu = lambda menu, pos: menus.append(menu)
w.select_code("pl")
rect, box = row_of("nl")
click(vp, QPoint(rect.left() + 120, rect.center().y()), Qt.MouseButton.RightButton)
app.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(rect.left() + 120, rect.center().y()), vp.mapToGlobal(QPoint(rect.left() + 120, rect.center().y()))))
check("right-click opens a menu with the three toggles", len(menus) == 1 and [a.data() for a in menus[0].actions() if a.data()] == ["discord", "reddit", "star"])
check("the menu names the country and right-click leaves the selection alone", "Netherlands" in menus[0].actions()[0].text() and w.current_code() == "pl")
acts = {a.data(): a for a in menus[0].actions() if a.data()}
acts["discord"].trigger(); acts["star"].trigger()
check("menu toggles work", w.marks.has_tag("nl", "discord") and w.marks.is_favorite("nl") and not w.marks.has_tag("nl", "reddit"))
menus.clear()
click(vp, QPoint(rect.left() + 120, rect.center().y()), Qt.MouseButton.RightButton)
app.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(rect.left() + 120, rect.center().y()), QPoint(0, 0)))
acts = {a.data(): a for a in menus[0].actions() if a.data()}
check("menu check marks show the current state", acts["discord"].isChecked() and acts["star"].isChecked() and not acts["reddit"].isChecked())
acts["discord"].trigger(); acts["star"].trigger()
menus.clear()
w.select_code("fr")
app.sendEvent(vp, QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, QPoint(5, 5), QPoint(5, 5)))
check("the Menu key opens it for the selected country", len(menus) == 1 and "France" in menus[0].actions()[0].text())
rect, _ = row_of("fr")
click(vp, QPoint(rect.left() + 120, rect.center().y()), Qt.MouseButton.RightButton)

# search, keyboard, refresh
w.search.setText("pol")
visible = [w.listw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(w.listw.count()) if not w.listw.item(i).isHidden()]
check("search still filters", visible == ["pl"], visible)
w.search.clear()
w.select_code("de"); press(w.listw, Qt.Key.Key_Down)
check("arrow keys still move the selection", w.current_code() == "dk" or w.current_code() != "de", w.current_code())
w.marks.toggle_tag("pl", "reddit"); w.refresh_state(force=True)
check("the 4-second refresh keeps marks", w.marks.has_tag("pl", "reddit") and w.listw.count() == 57 + 41)
t.set_active("gr"); w2 = new_window()
check("the connected country is selected and in view at start",
      w2.current_code() == "gr" and w2.listw.viewport().rect().contains(w2.listw.visualRect(w2.listw.currentIndex())))
w2.close(); t.reset_fake_state()

# ---- the 5-favorite limit and swap ---------------------------------------------------------
d = fresh()
w = new_window()
file = d / "marks.json"
for c in ("pl", "rs", "de", "fr", "nl"):
    w.toggle_mark(c, "star")
check("five favorites are accepted, with a 5/5 count", w.marks.favorites == ["pl", "rs", "de", "fr", "nl"] and w.chips.count.text() == "5/5")
snapshot = file.read_text()
w.toggle_mark("us", "star")
check("a sixth opens the warning panel and changes nothing", w.favfull.isVisible() and file.read_text() == snapshot and "us" not in w.marks.favorites)
check("the panel says the slots are full and names the new country", "full" in w.favfull.message.text() and "United States" in w.favfull.message.text())
check("the panel shows the five current favorites as chips", [c.code for c in w.favfull.chips] == ["pl", "rs", "de", "fr", "nl"])
check("the panel fits the window", w.rect().contains(w.favfull.card.geometry()), (w.favfull.card.geometry(), w.rect()))
press(w.favfull, Qt.Key.Key_Escape)
check("Esc closes it, nothing changes", not w.favfull.isVisible() and file.read_text() == snapshot)
w.toggle_mark("us", "star"); click(w.favfull, QPoint(4, 4))
check("a click outside closes it, nothing changes", not w.favfull.isVisible() and file.read_text() == snapshot)
w.toggle_mark("us", "star"); w.favfull.btn_close.click()
check("Close closes it, nothing changes", not w.favfull.isVisible() and file.read_text() == snapshot)
w.toggle_mark("us", "star"); click(w.favfull, w.favfull.card.geometry().topLeft() + QPoint(5, 5))
check("a click inside the panel keeps it open", w.favfull.isVisible())
click(w.favfull.chips[2])
check("clicking a favorite swaps it out and adds the new one in its place",
      w.marks.favorites == ["pl", "rs", "us", "fr", "nl"] and not w.favfull.isVisible() and read(file)["favorites"] == ["pl", "rs", "us", "fr", "nl"])
check("the chips follow", [c.code for c in w.chips.buttons] == ["pl", "rs", "us", "fr", "nl"] and w.chips.count.text() == "5/5")
w.toggle_mark("pl", "star")
check("unselecting a favorite needs no panel", not w.favfull.isVisible() and "pl" not in w.marks.favorites and w.chips.count.text() == "4/5")
w.toggle_mark("pl", "star"); w.toggle_mark("it", "star")
menus = []
w.popup_menu = lambda menu, pos: menus.append(menu)
w.build_mark_menu("es").actions()[-1].trigger()
check("the menu's Favorite also opens the panel when full", w.favfull.isVisible() and w.favfull.new_code == "es")
w.favfull.dismiss()
w.favfull.open_for("es", w.marks.favorites)
press(w.favfull, Qt.Key.Key_Tab)
check("Tab stays inside the panel", QApplication.focusWidget() in w.favfull.stops or QApplication.focusWidget() is w.favfull)
w.favfull.dismiss()
for size in ((500, 700), (w.minimumSizeHint().width(), w.minimumSizeHint().height())):
    w.resize(*size); t.pump(app, 0.1); w.favfull.open_for("es", w.marks.favorites); t.pump(app, 0.05); w.grab()
    check(f"the panel fits a {size[0]}x{size[1]} window", w.rect().contains(w.favfull.card.geometry()), (w.favfull.card.geometry(), w.rect()))
    w.favfull.dismiss()

# ---- saved, then reloaded in a new window --------------------------------------------------------
d = fresh()
w = new_window()
for c in ("pl", "rs"):
    w.toggle_mark(c, "star")
w.toggle_mark("de", "discord"); w.toggle_mark("nl", "discord"); w.toggle_mark("nl", "reddit")
w.close()
w = new_window()
check("a new window reads favorites and tags back", w.marks.favorites == ["pl", "rs"] and w.marks.tags == {"de": ["discord"], "nl": ["discord", "reddit"]})
check("the new window shows them as chips", [c.code for c in w.chips.buttons] == ["pl", "rs"])
check("marks.json has the documented shape", read(d / "marks.json") == {"version": 1, "favorites": ["pl", "rs"], "tags": {"de": ["discord"], "nl": ["discord", "reddit"]}})
w.close()
(d / "marks.json").write_text("{broken")
w = new_window()
check("a damaged file: the window starts with empty marks and says so in the log",
      w.marks.favorites == [] and "damaged" in w.logw.toPlainText() and list(d.glob("marks.json.broken-*")))
w.close()

# ---- Recent ------------------------------------------------------------------------------------------
d = fresh()
w = new_window()


def start(code):
    w.select_code(code)
    return t.click(app, w, w.btn_start)


check("nothing is recent at first", w.recent == [])
start("pl"); check("a successful Start adds the country", w.recent == ["pl"], w.recent)
start("de"); start("pl")
check("newest first, no duplicates", w.recent == ["pl", "de"], w.recent)
t.flag("fail_start"); start("fr"); t.flag("fail_start", False)
check("a failed Start adds nothing", w.recent == ["pl", "de"], w.recent)
w.select_code("hu"); t.click(app, w, w.btn_enable); t.click(app, w, w.btn_disable); t.click(app, w, w.btn_stop)
check("Enable, Disable and Stop add nothing", w.recent == ["pl", "de"], w.recent)
for c in ("fr", "nl", "it", "es"):
    start(c)
check("at most five, newest first", w.recent == ["es", "it", "nl", "fr", "pl"], w.recent)
w.close()
w = new_window()
check("Recent is saved in settings.ini and reloaded", w.recent == ["es", "it", "nl", "fr", "pl"] and (d / "settings.ini").exists(), w.recent)
w.chips.tabs["recent"].click()
check("the Recent tab shows them in order", w.chips.tab == "recent" and [c.code for c in w.chips.buttons] == w.recent)
w.chips.tabs["favorites"].click()
check("the Favorites tab comes back", [c.code for c in w.chips.buttons] == [])
w.close()

# ---- chips -----------------------------------------------------------------------------------------------
d = fresh()
w = new_window()
check("empty Favorites tab shows a hint", w.chips.hint.isVisible() and "No favorites" in w.chips.hint.text() and w.chips.buttons == [])
w.chips.tabs["recent"].click()
check("empty Recent tab shows a hint", w.chips.hint.isVisible() and "Nothing yet" in w.chips.hint.text())
w.chips.tabs["favorites"].click()
for c in ("nl", "pl", "xx"):
    w.marks.add_favorite(c)
w.refresh_chips()
check("the hint goes away when there are chips", not w.chips.hint.isVisible() and len(w.chips.buttons) == 3)
check("a chip shows flag and code", w.chips.buttons[0].text() == "NL" and w.chips.buttons[0].flag is not None)
check("a code that isn't in the list is shown greyed out and can't be clicked", not w.chips.buttons[2].isEnabled())
w.listw.verticalScrollBar().setValue(0); t.pump(app, 0.1)
click(w.chips.buttons[0])
check("a chip click selects that country", w.current_code() == "nl")
rect = w.listw.visualRect(w.listw.currentIndex())
check("and centres it in the list", abs(rect.center().y() - w.listw.viewport().height() / 2) <= rect.height(), (rect, w.listw.viewport().height()))
check("Start still connects", t.click(app, w, w.btn_start) and w.active == {"nl"}, w.active)
w.search.setText("zzz")
click(w.chips.buttons[1])
check("a chip click clears a search that hides the country", w.search.text() == "" and w.current_code() == "pl" and not w.listw.currentItem().isHidden())
w.chips.buttons[2].click()
check("clicking the greyed-out chip does nothing", w.current_code() == "pl")
w.chips.tabs["recent"].setFocus(); press(w.chips.tabs["recent"], Qt.Key.Key_Space)
check("the tabs work from the keyboard", w.chips.tab == "recent")
w.close()

# ---- the grey is visible: light, dark and on the blue selected row ---------------------------------------
def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def dist(a, b):
    return abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue())


def seen(w, code, tag):
    """(backdrop colour, most common colour of the mark, contrast) as painted in the list."""
    rect, box = row_of(code)
    img = w.listw.viewport().grab().toImage()
    b = box[tag]
    back = img.pixelColor(b.left() + 1, b.center().y())
    counts = {}
    for x in range(b.left() + 3, b.right() - 2):
        for y in range(b.top() + 3, b.bottom() - 2):
            c = img.pixelColor(x, y)
            if dist(c, back) > 90:
                counts[c.name()] = counts.get(c.name(), 0) + 1
    if not counts:
        return back, None, 1.0
    top = QColor(max(counts, key=counts.get))
    return back, top, contrast(back, top)


fresh()
w = new_window()
for c in ("de", "nl"):
    w.marks.add_favorite(c)
    for tag in gui.SERVICE_TAGS:
        w.marks.toggle_tag(c, tag)   # de and nl: everything on; every other country: everything off
for mode in ("light", "dark"):
    w.set_appearance(mode); t.pump(app, 0.1)
    dark = mode == "dark"
    for where, off_code, on_code in (("row", "fr", "de"), ("selected row", "fr", "nl")):
        w.select_code(off_code if where == "row" else on_code)
        if where == "selected row":
            t.pump(app, 0.05)
        for tag in ("discord", "reddit", "star"):
            if where == "selected row":
                w.select_code(off_code)   # select the all-off country to see the grey on the blue row
                back, top, c_off = seen(w, off_code, tag)
                w.select_code(on_code)
                back2, top2, c_on = seen(w, on_code, tag)
            else:
                w.select_code("pt")        # keep the selection away from both rows
                back, top, c_off = seen(w, off_code, tag)
                back2, top2, c_on = seen(w, on_code, tag)
            check(f"{mode}, {where}: faded grey {tag} is visible (contrast {c_off:.1f})", top is not None and c_off >= 2.0 and dist(top, QColor(gui.theme.MARK_OFF[dark])) < 40, (top and top.name(), c_off))
            check(f"{mode}, {where}: full-colour {tag} is visible and in its colour (contrast {c_on:.1f})",
                  top2 is not None and c_on >= 2.0 and dist(top2, QColor(gui.theme.MARK_ON[tag][dark])) < 40, (top2 and top2.name(), c_on))
long_row = QFontMetrics(w.font()).horizontalAdvance("United Arab Emirates   (ae)   — connected, starts at boot")
check("long rows are shortened so they never run under the marks (the window is wide now: ask for a narrower list)",
      gui.countrylist.CountryDelegate.text_room(300, 36) < long_row < gui.countrylist.CountryDelegate.text_room(900, 36))
w.close()
t.finish()
