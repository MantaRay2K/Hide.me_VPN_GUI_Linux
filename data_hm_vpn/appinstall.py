"""Install / uninstall of the AppImage into the system (2.5). No Qt here (launcher.py, which runs before Qt, uses it too).

"Installed" means: the menu entry (the Internet section of the application launcher) and the copy of the AppImage that it starts,
~/.local/bin/hideme-vpn-gui.AppImage, are both there. The copy has a fixed name without a version, so a newer version can take
its place later without the menu entry ever changing. The file the user downloaded is never touched.

The settings (settings.ini, locations.json, marks.json) are kept next to the AppImage file (portable), so the installed copy has its
own data_hm_vpn folder in ~/.local/bin. Install brings a copy of the current settings over (what is already there from an earlier
install stays: kept settings win); uninstall can keep or delete them.
"""
import os
import shlex
import shutil
import zipfile
from pathlib import Path

from data_hm_vpn.config import APP_ID, DATA_DIR

SETTINGS_FILES = ("settings.ini", "locations.json", "marks.json")     # what install copies over
OTHER_DATA = ("hideme-vpn-gui.log*", "tilecache")                       # what "delete" removes besides them (the log, the map pieces)


def running_appimage():
    """The AppImage file this program runs from, or None (running as a script)."""
    path = os.environ.get("APPIMAGE")
    return Path(path) if path else None


def installed_copy():
    return Path.home() / ".local" / "bin" / f"{APP_ID}.AppImage"


def menu_entry():
    return Path.home() / ".local" / "share" / "applications" / f"{APP_ID}.desktop"


def installed_data_dir():
    """The data_hm_vpn folder of the installed copy (next to it, like for every AppImage)."""
    return installed_copy().parent / DATA_DIR.name


def is_installed():
    return installed_copy().is_file() and menu_entry().is_file()


def running_installed_copy():
    """True when this program is the installed copy itself (not the file that was downloaded)."""
    mine = running_appimage()
    return bool(mine) and mine.resolve() == installed_copy().resolve()


def state():
    """\"script\" (not an AppImage: nothing to install), \"installed\" or \"missing\"."""
    if running_appimage() is None:
        return "script"
    return "installed" if is_installed() else "missing"


def has_settings(folder):
    return any((Path(folder) / name).is_file() for name in SETTINGS_FILES)


def settings_differ(source, target):
    """The settings files that both folders have and that are not the same: the two sets disagree (the install asks which to use)."""
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        return []
    return [name for name in SETTINGS_FILES if (source / name).is_file() and (target / name).is_file()
            and (source / name).read_bytes() != (target / name).read_bytes()]


def copy_settings(source, target, overwrite=False):
    """Copy settings.ini, locations.json and marks.json from folder `source` to folder `target`. What `target` already has stays,
    unless `overwrite` (the user chose the settings of the copy that installs). Returns the names copied."""
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        return []
    copied = []
    for name in SETTINGS_FILES:
        if (source / name).is_file() and (overwrite or not (target / name).exists()):
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target / name)
            copied.append(name)
    return copied


def export_settings(folder, destination):
    """Pack the settings in `folder` into the zip file `destination`. Returns the names packed; no settings is an OSError."""
    folder = Path(folder)
    names = [name for name in SETTINGS_FILES if (folder / name).is_file()]
    if not names:
        raise OSError("there are no settings to export")
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as pack:
        for name in names:
            pack.write(folder / name, name)
    return names


def delete_settings(folder):
    """Remove the settings, the log and the map pieces from `folder`, then the folder itself if nothing else is in it."""
    folder = Path(folder)
    for name in SETTINGS_FILES:
        (folder / name).unlink(missing_ok=True)
    for pattern in OTHER_DATA:
        for item in folder.glob(pattern):
            shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass                          # something of the user's is in it: it stays


def cleanup_command(folder, pid):
    """A shell command (for subprocess) that waits until process `pid` has ended and then deletes the settings in `folder`.
    For the installed copy that uninstalls itself: while it runs it still writes its log and settings."""
    names = " ".join([*SETTINGS_FILES, *OTHER_DATA])          # (the patterns stay unquoted: the shell expands them)
    script = (f"while kill -0 {int(pid)} 2>/dev/null; do sleep 0.3; done; "
              f"cd {shlex.quote(str(folder))} 2>/dev/null && rm -rf {names}; "
              f"rmdir {shlex.quote(str(folder))} 2>/dev/null; true")
    return ["/bin/sh", "-c", script]
