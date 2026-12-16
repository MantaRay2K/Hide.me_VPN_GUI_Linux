#!/usr/bin/python3
"""hide.me VPN GUI

A small Qt front-end for the systemd units installed by the hide.me Linux CLI
client (hide.me@<location>.service).

Built by MantaRay2K with Claude AI assist. License: GPL-3.0.

    python3 hideme-vpn-gui.py              run the app
    python3 hideme-vpn-gui.py --install    add it to the application menu
    python3 hideme-vpn-gui.py --uninstall  remove it again
    python3 hideme-vpn-gui.py --version    print the version
    sudo python3 hideme-vpn-gui.py --install-polkit    own message and icon in the password window
    sudo python3 hideme-vpn-gui.py --uninstall-polkit  remove them again

Requires PyQt6:  sudo dnf install python3-pyqt6
(The AppImage build bundles Python and PyQt6, so it needs nothing.)
"""

import glob
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

__version__ = "1.2"
APP_ID = "hideme-vpn-gui"
APP_TITLE = "hide.me VPN GUI"
CREDIT = "Built by MantaRay2K with Claude AI assist"
LICENSE_NAME = "GPL-3.0"
AUTHOR = "MantaRay2K"                           # linked to the repository in the footer
REPO_URL = "https://github.com/MantaRay2K/Hide.me_VPN_GUI_Linux"
RELEASES_URL = REPO_URL + "/releases"           # "Go to Releases" in the update window
LATEST_URL = RELEASES_URL + "/latest"           # redirects to the newest release (no API limit)
LICENSE_URL = REPO_URL + "/blob/main/LICENSE"   # opened by the license in the footer
UNIT_DIR = Path("/etc/systemd/system")
SCRIPT_DIR = Path(__file__).resolve().parent     # resolve: --install links to us
DATA_DIR = SCRIPT_DIR / "data_hm_vpn"
IMAGES_DIR = DATA_DIR / "images"


def user_dir():
    """Where settings are saved. Portable: data_hm_vpn/ travels with the app.

    An AppImage is read-only inside, so there the folder sits next to the
    .AppImage file. If neither can be written, ~/.config is used instead."""
    folder = DATA_DIR
    appimage, appdir = os.environ.get("APPIMAGE"), os.environ.get("APPDIR")
    if appimage and appdir and SCRIPT_DIR.is_relative_to(Path(appdir).resolve()):
        base = Path(appimage).resolve().parent
        if base == Path.home() / ".local" / "bin":   # --install: keep ~/.local/bin clean
            base = Path.home() / ".local" / "share" / APP_ID
        folder = base / DATA_DIR.name
    probe = folder
    while not probe.exists():
        probe = probe.parent
    if os.access(probe, os.W_OK):
        return folder
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_ID


USER_DIR = user_dir()
CACHE_FILE = USER_DIR / "locations.json"
API_URL = "https://api.hide.me/v1/network/free/en"
ICON_FILE = IMAGES_DIR / "app_icon.png"
SPLASH_FILE = IMAGES_DIR / "splash.png"
BAR_FILE = IMAGES_DIR / "loading_bar.png"
SPLASH_MS = 3000       # the loading bar fills in this time
FADE_MS = 1000         # then the splash screen fades out
SPLASH_WIDTH = 640     # on-screen width; the height follows the picture
FLATPAK_ID = os.environ.get("FLATPAK_ID")               # set inside a Flatpak sandbox
IN_FLATPAK = Path("/.flatpak-info").exists()
# Inside a Flatpak the sandbox cannot see the host's systemd or polkit, so
# host commands go through flatpak-spawn (needs --talk-name=org.freedesktop.Flatpak).
HOST = ["flatpak-spawn", "--host"] if IN_FLATPAK else []

# --------------------------------------------------------------------------
# Locations: short code used after "hide.me@"  ->  display name.
# Built from public data on hide.me's network (57 countries). Use the
# "Update list" button to refresh it from hide.me, or edit it by hand.
# --------------------------------------------------------------------------
COUNTRIES = {
    "al": "Albania", "ar": "Argentina", "au": "Australia", "at": "Austria",
    "bd": "Bangladesh", "be": "Belgium", "br": "Brazil", "bg": "Bulgaria",
    "kh": "Cambodia", "ca": "Canada", "cl": "Chile", "co": "Colombia",
    "hr": "Croatia", "cz": "Czechia", "dk": "Denmark", "eg": "Egypt",
    "fi": "Finland", "fr": "France", "de": "Germany", "gr": "Greece",
    "hk": "Hong Kong", "hu": "Hungary", "is": "Iceland", "id": "Indonesia",
    "ie": "Ireland", "it": "Italy", "jp": "Japan", "lt": "Lithuania",
    "lu": "Luxembourg", "my": "Malaysia", "mx": "Mexico", "md": "Moldova",
    "nl": "Netherlands", "nz": "New Zealand", "no": "Norway", "pe": "Peru",
    "ph": "Philippines", "pl": "Poland", "pt": "Portugal", "ro": "Romania",
    "sa": "Saudi Arabia", "rs": "Serbia", "sg": "Singapore", "sk": "Slovakia",
    "za": "South Africa", "kr": "South Korea", "es": "Spain", "se": "Sweden",
    "ch": "Switzerland", "tw": "Taiwan", "th": "Thailand", "tr": "Turkey",
    "ua": "Ukraine", "ae": "United Arab Emirates", "uk": "United Kingdom",
    "us": "United States", "vn": "Vietnam",
}

CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
HOST_RE = re.compile(r"^(?:free-)?([a-z]{2})(?:-v[46])?\.hideservers\.net$", re.I)

START_SINGLE = r"""
for u in $(systemctl list-units 'hide.me@*' --plain --no-legend --no-pager | awk '$3=="active"||$3=="activating"{print $1}'); do
  [ "$u" = "@UNIT@" ] || systemctl stop "$u"
done
systemctl start @UNIT@
"""
ENABLE_SINGLE = r"""
for u in $(find @DIR@ -mindepth 2 -maxdepth 2 -name 'hide.me@?*.service' -printf '%f\n' | sort -u); do
  [ "$u" = "@UNIT@" ] || systemctl disable "$u"
done
systemctl enable @UNIT@
"""

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=hide.me VPN
GenericName=VPN Control
Comment=Start, stop and enable hide.me VPN locations
Exec="{exec}"
Icon={icon}
Terminal=false
Categories=Network;Security;
StartupWMClass={app_id}
"""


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
def install_launcher():
    if IN_FLATPAK:
        print("Not needed: the Flatpak installs its own menu entry.")
        return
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
            shutil.copy2(source, target)
        target.chmod(0o755)
    else:  # copy script + data_hm_vpn/, and put a link to it in ~/.local/bin
        source, script = Path(__file__).resolve(), lib_dir / f"{APP_ID}.py"
        if source != script.resolve():
            shutil.copytree(DATA_DIR, lib_dir / DATA_DIR.name, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", "settings.ini", "locations.json"))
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
        DESKTOP_ENTRY.format(exec=target, app_id=APP_ID, icon=icon)
    )
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(app_dir)], check=False, env=clean_env())
    print(f"Installed. Look for “hide.me VPN” in your application menu.\n  {target}")


def uninstall_launcher():
    home = Path.home()
    for p in (
        home / ".local" / "bin" / APP_ID,
        home / ".local" / "bin" / f"{APP_ID}.AppImage",
        home / ".local" / "share" / "applications" / f"{APP_ID}.desktop",
        home / ".local" / "share" / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png",
    ):
        p.unlink(missing_ok=True)
    lib_dir = home / ".local" / "share" / APP_ID
    shutil.rmtree(lib_dir / DATA_DIR.name, ignore_errors=True)
    (lib_dir / f"{APP_ID}.py").unlink(missing_ok=True)
    if lib_dir.is_dir() and not any(lib_dir.iterdir()):
        lib_dir.rmdir()
    print("Removed.")


# --------------------------------------------------------------------------
# Password window: a polkit policy and a small root helper (one-time install)
#
# Without them the commands run through pkexec and the password window only says "run /bin/sh as
# root". --install-polkit (run as root) puts three files in system folders: a helper that can only
# start, stop, enable and disable hide.me locations; a polkit policy that gives that helper its own
# message and icon and keeps the password for a few minutes; and the icon. The app uses the helper
# only while it is there and exactly as this version writes it.
# --------------------------------------------------------------------------
POLKIT_ID = "io.github.hidemevpngui.HideMeVpnGui.control"
POLKIT_ROOT = Path(os.environ.get("HIDEME_POLKIT_ROOT") or "/")  # the tests install into a temp folder
SYSTEMCTL = "/usr/bin/systemctl"
POLKIT_MESSAGE = "hide.me VPN GUI needs your password to start, stop or change a VPN connection"

HELPER_SH = r"""#!/bin/sh
# hide.me VPN GUI helper. Polkit (pkexec) runs it as root for hide.me VPN GUI. It does only this:
#   start LOCATION       stop the other hide.me locations, then start this one
#   stop LOCATION...     stop these locations
#   enable LOCATION      turn off start at boot for the others, then turn it on for this one
#   disable LOCATION...  turn off start at boot for these locations
# A LOCATION is a short code such as pl or de; anything else is refused.
# Installed by:  hideme-vpn-gui.py --install-polkit
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
SYSTEMCTL=@SYSTEMCTL@
UNIT_DIR=@UNIT_DIR@

fail() { echo "hideme-vpn-gui-helper: $1" >&2; exit 2; }

action=$1
[ "$#" -ge 2 ] || fail "usage: start|stop|enable|disable LOCATION..."
shift
[ "$#" -le 20 ] || fail "too many locations"
units=""
for code in "$@"; do
  case "$code" in
    ""|-*|*[!abcdefghijklmnopqrstuvwxyz0123456789-]*) fail "not a location: $code" ;;
  esac
  [ "${#code}" -le 41 ] || fail "not a location: $code"
  units="$units hide.me@$code.service"
done
case "$action" in
  start|enable) [ "$#" -eq 1 ] || fail "$action needs exactly one location" ;;
esac
unit="hide.me@$1.service"

case "$action" in
  start)
    for u in $("$SYSTEMCTL" list-units 'hide.me@*' --plain --no-legend --no-pager | awk '$3=="active"||$3=="activating"{print $1}'); do
      [ "$u" = "$unit" ] || "$SYSTEMCTL" stop "$u"
    done
    exec "$SYSTEMCTL" start "$unit" ;;
  stop)
    exec "$SYSTEMCTL" stop $units ;;
  enable)
    for u in $(find "$UNIT_DIR" -mindepth 2 -maxdepth 2 -name 'hide.me@?*.service' -printf '%f\n' | sort -u); do
      [ "$u" = "$unit" ] || "$SYSTEMCTL" disable "$u"
    done
    exec "$SYSTEMCTL" enable "$unit" ;;
  disable)
    exec "$SYSTEMCTL" disable $units ;;
  *)
    fail "unknown action: $action" ;;
esac
"""


def polkit_paths():
    root = Path(POLKIT_ROOT)
    return {"helper": root / "usr/libexec/hideme-vpn-gui-helper",
            "policy": root / "usr/share/polkit-1/actions" / f"{POLKIT_ID}.policy",
            "icon": root / "usr/share/icons/hicolor/256x256/apps" / f"{APP_ID}.png"}


def helper_text():
    return HELPER_SH.replace("@SYSTEMCTL@", shlex.quote(SYSTEMCTL)).replace("@UNIT_DIR@", shlex.quote(str(UNIT_DIR)))


def policy_text():
    from xml.sax.saxutils import escape
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>{escape(APP_TITLE)} (unofficial)</vendor>
  <vendor_url>{escape(REPO_URL)}</vendor_url>
  <action id="{POLKIT_ID}">
    <description>Control the hide.me VPN</description>
    <message>{escape(POLKIT_MESSAGE)}</message>
    <icon_name>{APP_ID}</icon_name>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">{escape(str(polkit_paths()["helper"]))}</annotate>
  </action>
</policyconfig>
"""


def polkit_state():
    """'none' (not installed), 'installed' (there, exactly as this version writes it, and safely
    owned), 'outdated' (something is there but differs) or 'unavailable' (inside a Flatpak)."""
    if IN_FLATPAK:
        return "unavailable"
    p = polkit_paths()
    if not p["helper"].exists() and not p["policy"].exists():
        return "none"
    try:
        same = (p["helper"].read_text(encoding="utf-8") == helper_text()
                and p["policy"].read_text(encoding="utf-8") == policy_text())
        info = p["helper"].stat()
    except (OSError, UnicodeDecodeError):
        return "outdated"
    # root must own the helper and nobody else may change it, or it would be a way to become root
    safe = (info.st_uid == 0 or Path(POLKIT_ROOT) != Path("/")) and not info.st_mode & 0o022
    return "installed" if same and safe else "outdated"


def self_command():
    """How to run this program again from a command line (for pkexec and for the sudo hint)."""
    appimage = os.environ.get("APPIMAGE")
    return [appimage] if appimage else [sys.executable, str(Path(__file__).resolve())]


def privileged(verb, codes, fallback):
    """What to give pkexec: the helper when it is installed and current, otherwise the older way."""
    if polkit_state() == "installed":
        return [str(polkit_paths()["helper"]), verb, *codes]
    return fallback


def write_file(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    tmp.write_bytes(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def refresh_icon_cache():
    """Tell KDE and GTK that the icons changed. Both keep their own list of icons and only look again when
    the theme folder is newer than that list, so the folder is touched (as package installers do)."""
    theme = Path(POLKIT_ROOT) / "usr/share/icons/hicolor"
    try:
        os.utime(theme)
    except OSError:
        pass
    if Path(POLKIT_ROOT) == Path("/") and shutil.which("gtk-update-icon-cache"):
        subprocess.run(["gtk-update-icon-cache", "-q", "-t", "-f", str(theme)], check=False, capture_output=True)


def need_root(flag):
    if Path(POLKIT_ROOT) == Path("/") and os.geteuid() != 0:
        print("This needs root. Run it like this and enter your password:\n"
              f"  sudo {shlex.join(self_command())} {flag}", file=sys.stderr)
        return True
    return False


def install_polkit():
    if IN_FLATPAK:
        print("Not available inside the Flatpak.", file=sys.stderr)
        return 1
    if need_root("--install-polkit"):
        return 1
    os.umask(0o022)  # polkit must be able to read what we write, whatever sudo's umask is
    p = polkit_paths()
    try:
        write_file(p["helper"], helper_text().encode("utf-8"), 0o755)
        write_file(p["policy"], policy_text().encode("utf-8"), 0o644)
        if ICON_FILE.exists():
            write_file(p["icon"], ICON_FILE.read_bytes(), 0o644)
    except OSError as e:
        print(f"Could not install: {e}", file=sys.stderr)
        return 1
    refresh_icon_cache()
    print(f"Installed {p['helper']}, {p['policy']} and the icon.")
    print("The password window now shows the hide.me VPN GUI message and icon.")
    return 0


def uninstall_polkit():
    if need_root("--uninstall-polkit"):
        return 1
    for path in polkit_paths().values():
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as e:
            print(f"Could not remove {path}: {e}", file=sys.stderr)
            return 1
    refresh_icon_cache()
    print("Removed the custom password message. The standard password window is back.")
    return 0


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] in ("--version", "-V"):
        print(f"{APP_TITLE} {__version__}")
        sys.exit(0)
    if sys.argv[1] == "--install":
        install_launcher()
        sys.exit(0)
    if sys.argv[1] == "--uninstall":
        uninstall_launcher()
        sys.exit(0)
    if sys.argv[1] == "--install-polkit":
        sys.exit(install_polkit())
    if sys.argv[1] == "--uninstall-polkit":
        sys.exit(uninstall_polkit())

try:
    from PyQt6.QtCore import (QUrl, 
        QEvent, QObject, QPoint, QPointF, QProcess, QProcessEnvironment, QRectF,
        QElapsedTimer, QRect, QSettings, QSize, Qt, QTimer, pyqtSignal,
    )
    from PyQt6.QtGui import (QDesktopServices, 
        QAction, QActionGroup, QBrush, QColor, QConicalGradient, QFont, QFontMetrics, QGuiApplication, QIcon,
        QLinearGradient, QPainter,
        QPainterPath, QPalette, QPen, QPixmap,
    )
    from PyQt6.QtWidgets import (
        QAbstractButton, QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QStyle, QStyledItemDelegate, QToolButton,
        QToolTip, QVBoxLayout, QWidget,
    )
except ImportError:
    sys.exit("PyQt6 is not installed. Install it with:\n  sudo dnf install python3-pyqt6")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
sys.path.insert(0, str(SCRIPT_DIR))  # find data_hm_vpn/ however we are loaded
# The app uses the last two; the tests also reach the first two through this module.
from data_hm_vpn.flags import FLAG_PNG_B64, flag_emoji, flag_pixmap, make_flag_icon  # noqa: E402
from data_hm_vpn.mark_shapes import SHAPES  # noqa: E402  (Discord and Reddit outlines)


def app_settings():
    """settings.ini in USER_DIR. The first time, bring over what 1.0 saved in ~/.config."""
    path = USER_DIR / "settings.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    if not path.exists():
        old = QSettings(APP_ID, APP_ID)
        for key in old.allKeys():
            settings.setValue(key, old.value(key))
        settings.sync()
    return settings


def app_icon():
    if ICON_FILE.exists():
        return QIcon(str(ICON_FILE))
    return QIcon.fromTheme("network-vpn")


def name_of(code):
    return COUNTRIES.get(code, code.upper())


def unit_of(code):
    return f"hide.me@{code}.service"


def code_of_unit(unit):
    found = re.fullmatch(r"hide\.me@(.+)\.service", unit or "")
    return found.group(1) if found else None


MARKS_MAX = 5          # favorites
RECENT_MAX = 5
SERVICE_TAGS = ("discord", "reddit")     # the per-country service marks

# What the connecting panel says for each command: the title while it works / when it worked / when it
# failed, then the message for each of those three.
JOB_WORDS = {
    "start": ("Connecting", "Connected", "Connection failed",
              "Connecting to {name}…", "Connected to {name}.", "Could not connect to {name}."),
    "stop": ("Disconnecting", "Disconnected", "Disconnect failed",
             "Disconnecting from {name}…", "Disconnected from {name}.", "Could not disconnect from {name}."),
    "enable": ("Start at boot", "Start at boot", "Failed",
               "Setting {name} to start at boot…", "{name} will start at boot.",
               "Could not set {name} to start at boot."),
    "disable": ("Start at boot", "Start at boot", "Failed",
                "Turning off start at boot…", "Start at boot is off.", "Could not turn off start at boot."),
    "polkit_install": ("Password message", "Installed", "Install failed", "Installing the password message…",
                       "The custom password message is installed.", "Could not install the password message."),
    "polkit_remove": ("Password message", "Removed", "Remove failed", "Removing the password message…",
                      "The custom password message is removed.", "Could not remove the password message."),
    "other": ("Working", "Done", "Failed", "{name}…", "Done.", "The command failed."),
}
ERROR_LINES, ERROR_CHARS = 4, 160   # how much of a command's error the panel shows (the log has it all)
RESULT_MS = 1500                    # how long a success stays on screen


def make_job(kind, codes=(), label=""):
    """What the connecting panel shows for one command: its words, and the flag when it is about one country."""
    one = codes[0] if len(codes) == 1 else None
    name = name_of(one) if one else (f"{len(codes)} locations" if codes else label)
    working, done, failed, doing, did, didnt = JOB_WORDS[kind]
    return {"code": one, "number": one.upper() if one else "VPN",
            "titles": {"working": working, "done": done, "error": failed},
            "texts": {"working": doing.format(name=name), "done": did.format(name=name),
                      "error": didnt.format(name=name)}}


def shorten(text):
    """The first few lines of a command's output, short enough for the panel."""
    text = "\n".join([ln.strip() for ln in text.splitlines() if ln.strip()][:ERROR_LINES])
    return text if len(text) <= ERROR_CHARS else text[:ERROR_CHARS - 1].rstrip() + "…"


def parse_recent(value):
    """The saved Recent list. Stored as 'rs pl de' (spaces), but accept what QSettings may hand back."""
    if isinstance(value, (list, tuple)):
        value = " ".join(map(str, value))
    out = []
    for c in str(value or "").lower().split():
        if c not in out:
            out.append(c)
    return out[:RECENT_MAX]


class Marks:
    """Favorites and per-country service tags, saved at once in marks.json next to settings.ini.

        {"version": 1, "favorites": ["pl", "rs"], "tags": {"de": ["discord"], "nl": ["discord", "reddit"]}}

    Written safely (temp file, then rename). Tags and keys this version doesn't know are kept when
    saving. A damaged file is renamed aside, never wiped, and the app starts with empty marks.
    Codes are kept even when they are not in the current country list."""

    def __init__(self, path):
        self.path = Path(path)
        self.raw = {}          # what the file held, so unknown keys survive a save
        self.favorites = []
        self.tags = {}         # code -> list of tags (including ones we don't know)
        self.problem = ""      # set when the file was damaged or unreadable
        self.error = ""        # set when the last save failed
        self.locked = False    # a damaged file we could not move aside is never overwritten
        self.load()

    # ---- reading ----------------------------------------------------------
    def load(self):
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as e:
            self.locked = True
            self.problem = f"Could not read {self.path.name} ({e}); marks won't be saved."
            return
        try:
            data = json.loads(text)
            self.favorites, self.tags = self.check(data)
        except (ValueError, TypeError):
            self.favorites, self.tags = [], {}
            self.set_aside()
            return
        self.raw = data

    @staticmethod
    def check(data):
        if not isinstance(data, dict):
            raise ValueError("not an object")
        favs, tags = data.get("favorites", []), data.get("tags", {})
        if not isinstance(favs, list) or not all(isinstance(c, str) for c in favs):
            raise ValueError("favorites")
        if not isinstance(tags, dict) or not all(
                isinstance(v, list) and all(isinstance(x, str) for x in v) for v in tags.values()):
            raise ValueError("tags")
        out = []
        for c in (c.strip().lower() for c in favs):
            if c and c not in out:
                out.append(c)
        clean = {}
        for code, names in tags.items():
            code = code.strip().lower()
            if code:
                mine = clean.setdefault(code, [])
                mine.extend(n for n in names if n not in mine)
        return out, clean

    def set_aside(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        aside, n = self.path.with_name(f"{self.path.name}.broken-{stamp}"), 1
        while aside.exists():
            aside, n = self.path.with_name(f"{self.path.name}.broken-{stamp}-{n}"), n + 1
        try:
            os.replace(self.path, aside)
            self.problem = f"{self.path.name} was damaged. Kept as {aside.name}; starting with empty marks."
        except OSError as e:
            self.locked = True
            self.problem = f"{self.path.name} is damaged and could not be moved aside ({e}); marks won't be saved."

    # ---- asking -----------------------------------------------------------
    def is_favorite(self, code):
        return code in self.favorites

    def full(self):
        return len(self.favorites) >= MARKS_MAX

    def has_tag(self, code, tag):
        return tag in self.tags.get(code, ())

    # ---- changing (each change is saved at once) ------------------------------
    def add_favorite(self, code):
        if code in self.favorites or self.full():
            return False
        self.favorites.append(code)
        return self.save()

    def remove_favorite(self, code):
        if code in self.favorites:
            self.favorites.remove(code)
            return self.save()
        return False

    def replace_favorite(self, old, new):
        """Put `new` where `old` was."""
        if old not in self.favorites or new in self.favorites:
            return False
        self.favorites[self.favorites.index(old)] = new
        return self.save()

    def toggle_tag(self, code, tag):
        names = self.tags.setdefault(code, [])
        if tag in names:
            names.remove(tag)
        else:
            names.append(tag)
        if not names:
            del self.tags[code]
        return self.save()

    def save(self):
        if self.locked:
            self.error = self.problem
            return False
        data = {"version": 1, "favorites": [], "tags": {}}
        data.update(self.raw)
        data["favorites"] = list(self.favorites)
        data["tags"] = {c: list(n) for c, n in self.tags.items()}
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError as e:
            self.error = str(e)
            tmp.unlink(missing_ok=True)
            return False
        self.raw, self.error = data, ""
        return True


def lock_pixmap(closed, color, size=20, dpr=2):
    """A padlock: closed (secured) or open (not secured), drawn in `color`."""
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    shackle = QPainterPath()
    if closed:
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 6.2)
        shackle.arcTo(QRectF(6.8, 3.0, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 9.5)
    else:  # lifted, with the right leg free
        shackle.moveTo(6.8, 9.5)
        shackle.lineTo(6.8, 4.0)
        shackle.arcTo(QRectF(6.8, 0.8, 6.4, 6.4), 180, -180)
        shackle.lineTo(13.2, 5.6)
    pen = QPen(color, 2.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(shackle)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(4.0, 9.0, 12.0, 9.0), 2.2, 2.2)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)  # punch the keyhole
    p.drawEllipse(QPointF(10, 12.5), 1.5, 1.5)
    p.drawRect(QRectF(9.4, 12.8, 1.2, 2.8))
    p.end()
    return pm


def dot_pixmap(filled, color, size=20, dpr=2):
    """Start-at-boot marker: a solid dot (enabled) or a ring (disabled), sized like the lock."""
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen if filled else QPen(color, 2.0))
    p.setBrush(color if filled else Qt.BrushStyle.NoBrush)
    radius = 5.5 if filled else 4.5
    p.drawEllipse(QPointF(size / 2, size / 2), radius, radius)
    p.end()
    return pm


def active_locations():
    """Codes of hide.me@<code> units that are active/activating right now."""
    try:
        out = subprocess.run(
            HOST + ["systemctl", "list-units", "hide.me@*", "--plain", "--no-legend", "--no-pager"],
            capture_output=True, text=True, timeout=5, env=clean_env(),
        ).stdout
    except Exception:
        return set()
    found = set()
    for line in out.splitlines():
        parts = line.split(None, 4)
        m = re.match(r"^hide\.me@([a-z0-9-]+)\.service$", parts[0]) if parts else None
        if m and len(parts) > 2 and parts[2] in ("active", "activating", "reloading"):
            found.add(m.group(1))
    return found


def enabled_locations():
    """Codes of hide.me@<code> units enabled at boot (symlinks in *.wants)."""
    if IN_FLATPAK:  # the sandbox has its own /etc, so ask the host
        try:
            out = subprocess.run(
                HOST + ["find", str(UNIT_DIR), "-mindepth", "2", "-maxdepth", "2",
                        "-name", "hide.me@?*.service", "-printf", "%f\\n"],
                capture_output=True, text=True, timeout=5, env=clean_env(),
            ).stdout
        except Exception:
            return set()
        names = out.splitlines()
    else:
        names = [Path(p).name for p in glob.glob(str(UNIT_DIR / "*.wants" / "hide.me@*.service"))]
    found = set()
    for name in names:
        m = re.match(r"^hide\.me@([a-z0-9-]+)\.service$", name)
        if m:
            found.add(m.group(1))
    return found


def find_codes(node, out=None):
    """Collect <cc>-v4.hideservers.net style hostnames from any JSON shape."""
    out = set() if out is None else out
    if isinstance(node, str):
        m = HOST_RE.match(node.strip())
        if m:
            out.add(m.group(1).lower())
    elif isinstance(node, dict):
        for k, v in node.items():
            find_codes(k, out)
            find_codes(v, out)
    elif isinstance(node, list):
        for v in node:
            find_codes(v, out)
    return out


def load_codes():
    try:
        codes = json.loads(CACHE_FILE.read_text())
        codes = [c for c in codes if isinstance(c, str) and CODE_RE.match(c)]
        if len(codes) >= 15:
            return codes
    except Exception:
        pass
    return list(COUNTRIES)


# --------------------------------------------------------------------------
# Appearance: Light / Dark / System
# --------------------------------------------------------------------------
# Ask the desktop (xdg-desktop-portal) whether it prefers a dark or light look.
# 1 = dark, 2 = light, 0 = no preference.
PORTAL_QUERIES = [
    ["busctl", "--user", "--timeout=2", "call", "org.freedesktop.portal.Desktop",
     "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings", method,
     "ss", "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
] + [
    ["gdbus", "call", "--session", "--timeout", "2", "--dest", "org.freedesktop.portal.Desktop",
     "--object-path", "/org/freedesktop/portal/desktop",
     "--method", f"org.freedesktop.portal.Settings.{method}",
     "org.freedesktop.appearance", "color-scheme"]
    for method in ("ReadOne", "Read")
]


def portal_scheme():
    for cmd in PORTAL_QUERIES:
        if not shutil.which(cmd[0]):
            continue
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=3,
                                 env=clean_env()).stdout
        except Exception:
            continue
        m = re.search(r"(?:\bu|uint32)\s+(\d)\b", out)
        if m:
            return {"1": "dark", "2": "light"}.get(m.group(1))
    return None


def system_scheme():
    """'dark', 'light' or None (unknown): Qt's own idea first, then the portal."""
    try:
        cs = QGuiApplication.styleHints().colorScheme()
        if cs == Qt.ColorScheme.Dark:
            return "dark"
        if cs == Qt.ColorScheme.Light:
            return "light"
    except AttributeError:  # older Qt
        pass
    return portal_scheme()


def _make_palette(colors, disabled_text):
    pal, role = QPalette(), QPalette.ColorRole
    for name, value in colors.items():
        pal.setColor(getattr(role, name), QColor(value))
    for name in ("WindowText", "Text", "ButtonText"):
        pal.setColor(QPalette.ColorGroup.Disabled, getattr(role, name), QColor(disabled_text))
    return pal


def light_palette():
    return _make_palette({
        "Window": "#efefef", "WindowText": "#1f1f1f", "Base": "#ffffff", "AlternateBase": "#f6f6f6",
        "Text": "#1f1f1f", "Button": "#efefef", "ButtonText": "#1f1f1f", "ToolTipBase": "#ffffdc",
        "ToolTipText": "#000000", "Highlight": "#308cc6", "HighlightedText": "#ffffff",
        "PlaceholderText": "#707070", "Link": "#1a5fb4", "BrightText": "#ffffff",
        "Light": "#ffffff", "Midlight": "#cacaca", "Mid": "#b8b8b8", "Dark": "#9f9f9f",
        "Shadow": "#767676",
    }, "#9a9a9a")


def dark_palette():
    return _make_palette({
        "Window": "#2b2d31", "WindowText": "#e6e6e6", "Base": "#1e1f22", "AlternateBase": "#26282c",
        "Text": "#e6e6e6", "Button": "#383a40", "ButtonText": "#e6e6e6", "ToolTipBase": "#383a40",
        "ToolTipText": "#e6e6e6", "Highlight": "#2a6df4", "HighlightedText": "#ffffff",
        "PlaceholderText": "#8a8d93", "Link": "#6ea8ff", "BrightText": "#ffffff",
        "Light": "#4a4d54", "Midlight": "#41444a", "Mid": "#2f3136", "Dark": "#1a1b1e",
        "Shadow": "#000000",
    }, "#7a7d83")


def info_icon(color):
    """A circled "i" in `color`, drawn to match the appearance icons."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(QPointF(10, 10), 7.2, 7.2)
    pen.setWidthF(2.0)
    p.setPen(pen)
    p.drawPoint(QPointF(10, 6.6))
    p.drawLine(QPointF(10, 9.6), QPointF(10, 13.6))
    p.end()
    return QIcon(pm)


def appearance_icon(mode, color):
    """Sun (light), crescent moon (dark) or half-filled circle (system), in `color`."""
    size, dpr = 20, 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing)
    c = QPointF(10, 10)
    pen = QPen(color, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if mode == "light":
        p.setPen(pen)
        p.drawEllipse(c, 3.6, 3.6)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(10 + 6.2 * math.cos(a), 10 + 6.2 * math.sin(a)),
                       QPointF(10 + 8.6 * math.cos(a), 10 + 8.6 * math.sin(a)))
    elif mode == "dark":
        moon = QPainterPath()
        moon.addEllipse(c, 7.2, 7.2)
        bite = QPainterPath()
        bite.addEllipse(QPointF(13.4, 7.4), 6.2, 6.2)
        p.fillPath(moon.subtracted(bite), color)
    else:  # system
        p.setPen(pen)
        p.drawEllipse(c, 7, 7)
        half = QPainterPath()
        half.moveTo(10, 3)
        half.arcTo(QRectF(3, 3, 14, 14), 90, 180)
        half.closeSubpath()
        p.fillPath(half, color)
    p.end()
    return QIcon(pm)


# ---- the marks in the country list: Discord, Reddit, favorite star ---------------------------
MARK_BOX = 24          # clickable square of one mark
MARK_GLYPH = 18        # size of the drawing inside it
MARK_EDGE = 8          # space right of the star
MARK_GAP = 14          # clear gap between the Discord + Reddit group and the star
MARK_AREA = MARK_EDGE + 3 * MARK_BOX + MARK_GAP
MARK_ON = {"discord": ("#5865f2", "#5865f2"), "reddit": ("#ff4500", "#ff4500"),
           "star": ("#e09a00", "#f5b301")}       # (light theme, dark theme)
MARK_OFF = ("#9aa0a8", "#6b707a")                # faded grey, seen on white and on near-black
_mark_paths = {}


def mark_path(tag):
    """A mark's outline in a 24x24 box. Discord and Reddit come from Simple Icons (CC0)."""
    if tag not in _mark_paths:
        path = QPainterPath()
        if tag == "star":
            for i in range(10):
                a = math.radians(-90 + 36 * i)
                r = 9.6 if i % 2 == 0 else 4.4
                point = QPointF(12 + r * math.cos(a), 12.6 + r * math.sin(a))
                path.moveTo(point) if i == 0 else path.lineTo(point)
            path.closeSubpath()
        else:
            nums, cmd = [], ""
            for tok in re.findall(r"[MLCZ]|-?\d*\.?\d+", SHAPES[tag]):
                if tok in "MLCZ":
                    cmd = tok
                    if cmd == "Z":
                        path.closeSubpath()
                    continue
                nums.append(float(tok))
                need = {"M": 2, "L": 2, "C": 6}[cmd]
                if len(nums) == need:
                    if cmd == "M":
                        path.moveTo(*nums)
                    elif cmd == "L":
                        path.lineTo(*nums)
                    else:
                        path.cubicTo(*nums)
                    nums = []
        path.setFillRule(Qt.FillRule.WindingFill)
        _mark_paths[tag] = path
    return _mark_paths[tag]


def draw_mark(p, tag, box, on, dark):
    """Paint one mark centred in `box`: full colour when on, faded grey when off."""
    color = QColor(MARK_ON[tag][dark] if on else MARK_OFF[dark])
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(QRectF(box).center())
    p.scale(MARK_GLYPH / 24, MARK_GLYPH / 24)
    p.translate(-12, -12)
    p.setBrush(color)
    if tag == "star":  # a round-cornered stroke in the same colour softens the points
        p.setPen(QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    else:
        p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(mark_path(tag))
    p.restore()


def mark_icon(tag, on, dark, size=18, dpr=2):
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_mark(p, tag, QRectF(0, 0, size, size), on, dark)
    p.end()
    return QIcon(pm)


def mark_layout(row):
    """Boxes of the marks in a list row: [Discord][Reddit]   [star], at the far right."""
    y = row.top() + (row.height() - MARK_BOX) // 2
    star = QRect(row.right() + 1 - MARK_EDGE - MARK_BOX, y, MARK_BOX, MARK_BOX)
    reddit = QRect(star.left() - MARK_GAP - MARK_BOX, y, MARK_BOX, MARK_BOX)
    discord = QRect(reddit.left() - MARK_BOX, y, MARK_BOX, MARK_BOX)
    return {"discord": discord, "reddit": reddit, "star": star}


class Appearance:
    """Applies Light / Dark / System and remembers the choice.

    Light and Dark use Qt's Fusion style with our own palettes. System follows
    the desktop: with a native Qt style (e.g. Breeze) it simply restores it;
    with plain Fusion (AppImage/Flatpak) it picks light or dark from the
    desktop's preference."""

    MODES = ("light", "dark", "system")

    def __init__(self, app):
        self.app = app
        self.native_style = app.style().objectName()
        self.native_palette = QPalette(app.palette())
        self.settings = app_settings()
        saved = self.settings.value("appearance", "system")
        self.mode = saved if saved in self.MODES else "system"
        self._applied = None

    def set_mode(self, mode):
        self.mode = mode
        self.settings.setValue("appearance", mode)
        self.apply()

    def apply(self):
        native = self.mode == "system" and self.native_style.lower() != "fusion"
        key = ("native",) if native else ("fusion", self.mode if self.mode != "system"
                                          else (system_scheme() or "light"))
        if key == self._applied:
            return
        self._applied = key
        if native:
            if not self.app.setStyle(self.native_style):
                self.app.setStyle("Fusion")
            self.app.setPalette(self.native_palette)
        else:
            if self.app.style().objectName().lower() != "fusion":
                self.app.setStyle("Fusion")
            self.app.setPalette(dark_palette() if key[1] == "dark" else light_palette())


class Fetcher(QObject):
    done = pyqtSignal(list, str)  # codes, error message

    def start(self):
        def work():
            try:
                req = urllib.request.Request(API_URL, headers={"User-Agent": APP_ID})
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = json.load(r)
                codes = sorted(find_codes(data))
                self.done.emit(codes, "" if codes else "no locations found in the response")
            except Exception as e:  # network, JSON, ...
                self.done.emit([], str(e))

        threading.Thread(target=work, daemon=True).start()


def version_tuple(text):
    """'v1.10' -> (1, 10); () if there is no number in it."""
    m = re.search(r"\d+(?:\.\d+)*", text or "")
    return tuple(int(n) for n in m.group(0).split(".")) if m else ()


class ReleaseCheck(QObject):
    """Find the newest release on GitHub. Runs only when the update window is opened."""

    done = pyqtSignal(str, str)  # tag of the latest release, error message

    def start(self):
        def work():
            try:
                req = urllib.request.Request(LATEST_URL, headers={"User-Agent": APP_ID}, method="HEAD")
                with urllib.request.urlopen(req, timeout=10) as r:
                    _, found, tag = r.geturl().partition("/releases/tag/")
                tag = urllib.parse.unquote(tag)
                if found and version_tuple(tag):
                    self.done.emit(tag, "")
                else:
                    self.done.emit("", "no release found")
            except Exception as e:  # network, certificate, ...
                self.done.emit("", str(e))

        threading.Thread(target=work, daemon=True).start()


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class StatusPanel(QWidget):
    """Two-line status: lock icon + connection, and the location that starts at boot.
    Country names are shown with their flag."""

    ICON = 20      # lock size
    SPACING = 6

    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)
        self.rows = []
        for _ in range(2):
            row = QWidget()
            lay = QHBoxLayout(row)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(self.SPACING)
            outer.addWidget(row)
            self.rows.append(row)
        self._text = ""

    def text(self):
        return self._text

    @staticmethod
    def _parts(prefix, codes):
        parts = [prefix]
        for i, code in enumerate(codes):
            parts.append(("flag", code))
            parts.append(f"{name_of(code)} ({code})" + ("," if i < len(codes) - 1 else ""))
        return parts

    def _fill(self, index, icon, parts, prefix=False):
        row = self.rows[index]
        lay = row.layout()
        while lay.count():
            item = lay.takeAt(0)
            old = item.widget()
            if old is not None:  # detach right away so nothing stale lingers on screen
                old.hide()
                old.setParent(None)
                old.deleteLater()
        if icon is not None:
            lab = QLabel()
            lab.setPixmap(icon)
            lay.addWidget(lab)
        for part in parts:
            lab = QLabel()
            if isinstance(part, tuple):
                pm = flag_pixmap(part[1], 20, 15)
                if pm is None:
                    lab.deleteLater()
                    continue
                lab.setPixmap(pm)
            else:
                lab.setText(part)
                if prefix and part is parts[0]:  # same width for both prefixes: flags line up
                    fm = self.fontMetrics()
                    lab.setMinimumWidth(max(fm.horizontalAdvance("Connected:"),
                                            fm.horizontalAdvance("Starts at boot:")))
            lay.addWidget(lab)
        lay.addStretch(1)
        row.setVisible(icon is not None or bool(parts))

    def show_text(self, text):
        """Replace the connection line only; the start-at-boot line stays visible."""
        self._fill(0, None, [text])
        self._text = "\n".join([text, *self._text.split("\n")[1:]])

    def set_state(self, active, enabled, green, red):
        by_name = lambda codes: sorted(codes, key=name_of)
        label = lambda codes: ", ".join(f"{name_of(c)} ({c})" for c in by_name(codes))
        if active:
            self._fill(0, lock_pixmap(True, green), self._parts("Connected:", by_name(active)), prefix=True)
            lines = ["Connected: " + label(active)]
        else:
            self._fill(0, lock_pixmap(False, red), ["Not connected"])
            lines = ["Not connected"]
        if enabled:
            icon = dot_pixmap(True, green)
            parts = self._parts("Starts at boot:", by_name(enabled))
        else:
            icon = dot_pixmap(False, red)
            parts = ["Starts at boot:", f'<span style="color:{red.name()}">Disabled</span>']
        self._fill(1, icon, parts, prefix=True)
        lines.append("Starts at boot: " + (label(enabled) if enabled else "Disabled"))
        self._text = "\n".join(lines)


class LinkLabel(QLabel):
    """Footer text that opens a web page: click it, or Tab to it and press Enter."""

    def __init__(self, text, url, on_open):
        super().__init__(text)
        self.url, self.on_open = url, on_open
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(url)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.hasFocus():  # show keyboard users where they are
            p = QPainter(self)
            p.setPen(QPen(self.palette().color(QPalette.ColorRole.Link), 1, Qt.PenStyle.DotLine))
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))
            p.end()

    def mousePressEvent(self, event):
        event.accept()  # without this Qt never sends the release to a label

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.on_open(self.url)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.on_open(self.url)
        else:
            super().keyPressEvent(event)


class Overlay(QWidget):
    """A small panel over the middle of the main window.

    It is drawn inside the window rather than being a window of its own, so it is
    always centred (Wayland does not let an app place its windows). A click outside
    the panel, Esc, or switching to another app closes it.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.before = None  # what had the keyboard before we opened
        self.stops = []     # what Tab moves between
        self.card = QWidget(self)
        self.card.setFixedWidth(330)
        centre = QGridLayout(self)
        centre.addWidget(self.card, 0, 0, Qt.AlignmentFlag.AlignCenter)
        parent.installEventFilter(self)  # follow its size and focus
        self.hide()

    def banner_layout(self, banner=None):
        """Put the banner at the top of the panel; return the layout to fill below it."""
        box = QVBoxLayout(self.card)
        box.setContentsMargins(0, 0, 0, 16)
        box.setSpacing(0)
        box.addWidget(banner if banner is not None else Banner())
        body = QVBoxLayout()
        body.setContentsMargins(20, 14, 20, 0)
        body.setSpacing(8)
        box.addLayout(body)
        return body

    def add_buttons(self, body, *actions):
        """Two (text, action) buttons side by side, and Close centred below them."""
        row = QHBoxLayout()
        buttons = []
        for text, action in actions:
            b = QPushButton(text)
            b.clicked.connect(action)
            row.addWidget(b, 1)
            buttons.append(b)
        body.addLayout(row)
        self.btn_close = QPushButton("Close")
        self.btn_close.clicked.connect(self.dismiss)
        self.btn_close.setMinimumWidth(130)
        body.addWidget(self.btn_close, 0, Qt.AlignmentFlag.AlignHCenter)
        self.stops = [*buttons, self.btn_close]
        for b in self.stops:
            b.setMinimumHeight(32)
            b.setAutoDefault(True)  # Enter presses it
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        return buttons

    def open(self):
        self.before = QApplication.focusWidget()
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.setFocus()

    def dismiss(self):
        self.hide()
        if self.before:
            self.before.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        elif event.type() == QEvent.Type.WindowDeactivate and self.isVisible():
            self.dismiss()
        return False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 140))  # dim the app behind
        p.setPen(QPen(self.palette().color(QPalette.ColorRole.Mid), 1))
        p.setBrush(self.palette().color(QPalette.ColorRole.Window))
        p.drawRoundedRect(QRectF(self.card.geometry()), 10, 10)
        p.end()

    def mousePressEvent(self, event):
        event.accept()  # never let a click reach the buttons underneath
        if not self.card.geometry().contains(event.position().toPoint()):
            self.dismiss()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()

    def focusNextPrevChild(self, forward):  # Tab stays inside the panel
        step = 1 if forward else -1
        current = QApplication.focusWidget()
        i = self.stops.index(current) if current in self.stops else (-1 if forward else 0)
        self.stops[(i + step) % len(self.stops)].setFocus(Qt.FocusReason.TabFocusReason)
        return True


class AboutOverlay(Overlay):
    """What this program is, who made it, and its license."""

    def __init__(self, parent, on_open, on_password=None):
        super().__init__(parent)
        self.password_action = "install"
        body = self.banner_layout()
        summary = QLabel(
            "An unofficial desktop app for the hide.me VPN command-line client on Linux. "
            "Connect and disconnect, choose a location to start at boot, "
            "and see your connection status at a glance.")
        note = QLabel("Not affiliated with hide.me.")
        note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        for lab in (summary, note, QLabel(CREDIT)):
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lab.setWordWrap(True)
            body.addWidget(lab)
        body.addSpacing(4)
        self.password_line = QLabel()  # the custom password window: its state and one button for it
        self.password_line.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.password_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.password_line.setWordWrap(True)
        self.btn_password = QPushButton()
        self.btn_password.clicked.connect(lambda: on_password and on_password(self.password_action))
        body.addWidget(self.password_line)
        body.addWidget(self.btn_password)
        body.addSpacing(4)
        self.btn_github, self.btn_license = self.add_buttons(
            body,
            ("Go to GitHub", lambda: on_open(REPO_URL)),
            (f"License: {LICENSE_NAME}", lambda: on_open(LICENSE_URL)))
        self.btn_password.setMinimumHeight(32)
        self.btn_password.setAutoDefault(True)
        self.btn_password.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stops.insert(0, self.btn_password)
        self.refresh_password()

    def refresh_password(self):
        words = {"none": ("install", "The password window is the standard system one.", "Install custom password message"),
                 "installed": ("remove", "The password window shows this app's own message and icon.", "Remove custom password message"),
                 "outdated": ("install", "The custom password message needs an update.", "Update custom password message")}
        state = polkit_state()
        self.password_line.setHidden(state not in words)
        self.btn_password.setHidden(state not in words)
        if state in words:
            self.password_action, line, button = words[state]
            self.password_line.setText(line)
            self.btn_password.setText(button)

    def open(self):
        self.refresh_password()
        super().open()


class Banner(QWidget):
    """Top of the About and update panels: the icon and neon lettering on the icon's dark blue."""

    CYAN, MAGENTA = QColor("#35e0ff"), QColor("#ff5ad9")

    def __init__(self):
        super().__init__()
        self.setFixedHeight(198)
        self.setAccessibleName(f"{APP_TITLE}, version {__version__}")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        app_icon().paint(p, QRect((self.width() - 92) // 2, 10, 92, 92))
        self.paint_words(p, APP_TITLE, f"v{__version__}")
        self.paint_edge(p)
        p.end()

    def paint_backdrop(self, p):
        w, h = self.width(), self.height()
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0, 0, w, h + 10), 10, 10)  # round top corners only
        p.setClipPath(shape)
        sea = QLinearGradient(0, 0, 0, h)
        sea.setColorAt(0, QColor("#0d2740"))
        sea.setColorAt(1, QColor("#050f1c"))
        p.fillRect(self.rect(), sea)

        # circuit traces down both sides, and a few bubbles, like the icon
        trace = QColor(self.CYAN)
        trace.setAlpha(55)
        p.setPen(QPen(trace, 1.2))
        for points in (((0, 26), (34, 26), (52, 44), (84, 44)), ((0, 66), (24, 66), (40, 82), (40, 112)),
                       ((0, 128), (58, 128), (70, 116))):
            for mirror in (False, True):
                line = [QPointF(w - x if mirror else x, y) for x, y in points]
                for a, b in zip(line, line[1:]):
                    p.drawLine(a, b)
                p.drawEllipse(line[-1], 2, 2)
        trace.setAlpha(110)
        p.setPen(QPen(trace, 1))
        for x, y, r in ((0.17, 96, 5), (0.22, 82, 2.5), (0.82, 90, 4), (0.86, 70, 2), (0.78, 106, 2)):
            p.drawEllipse(QPointF(w * x, y), r, r)

    def paint_words(self, p, title, number_text):
        """The chrome title and, below it, the neon number."""
        chrome = QLinearGradient(0, 110, 0, 130)
        chrome.setColorAt(0, QColor("#ffffff"))
        chrome.setColorAt(1, QColor("#93acc2"))
        p.fillPath(self.lettering(title, 19, 127), chrome)

        number = self.lettering(number_text, 46, 179, italic=True)
        box = number.boundingRect()
        neon = QLinearGradient(box.left(), 0, box.right(), 0)
        neon.setColorAt(0, self.CYAN)
        neon.setColorAt(1, self.MAGENTA)
        for width, alpha in ((12, 25), (7, 45), (3, 80)):  # soft glow
            glow = QColor("#7a9cff")
            glow.setAlpha(alpha)
            p.strokePath(number, QPen(glow, width, Qt.PenStyle.SolidLine,
                                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.fillPath(number, neon)

    def paint_edge(self, p):
        w, h = self.width(), self.height()
        edge = QLinearGradient(0, 0, w, 0)
        edge.setColorAt(0, self.CYAN)
        edge.setColorAt(1, self.MAGENTA)
        p.fillRect(QRectF(0, h - 2, w, 2), edge)

    def lettering(self, text, pixels, baseline, italic=False):
        """`text` as a shape, centred across the banner, so it can take a gradient."""
        font = QFont(self.font())
        font.setPixelSize(pixels)
        font.setBold(True)
        font.setItalic(italic)
        path = QPainterPath()
        path.addText(0, baseline, font, text)
        path.translate((self.width() - path.boundingRect().width()) / 2 - path.boundingRect().left(), 0)
        return path


class StatusPill(QWidget):
    """A coloured capsule with a drawn symbol: checking, current, update, newer or error."""

    COLORS = {  # (on a light theme, on a dark theme)
        "checking": ("#6b6f76", "#a0a4ab"), "current": ("#23803e", "#4cc37a"),
        "update": ("#a35f00", "#ffb547"), "newer": ("#1668b3", "#5cc4ff"),
        "error": ("#c22f2f", "#ff6b6b"),
    }

    def __init__(self):
        super().__init__()
        self.setFixedHeight(36)
        self.kind, self.text = "checking", ""

    def show_state(self, kind, text):
        self.kind, self.text = kind, text
        self.setAccessibleName(text)
        self.update()

    def paintEvent(self, event):
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        color = QColor(self.COLORS[self.kind][dark])
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing)
        font = QFont(self.font())
        font.setBold(True)
        p.setFont(font)
        width = min(self.width(), p.fontMetrics().horizontalAdvance(self.text) + 60)
        pill = QRectF((self.width() - width) / 2, 1, width, self.height() - 2)
        fill = QColor(color)
        fill.setAlpha(32)
        p.setPen(QPen(color, 1.2))
        p.setBrush(fill)
        p.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)

        c = QPointF(pill.left() + 21, pill.center().y())
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        if self.kind == "checking":
            for dx in (-6, 0, 6):
                p.drawEllipse(c + QPointF(dx, 0), 2, 2)
        else:
            p.drawEllipse(c, 9, 9)
            ink = QPen(self.palette().color(QPalette.ColorRole.Window), 2.2)
            ink.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(ink)
            strokes = {
                "current": [(-4, 0, -1, 3), (-1, 3, 4, -3)],                # tick
                "newer": [(-4, 0, -1, 3), (-1, 3, 4, -3)],
                "update": [(0, 4, 0, -4), (0, -4, -3.5, -0.5), (0, -4, 3.5, -0.5)],  # up arrow
                "error": [(0, -4, 0, 1), (0, 4.4, 0, 4.4)],                 # exclamation mark
            }[self.kind]
            for x1, y1, x2, y2 in strokes:
                p.drawLine(c + QPointF(x1, y1), c + QPointF(x2, y2))
        p.setPen(color)
        p.drawText(pill.adjusted(38, 0, -12, 0), Qt.AlignmentFlag.AlignCenter, self.text)
        p.end()


class UpdateOverlay(Overlay):
    """Opened by the version number: is there a newer release?"""

    def __init__(self, parent, on_open):
        super().__init__(parent)
        self.checking = False
        self.checker = ReleaseCheck()
        self.checker.done.connect(self.show_result)

        body = self.banner_layout()

        self.pill = StatusPill()
        self.detail = QLabel()
        self.detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.detail.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        body.addWidget(self.pill)
        body.addWidget(self.detail)
        body.addSpacing(4)

        self.btn_releases, self.btn_github = self.add_buttons(
            body,
            ("Go to Releases", lambda: on_open(RELEASES_URL)),
            ("Go to GitHub", lambda: on_open(REPO_URL)))

    def open(self):
        super().open()
        if not self.checking:  # ask again each time the window is opened
            self.checking = True
            self.pill.show_state("checking", "Checking for updates…")
            self.detail.setText("Asking GitHub for the latest release")
            self.detail.setToolTip("")
            self.checker.start()

    def show_result(self, tag, error):
        self.checking = False
        if error:
            self.pill.show_state("error", "Couldn’t check for updates")
            self.detail.setText("Check your connection, then try again.")
            self.detail.setToolTip(error)
            return
        latest, mine = version_tuple(tag), version_tuple(__version__)
        number = ".".join(map(str, latest))
        if latest > mine:
            self.pill.show_state("update", f"Update available: v{number}")
            self.detail.setText(f"You have v{__version__}. Get v{number} from Releases.")
        elif latest < mine:
            self.pill.show_state("newer", "Newer than the latest release")
            self.detail.setText(f"Latest release: v{number}")
        else:
            self.pill.show_state("current", "You’re up to date")
            self.detail.setText(f"Latest release: v{number}")


class WarningBanner(Banner):
    """The same banner look with a drawn warning badge instead of the icon."""

    def __init__(self):
        super().__init__()
        self.setAccessibleName("Favorites are full")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        self.paint_badge(p)
        self.paint_words(p, "Favorites are full", f"{MARKS_MAX} / {MARKS_MAX}")
        self.paint_edge(p)
        p.end()

    def paint_badge(self, p):
        """A glowing amber warning triangle with an exclamation mark."""
        cx = self.width() / 2
        tri = QPainterPath()
        tri.moveTo(cx, 18)
        tri.lineTo(cx + 43, 92)
        tri.lineTo(cx - 43, 92)
        tri.closeSubpath()
        round_join = Qt.PenJoinStyle.RoundJoin
        for width, alpha in ((17, 22), (11, 40)):  # soft glow
            glow = QColor("#ffb02e")
            glow.setAlpha(alpha)
            p.strokePath(tri, QPen(glow, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, round_join))
        amber = QLinearGradient(0, 18, 0, 92)
        amber.setColorAt(0, QColor("#ffd45c"))
        amber.setColorAt(1, QColor("#ff9a1f"))
        p.setBrush(QBrush(amber))
        p.setPen(QPen(QBrush(amber), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, round_join))
        p.drawPath(tri)
        ink = QColor("#2a1a00")
        p.setPen(QPen(ink, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(cx, 47), QPointF(cx, 67))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        p.drawEllipse(QPointF(cx, 79), 4.6, 4.6)


class CountryDelegate(QStyledItemDelegate):
    """Draws a country row (flag + text, as usual) and the three marks at its right end."""

    def __init__(self, view, marks):
        super().__init__(view)
        self.marks = marks

    @staticmethod
    def text_room(width, decoration):
        return max(20, width - MARK_AREA - decoration - 14)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)  # keep long text off the marks
        room = self.text_room(option.rect.width(), option.decorationSize.width())
        option.text = QFontMetrics(option.font).elidedText(option.text, Qt.TextElideMode.ElideRight, room)

    def mark_at(self, row, pos):
        """Which mark ('discord', 'reddit', 'star') is at `pos` in a row, or None."""
        for tag, box in mark_layout(row).items():
            if box.contains(pos):
                return tag
        return None

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        code = index.data(Qt.ItemDataRole.UserRole)
        pal = option.palette
        dark = pal.color(QPalette.ColorRole.Base).lightness() < 128
        boxes = mark_layout(option.rect)
        hover = getattr(option.widget, "hover", None)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if option.state & QStyle.StateFlag.State_Selected:
            # on the blue selected row, each group sits on a plate so grey and colours stay readable
            plate = pal.color(QPalette.ColorRole.Base)
            plate.setAlpha(238)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(plate)
            for group in (boxes["discord"].united(boxes["reddit"]), boxes["star"]):
                painter.drawRoundedRect(QRectF(group).adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
        for tag, box in boxes.items():
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            if hover == (code, tag):
                glow = pal.color(QPalette.ColorRole.Highlight)
                glow.setAlpha(60)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                painter.drawRoundedRect(QRectF(box).adjusted(1, 1, -1, -1), 6, 6)
            draw_mark(painter, tag, box, on, dark)
        painter.restore()


class CountryList(QListWidget):
    """The country list. A click on a mark toggles it and nothing else; right-click opens the menu."""

    markClicked = pyqtSignal(str, str)       # country code, 'discord' / 'reddit' / 'star'
    menuRequested = pyqtSignal(str, QPoint)  # country code, where to show the menu

    def __init__(self, marks):
        super().__init__()
        self.hover = None                    # (code, tag) under the mouse
        self.delegate = CountryDelegate(self, marks)
        self.setItemDelegate(self.delegate)
        self.viewport().setMouseTracking(True)

    def mark_under(self, pos):
        idx = self.indexAt(pos)
        if not idx.isValid():
            return None, None
        return idx.data(Qt.ItemDataRole.UserRole), self.delegate.mark_at(self.visualRect(idx), pos)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()  # the menu is about the row clicked; the selection stays where it is
            return
        if event.button() == Qt.MouseButton.LeftButton:
            code, tag = self.mark_under(event.position().toPoint())
            if tag:
                event.accept()
                self.markClicked.emit(code, tag)
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.mark_under(event.position().toPoint())[1]:
            self.mousePressEvent(event)  # a fast second click toggles again
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        code, tag = self.mark_under(event.position().toPoint())
        now = (code, tag) if tag else None
        if now != self.hover:
            self.hover = now
            self.viewport().update()
            if now:
                self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
            else:
                self.viewport().unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self.hover:
            self.hover = None
            self.viewport().update()
            self.viewport().unsetCursor()
        super().leaveEvent(event)

    def contextMenuEvent(self, event):
        if event.reason() == event.Reason.Keyboard:  # the Menu key: the current row
            idx = self.currentIndex()
            if idx.isValid():
                where = self.viewport().mapToGlobal(self.visualRect(idx).center())
                self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), where)
            return
        idx = self.indexAt(event.pos())
        if idx.isValid():
            self.menuRequested.emit(idx.data(Qt.ItemDataRole.UserRole), event.globalPos())

    def tip_for(self, code, tag):
        on = self.delegate.marks.is_favorite(code) if tag == "star" else self.delegate.marks.has_tag(code, tag)
        if tag == "star":
            return "Favorite (click to remove)" if on else "Add to favorites"
        service, where = tag.capitalize(), name_of(code)
        if on:
            return f"{service} works with {where} (click to turn off)"
        return f"Mark: {service} works with {where}"

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip:
            pos = event.pos()
            code, tag = self.mark_under(pos)
            text = self.tip_for(code, tag) if tag else ""
            idx = self.indexAt(pos)
            if not tag and idx.isValid():  # long rows are shortened: the tooltip has the whole text
                full = idx.data(Qt.ItemDataRole.DisplayRole) or ""
                room = self.delegate.text_room(self.visualRect(idx).width(), self.iconSize().width())
                if QFontMetrics(self.font()).horizontalAdvance(full) > room:
                    text = full
            if text:
                QToolTip.showText(event.globalPos(), text, self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)


class TabButton(QAbstractButton):
    """A text tab: the open one is bold with an underline."""

    def __init__(self, text):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self):
        bold = QFont(self.font())
        bold.setBold(True)
        return QSize(QFontMetrics(bold).horizontalAdvance(self.text()) + 24, QFontMetrics(bold).height() + 10)

    def paintEvent(self, event):
        p = QPainter(self)
        pal = self.palette()
        font = QFont(self.font())
        font.setBold(self.isChecked())
        p.setFont(font)
        hot = self.isChecked() or self.underMouse() or self.hasFocus()
        p.setPen(pal.color(QPalette.ColorRole.WindowText if hot else QPalette.ColorRole.PlaceholderText))
        p.drawText(self.rect().adjusted(0, 0, 0, -3), Qt.AlignmentFlag.AlignCenter, self.text())
        if self.isChecked():
            p.fillRect(QRectF(8, self.height() - 3, self.width() - 16, 2), pal.color(QPalette.ColorRole.Highlight))
        p.end()


class ChipButton(QAbstractButton):
    """A pill with a flag and the country code. Clicking it picks that country."""

    def __init__(self, code, listed=True):
        super().__init__()
        self.code = code
        self.setText(code.upper())
        self.flag = flag_pixmap(code, 24, 18)  # None for a code without an embedded flag
        name = name_of(code)
        self.setAccessibleName(name)
        self.setToolTip(name if listed else f"{name} (not in the current list)")
        self.setEnabled(listed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedHeight(28)

    def label_font(self):
        font = QFont(self.font())
        font.setBold(True)
        return font

    def sizeHint(self):
        text = QFontMetrics(self.label_font()).horizontalAdvance(self.text())
        return QSize(10 + (30 if self.flag else 0) + text + 6, 28)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        if not self.isEnabled():
            p.setOpacity(0.45)
        hot = self.isEnabled() and (self.underMouse() or self.hasFocus())
        box = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
        fill = QColor(pal.color(QPalette.ColorRole.Highlight)) if hot else QColor(pal.color(QPalette.ColorRole.Base))
        if hot:
            fill.setAlpha(80 if self.isDown() else 38)
        p.setBrush(fill)
        p.setPen(QPen(pal.color(QPalette.ColorRole.Highlight if hot else QPalette.ColorRole.Mid), 1.2))
        p.drawRoundedRect(box, box.height() / 2, box.height() / 2)
        x = 10
        if self.flag:
            p.drawPixmap(QPoint(x, (self.height() - 18) // 2), self.flag)
            x += 30
        p.setFont(self.label_font())
        p.setPen(pal.color(QPalette.ColorRole.WindowText))
        p.drawText(QRectF(x, 0, self.width() - x - 4, self.height()), Qt.AlignmentFlag.AlignVCenter, self.text())
        p.end()


class ChipStrip(QWidget):
    """Two tabs, Favorites and Recent, over a row of up to five country chips."""

    picked = pyqtSignal(str)
    tabChanged = pyqtSignal(str)
    HINTS = {"favorites": "No favorites yet. Click the star next to a country.",
             "recent": "Nothing yet. Countries you connect to from here appear here."}

    def __init__(self):
        super().__init__()
        self.buttons = []
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(0)
        self.tabs = {"favorites": TabButton("Favorites"), "recent": TabButton("Recent")}
        for key, tab in self.tabs.items():
            head.addWidget(tab)
            tab.toggled.connect(lambda on, k=key: on and self.tabChanged.emit(k))
        self.tabs["favorites"].setChecked(True)
        head.addStretch(1)
        self.count = QLabel()
        self.count.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        head.addWidget(self.count)
        box.addLayout(head)
        self.row = QHBoxLayout()
        self.row.setContentsMargins(0, 2, 0, 2)
        self.row.setSpacing(6)
        self.hint = QLabel()
        self.hint.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.hint.setMinimumHeight(28)
        box.addLayout(self.row)

    @property
    def tab(self):
        return "recent" if self.tabs["recent"].isChecked() else "favorites"

    def show_codes(self, codes, listed, count=""):
        while self.row.count():
            widget = self.row.takeAt(0).widget()
            if widget is self.hint:
                widget.hide()
            elif widget:
                widget.setParent(None)
                widget.deleteLater()
        self.buttons = []
        for code in codes:
            chip = ChipButton(code, code in listed)
            chip.clicked.connect(lambda _c=False, c=code: self.picked.emit(c))
            self.row.addWidget(chip)
            self.buttons.append(chip)
        if not codes:
            self.hint.setText(self.HINTS[self.tab])
            self.row.addWidget(self.hint)
            self.hint.show()
        self.row.addStretch(1)
        self.count.setText(count)


class FavoritesFullOverlay(Overlay):
    """Shown when a sixth favorite is added: click one of the five to swap it out."""

    chosen = pyqtSignal(str, str)  # (favorite to remove, country to add)

    def __init__(self, parent):
        super().__init__(parent)
        self.new_code = None
        self.chips = []
        body = self.banner_layout(WarningBanner())
        info = QHBoxLayout()
        info.setSpacing(8)
        self.info_sign = QLabel()
        self.info_sign.setFixedSize(20, 20)
        self.message = QLabel()
        self.message.setWordWrap(True)
        info.addWidget(self.info_sign, 0, Qt.AlignmentFlag.AlignTop)
        info.addWidget(self.message, 1)
        body.addLayout(info)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(6)
        self.grid.setVerticalSpacing(6)
        body.addSpacing(2)
        body.addLayout(self.grid)
        body.addSpacing(4)
        self.add_buttons(body)  # only Close

    def fill(self, new_code, favorites):
        self.new_code = new_code
        color = self.palette().color(QPalette.ColorRole.WindowText)
        self.info_sign.setPixmap(info_icon(color).pixmap(20, 20))
        self.message.setText(f"All {MARKS_MAX} favorite slots are full. To add {name_of(new_code)}, "
                             f"first unselect one of these:")
        for chip in self.chips:
            chip.setParent(None)
            chip.deleteLater()
        self.chips = []
        for i, code in enumerate(favorites[:MARKS_MAX]):
            chip = ChipButton(code)
            chip.setToolTip(f"Replace {name_of(code)} with {name_of(new_code)}")
            chip.clicked.connect(lambda _c=False, c=code: self.swap(c))
            self.grid.addWidget(chip, i // 3, i % 3, Qt.AlignmentFlag.AlignCenter)
            self.chips.append(chip)
        self.stops = [*self.chips, self.btn_close]

    def open_for(self, new_code, favorites):
        self.fill(new_code, favorites)
        self.open()

    def swap(self, old):
        new = self.new_code
        self.dismiss()
        self.chosen.emit(old, new)


class ProgressBanner(Banner):
    """The banner look with the country flag inside a ring. A comet circles the ring while the command
    runs; then the ring turns green with a tick (it worked) or red with a mark (it did not)."""

    RING = {"working": "#ffb02e", "done": "#2fd27a", "error": "#ff4d4d"}
    SPIN_MS = 1500  # one lap

    def __init__(self):
        super().__init__()
        self.state, self.title, self.number, self.code = "working", "", "VPN", None
        self.flag = None  # None: no flag for this code, so the app icon is drawn
        self.clock = QElapsedTimer()
        self.clock.start()

    def show_state(self, state, title, number, code):
        if code != self.code:
            self.flag = flag_pixmap(code, 64, 48) if code else None
        self.state, self.title, self.number, self.code = state, title, number, code
        self.setAccessibleName(f"{title} {number}")
        self.update()

    def phase(self):
        """How far round the ring the comet is, 0 to 1."""
        return (self.clock.elapsed() % self.SPIN_MS) / self.SPIN_MS

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.paint_backdrop(p)
        self.paint_ring(p)
        self.paint_words(p, self.title, self.number)
        self.paint_edge(p)
        p.end()

    def paint_ring(self, p):
        cx, cy, r = self.width() / 2, 56.0, 45.0
        centre = QPointF(cx, cy)
        color = QColor(self.RING[self.state])
        if self.flag is not None:
            p.drawPixmap(QPoint(round(cx) - 32, round(cy) - 24), self.flag)
        else:
            app_icon().paint(p, QRect(round(cx) - 30, round(cy) - 30, 60, 60))
        p.setBrush(Qt.BrushStyle.NoBrush)
        track = QColor(color)
        track.setAlpha(50)
        p.setPen(QPen(track, 4))
        p.drawEllipse(centre, r, r)
        if self.state == "working":
            self.paint_comet(p, centre, r, color)
            return
        for width, alpha in ((12, 28), (7, 50)):  # soft glow
            glow = QColor(color)
            glow.setAlpha(alpha)
            p.setPen(QPen(glow, width))
            p.drawEllipse(centre, r, r)
        p.setPen(QPen(color, 4))
        p.drawEllipse(centre, r, r)
        self.paint_badge(p, QPointF(cx + 33, cy + 33), color)

    def paint_comet(self, p, centre, r, color):
        head = 90 - 360 * self.phase()  # degrees anticlockwise from 3 o'clock, so it turns clockwise
        for width, strength in ((12, 0.22), (4.5, 1.0)):  # soft glow, then the bright line
            grad = QConicalGradient(centre, head)
            for at, alpha in ((0, 255), (0.3, 120), (0.62, 0), (1, 0)):
                c = QColor(color)
                c.setAlpha(int(alpha * strength))
                grad.setColorAt(at, c)
            p.setPen(QPen(QBrush(grad), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawEllipse(centre, r, r)
        tip = QPointF(centre.x() + r * math.cos(math.radians(head)), centre.y() - r * math.sin(math.radians(head)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color.lighter(160))
        p.drawEllipse(tip, 3.6, 3.6)

    def paint_badge(self, p, c, color):
        """A round tick (it worked) or exclamation mark (it did not) at the flag's lower right."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0a1b2e"))  # a dark rim, so the badge stands out from the ring and the flag
        p.drawEllipse(c, 15, 15)
        p.setBrush(color)
        p.drawEllipse(c, 12, 12)
        ink = QPen(QColor("#06121f"), 2.8)
        ink.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(ink)
        strokes = [(-5, 0, -1.5, 3.5), (-1.5, 3.5, 5, -3.5)] if self.state == "done" else [(0, -5, 0, 1.5), (0, 5.5, 0, 5.5)]
        for x1, y1, x2, y2 in strokes:
            p.drawLine(c + QPointF(x1, y1), c + QPointF(x2, y2))


class ConnectingOverlay(Overlay):
    """Opens when a command that needs the password starts and stays until it has finished.

    A success shows for a moment and closes by itself; an error stays until it is closed. While the
    command runs nothing closes it: not Esc, not a click outside, not switching to the password prompt.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.state = "idle"  # idle, working, done or error
        self.job = make_job("other")
        self.fallback = None  # what gets the keyboard back if the button that had it is now disabled
        self.banner = ProgressBanner()
        body = self.banner_layout(self.banner)
        self.message = QLabel()
        bold = self.message.font()
        bold.setBold(True)
        self.message.setFont(bold)
        self.detail = QLabel()
        self.detail.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.detail.setMinimumHeight(2 * self.detail.fontMetrics().lineSpacing())
        self.note = QLabel("More details are in the log.")
        self.note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        for lab in (self.message, self.detail, self.note):
            lab.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            lab.setWordWrap(True)
            body.addWidget(lab)
        self.note.hide()
        body.addSpacing(4)
        self.add_buttons(body)  # only Close
        self.spin = QTimer(self)  # moves the comet
        self.spin.setInterval(33)
        self.spin.timeout.connect(self.banner.update)
        self.close_timer = QTimer(self)  # closes a success
        self.close_timer.setSingleShot(True)
        self.close_timer.timeout.connect(self.close_result)

    def show_job(self, state, message=None, detail=""):
        self.state = state
        self.banner.show_state(state, self.job["titles"][state], self.job["number"], self.job["code"])
        self.message.setText(message or self.job["texts"][state])
        self.detail.setText(detail)
        self.detail.setToolTip(detail)
        self.note.setVisible(state == "error")
        self.btn_close.setEnabled(state != "working")

    def begin(self, job):
        self.close_timer.stop()
        self.job = job
        self.show_job("working", detail="A password prompt may appear. This can take a few seconds.")
        if not self.isVisible():
            self.open()
        self.spin.start()

    def succeed(self):
        self.spin.stop()
        self.show_job("done")
        self.close_timer.start(RESULT_MS)

    def fail(self, detail, message=None):
        self.spin.stop()
        self.close_timer.stop()
        self.show_job("error", message, shorten(detail))
        self.btn_close.setFocus()

    def close_result(self):
        self.state = "idle"
        self.dismiss()

    def dismiss(self):
        if self.state == "working":
            return  # the command is still running
        self.state = "idle"
        self.spin.stop()
        self.close_timer.stop()
        self.hide()
        back = self.before if self.before is not None and self.before.isEnabled() else self.fallback
        if back is not None:
            back.setFocus()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:  # unlike the other panels, switching windows does not close it
            self.setGeometry(obj.rect())
        return False

    def tallest(self):
        """Height of the card with the most text it can show, so the window can be made tall enough."""
        before = (self.message.text(), self.detail.text(), self.note.isHidden())
        self.message.setText("x")
        self.detail.setText("\n".join("x" for _ in range(ERROR_LINES + 2)))
        self.note.setHidden(False)
        height = self.card.heightForWidth(self.card.width())
        self.message.setText(before[0])
        self.detail.setText(before[1])
        self.note.setHidden(before[2])
        return height


class Window(QWidget):
    def __init__(self, appearance=None):
        super().__init__()
        self.appearance = appearance or Appearance(QApplication.instance())
        self.appearance.apply()
        self.setWindowTitle(f"{APP_TITLE} v{__version__}")
        self.setWindowIcon(app_icon())
        self.resize(460, 700)

        self.codes = load_codes()
        self.marks = Marks(USER_DIR / "marks.json")
        self.recent = parse_recent(self.appearance.settings.value("recent", ""))
        self.icons = {}
        self.active, self.enabled = set(), set()
        self.proc = None
        self.busy = False
        self.shown = False
        self.fetcher = Fetcher()
        self.fetcher.done.connect(self.on_list_fetched)

        root = QVBoxLayout(self)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search country or code…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.apply_filter)

        self.theme_btn = QToolButton()
        self.theme_btn.setIconSize(QSize(20, 20))
        self.theme_btn.setFixedSize(self.search.sizeHint().height(), self.search.sizeHint().height())
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.setAccessibleName("Appearance")
        self.theme_btn.clicked.connect(self.show_appearance_menu)

        self.info_btn = QToolButton()
        self.info_btn.setIconSize(self.theme_btn.iconSize())
        self.info_btn.setFixedSize(self.theme_btn.size())
        self.info_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.info_btn.setAccessibleName("About")
        self.info_btn.setToolTip(f"About {APP_TITLE}")

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.search, 1)
        top.addWidget(self.info_btn)
        top.addWidget(self.theme_btn)
        root.addLayout(top)

        self.chips = ChipStrip()
        self.chips.picked.connect(self.pick_from_chip)
        self.chips.tabChanged.connect(lambda _tab: self.refresh_chips())
        root.addWidget(self.chips)

        self.listw = CountryList(self.marks)
        self.listw.markClicked.connect(self.toggle_mark)
        self.listw.menuRequested.connect(self.show_mark_menu)
        self.listw.setIconSize(QSize(36, 28))
        self.listw.setUniformItemSizes(True)
        self.listw.currentItemChanged.connect(self.update_buttons)
        root.addWidget(self.listw, 1)

        self.status = StatusPanel()
        root.addWidget(self.status)

        grid = QGridLayout()
        self.btn_start = QPushButton("Start")
        self.btn_stop = QPushButton("Stop")
        self.btn_enable = QPushButton("Enable at boot")
        self.btn_disable = QPushButton("Disable at boot")
        grid.addWidget(self.btn_start, 0, 0)
        grid.addWidget(self.btn_stop, 0, 1)
        grid.addWidget(self.btn_enable, 1, 0)
        grid.addWidget(self.btn_disable, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        self.btn_start.clicked.connect(self.do_start)
        self.btn_stop.clicked.connect(self.do_stop)
        self.btn_enable.clicked.connect(self.do_enable)
        self.btn_disable.clicked.connect(self.do_disable)

        # Information, not a setting: the hide.me client can't run a second tunnel properly.
        self.single_note = QLabel("Only one location at a time")
        self.single_note.setToolTip(
            "Start: stops any other running hide.me location first.\n"
            "Enable: disables any other location that starts at boot."
        )
        grid.addWidget(self.single_note, 2, 0)

        self.splash_box = QCheckBox("Show splash screen at start")
        self.splash_box.setChecked(splash_wanted())
        self.splash_box.toggled.connect(lambda on: self.appearance.settings.setValue("splash", on))
        grid.addWidget(self.splash_box, 2, 1)  # under "Disable at boot"

        self.btn_update = QPushButton("Update list from hide.me")
        self.btn_update.clicked.connect(self.do_update_list)
        root.addWidget(self.btn_update)

        self.logw = QPlainTextEdit()
        self.logw.setReadOnly(True)
        self.logw.setMaximumHeight(120)
        root.addWidget(self.logw)

        # footer / status bar: version, credit, license
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(line)
        foot = QHBoxLayout()
        foot.setContentsMargins(2, 0, 2, 0)
        small = self.font()
        if small.pointSizeF() > 0:
            small.setPointSizeF(max(7.0, small.pointSizeF() - 1.5))
        left = LinkLabel(f"v{__version__}", "", lambda _url: self.updates.open())
        right = LinkLabel(LICENSE_NAME, LICENSE_URL, self.open_url)
        before, _, after = CREDIT.partition(AUTHOR)
        by, assist = QLabel(before.strip()), QLabel(after.strip())
        author = LinkLabel(AUTHOR, REPO_URL, self.open_url)
        for lab in (left, by, author, assist, right):
            lab.setFont(small)
            if isinstance(lab, LinkLabel):  # blue and underlined, like a web link
                font = lab.font()
                font.setUnderline(True)
                lab.setFont(font)
                lab.setForegroundRole(QPalette.ColorRole.Link)
            else:
                lab.setForegroundRole(QPalette.ColorRole.PlaceholderText)
                lab.setToolTip(f"{APP_TITLE} v{__version__}: unofficial, not affiliated with hide.me")
        left.setToolTip("Check for updates")
        mid = QHBoxLayout()
        mid.setSpacing(by.fontMetrics().horizontalAdvance(" "))
        mid.addStretch(1)
        for lab in (by, author, assist):
            mid.addWidget(lab)
        mid.addStretch(1)
        foot.addWidget(left, 1, Qt.AlignmentFlag.AlignLeft)  # only the text is clickable
        foot.addLayout(mid, 3)
        foot.addWidget(right, 1, Qt.AlignmentFlag.AlignRight)
        root.addLayout(foot)

        self.about = AboutOverlay(self, self.open_url, self.do_polkit)
        self.info_btn.clicked.connect(self.about.open)
        self.updates = UpdateOverlay(self, self.open_url)
        self.favfull = FavoritesFullOverlay(self)
        self.favfull.chosen.connect(self.swap_favorite)
        self.favfull.fill("xx", ["aa", "bb", "cc", "dd", "ee"])  # sample, to size the panel
        self.connecting = ConnectingOverlay(self)
        self.connecting.fallback = self.listw
        # never let the window get so short that the About or favorites panel is cut off
        self.setMinimumHeight(max(self.minimumSizeHint().height(),
                                  self.about.card.heightForWidth(self.about.card.width()) + 12,
                                  self.favfull.card.heightForWidth(self.favfull.card.width()) + 12,
                                  self.connecting.tallest() + 12))

        self.fill_list()
        self.refresh_chips()
        if self.marks.problem:
            self.log("✗ " + self.marks.problem)
        self.refresh_state(force=True, select=True)
        self.update_buttons()
        self.update_theme_button()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_state)
        self.timer.start(4000)

        # In "System" mode, notice when the desktop switches between light and dark.
        self.theme_timer = QTimer(self)
        self.theme_timer.timeout.connect(self.appearance.apply)
        self.theme_timer.start(8000)
        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(
                lambda *_: self.appearance.apply())
        except AttributeError:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        if not self.shown:  # first time only: don't move the list while it is being browsed
            self.shown = True
            QTimer.singleShot(0, self.center_current)  # once the list has its real height

    def center_current(self):
        item = self.listw.currentItem()
        if item:
            self.listw.scrollToItem(item, QListWidget.ScrollHint.PositionAtCenter)

    # ---- appearance --------------------------------------------------------
    def update_theme_button(self):
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        self.theme_btn.setIcon(appearance_icon(self.appearance.mode, color))
        self.info_btn.setIcon(info_icon(color))
        self.theme_btn.setToolTip(f"Appearance: {self.appearance.mode.capitalize()}")

    def show_appearance_menu(self):
        menu = QMenu(self)
        group = QActionGroup(menu)
        group.setExclusive(True)
        color = self.palette().color(QPalette.ColorRole.WindowText)
        for mode in Appearance.MODES:
            act = QAction(appearance_icon(mode, color), mode.capitalize(), menu)
            act.setCheckable(True)
            act.setChecked(mode == self.appearance.mode)
            act.triggered.connect(lambda _checked=False, m=mode: self.set_appearance(m))
            group.addAction(act)
            menu.addAction(act)
        x = self.theme_btn.width() - menu.sizeHint().width()
        menu.exec(self.theme_btn.mapToGlobal(QPoint(x, self.theme_btn.height())))

    def set_appearance(self, mode):
        self.appearance.set_mode(mode)
        self.update_theme_button()
        self.paint_items()

    def changeEvent(self, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            if hasattr(self, "theme_btn") and hasattr(self, "listw") and hasattr(self, "status"):
                self.update_theme_button()
                self.paint_items()
                self.update_status()
        super().changeEvent(event)

    # ---- list ------------------------------------------------------------
    def icon_for(self, code):
        if code not in self.icons:
            self.icons[code] = make_flag_icon(code)
        return self.icons[code]

    def current_code(self):
        it = self.listw.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def fill_list(self):
        keep = self.current_code()
        self.listw.clear()
        for code in sorted(self.codes, key=lambda c: name_of(c).lower()):
            it = QListWidgetItem(self.icon_for(code), "")
            it.setData(Qt.ItemDataRole.UserRole, code)
            self.listw.addItem(it)
        self.paint_items()
        self.apply_filter()
        if keep:
            self.select_code(keep)

    def select_code(self, code, center=False):
        hint = QListWidget.ScrollHint.PositionAtCenter if center else QListWidget.ScrollHint.EnsureVisible
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                self.listw.setCurrentItem(it)
                self.listw.scrollToItem(it, hint)
                return

    # ---- favorites, service marks, recent ----------------------------------------
    def toggle_mark(self, code, mark):
        """Flip one mark of a country: 'discord', 'reddit' or 'star' (favorite)."""
        if mark == "star":
            if self.marks.is_favorite(code):
                self.marks.remove_favorite(code)
            elif self.marks.full():
                self.favfull.open_for(code, self.marks.favorites)  # swap one out instead
                return
            else:
                self.marks.add_favorite(code)
        else:
            self.marks.toggle_tag(code, mark)
        self.marks_changed()

    def swap_favorite(self, old, new):
        self.marks.replace_favorite(old, new)
        self.marks_changed()

    def marks_changed(self):
        if self.marks.error:
            self.log(f"✗ Could not save favorites and marks: {self.marks.error}")
        self.listw.viewport().update()
        self.refresh_chips()

    def build_mark_menu(self, code):
        menu = QMenu(self)
        head = menu.addAction(self.icon_for(code), name_of(code))
        head.setEnabled(False)
        menu.addSeparator()
        dark = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
        for tag, text in (("discord", "Discord works here"), ("reddit", "Reddit works here"),
                          ("star", "Favorite")):
            on = self.marks.is_favorite(code) if tag == "star" else self.marks.has_tag(code, tag)
            act = menu.addAction(mark_icon(tag, True, dark), text)
            act.setCheckable(True)
            act.setChecked(on)
            act.setData(tag)
            act.triggered.connect(lambda _checked=False, c=code, t=tag: self.toggle_mark(c, t))
        return menu

    def popup_menu(self, menu, pos):
        menu.exec(pos)

    def show_mark_menu(self, code, pos):
        self.popup_menu(self.build_mark_menu(code), pos)

    def refresh_chips(self):
        if self.chips.tab == "favorites":
            codes = self.marks.favorites[:MARKS_MAX]
            count = f"{len(self.marks.favorites)}/{MARKS_MAX}" if codes else ""
        else:
            codes, count = self.recent, ""
        self.chips.show_codes(codes, set(self.codes), count)

    def pick_from_chip(self, code):
        """A chip was clicked: select that country, centred. Start still does the connecting."""
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == code:
                if it.isHidden():
                    self.search.clear()  # the search was hiding it
                self.select_code(code, center=True)
                return

    def record_recent(self, code):
        if not code:
            return
        self.recent = ([code] + [c for c in self.recent if c != code])[:RECENT_MAX]
        self.appearance.settings.setValue("recent", " ".join(self.recent))
        self.appearance.settings.sync()
        self.refresh_chips()

    def paint_items(self):
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            tags = []
            if code in self.active:
                tags.append("connected")
            if code in self.enabled:
                tags.append("starts at boot")
            text = f"{name_of(code)}   ({code})"
            if tags:
                text += "   — " + ", ".join(tags)
            it.setText(text)
            f = it.font()
            f.setBold(code in self.active)
            it.setFont(f)
            dark_bg = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
            green = QColor("#4cc37a") if dark_bg else QColor("#2e9e4f")
            it.setForeground(QBrush(green) if code in self.active else QBrush())

    def apply_filter(self):
        q = self.search.text().strip().lower()
        for i in range(self.listw.count()):
            it = self.listw.item(i)
            code = it.data(Qt.ItemDataRole.UserRole)
            it.setHidden(bool(q) and q not in code and q not in name_of(code).lower())

    # ---- state -----------------------------------------------------------
    def lock_colors(self):
        """(connected green, not-connected red), readable on the current background."""
        dark = self.palette().color(QPalette.ColorRole.Base).lightness() < 128
        return (QColor("#4cc37a"), QColor("#ff6b6b")) if dark else (QColor("#2e9e4f"), QColor("#d03a3a"))

    def update_status(self):
        if self.busy:
            return
        green, red = self.lock_colors()
        self.status.set_state(self.active, self.enabled, green, red)

    def refresh_state(self, force=False, select=False):
        if self.busy:
            return
        active, enabled = active_locations(), enabled_locations()
        if force or (active, enabled) != (self.active, self.enabled):
            self.active, self.enabled = active, enabled
            self.paint_items()
            self.update_status()
            self.update_buttons()
        if select and self.listw.currentItem() is None:
            for pool in (self.active, self.enabled):
                for code in sorted(pool):
                    self.select_code(code)
                    if self.current_code():
                        return

    def update_buttons(self, *_):
        code = self.current_code()
        for b in (self.btn_start, self.btn_enable):
            b.setEnabled(bool(code) and not self.busy)
        # Stop acts on whatever is connected, not on the selected country.
        self.btn_stop.setEnabled(bool(self.active) and not self.busy)
        running = " ".join(unit_of(c) for c in sorted(self.active))
        self.btn_stop.setToolTip(f"systemctl stop {running}" if running else "Nothing is connected")
        # Disable acts on whatever starts at boot, not on the selected country.
        self.btn_disable.setEnabled(bool(self.enabled) and not self.busy)
        boot = " ".join(unit_of(c) for c in sorted(self.enabled))
        self.btn_disable.setToolTip(f"systemctl disable {boot}" if boot else "Nothing starts at boot")
        if code:
            u = unit_of(code)
            self.btn_start.setToolTip(f"systemctl start {u}")
            self.btn_enable.setToolTip(f"systemctl enable {u}")

    def set_busy(self, busy):
        self.busy = busy
        self.btn_update.setEnabled(not busy)
        self.update_buttons()
        if busy:
            self.status.show_text("Working… (connecting can take a few seconds)")

    # ---- actions ---------------------------------------------------------
    def log(self, text):
        self.logw.appendPlainText(text)

    def do_start(self):
        code = self.current_code()
        if not code:
            return
        u = unit_of(code)
        script = START_SINGLE.replace("@UNIT@", u)
        self.run(privileged("start", [code], ["/bin/sh", "-c", script]),
                 f"start {u} (stopping other locations first)", u, make_job("start", [code]))

    def do_stop(self):
        codes = sorted(active_locations())
        units = [unit_of(c) for c in codes]
        if units:
            self.run(privileged("stop", codes, ["systemctl", "stop", *units]),
                     "systemctl stop " + " ".join(units), job=make_job("stop", codes))
        else:
            self.refresh_state(force=True)

    def do_enable(self):
        code = self.current_code()
        if not code:
            return
        u = unit_of(code)
        script = ENABLE_SINGLE.replace("@UNIT@", u).replace("@DIR@", shlex.quote(str(UNIT_DIR)))
        self.run(privileged("enable", [code], ["/bin/sh", "-c", script]),
                 f"enable {u} (disabling other locations first)", job=make_job("enable", [code]))

    def do_disable(self):
        codes = sorted(enabled_locations())
        units = [unit_of(c) for c in codes]
        if units:
            self.run(privileged("disable", codes, ["systemctl", "disable", *units]),
                     "systemctl disable " + " ".join(units), job=make_job("disable", codes))
        else:
            self.refresh_state(force=True)

    def do_polkit(self, action):
        """Install or remove the custom password window. This one run still uses the standard password window."""
        flag = "--install-polkit" if action == "install" else "--uninstall-polkit"
        self.run([*self_command(), flag], f"{action} the custom password message ({flag})",
                 job=make_job("polkit_install" if action == "install" else "polkit_remove"))

    def run(self, args, title, start_unit=None, job=None):
        if self.proc:
            return
        self.log(f"$ {title}")
        self.connecting.begin(job or make_job("other", label=title))  # before set_busy: it remembers who had the keyboard
        self.set_busy(True)
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment()
        for k, v in clean_env().items():
            env.insert(k, v)
        p.setProcessEnvironment(env)
        p.finished.connect(lambda code, _st: self.on_finished(code, start_unit))
        p.errorOccurred.connect(self.on_process_error)
        self.proc = p
        if IN_FLATPAK:
            p.start("flatpak-spawn", ["--host", "pkexec", *args])
        else:
            p.start("pkexec", args)

    def on_process_error(self, err):
        if err == QProcess.ProcessError.FailedToStart:
            self.log("✗ Could not run pkexec (is polkit installed?)" + (" via flatpak-spawn" if IN_FLATPAK else ""))
            self.proc = None
            self.set_busy(False)
            self.refresh_state(force=True)
            self.connecting.fail("Is polkit installed?" + (" (run through flatpak-spawn)" if IN_FLATPAK else ""),
                                 "Could not run pkexec, the password helper.")

    def on_finished(self, code, start_unit):
        out = bytes(self.proc.readAll()).decode(errors="replace").strip()
        self.proc.deleteLater()
        self.proc = None
        if out:
            self.log(out)
        failure = None  # (what the panel says, what it adds) when the command did not work
        if code == 0:
            self.log("✓ Done")
            self.record_recent(code_of_unit(start_unit))
        elif code in (126, 127):
            self.log("✗ Authentication was cancelled or failed")
            failure = (out or "The command was not run.", "Authentication was cancelled or failed.")
        else:
            self.log(f"✗ Failed (exit code {code})")
            hint = ""
            if "not found" in out.lower() or "not-found" in out.lower():
                hint = "Is the hide.me CLI client installed? (github.com/eventure/hide.client.linux)\n"
                self.log("  " + hint.strip())
            elif start_unit:
                self.log_journal(start_unit)
            failure = (hint + (out or f"Exit code {code}"), None)
        self.set_busy(False)
        self.refresh_state(force=True)
        self.about.refresh_password()
        if failure:
            self.connecting.fail(*failure)
        else:
            self.connecting.succeed()

    def log_journal(self, unit):
        try:
            tail = subprocess.run(
                HOST + ["journalctl", "-u", unit, "-n", "10", "--no-pager", "-o", "cat"],
                capture_output=True, text=True, timeout=5, env=clean_env(),
            ).stdout.strip()
        except Exception:
            return
        if tail:
            self.log("— last log lines —\n" + tail)

    # ---- links -----------------------------------------------------------
    def open_url(self, url):
        """Open a web page in the default browser."""
        self.log(f"Opening {url}")
        try:  # clean_env: the AppImage's libraries must not leak into the browser
            subprocess.Popen(HOST + ["xdg-open", url], env=clean_env(), start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            if not QDesktopServices.openUrl(QUrl(url)):
                self.log("✗ Could not open a browser. Copy the address above.")

    # ---- online list -----------------------------------------------------
    def do_update_list(self):
        self.btn_update.setEnabled(False)
        self.log("Fetching location list from hide.me…")
        self.fetcher.start()

    def on_list_fetched(self, codes, error):
        self.btn_update.setEnabled(not self.busy)
        if error or len(codes) < 15:
            self.log(f"✗ Could not update the list ({error or 'too few locations returned'}). "
                     "Keeping the current list.")
            return
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(codes))
        except OSError:
            pass
        self.codes = codes
        self.fill_list()
        self.refresh_chips()
        self.log(f"✓ List updated: {len(codes)} locations (cache: {CACHE_FILE})")


def splash_wanted():
    return app_settings().value("splash", True, type=bool)


# Where things are inside loading_bar.png (empty bar on top, full bar below).
BAR_EMPTY = (72, 125, 1104, 174)    # x, y, width, height
BAR_FULL = (72, 535, 1104, 174)
BAR_CHANNEL = (52, 47, 1000, 81)    # the part that fills, relative to one bar
BAR_SIZE = 0.40                     # bar width, as a share of the splash width
BAR_FROM_BOTTOM = 1 / 6             # bar centre, as a share of the splash height


class Splash(QWidget):
    """The start-up picture: the loading bar fills for SPLASH_MS, everything
    fades out over FADE_MS, then `done` is emitted. Clicks do nothing.

    The fade is painted, because Wayland ignores window opacity."""

    done = pyqtSignal()

    def __init__(self, picture, bar, size):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(size)
        self.picture = picture  # in device pixels
        self.bar = None
        if not bar.isNull():
            width = round(picture.width() * BAR_SIZE)
            self.bar = [bar.copy(*part).scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
                        for part in (BAR_EMPTY, BAR_FULL)]
        self.elapsed = 0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def start(self):
        self.clock.start()
        self.timer.start(16)

    def tick(self):
        self.elapsed = self.clock.elapsed()
        self.update()
        if self.elapsed >= SPLASH_MS + FADE_MS:
            self.timer.stop()
            self.done.emit()

    def progress(self):
        return min(1.0, self.elapsed / SPLASH_MS)

    def opacity(self):
        return 1.0 - min(1.0, max(0, self.elapsed - SPLASH_MS) / FADE_MS)

    def compose(self):
        """Picture plus bar as one image, so that they fade as one."""
        frame = self.picture.copy()
        if self.bar:
            empty, full = self.bar
            x = (frame.width() - empty.width()) // 2
            y = round(frame.height() * (1 - BAR_FROM_BOTTOM) - empty.height() / 2)
            cx, cy, cw, ch = (round(v * empty.width() / BAR_EMPTY[2]) for v in BAR_CHANNEL)
            filled = round(cw * self.progress())
            p = QPainter(frame)
            p.drawPixmap(x, y, empty)
            if filled:
                p.drawPixmap(x + cx, y + cy, full, cx, cy, filled, ch)
            p.end()
        return frame

    def paintEvent(self, event):
        p = QPainter(self)
        p.setOpacity(self.opacity())
        p.drawPixmap(self.rect(), self.compose())
        p.end()


def make_splash():
    """The splash window, or None if it is switched off or splash.png can't be read."""
    if not splash_wanted():
        return None
    pm = QPixmap(str(SPLASH_FILE))
    if pm.isNull():
        return None
    screen = QGuiApplication.primaryScreen()
    dpr = screen.devicePixelRatio()
    width = min(SPLASH_WIDTH, int(screen.availableGeometry().width() * 0.8))
    pm = pm.scaledToWidth(round(width * dpr), Qt.TransformationMode.SmoothTransformation)
    splash = Splash(pm, QPixmap(str(BAR_FILE)), QSize(width, round(pm.height() / dpr)))
    splash.move(screen.availableGeometry().center() - splash.rect().center())
    return splash


def main():
    installed = bool(FLATPAK_ID) or desktop_file_installed()
    if not installed:
        # Without a menu entry, Qt's registration with the desktop portal prints
        # a harmless "App info not found" warning. Run with --install to fix it
        # properly; until then, keep that one message out of the terminal.
        rules = os.environ.get("QT_LOGGING_RULES", "")
        os.environ["QT_LOGGING_RULES"] = (rules + ";" if rules else "") + "qt.qpa.services=false"
    app = QApplication(sys.argv)
    app.setApplicationName("hide.me VPN")
    app.setApplicationVersion(__version__)
    if installed:
        app.setDesktopFileName(FLATPAK_ID or APP_ID)
    app.setWindowIcon(app_icon())
    splash = make_splash()
    if splash:
        splash.show()
        app.processEvents()  # paint it before building the main window
    win = Window()

    def open_window():
        win.show()
        if splash:
            splash.close()

    if splash:
        splash.done.connect(open_window)
        splash.start()  # after Window() is built, so the bar doesn't jump
    else:
        open_window()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
