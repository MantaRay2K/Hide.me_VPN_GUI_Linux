"""2.5: Auto start at boot (an entry in the autostart folder), what it starts (installed copy, the AppImage that runs, or the script),
the repair at every start, the switch in Settings > General, and what install / uninstall do to it. XDG_CONFIG_HOME and HOME are the
fake ones of tests/env.sh; the AppImage is a small fake file."""
import os
import shutil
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
from data_hm_vpn import appinstall, autostart, config, launcher, layouts  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
launcher.uninstall_launcher(quiet=True)
shutil.rmtree(appinstall.installed_data_dir(), ignore_errors=True)
entry = autostart.entry_path()
entry.unlink(missing_ok=True)
copy_file = appinstall.installed_copy()

# --- the pure part ---------------------------------------------------------------------------------------------------
check("the entry is in the autostart folder of the desktop", entry == Path(os.environ["XDG_CONFIG_HOME"]) / "autostart" / "hideme-vpn-gui.desktop", entry)
check("it is off to begin with", not autostart.is_on())
check("run as a script it starts Python with the script", autostart.command() == f'"{__import__("sys").executable}" "{config.SCRIPT_FILE}"', autostart.command())
os.environ["APPIMAGE"] = str(downloaded)
check("run as an AppImage that is not installed it starts that file", autostart.command() == f'"{downloaded}"', autostart.command())
autostart.enable()
text = entry.read_text()
check("on: the entry is there and says what to start, with the autostart lines of GNOME and KDE",
      autostart.is_on() and f'Exec="{downloaded}"' in text and "Type=Application" in text and "X-GNOME-Autostart-enabled=true" in text
      and "X-KDE-autostart-after=panel" in text and "Terminal=false" in text, text)
check("... it has the translated name and comment lines like the menu entry", "Comment[el]=" in text and "GenericName=" in text)
check("nothing is left half written", not list(entry.parent.glob("*.part")))
check("refresh: nothing to do while it already starts the right thing", autostart.refresh() is False)
other = home / "Elsewhere" / "hideme-vpn-gui-2.6-x86_64.AppImage"
other.parent.mkdir(parents=True, exist_ok=True)
other.write_text("x")
os.environ["APPIMAGE"] = str(other)
check("refresh: the file was moved (it runs from a new place now): the entry follows", autostart.refresh() is True and f'Exec="{other}"' in entry.read_text())
os.environ["APPIMAGE"] = str(downloaded)
launcher.install_launcher(quiet=True)
check("installed to the system, the entry should start the installed copy, whatever file runs", autostart.command() == f'"{copy_file}"')
check("refresh: after an install the entry follows to the installed copy", autostart.refresh() is True and autostart.points_to_installed_copy())
launcher.uninstall_launcher(quiet=True)
check("uninstall removes an entry that started the installed copy (it would start nothing)", not autostart.is_on())
launcher.install_launcher(quiet=True)
autostart.enable()                                          # (installed: it starts the installed copy)
os.environ["APPIMAGE"] = str(other)
launcher.uninstall_launcher(quiet=True)
check("... also when another file is the one running", not autostart.is_on())
autostart.enable()                                          # (nothing installed: it starts `other`)
launcher.install_launcher(quiet=True)                       # (an install by itself does not touch the entry)
launcher.uninstall_launcher(quiet=True)
check("an entry that starts a file of its own is left alone by an uninstall", autostart.is_on() and f'Exec="{other}"' in entry.read_text(), entry.read_text()[-160:])
shutil.rmtree(appinstall.installed_data_dir(), ignore_errors=True)
check("refresh with the option off does not switch it on", (autostart.disable(), autostart.refresh())[1] is False and not autostart.is_on())
autostart.disable()
check("off removes the entry, and again is no error", not autostart.is_on())

# --- the switch in Settings > General ----------------------------------------------------------------------------
os.environ["APPIMAGE"] = str(downloaded)
w = gui.Window()
w.resize(*layouts.SIZES[layouts.COMPACT])
w.show()
t.pump(app, 0.1)
sp = w.settings_panel
sp.open()
t.pump(app, 0.1)
check("the option is in General, off by default, with its name and a tooltip", sp.auto_switch.isVisible() and not sp.auto_switch.isChecked()
      and sp.auto_label.text() == "Auto start Hide.me VPN GUI at boot" and sp.auto_switch.toolTip() == sp.auto_label.toolTip() and sp.auto_switch.toolTip().count("\n") == 3, sp.auto_label.text())
check("the Settings panel still fits in the window with the seventh row", sp.card.height() <= w.height() - 8, (sp.card.height(), w.height()))
sp.auto_switch.setChecked(True)
t.pump(app, 0.05)
check("switch on: the entry is made and the log says what starts", autostart.is_on() and f'Exec="{downloaded}"' in entry.read_text() and "Auto start at boot: on" in w.logw.toPlainText(), w.logw.toPlainText()[-200:])
sp.dismiss()
sp.open()
check("the panel shows it on when it opens again", sp.auto_switch.isChecked())
entry.unlink()
sp.dismiss()
sp.open()
check("an entry deleted by hand: the switch shows it off", not sp.auto_switch.isChecked())
sp.auto_switch.setChecked(True)
t.pump(app, 0.05)
sp.auto_switch.setChecked(False)
t.pump(app, 0.05)
check("switch off removes the entry", not autostart.is_on() and "Auto start at boot: off" in w.logw.toPlainText())

# installing with it on: the entry moves to the installed copy
sp.auto_switch.setChecked(True)
t.pump(app, 0.05)
sp.tabs.setCurrentIndex(3)
t.pump(app, 0.05)
sp.btn_app.click()
end = time.time() + 6
while time.time() < end and not (appinstall.is_installed() and sp.btn_app.isEnabled()):
    t.pump(app, 0.05)
check("install to the system with auto start on: the entry starts the installed copy now", autostart.points_to_installed_copy() and f'Exec="{copy_file}"' in entry.read_text())
sp.btn_app.click()
t.pump(app, 0.05)
w.uninstall_panel.btn_keep.click()
end = time.time() + 6
while time.time() < end and not (not appinstall.is_installed() and sp.btn_app.isEnabled()):
    t.pump(app, 0.05)
check("uninstall: the entry is gone and the switch shows it off", not autostart.is_on() and (sp.dismiss(), sp.open(), not sp.auto_switch.isChecked())[2])
shutil.rmtree(appinstall.installed_data_dir(), ignore_errors=True)

# --- start hidden in the system tray ----------------------------------------------------------------------------------
check("the command line gets --hidden only when asked", autostart.command(True) == autostart.command() + " --hidden" and "--hidden" not in autostart.command())
autostart.enable(True)
check("an entry made with it ends in --hidden", f'Exec="{downloaded}" --hidden' in entry.read_text())
check("refresh(False) takes it out again, refresh(True) puts it back", autostart.refresh(False) is True and "--hidden" not in entry.read_text()
      and autostart.refresh(True) is True and "--hidden" in entry.read_text())
launcher.install_launcher(quiet=True)
autostart.enable(True)
check("an entry for the installed copy still counts as one when it has --hidden", autostart.points_to_installed_copy())
launcher.uninstall_launcher(quiet=True)
check("... and an uninstall removes it", not autostart.is_on())
shutil.rmtree(appinstall.installed_data_dir(), ignore_errors=True)
autostart.disable()
from data_hm_vpn import trayicon  # noqa: E402
sp.dismiss()
sp.state["tray_ok"] = lambda: True
sp.open()
t.pump(app, 0.05)
check("the hidden-start option is in General, off by default, greyed out while auto start is off",
      sp.hidden_switch.isVisible() and not sp.hidden_switch.isChecked() and not sp.hidden_switch.isEnabled()
      and sp.hidden_label.text() == "Auto start hidden in the system tray" and sp.hidden_switch.toolTip().count("\n") == 3, sp.hidden_label.text())
sp.auto_switch.setChecked(True)
t.pump(app, 0.05)
check("... and while the tray option is off", not sp.hidden_switch.isEnabled())
trayicon.set_wanted(w.appearance.settings, True)
sp.refresh()
check("auto start on and the tray option on: it can be switched", sp.hidden_switch.isEnabled())
sp.hidden_switch.setChecked(True)
t.pump(app, 0.05)
check("switch on: the setting is kept and the entry gets --hidden", autostart.hidden_wanted(w.appearance.settings) and "--hidden" in entry.read_text(), entry.read_text()[-120:])
sp.hidden_switch.setChecked(False)
t.pump(app, 0.05)
check("switch off: --hidden is taken out", not autostart.hidden_wanted(w.appearance.settings) and "--hidden" not in entry.read_text())
sp.hidden_switch.setChecked(True)
t.pump(app, 0.05)
sp.auto_switch.setChecked(False)
t.pump(app, 0.05)
check("auto start off removes the entry; the choice is kept but greyed out", not autostart.is_on() and sp.hidden_switch.isChecked() and not sp.hidden_switch.isEnabled())
sp.auto_switch.setChecked(True)
t.pump(app, 0.05)
check("auto start on again: the entry starts hidden again", "--hidden" in entry.read_text())
sp.auto_switch.setChecked(False)
t.pump(app, 0.05)
w.tray.in_use = lambda: True
check("--hidden with a tray icon: it stays in the tray (no window)", w.start_hidden() is True and "Started hidden in the system tray" in w.logw.toPlainText())
w.tray.in_use = lambda: False
check("--hidden without a tray icon: the window opens as usual", w.start_hidden() is False and "--hidden ignored" in w.logw.toPlainText())
autostart.disable()
trayicon.set_wanted(w.appearance.settings, False)
sp.dismiss()

# --- the repair at start, and a failure -----------------------------------------------------------------------------
autostart.enable()
entry.write_text(entry.read_text().replace(str(downloaded), "/gone/old-place.AppImage"))
w2 = gui.Window()
check("every start repairs an entry that would start something else, and says so", f'Exec="{downloaded}"' in entry.read_text() and "the entry now starts" in w2.logw.toPlainText(), entry.read_text()[-120:])
autostart.disable()
shutil.rmtree(entry.parent, ignore_errors=True)
entry.parent.write_text("a file where the folder should be")
sp.dismiss()
sp.open()
sp.auto_switch.setChecked(True)
t.pump(app, 0.1)
check("when the entry cannot be made: the log says so and the switch goes back off", not autostart.is_on() and not sp.auto_switch.isChecked() and "Could not change the auto start entry" in w.logw.toPlainText())
entry.parent.unlink()

t.finish()
