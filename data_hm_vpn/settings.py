"""settings.ini and the Light / Dark / System appearance setting."""

from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QPalette

from data_hm_vpn import config
from data_hm_vpn.config import APP_ID
from data_hm_vpn.theme import dark_palette, light_palette, system_scheme


def app_settings():
    """settings.ini in config.USER_DIR. The first time, bring over what 1.0 saved in ~/.config."""
    path = config.USER_DIR / "settings.ini"
    settings = QSettings(str(path), QSettings.Format.IniFormat)
    if not path.exists():
        old = QSettings(APP_ID, APP_ID)
        for key in old.allKeys():
            settings.setValue(key, old.value(key))
        settings.sync()
    return settings


# --------------------------------------------------------------------------
# Appearance: Light / Dark / System (applies the palettes from data_hm_vpn/theme.py)
# --------------------------------------------------------------------------
class Appearance:
    """Applies Light / Dark / System and remembers the choice.

    Light and Dark use Qt's Fusion style with our own palettes. System follows
    the desktop: with a native Qt style (e.g. Breeze) it simply restores it;
    with plain Fusion (AppImage) it picks light or dark from the
    desktop's preference."""

    MODES = ("light", "dark", "system")

    def __init__(self, app):
        self.app = app
        self.native_style = app.style().objectName()
        self.native_palette = QPalette(app.palette())
        self.settings = app_settings()
        saved = self.settings.value("appearance", "system")
        self.mode = saved if saved in self.MODES else "system"
        self._applied = None

    def set_mode(self, mode):
        self.mode = mode
        self.settings.setValue("appearance", mode)
        self.apply()

    def apply(self):
        native = self.mode == "system" and self.native_style.lower() != "fusion"
        key = ("native",) if native else ("fusion", self.mode if self.mode != "system"
                                          else (system_scheme() or "light"))
        if key == self._applied:
            return
        self._applied = key
        if native:
            if not self.app.setStyle(self.native_style):
                self.app.setStyle("Fusion")
            self.app.setPalette(self.native_palette)
        else:
            if self.app.style().objectName().lower() != "fusion":
                self.app.setStyle("Fusion")
            self.app.setPalette(dark_palette() if key[1] == "dark" else light_palette())
