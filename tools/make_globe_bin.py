"""Step 2 of 2 in making data_hm_vpn/globe.bin: turns globe_data.py (from make_data.py) into the app's binary file.
Developer tool only (not part of the app; no extra packages needed).

    python3 tools/make_globe_bin.py [globe_data.py] [globe.bin]

Defaults: tools/globe_data.py in, data_hm_vpn/globe.bin out. The city / state spots and the US node are not in this file
(they are plain Python in data_hm_vpn/globenodes.py).
File layout: b"HMGLOBE1", u32 count, then count entries (24-byte name, u32 offset, u32 length), then the zlib blobs."""
import base64
import importlib.util
import json
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = sys.argv[1] if len(sys.argv) > 1 else str(HERE / "globe_data.py")
dst = sys.argv[2] if len(sys.argv) > 2 else str(HERE.parent / "data_hm_vpn" / "globe.bin")
spec = importlib.util.spec_from_file_location("globe_data_src", src)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

sections = {}
meta = {
    "codes": g.CODES,
    "locations": {c: [n, la, lo] for c, (n, la, lo) in g.LOCATIONS.items()},
    "caps": {c: list(v) for c, v in g.CAPS.items()},
    "steps": g.STEPS,
}
sections["meta"] = zlib.compress(json.dumps(meta, separators=(",", ":")).encode(), 9)
for i, (d, o) in enumerate(g._DOTS):
    sections[f"dots{i}"] = base64.b64decode(d)
    sections[f"owner{i}"] = base64.b64decode(o)
for i, b in enumerate(g._BORDERS):
    sections[f"borders{i}"] = base64.b64decode(b)
for i, b in enumerate(g._COAST):
    sections[f"coast{i}"] = base64.b64decode(b)
for code, b in g._OUTLINES.items():
    sections[f"o_{code}"] = base64.b64decode(b)

entry = struct.Struct("<24sII")
pos = 8 + 4 + entry.size * len(sections)
table, blobs = [], []
for name, blob in sections.items():
    assert len(name) <= 24
    table.append(entry.pack(name.encode("ascii"), pos, len(blob)))
    blobs.append(blob)
    pos += len(blob)
with open(dst, "wb") as f:
    f.write(b"HMGLOBE1" + struct.pack("<I", len(sections)) + b"".join(table) + b"".join(blobs))
print(dst, pos, "bytes,", len(sections), "sections")
