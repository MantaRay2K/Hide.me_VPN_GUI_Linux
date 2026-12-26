"""Step 1 of 2 in making data_hm_vpn/globe.bin: builds globe_data.py (dots in 3 levels of detail, borders, coastline,
country outlines, hub cities) from Natural Earth (public domain). Developer tool only: needs shapely and numpy.

    python3 tools/make_data.py [folder with the Natural Earth GeoJSON files] [output file]

Defaults: the folder tools/ne/ and the file tools/globe_data.py. The files needed are ne_50m_admin_0_countries,
ne_110m_/ne_50m_admin_0_boundary_lines_land and ne_110m_/ne_50m_coastline (.geojson), from
github.com/nvkelso/natural-earth-vector, folder geojson. Step 2 is make_globe_bin.py.
Not in globe.bin: the city / state spots and the US node (data_hm_vpn/globenodes.py, plain Python)."""
import base64, json, math, struct, sys, zlib
from array import array
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import shape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))             # the repo root, to read the app's country names
from data_hm_vpn import countries as app_countries  # noqa: E402

NE = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "ne"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "globe_data.py"
LEVELS = [1.5, 0.75, 0.4]     # degrees between the dots, coarse to fine
CODES = "ae al ar at au bd be bg br ca ch cl co cz de dk eg es fi fr gr hk hr hu id ie is it jp kh kr lt lu ma md mx my nl no nz pe ph pl pt ro rs se sg sk th tr tw ua uk us vn za".split()
# the main hub city of each location: (lat, lon). Only used for the pins and the arcs.
CITY = dict(
    ae=(25.20, 55.27), al=(41.33, 19.82), ar=(-34.60, -58.38), at=(48.21, 16.37), au=(-33.87, 151.21), bd=(23.81, 90.41),
    be=(50.85, 4.35), bg=(42.70, 23.32), br=(-23.55, -46.63), ca=(43.65, -79.38), ch=(47.38, 8.54), cl=(-33.45, -70.67),
    co=(4.71, -74.07), cz=(50.08, 14.44), de=(50.11, 8.68), dk=(55.68, 12.57), eg=(30.04, 31.24), es=(40.42, -3.70),
    fi=(60.17, 24.94), fr=(48.86, 2.35), gr=(37.98, 23.73), hk=(22.32, 114.17), hr=(45.81, 15.98), hu=(47.50, 19.04),
    id=(-6.21, 106.85), ie=(53.35, -6.26), is_=(64.15, -21.94), it=(41.90, 12.50), jp=(35.68, 139.69), kh=(11.56, 104.92),
    kr=(37.57, 126.98), lt=(54.69, 25.28), lu=(49.61, 6.13), ma=(33.57, -7.59), md=(47.01, 28.86), mx=(19.43, -99.13), my=(3.14, 101.69),
    nl=(52.37, 4.90), no=(59.91, 10.75), nz=(-36.85, 174.76), pe=(-12.05, -77.04), ph=(14.60, 120.98), pl=(52.23, 21.01),
    pt=(38.72, -9.14), ro=(44.43, 26.10), rs=(44.79, 20.45), se=(59.33, 18.07), sg=(1.35, 103.82),
    sk=(48.15, 17.11), th=(13.76, 100.50), tr=(41.01, 28.98), tw=(25.03, 121.57), ua=(50.45, 30.52), uk=(51.51, -0.13),
    us=(40.71, -74.01), vn=(21.03, 105.85), za=(-26.20, 28.05))
CITY["is"] = CITY.pop("is_")
assert sorted(CITY) == sorted(CODES), set(CODES) ^ set(CITY)


def ne_code(c):
    return "GB" if c == "uk" else c.upper()


def pack_lines(lines):
    out = bytearray()
    for ln in lines:
        out += struct.pack("<H", len(ln))
        out += array("h", [v for lon, lat in ln for v in (round(lon * 100), round(lat * 100))]).tobytes()
    return bytes(out)


def b64(raw):
    return base64.b64encode(zlib.compress(raw, 9)).decode()


def lines_of(geom, tol):
    geoms_ = [geom] if geom.geom_type == "LineString" else list(geom.geoms)
    out = []
    for g in geoms_:
        g = g.simplify(tol, preserve_topology=False)
        pts = list(g.coords)
        if len(pts) >= 2:
            out.append(pts)
    return out


def chunk(lines, size=24):
    """Cut long lines into short pieces (sharing one point) so the demo can skip the pieces that are out of view."""
    out = []
    for ln in lines:
        for i in range(0, len(ln) - 1, size - 1):
            piece = ln[i:i + size]
            if len(piece) >= 2:
                out.append(piece)
    return out


# ---- countries
feats = json.load(open(NE / "ne_50m_admin_0_countries.geojson"))["features"]
geoms, owner = [], []
for f in feats:
    p = f["properties"]
    iso = (p.get("ISO_A2_EH") or p.get("ISO_A2") or "").upper()
    if iso == "AQ" or p["NAME"] == "Antarctica":
        continue
    geoms.append(shape(f["geometry"]))
    owner.append(iso)
want = {ne_code(c): i + 1 for i, c in enumerate(CODES)}          # index 0 = other land


def make_level(step):
    px, py = [], []
    for i in range(int(180 / step)):
        lat = -90 + step / 2 + i * step
        n = max(1, round(360 * math.cos(math.radians(lat)) / step))
        lons = -180 + (np.arange(n) + 0.5 * (i % 2)) * 360 / n
        px.extend(lons.tolist())
        py.extend([lat] * n)
    xs, ys = np.array(px), np.array(py)
    own = np.full(len(xs), -1, dtype=np.int16)                   # -1 = sea
    for g, iso in zip(geoms, owner):
        x0, y0, x1, y1 = g.bounds
        cand = np.nonzero((xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1))[0]
        if not len(cand):
            continue
        idxs = cand[shapely.contains_xy(g, xs[cand], ys[cand])]
        if iso in want:
            own[idxs] = want[iso]
        else:
            own[idxs[own[idxs] == -1]] = 0
    keep = own >= 0
    return ys[keep], xs[keep], own[keep]


dot_blobs = []
for lvl, step in enumerate(LEVELS):
    lat, lon, own = make_level(step)
    dots = array("h")
    for la, lo in zip(lat, lon):
        dots.extend([round(float(la) * 100), round(float(lo) * 100)])
    dot_blobs.append((b64(dots.tobytes()), b64(bytes(own.astype(np.uint8).tolist()))))
    per = {c: int(np.sum(own == want[ne_code(c)])) for c in CODES}
    print(f"level {lvl} step {step}: land dots {len(lat)}; locations with 0 dots: {[c for c, n in per.items() if n == 0]}", flush=True)


def load_lines(name, tol):
    d = json.load(open(NE / name))
    out = []
    for f in d["features"]:
        out += lines_of(shape(f["geometry"]), tol)
    return chunk(out)


borders110 = load_lines("ne_110m_admin_0_boundary_lines_land.geojson", 0.04)
coast110 = load_lines("ne_110m_coastline.geojson", 0.06)
borders50 = load_lines("ne_50m_admin_0_boundary_lines_land.geojson", 0.015)
coast50 = load_lines("ne_50m_coastline.geojson", 0.02)
outlines = {}
for c in CODES:
    rings = []
    for g, iso in zip(geoms, owner):
        if iso == ne_code(c):
            parts = [g] if g.geom_type == "Polygon" else list(g.geoms)
            for part in parts:
                if part.area < 0.004 and c not in ("sg", "hk", "lu", "is", "nz"):
                    continue
                s_ = part.exterior.simplify(0.02, preserve_topology=False)
                if len(s_.coords) >= 3:
                    rings.append(list(s_.coords))
    outlines[c] = chunk(rings, 40)
for name, v in (("borders110", borders110), ("coast110", coast110), ("borders50", borders50), ("coast50", coast50)):
    print(name, len(v), "pieces", sum(map(len, v)), "points")
print("outline points", sum(len(r) for rs in outlines.values() for r in rs))

def _unit(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo))


caps = {}                      # the biggest piece of each country as a cap on the globe: (lat, lon, radius in degrees)
for c in CODES:
    best = None
    for g, iso in zip(geoms, owner):
        if iso == ne_code(c):
            for part in ([g] if g.geom_type == "Polygon" else list(g.geoms)):
                if best is None or part.area > best.area:
                    best = part
    cen = best.centroid
    cv = _unit(cen.y, cen.x)
    r = max(math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(cv, _unit(y, x))))))) for x, y in best.exterior.coords)
    caps[c] = (round(cen.y, 2), round(cen.x, 2), round(r, 2))

names = {c: app_countries.english_name(c) for c in CODES}
loc = {c: (names[c], CITY[c][0], CITY[c][1]) for c in CODES}

DECODER = '''

def _raw(text):
    return zlib.decompress(base64.b64decode(text))


def dots(level=0):
    """-> (list of (lat, lon) in degrees, list of owner indexes) for a level of detail: 0 coarse .. 2 fine"""
    a = array("h")
    a.frombytes(_raw(_DOTS[level][0]))
    return [(a[i] / 100, a[i + 1] / 100) for i in range(0, len(a), 2)], list(_raw(_DOTS[level][1]))


def _lines(raw):
    out, pos = [], 0
    while pos < len(raw):
        (n,) = struct.unpack_from("<H", raw, pos)
        pos += 2
        a = array("h")
        a.frombytes(raw[pos:pos + 4 * n])
        pos += 4 * n
        out.append([(a[i + 1] / 100, a[i] / 100) for i in range(0, len(a), 2)])   # (lat, lon)
    return out


def borders(level=0):
    return _lines(_raw(_BORDERS[level]))


def coast(level=0):
    return _lines(_raw(_COAST[level]))


def outline(code):
    return _lines(_raw(_OUTLINES[code]))
'''
text = "\n".join([
    '"""Globe data made by make_data.py from Natural Earth (public domain). Do not edit by hand."""',
    "import base64",
    "import struct",
    "import zlib",
    "from array import array",
    "",
    f"CODES = {CODES!r}",
    f"LOCATIONS = {loc!r}   # code -> (English name, hub city lat, lon)",
    f"STEPS = {LEVELS!r}   # degrees between the dots of each level of detail",
    f"CAPS = {caps!r}   # code -> (lat, lon, radius in degrees) of the biggest piece of the country",
    "_DOTS = [" + ", ".join(f"({d!r}, {o!r})" for d, o in dot_blobs) + "]   # (dots, owners); owner 0 = other land, n = CODES[n - 1]",
    f"_BORDERS = [{b64(pack_lines(borders110))!r}, {b64(pack_lines(borders50))!r}]   # low and high detail",
    f"_COAST = [{b64(pack_lines(coast110))!r}, {b64(pack_lines(coast50))!r}]",
    "_OUTLINES = {" + ", ".join(repr(c) + ": " + repr(b64(pack_lines(r))) for c, r in outlines.items()) + "}",
    DECODER])
OUT.write_text(text, encoding="utf-8")
print(OUT, OUT.stat().st_size // 1024, "KB")
