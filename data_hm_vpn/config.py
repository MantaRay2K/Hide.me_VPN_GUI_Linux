"""Shared constants and folders. No Qt in here, so the command-line parts can use it too."""
import os
from pathlib import Path

__version__ = "2.5"   # the one place to raise at a release
GLOBE_PROBE_ENV = "HIDEME_GLOBE_PROBE"   # set to 1 for the 3D check's second process (see globeprobe.py): the program then only does the check
APP_ID = "hideme-vpn-gui"
APP_TITLE = "hide.me VPN GUI"
CREDIT = "Created and developed by MantaRay2K with Claude AI assist"
LICENSE_NAME = "GPL-3.0"
AUTHOR = "MantaRay2K"                           # linked to the repository in the footer
REPO_URL = "https://github.com/MantaRay2K/Hide.me_VPN_GUI_Linux"
RELEASES_URL = REPO_URL + "/releases"           # "Go to Releases" in the update window
LATEST_URL = RELEASES_URL + "/latest"           # redirects to the newest release (no API limit)
LICENSE_URL = REPO_URL + "/blob/main/LICENSE"   # opened by the license in the footer
IP_V4_URL = "https://v4.myipstack.com/"          # hide.me's address service (the one its IP check page uses): the plain text answer is only
IP_V6_URL = "https://v6.myipstack.com/"          # the public address: IPv4 only on the first name, IPv6 only on the second
OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"   # the online map under the globe (2.4): OpenStreetMap map pieces
OSM_COPYRIGHT_URL = "https://www.openstreetmap.org/copyright"
IP_PLACE_URL = "https://hide.me/api/ip"            # hide.me's address API: the place (JSON) of the address that asks, with or without the VPN
UNIT_DIR = Path("/etc/systemd/system")
SCRIPT_DIR = Path(__file__).resolve().parent.parent  # the folder with hideme-vpn-gui.py and data_hm_vpn/
SCRIPT_FILE = SCRIPT_DIR / "hideme-vpn-gui.py"       # resolve: --install links to us
DATA_DIR = SCRIPT_DIR / "data_hm_vpn"
IMAGES_DIR = DATA_DIR / "images"


def user_dir():
    """Where settings are saved. Portable: data_hm_vpn/ travels with the app.

    An AppImage is read-only inside, so there the folder sits next to the
    .AppImage file (always, also after --install: it stays portable).
    If neither can be written, ~/.config is used instead."""
    folder = DATA_DIR
    appimage, appdir = os.environ.get("APPIMAGE"), os.environ.get("APPDIR")
    if appimage and appdir and SCRIPT_DIR.is_relative_to(Path(appdir).resolve()):
        base = Path(appimage).resolve().parent
        folder = base / DATA_DIR.name
    probe = folder
    while not probe.exists():
        probe = probe.parent
    if os.access(probe, os.W_OK):
        return folder
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_ID


USER_DIR = user_dir()
CACHE_FILE = USER_DIR / "locations.json"
API_URL = "https://api.hide.me/v1/network/free/en"
ICON_FILE = IMAGES_DIR / "app_icon.png"
SPLASH_FILE = IMAGES_DIR / "splash.png"
BAR_FILE = IMAGES_DIR / "loading_bar.png"
SPLASH_MS = 3000       # the loading bar fills in this time
FADE_MS = 1000         # then the splash screen fades out
SPLASH_WIDTH = 640     # on-screen width; the height follows the picture
