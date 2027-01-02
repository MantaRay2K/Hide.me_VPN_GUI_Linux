"""The documentation map (docs/MAP.md): every module and every test is listed, every area file exists."""
import os
import re

import common as t
from common import check

if "HIDEME_GUI" in os.environ:     # the docs are in the repo only, not in a built AppImage
    print("SKIP documentation map: another copy of the app is being tested")
else:
    docs = t.REPO / "docs"
    map_text = (docs / "MAP.md").read_text(encoding="utf-8")
    modules = sorted(p.name for p in (t.REPO / "data_hm_vpn").iterdir()
                     if p.is_file() and p.suffix in (".py", ".qml", ".bin"))
    missing = [m for m in modules if f"`{m}`" not in map_text]
    check("every module and data file of data_hm_vpn is in docs/MAP.md", modules and not missing, missing)
    tests = sorted(p.name for p in (t.REPO / "tests").glob("test_*.py"))
    missing = [m for m in tests if f"`{m}`" not in map_text]
    check("every test file is in docs/MAP.md", tests and not missing, missing)
    tools = sorted(f"tools/{p.name}" for p in (t.REPO / "tools").glob("*.py"))
    missing = [m for m in tools if f"`{m}`" not in map_text]
    check("every tool script is in docs/MAP.md", tools and not missing, missing)
    named = set(re.findall(r"`([a-z0-9_-]+\.md)` \(", map_text))
    on_disk = {p.name for p in (docs / "areas").glob("*.md")}
    check("every area file named in the map exists", named and named <= on_disk, sorted(named - on_disk))
    check("every area file is named in the map", on_disk <= named, sorted(on_disk - named))
    check("the archive exists", (docs / "ARCHIVE.md").is_file())
    road = (t.REPO / "roadmap.md").read_text(encoding="utf-8")
    check("roadmap.md keeps only open items (nothing ticked)", not re.search(r"^\s*- \[x\]", road, re.M))

t.finish()
