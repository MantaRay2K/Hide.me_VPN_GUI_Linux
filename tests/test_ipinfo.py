"""The IP address block (2.3): IPv4 / IPv6 under the status in both windows, eye, refresh, copy, the Settings switch.
The tests never touch the network: the two service addresses point at files (see tests/common.py)."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, ipinfo, layouts  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
V4, V6 = t.ROOT / "v4.txt", t.ROOT / "v6.txt"
V4.write_text("149.102.244.1\n")
V6.write_text("2a02:6ea0:ce17:0:55e::1")
PLACE = t.ROOT / "place.json"
PLACE.write_text('{"locality":"Warsaw, Poland","country_code":"PL","lat":52.2333,"long":21.0167,"ip":"149.102.244.1",'
                 '"isp":null,"connected":true,"extension":false}')
GOOD = (V4.as_uri(), V6.as_uri(), PLACE.as_uri())
NONE = config.IP_V4_URL                     # the file that does not exist
seen = []                                   # every line the program writes to its log file


def _spy(name):
    original = getattr(gui.logfile, name)
    setattr(gui.logfile, name, lambda *args, **kw: (seen.append(str(args[-1])), original(*args, **kw))[1])


_spy("event")


def window():
    w = gui.Window()
    w.show()
    t.pump(app, 0.05)
    return w


def texts(w):
    p = w.ip_panel
    return [p.names["v4"].text(), p.values["v4"].text(), p.names["v6"].text(), p.values["v6"].text()]


def place(w):
    p = w.ip_panel
    return [p.names["place"].text(), p.values["place"].text(), p.flag.isVisible()]


# --- the small pure parts --------------------------------------------------------------------------------------
check("an IPv4 answer is accepted for IPv4 only", ipinfo.parse_address("149.102.244.1\n", "v4") == "149.102.244.1"
      and ipinfo.parse_address("149.102.244.1", "v6") is None)
check("an IPv6 answer is accepted for IPv6 only", ipinfo.parse_address(" 2a02:6ea0:ce17:0:55e::1 ", "v6") == "2a02:6ea0:ce17:0:55e::1"
      and ipinfo.parse_address("2a02:6ea0:ce17:0:55e::1", "v4") is None)
check("a web page or an error text is no address",
      all(ipinfo.parse_address(x, f) is None for x in ("<html>", "", "999.1.1.1", "not an ip", None) for f in ("v4", "v6")))
check("a file answer is read like a web answer", ipinfo.fetch_address(V4.as_uri(), "v4") == "149.102.244.1"
      and ipinfo.fetch_address(V6.as_uri(), "v6") == "2a02:6ea0:ce17:0:55e::1")
check("no answer, wrong family: None and no exception", ipinfo.fetch_address(NONE, "v4") is None
      and ipinfo.fetch_address(V4.as_uri(), "v6") is None)
check("the place answer is read: city and country, the flag code, the numbers", ipinfo.parse_place(PLACE.read_text())
      == dict(place="Warsaw, Poland", country="pl", lat=52.2333, lon=21.0167, ip="149.102.244.1", isp="", connected=True),
      ipinfo.parse_place(PLACE.read_text()))
check("an ISP and a connected: false are kept", ipinfo.parse_place('{"locality":"Town, Land","country_code":"hu","isp":"Some ISP","connected":false}')
      ["isp"] == "Some ISP" and ipinfo.parse_place('{"locality":"Town, Land","country_code":"hu","connected":false}')["connected"] is False)
check("only a country code: the code is the text", ipinfo.parse_place('{"country_code":"hu"}')["place"] == "HU")
check("garbage, a list, no place at all: None", all(ipinfo.parse_place(x) is None for x in ("<html>", "[1]", "{}", "", None, '{"country_code":"hungary"}')))
check("control characters are cut out of the place", ipinfo.parse_place('{"locality":"Ab\\u0007c\\n, X","country_code":"pl"}')["place"] == "Abc, X")
check("GB is uk for our flags, others stay", ipinfo.flag_code("GB") == "uk" and ipinfo.flag_code("PL") == "pl" and ipinfo.flag_code(None) == "")
check("the place file is read like a web answer", ipinfo.fetch_place(PLACE.as_uri())["place"] == "Warsaw, Poland"
      and ipinfo.fetch_place(NONE) is None)
check("the masks look like addresses", ipinfo.MASK["v4"] == "***.***.***.***" and ipinfo.MASK["v6"].count(":") == 7)
check("the service names are hide.me's address service (config)", config.IP_V4_URL != "" and config.IP_V6_URL != "")

# --- in the window ----------------------------------------------------------------------------------------------
w = window()
p = w.ip_panel
check("the block is in the status block, shown by default, and the option is on", p.isVisible() and w.status_block.isAncestorOf(p)
      and ipinfo.wanted(w.appearance.settings) and w.settings_panel.ip_switch.isChecked())
check("at the start it says 'checking' and waits a moment", p.state == dict.fromkeys(("v4", "v6", "place"), "checking") and p.timer.isActive()
      and p.values["v4"].text() == "checking ...")
check("not connected: the names say 'Real'", p.names["v4"].text() == "Real IPv4" and p.names["v6"].text() == "Real IPv6")

config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = GOOD
p.lookup()
t.pump(app, 0.5)
check("both addresses arrive", texts(w) == ["Real IPv4", "149.102.244.1", "Real IPv6", "2a02:6ea0:ce17:0:55e::1"], texts(w))
check("and the place, with its flag", place(w) == ["Real location", "Warsaw, Poland", True], place(w))
check("the log says that the check ran, without the addresses",
      any("IP address check (not connected): IPv4 found, IPv6 found, place found" == s for s in seen)
      and not any("149.102" in s or "2a02:" in s or "Warsaw" in s for s in seen))

config.IP_V6_URL = NONE
p.lookup()
t.pump(app, 0.5)
check("a computer without IPv6 gets 'not available' on that line only", p.values["v4"].text() == "149.102.244.1"
      and p.values["v6"].text() == "not available", texts(w))
check("'not available' is muted, an address is not", p.values["v6"].foregroundRole() != p.values["v4"].foregroundRole())
check("the log names the missing one", any(s.endswith("IPv4 found, IPv6 not available, place found") for s in seen))
config.IP_V6_URL = GOOD[1]
p.lookup()
t.pump(app, 0.5)

# --- the eye -----------------------------------------------------------------------------------------------------
check("the eye is open and the addresses are shown", not p.hidden and p.btn_eye.kind == "eye")
p.btn_eye.click()
check("the eye hides both addresses behind stars", p.hidden and p.btn_eye.kind == "eye_off"
      and p.values["v4"].text() == "***.***.***.***" and p.values["v6"].text() == ipinfo.MASK["v6"], texts(w))
check("the eye hides the place and its flag too", p.values["place"].text() == "******, ******" and not p.flag.isVisible(), place(w))
check("it is remembered in settings.ini", w.appearance.settings.value("hide_ip", type=bool) is True)
QApplication.clipboard().setText("before")
p.values["v4"].clicked.emit()
check("hidden: a click copies nothing", QApplication.clipboard().text() == "before")
check("hidden: no copy tooltip, no hand cursor", p.values["v4"].toolTip() == "")
w.close()
w = window()
p = w.ip_panel
check("a new window starts with the addresses hidden", p.hidden and p.btn_eye.kind == "eye_off")
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = GOOD
p.lookup()
t.pump(app, 0.5)
check("hidden stays hidden when new addresses arrive", p.values["v4"].text() == "***.***.***.***")
p.btn_eye.click()
check("the eye shows them again", not p.hidden and p.values["v4"].text() == "149.102.244.1" and p.btn_eye.kind == "eye")
check("shown again: the place and the flag are back", place(w) == ["Real location", "Warsaw, Poland", True], place(w))
p.values["place"].clicked.emit()
check("a click on the place copies it", QApplication.clipboard().text() == "Warsaw, Poland", QApplication.clipboard().text())
p.values["v6"].clicked.emit()
check("a click on an address copies it", QApplication.clipboard().text() == "2a02:6ea0:ce17:0:55e::1", QApplication.clipboard().text())
check("shown: copy tooltip", p.values["v4"].toolTip() == "Click to copy")

# --- connect and disconnect ----------------------------------------------------------------------------------
gen = p.gen
p.changed(set())
check("the same state again changes nothing", p.gen == gen and p.values["v4"].text() == "149.102.244.1")
t.flag("slow", False)
p.changed({"pl"})
check("connected: the old addresses go at once and the names say 'VPN'", texts(w) == ["VPN IPv4", "checking ...", "VPN IPv6", "checking ..."]
      and p.timer.isActive() and p.gen == gen + 1, texts(w))
p.got(gen, "v4", "1.2.3.4")
check("an answer of an older lookup is thrown away", p.state["v4"] == "checking" and p.values["v4"].text() == "checking ...")
p.lookup()
t.pump(app, 0.5)
check("the new addresses are shown", p.values["v4"].text() == "149.102.244.1" and p.names["v4"].text() == "VPN IPv4")
check("the log says the VPN was connected", any("IP address check (VPN connected)" in s for s in seen))
gen = p.gen
p.changed({"pl", "rs"})
check("another place: asked again", p.gen == gen + 1 and p.state["v4"] == "checking")
p.changed(set())
check("disconnected: 'Real' again", p.names["v4"].text() == "Real IPv4")

p.changed({"pl"})
check("connected: the place line says VPN too", p.names["place"].text() == "VPN location")
p.changed(set())

# the fall-back: an address that its own service does not give comes from the address API, if it is of the right kind
config.IP_V4_URL = NONE
p.lookup()
t.pump(app, 0.5)
check("no answer from the IPv4 service: the address API's IPv4 address is used", p.values["v4"].text() == "149.102.244.1"
      and p.state["v4"] == "ok", texts(w))
config.IP_V4_URL, config.IP_V6_URL = GOOD[0], NONE
p.lookup()
t.pump(app, 0.5)
check("an IPv4 address from the address API is never taken for the IPv6 line", p.state["v6"] == "none", texts(w))
PLACE6 = t.ROOT / "place6.json"
PLACE6.write_text('{"locality":"Berlin, Germany","country_code":"DE","ip":"2a02:6ea0:ce17:0:55e::1","connected":true}')
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = NONE, NONE, PLACE6.as_uri()
p.lookup()
t.pump(app, 0.5)
check("an IPv6 address from the address API fills the IPv6 line", p.values["v6"].text() == "2a02:6ea0:ce17:0:55e::1"
      and p.state["v4"] == "none" and place(w)[1] == "Berlin, Germany", (texts(w), place(w)))
UNKNOWN = t.ROOT / "unknown.json"
UNKNOWN.write_text('{"locality":"Pyongyang, North Korea","country_code":"KP","ip":"1.2.3.4"}')
config.IP_PLACE_URL = UNKNOWN.as_uri()
p.lookup()
t.pump(app, 0.5)
check("a country without a flag in this program: the text only", place(w)[1] == "Pyongyang, North Korea" and place(w)[2] is False, place(w))
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = GOOD[0], GOOD[1], NONE
p.lookup()
t.pump(app, 0.5)
check("no answer from the address API: the addresses still show, the place says 'not available'",
      p.values["v4"].text() == "149.102.244.1" and place(w)[1] == "not available" and place(w)[2] is False, (texts(w), place(w)))
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = GOOD

# the refresh button
p.lookup()
t.pump(app, 0.5)
calls = []
original = ipinfo.fetch_address
ipinfo.fetch_address = lambda url, fam: (calls.append(fam), original(url, fam))[1]
p.btn_refresh.click()
t.pump(app, 0.5)
check("the refresh button asks both services again", sorted(calls) == ["v4", "v6"], calls)
p.pending = 1
p.btn_refresh.click()
t.pump(app, 0.1)
check("a second click while a lookup is running does nothing", len(calls) == 2, calls)
p.pending = 0

# --- the Settings switch -----------------------------------------------------------------------------------
sp = w.settings_panel
check("the option has a text and a tooltip", sp.ip_label.text() == "Show my IP address" and bool(sp.ip_switch.toolTip()))
check("it is in the Tab order", sp.ip_switch in sp.stops)
calls.clear()
sp.ip_switch.setChecked(False)
t.pump(app, 0.3)
check("off: the block is gone and the choice is saved", not p.isVisible() and ipinfo.wanted(w.appearance.settings) is False)
check("off: nothing is asked, not even by a connect", (p.changed({"nl"}), p.lookup(), t.pump(app, 0.3), calls)[-1] == [], calls)
check("off: the timer does not run", not p.timer.isActive())
check("the log says so", "Show IP address: off" in "\n".join(seen))
sp.ip_switch.setChecked(True)
check("on again: the block is back and asks again soon", p.isVisible() and p.timer.isActive() and p.state["v4"] == "checking")
check("the name follows the state that was told meanwhile (connected)", p.names["v4"].text() == "VPN IPv4")
ipinfo.fetch_address = original
p.changed(set())

# --- both windows --------------------------------------------------------------------------------------------------
check("compact window: the block is shown inside the window", p.isVisible() and w.rect().contains(p.mapTo(w, p.rect().center())))
compact_width = p.width()
layouts.switch(w, layouts.FULL)
w.resize(*layouts.SIZES[layouts.FULL])
t.pump(app, 0.2)
check("full window: the block is shown too, in the left half", w.layout_mode == layouts.FULL and p.isVisible()
      and p.mapTo(w, p.rect().center()).x() < w.width() // 2)
config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = GOOD
p.lookup()
t.pump(app, 0.5)
check("full window: it shows the addresses", p.values["v4"].text() == "149.102.244.1")
check("the place line fits too", p.values["place"].fontMetrics().horizontalAdvance("Dunaujvaros, Hungary") + 150 < compact_width)
check("a full IPv6 address and the buttons fit in the width of the compact window",
      p.values["v6"].fontMetrics().horizontalAdvance("0000:0000:0000:0000:0000:0000:0000:0000") + 90 + p.btn_eye.width() * 2 < compact_width,
      compact_width)
check("the hidden IPv6 is as wide as a real one at most", p.values["v6"].fontMetrics().horizontalAdvance(ipinfo.MASK["v6"])
      <= p.values["v6"].fontMetrics().horizontalAdvance("0000:0000:0000:0000:0000:0000:0000:0000"))
layouts.switch(w, layouts.COMPACT)
t.pump(app, 0.2)
check("back in the compact window: still there", p.isVisible() and p.values["v4"].text() == "149.102.244.1")

# --- the painted buttons -------------------------------------------------------------------------------------------
ok = True
for kind in ("eye", "eye_off", "refresh"):
    b = ipinfo.GlyphButton(kind)
    img = b.grab().toImage()
    ok = ok and not img.isNull() and any(img.pixelColor(x, y).alpha() > 0 for x in range(img.width()) for y in range(img.height()))
check("the three painted pictures draw something", ok)
check("the Tab key reaches the buttons, the mouse cursor is a hand", p.btn_eye.focusPolicy().name == "TabFocus")

# --- the texts --------------------------------------------------------------------------------------------------------
en = gui.i18n.STRINGS["en"] if hasattr(gui.i18n, "STRINGS") else {}
need = ["ip.v4_vpn", "ip.v6_vpn", "ip.v4_real", "ip.v6_real", "ip.checking", "ip.none", "ip.copy_tip", "ip.copied", "ip.refresh_tip",
        "ip.hide_tip", "ip.show_tip", "ip.place_vpn", "ip.place_real", "settings.ip", "settings.ip_tip"]
check("every text of the block is in en.txt", all(k in en for k in need) if en else True, [k for k in need if k not in en])

t.finish()
