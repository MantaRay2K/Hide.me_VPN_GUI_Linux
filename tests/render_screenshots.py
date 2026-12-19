"""Re-render the README screenshots. Use via tests/render_screenshots.sh [output dir]."""
import json
import sys
from pathlib import Path

import common as t

gui = t.load_gui()
out = Path(sys.argv[1]) if len(sys.argv) > 1 else t.REPO
from PyQt6.QtWidgets import QApplication

app = QApplication([])
app.setWindowIcon(gui.app_icon())
t.reset_fake_state(); t.set_active("rs"); t.set_enabled("pl")
(gui.config.USER_DIR / "marks.json").write_text(json.dumps({"version": 1, "favorites": ["rs", "pl", "de"],
    "tags": {"rs": ["discord", "reddit"], "pl": ["reddit"], "de": ["discord"]}}), encoding="utf-8")
gui.settings.app_settings().setValue("recent", "rs pl de")
w = gui.Window(); w.resize(460, 700); w.show()
w.log("$ systemctl start hide.me@rs.service"); w.log("✓ Done")
w.refresh_state(force=True, select=True); w.select_code("rs")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
t.pump(app, 2.5)   # the hide.me CLI line shows "Checking ..." for 2 s: wait until it says "Installed"
for mode, name in (("light", "screenshot.png"), ("dark", "screenshot-dark.png")):
    w.set_appearance(mode); app.processEvents(); app.processEvents()
    w.grab().save(str(out / name)); print("wrote", out / name)
