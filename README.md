<div align="center">

<img src="hideme-vpn-gui.png" width="640" alt="hide.me VPN GUI icon">

# Hide.me VPN GUI for Linux

**A small, unofficial Qt app for the hide.me Linux CLI client.**
Pick a country, click **Start**. No terminal, no `sudo`.

<img src="screenshot.png" width="320" alt="hide.me VPN GUI, light theme">
&nbsp;&nbsp;
<img src="screenshot-dark.png" width="320" alt="hide.me VPN GUI, dark theme">

</div>

---

## Why

The official hide.me client for Linux has no GUI. You control it with
`systemctl start hide.me@pl`, `systemctl enable hide.me@pl`, and so on.
This app puts those same commands behind a country list and four buttons.

## Features

- 🌍 **57 countries with flag icons** (images are built in, so they show on any system), sorted by name, with instant search
- ▶️ **Start / Stop / Enable at boot / Disable at boot**, each one runs the matching `systemctl` command on `hide.me@<code>`
- 🟢 **Live status**: the list shows which location is *connected* and which *starts at boot*
- 🔒 **Graphical password prompt** through polkit (`pkexec`), so you never need a terminal
- 🌗 **Light / Dark / System** appearance, picked with the button next to the search box (your choice is remembered; *System* follows your desktop)
- 🔁 **One location at a time** (optional): starting a new country stops the old one, so two tunnels never fight
- 🔄 **Update list from hide.me** to refresh the locations online
- 🪵 **Built-in log** that shows the service's last lines when something fails
- 📦 **AppImage** or **Flatpak**, with Python and Qt bundled, nothing else to install

## Requirements

- Linux with **systemd** and **polkit** (any desktop that shows a password prompt)
- The official **hide.me CLI client**, installed and logged in, so that `hide.me@.service` exists:
  [github.com/eventure/hide.client.linux](https://github.com/eventure/hide.client.linux)

## Install

### AppImage (easiest)

Download the latest `hideme-vpn-gui-x86_64.AppImage` from the [Releases page](../../releases/latest), then:

```bash
chmod +x hideme-vpn-gui-x86_64.AppImage
./hideme-vpn-gui-x86_64.AppImage              # run it
./hideme-vpn-gui-x86_64.AppImage --install    # optional: add it to your app menu
```

> Needs glibc 2.34 or newer (any mainstream distro from 2022 on).
>
> If it doesn't start, your system may be missing FUSE 2.
> On Fedora/Nobara: `sudo dnf install fuse-libs`, or run it with `--appimage-extract-and-run`.

### Flatpak

The Flatpak is built from the files in [`flatpak/`](flatpak/). Build and install it for your user:

```bash
sudo dnf install flatpak-builder       # Fedora / Nobara (Debian/Ubuntu: sudo apt install flatpak-builder)
flatpak install flathub org.freedesktop.Platform//25.08 org.freedesktop.Sdk//25.08

cd flatpak
flatpak-builder --user --install --force-clean build-dir io.github.hidemevpngui.HideMeVpnGui.yml
flatpak run io.github.hidemevpngui.HideMeVpnGui
```

To make a single `.flatpak` file you can share (for example as a release download):

```bash
flatpak-builder --repo=repo --force-clean build-dir io.github.hidemevpngui.HideMeVpnGui.yml
flatpak build-bundle repo hideme-vpn-gui.flatpak io.github.hidemevpngui.HideMeVpnGui
flatpak install --user hideme-vpn-gui.flatpak
```

> **About the sandbox:** this app has to control the *host's* `systemd` and `polkit`, which a Flatpak
> sandbox can't reach. The Flatpak therefore uses `flatpak-spawn --host`
> (permission `org.freedesktop.Flatpak`), which effectively lifts the sandbox. It is fine for your own
> machine, but it means this build isn't suitable for Flathub. The AppImage or running from source
> behave the same way, just without the Flatpak packaging.

### From source

```bash
sudo dnf install python3-pyqt6        # Fedora / Nobara
# sudo apt install python3-pyqt6      # Debian / Ubuntu
# sudo pacman -S python-pyqt6         # Arch

python3 hideme-vpn-gui.py
python3 hideme-vpn-gui.py --install   # optional: add it to your app menu
```

Remove the menu entry again with `--uninstall`.

## How it works

| Button | Runs (as root, via polkit) |
|---|---|
| **Start** | `systemctl start hide.me@<code>` |
| **Stop** | `systemctl stop hide.me@<code>` |
| **Enable at boot** | `systemctl enable hide.me@<code>` |
| **Disable at boot** | `systemctl disable hide.me@<code>` |

The tooltip on each button shows the exact command. Status is read without
elevated rights from `systemctl list-units` and the unit symlinks in
`/etc/systemd/system`, and refreshes every few seconds, so changes you make
from a terminal show up too.

## Good to know

- **Free account?** Only a handful of locations work on the free plan. The rest will fail to connect.
- **Country codes** follow ISO two-letter codes, except `uk` for the United Kingdom. If a code doesn't connect, the log shows why. Please open an issue.
- **Look:** the AppImage and Flatpak bundle their own Qt, so they use the neutral *Fusion* style (light or dark, see the appearance button). Run from source with your system PyQt6 to get your desktop's native theme, for example Breeze on KDE Plasma. There, *System* keeps the native look, while *Light* and *Dark* switch to Fusion.
- Built for **Nobara (Fedora) with KDE Plasma**. It should work on any systemd distro. Feedback and bug reports are welcome.

## Ideas

- [ ] Animated globe that shows the exit location
- [ ] Optional theme inspired by the hide.me desktop app
- [ ] System tray / Plasma widget
- [ ] Favorite locations

## Disclaimer

This is an independent community project. It is **not affiliated with or endorsed by hide.me**
or its operator. "hide.me" is a trademark of its respective owner.

## Credits

Flag artwork: [flag-icons](https://github.com/lipis/flag-icons) by Panayiotis Lipiridis, MIT License (see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md)).

## License

Released under the **GNU GPL v3** (see [`LICENSE`](LICENSE)). The app uses PyQt6, which is
GPL-licensed, so the app and its AppImage are distributed under the same terms.
