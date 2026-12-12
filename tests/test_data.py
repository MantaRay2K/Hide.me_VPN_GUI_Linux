"""Country data, embedded flags, and version consistency across the repo files."""
import os

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication

app = QApplication([])
check("57 countries", len(gui.COUNTRIES) == 57, len(gui.COUNTRIES))
check("every code is a valid unit-name suffix", all(gui.CODE_RE.match(c) for c in gui.COUNTRIES))
check("UK uses hide.me's 'uk' code (not 'gb')", "uk" in gui.COUNTRIES and "gb" not in gui.COUNTRIES)
check("country names are unique", len(set(gui.COUNTRIES.values())) == len(gui.COUNTRIES))
check("every country has an embedded flag", set(gui.COUNTRIES) <= set(gui.FLAG_PNG_B64))
check("no orphan flags", set(gui.FLAG_PNG_B64) <= set(gui.COUNTRIES))
bad = [c for c in gui.COUNTRIES if gui.flag_pixmap(c) is None or gui.flag_pixmap(c).isNull()]
check("every flag image decodes", not bad, bad)
check("unknown code has no image (emoji fallback)", gui.flag_pixmap("zz") is None)
check("UK flag emoji fallback maps to GB", gui.flag_emoji("uk") == "🇬🇧")
check("flag find_codes understands hide.me hostnames",
      gui.find_codes({"a": ["au-v4.hideservers.net", {"h": "free-uk-v4.hideservers.net"}, "zurich-v4.hideservers.net"]}) == {"au", "uk"})

if "HIDEME_GUI" not in os.environ:   # only meaningful for the repo copy
    v = gui.__version__
    readme = (t.REPO / "README.md").read_text(encoding="utf-8")
    changelog = (t.REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    check(f"README header says Version {v}", f"**Version {v}**" in readme)
    check(f"README uses the v{v} AppImage name", f"hideme-vpn-gui-{v}-x86_64.AppImage" in readme)
    check(f"CHANGELOG has a {v} entry", f"## {v}" in changelog)
t.finish()
