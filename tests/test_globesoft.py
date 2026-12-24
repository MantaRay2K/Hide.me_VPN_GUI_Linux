"""The software globe (QPainter only) and its saved options: globecfg.py, globelook.py, globesoft.py."""
import random
import sys
import tempfile
from pathlib import Path

import common as t
from common import check

sys.path.insert(0, str(t.REPO))
from PyQt6.QtCore import QPointF, QSettings  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import globecfg, globedata, globesoft  # noqa: E402

app = QApplication.instance() or QApplication([])
tmp = Path(tempfile.mkdtemp(prefix="hm-globecfg-"))


def ini(name="s.ini"):
    return QSettings(str(tmp / name), QSettings.Format.IniFormat)


# ---------------------------------------------------------------- the options (globecfg)
D = globecfg.defaults()
check("defaults: dot detail Low, borders on, coastline on, marker size 1.5, show speed off",
      D["detail_max"] == 0 and D["borders"] is True and D["coast"] is True and D["marker_size"] == 1.5 and D["fps"] is False, D)
check("defaults() gives a copy", globecfg.defaults() is not globecfg.DEFAULTS and globecfg.defaults() == D)
check("defaults: the idle spin is slow (3 degrees a second)", D["spin"] == 3.0, D["spin"])
check("every limit belongs to a number option", all(k in D and isinstance(D[k], (int, float)) and not isinstance(D[k], bool) for k in globecfg.LIMITS))
check("every default is inside its limits", all(globecfg.LIMITS[k][0] <= D[k] <= globecfg.LIMITS[k][1] for k in globecfg.LIMITS))

c = globecfg.clean
check("clean: text from an ini file becomes bool/float/int", c("borders", "false") is False and c("borders", "true") is True
      and c("tilt", "30") == 30.0 and c("detail_max", "2") == 2)
check("clean: numbers are kept inside their limits", c("tilt", 999) == 60.0 and c("tilt", -5) == 0.0 and c("detail_max", 7) == 2 and c("detail_max", -1) == 0)
check("clean: rubbish gives the default", c("tilt", "abc") == D["tilt"] and c("detail_max", "x") == 0 and c("tilt", float("nan")) == D["tilt"]
      and c("tilt", None) == D["tilt"])
check("clean: colors", c("c_land", "#AABBCC") == "#aabbcc" and c("c_land", "red") is None and c("c_land", "") is None and c("c_land", None) is None
      and c("arc_custom_a", "#12345") == D["arc_custom_a"] and c("arc_custom_a", "#123456") == "#123456")

s = ini()
check("a fresh file gives the defaults", globecfg.load(s) == D)
mine = dict(D, marker_size=2.0, borders=False, c_land="#102030", detail_max=2, arc_preset="Fire")
globecfg.save(s, mine)
s.sync()
text = (tmp / "s.ini").read_text()
check("only options that differ from the defaults are written", all(k in text for k in ("marker_size", "borders", "c_land", "detail_max", "arc_preset"))
      and "tilt" not in text and "glow" not in text, text)
check("saved options come back the same", globecfg.load(ini()) == mine)
bad = ini("bad.ini")
bad.beginGroup("globe")
bad.setValue("tilt", "banana")
bad.setValue("detail_max", "99")
bad.setValue("c_land", "nonsense")
bad.setValue("who_knows", "1")
bad.endGroup()
got = globecfg.load(bad)
check("a damaged settings file never breaks loading", got["tilt"] == D["tilt"] and got["detail_max"] == 2 and got["c_land"] is None and "who_knows" not in got)
back = globecfg.reset(s, ["marker_size", "borders"])
check("reset of some options leaves the others", back["marker_size"] == 1.5 and back["borders"] is True and back["c_land"] == "#102030")
check("reset of all options", globecfg.reset(s) == D)

# ---------------------------------------------------------------- the globe
check("data is there", globedata.available())
v = globesoft.GlobeView()
v.resize(560, 480)
v.show()
check("made without any dot level (they are made when needed)", all(x is None for x in v._levels))
img0 = v.grab().toImage()
check("a picture of the right size", (img0.width(), img0.height()) == (560, 480))
check("only the Low dots were made", [x is not None for x in v._levels] == [True, False, False])
check("the picture is not empty", len({img0.pixel(x, y) for x in range(0, 560, 20) for y in range(0, 480, 20)}) > 20)
check("Low detail has the coarse number of dots", len(v.level(0).vec) == len(globedata.dots(0)[0]))
state = random.getstate()
globesoft.GlobeView().deleteLater()
check("making a globe leaves the app's random numbers untouched", random.getstate() == state)
check("starts with the options of the app", v.cfg == D)
check("home and exit are real locations", v.home in v.codes and v.exit in v.codes)

# unknown or bad values never break it
before = (v.home, v.exit)
v.set_home("zz"); v.set_exit("zz"); v.connect_("zz")
check("an unknown code is ignored", (v.home, v.exit) == before and v.state == "idle")
v.set_option("tilt", 500)
v.set_option("nonsense", 1)
check("set_option cleans the value and ignores unknown names", v.cfg["tilt"] == 60.0 and "nonsense" not in v.cfg)
v.set_option("tilt", D["tilt"])
v.set_options({"glow": "0.3", "marker_size": 99, "bogus": 1})
check("set_options: many at once, cleaned", v.cfg["glow"] == 0.3 and v.cfg["marker_size"] == 3.0 and "bogus" not in v.cfg)
v.set_options(D)

# connect -> connected -> disconnect
sig = []
v.state_changed.connect(sig.append)
v.set_home("rs")
v.set_exit("us")
check("exit is chosen but nothing connects by itself", v.exit == "us" and v.state == "idle" and sig == [])
v.connect_()
check("connect_ starts connecting", v.state == "connecting" and sig == ["connecting"])
seen_progress = []
for _ in range(120):
    v.advance(0.05)
    seen_progress.append(v.progress)
check("the arc grows to the end and the state becomes connected", v.state == "connected" and v.progress == 1.0 and sig == ["connecting", "connected"], (v.state, v.progress, sig))
check("the arc grew step by step", seen_progress == sorted(seen_progress) and 0 < seen_progress[10] < 1)
img1 = v.grab().toImage()
diff = sum(1 for x in range(0, 560, 4) for y in range(0, 480, 4) if img0.pixel(x, y) != img1.pixel(x, y))
check("the connected picture differs from the idle one (arc, markers, zoom)", diff > 300, diff)
v.set_exit("de")     # switching while connected: the old arc goes first, then the new one comes
for _ in range(400):
    v.advance(0.05)
check("switching the exit while connected ends connected to the new exit", v.state == "connected" and v.exit == "de" and "disconnecting" in sig and sig.count("connected") == 2, sig)
v.disconnect_()
for _ in range(200):
    v.advance(0.05)
check("disconnect_ ends idle", v.state == "idle" and sig[-2:] == ["disconnecting", "idle"], sig)
check("while idle it keeps turning slowly (spin), on a 30 frames a second timer", v.timer.isActive() and v.cfg["spin"] > 0)
v.set_option("spin", 0)
v.advance(0.05)
check("with spin off an idle globe stops its timer (no CPU)", not v.timer.isActive())
v.wake()
v.tick()
check("a tick with nothing moving stops the timer again", not v.timer.isActive())
v.set_option("spin", D["spin"])
v.connect_()
v.tick()
check("while the arc grows the timer runs at 60 frames a second", v.timer.isActive() and v.timer.interval() == 16, v.timer.interval())
for _ in range(80):
    v.advance(0.05)
v.tick()
check("connected: only the slow pulse, 30 frames a second", v.state == "connected" and v.timer.interval() == 33, (v.state, v.timer.interval()))
v.hide()
check("a hidden globe does not run at all", not v.timer.isActive())
v.connect_()
v.show()
check("shown again it runs again", v.timer.isActive())
v.disconnect_()
for _ in range(200):
    v.advance(0.05)

# looks
v.cam = None; v.pan = (0.0, 0.0); v.zoom = 1.0
dark = v.grab().toImage()
v.set_option("light", True)
light = v.grab().toImage()
cx, cy, R = v.geom()
lum = lambda im: sum(im.pixelColor(int(cx + dx), int(cy + dy)).lightness() for dx in (-40, 0, 40) for dy in (-40, 0, 40))
check("light look is lighter than the dark look", lum(light) > lum(dark) + 200, (lum(light), lum(dark)))
v.set_option("light", False)
v.set_option("borders", False)
v.set_option("coast", False)
v.set_option("pins", False)
v.set_option("labels", False)
nolines = v.grab().toImage()
check("options for borders, coastline, pins and names redraw", nolines != dark)
v.set_options(D)

# picking a country
ok, bad_pick = [], []
for code in ("fr", "de", "us", "br", "au", "jp", "eg", "pl", "za"):
    lat, lon, _r = globedata.cap(code)
    v.lat0, v.lon0 = lat, lon
    cx, cy, R = v.geom()
    (ok if v.pick(QPointF(cx, cy)) == code else bad_pick).append(code)
check("clicking the middle of a country gives that country", not bad_pick, bad_pick)
check("clicking in space gives nothing", v.pick(QPointF(2, 2)) in ("", None))

# more detail only when zoomed in and allowed
v.set_option("detail_max", 2)
v.zoom = 6.0
v.grab()
check("High detail is made only after zooming in with High allowed", v._levels[2] is not None and len(v.level(2).vec) == len(globedata.dots(2)[0]))
v.set_option("detail_max", 0)
check("Low detail only: never more than allowed", v.dot_level() == 0)

# city / state nodes and the general US node (globenodes.py)
from data_hm_vpn import countries, globenodes  # noqa: E402

check("every city server has a spot, and nothing else is in the table", set(globenodes.CITY_POINTS) == set(countries.CITY_NAMES))
check("every spot is a real latitude and longitude", all(-90 <= la <= 90 and -180 <= lo <= 180 for la, lo in globenodes.CITY_POINTS.values()))
nv = globesoft.GlobeView()
check("the globe has a place for every country and every city, with its English name",
      all(c in nv.loc for c in nv.codes) and all(c in nv.loc and nv.loc[c][0] == countries.english_name(c) for c in countries.CITY_NAMES))
check("countries stay the only ones in codes() and in the names option", nv.codes == globedata.codes() and not set(nv.codes) & set(countries.CITY_NAMES))
check("a city can be the exit; its country lights up, the marker is on the city",
      (nv.set_exit("miami"), nv.exit == "miami", nv.node_vec["miami"] != nv.node_vec["us"], 2 in nv.cats(0))[1:] == (True, True, True))
us = codes_us = [i for i, c in enumerate(nv.codes) if c == "us"][0] + 1
lit = {nv.level(0).owner[i] for i, k in enumerate(nv.cats(0)) if k == 2}
check("only the dots of the country of the city are the exit", lit == {us}, lit)
nv.connect_("miami")
nv.advance(30)
check("the arc and the connection work with a city (connected, arc has points)", nv.state == "connected" and len(nv.make_arc()) > 10, nv.state)
nv.grab()
nv.disconnect_()
nv.advance(30)
check("and it disconnects again", nv.state == "idle")
check("a city is never in test mode's picking by accident: picking a country pin gives a code the globe knows", nv.pick(QPointF(-1, -1)) in ("", None))
here = globenodes.COUNTRY_POINTS["us"]
cities_us = [globenodes.CITY_POINTS[c] for c in countries.cities_of("us")]
check("the general US node is the middle of the mainland (not New York, not Alaska)",
      nv.loc["us"][1:] == here and 38 < here[0] < 43 and -102 < here[1] < -96, nv.loc["us"])
check("and it keeps at least 4.5 degrees from every state node",
      min(globenodes.degrees_between(here, p) for p in cities_us) >= globenodes.MIN_GAP, min(globenodes.degrees_between(here, p) for p in cities_us))
check("the node is inside the mainland: the nearest land dot owner there is the US", nv.owner_at(globesoft.unit(*here)) == "us")
check("pins: places on the same spot are drawn once, and a country wins over its city",
      "us" in nv.pin_vec and "miami" in nv.pin_vec and "paris" not in nv.pin_vec and "fr" in nv.pin_vec and "amsterdam1" not in nv.pin_vec and "berlin" in nv.pin_vec)
check("every country has a pin", all(c in nv.pin_vec for c in nv.codes))
nv.deleteLater()

# not Qt test / Qt svg, not the prototype
mods = {m for m in sys.modules if m.startswith(("PyQt6.QtTest", "PyQt6.QtSvg"))}
check("no QtTest or QtSvg", not mods, mods)
for name in ("globecfg", "globelook", "globesoft"):
    src = (t.REPO / "data_hm_vpn" / f"{name}.py").read_text()
    check(f"{name}.py does not need the prototype's globe_data", "import globe_data" not in src)
check("globecfg.py has no Qt in it", "PyQt6" not in (t.REPO / "data_hm_vpn" / "globecfg.py").read_text())
t.finish()
