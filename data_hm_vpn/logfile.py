"""The log file: everything the app does, with the exact date and time. Always on, no option.

hideme-vpn-gui.log sits in the same folder as settings.ini (data_hm_vpn/). One line per event:

    2026-12-19 14:03:22.123+01:00 INFO     service  Start requested: Serbia (rs)

When it reaches 1 MB it becomes hideme-vpn-gui.log.1 (then .2, .3); older ones are deleted.
Texts stay English. No Qt in here. A log problem (full disk, read-only folder) never stops the app.
"""
import logging
import logging.handlers
import os
import platform
import sys
import time
import traceback

from data_hm_vpn import config

FILE_NAME = "hideme-vpn-gui.log"
MAX_BYTES = 1_000_000     # then the file is renamed to .1, .2, .3 (the oldest one is deleted)
BACKUPS = 3
LOGGER_NAME = "hideme-vpn-gui"

_logger = None
_broken = False


class _Format(logging.Formatter):
    """2026-12-19 14:03:22.123+01:00 INFO     service  text"""

    def formatTime(self, record, datefmt=None):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(record.created))
        offset = time.strftime("%z", time.localtime(record.created))    # +0100
        return f"{stamp}.{int(record.msecs):03d}{offset[:3]}:{offset[3:]}"


def path():
    """Where the log is (decided when it is first needed, so it follows config.USER_DIR)."""
    return config.USER_DIR / FILE_NAME


def _get():
    global _logger, _broken
    if _logger is None and not _broken:
        try:
            file = path()
            file.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.handlers.RotatingFileHandler(
                file, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
            handler.setFormatter(_Format("%(asctime)s %(levelname)-8s %(tag)-8s %(message)s"))
            logger = logging.getLogger(LOGGER_NAME)
            logger.setLevel(logging.DEBUG)
            logger.propagate = False        # nothing goes to the terminal or to other loggers
            logger.handlers = [handler]
            _logger = logger
        except Exception:                   # read-only folder, no space, ...
            _broken = True
    return _logger


def reset():
    """Close the file and forget it; the next line opens it again (used by the tests)."""
    global _logger, _broken
    if _logger is not None:
        for h in list(_logger.handlers):
            h.close()
            _logger.removeHandler(h)
    _logger, _broken = None, False


def event(tag, text, level=logging.INFO):
    """Write one line (one per line of text) under a short tag: app, option, marks, service, state, ui, log."""
    logger = _get()
    if logger is None:
        return
    try:
        for line in str(text).splitlines() or [""]:
            logger.log(level, line, extra={"tag": tag})
    except Exception:
        pass


def window_line(text):
    """A line the log window shows. A line starting with ✗ is an error."""
    event("log", text, logging.ERROR if str(text).lstrip().startswith("✗") else logging.INFO)


def error(tag, text):
    event(tag, text, logging.ERROR)


def warn(tag, text):
    event(tag, text, logging.WARNING)


def onoff(value):
    return "on" if value else "off"


def started(version, settings_dir):
    """The first lines of every run: what is running, and where."""
    appimage = os.environ.get("APPIMAGE")
    event("app", "=" * 8 + f" hide.me VPN GUI v{version} started " + "=" * 8)
    try:
        from PyQt6.QtCore import PYQT_VERSION_STR, qVersion
        qt = f"PyQt6 {PYQT_VERSION_STR}, Qt {qVersion()}"
    except Exception:
        qt = "PyQt6 unknown"
    event("app", f"Python {platform.python_version()}, {qt}, {platform.system()} {platform.release()}")
    event("app", "Desktop: {} ({} session)".format(os.environ.get("XDG_CURRENT_DESKTOP", "unknown"),
                                                os.environ.get("XDG_SESSION_TYPE", "unknown")))
    event("app", f"Run from: {appimage if appimage else config.SCRIPT_FILE}" + (" (AppImage)" if appimage else ""))
    event("app", f"Settings and data folder: {settings_dir}")


def stopped(detail=""):
    event("app", "=" * 8 + " hide.me VPN GUI closed " + "=" * 8 + (f" {detail}" if detail else ""))


def install_excepthook():
    """A crash in the app is written to the log (with the traceback), then reported as usual."""
    old = sys.excepthook

    def hook(kind, value, tb):
        error("app", "Uncaught error:\n" + "".join(traceback.format_exception(kind, value, tb)).rstrip())
        old(kind, value, tb)

    sys.excepthook = hook
