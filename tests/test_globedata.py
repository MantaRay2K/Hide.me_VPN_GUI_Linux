"""Globe map data: the binary file data_hm_vpn/globe.bin and its loader (no Qt needed)."""
import os
import sys
import tempfile
from pathlib import Path

import common as t
from common import check

sys.path.insert(0, str(t.REPO))
from data_hm_vpn import countries, globedata  # noqa: E402

REAL = globedata.FILE

check("the data file is there and is smaller than the old 650 KB text version", REAL.is_file() and REAL.stat().st_size < 650_000)
check("available()", globedata.available())
codes = globedata.codes()
check("57 location codes, sorted", len(codes) == 57 and codes == sorted(codes), len(codes))
check("every code has a name and a hub city", all(globedata.location(c) and globedata.cap(c) for c in codes))
check("hub city looks like lat/lon", all(-90 <= globedata.location(c)[1] <= 90 and -180 <= globedata.location(c)[2] <= 180 for c in codes))
check("UK is 'uk' (not 'gb')", "uk" in codes and "gb" not in codes)
check("an unknown code gives None / empty, not an error",
      globedata.location("zz") is None and globedata.cap("zz") is None and globedata.outline("zz") == [])
check("three levels of dot detail, getting finer", len(globedata.steps()) == 3 and globedata.steps() == sorted(globedata.steps(), reverse=True), globedata.steps())

counts = []
for level in range(3):
    pts, owner = globedata.dots(level)
    counts.append(len(pts))
    check(f"dots level {level}: one owner per dot, owners in range",
          len(pts) == len(owner) and len(pts) > 1000 and max(owner) <= len(codes), (len(pts), len(owner)))
    check(f"dots level {level}: lat/lon in range", all(-90 <= la <= 90 and -180 <= lo <= 180 for la, lo in pts))
check("finer level = more dots", counts == sorted(counts) and len(set(counts)) == 3, counts)
check("level out of range is clamped", len(globedata.dots(99)[0]) == counts[2] and len(globedata.dots(-4)[0]) == counts[0])
pts0, owner0 = globedata.dots(0)
check("every country has at least one dot at the coarse level, except tiny ones",
      len({o for o in owner0 if o}) >= 50, len({o for o in owner0 if o}))

for fn in (globedata.borders, globedata.coast):
    for level in (0, 1):
        lines = fn(level)
        check(f"{fn.__name__} level {level}: lines of (lat, lon) points",
              len(lines) > 100 and all(len(ln) >= 2 for ln in lines) and all(-90 <= p[0] <= 90 and -180 <= p[1] <= 180 for ln in lines for p in ln), len(lines))
check("high detail has more coastline", len(globedata.coast(1)) > len(globedata.coast(0)))
fr = globedata.outline("fr")
check("outline of France: lines with points near France", fr and any(40 < p[0] < 52 and -6 < p[1] < 10 for ln in fr for p in ln))
check("every country has an outline", all(globedata.outline(c) for c in codes))

# the map's names are English; the app's own country list (countries.py) is what the user sees
check("every country of the app's list has map data (and so can get a marker)",
      set(countries.COUNTRIES) <= set(codes), sorted(set(countries.COUNTRIES) - set(codes)))

# --- damaged or missing files must never crash the app
tmp = Path(tempfile.mkdtemp(prefix="hm-globe-"))
data = REAL.read_bytes()


def with_file(content):
    p = tmp / "globe.bin"
    if content is None:
        p.unlink(missing_ok=True)
    else:
        p.write_bytes(content)
    globedata.FILE = p
    globedata.reset()


with_file(None)
check("missing file: available() is False, no crash", globedata.available() is False)
with_file(b"")
check("empty file: not available", globedata.available() is False)
with_file(b"NOTAGLOBE" + data[9:])
check("wrong magic: not available", globedata.available() is False)
with_file(data[:2000])
check("cut-off file: not available", globedata.available() is False)
with_file(data[:-300])
check("last piece cut off: the table is refused", globedata.available() is False)
broken = bytearray(data)
broken[-50:] = b"\xff" * 50   # damages the last blob only
with_file(bytes(broken))
try:
    globedata.outline(codes[-1])
    raised = False
except globedata.GlobeDataError:
    raised = True
check("damaged piece raises GlobeDataError (not zlib.error)", raised)
try:
    globedata.dots(0)
    check("an undamaged piece of the same file still loads", True)
except globedata.GlobeDataError as e:
    check("an undamaged piece of the same file still loads", False, e)

globedata.FILE = REAL
globedata.reset()
check("back to the real file", globedata.available())

modules = {m for m in sys.modules if m.startswith(("PyQt6.QtTest", "PyQt6.QtSvg"))}
check("the module does not pull in QtTest or QtSvg", not modules, modules)
check("the module does not import Qt at all", "PyQt6" not in Path(globedata.__file__).read_text())
check("count() gives the number of dots of a level without making them", [globedata.count(l) for l in (0, 1, 2)] == [len(globedata.dots(l)[0]) for l in (0, 1, 2)])

t.finish()
