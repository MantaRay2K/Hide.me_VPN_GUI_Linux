"""Connection timer: how long the VPN has been on.

The VPN is a systemd service, so it keeps running when the window is closed. systemd remembers the moment the
service went active, and this module asks for that moment. So closing and reopening the window never restarts
the clock; it starts again only for a new connection (a new country, a reboot, hide.me reconnecting by itself).
Real wall-clock time is counted, so a night of suspend counts as connected time.
No PyQt6 in here: the window (StatusPanel) only draws what this module works out."""
import re
import subprocess
import time

from data_hm_vpn.launcher import clean_env
from data_hm_vpn.locations import code_of_unit, unit_of

PERIOD = 20.0        # seconds between two looks at a connection that is already known (to notice a reconnect)
PROPS = ("Id", "ActiveEnterTimestamp", "ActiveEnterTimestampMonotonic")


def format_elapsed(seconds):
    """01:23:45, and 2d 01:23:45 after a day."""
    s = max(0, int(seconds))
    days, s = divmod(s, 86400)
    hours, s = divmod(s, 3600)
    minutes, s = divmod(s, 60)
    return (f"{days}d " if days else "") + f"{hours:02d}:{minutes:02d}:{s:02d}"


def _blocks(text):
    """`systemctl show` prints one block of Key=Value lines per unit, with a blank line between them."""
    for block in re.split(r"\n\s*\n", text.strip()):
        found = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        if found:
            yield found


def _show(units, unix_style):
    cmd = ["systemctl", "show"]
    for prop in PROPS:
        cmd += ["-p", prop]
    if unix_style:
        cmd.append("--timestamp=unix")
    run = subprocess.run(cmd + list(units), capture_output=True, text=True, timeout=5, env=clean_env())
    return run.stdout if run.returncode == 0 else None


def read_since(codes, now=None, mono=None):
    """{code: seconds since the epoch when its service went active}. A service that is not active yet
    (still connecting) is left out. Any problem gives an empty answer, never an error."""
    units = [unit_of(c) for c in codes]
    if not units:
        return {}
    now = time.time() if now is None else now
    mono = time.clock_gettime(time.CLOCK_MONOTONIC) if mono is None else mono
    try:
        out = _show(units, True)
        if out is None:                  # a systemd too old for --timestamp=unix: use the monotonic clock instead
            out = _show(units, False)
    except (OSError, subprocess.SubprocessError):
        return {}
    found = {}
    for block in _blocks(out or ""):
        m = re.fullmatch(r"(?:@(\d+(?:\.\d+)?))?", block.get("ActiveEnterTimestamp", "").strip())
        when = float(m.group(1)) if m and m.group(1) else None
        if when is None:                 # no "@seconds" form: work it out from the monotonic clock (suspend not counted)
            micro = block.get("ActiveEnterTimestampMonotonic", "0").strip()
            when = now - (mono - int(micro) / 1e6) if micro.isdigit() and int(micro) > 0 else None
        code = code_of_unit(block.get("Id", ""))
        if code and when:
            found[code] = when
    return found


class Tracker:
    """Remembers when each connected location went active. `update` is called with every state check."""

    def __init__(self, reader=read_since, clock=time.monotonic):
        self.reader, self.clock = reader, clock
        self.since = {}
        self.asked = None       # when systemd was last asked (None: look at the next chance)

    def ask_again(self):
        """The next `update` looks again (the window was hidden for a while)."""
        self.asked = None

    def update(self, active, visible=True):
        """True when the start time to show has changed. systemd is asked only for a connection without a known
        start (still connecting), and now and then while the window is visible, to notice a reconnect."""
        before = dict(self.since)
        self.since = {c: v for c, v in self.since.items() if c in active}
        missing = [c for c in active if c not in self.since]
        due = visible and bool(self.since) and (self.asked is None or self.clock() - self.asked >= PERIOD)
        if missing or due:
            found = self.reader(sorted(active))
            self.asked = self.clock()
            for code in active:
                if code in found:
                    self.since[code] = found[code]
                else:
                    self.since.pop(code, None)
        return self.since != before

    def start(self):
        """The start to show: the oldest connection (hide.me runs one at a time, so normally there is only one)."""
        return min(self.since.values()) if self.since else None
