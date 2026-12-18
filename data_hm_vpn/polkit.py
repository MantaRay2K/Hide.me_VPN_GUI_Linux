"""Password window: the polkit policy and the small root helper (no Qt in here)."""
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from data_hm_vpn import config, i18n
from data_hm_vpn.config import APP_ID, APP_TITLE, ICON_FILE, REPO_URL, SCRIPT_FILE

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
POLKIT_DESCRIPTION = "Control the hide.me VPN"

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
    return HELPER_SH.replace("@SYSTEMCTL@", shlex.quote(SYSTEMCTL)).replace("@UNIT_DIR@", shlex.quote(str(config.UNIT_DIR)))


def localized(tag, key, default):
    """The XML lines of one policy text: English first, then one line per built-in language that has it.
    Polkit shows the one that fits the language of the computer (not the one chosen in the program)."""
    from xml.sax.saxutils import escape
    texts = i18n.builtin(key)
    lines = [f"    <{tag}>{escape(texts.pop('en', default))}</{tag}>"]
    lines += [f'    <{tag} xml:lang="{code}">{escape(text)}</{tag}>' for code, text in texts.items()]
    return "\n".join(lines)


def policy_text():
    from xml.sax.saxutils import escape
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>{escape(APP_TITLE)} (unofficial)</vendor>
  <vendor_url>{escape(REPO_URL)}</vendor_url>
  <action id="{POLKIT_ID}">
{localized("description", "polkit.description", POLKIT_DESCRIPTION)}
{localized("message", "polkit.message", POLKIT_MESSAGE)}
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
    owned), 'outdated' (something is there but differs)."""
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
    return [appimage] if appimage else [sys.executable, str(SCRIPT_FILE)]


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
