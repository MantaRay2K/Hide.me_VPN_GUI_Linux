"""The pop-up panels over the window: About, Update, Favorites-full and Connecting."""

from PyQt6.QtCore import QEvent, QRectF, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from data_hm_vpn.config import CREDIT, LICENSE_NAME, LICENSE_URL, RELEASES_URL, REPO_URL, __version__
from data_hm_vpn.countries import name_of
from data_hm_vpn.marks import MARKS_MAX
from data_hm_vpn.polkit import polkit_state
from data_hm_vpn.theme import info_icon
from data_hm_vpn.updatecheck import ReleaseCheck, version_tuple
from data_hm_vpn.widgets import Banner, ChipButton, ProgressBanner, StatusPill, WarningBanner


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
