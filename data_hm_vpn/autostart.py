"""Auto start at boot (2.5): an entry in the desktop's autostart folder. No Qt here.

The truth is the entry file itself (~/.config/autostart/hideme-vpn-gui.desktop): the switch in Settings shows whether it is there,
so deleting it by hand just switches the option off. What the entry starts:
  - the installed copy (~/.local/bin/hideme-vpn-gui.AppImage) when hide.me VPN GUI is installed to the system: the fixed name that
    survives updates;
  - otherwise the AppImage file that runs now, or, run as a script, Python with the script.
Every start of the program with the option on rewrites the entry when it would start something else now (the file was moved, or
installed in the meantime), so it repairs itself. Uninstalling removes an entry that starts the installed copy.
"""
import os
import sys
from pathlib import Path

from data_hm_vpn import appinstall, launcher
from data_hm_vpn.config import APP_ID, SCRIPT_FILE

EXTRA = "X-GNOME-Autostart-enabled=true\nX-KDE-autostart-after=panel\n"     # (KDE: after the panel, so that the tray icon has its place)


def entry_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / f"{APP_ID}.desktop"


def command():
    """The Exec line of the entry: what starts at boot."""
    if appinstall.is_installed():
        return f'"{appinstall.installed_copy()}"'
    mine = appinstall.running_appimage()
    if mine:
        return f'"{mine}"'
    return f'"{sys.executable}" "{SCRIPT_FILE}"'


def entry_text():
    icon = APP_ID if (Path.home() / ".local/share/icons/hicolor/256x256/apps" / f"{APP_ID}.png").is_file() else "network-vpn"
    return launcher.desktop_text(None, icon, command=command(), extra=EXTRA)


def is_on():
    return entry_path().is_file()


def points_to_installed_copy():
    try:
        return f'"{appinstall.installed_copy()}"' in entry_path().read_text()
    except OSError:
        return False


def enable():
    path = entry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_name(path.name + ".part")
    half.write_text(entry_text())
    os.replace(half, path)


def disable():
    entry_path().unlink(missing_ok=True)


def refresh():
    """With the option on: make the entry start what would start now. True when it was rewritten."""
    if not is_on():
        return False
    try:
        if entry_path().read_text() == entry_text():
            return False
        enable()
    except OSError:
        return False
    return True
