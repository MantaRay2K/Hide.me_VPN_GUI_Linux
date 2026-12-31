"""2.5: the update engine (data_hm_vpn/updater.py). The "release" is a folder (the test hook HIDEME_UPDATE_TEST_DIR), the new AppImage
is a small shell script that answers --version, HOME is the fake home of tests/env.sh. Nothing touches the network."""
import hashlib
import os
import stat
import tempfile
from pathlib import Path

import common as t
from common import check

home = Path(os.environ["HOME"])
os.environ.pop("APPIMAGE", None)
os.environ.pop("HIDEME_UPDATE_TEST_DIR", None)
gui = t.load_gui()
from data_hm_vpn import appinstall, autostart, config, launcher, updater  # noqa: E402

NAME = updater.asset_name("9.9")
release = Path(tempfile.mkdtemp(prefix="hm-release-"))


def make_release(version="9.9", says=None, body="", sha=None, with_sha=True):
    """The fake release folder: latest.txt, the AppImage (a script that says `says`) and its .sha256 file."""
    for item in release.iterdir():
        item.unlink()
    name = updater.asset_name(version)
    program = f"#!/bin/sh\necho 'Hide.me VPN GUI {says or version}'\n{body}"
    (release / name).write_text(program)
    (release / "latest.txt").write_text(f"v{version}\n")
    if with_sha:
        digest = sha or hashlib.sha256(program.encode()).hexdigest()
        (release / (name + ".sha256")).write_text(f"{digest}  {name}\n")
    return release / name


def installed_copy(text="OLD"):
    """The installed copy, running (APPIMAGE points to it)."""
    appinstall.installed_copy().parent.mkdir(parents=True, exist_ok=True)
    appinstall.installed_copy().write_text(text)
    appinstall.menu_entry().parent.mkdir(parents=True, exist_ok=True)
    appinstall.menu_entry().write_text("[Desktop Entry]\n")
    os.environ["APPIMAGE"] = str(appinstall.installed_copy())
    return appinstall.installed_copy()


def leftovers(folder):
    return sorted(p.name for p in Path(folder).glob("*.part"))


def run(tag="v9.9", cancel=None):
    steps = []
    result = updater.run_update(tag, cancel or updater.Cancel(), lambda fraction, step: steps.append((fraction, step)))
    return result, steps


def fails(tag="v9.9", cancel=None):
    """The exception the update ends with (None when it worked)."""
    try:
        run(tag, cancel)
    except (updater.UpdateError, updater.Cancelled, OSError) as exc:
        return exc
    return None


# --- the small pure parts ----------------------------------------------------------------------------------------------
check("version_tuple and version_text", updater.version_tuple("v2.10") == (2, 10) and updater.version_text("v2.5") == "2.5"
      and updater.version_tuple("") == () and updater.version_tuple("nothing") == ())
check("the old place of version_tuple still works", gui.updatecheck.version_tuple("v1.4") == (1, 4))
check("the AppImage of a release has its versioned name", updater.asset_name("2.5") == "hideme-vpn-gui-2.5-x86_64.AppImage")
check("the address of a file of a release (no test folder)",
      updater.source_of("v2.5", "x.AppImage") == config.REPO_URL + "/releases/download/v2.5/x.AppImage")
os.environ[updater.TEST_ENV] = str(release)
check("with the test folder the same file is a file of that folder", updater.source_of("v2.5", "x.AppImage") == release / "x.AppImage")
make_release()
check("the tag of the fake release is read from latest.txt", updater.test_tag() == "v9.9")
check("run as a script nothing can update", not updater.can_update())
try:
    updater.plan("v9.9")
    check("a script has no place to put an update", False)
except updater.UpdateError:
    check("a script has no place to put an update", True)

stream = None
try:
    updater.open_source("http://example.invalid/x")
except updater.UpdateError:
    stream = "refused"
check("an address that is not https is refused", stream == "refused")

digest = hashlib.sha256(b"abc").hexdigest()
for label, text, want in (("a plain checksum", digest + "\n", digest), ("the output of sha256sum", f"{digest}  file.AppImage\n", digest),
                          ("capital letters", digest.upper() + "  f\n", digest)):
    (release / "d.sha256").write_text(text)
    check(f"the .sha256 file is read: {label}", updater.read_digest(release / "d.sha256") == want)
for label, text in (("empty", ""), ("not a checksum", "hello\n"), ("too short", digest[:40] + "\n"), ("too long", digest + "ab\n")):
    (release / "d.sha256").write_text(text)
    try:
        updater.read_digest(release / "d.sha256")
        check(f"a bad .sha256 file is refused: {label}", False)
    except updater.UpdateError:
        check(f"a bad .sha256 file is refused: {label}", True)
(release / "d.sha256").unlink()

os.environ.update(APPIMAGE="/x/a.AppImage", APPDIR="/x/mount", ARGV0="a", OWD="/o", LD_LIBRARY_PATH="/x/lib", HIDEME_GLOBE_PROBE="1", APPIMAGE_EXTRACT_AND_RUN="1")
env = updater.run_env()
check("the new file starts with a normal environment: nothing of this AppImage, no 3D probe, no test folder",
      not any(k in env for k in ("APPIMAGE", "APPDIR", "ARGV0", "OWD", "LD_LIBRARY_PATH", "HIDEME_GLOBE_PROBE", updater.TEST_ENV)))
check("... but a way of running without FUSE that the user chose stays", env.get("APPIMAGE_EXTRACT_AND_RUN") == "1")
for key in ("APPIMAGE", "APPDIR", "ARGV0", "OWD", "LD_LIBRARY_PATH", "HIDEME_GLOBE_PROBE", "APPIMAGE_EXTRACT_AND_RUN"):
    os.environ.pop(key, None)

# --- the installed copy is replaced -------------------------------------------------------------------------------------
new_file = make_release()
old = installed_copy()
old_inode = old.stat().st_ino
check("run as the installed copy: the update is an \"installed\" one and goes to the fixed name", updater.can_update()
      and updater.plan("v9.9") == (appinstall.installed_copy(), "installed"))
(path, kind), steps = run()
check("the installed copy now is the new file, it can run", path == appinstall.installed_copy() and kind == "installed"
      and old.read_text() == new_file.read_text() and os.access(old, os.X_OK))
check("the old one is kept as .old (a link to the very same file, not a second copy)",
      Path(str(old) + ".old").read_text() == "OLD" and Path(str(old) + ".old").stat().st_ino == old_inode)
check("nothing is left half-done", leftovers(old.parent) == [])
fractions = [f for f, _ in steps]
check("the progress only goes forward, from 0 to 1", fractions == sorted(fractions) and fractions[0] == 0.0 and fractions[-1] == 1.0, fractions)
seen = []
for _, step in steps:
    if step not in seen:
        seen.append(step)
check("the steps come in this order: download, check, run, install", seen == ["download", "check", "run", "install"], seen)
check("the download itself fills most of the bar", max(f for f, s in steps if s == "download") == updater.DOWNLOAD_SHARE)
installed_copy("OLD2")
run()
check("a second update replaces the .old file again (the one before it)",
      Path(str(old) + ".old").read_text() == "OLD2" and old.read_text() == new_file.read_text())

real_link = os.link


def no_link(*args, **kwargs):
    raise OSError("this disk cannot link")


os.link = no_link
installed_copy("OLD3")
run()
os.link = real_link
check("a disk that cannot make links gets a real copy as .old", Path(str(old) + ".old").read_text() == "OLD3" and old.read_text() == new_file.read_text())

# --- a file that is read while it is replaced keeps working ----------------------------------------------------------------
installed_copy("RUNNING")
with open(old, "rb") as running:
    run()
    check("a running copy keeps its own file while the new one takes its name (replace, not overwrite)", running.read() == b"RUNNING"
          and old.read_text() == new_file.read_text())

# --- nothing is changed when it cannot be done ---------------------------------------------------------------------------------
def unchanged(label, error_type, tag="v9.9", cancel=None, text="KEEP"):
    installed_copy(text)
    Path(str(old) + ".old").unlink(missing_ok=True)
    exc = fails(tag, cancel)
    check(f"{label}: it stops with the right error", isinstance(exc, error_type), repr(exc))
    check(f"{label}: the installed copy is as it was, no .old, no .part", old.read_text() == text and not Path(str(old) + ".old").exists()
          and leftovers(old.parent) == [])
    return exc


make_release(sha="0" * 64)
exc = unchanged("a wrong checksum", updater.UpdateError)
check("... and says why", "checksum" in str(exc), str(exc))
make_release(with_sha=False)
unchanged("no .sha256 file in the release", OSError)
make_release(says="1.0")
exc = unchanged("a file that says another version", updater.UpdateError)
check("... and says why", "not version 9.9" in str(exc), str(exc))
program = release / NAME
make_release()
program.write_bytes(b"\x7fELF-not-really")                      # (a file that cannot start at all)
(release / (NAME + ".sha256")).write_text(hashlib.sha256(program.read_bytes()).hexdigest() + "\n")
unchanged("a file that does not start", updater.UpdateError)
make_release(body="sleep 30\n", says="9.9")
(release / NAME).write_text("#!/bin/sh\nsleep 30\n")
(release / (NAME + ".sha256")).write_text(hashlib.sha256((release / NAME).read_bytes()).hexdigest() + "\n")
updater.RUN_TIMEOUT = 1
exc = unchanged("a file that does not answer --version", updater.UpdateError)
updater.RUN_TIMEOUT = 60
check("... it said so", "does not answer" in str(exc), str(exc))
make_release()
unchanged("the same version as this one", updater.UpdateError, tag="v" + config.__version__)
unchanged("an older version", updater.UpdateError, tag="v0.5")
unchanged("a tag without a number", updater.UpdateError, tag="latest")

early = updater.Cancel()
early.set()
unchanged("cancelled before it began", updater.Cancelled, cancel=early)

make_release()
program = "#!/bin/sh\necho 'Hide.me VPN GUI 9.9'\n#" + "x" * (updater.CHUNK * 20)                  # (about 1.3 MB: many pieces)
(release / NAME).write_text(program)
(release / (NAME + ".sha256")).write_text(hashlib.sha256(program.encode()).hexdigest() + "\n")
middle = updater.Cancel()
installed_copy("KEEP")
seen_parts = []


def stop_halfway(fraction, step):
    seen_parts.append(fraction)
    if fraction > 0.2:
        middle.set()


try:
    updater.run_update("v9.9", middle, stop_halfway)
    stopped = False
except updater.Cancelled:
    stopped = True
check("cancelled in the middle of the download: it stops with Cancelled, soon", stopped and max(seen_parts) < updater.DOWNLOAD_SHARE, seen_parts[-3:])
check("... and the half file is gone and the installed copy is as it was", leftovers(old.parent) == [] and old.read_text() == "KEEP"
      and not Path(str(old) + ".old").exists())
make_release()

# --- a portable file: the new version is saved next to it --------------------------------------------------------------------------
downloads = home / "Downloads"
downloads.mkdir(parents=True, exist_ok=True)
portable = downloads / "hideme-vpn-gui-0.1-x86_64.AppImage"
portable.write_text("PORTABLE-OLD")
installed_before = installed_copy("INSTALLED")
Path(str(old) + ".old").unlink(missing_ok=True)
os.environ["APPIMAGE"] = str(portable)
check("run as a downloaded file: a \"portable\" update with the new versioned name next to it",
      updater.plan("v9.9") == (downloads / NAME, "portable"))
(path, kind), steps = run()
check("the new version is saved next to the old file, the old file is left alone",
      path == downloads / NAME and kind == "portable" and path.read_text() == (release / NAME).read_text() and os.access(path, os.X_OK)
      and portable.read_text() == "PORTABLE-OLD")
check("the installed copy is not touched, no .old is made, nothing is left half-done",
      installed_before.read_text() == "INSTALLED" and not Path(str(old) + ".old").exists() and leftovers(downloads) == [])
(path, kind), steps = run()
check("an update when that file is there already just puts it there again", path.read_text() == (release / NAME).read_text())

# --- what an update does to the auto start entry -----------------------------------------------------------------------------------
launcher.uninstall_launcher(quiet=True)
os.environ["APPIMAGE"] = str(portable)
autostart.enable()
check("auto start of a portable file starts that file", f'"{portable}"' in autostart.entry_path().read_text())
check("the entry is rewritten for the new file after a portable update", autostart.refresh(False, appimage=path) is True
      and f'"{path}"' in autostart.entry_path().read_text() and f'"{portable}"' not in autostart.entry_path().read_text())
check("... and nothing is rewritten the second time", autostart.refresh(False, appimage=path) is False)
check("a normal refresh from the old file puts the old file back (the next start by hand repairs it)", autostart.refresh(False) is True
      and f'"{portable}"' in autostart.entry_path().read_text())
autostart.disable()

# --- uninstall cleans what an update leaves ---------------------------------------------------------------------------------------------
installed_copy("X")
for suffix in (".old", ".part"):
    Path(str(appinstall.installed_copy()) + suffix).write_text("leftover")
launcher.uninstall_launcher(quiet=True)
check("uninstall also removes the kept .old copy and a half-written update", not Path(str(appinstall.installed_copy()) + ".old").exists()
      and not Path(str(appinstall.installed_copy()) + ".part").exists() and not appinstall.installed_copy().exists())
mode = stat.S_IMODE((downloads / NAME).stat().st_mode)
check("the saved file is executable for its owner", mode & 0o100)

t.finish()
