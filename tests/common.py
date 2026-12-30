"""Shared helpers for the test suite (see tests/README.md)."""
import importlib.machinery
import importlib.util
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = Path(os.environ.get("HIDEME_GUI", REPO / "hideme-vpn-gui.py"))
ROOT = Path(os.environ["FAKE_ROOT"])      # all of these are set by tests/env.sh
STATE = Path(os.environ["FAKE_STATE"])
UNITS = Path(os.environ["FAKE_UNITS"])
WANTS = UNITS / "multi-user.target.wants"
_count = {"pass": 0, "fail": 0}


_USER_DIR = __import__("pathlib").Path(__import__("tempfile").mkdtemp(prefix="hm-user-"))


def load_gui():
    """Import the app script as a module, pointed at the fake unit directory."""
    loader = importlib.machinery.SourceFileLoader("hideme_gui", str(SCRIPT))
    spec = importlib.util.spec_from_loader("hideme_gui", loader)
    gui = importlib.util.module_from_spec(spec)
    loader.exec_module(gui)
    gui.config.UNIT_DIR = UNITS
    gui.clicheck.SYSTEM_UNIT_DIRS = ()   # the hide.me CLI check never looks at the real /usr
    gui.config.USER_DIR = _USER_DIR  # never read or write the real settings
    gui.config.CACHE_FILE = _USER_DIR / "locations.json"
    gui.config.LATEST_URL = (_USER_DIR / "no-network").as_uri()  # tests never ask the real GitHub
    gui.config.OSM_TILE_URL = "file://" + str(_USER_DIR / "no-tiles") + "/{z}/{x}/{y}.png"   # nor OpenStreetMap (tests make their own tile files)
    gui.config.IP_V4_URL = gui.config.IP_V6_URL = gui.config.IP_PLACE_URL = (_USER_DIR / "no-network").as_uri()   # nor the address service (tests point them at files)
    return gui


def check(label, cond, detail=""):
    ok = bool(cond)
    _count["pass" if ok else "fail"] += 1
    print(("PASS " if ok else "FAIL ") + label + ("" if ok or not detail else f"   -> {detail}"))
    return ok


def finish():
    print(f"== {_count['pass']} passed, {_count['fail']} failed")
    sys.stdout.flush()
    sys.stderr.flush()
    # Leave without Python's normal shutdown: PyQt6's own exit clean-up sometimes segfaults (seen on
    # Python 3.14) after every check has already passed, and that would fail the whole suite.
    os._exit(1 if _count["fail"] else 0)


def flag(name, on=True):
    """Turn a fake-failure flag on/off (see tests/README.md)."""
    p = ROOT / name
    p.touch() if on else p.unlink(missing_ok=True)


def reset_fake_state():
    for p in list(STATE.glob("*")) + list(WANTS.glob("*")):
        p.unlink()


def set_active(*codes):
    for c in codes:
        (STATE / f"hide.me@{c}.service").touch()


def set_enabled(*codes):
    for c in codes:
        link = WANTS / f"hide.me@{c}.service"
        link.unlink(missing_ok=True)
        link.symlink_to("/opt/hide.me/hide.me@.service")


def pump(app, seconds=0.2):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def wait_idle(app, win, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if not win.busy:
            return True
        time.sleep(0.02)
    return False


def click(app, win, button):
    """Click a button and wait for the command it starts to finish."""
    button.click()
    return wait_idle(app, win)
