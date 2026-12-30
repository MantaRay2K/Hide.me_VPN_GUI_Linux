"""The option "Check for updates at start": off by default, saved, and a quiet check that opens the update panel only when there is news."""
import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import updatecheck  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
t.set_active()


def window(answer):
    """A window whose update check never touches the network: it answers (tag, error) at once."""
    w = gui.Window()
    w.asked = 0

    def fake_start():
        w.asked += 1
        w.updates.checker.done.emit(*answer)

    w.updates.checker.start = fake_start
    w.show()
    return w


def lines(w):
    return w.logw.toPlainText()


NEWER, SAME, OLDER = "v99.0", "v" + gui.__version__, "v0.1"

# --- the option ---------------------------------------------------------------------------------
w = window((NEWER, ""))
check("the option is in the Settings panel, is off by default, and has a text and a tooltip",
      not w.settings_panel.updates_switch.isChecked() and w.settings_panel.updates_label.text() == "Check for updates at start"
      and w.settings_panel.updates_switch.toolTip())
check("nothing is saved until the option is changed", w.appearance.settings.value("check_updates") is None)
check("option off: nothing is asked at start", (w.check_updates_at_start(), w.asked)[1] == 0 and not w.updates.isVisible())
w.settings_panel.updates_switch.setChecked(True)
check("turning it on saves it", updatecheck.wanted(w.appearance.settings) is True)
w2 = window((NEWER, ""))
check("a new window starts with it on", w2.settings_panel.updates_switch.isChecked())
w2.settings_panel.updates_switch.setChecked(False)
check("turning it off saves that too", updatecheck.wanted(w2.appearance.settings) is False)
w2.settings_panel.updates_switch.setChecked(True)

# --- a newer release: the same panel as the version number opens by itself ----------------------------
w = window((NEWER, ""))
w.check_updates_at_start()
check("newer release: asked once", w.asked == 1)
check("newer release: the update panel opens by itself", w.updates.isVisible())
check("newer release: the panel says so", w.updates.pill.kind == "update" and "99.0" in w.updates.pill.text, w.updates.pill.text)
check("newer release: the log says so",
      f"Update check at start: v99.0 is available (you have v{gui.__version__})" in lines(w), lines(w))
w.updates.dismiss()

# --- nothing to report: silent, only the log -----------------------------------------------------------
for name, answer, text in (("up to date", (SAME, ""), "Update check at start: up to date"),
                           ("newer than the latest release", (OLDER, ""), "is newer than the latest release"),
                           ("no network", ("", "boom"), "Update check at start failed: boom")):
    w = window(answer)
    w.check_updates_at_start()
    check(f"{name}: the panel stays closed", not w.updates.isVisible())
    check(f"{name}: the log says so", text in lines(w), lines(w))
    check(f"{name}: the window keeps working", not w.busy and w.settings_panel.btn_update.isEnabled())

# --- another panel is open: do not push the update panel over it -----------------------------------------
w = window((NEWER, ""))
w.about.open()
w.check_updates_at_start()
check("another panel open: the update panel does not open over it", w.about.isVisible() and not w.updates.isVisible())
check("another panel open: the log says where to read about it", "version number" in lines(w), lines(w))
w.about.dismiss()

# --- the person opens the panel while the quiet check is still running ---------------------------------------
w = window((NEWER, ""))
w.updates.checker.start = lambda: setattr(w, "asked", w.asked + 1)   # no answer yet
w.check_updates_at_start()
w.updates.open()
check("opened during the check: still only one question to GitHub", w.asked == 1)
w.updates.checker.done.emit(NEWER, "")
check("opened during the check: the answer shows in the panel they opened", w.updates.isVisible())
w.updates.dismiss()
w.updates.checker.start = lambda: w.updates.checker.done.emit(SAME, "")
w.updates.open()
check("a manual check afterwards works as before (and is logged without 'at start')",
      "Update check: up to date" in lines(w) and w.updates.isVisible(), lines(w))
w.updates.dismiss()

# --- a manual check never opens anything by itself, and the quiet flag does not stick -------------------------
w = window((SAME, ""))
w.check_updates_at_start()
w.updates.checker.start = lambda: w.updates.checker.done.emit(NEWER, "")
w.updates.checking = False
w.updates.show_result(NEWER, "")
check("a late answer that nobody asked for does not open the panel", not w.updates.isVisible())

# --- the setting is not touched by the language ----------------------------------------------------------------
w.apply_language("en")
check("the text survives a language redraw", w.settings_panel.updates_label.text() == "Check for updates at start")

t.finish()
