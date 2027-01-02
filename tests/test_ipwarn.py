"""The provider (ISP) tooltip and the "not through hide.me" warning of the IP address block (2.4): the VPN is shown as connected,
but hide.me's address API says "connected: false". The address service and the API are files, never the network."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import config, ipinfo  # noqa: E402
from PyQt6.QtGui import QPalette  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
V4, V6 = t.ROOT / "w_v4.txt", t.ROOT / "w_v6.txt"
V4.write_text("149.102.244.1\n")
V6.write_text("2a02:6ea0:ce17:0:55e::1")
PLACE = t.ROOT / "w_place.json"
seen = []                                   # every line the program writes to its log file
_original = gui.logfile.event
gui.logfile.event = lambda *args, **kw: (seen.append(str(args[1])), _original(*args, **kw))[1]


def answer(connected, isp="Example Telecom Ltd"):
    flag = {True: "true", False: "false", None: None}[connected]
    extra = '' if flag is None else ',"connected":%s' % flag
    PLACE.write_text('{"locality":"Warsaw, Poland","country_code":"PL","lat":52.2,"long":21.0,"ip":"149.102.244.1","isp":"%s"%s}' % (isp, extra))


config.IP_V4_URL, config.IP_V6_URL, config.IP_PLACE_URL = V4.as_uri(), V6.as_uri(), PLACE.as_uri()

# --- the answer -----------------------------------------------------------------------------------------------------
answer(True)
check("connected: true is read as True", ipinfo.parse_place(PLACE.read_text())["connected"] is True)
answer(False)
check("connected: false is read as False", ipinfo.parse_place(PLACE.read_text())["connected"] is False)
answer(None)
check("no connected in the answer is None, not False (no warning from a missing value)", ipinfo.parse_place(PLACE.read_text())["connected"] is None)
check("a text where a yes / no should be is None too", ipinfo.parse_place('{"locality":"X","connected":"false"}')["connected"] is None)
check("the provider is read and cleaned", ipinfo.parse_place('{"locality":"X","isp":" Foo\\u0007 Bar "}')["isp"] == "Foo Bar")

w = gui.Window()
w.show()
t.pump(app, 0.05)
p = w.ip_panel
w.timer.stop()                              # the window would tell the panel "nothing is connected" in the middle of the test
p.retry_timer.setInterval(1000)             # (4 s in the program)


def line():
    return p.values["place"].text()


def amber():
    return p.values["place"].palette().color(QPalette.ColorRole.Text).name() == ipinfo.WARN_COLOR.name()


def look(connected_set, wait=0.3):
    p.changed(connected_set)
    p.timer.stop()
    p.lookup()
    t.pump(app, wait)


# --- the provider tooltip --------------------------------------------------------------------------------------------
answer(True)
look(set())
check("not connected, an answer that says true: no warning, plain place", not p.warn and line() == "Warsaw, Poland" and not amber(), line())
tip = p.values["place"].toolTip()
check("the tooltip names the provider and still says how to copy", "Provider (ISP): Example Telecom Ltd" in tip and "Click to copy" in tip, tip)
check("the name and the flag show the same tooltip", p.names["place"].toolTip() == tip and p.flag.toolTip() == tip)
check("the addresses have no provider in their tooltip", "Provider" not in p.values["v4"].toolTip())
answer(True, isp="")
look(set())
check("no provider in the answer: only the copy tip", p.values["place"].toolTip() == "Click to copy", p.values["place"].toolTip())
answer(True)
look(set())
p.btn_eye.click()
check("hidden (the eye): no provider, no copy tip", p.values["place"].toolTip() == "" and "Provider" not in p.names["place"].toolTip())
p.btn_eye.click()

# --- the provider on the line ---------------------------------------------------------------------------------------------
check("the provider shows in grey after the place, not only as a tooltip", p.isp_label.isVisible() and "Example Telecom Ltd" in p.isp_label.text()
      and p.isp_label.text().startswith("\u00b7"), p.isp_label.text())
check("it is on the same line as the place", abs(p.isp_label.geometry().center().y() - p.values["place"].geometry().center().y()) < 4
      and p.isp_label.geometry().left() >= p.values["place"].geometry().right() - 1)
p.isp_label.setFixedWidth(60)
t.pump(app, 0.05)
check("with little room it is cut with ... (the whole name stays in the tooltip)", p.isp_label.text().endswith("\u2026") and "Example Telecom Ltd" in p.isp_label.toolTip(), p.isp_label.text())
p.isp_label.setMinimumWidth(0)
p.isp_label.setMaximumWidth(16777215)
answer(True, isp="Example Telecom Ltd")
look(set())
short = p.minimumSizeHint().width()          # (the coordinates line of 2.5 sets the minimum now: judge the provider against it)
answer(True, isp="A very long provider name " * 3)
look(set())
check("a very long provider does not make the block wider", p.minimumSizeHint().width() == short < 340, (p.minimumSizeHint().width(), short))
answer(True)
look(set())
p.btn_eye.click()
check("hidden (the eye): the provider is not on the line", p.isp_label.text() == "")
p.btn_eye.click()
answer(True, isp="")
look(set())


def gaps():
    """How far right of the name column the flag and the place start: small, whatever the provider is (the name label must not
    take the spare room of the line: its text is at its left, so the flag would look far away from it)."""
    return (p.flag.geometry().left() - p.names["place"].minimumWidth(), p.values["place"].geometry().left() - p.flag.geometry().right())


check("no provider in the answer: nothing on the line", p.isp_label.text() == "")
check("and the flag and the place stay next to the name (the line is not spread out)", max(gaps()) <= 12 and p.flag.isVisible(), gaps())
answer(True)
look(set())
check("with a provider the same", max(gaps()) <= 12, gaps())
p.btn_eye.click()
check("hidden: the name, the stars and the line stay together too", max(gaps()) <= 12 and p.isp_label.text() == "", gaps())
p.btn_eye.click()

# --- the warning ---------------------------------------------------------------------------------------------------------
answer(False)
look(set())
check("not connected and the API says false: nothing to warn about", not p.warn and not p.retry_timer.isActive() and line() == "Warsaw, Poland")
answer(True)
look({"pl"})
check("connected and the API says true: no warning", not p.warn and line() == "Warsaw, Poland" and not amber())
answer(None)
look({"pl"})
check("connected and the API does not say: no warning", not p.warn and not p.retry_timer.isActive())

answer(False)
look({"pl"})
check("connected and the API says false: the first time it only asks again (no warning yet)", not p.warn and p.retry_timer.isActive() and line() == "Warsaw, Poland")
t.pump(app, 1.3)
check("the second answer says the same: the warning shows, in amber, in the line", p.warn and line() == "Warsaw, Poland  (not through Hide.me)" and amber(), line())
tip = p.values["place"].toolTip()
check("its tooltip explains it, then the provider, then the copy hint", tip.startswith("Hide.me's address check does not see") and "Stop and Start" in tip
      and tip.index("Provider") > tip.index("Stop and Start") and tip.endswith("Click to copy"), tip)
check("the warning is in the log, without the place, the provider or an address",
      any("does not see the connection as Hide.me" in s for s in seen)
      and not any("Warsaw" in s or "Example Telecom" in s or "149.102" in s for s in seen))
check("the warning label fits (nothing cut off) in the compact window", p.values["place"].sizeHint().width() <= p.values["place"].width(),
      (p.values["place"].sizeHint().width(), p.values["place"].width()))
check("the warning keeps its room; the provider gives way", p.isp_label.geometry().left() >= p.values["place"].geometry().right() - 1)
QApplication.clipboard().setText("before")
p.values["place"].clicked.emit()
check("a click copies the place only, without the warning words", QApplication.clipboard().text() == "Warsaw, Poland", QApplication.clipboard().text())
p.btn_eye.click()
check("hidden: the stars, the warning words and the explanation stay (no secret), the provider goes",
      "(not through Hide.me)" in line() and "******" in line() and "does not see" in p.values["place"].toolTip() and "Provider" not in p.values["place"].toolTip(), line())
p.btn_eye.click()
n = len([s for s in seen if "does not see the connection" in s])
p.refresh_now()
t.pump(app, 0.4)
check("the same warning again does not fill the log", p.warn and len([s for s in seen if "does not see the connection" in s]) == n)

# the answer gets better, and the refresh button asks at once
answer(True)
p.refresh_now()
t.pump(app, 0.5)
check("the next answer says true: the warning goes", not p.warn and line() == "Warsaw, Poland" and not amber() and "does not see" not in p.values["place"].toolTip())
answer(False)
p.refresh_now()
t.pump(app, 0.5)
check("the refresh button does not wait: a false answer warns at once", p.warn and not p.retry_timer.isActive())
p.changed(set())
check("a change of the connection takes the warning away and stops a second look", not p.warn and not p.retry_timer.isActive() and not p.retried)
p.timer.stop()

# a connection that is not routed yet and then is
answer(False)
look({"pl"})
answer(True)
t.pump(app, 1.3)
check("a first false answer and then a true one: never a warning", not p.warn and line() == "Warsaw, Poland" and not amber())

# the Settings switch stops everything
answer(False)
look({"pl"})
p.set_option(False)
check("the IP block off: the second look and the warning are gone", not p.retry_timer.isActive() and not p.warn)
p.set_option(True)
p.timer.stop()
w.close()
t.finish()
