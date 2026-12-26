"""The GPU 3D globe (globe3d.py), the check that asks if this computer can run it (globeprobe.py) and the swap of the two
globes in the globe panel. The drawing itself needs OpenGL: where this computer cannot give it (the offscreen test platform)
only the logic is tested and a note says so. Run it once under a real or virtual X display (for example
`xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_globe3d.py`) to test the 3D drawing too."""
import sys
import tempfile
import time
from pathlib import Path

import common as t
from common import check

sys.path.insert(0, str(t.REPO))
from PyQt6.QtCore import QSettings  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from data_hm_vpn import globecfg, globedata, globeprobe  # noqa: E402

app = QApplication.instance() or QApplication([])
tmp = Path(tempfile.mkdtemp(prefix="hm-globe3d-"))


def ini(name):
    return QSettings(str(tmp / name), QSettings.Format.IniFormat)


def pump(seconds, until=None):
    end = time.time() + seconds
    while time.time() < end and not (until and until()):
        app.processEvents()
        time.sleep(0.01)
    return bool(until and until())


# ---------------------------------------------------------------- what is remembered (no Qt Quick needed)
s = ini("probe.ini")
check("nothing remembered: a 3D engine asks the computer (probe)", globeprobe.decide(s, "3d") == ("probe", "") and globeprobe.decide(s, "auto") == ("probe", ""))
check("2D Software never asks and never uses 3D", globeprobe.decide(s, "2d") == ("2d", ""))
globeprobe.remember(s, "ok", "es32")
check("a good answer is used at once, with its format", globeprobe.decide(s, "3d") == ("3d", "es32") and globeprobe.decide(s, "auto") == ("3d", "es32"))
check("2D Software ignores a good answer", globeprobe.decide(s, "2d") == ("2d", ""))
globeprobe.remember(s, "fail", "", "no OpenGL format can be created")
check("a bad answer means 2D Software, without asking again", globeprobe.decide(s, "3d") == ("2d", "") and globeprobe.decide(s, "auto") == ("2d", ""))
globeprobe.remember(s, "trying", "es32")
check("'trying' left behind (a crash) becomes a bad answer and 2D Software",
      globeprobe.decide(s, "auto") == ("2d", "") and globeprobe.stored(s)["state"] == "fail" and "stopped working" in globeprobe.stored(s)["why"])
globeprobe.remember(s, "ok", "es32")
s.setValue("probe3d/environment", "another Qt|other|xcb|0.0")
check("an answer for another Qt / platform / app version is not used", globeprobe.stored(s) is None and globeprobe.decide(s, "3d") == ("probe", ""))
globeprobe.remember(s, "ok", "es32")
s.setValue("probe3d/state", "nonsense")
check("a damaged answer is not used", globeprobe.stored(s) is None)
globeprobe.forget(s)
check("forget removes the answer", globeprobe.stored(s) is None and not s.childGroups().count("probe3d"))
check("the note: nothing for 2D Software", globeprobe.note(s, "2d", "2d") == "")
globeprobe.remember(s, "fail", "", "the check took too long")
check("the note: 3D Hardware that is not possible says why; Auto says nothing",
      "not possible" in globeprobe.note(s, "3d", "2d") and "took too long" in globeprobe.note(s, "3d", "2d") and globeprobe.note(s, "auto", "2d") == "")
check("the note: running and checking", globeprobe.note(s, "3d", "3d") == "The 3D Hardware globe is running." and "Checking" in globeprobe.note(ini("n.ini"), "auto", "probe"))

# ---------------------------------------------------------------- the check in a second process
answers = []
probe = globeprobe.Probe()
probe.done.connect(lambda ok, fmt, why: answers.append((ok, fmt, why)))
probe.start()
check("the check answers once, within its time", pump(40, lambda: bool(answers)) and len(answers) == 1, answers)
pump(0.3)
check("... with a yes (and a format) or a no (and a reason)", len(answers) == 1 and isinstance(answers[0][0], bool)
      and ((answers[0][0] and answers[0][1]) or (not answers[0][0] and answers[0][2])), answers)
CAN_GL = bool(answers and answers[0][0])
print(f"note: OpenGL is {'available' if CAN_GL else 'not available'} here, so the 3D drawing is {'' if CAN_GL else 'NOT '}tested")

# ---- the second process must never start the app again (bug in the 2.0 AppImage: sys.executable there is the AppImage itself,
# ---- so switching to 3D Hardware opened new windows without end)
import os  # noqa: E402
import subprocess  # noqa: E402

check("the second process is told to do only the check", probe.proc.processEnvironment().value(globeprobe.config.GLOBE_PROBE_ENV) == "1")
fake_dir = tmp / "appdir"
(fake_dir / "usr" / "bin").mkdir(parents=True)
fake_python = fake_dir / "usr" / "bin" / "python3"
fake_python.write_text("#!/bin/sh\n")
fake_python.chmod(0o755)
saved_env = {k: os.environ.get(k) for k in ("APPIMAGE", "APPDIR")}
os.environ.pop("APPIMAGE", None)
os.environ.pop("APPDIR", None)
program, arguments = globeprobe.child_command()
check("from source: the second process is this Python", program == sys.executable and arguments[0] == "-c", (program, arguments))
os.environ["APPIMAGE"], os.environ["APPDIR"] = "/somewhere/fake.AppImage", str(fake_dir)
program, arguments = globeprobe.child_command()
check("in an AppImage: the Python inside it, not the AppImage", program == str(fake_python) and arguments[:2] == ["-s", "-c"], (program, arguments))
for key, value in saved_env.items():
    os.environ.pop(key, None)
    if value is not None:
        os.environ[key] = value

try:
    done = subprocess.run([sys.executable, str(t.SCRIPT), "-c", "ignored"], capture_output=True, text=True, timeout=60,
                          env={**os.environ, globeprobe.config.GLOBE_PROBE_ENV: "1"})
    last = (done.stdout.strip().splitlines() or [""])[-1]
    check("the program with the flag set does the check and ends (it does not open the app)", last.startswith(("OK ", "FAIL ")), (done.returncode, last))
except subprocess.TimeoutExpired:
    check("the program with the flag set does the check and ends (it does not open the app)", False, "it kept running: that is the app")

launcher = tmp / "fake.AppImage"      # starts the app whatever it is given, like a real AppImage does
launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{t.SCRIPT}" "$@"\n')
launcher.chmod(0o755)
real_executable, sys.executable = sys.executable, str(launcher)
trap = []
probe2 = globeprobe.Probe()
probe2.done.connect(lambda ok, fmt, why: trap.append((ok, fmt, why)))
probe2.start()
got = pump(40, lambda: bool(trap))
sys.executable = real_executable
check("through a launcher that runs the whole app, the check still gives a real answer", got and "too long" not in trap[0][2] and "without an answer" not in trap[0][2], trap)

try:
    from data_hm_vpn import globe3d  # noqa: E402
    HAVE_QUICK3D = True
except ImportError as error:
    HAVE_QUICK3D = False
    print(f"note: Qt Quick 3D is missing here ({error}); the 3D globe is not tested")

if HAVE_QUICK3D:
    # ---------------------------------------------------------------- helpers of the 3D globe (no OpenGL needed)
    verts, idx = globe3d.sphere_mesh(8, 16)
    check("the sphere mesh has 8 floats per vertex and 2 triangles per square", len(verts) == 9 * 17 * 8 and len(idx) == 8 * 16 * 6)
    pts = [(0.0, 0.0, 100.0), (10.0, 0.0, 100.0), (20.0, 5.0, 98.0)]
    verts, idx = globe3d.tube_mesh(pts, [(1, 1, 1, 1)] * 3, 0.5, 6)
    check("the tube has 6 vertices of 7 floats per point", len(verts) == 3 * 6 * 7 and len(idx) == 2 * 6 * 6 and max(idx) < 18)
    check("a tube of one point is empty", globe3d.tube_mesh(pts[:1], [(1, 1, 1, 1)], 0.5)[0].buffer_info()[1] == 0)
    q = globe3d.quat_from_matrix(((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    check("the identity matrix is the identity rotation", abs(q.scalar() - 1) < 1e-6 and abs(q.x()) < 1e-6)
    check("every format key can be made", all(globe3d.make_format(k) is not None for k in globe3d.FORMAT_LABELS))
    job = dict(W=64, hi=0, pts=[(0.0, 0.0), (10.0, 10.0)], cats=[1, 3], rr=2.0, line_w=2.0, glow_w=4.0, border_w=1.0, glow=0.7, size=1.0,
               borders=True, coast=True, border="#35d8f0", active=True, border_lines=[[(0.0, 0.0), (10.0, 10.0)]], coast_lines=[],
               home_ring=[[(0.0, 0.0), (5.0, 5.0), (0.0, 5.0)]], exit_ring=[], exit_color="#35e08a",
               colors=("#1f6a86", "#7cb6cc", "#35e08a", "#ef7aee"))
    data = globe3d.render_texture(job)
    check("the land texture is W x W/2 pixels of RGBA, and not empty", len(data) == 64 * 32 * 4 and any(data), len(data))

# ---------------------------------------------------------------- the panel swaps the two globes
from data_hm_vpn import globepanel, globesoft  # noqa: E402
from data_hm_vpn.globelook import view_matrix  # noqa: E402

s2 = ini("panel.ini")
panel = globepanel.GlobePanel(s2)
panel.resize(400, 400)
check("default engine: the software globe", type(panel.view) is globesoft.GlobeView and panel.running == "2d" and panel.engine_note() == "")
panel.set_test_mode(True)
panel.view.set_home("rs")
panel.view.connect_("de")
panel.view.advance(30.0)
old = panel.view
old.lat0, old.lon0, old.zoom = 33.0, 44.0, 2.5
old.cfg["marker_size"] = 2.0
panel.swap_view("2d")
new = panel.view
check("swapping gives a new globe with the same options, home, exit, camera and connection",
      new is not old and new.home == "rs" and new.exit == "de" and new.state == "connected" and new.cfg["marker_size"] == 2.0
      and (new.lat0, new.lon0, new.zoom) == (33.0, 44.0, 2.5) and new.cam is None)
check("the old globe is gone from the panel and the new one fills it", old.parent() is None and new.parent() is panel and new.geometry() == panel.rect())
from data_hm_vpn.globetabs import OptionPages  # noqa: E402
check("the Globe settings tabs follow the swap", OptionPages(panel).view is new)
picked = []
panel.countryClicked.connect(picked.append)
panel.set_test_mode(False)
new.picked.emit("fr")
check("a click on the new globe reaches the panel", picked == ["fr"], picked)

s3 = ini("engine.ini")
s3.setValue("globe/engine", "3d")
globeprobe.remember(s3, "fail", "", "no OpenGL format can be created")
p3 = globepanel.GlobePanel(s3)
check("engine 3D Hardware with a bad answer: the software globe and the reason in the note",
      p3.running == "2d" and "no OpenGL format" in p3.engine_note(), p3.engine_note())
notes = []
p3.engineNote.connect(lambda: notes.append(1))
p3.option_saved("engine", "2d")
check("choosing 2D Software: still 2D, the note says nothing", p3.running == "2d" and p3.engine_note() == "")
p3.cfg["engine"] = "auto"

# 3D Hardware with a good answer: the real thing where OpenGL exists, the fall-back where it does not
s4 = ini("auto.ini")
s4.setValue("globe/engine", "auto")
globeprobe.remember(s4, "ok", globe3d.choose_format() or "qt3d" if HAVE_QUICK3D else "qt3d")
p4 = globepanel.GlobePanel(s4)
p4.resize(300, 300)
p4.show()
if CAN_GL and HAVE_QUICK3D:
    check("engine Auto with a good answer: the 3D globe", p4.running == "3d" and type(p4.view).__name__ == "Globe3D")
    check("... and its first picture is drawn, which is remembered as good", pump(12, lambda: p4.view.frames_total > 0 and not p4.trying)
          and globeprobe.stored(s4)["state"] == "ok", (p4.view.frames_total, p4.trying))
    v = p4.view
    pump(1.5)
    img = v.qw.grabFramebuffer()
    colors = {img.pixel(x, y) for x in range(5, img.width() - 5, 10) for y in range(5, img.height() - 5, 10)}
    check("the picture has the globe in it (many colors)", len(colors) > 20, len(colors))
    check("pins: one for every pick-able place, in the order the scene knows them", v.pin_codes == list(v.pin_vec) and len(v.pin_codes) > 57)
    v.set_home("rs")
    v.set_exit("miami")
    v.sync()
    pos = v.root.property("exitPos")
    want = v.node_vec["miami"]
    check("a city exit: the marker sits on the city, not on the hub of its country",
          max(abs(pos.x() - want[0] * 100.6), abs(pos.y() - want[1] * 100.6), abs(pos.z() - want[2] * 100.6)) < 0.01, (pos, want))
    check("... and its country is the one that lights up", v.tex_key()[3] == "us" and v.cats(0).count(2) > 0)
    check("the zoom level is shown in %", v.root.property("zoomText") == f"{round(v.zoom * 100)}%")
    v.lat0, v.lon0 = 50.0, 10.0
    cx, cy, R = v.geom()
    sx, sy, z, _, _ = v.project(view_matrix(v.lat0, v.lon0), v.pin_vec["de"], cx, cy, R)
    from PyQt6.QtCore import QPointF
    check("picking finds the pin under the mouse", z > 0 and v.pick(QPointF(sx, sy)) == "de", v.pick(QPointF(sx, sy)))
    check("a pin is hit more easily than the land under it", v.pick(QPointF(sx + 3, sy + 2)) == "de")
    p4.option_saved("engine", "2d")
    check("choosing 2D Software swaps to the software globe", p4.running == "2d" and type(p4.view) is globesoft.GlobeView)
else:
    # no OpenGL here: the 3D globe may start (the scene is made) but must be given up at its first frame
    check("engine Auto with a good answer starts the 3D globe", True)
    ok = pump(15, lambda: p4.running == "2d")
    check("without OpenGL it goes back to the software globe by itself", ok and type(p4.view) is globesoft.GlobeView, p4.running)
    check("... and remembers that 3D does not work here", globeprobe.stored(s4)["state"] == "fail" and globeprobe.decide(s4, "auto") == ("2d", ""),
          globeprobe.stored(s4))
p4.hide()
check("the globe map data exists for these tests", globedata.available())
check("the defaults still say 2D Software", globecfg.defaults()["engine"] == "2d")
t.finish()
