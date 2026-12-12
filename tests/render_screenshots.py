"""Re-render the README screenshots. Use via tests/render_screenshots.sh [output dir]."""
import sys
from pathlib import Path

import common as t

gui = t.load_gui()
out = Path(sys.argv[1]) if len(sys.argv) > 1 else t.REPO
from PyQt6.QtWidgets import QApplication

app = QApplication([])
app.setWindowIcon(gui.app_icon())
t.reset_fake_state(); t.set_active("pl"); t.set_enabled("pl")
w = gui.Window(); w.resize(460, 660); w.show()
w.log("$ start hide.me@pl.service (stopping other locations first)"); w.log("✓ Done")
w.refresh_state(force=True, select=True); w.select_code("pl")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
for mode, name in (("light", "screenshot.png"), ("dark", "screenshot-dark.png")):
    w.set_appearance(mode); app.processEvents(); app.processEvents()
    w.grab().save(str(out / name)); print("wrote", out / name)
