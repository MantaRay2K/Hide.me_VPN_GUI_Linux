"""Re-render the README screenshots. Use via tests/render_screenshots.sh [output dir].
Makes three pictures with fake data (connected to Serbia, Poland starts at boot):
  screenshot.png, screenshot-dark.png   the compact window, light and dark
  screenshot-full-dark.png              the full window with the globe, dark"""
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
settings = gui.settings.app_settings()
settings.setValue("recent", "rs pl de")
settings.setValue("globe/home", "ca")      # the arc on the globe starts in Canada, whatever this computer's language is
# The IP block and the map get fake answers from files (documentation addresses 203.0.113.x and 2001:db8::, a made-up provider):
# the screenshots show Serbia as the exit, and no real address of anybody.
(t.ROOT / "shot_v4.txt").write_text("203.0.113.42\n")
(t.ROOT / "shot_v6.txt").write_text("2001:db8:7a3::42")
(t.ROOT / "shot_place.json").write_text('{"locality":"Belgrade, Serbia","country_code":"RS","lat":44.8125,"long":20.4612,'
                                        '"ip":"203.0.113.42","isp":"Example Network Ltd","connected":true}')
gui.config.IP_V4_URL, gui.config.IP_V6_URL = (t.ROOT / "shot_v4.txt").as_uri(), (t.ROOT / "shot_v6.txt").as_uri()
gui.config.IP_PLACE_URL = (t.ROOT / "shot_place.json").as_uri()
w = gui.Window(); w.resize(500, 700); w.show()
w.log("$ systemctl start hide.me@rs.service"); w.log("✓ Done")
w.refresh_state(force=True, select=True); w.select_code("rs")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
t.pump(app, 2.5)   # the Hide.me CLI line shows "Checking ..." for 2 s: wait until it says "Installed"


def save(name):
    app.processEvents(); app.processEvents()
    w.grab().save(str(out / name)); print("wrote", out / name)


for mode, name in (("light", "screenshot.png"), ("dark", "screenshot-dark.png")):
    w.set_appearance(mode); save(name)

# the full window, dark: the same list on the left, the globe with the finished arc on the right
gui.layouts.switch(w, gui.layouts.FULL)
t.pump(app, 0.5)
w.resize(*gui.layouts.SIZES[gui.layouts.FULL])     # the offscreen test screen is narrow and leaves the window at 920: make it the real first size, 1000x700
t.pump(app, 0.5)
w.refresh_state(force=True, select=True); w.select_code("rs")
w.listw.scrollToItem(w.listw.currentItem(), w.listw.ScrollHint.PositionAtCenter)
view = w.globe_panel.view
for _ in range(200):          # let the arc and the zoom finish (no waiting for real time)
    view.advance(0.05)
t.pump(app, 0.3)
save("screenshot-full-dark.png")
