"""The hide.me CLI check: the real check, the animated status line, the warning window, and the
guard on Start and Enable."""
import tempfile
from pathlib import Path

import common as t
from common import check

gui = t.load_gui()
from data_hm_vpn import clicheck, i18n  # noqa: E402
from PyQt6.QtCore import QPoint  # noqa: E402
from PyQt6.QtGui import QColor  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
t.reset_fake_state()
TEMPLATE = t.UNITS / "hide.me@.service"

# --- the real check -----------------------------------------------------------------------------
check("installed: the hide.me@.service template is there", clicheck.cli_installed())
TEMPLATE.unlink()
check("not installed: no template", not clicheck.cli_installed())
(t.UNITS / "hide.me@pl.service").touch()
check("a unit of one location is not the template", not clicheck.cli_installed())
(t.UNITS / "hide.me@pl.service").unlink()
other = Path(tempfile.mkdtemp(prefix="hm-sysunits-"))
clicheck.SYSTEM_UNIT_DIRS = (other,)
(other / "hide.me@.service").touch()
check("installed: the template in a system unit folder counts too", clicheck.cli_installed())
clicheck.SYSTEM_UNIT_DIRS = ()
TEMPLATE.touch()
check("installed again", clicheck.cli_installed())

# --- the status line ----------------------------------------------------------------------------
clicheck.CHECK_MS, clicheck.TICK_MS, clicheck.BLINK_MS = 400, 40, 100      # the same animation, only faster
line = clicheck.CliLine()


def dot_pixel(ln):
    img = ln.dot.pixmap().toImage()
    x, y = img.width() // 2, img.height() // 2
    return img.pixelColor(x if ln.filled else x + 4, y).name()      # the middle of a dot, the edge of a ring


check("a new line says 'hide.me CLI: Checking' with an orange dot",
      line.text().startswith("hide.me CLI: Checking") and dot_pixel(line) == clicheck.AMBER.name(), (line.text(), dot_pixel(line)))
line.begin(True)
sizes, shapes = [], []
for _ in range(9):
    t.pump(app, 0.04)
    sizes.append(len(line.plain))
    shapes.append(line.filled)
blinks = [s for i, s in enumerate(shapes) if i == 0 or s != shapes[i - 1]]
check("while checking, the dots grow like a loading bar", sizes[0] < sizes[-1] or line.state != "checking", sizes)
check("the orange marker blinks: dot, ring, dot, ring", blinks[:4] == [True, False, True, False], (blinks, shapes))
ring = clicheck.CliLine()
ring.elapsed = clicheck.BLINK_MS            # the second half of the blink
ring.draw()
img = ring.dot.pixmap().toImage()
check("the ring is hollow, the dot is solid",
      not ring.filled and img.pixelColor(img.width() // 2, img.height() // 2).alpha() == 0 and dot_pixel(ring) == clicheck.AMBER.name(), dot_pixel(ring))
ring.elapsed = 2 * clicheck.BLINK_MS
ring.draw()
check("...and back to the solid dot", ring.filled and dot_pixel(ring) == clicheck.AMBER.name())
ring.elapsed = clicheck.BLINK_MS
ring.set_result(True)
check("the result is always a solid dot", ring.filled and dot_pixel(ring) == ring.green.name())
check("still orange and 'Checking' while it runs", line.state == "checking" and "Checking" in line.text() and dot_pixel(line) == clicheck.AMBER.name())
t.pump(app, 0.5)
check("positive: 'Installed', green dot, green letters, the dots are gone",
      line.text() == "hide.me CLI: Installed" and dot_pixel(line) == line.green.name() and line.green.name() in line.value.text(),
      (line.text(), dot_pixel(line)))
line.begin(False)
t.pump(app, 0.6)
check("negative: 'Not Installed', red dot, red letters",
      line.text() == "hide.me CLI: Not Installed" and dot_pixel(line) == line.red.name() and line.red.name() in line.value.text(),
      (line.text(), dot_pixel(line)))
line.begin(True)
line.set_result(False)
check("an answer shown at once stops the animation", not line.timer.isActive() and line.state == "missing")
line.set_colors(QColor("#00ff00"), QColor("#ff0000"), QColor("#0000ff"))
check("the colours can be changed (light / dark themes)", dot_pixel(line) == "#ff0000" and "#ff0000" in line.value.text())

# --- in the window --------------------------------------------------------------------------------
clicheck.CHECK_MS, clicheck.TICK_MS = 300, 30
w = gui.Window()
check("before the window is shown nothing has run yet", w.cli_line.state == "checking" and not w.cli_line.timer.isActive())
w.resize(500, 700)
w.show()
t.pump(app, 0.1)
check("shown: the check animation starts", w.cli_line.timer.isActive() and "Checking" in w.cli_line.text(), w.cli_line.text())
t.pump(app, 0.5)
check("the real answer follows: Installed", w.cli_line.text() == "hide.me CLI: Installed", w.cli_line.text())
check("the status text is unchanged by the new line", w.status.text().startswith("Not connected"), w.status.text())
lock = w.status.rows[0].layout().itemAt(0).widget()
check("the line is above the connection status", w.cli_line.mapTo(w, QPoint(0, 0)).y() < w.status.mapTo(w, QPoint(0, 0)).y())
check("the dot is exactly above the lock icon", w.cli_line.dot.mapTo(w, QPoint(0, 0)).x() == lock.mapTo(w, QPoint(0, 0)).x()
      and w.cli_line.dot.width() == lock.width(), (w.cli_line.dot.mapTo(w, QPoint(0, 0)), lock.mapTo(w, QPoint(0, 0))))
check("'hide.me CLI:' has the same width as the other status words",
      w.cli_line.name.minimumWidth() == gui.widgets.StatusPanel.prefix_width(w.fontMetrics()))
check("window height still holds every panel", w.minimumHeight() >= w.clipanel.card.height())

# --- the warning window and the guard on Start / Enable ------------------------------------------
TEMPLATE.unlink()
w.select_code("pl")
w.btn_start.click()
t.pump(app, 0.1)
check("Start without the CLI: the warning window opens", w.clipanel.isVisible())
check("...and nothing was started", w.proc is None and not w.busy and w.active == set() and not w.connecting.isVisible())
check("...the line is red: Not Installed", w.cli_line.state == "missing" and w.cli_line.text() == "hide.me CLI: Not Installed", w.cli_line.text())
check("...the log says why", "not installed" in w.logw.toPlainText())
w.clipanel.btn_close.click()
check("Close closes the warning window", not w.clipanel.isVisible())
w.btn_enable.click()
t.pump(app, 0.1)
check("Enable without the CLI: the same warning, nothing enabled", w.clipanel.isVisible() and w.enabled == set() and w.proc is None)
w.clipanel.dismiss()

t.set_active("pl")
w.refresh_state(force=True)
t.click(app, w, w.btn_stop)
check("Stop is never blocked", w.active == set() and not w.clipanel.isVisible(), w.active)

TEMPLATE.touch()      # the user installed it meanwhile
w.select_code("pl")
t.click(app, w, w.btn_start)
check("once it is installed Start works at once", w.active == {"pl"} and not w.clipanel.isVisible(), w.active)
check("...and the line turns green again", w.cli_line.text() == "hide.me CLI: Installed", w.cli_line.text())
t.click(app, w, w.btn_stop)

# --- what the warning window says ------------------------------------------------------------------
panel = w.clipanel
banner = panel.findChild(clicheck.CliBanner)
check("banner: amber warning sign, 'hide.me CLI' and 'Not found'", banner.words() == ("hide.me CLI", "Not found") and banner.accessibleName() == "hide.me CLI")
check("explains that the CLI is needed", "not installed" in panel.message.text() and "needs it" in panel.message.text())
check("gives the steps", all(f"{n}." in panel.steps.text() for n in "123"), panel.steps.text())
check("shows the install command, selectable", panel.command.text() == clicheck.CLI_INSTALL_COMMAND and panel.command.textInteractionFlags())
readme = (t.REPO / "README.md").read_text(encoding="utf-8")
check("the command and the page are the ones in the README", clicheck.CLI_INSTALL_COMMAND in readme and clicheck.CLI_PAGE_URL in readme)
panel.btn_copy.click()
check("Copy puts the command on the clipboard", QApplication.clipboard().text() == clicheck.CLI_INSTALL_COMMAND and panel.btn_copy.text() == "Copied!")
panel.retranslate()
check("...and the button is itself again after reopening", panel.btn_copy.text() == "Copy command")
opened = []
extra = clicheck.CliMissingOverlay(w, opened.append)
extra.btn_page.click()
check("the page button opens the hide.me Linux download page", opened == [clicheck.CLI_PAGE_URL], opened)
check("buttons: page, copy, close (Tab order)", panel.stops == [panel.btn_page, panel.btn_copy, panel.btn_close])

# --- other languages -------------------------------------------------------------------------------
locale = t._USER_DIR / "locale"
locale.mkdir(exist_ok=True)
(locale / "de.txt").write_text("_name = Deutsch\ncli.checking = Prüfe\ncli.installed = Installiert\ncli.missing = Nicht installiert\n"
                               "cli.message = Der hide.me-CLI-Client fehlt.\ncli.banner_big = Nicht gefunden\ncli.copy = Befehl kopieren\n", encoding="utf-8")
i18n.reset()
w.apply_language("de")
check("the line follows the language", w.cli_line.text() == "hide.me CLI: Installiert", w.cli_line.text())
TEMPLATE.unlink()
w.select_code("pl")
w.btn_start.click()
t.pump(app, 0.1)
check("Not Installed in German", w.cli_line.text() == "hide.me CLI: Nicht installiert", w.cli_line.text())
check("the warning window follows the language too", panel.message.text() == "Der hide.me-CLI-Client fehlt." and panel.btn_copy.text() == "Befehl kopieren"
      and panel.findChild(clicheck.CliBanner).words()[1] == "Nicht gefunden")
panel.dismiss()
w.apply_language("en")
check("back to English", w.cli_line.text() == "hide.me CLI: Not Installed" and panel.btn_copy.text() == "Copy command")

# --- themes ----------------------------------------------------------------------------------------
TEMPLATE.touch()
w.cli_line.set_result(True)
w.update_theme_button()
dark_green = w.cli_line.green.name()
check("the line takes the colours of the window theme", dark_green in (w.lock_colors()[0].name(),), (dark_green, w.lock_colors()[0].name()))

t.finish()
