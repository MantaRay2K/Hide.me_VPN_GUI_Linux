"""2.5: Settings > Installs > Install / Uninstall hide.me VPN (application launcher). The AppImage is faked with a small file and
HOME is the fake home of tests/env.sh. Install copies the AppImage and the settings, uninstall keeps or deletes the settings."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import common as t
from common import check

home = Path(os.environ["HOME"])
downloaded = home / "Downloads" / "hideme-vpn-gui-2.5-x86_64.AppImage"
downloaded.parent.mkdir(parents=True, exist_ok=True)
downloaded.write_text("#!/bin/sh\n# a fake AppImage\n")
os.environ.pop("APPIMAGE", None)
gui = t.load_gui()
import zipfile  # noqa: E402
from data_hm_vpn import appinstall, config, installpanel, launcher, layouts  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
tr = gui.i18n.t
copy_file, entry, data = appinstall.installed_copy(), appinstall.menu_entry(), appinstall.installed_data_dir()
launcher.uninstall_launcher(quiet=True)           # (what an earlier test may have left in the fake home)
shutil.rmtree(data, ignore_errors=True)

# --- the pure part -------------------------------------------------------------------------------------------------
check("run as a script there is nothing to install", appinstall.state() == "script" and appinstall.running_appimage() is None)
os.environ["APPIMAGE"] = str(downloaded)
check("run as an AppImage that is not installed: \"missing\"", appinstall.state() == "missing" and not appinstall.running_installed_copy())

src = Path(tempfile.mkdtemp(prefix="hm-src-"))
for name in ("settings.ini", "locations.json", "marks.json", "hideme-vpn-gui.log", "hideme-vpn-gui.log.1"):
    (src / name).write_text("mine:" + name)
(src / "tilecache").mkdir()
(src / "tilecache" / "1.png").write_text("tile")
real_user_dir = config.USER_DIR
config.USER_DIR = src
launcher.install_launcher(quiet=True)
check("install: the copy is in ~/.local/bin under a fixed name and can run", copy_file.name == "hideme-vpn-gui.AppImage" and copy_file.is_file() and os.access(copy_file, os.X_OK))
check("... it is the same file as the one that was downloaded, which is untouched", copy_file.read_text() == downloaded.read_text() and downloaded.exists())
text = entry.read_text()
check("... the menu entry starts the copy and is in the Internet section", f'Exec="{copy_file}"' in text and "Categories=Network;" in text, text)
check("... the state is \"installed\"", appinstall.state() == "installed" and appinstall.is_installed())
check("install: settings.ini, locations.json and marks.json come along, the log and the map pieces do not",
      sorted(p.name for p in data.iterdir()) == ["locations.json", "marks.json", "settings.ini"] and (data / "marks.json").read_text() == "mine:marks.json",
      sorted(p.name for p in data.iterdir()))
(src / "settings.ini").write_text("newer")
launcher.install_launcher(quiet=True)
check("a second install keeps the settings that are already there (kept settings win)", (data / "settings.ini").read_text() == "mine:settings.ini")
(data / "mine.txt").write_text("not ours")
os.environ["APPIMAGE"] = str(copy_file)
check("run as the installed copy: it knows it", appinstall.running_installed_copy())
launcher.install_launcher(quiet=True)
check("installing from the installed copy itself changes nothing and does not fail", copy_file.read_text() == downloaded.read_text())
os.environ["APPIMAGE"] = str(downloaded)
launcher.uninstall_launcher(quiet=True)
check("uninstall removes the entry and the copy, the settings stay (keep)", appinstall.state() == "missing" and not copy_file.exists() and not entry.exists() and (data / "settings.ini").exists())
appinstall.delete_settings(data)
check("delete removes the settings, the log and the map pieces, and leaves a file of the user's own (so the folder stays)",
      [p.name for p in data.iterdir()] == ["mine.txt"], sorted(p.name for p in data.iterdir()))
(data / "mine.txt").unlink()
(data / "tilecache").mkdir()
(data / "hideme-vpn-gui.log").write_text("x")
appinstall.delete_settings(data)
check("... and the folder goes when nothing else is in it", not data.exists())

# the deferred delete for the copy that uninstalls itself
data.mkdir(parents=True)
for name in ("settings.ini", "marks.json", "hideme-vpn-gui.log"):
    (data / name).write_text("x")
sleeper = subprocess.Popen(["sleep", "1.2"])
subprocess.Popen(appinstall.cleanup_command(data, sleeper.pid), start_new_session=True)
time.sleep(0.5)
check("the deferred delete waits for the program to end", (data / "settings.ini").exists())
sleeper.wait()
time.sleep(1.2)
check("... then removes the settings, the log and the folder", not data.exists())
config.USER_DIR = real_user_dir

# --- the button in Settings ----------------------------------------------------------------------------------------
w = gui.Window()
w.resize(*layouts.SIZES[layouts.COMPACT])
w.show()
t.pump(app, 0.1)
sp = w.settings_panel
sp.open()
sp.tabs.setCurrentIndex(3)
t.pump(app, 0.1)


def wait_for(cond, seconds=6.0):
    end = time.time() + seconds
    while time.time() < end and not cond():
        t.pump(app, 0.05)
    return cond()


check("not installed: the line says so and the button says Install", sp.btn_app.isVisible() and sp.btn_app.text() == "Install Hide.me VPN GUI to the system"
      and "not installed" in sp.app_line.text() and sp.app_note.isVisible() and "Internet section" in sp.app_note.text(), (sp.btn_app.text(), sp.app_line.text()))
check("the Settings panel still fits in the window with the longer Installs tab", sp.card.height() <= w.height() - 8, (sp.card.height(), w.height()))
w.appearance.settings.setValue("splash", True)
sp.btn_app.click()
check("a click installs: while it works the button is greyed out and the line says so", not sp.btn_app.isEnabled() and sp.app_line.text() == "Installing ...", sp.app_line.text())
check("... and it ends installed", wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled()), sp.app_line.text())
check("the button now says Uninstall, the line says it is installed", sp.btn_app.text() == "Uninstall Hide.me VPN GUI from the system" and sp.app_line.text() == tr("settings.app_installed"), (sp.btn_app.text(), sp.app_line.text()))
check("the note changed to what an uninstall does", "Removes Hide.me VPN GUI" in sp.app_note.text())
check("the settings came along into the installed copy's own folder", (data / "settings.ini").is_file(), sorted(p.name for p in data.iterdir()) if data.exists() else "no folder")
check("the log says it", "Hide.me VPN GUI is installed" in w.logw.toPlainText())

up = w.uninstall_panel
sp.btn_app.click()
t.pump(app, 0.1)
check("Uninstall asks first: Keep settings, Delete settings and Close", up.isVisible() and up.btn_keep.text() == "Keep settings" and up.btn_delete.text() == "Delete settings"
      and up.btn_close.isVisible() and not up.closing.isVisible() and appinstall.is_installed())
up.btn_close.click()
t.pump(app, 0.1)
check("Close changes nothing", not up.isVisible() and appinstall.is_installed() and sp.isVisible())
sp.btn_app.click()
t.pump(app, 0.05)
up.btn_keep.click()
check("Keep settings: it uninstalls", wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled()), sp.app_line.text())
check("... the copy and the entry are gone, the settings stay, the button says Install again",
      not copy_file.exists() and not entry.exists() and (data / "settings.ini").is_file() and sp.btn_app.text() == "Install Hide.me VPN GUI to the system")
(data / "settings.ini").write_text("kept for later")
sp.btn_app.click()
wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
check("a new install finds the kept settings and uses them", (data / "settings.ini").read_text() == "kept for later")
sp.btn_app.click()
t.pump(app, 0.05)
up.btn_delete.click()
check("Delete settings: it uninstalls and the data folder is gone", wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled()) and not data.exists(), sp.app_line.text())

# two different sets of settings: the user chooses
sp.btn_app.click()
wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
sp.btn_app.click()
t.pump(app, 0.05)
w.uninstall_panel.btn_keep.click()
wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled())
(data / "settings.ini").write_text("the old installed settings")
w.appearance.settings.setValue("splash", False)
w.appearance.settings.sync()
mine = (config.USER_DIR / "settings.ini").read_bytes()
check("the settings of the copy and the kept ones differ", appinstall.settings_differ(config.USER_DIR, data) == ["settings.ini"], appinstall.settings_differ(config.USER_DIR, data))
cp = w.choose_panel
sp.btn_app.click()
t.pump(app, 0.1)
check("install asks which settings to use: installed, this copy's, or Close", cp.isVisible() and cp.btn_installed.text() == "Use installed settings"
      and cp.btn_portable.text() == "Use this copy's settings" and cp.btn_close.isVisible() and not appinstall.is_installed())
cp.btn_close.click()
t.pump(app, 0.1)
check("Close: nothing is installed", not appinstall.is_installed() and not cp.isVisible())
sp.btn_app.click()
t.pump(app, 0.05)
cp.btn_installed.click()
check("Use installed settings: it installs and the old ones stay", wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
      and (data / "settings.ini").read_text() == "the old installed settings")
sp.btn_app.click()
t.pump(app, 0.05)
w.uninstall_panel.btn_keep.click()
wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled())
sp.btn_app.click()
t.pump(app, 0.05)
cp.btn_portable.click()
check("Use this copy's settings: it installs and its settings replace the old ones", wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
      and (data / "settings.ini").read_bytes() == mine)
check("the same settings on both sides: no question", appinstall.settings_differ(config.USER_DIR, data) == [])
a, b = Path(tempfile.mkdtemp(prefix="hm-a-")), Path(tempfile.mkdtemp(prefix="hm-b-"))
(a / "settings.ini").write_text("A")
(b / "settings.ini").write_text("B")
appinstall.copy_settings(a, b)
kept = (b / "settings.ini").read_text()
appinstall.copy_settings(a, b, overwrite=True)
check("copy_settings: without overwrite the target's file stays, with it the source's file replaces it", kept == "B" and (b / "settings.ini").read_text() == "A", kept)

# export at uninstall
(data / "marks.json").write_text('{"favorites": ["pl"]}')
real_dialog = installpanel.QFileDialog.getSaveFileName
target = home / "Export" / "mine"
target.parent.mkdir(exist_ok=True)
installpanel.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(target), "Zip (*.zip)"))
sp.btn_app.click()
t.pump(app, 0.1)
up = w.uninstall_panel
check("uninstall offers Export settings, enabled when there are settings", up.btn_export.text() == "Export settings ..." and up.btn_export.isEnabled())
up.btn_export.click()
t.pump(app, 0.1)
pack = target.with_name("mine.zip")
check("export: a zip with the settings, .zip added to the name", pack.is_file() and sorted(zipfile.ZipFile(pack).namelist()) == ["marks.json", "settings.ini"]
      and zipfile.ZipFile(pack).read("marks.json") == b'{"favorites": ["pl"]}', pack.exists())
check("... the window says where, and stays open to choose Keep or Delete", up.isVisible() and f"Exported to {pack}" in up.export_note.text(), up.export_note.text())
installpanel.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
up.export_state = None
up.btn_export.click()
check("a cancelled file window changes nothing", up.export_state is None and up.isVisible())
installpanel.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("/nonexistent-folder/x.zip", ""))
up.btn_export.click()
check("a place that cannot be written: the note says it failed", up.export_state and up.export_state[0] == "failed" and "Could not export" in up.export_note.text(), up.export_note.text())
check("while a file window is open the panel does not close itself", up.keep_open is False)
installpanel.QFileDialog.getSaveFileName = real_dialog
up.btn_keep.click()
wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled())
shutil.rmtree(data, ignore_errors=True)
sp.btn_app.click()
wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
shutil.rmtree(data, ignore_errors=True)
sp.btn_app.click()
t.pump(app, 0.1)
check("nothing to export: the button is greyed out", not up.btn_export.isEnabled())
up.btn_delete.click()
wait_for(lambda: not appinstall.is_installed() and sp.btn_app.isEnabled())

# the installed copy removes itself
sp.btn_app.click()
wait_for(lambda: appinstall.is_installed() and sp.btn_app.isEnabled())
os.environ["APPIMAGE"] = str(copy_file)
quits, spawned = [], []
w.quit_after_uninstall = lambda: quits.append(1)
real_popen = installpanel.subprocess.Popen
installpanel.subprocess.Popen = lambda args, **kw: spawned.append(args) if args[0] == "/bin/sh" else real_popen(args, **kw)   # (other programs, like the theme check, run as usual)
sp.btn_app.click()
t.pump(app, 0.05)
check("the installed copy warns that it closes", up.isVisible() and up.closing.isVisible())
up.btn_delete.click()
wait_for(lambda: not copy_file.exists() and sp.btn_app.isEnabled())
check("it removes the entry and itself at once, the settings later (a program that ends first)",
      not entry.exists() and data.exists() and len(spawned) == 1 and f"kill -0 {os.getpid()}" in spawned[0][-1] and str(data) in spawned[0][-1], spawned)
check("... and then closes", wait_for(lambda: quits == [1], 3.0))
installpanel.subprocess.Popen = real_popen
shutil.rmtree(data, ignore_errors=True)

# a failure shows in the line and in the log
os.environ["APPIMAGE"] = str(downloaded)
real_install = launcher.install_launcher


def broken(quiet=False, **kw):
    raise OSError("No space left on device")


launcher.install_launcher = broken
sp.refresh_app()
sp.btn_app.click()
wait_for(lambda: sp.btn_app.isEnabled())
check("a failed install: the line says why, the button is back, the log has it", "No space left on device" in sp.app_line.text() and sp.btn_app.isEnabled()
      and "Could not install" in w.logw.toPlainText(), sp.app_line.text())
launcher.install_launcher = real_install

# a script cannot install an AppImage
os.environ.pop("APPIMAGE")
sp.set_app_busy("", "")
check("run as a script: no button, a line that says where it works", not sp.btn_app.isVisible() and not sp.app_note.isVisible() and "--install" in sp.app_line.text(), sp.app_line.text())

t.finish()
