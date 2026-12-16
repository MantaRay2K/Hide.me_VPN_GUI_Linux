# Changelog

## 1.3 (2026-12-16)

- Favorites and Recent tabs above the list: up to 5 favorite countries (a ★ on each row, or right-click; a warning window when all 5 slots are full) and the 5 countries you connected to last
- Discord and Reddit marks on each row, to tick the countries whose servers work with them (saved in `marks.json`)
- New connecting window with the country flag and a progress ring: it stays open while a command waits for your password or runs, closes by itself after a success, and stays open with the error text after a failure
- Optional custom password message (About window, or `sudo ... --install-polkit` / `--uninstall-polkit`): its own text in the password window, and the password remembered for a few minutes. KDE always shows its own lock icon, other desktops show the app icon
- README: new top picture, install steps for the hide.me CLI client, and the file-manager way to make the AppImage executable
- New `roadmap.md` with the ideas and to-dos
- More tests (marks, connecting window, password message), and the test run no longer crashes at exit on some PyQt6 setups

## 1.2 (2026-12-15)

- Click the version number to see if you're up to date, with buttons to the Releases and GitHub pages
- New About window, opened by the ⓘ button next to the appearance button
- "Stop" disconnects whatever is connected without selecting it, and is greyed out when nothing is
- "Only one location at a time" is now always on (no tick box), because the hide.me client doesn't run a second tunnel properly
- At start, the connected country is shown in the middle of the list

## 1.1 (2026-12-13)

- Splash screen with an animated loading bar and fade-out, with a tick box to turn it off
- The "Starts at boot" line is always shown, with a green dot, or a red ring and "Disabled"
- "Disable at boot" works without selecting the country first
- New app icon
- Version, author and license in the footer are clickable links
- Portable settings in `data_hm_vpn/`, and "Only one location at a time" is now remembered
- Flags and images moved into `data_hm_vpn/`; compressed images

## 1.0 (2026-12-12): first stable release

- 57 locations with built-in flag images, and instant search
- Start / Stop / Enable at boot / Disable at boot through `systemctl` and polkit
- Status area with a green closed lock (connected) or red open lock (not connected), country flags, and the location that starts at boot
- "One location at a time" option
- Light / Dark / System appearance, remembered between runs
- "Update list from hide.me" and a built-in log
- Version in the window title and a footer with version, credit and license
- AppImage build with Python and Qt bundled

## Planned: 2.0

- Animated globe map showing the exit location, plus extra features
