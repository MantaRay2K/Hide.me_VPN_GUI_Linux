"""Asks GitHub in the background whether a newer release exists."""
import threading
import urllib.parse
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from data_hm_vpn import config, updater
from data_hm_vpn.config import APP_ID
from data_hm_vpn.updater import version_tuple      # (it lives in the engine now; the tests and the panels still ask here)


def wanted(settings):
    """The "Check for updates at start" option. Off until the user turns it on."""
    return settings.value("check_updates", False, type=bool)


def set_wanted(settings, on):
    settings.setValue("check_updates", bool(on))


class ReleaseCheck(QObject):
    """Find the newest release on GitHub. Runs only when the update window is opened."""

    done = pyqtSignal(str, str)  # tag of the latest release, error message

    def start(self):
        def work():
            try:
                if updater.test_dir():          # the test hook: a folder with a fake release (see updater.py)
                    found, tag = "x", updater.test_tag()
                else:
                    req = urllib.request.Request(config.LATEST_URL, headers={"User-Agent": APP_ID}, method="HEAD")
                    with urllib.request.urlopen(req, timeout=10) as r:
                        _, found, tag = r.geturl().partition("/releases/tag/")
                    tag = urllib.parse.unquote(tag)
                if found and version_tuple(tag):
                    self.done.emit(tag, "")
                else:
                    self.done.emit("", "no release found")
            except Exception as e:  # network, certificate, ...
                self.done.emit("", str(e))

        threading.Thread(target=work, daemon=True).start()
