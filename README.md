<div align="center">

<img src="readme_img.png" width="640" alt="Hide.me VPN GUI for the Linux CLI, made by MantaRay2K">

# Hide.me VPN GUI

**A small, unofficial Qt app for the Hide.me Linux CLI program.**
Pick a country, click **Start**. No terminal, no `sudo`. Watch it on an animated globe, and see your address and place on a map.

**Version 2.5** · Developed by **MantaRay2K** with Claude AI assist

<table>
<tr>
<td align="center" valign="top">
<img src="screenshot.png" width="320" alt="Hide.me VPN GUI, compact window, light theme"><br>
<sub><b>Compact window, light theme</b><br>
The country list with Favorites and Recent above it,<br>the connection status, your address and place,<br>and the four buttons.</sub>
</td>
<td align="center" valign="top">
<img src="screenshot-dark.png" width="320" alt="Hide.me VPN GUI, compact window, dark theme"><br>
<sub><b>Compact window, dark theme</b><br>
The same window in dark mode. <i>System</i> follows<br>your desktop, so it switches by itself.</sub>
</td>
</tr>
</table>

<img src="screenshot-full-dark.png" width="660" alt="Hide.me VPN GUI, full window with the globe and the map, dark theme"><br>
<sub><b>Full window, dark theme</b><br>
The compact window on the left. On the right the globe with the arc from your home country to the location you are connected to,<br>
and under it a map of the place you appear to be in (the pictures show made-up example addresses).<br>
The window button next to the search box switches between the two windows.</sub>

</div>

---

## Why

The official Hide.me CLI program for Linux has no GUI. You control it with
`systemctl start hide.me@pl`, `systemctl enable hide.me@pl`, and so on.
This app puts those same commands behind a country list and four buttons.

## Features

- 🌍 **57 countries with flag icons** (images are built in, so they show on any system), sorted by name, with instant search
- 🏙️ **41 city and state servers** in 11 countries (Australia, Canada, US and more): a **+** box on the country opens its cities underneath. The US ones write the state short ("Los Angeles, CA") and the Favorites / Recent chips show short labels ("LA", "NYC")
- 🗺️ **Animated globe** in the full window: an arc flies from your home country to the exit, amber while connecting and green when connected. Drag to turn it, scroll to zoom, click a country to pick it. Two globes: a light **2D software** globe (the default) or a **3D hardware** globe (Qt Quick 3D, with an automatic check and fallback). Colors, markers, zoom and timing can be changed in **Globe Advanced Settings**
- 📍 **Map under the globe** (full window): the place of your address, with the coordinates beside the pin. **Offline** (the default, built in, nothing is downloaded) or **OpenStreetMap** (online; the pieces are kept on your disk and can be made dark to match the globe)
- 🌐 **Your address and place**: under the connection status the IPv4 and IPv6 address, the place with its flag, the provider (ISP) and the coordinates: the exit ones while the VPN is connected, your real ones when it is not. One click copies a value. An eye button hides them, a refresh button asks again, and a warning turns the line amber if the VPN is shown as connected but Hide.me's address check does not agree. The app asks Hide.me's address service only for this, and only when the option is on (Settings > General)
- ⏱️ **Connection timer** next to the status, read from systemd, so closing the window never restarts it
- 🪟 **Two window sizes**: a compact one (500×700) and a full one (1000×700) with the globe and the map, switched with the button next to the search box
- ⚙️ **Settings** (the cog) in four tabs: *General* (language, splash screen, updates, window at start, system tray, auto start), *VPN* (update the location list; the Hide.me CLI program's own options follow at 3.0), *Globe+Map* (globe and map options) and *Installs* (the Hide.me CLI program, installing this app to the system, the custom password message)
- ▶️ **Start / Stop / Enable at boot / Disable at boot**, each one runs the matching `systemctl` command on `hide.me@<code>`. Stop disconnects whatever is connected, no need to select it
- 🔒 **Live status**: a green closed lock and the country's flag when connected, a red open lock when not. A second line shows what *starts at boot* (green dot) or **Disabled** (red ring)
- 🔑 **Graphical password prompt** through polkit (`pkexec`), so you never need a terminal. Optional: [your own message in it](#3-optional-extras-all-in-the-cog--tab-installs) and the password remembered for a few minutes
- ⏳ **Connecting window** with the country flag and a progress ring: it stays open while the command runs, closes by itself when it worked, and stays with the error text when it didn't
- ⭐ **Favorites and Recent**: a ★ on each row (up to 5 favorites) and the 5 countries you connected to last, one click away above the list
- 💬 **Discord and Reddit marks**: tick the countries whose servers work with them while the VPN is on
- 🌗 **Light / Dark / System** appearance, picked with the button next to the search box (your choice is remembered; *System* follows your desktop). The globe stays dark unless you choose the light globe in Globe Advanced Settings
- 🧰 **System tray** (option, off by default): the close button only hides the window; the tray icon (green when connected, red when not) brings it back, and its menu starts, stops or quits
- 🚀 **Auto start at boot** (option, off by default), also **hidden in the system tray**: an entry in your desktop's autostart list, repaired at every start
- 📥 **Install to the system** (AppImage, Settings > Installs): puts Hide.me VPN GUI in your application launcher (Internet section) with a copy in `~/.local/bin`; uninstall asks whether to keep, delete or export your settings
- 🛠️ **Install the Hide.me CLI program with one button** (Settings > Installs): opens a terminal with the install command from Hide.me's website
- 🔁 **One location at a time**: starting a new country stops the old one, because the Hide.me program doesn't run a second tunnel properly
- 🌐 **Languages**: English, Greek and Hungarian, picked in **Settings** (the cog). The whole window, the country names, the password window and the app-menu entry follow your choice instantly, and it is remembered. [Add your own language](#add-your-own-language) with one text file
- 🩺 **Hide.me CLI check**: a line above the lock shows whether the Hide.me CLI program is *Installed* (green) or *Not Installed* (red), and a window tells you what to do if you press Start or Enable without it
- 🔄 **Update list from Hide.me** (Settings > VPN) to refresh the locations online
- 🪵 **Built-in log** that shows the service's last lines when something fails
- 📜 **Log file**: everything the app does (start and close, every option you change, favorites and marks, every start, stop, enable and disable with its country) is written with the exact date and time to `hideme-vpn-gui.log` in the `data_hm_vpn` folder, handy when you report a problem. It never holds an IP address, a provider or a place
- 🖼️ **Splash screen** with an animated loading bar and fade-out (can be switched off in Settings)
- 💼 **Portable**: your settings are saved in the app's own `data_hm_vpn` folder
- ⬆️ **Updates**: click the version number to see if a newer release is out. In the AppImage the **Update now** button downloads it, checks its checksum, tries it and puts it in place, with a progress window you can cancel. Or switch on **Check for updates at start** (off by default) to be told when one exists, or **Auto update** (off by default, installed copy only) to let the app do it silently. GitHub is only contacted when you do one of these
- ℹ️ **About window**: the ⓘ button next to the search box (the full window shows the splash picture under the globe when the map is off)
- 🔗 **Footer links** to the project page and the license
- 📦 **AppImage** with Python and Qt bundled, nothing else to install

## Requirements

- Linux with **systemd** and **polkit** (any desktop that shows a password prompt)
- The official **Hide.me CLI program** for Linux, installed and logged in, so that `hide.me@.service` exists
  (see [the install steps](#2-the-hideme-cli-program-from-the-app) below: one button in Settings > Installs does it)

## Install

Everything can be done with the mouse. The terminal commands are at the end of this part, as a backup.

### 1. Get the app

1. Download the latest `hideme-vpn-gui-<version>-x86_64.AppImage` from the [Releases page](../../releases/latest).
2. Right-click the file, choose **Properties**, open the **Permissions** tab and tick **Is executable**
   (*Allow executing file as program* in GNOME Files).
3. Double-click the file. The app opens.

> Needs glibc 2.34 or newer (any mainstream distro from 2022 on).
> If it doesn't start, your system may be missing FUSE 2 (see the terminal commands below).

The AppImage is **portable**: its settings live in a `data_hm_vpn` folder next to the file.

### 2. The Hide.me CLI program (from the app)

This app only controls the official Hide.me CLI program, so it has to be installed and logged in.
The line **Hide.me CLI:** above the lock says *Installed* (green) or *Not Installed* (red).
If it is missing, press the **cog** → tab **Installs** → **Install the Hide.me CLI program**. A terminal opens and runs the installer from
[hide.me/en/software/linux](https://hide.me/en/software/linux); type your password and your Hide.me login there (that can only be typed in a terminal).
Close the terminal when it is done and the line turns green.

### 3. Optional extras (all in the cog → tab **Installs**)

- **Install Hide.me VPN GUI to the system**: adds it to your application menu (Internet section), with a copy in `~/.local/bin` that has its own settings
  and is the only one that can update itself without asking (**Auto update**). The file you downloaded is not changed. **Uninstall ...** in the same place takes it away again and asks whether to keep, delete or export your settings.
- **Install custom password message**: the password window shows the app's own message (instead of "/bin/sh wants to run as root") and remembers your
  password for a few minutes. One click, with your password. The same button updates or removes it. Desktops that show a policy's icon show the app icon too; KDE always shows its own lock icon.
  The helper (`/usr/libexec/hideme-vpn-gui-helper`) can only start, stop, enable and disable Hide.me locations, and refuses anything else. The app only uses it while it is installed unchanged.
- **Update Hide.me VPN GUI**: click the version number in the window. In the AppImage the **Update now** button downloads the new version, checks it and puts it in place
  (a downloaded file gets the new version saved next to it and stays as it is).

### The terminal way (backup, or last resort)

If a button does not work for you, the same things can be done with commands.

**Hide.me CLI program.** Run it from an empty folder (it unpacks into the current one, for example `mkdir hideme-cli && cd hideme-cli` first). The command from
[hide.me/en/software/linux](https://hide.me/en/software/linux) downloads the latest version and runs its installer:

```bash
curl -L https://hide.me/download/linux-amd64 | tar -xz && sudo ./install.sh
```

The installer asks for your Hide.me login and sets up the `hide.me@.service` systemd service. The program's source and more details are on
[GitHub](https://github.com/eventure/hide.client.linux). If its install steps differ from the website, follow the website.

**This app:**

```bash
chmod +x hideme-vpn-gui-2.5-x86_64.AppImage
./hideme-vpn-gui-2.5-x86_64.AppImage                  # run it
./hideme-vpn-gui-2.5-x86_64.AppImage --install        # add it to your app menu (Install to the system)
./hideme-vpn-gui-2.5-x86_64.AppImage --uninstall      # take it away again
```

On a system without FUSE 2 (Fedora/Nobara: `sudo dnf install fuse-libs`) run it with `--appimage-extract-and-run`.
`--version` prints the version; `--hidden` starts it without a window when the tray option is on.

**Custom password message:**

```bash
sudo ./hideme-vpn-gui-2.5-x86_64.AppImage --install-polkit     # or: sudo python3 hideme-vpn-gui.py --install-polkit
sudo ./hideme-vpn-gui-2.5-x86_64.AppImage --uninstall-polkit   # take it away again
```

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

### Settings

Theme, language, the Settings switches (splash screen, updates, window at start, tray, auto start, IP block, map), the globe options, favorites and marks, and the updated location list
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

The result lands in `dist/hideme-vpn-gui-<version>-x86_64.AppImage`, with a `.sha256` file next to it (the checksum file that goes into the GitHub release, so the update feature can check the download).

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

See [`CHANGELOG.md`](CHANGELOG.md). **2.5** is the current release (it also holds the internal builds 2.1 to 2.4).

## Roadmap

The ideas and to-dos, with the version each one was added in, are in [`roadmap.md`](roadmap.md).

## Credits

Developed by **MantaRay2K** with Claude AI assist.

Flag artwork: [flag-icons](https://github.com/lipis/flag-icons) by Panayiotis Lipiridis, MIT License (see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md)).
Discord and Reddit outlines: [Simple Icons](https://simpleicons.org), CC0 1.0.
Globe map data (and the built-in offline map): [Natural Earth](https://www.naturalearthdata.com) (public domain), with thanks to its makers.
Online map (optional, Settings > Globe+Map): map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL); the app follows the tile usage policy (own User-Agent, at most 2 connections, a small local cache) and shows the credit link on the map.

## Disclaimer

This is an independent community project. It is **not affiliated with or endorsed by Hide.me**
or its operator. "Hide.me" is a trademark of its respective owner. Discord and Reddit are trademarks of their
respective owners too; this app is not affiliated with or endorsed by them, and their marks in the country list are only labels.

## License

Released under the **GNU GPL v3** (see [`LICENSE`](LICENSE)). The app uses PyQt6, which is
GPL-licensed, so the app and its AppImage are distributed under the same terms.
