"""The update engine (2.5): fetch the newest AppImage from the GitHub release, check it, put it in place. No Qt here.

The address of the new version comes from the tag of the newest release (updatecheck.ReleaseCheck reads it from the /releases/latest
redirect; no API). The release holds the AppImage and its `.sha256` file (the output of `sha256sum`). The steps, in this order, each
one only when the one before it worked:

  1. download the `.sha256` file and the AppImage (as `<name>.part`, in the folder where the new file will live: same disk);
  2. the AppImage's sha256 must be the one in the `.sha256` file (a broken or cut-off download);
  3. run the new file once with `--version`: it must start and say the version of the release;
  4. put it in place:
     - the installed copy (`~/.local/bin/hideme-vpn-gui.AppImage`): replaced in one step (`os.replace`, so there is never a moment
       without a file; the copy that is running keeps working), the old one is kept as `<name>.old` for one round;
     - a portable file: the new version is saved next to it under its new versioned name (`data_hm_vpn`, the settings, is the same
       folder, so they carry on); the old file is left alone.
A failed or cancelled update removes its `.part` file and changes nothing else.

Test hook: with the environment variable `HIDEME_UPDATE_TEST_DIR` set to a folder, the check and the download use that folder as
the "release" (`latest.txt` holds the tag, e.g. `v2.5`; the files have their release names) and never the network.
"""
import hashlib
import os
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from data_hm_vpn import appinstall, config, launcher
from data_hm_vpn.config import APP_ID, REPO_URL, __version__

TEST_ENV = "HIDEME_UPDATE_TEST_DIR"
CHUNK = 64 * 1024
NET_TIMEOUT = 20          # seconds without data before a download gives up
RUN_TIMEOUT = 60          # seconds the new file has to answer --version (a first start of an AppImage can be slow)

# How much of the progress bar each step is worth (the download is the long one).
DOWNLOAD_SHARE, CHECK_SHARE, RUN_SHARE = 0.80, 0.85, 0.97


_updated = None        # (version tuple, "installed" or "portable", new file) of the last update this run did, or None


def updated_to():
    """What an update of this run already put in place (the running program is still the old version), or None."""
    return _updated


class UpdateError(Exception):
    """The update could not be done; the text says why (English: it goes to the log)."""


class Cancelled(Exception):
    """The user cancelled."""


class Cancel:
    """A flag the window sets from its thread and the engine looks at between the steps."""

    def __init__(self):
        self.flag = False

    def set(self):
        self.flag = True

    def is_set(self):
        return self.flag


def version_tuple(text):
    """'v1.10' -> (1, 10); () if there is no number in it."""
    m = re.search(r"\d+(?:\.\d+)*", text or "")
    return tuple(int(n) for n in m.group(0).split(".")) if m else ()


def version_text(tag):
    """'v2.5' -> '2.5'."""
    return ".".join(map(str, version_tuple(tag)))


def test_dir():
    """The folder of the fake release (the test hook), or None."""
    folder = os.environ.get(TEST_ENV)
    return Path(folder) if folder else None


def test_tag():
    """The tag in the fake release's `latest.txt`; OSError when the folder has none."""
    return (test_dir() / "latest.txt").read_text().strip()


def asset_name(version):
    return f"{APP_ID}-{version}-x86_64.AppImage"


def source_of(tag, name):
    """Where file `name` of the release `tag` comes from: a Path (the fake release) or an https address."""
    folder = test_dir()
    return folder / name if folder else f"{REPO_URL}/releases/download/{tag}/{name}"


def can_update():
    """Only an AppImage updates itself (a script is updated with git or a new download)."""
    return appinstall.running_appimage() is not None


def plan(tag):
    """Where the new file goes and what kind of update this is: (path, "installed" or "portable")."""
    running = appinstall.running_appimage()
    if running is None:
        raise UpdateError("this is not an AppImage")
    if appinstall.running_installed_copy():
        return appinstall.installed_copy(), "installed"
    return running.resolve().parent / asset_name(version_text(tag)), "portable"


def open_source(source):
    """(stream, size) of a Path or an https address; size 0 when it is not known."""
    if isinstance(source, Path):
        return open(source, "rb"), source.stat().st_size
    if not source.startswith("https://"):
        raise UpdateError("only secure (https) addresses are used")
    request = urllib.request.Request(source, headers={"User-Agent": APP_ID})
    stream = urllib.request.urlopen(request, timeout=NET_TIMEOUT)
    return stream, int(stream.headers.get("Content-Length") or 0)


def read_digest(source):
    """The sha256 (64 hex letters) in a `.sha256` file; UpdateError when there is none."""
    stream, _size = open_source(source)
    with stream:
        text = stream.read(4096).decode("utf-8", "replace")
    m = re.match(r"\s*([0-9a-fA-F]{64})(?![0-9a-fA-F])", text)
    if not m:
        raise UpdateError("the .sha256 file of the release has no checksum in it")
    return m.group(1).lower()


def download(source, destination, cancel, progress=None):
    """Copy `source` to the file `destination`; progress(done, total) after every piece. Returns the sha256 of what was copied."""
    digest = hashlib.sha256()
    done = 0
    stream, total = open_source(source)
    with stream, open(destination, "wb") as out:
        while True:
            if cancel.is_set():
                raise Cancelled()
            block = stream.read(CHUNK)
            if not block:
                break
            out.write(block)
            digest.update(block)
            done += len(block)
            if progress:
                progress(done, total)
    if total and done != total:
        raise UpdateError(f"the download stopped early ({done} of {total} bytes)")
    return digest.hexdigest()


def run_env():
    """The environment for the new file: the one of a normal start (nothing of this running AppImage, nothing from the tests)."""
    env = launcher.clean_env()
    for key in ("APPDIR", "APPIMAGE", "ARGV0", "OWD", config.GLOBE_PROBE_ENV, TEST_ENV):
        env.pop(key, None)
    return env


def check_runs(path, version, cancel):
    """Start the new file once with --version: it must say `version` as the last word."""
    try:
        proc = subprocess.Popen([str(path), "--version"], env=run_env(), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except OSError as exc:
        raise UpdateError(f"the new file does not start ({exc})")
    end = time.monotonic() + RUN_TIMEOUT
    while True:
        try:
            out, _ = proc.communicate(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if cancel.is_set() or time.monotonic() > end:
                proc.kill()
                proc.communicate()
                if cancel.is_set():
                    raise Cancelled()
                raise UpdateError("the new file does not answer --version")
    words = out.split()
    if proc.returncode != 0 or not words or words[-1] != version:
        raise UpdateError(f"the new file says '{(out.strip() or 'nothing')[:60]}', not version {version}")


def put_in_place(part, final, keep_old):
    """Move the finished `part` to `final` in one step. keep_old: the file that is replaced stays as `<name>.old` (a hard link, no
    second copy of 57 MB; a real copy when the disk cannot link)."""
    if keep_old and final.is_file():
        old = final.with_name(final.name + ".old")
        old.unlink(missing_ok=True)
        try:
            os.link(final, old)
        except OSError:
            shutil.copy2(final, old)
    os.replace(part, final)


def run_update(tag, cancel, progress=None):
    """The whole update. progress(fraction 0..1, step) with step "download", "check", "run" or "install".
    Returns (the path of the new file, "installed" or "portable"). Raises UpdateError or Cancelled; nothing is changed then."""
    version = version_text(tag)
    if not version or version_tuple(version) <= version_tuple(__version__):
        raise UpdateError(f"v{version or '?'} is not newer than v{__version__}")
    final, kind = plan(tag)
    final.parent.mkdir(parents=True, exist_ok=True)
    part = final.with_name(final.name + ".part")
    name = asset_name(version)
    say = progress or (lambda fraction, step: None)
    try:
        say(0.0, "download")
        expected = read_digest(source_of(tag, name + ".sha256"))
        found = download(source_of(tag, name), part, cancel,
                         lambda done, total: say(DOWNLOAD_SHARE * (done / total if total else 0.0), "download"))
        say(DOWNLOAD_SHARE, "check")
        if found != expected:
            raise UpdateError("the checksum of the download is wrong")
        part.chmod(0o755)
        say(CHECK_SHARE, "run")
        check_runs(part, version, cancel)
        say(RUN_SHARE, "install")
        if cancel.is_set():
            raise Cancelled()
        put_in_place(part, final, keep_old=(kind == "installed"))
        say(1.0, "install")
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    global _updated
    _updated = (version_tuple(version), kind, final)
    return final, kind
