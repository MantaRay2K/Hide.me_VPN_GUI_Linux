"""The connection timer: the start time comes from systemd, so closing and reopening the window never restarts it."""
import time

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import conntimer, countries  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
UNIT_RS, UNIT_PL = "hide.me@rs.service", "hide.me@pl.service"


def shown(window):
    """The clock's text without the words in front of the time (None = no clock)."""
    c = window.status.clock
    return None if c is None else c.text().removeprefix("Connection time: ")


def since_file(unit, seconds_ago):
    (t.ROOT / f"since_{unit}").write_text(str(int(time.time() - seconds_ago)))


# --- the text ----------------------------------------------------------------------------------------------
fe = conntimer.format_elapsed
check("the time is hours:minutes:seconds", (fe(0), fe(5), fe(65), fe(3725)) == ("00:00:00", "00:00:05", "00:01:05", "01:02:05"))
check("after a day the days come first", fe(86400 + 3661) == "1d 01:01:01" and fe(10 * 86400) == "10d 00:00:00")
check("a start in the future (clock jump) shows zero, not a negative time", fe(-30) == "00:00:00")

# --- asking systemd (a fake systemctl) -----------------------------------------------------------------------
since_file(UNIT_RS, 3725)
got = conntimer.read_since(["rs"])
check("the start time of a connected location is read", abs(time.time() - got.get("rs", 0) - 3725) < 3, got)
since_file(UNIT_PL, 100)
got = conntimer.read_since(["rs", "pl"])
check("two locations are read with one question", set(got) == {"rs", "pl"} and got["rs"] < got["pl"], got)
check("no location, no question", conntimer.read_since([]) == {})
t.flag("activating")
check("a service that is still connecting has no start yet", conntimer.read_since(["rs"]) == {})
t.flag("activating", False)
t.flag("no_timestamp_opt")
(t.ROOT / f"mono_{UNIT_RS}").write_text(str(400_000_000))      # went active 400 s after boot, boot clock is at 500 s
check("an old systemd without --timestamp=unix: the monotonic clock is used",
      conntimer.read_since(["rs"], now=1000.0, mono=500.0) == {"rs": 900.0}, conntimer.read_since(["rs"], now=1000.0, mono=500.0))
t.flag("no_timestamp_opt", False)
(t.ROOT / f"mono_{UNIT_RS}").unlink()

# --- when systemd is asked ----------------------------------------------------------------------------------
class Reader:
    def __init__(self):
        self.calls, self.answer = [], {}

    def __call__(self, codes):
        self.calls.append(list(codes))
        return {c: self.answer[c] for c in codes if c in self.answer}


now = [0.0]
reader = Reader()
tr = conntimer.Tracker(reader=reader, clock=lambda: now[0])
check("nothing connected: nothing asked", tr.update(set()) is False and reader.calls == [] and tr.start() is None)
reader.answer = {"rs": 1000.0}
check("a new connection is asked once and its start is kept", tr.update({"rs"}) is True and tr.start() == 1000.0 and len(reader.calls) == 1)
check("the same state again asks nothing", tr.update({"rs"}) is False and len(reader.calls) == 1)
now[0] = conntimer.PERIOD + 1
check("after a while it looks again (to notice a reconnect), but no change means no news",
      tr.update({"rs"}) is False and len(reader.calls) == 2)
now[0] += conntimer.PERIOD + 1
reader.answer = {"rs": 5000.0}
check("a reconnect gives a new start", tr.update({"rs"}) is True and tr.start() == 5000.0)
now[0] += conntimer.PERIOD + 1
n = len(reader.calls)
check("window hidden: it does not look again", tr.update({"rs"}, visible=False) is False and len(reader.calls) == n)
tr.ask_again()
check("shown again: it looks right away", tr.update({"rs"}) is False and len(reader.calls) == n + 1)
check("disconnected: the start is dropped", tr.update(set()) is True and tr.start() is None)
reader.answer = {}
check("still connecting (no start yet): it keeps asking until there is one",
      tr.update({"pl"}) is False and tr.update({"pl"}) is False and len(reader.calls) == n + 3 and tr.start() is None)
reader.answer = {"pl": 7000.0}
check("... and shows the time once the service is active", tr.update({"pl"}) is True and tr.start() == 7000.0)

# a computer that has only just started (clock below PERIOD) must still look again when asked to
now2 = [3.0]
reader2 = Reader()
reader2.answer = {"rs": 1000.0}
tr2 = conntimer.Tracker(reader=reader2, clock=lambda: now2[0])
tr2.update({"rs"})
tr2.ask_again()
tr2.update({"rs"})
check("shortly after boot, asking again still looks right away", len(reader2.calls) == 2, reader2.calls)

# --- the window ---------------------------------------------------------------------------------------------
t.reset_fake_state()
t.set_active("rs")
since_file(UNIT_RS, 3725)
w = gui.Window()
w.show()
t.pump(app, 0.1)
clock = w.status.clock
check("connected: the running time is next to the connection line, with its words in front",
      clock is not None and clock.isVisible() and clock.text().startswith("Connection time: 01:02:"), clock.text() if clock else None)
check("the tooltip says what the time is", bool(clock.toolTip()))
check("the status text itself has no time in it (it is no status)", "01:" not in w.status.text())
check("the clock ticks while the window is visible", w.status.tick.isActive())
first = clock.text()
w.status.since -= 2
w.status._tick()
check("the text moves on with the time", w.status.clock.text() != first)

w.hide()
check("window hidden: the clock stops (no work for nothing)", not w.status.tick.isActive())
w.show()
t.pump(app, 0.1)
check("window shown again: it runs again", w.status.tick.isActive())

# "close the window and open it again later": the start is the same, so the time just went on
w2 = gui.Window()
w2.show()
t.pump(app, 0.1)
# (the first window's start was moved 2 s on by hand above)
check("a window opened later shows the same connection time (not restarted)",
      abs(w2.status.since - (w.status.since + 2)) < 1, (w2.status.since, w.status.since))

# hide.me connects again by itself: a new start
since_file(UNIT_RS, 5)
w2.conn.ask_again()
w2.refresh_state()
check("a reconnect starts the clock again", w2.status.clock is not None and shown(w2) < "00:00:30", shown(w2))

# disconnect
t.reset_fake_state()
w2.refresh_state()
check("not connected: no clock", w2.status.clock is None and w2.status.since is None)
check("not connected: the clock does not tick", not w2.status.tick.isActive())

# connecting: the service is not active yet, then it is
t.flag("activating")
t.set_active("rs")
w2.refresh_state()
check("still connecting: no clock yet", w2.status.clock is None)
t.flag("activating", False)
since_file(UNIT_RS, 30)
w2.refresh_state()
check("connected: the clock appears", shown(w2) is not None and shown(w2).startswith("00:00:3"), shown(w2))


# every place, even the longest city names: the line fits, nothing is squeezed (a long name leaves no room for the words)
from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QColor  # noqa: E402

w2.status.set_since(time.time() - 3725)
codes = [w2.listw.item(i).data(Qt.ItemDataRole.UserRole) for i in range(w2.listw.count())]
codes = [c for c in codes if c]
squeezed, short, long_ = [], [], []
for c in codes:
    w2.status.set_state({c}, set(), QColor("#0a0"), QColor("#a00"))
    t.pump(app, 0.02)
    lay = w2.status.rows[0].layout()
    kids = [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget()]
    if any(k.width() < k.sizeHint().width() for k in kids):
        squeezed.append(c)
    (long_ if w2.status.clock.text().startswith("Connection time:") else short).append(c)
check(f"all {len(codes)} places: the connection line is never squeezed or cut", not squeezed, squeezed)
check("most places show the words (a name that is too long for the line shows just the time; with the shorter US names it depends on the font whether any does)",
      len(long_) > 80 and len(short) < 10, (len(long_), short))
# a longer and longer made-up name (so that it does not depend on the font): first the words go and the line shows just the time, and
# at that moment nothing is squeezed
real_name = countries.CITY_NAMES["paris"]
first = None
for extra in range(0, 120, 2):
    countries.CITY_NAMES["paris"] = "Paris " + "x" * extra
    w2.status.set_state({"paris"}, set(), QColor("#0a0"), QColor("#a00"))
    t.pump(app, 0.03)
    if not w2.status.clock.text().startswith("Connection time:"):
        lay = w2.status.rows[0].layout()
        kids = [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget()]
        first = (extra, w2.status.clock.text(), [k for k in kids if k.width() < k.sizeHint().width()])
        break
check("a name that grows: the words go first (just the time is left) and nothing is squeezed at that moment",
      first is not None and first[1].strip()[-5:].count(":") == 1 and first[2] == [], first)
countries.CITY_NAMES["paris"] = real_name

t.finish()
