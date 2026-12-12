"""Flatpak mode: every host command must go through `flatpak-spawn --host`."""
import contextlib
import io
import os
from pathlib import Path

import common as t
from common import check

gui = t.load_gui(flatpak=True)
from PyQt6.QtWidgets import QApplication

app = QApplication([])
t.reset_fake_state()
w = gui.Window()


def pick(code):
    w.select_code(code)


pick("pl"); t.click(app, w, w.btn_start)
check("start works through flatpak-spawn", w.active == {"pl"}, w.active)
pick("de"); t.click(app, w, w.btn_start)
check("switching stops the old location", w.active == {"de"}, w.active)
pick("de"); t.click(app, w, w.btn_enable)
check("enable works", w.enabled == {"de"}, w.enabled)
pick("fr"); t.click(app, w, w.btn_enable)
check("enabling another disables the first", w.enabled == {"fr"}, w.enabled)
pick("fr"); t.click(app, w, w.btn_disable)
check("disable works", w.enabled == set())
pick("de"); t.click(app, w, w.btn_stop)
check("stop works", w.active == set())

calls = Path(os.environ["FAKE_SPAWN_LOG"]).read_text()
check("state is read on the host", "flatpak-spawn --host systemctl list-units" in calls)
check("boot state is read on the host", "flatpak-spawn --host find" in calls)
check("privileged commands use host pkexec", "flatpak-spawn --host pkexec" in calls)
check("sandbox never calls pkexec directly", all(
    line.startswith("flatpak-spawn --host") for line in calls.splitlines() if line.startswith(("flatpak-spawn", "pkexec"))))

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    gui.install_launcher()
check("--install is a no-op inside a Flatpak", "Not needed" in buf.getvalue(), buf.getvalue())
t.finish()
