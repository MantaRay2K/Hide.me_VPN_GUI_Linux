"""Map data for the globe, read from data_hm_vpn/globe.bin (Natural Earth, public domain).

Only the small table at the start of the file is kept in memory; every piece (dots, borders, coastline,
country outlines) is read and unpacked when it is asked for. Nothing here imports Qt. If the file is
missing or broken, available() says False and the rest of the app can simply do without the globe.
"""
import json
import struct
import zlib
from array import array
from pathlib import Path

FILE = Path(__file__).with_name("globe.bin")
_MAGIC = b"HMGLOBE1"
_ENTRY = struct.Struct("<24sII")   # name, offset, length

_table = None   # name -> (offset, length)
_meta = None


class GlobeDataError(Exception):
    """The globe data file is missing or damaged."""


def reset():
    """Forget what was read (used by the tests after pointing FILE somewhere else)."""
    global _table, _meta
    _table = _meta = None


def _read_table():
    global _table
    if _table is not None:
        return _table
    try:
        with open(FILE, "rb") as f:
            head = f.read(12)
            if len(head) != 12 or head[:8] != _MAGIC:
                raise GlobeDataError("not a globe data file")
            (count,) = struct.unpack("<I", head[8:])
            if count > 5000:
                raise GlobeDataError("globe data table is too big")
            raw = f.read(_ENTRY.size * count)
            f.seek(0, 2)
            size = f.tell()
    except OSError as e:
        raise GlobeDataError(f"cannot read the globe data file: {e}") from e
    if len(raw) != _ENTRY.size * count:
        raise GlobeDataError("globe data table is cut off")
    table = {}
    for i in range(count):
        name, off, length = _ENTRY.unpack_from(raw, i * _ENTRY.size)
        if off + length > size:
            raise GlobeDataError("globe data is cut off")
        table[name.rstrip(b"\0").decode("ascii", "replace")] = (off, length)
    _table = table
    return table


def _raw(name):
    off, length = _read_table().get(name, (None, None))
    if off is None:
        raise GlobeDataError(f"globe data has no '{name}'")
    try:
        with open(FILE, "rb") as f:
            f.seek(off)
            blob = f.read(length)
        return zlib.decompress(blob)
    except (OSError, zlib.error) as e:
        raise GlobeDataError(f"cannot unpack '{name}': {e}") from e


def _get_meta():
    global _meta
    if _meta is None:
        try:
            m = json.loads(_raw("meta"))
            m["codes"], m["locations"], m["caps"], m["steps"]   # noqa: B018  (all four must be there)
        except (ValueError, KeyError, TypeError) as e:
            raise GlobeDataError(f"globe data has no usable table of countries: {e}") from e
        _meta = m
    return _meta


def available():
    """True if the data file can be read. Never raises."""
    try:
        _get_meta()
        return True
    except GlobeDataError:
        return False


def codes():
    """Location codes that have map data, sorted (an owner number n in dots() means codes()[n - 1])."""
    return list(_get_meta()["codes"])


def location(code):
    """(English name, lat, lon of the hub city) or None for a code the map does not know."""
    v = _get_meta()["locations"].get(code)
    return (v[0], v[1], v[2]) if v else None


def cap(code):
    """(lat, lon, radius in degrees) of the biggest piece of the country, or None."""
    v = _get_meta()["caps"].get(code)
    return (v[0], v[1], v[2]) if v else None


def steps():
    """Degrees between the dots of each level of detail (0 coarse .. 2 fine)."""
    return list(_get_meta()["steps"])


def _level(level, count):
    return max(0, min(count - 1, int(level)))


def dots(level=0):
    """-> (list of (lat, lon) in degrees, list of owner numbers). Owner 0 = other land, n = codes()[n - 1]."""
    level = _level(level, len(_get_meta()["steps"]))
    a = array("h")
    a.frombytes(_raw(f"dots{level}"))
    return [(a[i] / 100, a[i + 1] / 100) for i in range(0, len(a), 2)], list(_raw(f"owner{level}"))


def count(level=0):
    """How many dots a level of detail has (without making them)."""
    level = _level(level, len(_get_meta()["steps"]))
    return len(_raw(f"owner{level}"))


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
    """Country borders as a list of lines, each a list of (lat, lon). Level 0 = low detail, 1 = high."""
    return _lines(_raw(f"borders{_level(level, 2)}"))


def coast(level=0):
    """Coastline as a list of lines, each a list of (lat, lon). Level 0 = low detail, 1 = high."""
    return _lines(_raw(f"coast{_level(level, 2)}"))


def outline(code):
    """Outline of one country as a list of lines, each a list of (lat, lon); [] for an unknown code."""
    if f"o_{code}" not in _read_table():
        return []
    return _lines(_raw(f"o_{code}"))
