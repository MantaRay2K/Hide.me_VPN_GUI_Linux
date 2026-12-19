"""Command line: --version, --install, --uninstall (source mode and AppImage mode)."""
import os
import re
import subprocess
import sys
from pathlib import Path

import common as t
from common import check

home = Path(os.environ["HOME"])
src = (t.SCRIPT.parent / "data_hm_vpn" / "config.py").read_text(encoding="utf-8")  # the version lives in config.py
version = re.search(r'^__version__ = "([^"]+)"', src, re.M).group(1)


def run(*args, extra_env=None):
    env = {k: v for k, v in os.environ.items() if k != "APPIMAGE"}
    env.update(extra_env or {})
    return subprocess.run([sys.executable, str(t.SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)


r = run("--version")
check("--version prints the version", r.stdout.strip() == f"hide.me VPN GUI {version}", r.stdout + r.stderr)

desktop = home / ".local/share/applications/hideme-vpn-gui.desktop"
r = run("--install")
check("--install succeeds", r.returncode == 0, r.stderr)
launcher = home / ".local/bin/hideme-vpn-gui"
check("script copied and executable", launcher.exists() and os.access(launcher, os.X_OK))
text = desktop.read_text() if desktop.exists() else ""
check("menu entry written", "Name=hide.me VPN" in text and f'Exec="{launcher}"' in text, text)
icon = home / ".local/share/icons/hicolor/256x256/apps/hideme-vpn-gui.png"
if (t.SCRIPT.parent / "data_hm_vpn/images/app_icon.png").exists():
    check("icon installed and used", icon.exists() and "Icon=hideme-vpn-gui" in text)
r = run("--uninstall")
check("--uninstall removes everything", not launcher.exists() and not desktop.exists() and not icon.exists(), r.stderr)

fake = home / "Downloads/fake.AppImage"
fake.parent.mkdir(parents=True, exist_ok=True)
fake.write_text("#!/bin/sh\n")
run("--install", extra_env={"APPIMAGE": str(fake)})
target = home / ".local/bin/hideme-vpn-gui.AppImage"
check("AppImage mode copies the AppImage itself", target.exists() and os.access(target, os.X_OK))
check("... and points the menu entry at it", f'Exec="{target}"' in (desktop.read_text() if desktop.exists() else ""))
run("--uninstall")
check("uninstall removes the AppImage copy too", not target.exists())

# --install must not carry the user's own files along (settings, locations, favorites/marks)
import shutil
import tempfile
copy = Path(tempfile.mkdtemp(prefix="hm-copy-")) / "app"
shutil.copytree(t.SCRIPT.parent, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "tests", "packaging", "*.png"))
for name in ("settings.ini", "locations.json", "marks.json", "hideme-vpn-gui.log", "hideme-vpn-gui.log.1"):
    (copy / "data_hm_vpn" / name).write_text("{}")
r = subprocess.run([sys.executable, str(copy / "hideme-vpn-gui.py"), "--install"], capture_output=True, text=True,
                   env={k: v for k, v in os.environ.items() if k != "APPIMAGE"}, timeout=30)
lib = home / ".local/share/hideme-vpn-gui/data_hm_vpn"
check("--install copies the program files", r.returncode == 0 and (lib / "config.py").exists(), r.stderr)
check("--install leaves settings.ini, locations.json, marks.json and the log file behind",
      not any((lib / n).exists() for n in ("settings.ini", "locations.json", "marks.json", "hideme-vpn-gui.log", "hideme-vpn-gui.log.1")))
run("--uninstall")

# an AppImage is portable: its data_hm_vpn folder is always next to the .AppImage file, also after --install
sys.path.insert(0, str(t.SCRIPT.parent))
from data_hm_vpn import config  # noqa: E402
old_env = {k: os.environ.get(k) for k in ("APPIMAGE", "APPDIR")}
for place in (home / "Downloads", home / ".local/bin"):
    os.environ["APPIMAGE"], os.environ["APPDIR"] = str(place / "x.AppImage"), str(config.SCRIPT_DIR)
    check(f"AppImage in {place.relative_to(home)}: settings go next to it", config.user_dir() == place / "data_hm_vpn", config.user_dir())
for k, v in old_env.items():
    os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
t.finish()
