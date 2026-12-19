"""Failure paths: failed start, missing hide.me client, cancelled password prompt, busy state."""
import common as t
from common import check

gui = t.load_gui()
from PyQt6.QtWidgets import QApplication

app = QApplication([])
t.reset_fake_state()
w = gui.Window()


def pick(code):
    w.select_code(code)


def log():
    return w.logw.toPlainText()


# 1. the service fails to start
t.flag("fail_start"); pick("pl"); t.click(app, w, w.btn_start)
check("failed start is reported with its exit code", "✗ Failed (exit code 1)" in log(), log())
check("the service's error text is shown", "Job for hide.me@pl.service failed" in log())
check("the journal tail is shown to help debugging", "fake journal line" in log())
check("nothing is marked connected", w.active == set())
check("window is usable again afterwards", (not w.busy) and w.btn_start.isEnabled())
t.flag("fail_start", False); w.logw.clear()

# 2. hide.me client not installed
t.flag("fail_notfound"); pick("pl"); t.click(app, w, w.btn_start)
check("missing unit gives an install hint", "Is the hide.me CLI program installed?" in log(), log())
check("... without dumping the journal", "fake journal line" not in log())
t.flag("fail_notfound", False); w.logw.clear()

# 3. password dialog dismissed
t.flag("cancel_pkexec"); pick("pl"); t.click(app, w, w.btn_start)
check("cancelled authentication is explained", "Authentication was cancelled or failed" in log(), log())
check("... and nothing changed", w.active == set() and "✓ Done" not in log())
t.flag("cancel_pkexec", False); w.logw.clear()

# 4. busy state while a command runs
t.flag("slow"); pick("pl"); w.btn_start.click()
check("buttons are disabled while working", w.busy and not w.btn_start.isEnabled() and not w.btn_stop.isEnabled())
check("status says it is working", "Working" in w.status.text(), w.status.text())
before = log().count("$ ")
w.do_stop()
check("a second command is ignored while busy", log().count("$ ") == before)
check("it finishes", t.wait_idle(app, w) and w.active == {"pl"})
check("buttons are enabled again", w.btn_start.isEnabled() and w.btn_stop.isEnabled())

# 5. Stop with a dismissed password dialog leaves the connection alone
t.flag("cancel_pkexec"); w.btn_stop.click(); t.wait_idle(app, w)
check("cancelled Stop keeps the connection", w.active == {"pl"} and w.btn_stop.isEnabled(), w.active)
t.flag("cancel_pkexec", False)
t.finish()
