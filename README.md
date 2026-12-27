<div align="center">

<img src="readme_img.png" width="640" alt="hide.me VPN GUI for the Linux CLI, made by MantaRay2K">

# hide.me VPN GUI

**A small, unofficial Qt app for the hide.me Linux CLI program.**
Pick a country, click **Start**. No terminal, no `sudo`. Watch it on an animated globe.

**Version 2.0** · Created and developed by **MantaRay2K** with Claude AI assist

<table>
<tr>
<td align="center" valign="top">
<img src="screenshot.png" width="320" alt="hide.me VPN GUI, compact window, light theme"><br>
<sub><b>Compact window, light theme</b><br>
The country list with Favorites and Recent above it,<br>the connection status and the four buttons.</sub>
</td>
<td align="center" valign="top">
<img src="screenshot-dark.png" width="320" alt="hide.me VPN GUI, compact window, dark theme"><br>
<sub><b>Compact window, dark theme</b><br>
The same window in dark mode. <i>System</i> follows<br>your desktop, so it switches by itself.</sub>
</td>
</tr>
</table>

<img src="screenshot-full-dark.png" width="660" alt="hide.me VPN GUI, full window with the globe, dark theme"><br>
<sub><b>Full window, dark theme</b><br>
The compact window on the left, and on the right the globe with the arc from your home country to the location you are connected to.<br>
The window button next to the search box switches between the two.</sub>

</div>

---

## Why

The official hide.me CLI program for Linux has no GUI. You control it with
`systemctl start hide.me@pl`, `systemctl enable hide.me@pl`, and so on.
This app puts those same commands behind a country list and four buttons.

## Features

- 🌍 **57 countries with flag icons** (images are built in, so they show on any system), sorted by name, with instant search
- 🏙️ **41 city and state servers** in 11 countries (Australia, Canada, US and more): a **+** box on the country opens its cities underneath
- 🗺️ **Animated globe** in the full window: an arc flies from your home country to the exit, amber while connecting and green when connected. Drag to turn it, scroll to zoom, click a country to pick it. Two globes: a light **2D software** globe (the default) or a **3D hardware** globe (Qt Quick 3D, with an automatic check and fallback). Colors, markers, zoom and timing can be changed in **Globe Advanced Settings**
- 🪟 **Two window sizes**: a compact one (500×700) and a full one (1000×700) with the globe, switched with the button next to the search box
- ⚙️ **Settings** (the cog): language, splash screen, update check, which window opens at start, the custom password message and the globe options
- ▶️ **Start / Stop / Enable at boot / Disable at boot**, each one runs the matching `systemctl` command on `hide.me@<code>`. Stop disconnects whatever is connected, no need to select it
- 🔒 **Live status**: a green closed lock and the country's flag when connected, a red open lock when not. A second line shows what *starts at boot* (green dot) or **Disabled** (red ring)
- 🔑 **Graphical password prompt** through polkit (`pkexec`), so you never need a terminal. Optional: [your own message in it](#custom-password-message-optional) and the password remembered for a few minutes
- ⏳ **Connecting window** with the country flag and a progress ring: it stays open while the command runs, closes by itself when it worked, and stays with the error text when it didn't
- ⭐ **Favorites and Recent**: a ★ on each row (up to 5 favorites) and the 5 countries you connected to last, one click away above the list
- 💬 **Discord and Reddit marks**: tick the countries whose servers work with them while the VPN is on
- 🌗 **Light / Dark / System** appearance, picked with the button next to the search box (your choice is remembered; *System* follows your desktop). The globe stays dark unless you choose the light globe in Globe Advanced Settings
- 🔁 **One location at a time**: starting a new country stops the old one, because the hide.me program doesn't run a second tunnel properly
- 🌐 **Languages**: English, Greek and Hungarian, picked in **Settings** (the cog). The whole window, the country names, the password window and the app-menu entry follow your choice instantly, and it is remembered. [Add your own language](#add-your-own-language) with one text file
- 🩺 **hide.me CLI check**: a line above the lock shows whether the hide.me CLI program is *Installed* (green) or *Not Installed* (red), and a window tells you what to do if you press Start or Enable without it
- 🔄 **Update list from hide.me** to refresh the locations online
- 🪵 **Built-in log** that shows the service's last lines when something fails
- 📜 **Log file**: everything the app does (start and close, every option you change, favorites and marks, every start, stop, enable and disable with its country) is written with the exact date and time to `hideme-vpn-gui.log` in the `data_hm_vpn` folder, handy when you report a problem
- 🖼️ **Splash screen** with an animated loading bar and fade-out (can be switched off in Settings)
- 💼 **Portable**: your settings are saved in the app's own `data_hm_vpn` folder
- ⬆️ **Update check**: click the version number to see if a newer release is out, or switch on **Check for updates at start** in Settings (off by default) to be told when one exists. GitHub is only contacted when you do one of these
- ℹ️ **About window**: the ⓘ button next to the search box (the full window shows the splash picture under the globe)
- 🔗 **Footer links** to the project page and the license
- 📦 **AppImage** with Python and Qt bundled, nothing else to install

## Requirements

- Linux with **systemd** and **polkit** (any desktop that shows a password prompt)
- The official **hide.me CLI program** for Linux, installed and logged in, so that `hide.me@.service` exists
  (see [the first install step](#1-the-hideme-cli-program) below)

## Install

### 1. The hide.me CLI program

This app only controls the official hide.me CLI program, so install that first. The command from
[hide.me/en/software/linux](https://hide.me/en/software/linux) downloads the latest version and runs its installer:

```bash
curl -L https://hide.me/download/linux-amd64 | tar -xz && sudo ./install.sh
```

It unpacks into the current folder, so run it from an empty one (for example `mkdir hideme-cli && cd hideme-cli` first).
The installer asks for your hide.me login and sets up the `hide.me@.service` systemd service.

The program's source and more details are on [GitHub](https://github.com/eventure/hide.client.linux).
If its install steps differ from the website, follow the website.

### 2. This app

#### AppImage (easiest)

Download the latest `hideme-vpn-gui-<version>-x86_64.AppImage` from the [Releases page](../../releases/latest), then:

```bash
chmod +x hideme-vpn-gui-2.0-x86_64.AppImage
./hideme-vpn-gui-2.0-x86_64.AppImage              # run it
./hideme-vpn-gui-2.0-x86_64.AppImage --install    # optional: add it to your app menu
```

Prefer the mouse? Right-click the file, choose **Properties**, open the **Permissions** tab and tick **Is executable**
(*Allow executing file as program* in GNOME Files). Then double-click the file to run it.

> Needs glibc 2.34 or newer (any mainstream distro from 2022 on).
>
> If it doesn't start, your system may be missing FUSE 2.
> On Fedora/Nobara: `sudo dnf install fuse-libs`, or run it with `--appimage-extract-and-run`.

#### From source

```bash
sudo dnf install python3-pyqt6        # Fedora / Nobara
# sudo apt install python3-pyqt6      # Debian / Ubuntu
# sudo pacman -S python-pyqt6         # Arch

python3 hideme-vpn-gui.py             # keep the data_hm_vpn folder next to it
python3 hideme-vpn-gui.py --install   # optional: add it to your app menu
python3 hideme-vpn-gui.py --version
```

Remove it again with `--uninstall` (this also deletes the installed copy's settings).

### Custom password message (optional)

By default the password window only says that `/bin/sh` wants to run as root. You can install a small helper and a polkit policy
once, so the window shows its own message and the password is remembered for a few minutes:

```bash
sudo ./hideme-vpn-gui-2.0-x86_64.AppImage --install-polkit     # or: sudo python3 hideme-vpn-gui.py --install-polkit
sudo ./hideme-vpn-gui-2.0-x86_64.AppImage --uninstall-polkit   # take it away again
```

Or click **Install custom password message** in the Settings window (cog button); that one time still uses the standard window.
The helper (`/usr/libexec/hideme-vpn-gui-helper`) can only start, stop, enable and disable hide.me locations, and refuses anything else.
The app only uses it while it is installed unchanged. Desktops that show a policy's icon show the app icon too; KDE always shows its own lock icon.

### Settings

Theme, language, the Settings switches (splash screen, update check, window at start), the globe options, favorites and marks, and the updated location list
are saved in `data_hm_vpn/`, next to the app, so they travel with it. For the AppImage that folder is created next to
the `.AppImage` file. If it can't be written to, `~/.config/hideme-vpn-gui/` is used.

The log file `hideme-vpn-gui.log` is in the same folder. When it reaches 1 MB it is renamed to `hideme-vpn-gui.log.1`
(then `.2`, `.3`) and the oldest one is deleted, so it never grows without end. It stays on your computer; nothing is sent anywhere.

### Add your own language

Every language is one plain text file. Copy `data_hm_vpn/locale/en.txt` to `<code>.txt` (for example `de.txt`),
change the first line (`_name = Deutsch`) and translate the texts after the `=` signs. Put the file in the folder `data_hm_vpn/locale/`
(for the AppImage that is the `data_hm_vpn` folder next to the `.AppImage` file; create the `locale` folder if it is not there)
and restart: the language shows up in the language list in Settings.
Anything you leave out is shown in English. If you like, send the file to the project so everyone can use it.

### Build the AppImage yourself

```bash
bash packaging/build-appimage.sh      # needs python3 (with venv), curl and internet
```

The result lands in `dist/hideme-vpn-gui-<version>-x86_64.AppImage`.

### Run the tests

```bash
bash tests/run_tests.sh      # headless; uses fake systemctl/pkexec, so it never touches your system
```

See [`tests/README.md`](tests/README.md) for what is covered.

## How it works

| Button | Runs (as root, via polkit) |
|---|---|
| **Start** | `systemctl start hide.me@<code>`, after stopping any other location |
| **Stop** | `systemctl stop` for whatever is connected (no need to select it) |
| **Enable at boot** | `systemctl enable hide.me@<code>`, after disabling any other location |
| **Disable at boot** | `systemctl disable` for whatever starts at boot (no need to select it) |

The tooltip on each button shows the exact command. Status is read without
elevated rights from `systemctl list-units` and the unit symlinks in
`/etc/systemd/system`, and refreshes every few seconds, so changes you make
from a terminal show up too.

## Good to know

- **Free account?** Only a handful of locations work on the free plan. The rest will fail to connect.
- **Country codes** follow ISO two-letter codes, except `uk` for the United Kingdom. If a code doesn't connect, the log shows why. Please open an issue.
- **Look:** the AppImage bundles its own Qt, so it uses the neutral *Fusion* style (light or dark, see the appearance button). Run from source with your system PyQt6 to get your desktop's native theme, for example Breeze on KDE Plasma. There, *System* keeps the native look, while *Light* and *Dark* switch to Fusion.
- Built for **Nobara (Fedora) with KDE Plasma**. It should work on any systemd distro. Feedback and bug reports are welcome.

## Versions

See [`CHANGELOG.md`](CHANGELOG.md). **2.0** is the current release.

## Roadmap

The ideas and to-dos, with the version each one was added in, are in [`roadmap.md`](roadmap.md).

## Credits

Created and developed by **MantaRay2K** with Claude AI assist.

Flag artwork: [flag-icons](https://github.com/lipis/flag-icons) by Panayiotis Lipiridis, MIT License (see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md)).
Discord and Reddit outlines: [Simple Icons](https://simpleicons.org), CC0 1.0.
Globe map data: [Natural Earth](https://www.naturalearthdata.com) (public domain), with thanks to its makers.

## Disclaimer

This is an independent community project. It is **not affiliated with or endorsed by hide.me**
or its operator. "hide.me" is a trademark of its respective owner. Discord and Reddit are trademarks of their
respective owners too; this app is not affiliated with or endorsed by them, and their marks in the country list are only labels.

## License

Released under the **GNU GPL v3** (see [`LICENSE`](LICENSE)). The app uses PyQt6, which is
GPL-licensed, so the app and its AppImage are distributed under the same terms.
