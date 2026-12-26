"""Can this computer run the 3D globe? Asked in a separate process, remembered, never allowed to crash the app.

The check starts a second Python (`child_main`) that makes the real 3D globe in a tiny window and looks at what it drew,
so that a bad graphics driver can only crash that process. The answer is kept in `settings.ini` (group `probe3d`) for
this Qt, this platform and this version of the app. After a good answer the app marks `trying` before it makes the 3D
globe and `ok` when the first picture is drawn: a crash in between leaves `trying` behind, and the next start uses the
2D Software globe. English only (the globe settings are never translated).

Engine types (`globecfg`): 2d = always the software globe; auto = the 3D globe if this computer can, otherwise the
software globe without a word; 3d = the same, but the Settings panel says why when it is not possible.
"""
import os
import sys

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, pyqtSignal, qVersion

from data_hm_vpn import config

GROUP = "probe3d"
TIMEOUT_MS = 25000
CHILD_SECONDS = 9


def environment_key():
    """What a stored answer is good for: change the Qt, the platform or the app and the question is asked again."""
    from PyQt6.QtCore import PYQT_VERSION_STR
    from PyQt6.QtGui import QGuiApplication
    return f"{qVersion()}|{PYQT_VERSION_STR}|{QGuiApplication.platformName()}|{config.__version__}"


# ---- what is remembered -----------------------------------------------------------------------------------------------------
def stored(settings):
    """-> {"state": ok / fail / trying, "format": key, "why": text} for this computer and app, or None."""
    if str(settings.value(GROUP + "/environment", "")) != environment_key():
        return None
    state = str(settings.value(GROUP + "/state", ""))
    if state not in ("ok", "fail", "trying"):
        return None
    return {"state": state, "format": str(settings.value(GROUP + "/format", "")), "why": str(settings.value(GROUP + "/why", ""))}


def remember(settings, state, fmt="", why=""):
    settings.setValue(GROUP + "/environment", environment_key())
    settings.setValue(GROUP + "/state", state)
    settings.setValue(GROUP + "/format", fmt)
    settings.setValue(GROUP + "/why", why)
    settings.sync()


def forget(settings):
    settings.remove(GROUP)
    settings.sync()


def decide(settings, engine):
    """-> ("2d", "") / ("3d", format key) / ("probe", "") for the engine type chosen in Settings."""
    if engine not in ("auto", "3d"):
        return "2d", ""
    have = stored(settings)
    if have is None:
        return "probe", ""
    if have["state"] == "trying":                  # the last start of the 3D globe never drew a picture (a crash)
        remember(settings, "fail", "", "the 3D globe stopped working the last time it started")
        return "2d", ""
    if have["state"] == "ok" and have["format"]:
        return "3d", have["format"]
    return "2d", ""


def note(settings, engine, running):
    """The line under 'Globe Engine Type' in Settings (English only); "" when there is nothing to say."""
    if engine == "2d":
        return ""
    have = stored(settings)
    if running == "3d":
        return "The 3D Hardware globe is running."
    if have is None or have["state"] == "ok":
        return "Checking whether this computer can run the 3D globe ..." if running == "probe" else ""
    why = have["why"] or "it did not work here"
    if engine == "3d":
        return f"3D Hardware is not possible on this computer ({why}). The 2D Software globe is used."
    return ""


# ---- the check, as a second process ----------------------------------------------------------------------------------------
CODE = "import sys; sys.path.insert(0, %r); from data_hm_vpn import globeprobe; sys.exit(globeprobe.child_main())"


def child_command():
    """(program, arguments) that start the second process.

    Inside an AppImage `sys.executable` is the AppImage itself, and starting that runs the whole app (a window that opens
    more windows, without end): so there the Python bundled in the AppImage is used. As a second safety the second process
    always gets `config.GLOBE_PROBE_ENV`, which makes `hideme-vpn-gui.py` do only the check, whatever started it."""
    code = CODE % str(config.SCRIPT_DIR)
    appdir = os.environ.get("APPDIR") or ""
    if os.environ.get("APPIMAGE") and appdir:
        for name in ("python3", "python"):
            python = os.path.join(appdir, "usr", "bin", name)
            if os.access(python, os.X_OK):
                return python, ["-s", "-c", code]
    return sys.executable, ["-c", code]


class Probe(QObject):
    """Runs the check without stopping the window. `done(ok, format key, reason)` comes exactly once."""
    done = pyqtSignal(bool, str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.finished.connect(self.on_finished)
        self.proc.errorOccurred.connect(self.on_error)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.on_timeout)
        self.finished_already = False

    def start(self):
        env = QProcessEnvironment.systemEnvironment()
        env.insert(config.GLOBE_PROBE_ENV, "1")
        self.proc.setProcessEnvironment(env)
        program, arguments = child_command()
        self.proc.start(program, arguments)
        self.timer.start(TIMEOUT_MS)

    def finish(self, ok, fmt="", why=""):
        if self.finished_already:
            return
        self.finished_already = True
        self.timer.stop()
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.kill()
        self.done.emit(ok, fmt, why)

    def on_finished(self, _code, _status):
        text = bytes(self.proc.readAll()).decode("utf-8", "replace")
        for line in reversed([x.strip() for x in text.splitlines()]):
            if line.startswith("OK "):
                self.finish(True, line[3:].strip())
                return
            if line.startswith("FAIL "):
                self.finish(False, "", line[5:].strip())
                return
        self.finish(False, "", "the check stopped without an answer")

    def on_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finish(False, "", "the check could not start")

    def on_timeout(self):
        self.finish(False, "", "the check took too long")


def child_main():
    """The second process. Prints `OK <format key>` or `FAIL <reason>` and ends."""
    def end(line, code):
        print(line, flush=True)
        os._exit(code)

    try:
        from PyQt6.QtCore import Qt, QTimer
        from PyQt6.QtWidgets import QApplication, QWidget
        from data_hm_vpn import globe3d
    except Exception as error:                      # Qt Quick 3D is not installed
        end(f"FAIL Qt Quick 3D is missing ({error})", 1)
    app = QApplication(sys.argv[:1])
    key = globe3d.choose_format()
    if key is None:
        end("FAIL no OpenGL format can be created", 1)
    globe3d.activate_format(key)
    win = QWidget(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnBottomHint)
    win.resize(160, 160)
    globe = globe3d.Globe3D(parent=win)
    globe.setGeometry(0, 0, 160, 160)

    def look():
        img = globe.qw.grabFramebuffer()
        colors = {img.pixel(x, y) for x in range(10, img.width() - 10, 12) for y in range(10, img.height() - 10, 12)} if not img.isNull() else set()
        if len(colors) < 8:
            end("FAIL the 3D view drew an empty picture", 2)
        end("OK " + key, 0)

    globe.rendered.connect(lambda: QTimer.singleShot(900, look))      # a moment for the land texture to arrive
    globe.failed.connect(lambda why: end("FAIL " + why, 2))
    QTimer.singleShot(CHILD_SECONDS * 1000, lambda: end("FAIL the 3D view drew nothing in time", 2))
    win.show()
    app.exec()
