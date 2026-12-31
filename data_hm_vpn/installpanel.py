"""The window and the worker behind Settings > Installs > "Install / Uninstall hide.me VPN" (2.5).

`InstallJob` does the install or the uninstall in a second thread (copying the AppImage takes a moment). `UninstallOverlay` is the
pop-up that asks, before an uninstall, whether to keep the settings for a future install or delete them.
"""
import os
import subprocess
import threading

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import QLabel

from data_hm_vpn import appinstall, launcher
from data_hm_vpn.i18n import t
from data_hm_vpn.overlays import Overlay
from data_hm_vpn.widgets import WarningBanner


class InstallJob(QObject):
    """Install or uninstall in the background; `done` says which and the error text (empty when it worked)."""

    done = pyqtSignal(str, str)

    def start(self, action, delete_settings=False, closes=False):
        def work():
            error = ""
            try:
                if action == "install":
                    launcher.install_launcher(quiet=True)
                else:
                    uninstall(delete_settings, closes)
            except OSError as exc:
                error = str(exc) or exc.__class__.__name__
            self.done.emit(action, error)
        threading.Thread(target=work, daemon=True).start()


class UninstallBanner(WarningBanner):
    """The warning banner with the word UNINSTALL."""

    def words(self):
        return t("banner.uninstall"), t("banner.uninstall").upper()


class UninstallOverlay(Overlay):
    """\"Keep or delete your settings?\": Keep settings / Delete settings, and Close to change your mind."""

    NAME = "Uninstall window"      # for the log file

    chosen = pyqtSignal(bool)      # True: delete the settings too

    def __init__(self, parent):
        super().__init__(parent)
        body = self.banner_layout(UninstallBanner())
        self.message = QLabel()
        self.closing = QLabel()
        for label in (self.message, self.closing):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setWordWrap(True)
            body.addWidget(label)
        body.addSpacing(4)
        self.btn_keep, self.btn_delete = self.add_buttons(body, ("", lambda: self.choose(False)), ("", lambda: self.choose(True)))
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.message.setText(t("uninstall.message"))
        self.closing.setText(t("uninstall.closing"))
        self.btn_keep.setText(t("uninstall.keep"))
        self.btn_delete.setText(t("uninstall.delete"))

    def open_for(self, closes):
        """`closes`: this is the installed copy itself, which closes after it is uninstalled."""
        self.closing.setVisible(closes)
        self.open()

    def choose(self, delete):
        self.dismiss()
        self.chosen.emit(delete)


def uninstall(delete_settings, closes):
    """Remove the menu entry and the installed copy; then keep or delete the settings that sit next to it.
    The installed copy that removes itself (`closes`) is still writing its log and settings: its settings go when it has ended."""
    folder = appinstall.installed_data_dir()
    launcher.uninstall_launcher(quiet=True)
    if not delete_settings:
        return
    if closes:
        subprocess.Popen(appinstall.cleanup_command(folder, os.getpid()), env=launcher.clean_env(), start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        appinstall.delete_settings(folder)
