"""The hide.me CLI check. The program only controls the official hide.me client, so it looks whether that
is installed: a status line (a dot, "hide.me CLI:" and the answer, shown after a short "Checking ..."
animation) above the connection status, and a warning panel when Start or Enable is pressed without it."""
import html
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QFontDatabase, QPalette
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QWidget

from data_hm_vpn import config
from data_hm_vpn.i18n import t
from data_hm_vpn.overlays import Overlay
from data_hm_vpn.theme import dot_pixmap
from data_hm_vpn.widgets import StatusPanel, WarningBanner

CHECK_MS = 2000      # how long "Checking ..." is shown: the real check is instant, this lets the user see it
TICK_MS = 80         # a new dot every tick
BLINK_MS = 500       # the orange marker changes between a dot and a ring every BLINK_MS: dot, ring, dot, ring in 2 s
MAX_DOTS = 24        # the dots grow like a loading bar to this many
UNIT_NAME = "hide.me@.service"      # what the hide.me installer sets up, and what this program starts
SYSTEM_UNIT_DIRS = (Path("/usr/lib/systemd/system"), Path("/lib/systemd/system"))   # besides config.UNIT_DIR
# Same command as in the README (a test keeps them equal):
CLI_INSTALL_COMMAND = "curl -L https://hide.me/download/linux-amd64 | tar -xz && sudo ./install.sh"
CLI_PAGE_URL = "https://hide.me/en/software/linux"
AMBER = QColor("#e08a00")


def cli_installed():
    """Is the hide.me CLI client installed? Its installer sets up the systemd service hide.me@.service."""
    return any((folder / UNIT_NAME).exists() for folder in (config.UNIT_DIR, *SYSTEM_UNIT_DIRS))


class CliLine(QWidget):
    """`● hide.me CLI: Checking ......` (the orange marker blinks between a dot and a ring), then
    `● hide.me CLI: Installed` (green) or `Not Installed` (red). The dot sits in the column of the lock icon below it."""

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(StatusPanel.SPACING)
        self.dot = QLabel()
        self.dot.setFixedSize(StatusPanel.ICON, StatusPanel.ICON)
        self.name = QLabel()
        self.value = QLabel()
        lay.addWidget(self.dot)
        lay.addWidget(self.name)
        lay.addWidget(self.value)
        lay.addStretch(1)
        self.green, self.red, self.amber = QColor("#2e9e4f"), QColor("#d03a3a"), AMBER
        self.state = "checking"     # checking | installed | missing
        self.result = None          # the answer of the real check, shown when the animation ends
        self.dots = 0
        self.elapsed = 0
        self.filled = True          # a solid dot (False: a ring, the other half of the blink)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.draw()

    def begin(self, installed):
        """Show "Checking ..." for CHECK_MS, then the answer."""
        self.result = bool(installed)
        self.state, self.dots, self.elapsed = "checking", 0, 0
        self.timer.start(TICK_MS)
        self.draw()

    def set_result(self, installed):
        """Show the answer at once (the program just looked again)."""
        self.timer.stop()
        self.result = bool(installed)
        self.state = "installed" if installed else "missing"
        self.draw()

    def _tick(self):
        self.elapsed += TICK_MS
        if self.elapsed >= CHECK_MS:
            self.set_result(self.result)
            return
        self.dots = min(MAX_DOTS, 1 + self.elapsed * MAX_DOTS // CHECK_MS)
        self.draw()

    def set_colors(self, green, red, amber=AMBER):
        self.green, self.red, self.amber = green, red, amber
        self.draw()

    def retranslate(self):
        self.draw()

    def dot_color(self):
        return {"checking": self.amber, "installed": self.green, "missing": self.red}[self.state]

    def text(self):
        """What the line says, as plain text."""
        return f"{self.name.text()} {self.plain}"

    def draw(self):
        self.filled = self.state != "checking" or (self.elapsed // BLINK_MS) % 2 == 0
        self.dot.setPixmap(dot_pixmap(self.filled, self.dot_color()))
        self.name.setText(t("cli.label"))
        self.name.setMinimumWidth(StatusPanel.prefix_width(self.fontMetrics()))
        if self.state == "checking":
            self.plain = t("cli.checking") + " " + "." * self.dots
            self.value.setText(html.escape(self.plain))
        else:
            self.plain = t("cli.installed" if self.state == "installed" else "cli.missing")
            self.value.setText(f'<span style="color:{self.dot_color().name()}">{html.escape(self.plain)}</span>')
        self.setAccessibleName(self.text())


class CliBanner(WarningBanner):
    """The amber warning sign with "hide.me CLI" and "Not found"."""

    def words(self):
        return t("cli.banner_title"), t("cli.banner_big")


class CliMissingOverlay(Overlay):
    """Shown when Start or Enable is pressed and the hide.me CLI program is not installed: what to do about it."""

    NAME = "hide.me CLI missing window"   # for the log file

    def __init__(self, parent, on_open):
        super().__init__(parent)
        body = self.banner_layout(CliBanner())
        self.message = QLabel()
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.steps = QLabel()
        self.command = QLabel(CLI_INSTALL_COMMAND)     # the same in every language
        self.command.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.command.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.command.setFrameStyle(QFrame.Shape.StyledPanel | QFrame.Shadow.Sunken)
        self.command.setMargin(6)
        self.command.setAutoFillBackground(True)
        self.command.setBackgroundRole(QPalette.ColorRole.Base)
        for lab in (self.message, self.steps, self.command):
            lab.setWordWrap(True)
            body.addWidget(lab)
        body.addSpacing(4)
        self.btn_page, self.btn_copy = self.add_buttons(
            body, ("", lambda: on_open(CLI_PAGE_URL)), ("", self.copy_command))
        self.retranslate()

    def copy_command(self):
        QApplication.clipboard().setText(CLI_INSTALL_COMMAND)
        self.btn_copy.setText(t("cli.copied"))

    def retranslate(self):
        super().retranslate()
        self.message.setText(t("cli.message"))
        self.steps.setText(t("cli.steps"))
        self.btn_page.setText(t("cli.open_page"))
        self.btn_copy.setText(t("cli.copy"))
