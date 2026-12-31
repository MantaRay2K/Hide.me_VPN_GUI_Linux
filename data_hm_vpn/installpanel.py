"""The window and the worker behind Settings > Installs > "Install / Uninstall hide.me VPN" (2.5).

`InstallJob` does the install or the uninstall in a second thread (copying the AppImage takes a moment). `UninstallOverlay` is the
pop-up that asks, before an uninstall, whether to keep the settings for a future install or delete them.
"""
import datetime
import os
import subprocess
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QPalette
from PyQt6.QtWidgets import QFileDialog, QLabel, QPushButton

from data_hm_vpn import appinstall, launcher
from data_hm_vpn.i18n import t
from data_hm_vpn.overlays import Overlay
from data_hm_vpn.widgets import WarningBanner


class InstallJob(QObject):
    """Install or uninstall in the background; `done` says which and the error text (empty when it worked)."""

    done = pyqtSignal(str, str)

    def start(self, action, delete_settings=False, closes=False, overwrite_settings=False):
        def work():
            error = ""
            try:
                if action == "install":
                    launcher.install_launcher(quiet=True, overwrite_settings=overwrite_settings)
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


class ChooseBanner(WarningBanner):
    """The warning banner of the \"which settings?\" window."""

    def words(self):
        return t("banner.choose"), t("settings.title").upper()


class ChooseSettingsOverlay(Overlay):
    """The system install still has settings from before and the copy that installs has different ones: which should it use?"""

    NAME = "Choose settings window"      # for the log file

    chosen = pyqtSignal(bool)            # True: the settings of this copy replace the installed ones

    def __init__(self, parent):
        super().__init__(parent)
        body = self.banner_layout(ChooseBanner())
        self.message = QLabel()
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        body.addWidget(self.message)
        body.addSpacing(4)
        self.btn_installed, self.btn_portable = self.add_buttons(body, ("", lambda: self.choose(False)), ("", lambda: self.choose(True)))
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.message.setText(t("choose.message"))
        self.btn_installed.setText(t("choose.installed"))
        self.btn_portable.setText(t("choose.portable"))

    def choose(self, use_this_copy):
        self.dismiss()
        self.chosen.emit(use_this_copy)


class UninstallOverlay(Overlay):
    """\"Keep or delete your settings?\": Keep settings / Delete settings, Export settings (a zip), and Close to change your mind."""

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
        self.btn_export = QPushButton()
        self.btn_export.clicked.connect(self.export)
        self.btn_export.setMinimumHeight(32)
        self.export_note = QLabel()
        self.export_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.export_note.setWordWrap(True)
        self.export_note.setForegroundRole(QPalette.ColorRole.PlaceholderText)
        self.export_state = None          # None, ("done", path) or ("failed", error)
        body.addWidget(self.btn_export)
        body.addWidget(self.export_note)
        body.addSpacing(4)
        self.btn_keep, self.btn_delete = self.add_buttons(body, ("", lambda: self.choose(False)), ("", lambda: self.choose(True)))
        self.retranslate()

    def retranslate(self):
        super().retranslate()
        self.btn_export.setText(t("uninstall.export"))
        words = {"done": "uninstall.exported", "failed": "uninstall.export_failed"}
        if self.export_state:
            self.export_note.setText(t(words[self.export_state[0]], path=self.export_state[1], error=self.export_state[1]))
        else:
            self.export_note.setText("")
        self.message.setText(t("uninstall.message"))
        self.closing.setText(t("uninstall.closing"))
        self.btn_keep.setText(t("uninstall.keep"))
        self.btn_delete.setText(t("uninstall.delete"))

    def open_for(self, closes):
        """`closes`: this is the installed copy itself, which closes after it is uninstalled."""
        self.closing.setVisible(closes)
        self.export_state = None
        self.retranslate()
        self.btn_export.setEnabled(appinstall.has_settings(appinstall.installed_data_dir()))
        self.open()

    def export(self):
        """Pack the settings that are about to be uninstalled into a zip file the user picks; the window stays open."""
        default = str(Path.home() / f"hideme-vpn-gui-settings-{datetime.date.today().isoformat()}.zip")
        self.keep_open = True            # the file window is another window: it must not close this one
        try:
            path, _filter = QFileDialog.getSaveFileName(self, t("uninstall.export_title"), default, "Zip (*.zip)")
        finally:
            self.keep_open = False
            self.activateWindow()
        if not path:
            return
        path = path if path.lower().endswith(".zip") else path + ".zip"
        try:
            appinstall.export_settings(appinstall.installed_data_dir(), path)
            self.export_state = ("done", path)
        except OSError as error:
            self.export_state = ("failed", str(error) or error.__class__.__name__)
        self.retranslate()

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
