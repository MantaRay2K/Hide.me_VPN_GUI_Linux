"""Auto update (2.5, Settings > General): the installed copy gets a newer release by itself, without a window.

What it does, in this order:
  - it works only for the installed copy (`~/.local/bin/hideme-vpn-gui.AppImage`, see appinstall.py): a downloaded file or the script
    never updates by itself; the switch is greyed out there. It is off by default and it turns "Check for updates at start" on;
  - at the start of the program (and when the switch is turned on) and then every 24 hours while the program runs, it asks GitHub for
    the newest release (the same quiet question as the check at start);
  - with a newer release it runs the same engine as the Update button (updater.run_update: download, checksum, `--version` of the
    new file, one `os.replace`) in a second thread and shows nothing but a line in the log and, when the tray icon is in use, a tray
    message. The new version runs from the next start; the running window is not touched (the old file stays open for it);
  - a failed update changes nothing: the release is remembered (`auto_update_failed` in settings.ini) and is not tried again by itself
    until a newer release comes out; the Update button of the version window still tries it. At start the normal quiet check then
    opens the version window instead, so that the person is told about the release.
No Qt widgets here (QObject, QTimer and signals only).
"""
import threading

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from data_hm_vpn import appinstall, logfile, updatecheck, updater
from data_hm_vpn.config import __version__

KEY = "auto_update"                  # settings.ini: the switch (default off)
FAILED_KEY = "auto_update_failed"    # settings.ini: the release (e.g. "2.6") that failed, not tried again by itself
EVERY_MS = 24 * 60 * 60 * 1000       # how often a running program asks again
JOIN_SECONDS = 2                     # how long closing the program waits for a running update to clean up


def available():
    """Only the installed copy updates itself."""
    return appinstall.running_installed_copy()


def wanted(settings):
    return settings.value(KEY, False, type=bool)


def set_wanted(settings, on):
    """Saves the switch. Turning it on also turns "Check for updates at start" on (it builds on that check)."""
    settings.setValue(KEY, bool(on))
    if on:
        updatecheck.set_wanted(settings, True)


def active(settings):
    """The switch is on and this program is the installed copy."""
    return wanted(settings) and bool(available())


def failed_version(settings):
    return str(settings.value(FAILED_KEY, "") or "")


class AutoUpdate(QObject):
    report = pyqtSignal(str)                  # one English line for the log window
    updated = pyqtSignal(str, str, str)       # the new version ("2.6"), "installed", and the new file
    ask_the_usual_way = pyqtSignal()          # at start, a release that failed before: the normal check tells the person instead
    finished = pyqtSignal(str, str, str, str)  # (internal, from the thread) "ok", "cancelled" or "failed"; error; file; kind

    def __init__(self, settings, busy, parent=None):
        """`busy()` says whether the update window works (two updates must never write the same file)."""
        super().__init__(parent)
        self.settings, self.busy = settings, busy
        self.working = False                  # asking GitHub or updating
        self.loud = self.fallback = False
        self.tag = ""
        self.thread = None
        self.cancel_flag = updater.Cancel()
        self.checker = updatecheck.ReleaseCheck()
        self.checker.done.connect(self.on_checked)
        self.finished.connect(self.on_finished)
        self.timer = QTimer(self)
        self.timer.setInterval(EVERY_MS)
        self.timer.timeout.connect(self.run)

    def start(self, fallback=False):
        """Look now, then every 24 hours. `fallback`: at the start of the program (see ask_the_usual_way)."""
        self.timer.start()
        self.run(True, fallback)

    def switched(self, on):
        """The switch in Settings: on looks at once, off cancels what runs."""
        if on and active(self.settings):
            self.start()
        else:
            self.timer.stop()
            self.cancel_flag.set()

    def run(self, loud=False, fallback=False):
        """One round. `loud`: also say that there is nothing new (the timer's rounds stay quiet unless something happens)."""
        if self.working or not active(self.settings):
            return
        if self.busy():
            if loud:
                self.report.emit("Auto update: the update window is working, looking again in 24 hours")
            return
        self.working, self.loud, self.fallback = True, loud, fallback
        self.checker.start()

    def end(self, line=""):
        self.working = False
        if line:
            self.report.emit(line)

    def on_checked(self, tag, error):
        if not self.working:
            return                            # (an answer nobody asked for)
        if not active(self.settings):
            self.end()                        # switched off while it asked
            return
        if error:
            self.end(f"Auto update: could not ask GitHub: {error}")
            return
        number = updater.version_text(tag)
        latest, mine = updater.version_tuple(tag), updater.version_tuple(__version__)
        done = updater.updated_to()
        if done and mine < latest <= done[0]:
            self.end(f"Auto update: v{number} is already installed, it runs from the next start" if self.loud else "")
            return
        if latest <= mine:
            self.end(f"Auto update: up to date (latest release v{number})" if self.loud else "")
            return
        if number == failed_version(self.settings):
            self.end(f"Auto update: v{number} failed before and is not tried again by itself (the Update button of the version window tries again)"
                     if self.loud else "")
            if self.fallback:
                self.ask_the_usual_way.emit()
            return
        if self.busy():
            self.end()
            return
        self.tag = tag
        self.report.emit(f"Auto update: v{number} is available (you have v{__version__}), getting it in the background")
        logfile.event("update", f"Auto update to v{number} started")
        self.cancel_flag = flag = updater.Cancel()

        def work():
            try:
                path, kind = updater.run_update(tag, flag)
            except updater.Cancelled:
                self.finished.emit("cancelled", "", "", "")
            except Exception as exc:          # (network, a cut-off answer, disk, a file that does not fit: whatever it is, it ends here)
                self.finished.emit("failed", str(exc) or exc.__class__.__name__, "", "")
            else:
                self.finished.emit("ok", "", str(path), kind)

        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def on_finished(self, outcome, error, path, kind):
        self.working = False
        number = updater.version_text(self.tag)
        if outcome == "ok":
            self.settings.remove(FAILED_KEY)
            self.report.emit(f"✓ Auto update: v{number} is installed, it runs from the next start")
            logfile.event("update", f"Auto update to v{number} done ({kind})")
            self.updated.emit(number, kind, path)
        elif outcome == "cancelled":
            self.report.emit(f"Auto update to v{number}: cancelled, nothing was changed")
            logfile.event("update", f"Auto update to v{number} cancelled")
        else:
            self.settings.setValue(FAILED_KEY, number)
            self.report.emit(f"✗ Auto update to v{number} failed: {error}. Nothing was changed")
            logfile.error("update", f"Auto update to v{number} failed: {error}")
        self.settings.sync()

    def stop(self):
        """The program closes: cancel a running update and wait a moment, so that its .part file is removed."""
        self.timer.stop()
        self.cancel_flag.set()
        thread = self.thread
        if thread is not None and thread.is_alive():
            thread.join(JOIN_SECONDS)
