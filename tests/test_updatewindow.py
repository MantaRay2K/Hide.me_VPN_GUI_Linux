"""2.5: the Update button of the version window and the update window (loading bar, COMPLETED, failure, Cancel). The release is a folder
(HIDEME_UPDATE_TEST_DIR) with a small script as the new AppImage; HOME is the fake home of tests/env.sh. Nothing touches the network."""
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
from data_hm_vpn import appinstall, autostart, updatepanel, updater  # noqa: E402
from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
t.set_active()
tr = gui.i18n.t
release = Path(tempfile.mkdtemp(prefix="hm-release-"))
os.environ[updater.TEST_ENV] = str(release)
NAME = updater.asset_name("9.9")
downloads = home / "Downloads"
downloads.mkdir(parents=True, exist_ok=True)
portable = downloads / "hideme-vpn-gui-0.1-x86_64.AppImage"
portable.write_text("PORTABLE-OLD")


def make_release(tag="v9.9", sha=None, size=0):
    for item in release.iterdir():
        item.unlink()
    program = "#!/bin/sh\necho 'Hide.me VPN GUI 9.9'\n" + "#" * size
    (release / NAME).write_text(program)
    (release / (NAME + ".sha256")).write_text((sha or hashlib.sha256(program.encode()).hexdigest()) + f"  {NAME}\n")
    if tag:
        (release / "latest.txt").write_text(tag + "\n")


def wait(cond, seconds=10):
    end = time.time() + seconds
    while time.time() < end and not cond():
        app.processEvents()
        time.sleep(0.005)
    return cond()


def window():
    w = gui.Window()
    w.show()
    app.processEvents()
    return w


def ask(w):
    """Open the version window and wait for the answer of the (fake release) check."""
    w.updates.open()
    wait(lambda: not w.updates.checking)


def key(widget, which):
    app.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, which, Qt.KeyboardModifier.NoModifier))


make_release()

# --- the version window: when the Update button is there ----------------------------------------------------------------
w = window()
ask(w)
check("the check reads the tag of the fake release", w.updates.latest_tag == "v9.9" and w.updates.pill.kind == "update", w.updates.pill.text)
check("run as a script there is no Update button (nothing to update: the Releases button is the way)", not w.updates.btn_update.isVisible())
check("... and the text says get it from Releases", "Releases" in w.updates.detail.text(), w.updates.detail.text())
w.updates.dismiss()

os.environ["APPIMAGE"] = str(portable)
w = window()
ask(w)
check("run as an AppImage with a newer release: the Update button is there", w.updates.btn_update.isVisible()
      and w.updates.btn_update.text() == "Update now" and w.updates.btn_update.isEnabled())
check("... the text points to it", "Press Update now" in w.updates.detail.text() and "v9.9" in w.updates.detail.text(), w.updates.detail.text())
check("... Tab reaches it first", w.updates.stops[0] is w.updates.btn_update)
check("... the Releases and GitHub buttons stay", w.updates.btn_releases.isVisible() and w.updates.btn_github.isVisible())
w.updates.dismiss()
(release / "latest.txt").write_text("v" + gui.__version__)
ask(w)
check("up to date: no Update button", w.updates.pill.kind == "current" and not w.updates.btn_update.isVisible())
w.updates.dismiss()
(release / "latest.txt").write_text("v0.5")
ask(w)
check("a release older than this one: no Update button", not w.updates.btn_update.isVisible())
w.updates.dismiss()
(release / "latest.txt").unlink()
ask(w)
check("the check failed: no Update button", w.updates.pill.kind == "error" and not w.updates.btn_update.isVisible())
w.updates.dismiss()
make_release()
w.updates.open()
check("while it asks again the button is gone", w.updates.checking and not w.updates.btn_update.isVisible())
wait(lambda: not w.updates.checking)
check("... and back when the answer is there", w.updates.btn_update.isVisible())

# --- a portable update, from the click to COMPLETED -------------------------------------------------------------------------------
autostart.enable()                                      # (an entry that starts the old file: the update must move it to the new one)
panel = w.update_panel
check("the update window is closed before the click", not panel.isVisible() and panel.phase == "idle")
started = time.time()
w.updates.btn_update.click()
check("the click closes the version window and opens the update window", not w.updates.isVisible() and panel.isVisible())
check("the banner says Updating... and the new version", panel.banner.words() == ("Updating…", "v9.9"), panel.banner.words())
check("it is working: the button says Cancel", panel.phase == "working" and panel.btn_close.text() == "Cancel")
check("nothing else panel-like is allowed to open over it (the window says so)", not w.no_panel_open())
phases, samples = [], []


def watch():
    if not phases or phases[-1] != panel.phase:
        phases.append(panel.phase)
    samples.append((time.time() - started, panel.bar.value))
    return panel.phase == "completed" and panel.bar.word_opacity >= 1.0


key(panel, Qt.Key.Key_Escape)
panel.dismiss()
outside = QPointF(3, 3)                                  # (the card is in the middle: the corner of the panel is outside it)
app.sendEvent(panel, QMouseEvent(QEvent.Type.MouseButtonPress, outside, panel.mapToGlobal(outside), Qt.MouseButton.LeftButton,
                                 Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
app.sendEvent(w, QEvent(QEvent.Type.WindowDeactivate))
check("Esc, a click outside and switching to another window do not close it while it works", panel.isVisible() and panel.phase == "working")
wait(watch, 15)
took = time.time() - started
check("it went working -> fading -> completed", phases == ["working", "fading", "completed"], phases)
check("it took at least 2 seconds, however quick the download was", took >= updatepanel.MIN_MS / 1000, took)
check("the bar never ran ahead of the clock", all(value <= elapsed / (updatepanel.MIN_MS / 1000) + 0.05 for elapsed, value in samples if samples))
check("the bar was full when it faded", max(value for _, value in samples) == 1.0)
check("COMPLETED stands where the bar was, the bar is gone", panel.bar.word == "COMPLETED" and panel.bar.word_opacity == 1.0 and panel.bar.bar_opacity == 0.0)
check("the new file is next to the old one, the old one is left alone",
      (downloads / NAME).is_file() and portable.read_text() == "PORTABLE-OLD" and os.access(downloads / NAME, os.X_OK))
check("the window says where the new file is", NAME in panel.note.text() and "stays as it is" in panel.note.text(), panel.note.text())
check("the button is Close again and works", panel.btn_close.text() == "Close" and panel.btn_close.isEnabled())
log = w.logw.toPlainText()
check("the log tells it (English)", "Update to v9.9: started" in log and "✓ Updated to v9.9: the new file is saved next to this one" in log, log[-300:])
check("the auto start entry now starts the new file", f'"{downloads / NAME}"' in autostart.entry_path().read_text()
      and "the entry now starts" in log)
check("the window keeps working: no leftovers", not list(downloads.glob("*.part")))
panel.btn_close.click()
check("Close closes the window", not panel.isVisible())
autostart.disable()
(downloads / NAME).unlink()

# --- an installed copy: replaced, the old one kept --------------------------------------------------------------------------------------
appinstall.installed_copy().parent.mkdir(parents=True, exist_ok=True)
appinstall.installed_copy().write_text("INSTALLED-OLD")
appinstall.menu_entry().parent.mkdir(parents=True, exist_ok=True)
appinstall.menu_entry().write_text("[Desktop Entry]\n")
os.environ["APPIMAGE"] = str(appinstall.installed_copy())
w = window()
ask(w)
w.updates.btn_update.click()
panel = w.update_panel
check("the installed copy asks for the update window too", panel.isVisible())
wait(lambda: panel.phase == "completed" and panel.bar.word_opacity >= 1.0, 15)
check("the installed copy is the new version, the old one is kept as .old",
      appinstall.installed_copy().read_text() == (release / NAME).read_text()
      and Path(str(appinstall.installed_copy()) + ".old").read_text() == "INSTALLED-OLD")
check("the window says it is installed and starts the next time", "starts the next time" in panel.note.text() and "v9.9" in panel.note.text(), panel.note.text())
check("... the log says the installed copy is replaced", "the installed copy is replaced" in w.logw.toPlainText())
panel.dismiss()
check("after COMPLETED Esc / dismiss closes it", not panel.isVisible())

# --- it fails: nothing is changed, the window says so --------------------------------------------------------------------------------------
appinstall.installed_copy().write_text("KEEP")
Path(str(appinstall.installed_copy()) + ".old").unlink(missing_ok=True)       # (the one the update above kept)
make_release(sha="1" * 64)
w = window()
ask(w)
w.updates.btn_update.click()
panel = w.update_panel
wait(lambda: panel.phase == "stopped", 10)
check("a wrong checksum: the window stops and says nothing was changed", panel.phase == "stopped" and panel.status.text() == "The update did not work. Nothing was changed.",
      panel.status.text())
check("... it shows the reason (English), the bar is dimmed, there is no COMPLETED", "checksum" in panel.note.text() and panel.bar.bar_opacity < 1.0 and not panel.bar.word, panel.note.text())
check("... the installed copy is as it was, nothing is left half-done", appinstall.installed_copy().read_text() == "KEEP"
      and not list(appinstall.installed_copy().parent.glob("*.part")) and not Path(str(appinstall.installed_copy()) + ".old").exists())
check("... Close is there, the window closes with Esc", panel.btn_close.text() == "Close" and panel.btn_close.isEnabled())
key(panel, Qt.Key.Key_Escape)
check("... Esc closes it", not panel.isVisible())
check("the log tells it", "✗ Update to v9.9 failed: the checksum of the download is wrong" in w.logw.toPlainText(), w.logw.toPlainText()[-300:])
check("the main window is free again", w.no_panel_open())

# --- Cancel ------------------------------------------------------------------------------------------------------------------------------------------
make_release(size=100_000)
real_open = updater.open_source


class Slow:
    """A download that takes a while, so that there is time to press Cancel."""

    def __init__(self, stream):
        self.stream = stream

    def read(self, count):
        time.sleep(0.03)
        return self.stream.read(min(count, 4096))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stream.close()


def slow_open(source):
    stream, size = real_open(source)
    return (Slow(stream), size) if source.name == NAME else (stream, size)


updater.open_source = slow_open
w = window()
ask(w)
w.updates.btn_update.click()
panel = w.update_panel
wait(lambda: panel.real > 0.1, 5)
check("the download is under way and the bar moves", panel.phase == "working" and 0.1 < panel.real < updater.DOWNLOAD_SHARE, panel.real)
panel.btn_close.click()
check("Cancel: the button is switched off and the window says so", not panel.btn_close.isEnabled() and panel.status.text() == "Cancelling…")
wait(lambda: panel.phase == "stopped", 5)
check("cancelled: the window says nothing was changed", panel.status.text() == "Update cancelled. Nothing was changed." and panel.outcome == "cancelled"
      and panel.btn_close.isEnabled() and panel.btn_close.text() == "Close")
check("... the installed copy is as it was and the half file is gone", appinstall.installed_copy().read_text() == "KEEP"
      and not list(appinstall.installed_copy().parent.glob("*.part")))
check("... the log tells it", "Update to v9.9: cancelled, nothing was changed" in w.logw.toPlainText())
panel.btn_close.click()

# --- Cancel comes too late: the update is done ---------------------------------------------------------------------------------------------------------
updater.open_source = real_open
make_release()
w = window()
ask(w)
w.updates.btn_update.click()
panel = w.update_panel
wait(lambda: panel.outcome == "ok", 10)
check("the update is done but the bar is still going: nothing can be cancelled any more", panel.outcome == "ok" and not panel.btn_close.isEnabled())
wait(lambda: panel.phase == "completed", 10)
check("... COMPLETED brings the Close button back", panel.btn_close.isEnabled())
panel.btn_close.click()

# --- the pieces by themselves --------------------------------------------------------------------------------------------------------------------------
bar = updatepanel.BarArea()
bar.resize(290, bar.HEIGHT)
for label, value in (("empty", 0.0), ("half", 0.5), ("full", 1.0), ("beyond the ends", 7.0)):
    bar.set_value(value)
    image = bar.grab().toImage()
    check(f"the bar can be drawn: {label}", not image.isNull() and image.width() == 290)
bar.show_word("COMPLETED", 1.0)
check("the word can be drawn", not bar.grab().toImage().isNull())
check("a value outside 0 to 1 is held at the ends", (bar.set_value(7.0), bar.value)[1] == 1.0 and (bar.set_value(-3), bar.value)[1] == 0.0)

t.finish()
