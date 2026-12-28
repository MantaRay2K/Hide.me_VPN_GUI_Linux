"""The custom password window: the root helper, the polkit policy, the one-time install (command line and
the About button), and the app using the helper only while it is installed and current.
Everything is installed into a temp folder (HIDEME_POLKIT_ROOT), never into the real /usr."""
import contextlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication

app = QApplication([])
check("tests don't use QtTest (the AppImage leaves it out)", "PyQt6.QtTest" not in sys.modules)

FAKE_SYSTEMCTL = shutil.which("systemctl")
check("the tests use the fake systemctl", FAKE_SYSTEMCTL is not None and str(t.ROOT) in FAKE_SYSTEMCTL, FAKE_SYSTEMCTL)
check("and install into a temp folder, never the real /usr", str(gui.polkit.POLKIT_ROOT) != "/" and str(t.ROOT) in str(gui.polkit.POLKIT_ROOT), gui.polkit.POLKIT_ROOT)
REAL_SYSTEMCTL, REAL_UNIT_DIR = gui.polkit.SYSTEMCTL, Path("/etc/systemd/system")  # the defaults a real install writes


def fresh(fake_systemctl=True):
    """A new empty install folder. The helper is written for the fake systemctl, so it can be run."""
    root = Path(tempfile.mkdtemp(prefix="hm-polkit-"))
    gui.polkit.POLKIT_ROOT = root
    os.environ["HIDEME_POLKIT_ROOT"] = str(root)
    gui.polkit.SYSTEMCTL = FAKE_SYSTEMCTL if fake_systemctl else REAL_SYSTEMCTL
    gui.config.UNIT_DIR = t.UNITS if fake_systemctl else REAL_UNIT_DIR
    t.reset_fake_state()
    for name in ("slow", "fail_start", "fail_notfound", "cancel_pkexec"):
        t.flag(name, False)
    return root


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args)


def helper(*args):
    """Run the installed helper (through sh, so a noexec temp folder doesn't matter)."""
    return subprocess.run(["sh", str(gui.polkit.polkit_paths()["helper"]), *args], capture_output=True, text=True,
                          env=dict(os.environ), timeout=20)


def active():
    return sorted(p.name for p in t.STATE.iterdir())


def wanted():
    wants = t.UNITS / "multi-user.target.wants"
    return sorted(p.name for p in wants.iterdir()) if wants.exists() else []


# ---- the two texts ---------------------------------------------------------------------------------
root = fresh()
paths = gui.polkit.polkit_paths()
hp = root / "helper-check.sh"
hp.write_text(gui.polkit.helper_text())
check("the helper has no unfilled @ placeholders", "@SYSTEMCTL@" not in gui.polkit.helper_text() and "@UNIT_DIR@" not in gui.polkit.helper_text())
check("the helper is valid sh", subprocess.run(["sh", "-n", str(hp)]).returncode == 0)
check("it starts with a shebang", gui.polkit.helper_text().startswith("#!/bin/sh\n"))
check("it calls systemctl by full path", f"SYSTEMCTL={FAKE_SYSTEMCTL}" in gui.polkit.helper_text())

pol = ET.fromstring(gui.polkit.policy_text())
actions = pol.findall("action")
check("the policy has one action with its own id", len(actions) == 1 and actions[0].get("id") == gui.polkit.POLKIT_ID, [a.get("id") for a in actions])
act = actions[0]
check("the action id is a reverse-domain name", gui.polkit.POLKIT_ID.startswith("io.github.hidemevpngui."))
check("it has our own message", act.findtext("message") == gui.polkit.POLKIT_MESSAGE and "Hide.me" in gui.polkit.POLKIT_MESSAGE)
check("it has our icon name", act.findtext("icon_name") == gui.APP_ID)
check("it is tied to the helper by path", [a.text for a in act.findall("annotate") if a.get("key") == "org.freedesktop.policykit.exec.path"] == [str(paths["helper"])])
defaults = {c.tag: c.text for c in act.find("defaults")}
check("the password is asked, and kept for a few minutes at the user's own desk",
      defaults == {"allow_any": "auth_admin", "allow_inactive": "auth_admin", "allow_active": "auth_admin_keep"}, defaults)

# ---- install and remove, step by step ----------------------------------------------------------------
check("at first nothing is installed", gui.polkit.polkit_state() == "none")
check("install works", quiet(gui.polkit.install_polkit) == 0)
check("the helper, policy and icon are in place", all(p.is_file() for p in paths.values()), [p for p in paths.values() if not p.is_file()])
mode = lambda p: stat.S_IMODE(p.stat().st_mode)
check("the helper is executable and only its owner can write it", mode(paths["helper"]) == 0o755, oct(mode(paths["helper"])))
check("the policy and icon are readable by everyone, writable by the owner", mode(paths["policy"]) == 0o644 and mode(paths["icon"]) == 0o644)
check("the icon is the app icon", paths["icon"].read_bytes() == gui.config.ICON_FILE.read_bytes())
check("no half-written files are left", not list(root.rglob("*.new")))
check("it is installed", gui.polkit.polkit_state() == "installed")
check("installing again is fine", quiet(gui.polkit.install_polkit) == 0 and gui.polkit.polkit_state() == "installed")

theme = root / "usr/share/icons/hicolor"
long_ago = time.time() - 3600
os.utime(theme, (long_ago, long_ago))
stamp = time.time() - 1
quiet(gui.polkit.install_polkit)
check("installing touches the icon theme folder, so KDE and GTK look at the icons again", theme.stat().st_mtime >= stamp, (theme.stat().st_mtime, stamp))
os.utime(theme, (long_ago, long_ago))
stamp = time.time() - 1
quiet(gui.polkit.uninstall_polkit)
check("removing touches it too", theme.stat().st_mtime >= stamp)
quiet(gui.polkit.install_polkit)

with open(paths["helper"], "a") as fh:
    fh.write("# changed\n")
check("a changed helper is not trusted", gui.polkit.polkit_state() == "outdated")
quiet(gui.polkit.install_polkit)
check("installing repairs it", gui.polkit.polkit_state() == "installed")
os.chmod(paths["helper"], 0o777)
check("a helper anyone can write is not trusted", gui.polkit.polkit_state() == "outdated")
quiet(gui.polkit.install_polkit)
check("installing repairs that too", gui.polkit.polkit_state() == "installed" and mode(paths["helper"]) == 0o755)
paths["policy"].write_text(paths["policy"].read_text().replace("auth_admin_keep", "yes"))
check("a changed policy is not trusted", gui.polkit.polkit_state() == "outdated")
quiet(gui.polkit.install_polkit)
paths["helper"].unlink()
check("a missing helper is not trusted", gui.polkit.polkit_state() == "outdated")
quiet(gui.polkit.install_polkit)
check("an older copy (different text) counts as outdated", gui.polkit.polkit_state() == "installed")
gui.polkit.SYSTEMCTL = "/somewhere/else/systemctl"
check("a helper for another systemctl counts as outdated", gui.polkit.polkit_state() == "outdated")
gui.polkit.SYSTEMCTL = FAKE_SYSTEMCTL

check("remove works", quiet(gui.polkit.uninstall_polkit) == 0)
check("it removes all three files", not any(p.exists() for p in paths.values()) and gui.polkit.polkit_state() == "none")
check("removing again is fine", quiet(gui.polkit.uninstall_polkit) == 0)


# ---- the helper itself ----------------------------------------------------------------------------------
root = fresh()
quiet(gui.polkit.install_polkit)
r = helper("start", "pl")
check("start works", r.returncode == 0 and active() == ["hide.me@pl.service"], (r.returncode, r.stderr, active()))
r = helper("start", "rs")
check("start stops the other locations first", r.returncode == 0 and active() == ["hide.me@rs.service"], (r.stderr, active()))
helper("start", "pl")
r = helper("stop", "pl", "rs")
check("stop takes several locations", r.returncode == 0 and active() == [], (r.stderr, active()))
r = helper("enable", "pl")
check("enable works", r.returncode == 0 and wanted() == ["hide.me@pl.service"], (r.stderr, wanted()))
r = helper("enable", "rs")
check("enable turns off the others' start at boot", r.returncode == 0 and wanted() == ["hide.me@rs.service"], (r.stderr, wanted()))
helper("enable", "pl")
helper("enable", "rs")
r = helper("disable", "rs", "pl")
check("disable takes several locations", r.returncode == 0 and wanted() == [], (r.stderr, wanted()))
r = helper("start", "us-ny")
check("a code with a hyphen is fine", r.returncode == 0 and active() == ["hide.me@us-ny.service"], (r.stderr, active()))
helper("stop", "us-ny")
long_ok = "a" * 41
r = helper("start", long_ok)
check("41 characters is the longest that is accepted", r.returncode == 0 and active() == [f"hide.me@{long_ok}.service"], r.stderr)
helper("stop", long_ok)

t.flag("fail_start")
r = helper("start", "pl")
check("a failing start gives its exit code and message back", r.returncode == 1 and "failed" in r.stderr, (r.returncode, r.stderr))
t.flag("fail_start", False)
t.reset_fake_state()

t.set_active("pl")
refused = [("start", "PL"), ("start", "../x"), ("start", "-h"), ("start", "--now"), ("start", "pl;ls"), ("start", "a b"),
           ("start", "$(id)"), ("start", "`id`"), ("start", ""), ("start", "a" * 42), ("start", "pl\nrs"), ("start", "é"),
           ("start", "pl", "rs"), ("enable", "pl", "rs"), ("enable",), ("start",), ("stop",), ("disable",), (),
           ("frobnicate", "pl"), ("STOP", "pl"), ("stop", "pl", "bad code"), ("stop", "Bad", "pl"), ("stop",) + ("pl",) * 21,
           ("reboot", "now"), ("start", "*"), ("start", "pl*")]
bad = []
for args in refused:
    r = helper(*args)
    if r.returncode != 2 or not r.stderr.startswith("hideme-vpn-gui-helper:") or active() != ["hide.me@pl.service"] or wanted():
        bad.append((args, r.returncode, r.stderr, active()))
check(f"{len(refused)} bad requests are refused with exit code 2 and change nothing", not bad, bad[:3])

# ---- the app uses the helper only while it is installed and current -------------------------------------
root = fresh()
w = gui.Window()
w.resize(500, 700)
w.show()
t.pump(app, 0.1)
calls = []
real_run = w.run


def spy(args, title, start_unit=None, job=None):
    calls.append(list(args))
    return real_run(args, title, start_unit, job)


w.run = spy


def do(button):
    button.click()
    ok = t.wait_idle(app, w)
    w.connecting.close_result()
    return ok


w.select_code("pl")
do(w.btn_start)
check("without the helper Start uses the old script", calls[-1][:2] == ["/bin/sh", "-c"], calls[-1][:2])
do(w.btn_stop)
check("and Stop uses plain systemctl", calls[-1][0] == "systemctl" and calls[-1][1] == "stop", calls[-1])

quiet(gui.polkit.install_polkit)
helper_path = str(gui.polkit.polkit_paths()["helper"])
do(w.btn_start)
check("with the helper Start uses it", calls[-1] == [helper_path, "start", "pl"], calls[-1])
check("and it really connects", "hide.me@pl.service" in active() and "pl" in w.active and "✓ Done" in w.logw.toPlainText(), (active(), w.logw.toPlainText()[-200:]))
check("Recent is still recorded", w.recent[:1] == ["pl"])
do(w.btn_stop)
check("Stop uses it too", calls[-1] == [helper_path, "stop", "pl"] and active() == [], (calls[-1], active()))
do(w.btn_enable)
check("Enable uses it", calls[-1] == [helper_path, "enable", "pl"] and wanted() == ["hide.me@pl.service"], (calls[-1], wanted()))
do(w.btn_disable)
check("Disable uses it", calls[-1] == [helper_path, "disable", "pl"] and wanted() == [], (calls[-1], wanted()))

t.flag("cancel_pkexec")
do(w.btn_start)
check("a cancelled password is still an error with the helper", w.connecting.state == "idle" and "cancelled" in w.logw.toPlainText().lower())
t.flag("cancel_pkexec", False)

with open(gui.polkit.polkit_paths()["helper"], "a") as fh:
    fh.write("# changed\n")
do(w.btn_start)
check("a changed helper is not used, the old way takes over", calls[-1][:2] == ["/bin/sh", "-c"], calls[-1][:2])
do(w.btn_stop)

# ---- the Settings panel and its button ------------------------------------------------------------------------
root = fresh(fake_systemctl=False)  # these texts are written by a real install, so they must match the defaults
about = w.settings_panel
about.open()
check("Settings offers the install", not about.btn_password.isHidden() and about.btn_password.text() == "Install custom password message" and about.password_action == "install", about.btn_password.text())
check("it says the standard window is used", "standard" in about.password_line.text())
check("the button is a keyboard stop on the Installs tab, after the Globe tab and before Close", about.btn_password in about.stops
      and about.stops.index(about.btn_globe) < about.stops.index(about.btn_password) < about.stops.index(about.btn_close))
check("About no longer has it", not hasattr(w.about, "btn_password") and not hasattr(w.about, "password_line"))
about.dismiss()
w.resize(1, 1)
t.pump(app, 0.1)
check("the smallest window still fits the Settings panel", w.height() >= about.card.heightForWidth(about.card.width()) + 12, (w.height(), about.card.heightForWidth(about.card.width())))
w.resize(500, 700)
t.pump(app, 0.1)

about.open()
calls.clear()
about.btn_password.click()
script = str(t.SCRIPT.resolve())
check("the button runs this program again with --install-polkit", calls and calls[-1] == [sys.executable, script, "--install-polkit"], calls)
check("the connecting panel says what is going on", w.connecting.isVisible() and w.connecting.message.text() == "Installing the password message…", w.connecting.message.text())
check("the run finishes", t.wait_idle(app, w))
check("the panel says it is installed", w.connecting.state == "done" and "installed" in w.connecting.message.text(), (w.connecting.state, w.connecting.message.text()))
check("the files are there", gui.polkit.polkit_state() == "installed", gui.polkit.polkit_state())
check("the log has what the installer said", "Installed" in w.logw.toPlainText())
w.connecting.close_result()
about.open()
check("Settings now offers to remove it", about.btn_password.text() == "Remove custom password message" and about.password_action == "remove" and "own message" in about.password_line.text(), about.btn_password.text())

calls.clear()
about.btn_password.click()
check("and the button removes it with --uninstall-polkit", calls[-1][-1] == "--uninstall-polkit")
check("the remove run finishes", t.wait_idle(app, w))
check("it is gone and the panel says so", gui.polkit.polkit_state() == "none" and "removed" in w.connecting.message.text(), w.connecting.message.text())
w.connecting.close_result()
about.open()
check("Settings offers the install again", about.btn_password.text() == "Install custom password message")

quiet(gui.polkit.install_polkit)
with open(gui.polkit.polkit_paths()["helper"], "a") as fh:
    fh.write("# older\n")
about.open()
check("an outdated copy is offered an update", about.btn_password.text() == "Update custom password message" and about.password_action == "install" and "update" in about.password_line.text(), about.btn_password.text())
quiet(gui.polkit.uninstall_polkit)
about.dismiss()

os.environ["APPIMAGE"] = "/x/hideme.AppImage"
check("in an AppImage it runs the AppImage itself", gui.polkit.self_command() == ["/x/hideme.AppImage"])
del os.environ["APPIMAGE"]

w.close()

# ---- the command line --------------------------------------------------------------------------------------
root = fresh(fake_systemctl=False)


def cli(*args, env_root=True):
    env = {k: v for k, v in os.environ.items() if k not in ("APPIMAGE", "HIDEME_POLKIT_ROOT")}
    if env_root:
        env["HIDEME_POLKIT_ROOT"] = str(root)
    return subprocess.run([sys.executable, str(t.SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)


r = cli("--install-polkit")
check("--install-polkit succeeds", r.returncode == 0 and "Installed" in r.stdout, r.stdout + r.stderr)
check("and the files are in place", gui.polkit.polkit_state() == "installed")
r = cli("--uninstall-polkit")
check("--uninstall-polkit succeeds", r.returncode == 0 and gui.polkit.polkit_state() == "none", r.stdout + r.stderr)
if os.geteuid() != 0:
    r = cli("--install-polkit", env_root=False)
    check("without root it says to use sudo and exit 1", r.returncode == 1 and "sudo" in r.stderr and "--install-polkit" in r.stderr, r.stderr)
    r = cli("--uninstall-polkit", env_root=False)
    check("same for removing", r.returncode == 1 and "sudo" in r.stderr, r.stderr)
else:
    check("(the no-root check is skipped when the tests run as root)", True)
check("--version still works", cli("--version").returncode == 0)
t.finish()
