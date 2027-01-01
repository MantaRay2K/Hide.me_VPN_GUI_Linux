"""2.5: the Auto update option (data_hm_vpn/autoupdate.py): only for the installed copy, silent, every 24 hours, a failed release is not
tried again by itself, Settings switch (greyed out, locks "Check for updates at start"), the version window afterwards. The release is a
folder (HIDEME_UPDATE_TEST_DIR) with a small script as the new AppImage; HOME is the fake home of tests/env.sh. No network."""
import hashlib
import os
import tempfile
import time
from pathlib import Path

import common as t
from common import check

home = Path(os.environ["HOME"])
os.environ.pop("APPIMAGE", None)
gui = t.load_gui()
from data_hm_vpn import appinstall, autoupdate, updatecheck, updater  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
t.set_active()
release = Path(tempfile.mkdtemp(prefix="hm-release-"))
os.environ[updater.TEST_ENV] = str(release)
SAME = gui.__version__
installed = appinstall.installed_copy()
calls = []                                   # the tags that run_update was asked for
real_run_update = updater.run_update


def counting(tag, cancel, progress=None):
    calls.append(tag)
    return real_run_update(tag, cancel, progress)


updater.run_update = counting


def make_release(version="9.9", sha=None):
    for item in release.iterdir():
        item.unlink()
    name = updater.asset_name(version)
    program = f"#!/bin/sh\necho 'Hide.me VPN GUI {version}'\n"
    (release / name).write_text(program)
    (release / (name + ".sha256")).write_text(f"{sha or hashlib.sha256(program.encode()).hexdigest()}  {name}\n")
    (release / "latest.txt").write_text(f"v{version}\n")


def install_old(text="OLD"):
    """The installed copy, running (APPIMAGE points to it); nothing from an earlier round is left."""
    for item in installed.parent.glob(installed.name + "*"):
        item.unlink()
    installed.parent.mkdir(parents=True, exist_ok=True)
    installed.write_text(text)
    os.environ["APPIMAGE"] = str(installed)
    updater._updated = None                   # (what an update of this run did)
    del calls[:]


def window():
    w = gui.Window()
    w.notes = []
    w.tray.notify = w.notes.append            # the tray message
    w.show()
    app.processEvents()
    return w


def forget(w):
    """The options of the earlier rounds are gone (the file is shared by all the windows of this test), the switches show it."""
    for key in ("auto_update", "auto_update_failed", "check_updates"):
        w.appearance.settings.remove(key)
    w.settings_panel.refresh()


def wait(cond, seconds=10):
    end = time.time() + seconds
    while time.time() < end and not cond():
        app.processEvents()
        time.sleep(0.005)
    return cond()


def settle(w):
    """Wait until the auto update has finished its round (it has started: the check runs in a thread)."""
    wait(lambda: not w.auto_update.working)
    app.processEvents()


def text(w):
    return w.logw.toPlainText()


def panels_closed(w):
    return not any(p.isVisible() for p in (w.about, w.updates, w.update_panel, w.settings_panel))


def parts():
    return sorted(p.name for p in installed.parent.glob("*.part"))


make_release("9.9")

# --- the switch: where it is, and that it is greyed out without the installed copy ------------------------------------------
w = window()
sp = w.settings_panel
check("the switch is there, off by default, with a text and a tooltip",
      not sp.autoupd_switch.isChecked() and sp.autoupd_label.text() == "Auto update Hide.me VPN GUI" and sp.autoupd_switch.toolTip())
check("it follows 'Check for updates at start' in the Tab order", sp.stops.index(sp.autoupd_switch) == sp.stops.index(sp.updates_switch) + 1)
check("run as a script it is greyed out and the tooltip says why", not sp.autoupd_switch.isEnabled() and "installed copy" in sp.autoupd_switch.toolTip(),
      sp.autoupd_switch.toolTip())
check("nothing is saved until it is changed", w.appearance.settings.value("auto_update") is None)

autoupdate.set_wanted(w.appearance.settings, True)       # (an old file that says on)
check("the saved 'on' is not active without the installed copy", not autoupdate.active(w.appearance.settings))
w.check_updates_at_start()
check("without the installed copy no silent update runs: the usual quiet check opens the version window",
      wait(lambda: w.updates.isVisible()) and not w.auto_update.working and calls == [], text(w))
w.updates.dismiss()

portable = home / "Downloads" / "hideme-vpn-gui-0.1-x86_64.AppImage"
portable.parent.mkdir(parents=True, exist_ok=True)
portable.write_text("PORTABLE")
os.environ["APPIMAGE"] = str(portable)
w = window()
check("a portable (downloaded) AppImage: the switch is greyed out too", not w.settings_panel.autoupd_switch.isEnabled())
w.appearance.settings.remove("auto_update")

# --- turning it on: saved, the check at start goes on and is locked, it looks at once --------------------------------------------
install_old()
w = window()
forget(w)
sp = w.settings_panel
check("the installed copy: the switch works", sp.autoupd_switch.isEnabled() and not sp.autoupd_switch.isChecked())
check("the check at start is off before", not updatecheck.wanted(w.appearance.settings))
sp.autoupd_switch.setChecked(True)
check("turning it on saves it", autoupdate.wanted(w.appearance.settings) is True)
check("... turns 'Check for updates at start' on", updatecheck.wanted(w.appearance.settings) is True)
check("... and that switch shows on and cannot be turned off now", sp.updates_switch.isChecked() and not sp.updates_switch.isEnabled())
check("... the timer runs every 24 hours", w.auto_update.timer.isActive() and w.auto_update.timer.interval() == 24 * 3600 * 1000)
settle(w)
check("it looked at once and replaced the installed copy with the new release", "9.9" in installed.read_text(), installed.read_text())
check("... the old one is kept as .old", installed.with_name(installed.name + ".old").read_text() == "OLD")
check("... no .part file is left", parts() == [])
check("... nothing opened: no window, no version window", panels_closed(w))
check("... the log says so", "✓ Auto update: v9.9 is installed, it runs from the next start" in text(w), text(w))
check("... the tray gets a message with the version", len(w.notes) == 1 and "9.9" in w.notes[0], w.notes)
check("a good update is not remembered as failed", w.appearance.settings.value("auto_update_failed") in (None, ""))

# --- the version window afterwards: already in place, no second Update button ---------------------------------------------------
w.updates.open()
wait(lambda: not w.updates.checking)
check("the version window says it is installed and runs from the next start",
      w.updates.pill.kind == "current" and "9.9" in w.updates.pill.text and "next time" in w.updates.detail.text(), w.updates.pill.text)
check("... and has no Update button (it would download it again)", not w.updates.btn_update.isVisible())
w.updates.dismiss()

# --- the 24-hour rounds -----------------------------------------------------------------------------------------------------------
before_lines, before_calls = text(w), len(calls)
w.auto_update.timer.timeout.emit()
settle(w)
check("a round with nothing new downloads nothing and says nothing", len(calls) == before_calls and text(w) == before_lines, text(w)[len(before_lines):])
make_release("9.10")
w.auto_update.timer.timeout.emit()
settle(w)
check("an even newer release is fetched at the next round", "9.10" in installed.read_text() and calls[-1] == "v9.10", installed.read_text())
check("... and .old is then the release before", "9.9" in installed.with_name(installed.name + ".old").read_text())
check("... with a second tray message", len(w.notes) == 2 and "9.10" in w.notes[1], w.notes)

# --- switching it off ---------------------------------------------------------------------------------------------------------------
sp.autoupd_switch.setChecked(False)
check("turning it off saves that, stops the timer and leaves 'Check for updates at start' on (now free to change)",
      autoupdate.wanted(w.appearance.settings) is False and not w.auto_update.timer.isActive() and updatecheck.wanted(w.appearance.settings)
      and sp.updates_switch.isEnabled() and sp.updates_switch.isChecked())
w.auto_update.timer.timeout.emit()
settle(w)
check("... and a round that still fires does nothing", len(calls) == 2, calls)

# --- at the start of the program ---------------------------------------------------------------------------------------------------------
make_release("9.9")
install_old()
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
settle(w)
check("at start: the installed copy is replaced silently, the version window does not open by itself", "9.9" in installed.read_text() and panels_closed(w), text(w))
check("... asked once, in the background", calls == ["v9.9"], calls)

make_release(SAME)
install_old()
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
settle(w)
check("up to date: nothing is downloaded, the installed copy is untouched, only the log says so",
      calls == [] and installed.read_text() == "OLD" and parts() == [] and panels_closed(w)
      and f"Auto update: up to date (latest release v{SAME})" in text(w), text(w))

(release / "latest.txt").unlink()
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
settle(w)
check("no answer from GitHub: one line in the log, no window, nothing changed",
      "Auto update: could not ask GitHub" in text(w) and panels_closed(w) and installed.read_text() == "OLD" and calls == [], text(w))

# --- a failure: nothing changed, not tried again by itself, the usual way tells the person ----------------------------------------------
make_release("9.9", sha="0" * 64)
install_old()
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
settle(w)
check("a bad checksum: the installed copy is untouched and there is no .old and no .part",
      installed.read_text() == "OLD" and parts() == [] and not installed.with_name(installed.name + ".old").exists())
check("... the log says it failed and that nothing was changed", "✗ Auto update to v9.9 failed" in text(w) and "Nothing was changed" in text(w), text(w))
check("... no window pops up on its own (the failure is only in the log)", panels_closed(w) and w.notes == [])
check("... the release is remembered", w.appearance.settings.value("auto_update_failed") == "9.9")
check("... and the window keeps working", not w.busy and w.auto_update.working is False)

make_release("9.9")                        # (fixed on the server, same number)
w.auto_update.timer.timeout.emit()
settle(w)
check("a later round does not try the same release again by itself", calls == ["v9.9"] and installed.read_text() == "OLD", calls)

w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
check("at the next start the usual quiet check tells the person instead: the version window opens with the Update button",
      wait(lambda: w.updates.isVisible()) and w.updates.btn_update.isVisible() and calls == ["v9.9"], text(w))
check("... and the log says why", "failed before and is not tried again by itself" in text(w), text(w))
w.updates.dismiss()

make_release("9.10")
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.check_updates_at_start()
settle(w)
check("a newer release than the failed one is tried again", "9.10" in installed.read_text() and calls[-1] == "v9.10", calls)

# --- two updates never run together --------------------------------------------------------------------------------------------------------
make_release("9.9")
install_old()
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.update_panel.phase = "working"           # the update window is working
w.check_updates_at_start()
settle(w)
check("the update window is working: the auto update does not start (it says so)", calls == [] and "update window is working" in text(w), text(w))
w.update_panel.phase = "idle"
w.auto_update.working = True               # an auto update is working
w.start_update("v9.9")
check("the Update button while an auto update works: nothing opens, the log says to wait",
      not w.update_panel.isVisible() and "Auto update is working in the background" in text(w), text(w))
w.auto_update.working = False

# --- closing the program cancels a running update; so does turning the switch off --------------------------------------------------------
started = []


def slow(tag, cancel, progress=None):
    started.append(tag)
    while not cancel.is_set():
        time.sleep(0.01)
    raise updater.Cancelled()


updater.run_update = slow
w = window()
autoupdate.set_wanted(w.appearance.settings, True)
w.auto_update.start()
check("a slow update is running in the background", wait(lambda: started) and w.auto_update.working)
begin = time.time()
w.auto_update.stop()
check("closing the program cancels it at once and waits for it", not w.auto_update.thread.is_alive() and time.time() - begin < 1.5 and not w.auto_update.timer.isActive())

started.clear()
w = window()
forget(w)
w.settings_panel.autoupd_switch.setChecked(True)      # (looks at once: the slow update starts)
check("switching on starts a round at once", wait(lambda: started))
w.settings_panel.autoupd_switch.setChecked(False)
settle(w)
check("switching it off cancels the running update, says so, and changes nothing", "cancelled, nothing was changed" in text(w) and installed.read_text() == "OLD", text(w))
updater.run_update = counting
t.finish()
