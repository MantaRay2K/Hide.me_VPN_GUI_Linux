"""Auto start at boot (2.5): an entry in the desktop's autostart folder. No Qt here.

The truth is the entry file itself (~/.config/autostart/hideme-vpn-gui.desktop): the switch in Settings shows whether it is there,
so deleting it by hand just switches the option off. What the entry starts:
  - the installed copy (~/.local/bin/hideme-vpn-gui.AppImage) when hide.me VPN GUI is installed to the system: the fixed name that
    survives updates;
  - otherwise the AppImage file that runs now, or, run as a script, Python with the script.
With "start hidden in the system tray" the entry's command line ends in --hidden: the program then starts without a window when
the tray icon is there (a start by hand never carries it).
Every start of the program with the option on rewrites the entry when it would start something else now (the file was moved, or
installed in the meantime), so it repairs itself. Uninstalling removes an entry that starts the installed copy.
"""
import os
import sys
from pathlib import Path

from data_hm_vpn import appinstall, launcher
from data_hm_vpn.config import APP_ID, SCRIPT_FILE

HIDDEN_KEY = "autostart_hidden"                 # settings.ini: start hidden in the tray (default off)
EXTRA = "X-GNOME-Autostart-enabled=true\nX-KDE-autostart-after=panel\n"     # (KDE: after the panel, so that the tray icon has its place)


def entry_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart" / f"{APP_ID}.desktop"


def hidden_wanted(settings):
    return settings.value(HIDDEN_KEY, False, type=bool)


def set_hidden_wanted(settings, on):
    settings.setValue(HIDDEN_KEY, bool(on))


def command(hidden=False, appimage=None):
    """The Exec line of the entry: what starts at boot (with --hidden: without a window, in the tray).
    `appimage`: the file to start instead of the one that runs now (after an update that saved a new portable file)."""
    if appinstall.is_installed():
        text = f'"{appinstall.installed_copy()}"'
    elif appimage or appinstall.running_appimage():
        text = f'"{appimage or appinstall.running_appimage()}"'
    else:
        text = f'"{sys.executable}" "{SCRIPT_FILE}"'
    return text + (" --hidden" if hidden else "")


def entry_text(hidden=False, appimage=None):
    icon = APP_ID if (Path.home() / ".local/share/icons/hicolor/256x256/apps" / f"{APP_ID}.png").is_file() else "network-vpn"
    return launcher.desktop_text(None, icon, command=command(hidden, appimage), extra=EXTRA)


def is_on():
    return entry_path().is_file()


def points_to_installed_copy():
    try:
        return f'"{appinstall.installed_copy()}"' in entry_path().read_text()
    except OSError:
        return False


def enable(hidden=False, appimage=None):
    path = entry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    half = path.with_name(path.name + ".part")
    half.write_text(entry_text(hidden, appimage))
    os.replace(half, path)


def disable():
    entry_path().unlink(missing_ok=True)


def refresh(hidden=False, appimage=None):
    """With the option on: make the entry start what would start now. True when it was rewritten."""
    if not is_on():
        return False
    try:
        if entry_path().read_text() == entry_text(hidden, appimage):
            return False
        enable(hidden, appimage)
    except OSError:
        return False
    return True
