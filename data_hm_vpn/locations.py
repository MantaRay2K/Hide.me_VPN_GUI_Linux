"""hide.me locations: the systemd units, the cached list and the server fetch."""
import glob
import json
import re
import subprocess
import threading
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from data_hm_vpn import config
from data_hm_vpn.config import API_URL, APP_ID
from data_hm_vpn.countries import COUNTRIES
from data_hm_vpn.launcher import clean_env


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


def unit_of(code):
    return f"hide.me@{code}.service"


def code_of_unit(unit):
    found = re.fullmatch(r"hide\.me@(.+)\.service", unit or "")
    return found.group(1) if found else None


def active_locations():
    """Codes of hide.me@<code> units that are active/activating right now."""
    try:
        out = subprocess.run(
            ["systemctl", "list-units", "hide.me@*", "--plain", "--no-legend", "--no-pager"],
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
    names = [Path(p).name for p in glob.glob(str(config.UNIT_DIR / "*.wants" / "hide.me@*.service"))]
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
        codes = json.loads(config.CACHE_FILE.read_text())
        codes = [c for c in codes if isinstance(c, str) and CODE_RE.match(c)]
        if len(codes) >= 15:
            return codes
    except Exception:
        pass
    return list(COUNTRIES)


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
