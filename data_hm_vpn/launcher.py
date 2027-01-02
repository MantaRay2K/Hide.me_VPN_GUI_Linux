"""Menu entry: --install / --uninstall (runs before Qt is imported, so no Qt in here)."""
import os
import shutil
import subprocess
from pathlib import Path

from data_hm_vpn import appinstall, config, i18n
from data_hm_vpn.config import APP_ID, DATA_DIR, ICON_FILE, SCRIPT_FILE

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=Hide.me VPN
{generic}
{comment}
Exec={exec}
Icon={icon}
Terminal=false
{extra}Categories=Network;Security;
StartupWMClass={app_id}
"""


def desktop_lines(field, key, default):
    """`Field=English` and one `Field[xx]=text` per built-in language: the desktop picks its own language.
    (Also used by packaging/build-appimage.sh for the AppImage's menu entry.)"""
    texts = i18n.builtin(key)
    lines = [f"{field}={texts.pop('en', default)}"]
    lines += [f"{field}[{code}]={text}" for code, text in texts.items()]
    return "\n".join(line.replace("\\", "\\\\") for line in lines)    # a backslash is an escape in .desktop files


def desktop_text(target, icon, command=None, extra=""):
    """The menu entry. `command`: the whole Exec line when it is not just one program in quotes; `extra`: more lines (autostart)."""
    return DESKTOP_ENTRY.format(
        exec=command or f'"{target}"', extra=extra, app_id=APP_ID, icon=icon,
        generic=desktop_lines("GenericName", "desktop.generic_name", "VPN Control"),
        comment=desktop_lines("Comment", "desktop.comment", "Start, stop and enable Hide.me VPN locations"))


def clean_env():
    """Environment for system tools (systemctl, pkexec, ...): drop anything an
    AppImage/bundled Python may have set that could confuse host binaries."""
    env = dict(os.environ)
    for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH"):
        env.pop(key, None)
    return env


def desktop_file_installed():
    """True if hideme-vpn-gui.desktop is in a standard applications folder."""
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    roots = [data_home] + [Path(d) for d in data_dirs.split(":") if d]
    return any((r / "applications" / f"{APP_ID}.desktop").is_file() for r in roots)


# --------------------------------------------------------------------------
# Install / uninstall launcher (runs before Qt is imported)
# --------------------------------------------------------------------------
def install_launcher(quiet=False, overwrite_settings=False):
    """Install the menu entry and the program. Returns the program's path. quiet: print nothing (the Settings button uses it)."""
    home = Path.home()
    bin_dir = home / ".local" / "bin"
    app_dir = home / ".local" / "share" / "applications"
    icon_dir = home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps"
    lib_dir = home / ".local" / "share" / APP_ID  # the script and its data_hm_vpn/ folder
    for d in (bin_dir, app_dir):
        d.mkdir(parents=True, exist_ok=True)

    appimage = os.environ.get("APPIMAGE")  # set by the AppImage runtime
    if appimage:  # one self-contained file
        source, target = Path(appimage), bin_dir / f"{APP_ID}.AppImage"
        if source.resolve() != target.resolve():
            half = target.with_name(target.name + ".part")      # (a copy that is running cannot be written over, but it can be replaced)
            shutil.copy2(source, half)
            half.chmod(0o755)
            os.replace(half, target)
        target.chmod(0o755)
        appinstall.copy_settings(config.USER_DIR, target.parent / DATA_DIR.name, overwrite=overwrite_settings)      # the settings come along (kept ones stay)
    else:  # copy script + data_hm_vpn/, and put a link to it in ~/.local/bin
        source, script = SCRIPT_FILE, lib_dir / f"{APP_ID}.py"
        if source != script.resolve():
            shutil.copytree(DATA_DIR, lib_dir / DATA_DIR.name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "settings.ini", "locations.json", "marks.json", "hideme-vpn-gui.log*"))
            shutil.copy2(source, script)
        script.chmod(0o755)
        target = bin_dir / APP_ID
        target.unlink(missing_ok=True)  # 1.0 left a plain copy here
        target.symlink_to(script)

    icon = "network-vpn"
    if ICON_FILE.exists():
        icon_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ICON_FILE, icon_dir / f"{APP_ID}.png")
        icon = APP_ID
    (app_dir / f"{APP_ID}.desktop").write_text(
        desktop_text(target, icon)
    )
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(app_dir)], check=False, env=clean_env())
    if not quiet:
        print(f"Installed. Look for “Hide.me VPN” in your application menu.\n  {target}")
    return target


def uninstall_launcher(quiet=False):
    """Remove the menu entry, the icon and the program. The settings next to an AppImage copy stay (appinstall.delete_settings)."""
    home = Path.home()
    from data_hm_vpn import autostart       # (here: autostart.py needs this file)
    if autostart.points_to_installed_copy():
        autostart.disable()                 # it would start something that is gone
    for p in (
        home / ".local" / "bin" / APP_ID,
        home / ".local" / "bin" / f"{APP_ID}.AppImage",
        home / ".local" / "bin" / f"{APP_ID}.AppImage.old",       # (kept by an update for one round)
        home / ".local" / "bin" / f"{APP_ID}.AppImage.part",
        home / ".local" / "share" / "applications" / f"{APP_ID}.desktop",
        home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
    ):
        p.unlink(missing_ok=True)
    lib_dir = home / ".local" / "share" / APP_ID
    shutil.rmtree(lib_dir / DATA_DIR.name, ignore_errors=True)
    (lib_dir / f"{APP_ID}.py").unlink(missing_ok=True)
    if lib_dir.is_dir() and not any(lib_dir.iterdir()):
        lib_dir.rmdir()
    if not quiet:
        print("Removed.")
