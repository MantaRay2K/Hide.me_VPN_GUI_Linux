"""The log file hideme-vpn-gui.log: always on, one line per event with date and time, never in the way."""
import os
import re
import sys
import tempfile
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, logfile  # noqa: E402
from data_hm_vpn.settings import app_settings  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

FILE = config.USER_DIR / "hideme-vpn-gui.log"
LINE = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}[+-]\d\d:\d\d (DEBUG|INFO|WARNING|ERROR|CRITICAL)\s+\S+\s+.*$")


def lines():
    return FILE.read_text(encoding="utf-8").splitlines() if FILE.exists() else []


def has(text, level=None, tag=None, after=0):
    """Is there a line with this text (and level / tag) after line number `after`?"""
    for line in lines()[after:]:
        if text in line and (level is None or f" {level} " in line) and (tag is None or f" {tag} " in line):
            return True
    return False


# --- a whole run of the program: main() from start to close --------------------------------------------------
check("the log file is named hideme-vpn-gui.log and sits next to settings.ini",
      logfile.path() == config.USER_DIR / "hideme-vpn-gui.log" and logfile.FILE_NAME == "hideme-vpn-gui.log")
check("no log exists before the program runs", not FILE.exists())
app_settings().setValue("splash", False)    # no splash screen: the window opens at once


class FakeApp(gui.QApplication):
    def exec(self):                          # a short "event loop", then quit like a user closing the window
        t.pump(self, 0.3)
        self.aboutToQuit.emit()
        return 0


gui.QApplication = FakeApp
t.set_active()
try:
    gui.main()
except SystemExit:
    pass
app = QApplication.instance()
text = FILE.read_text(encoding="utf-8")
check("every line starts with date, time (milliseconds, time zone) and a level", lines() and all(LINE.match(x) for x in lines()),
      [x for x in lines() if not LINE.match(x)][:3])
check("it says when the app started, with the version", f"hide.me VPN GUI v{gui.__version__} started" in text)
check("it says what runs it and where the data is",
      "Python " in text and "Settings and data folder: " + str(config.USER_DIR) in text and "Run from: " in text)
check("it says the main window was shown and what the settings are",
      has("Main window shown") and has("Language: en; appearance: system; splash screen: off; check for updates at start: off", tag="option"))
check("it says what favorites, marks and recent were at start",
      has("Favorites: none; Recent: none; discord: none; reddit: none", tag="marks"))
check("it says what the state was at start, and that the hide.me CLI program is installed",
      has("State at start: connected: none; starts at boot: none", tag="state") and has("hide.me CLI program: installed", tag="state"))
check("it says when the app closed (last line) and that hide.me keeps running",
      has("Closing the window. hide.me keeps running") and lines()[-1].endswith("hide.me VPN GUI closed " + "=" * 8))
check("a crash is written to the log (the error and where it happened), then reported as usual",
      sys.excepthook is not sys.__excepthook__)
mark = len(lines())
try:
    raise ValueError("boom for the test")
except ValueError:
    sys.excepthook(*sys.exc_info())
sys.excepthook = sys.__excepthook__
check("... with the whole traceback, as errors", has("Uncaught error:", "ERROR", "app", mark) and has("ValueError: boom for the test", "ERROR", None, mark)
      and has("Traceback (most recent call last)", "ERROR", None, mark))

# --- actions: start, switch, enable, stop, disable -----------------------------------------------------------------
w = gui.Window()
w.show()
t.pump(app, 0.2)
n = len(lines())
w.select_code("pl"); t.click(app, w, w.btn_start)
check("start: what was asked, the command (as in the log window), the result and the new state",
      has("Start requested: Poland (pl)", "INFO", "service", n) and has("$ start hide.me@pl.service", "INFO", "log", n)
      and has("✓ Done", "INFO", "log", n) and has("Finished with exit code 0: start hide.me@pl.service", "INFO", "service", n)
      and has("State changed: connected: Poland (pl); starts at boot: none", "INFO", "state", n), "\n".join(lines()[n:]))
check("start: the country goes to the Recent list", has("Recent list: Poland (pl) first (now: pl)", "INFO", "marks", n))
n = len(lines())
w.select_code("rs"); t.click(app, w, w.btn_start)
check("switch: it says which one is stopped first, and the new state",
      has("Start requested: Serbia (rs); stops first: Poland (pl)", None, "service", n)
      and has("State changed: connected: Serbia (rs)", None, "state", n))
n = len(lines())
w.select_code("pl"); t.click(app, w, w.btn_enable)
check("enable at boot: which country, and the new state",
      has("Enable at boot requested: Poland (pl)", None, "service", n) and has("starts at boot: Poland (pl)", None, "state", n), "\n".join(lines()[n:]))
n = len(lines())
w.select_code("rs"); t.click(app, w, w.btn_enable)
check("enable another: it says which one is disabled first",
      has("Enable at boot requested: Serbia (rs); disables first: Poland (pl)", None, "service", n) and has("starts at boot: Serbia (rs)", None, "state", n))
n = len(lines())
t.click(app, w, w.btn_stop)
check("stop: which one was connected, and the new state",
      has("Stop requested: connected: Serbia (rs)", None, "service", n) and has("State changed: connected: none; starts at boot: Serbia (rs)", None, "state", n))
n = len(lines())
t.click(app, w, w.btn_disable)
check("disable at boot: which country, and the new state",
      has("Disable at boot requested: starts at boot: Serbia (rs)", None, "service", n) and has("starts at boot: none", None, "state", n))
n = len(lines())
t.set_active("de"); w.refresh_state()
check("a change made outside the app is logged too", has("State changed: connected: Germany (de)", None, "state", n))

# --- failures are errors ----------------------------------------------------------------------------------------------
t.reset_fake_state(); n = len(lines())
t.flag("fail_start"); w.select_code("pl"); t.click(app, w, w.btn_start); t.flag("fail_start", False)
check("a failed start: errors, with the exit code, and the journal lines one by one",
      has("✗ Failed (exit code 1)", "ERROR", "log", n) and has("Finished with exit code 1", "ERROR", "service", n)
      and has("fake journal line", "INFO", "log", n) and has("last log lines", None, "log", n), "\n".join(lines()[n:]))
n = len(lines())
w.log("first line\nsecond line")
check("a log window text with several lines is written line by line, each with its own time",
      len(lines()[n:]) == 2 and lines()[n].endswith(" log      first line") and lines()[n + 1].endswith(" log      second line")
      and all(LINE.match(x) for x in lines()[n:]), "\n".join(lines()[n:]))

# --- the CLI program is missing ------------------------------------------------------------------------------------------
(t.UNITS / "hide.me@.service").unlink(); n = len(lines())
w.select_code("pl"); w.btn_start.click()
check("no hide.me CLI program: an error line and the warning window is noted",
      has("✗ The hide.me CLI program is not installed", "ERROR", "log", n) and has("hide.me CLI missing window opened", "INFO", "ui", n))
w.clipanel.dismiss()
(t.UNITS / "hide.me@.service").touch()

# --- options ------------------------------------------------------------------------------------------------------------------
n = len(lines())
w.apply_language("el"); w.apply_language("en")
w.set_appearance("dark"); w.set_appearance("system")
w.set_layout_start("full"); w.set_layout_start("last"); sp = w.settings_panel; sp.splash_switch.setChecked(True); sp.splash_switch.setChecked(False); sp.updates_switch.setChecked(True)
check("language, appearance and the two options are logged with the old and the new value",
      has("Language: en -> el (Ελληνικά)", None, "option", n) and has("Language: el -> en (English)", None, "option", n)
      and has("Appearance: system -> dark", None, "option", n) and has("Appearance: dark -> system", None, "option", n)
      and has("Window layout at start: last -> full", None, "option", n) and has("Window layout at start: full -> last", None, "option", n)
      and has("Splash screen at start: off", None, "option", n) and has("Check for updates at start: on", None, "option", n), "\n".join(lines()[n:]))

# --- favorites, Discord and Reddit marks, Recent --------------------------------------------------------------------------
n = len(lines())
w.toggle_mark("pl", "star"); w.toggle_mark("pl", "discord"); w.toggle_mark("pl", "reddit"); w.toggle_mark("pl", "discord")
check("favorite added, Discord and Reddit marks on and off",
      has("Favorite added: Poland (pl) (favorites now: pl)", None, "marks", n) and has("Discord mark on: Poland (pl)", None, "marks", n)
      and has("Reddit mark on: Poland (pl)", None, "marks", n) and has("Discord mark off: Poland (pl)", None, "marks", n), "\n".join(lines()[n:]))
for c in ("it", "de", "fr", "nl"):
    w.toggle_mark(c, "star")
n = len(lines())
w.toggle_mark("rs", "star")
check("a sixth favorite: the list is full", has("Favorites are full (5): asked which one Serbia (rs) should replace", None, "marks", n))
w.favfull.swap("pl")
check("... and which one was swapped out", has("Favorite swapped: Poland (pl) -> Serbia (rs) (favorites now: rs it de fr nl)", None, "marks", n), "\n".join(lines()[n:]))
n = len(lines())
w.toggle_mark("rs", "star")
check("favorite removed", has("Favorite removed: Serbia (rs) (favorites now: it de fr nl)", None, "marks", n))

# --- windows and the update check -----------------------------------------------------------------------------------------------
n = len(lines())
w.about.open(); w.about.dismiss(); w.updates.checker.start = lambda: w.updates.checker.done.emit("v99.0", "")
w.updates.open(); w.updates.dismiss()
check("opening the About and Update windows is logged, and so is the answer about updates",
      has("About window opened", None, "ui", n) and has("Update window opened", None, "ui", n)
      and has("Update check: v99.0 is available", None, "log", n))

# --- limits: the file never grows without end, and a problem with it never stops the app ------------------------------------
check("nothing goes to the terminal or to other loggers",
      logfile._get().propagate is False and len(logfile._get().handlers) == 1)
logfile.MAX_BYTES, old_max = 3000, logfile.MAX_BYTES
logfile.reset()
FILE.unlink()
for i in range(300):
    logfile.event("app", f"filling the log {i:04d} " + "x" * 60)
names = sorted(p.name for p in config.USER_DIR.glob("hideme-vpn-gui.log*"))
check("it is rolled over at the size limit and keeps 3 older files", names == ["hideme-vpn-gui.log", "hideme-vpn-gui.log.1", "hideme-vpn-gui.log.2",
                                                                              "hideme-vpn-gui.log.3"], names)
check("... and the current file stays small", FILE.stat().st_size <= 3000 + 200, FILE.stat().st_size)
logfile.MAX_BYTES = old_max
logfile.reset()
for p in config.USER_DIR.glob("hideme-vpn-gui.log*"):
    p.unlink()

blocker = Path(tempfile.mkdtemp(prefix="hm-log-")) / "file"
blocker.write_text("not a folder")
real_dir = config.USER_DIR
config.USER_DIR = blocker / "data"     # a folder that can never be made
logfile.reset()
try:
    logfile.event("app", "nobody can read this")
    w.log("the window still works")
    ok = True
except Exception as e:
    ok = False
check("a log file that cannot be written does not stop the app (the log window still works)",
      ok and "the window still works" in w.logw.toPlainText())
config.USER_DIR = real_dir
logfile.reset()
logfile.event("app", "back again")
check("... and it works again once the folder is fine", has("back again"))

t.finish()
