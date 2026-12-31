# Changelog

## Unreleased: internal builds 2.1 to 2.5 (to be released together as 2.5)

Notes kept while building. Each internal version has its own part here; at the release they become one **2.5** entry. The version number in the footer is raised with every internal build, but no AppImage or GitHub release is made for them. New texts are written in English only; Greek and Hungarian are translated at the release.

### 2.5 (internal, in progress)

- **Settings has a new tab, VPN** (2026-12-30), after General. For now it holds the **Update list from hide.me** button (moved here from the main window, with a short line under it that says how the update went) and, in the middle, the text "Complete VPN Options coming at v3.0". The hide.me CLI's own options will live in this tab at 3.0. The tabs are now General, VPN, Globe+Map, Installs.
- **Coordinates line under the addresses, in both windows** (2026-12-30): *VPN coordinates* (or *Real coordinates*) with the latitude and longitude of the place, for example `Lat 44.8125 · Long 20.4612`. A click copies the two numbers only (`44.8125, 20.4612`), ready to paste into OpenStreetMap's search box. The eye button hides them with the rest; the line takes the room the update button had (the buttons sit right above the log now, and the country list is a little taller).
- **Temporary Test button for the "not through hide.me" warning** (2026-12-30): a small *Test* button at the right end of the coordinates line pretends that the VPN is connected and hide.me's address API said `connected: false`, so the amber warning can be seen. Press it again, or the refresh button, to go back. Nothing is sent over the network. The visual test was done on 2026-12-30, so the button is **hidden by default now** (`warntest.SHOW_BUTTON = False`); starting the program with `HIDEME_WARN_TEST=1` brings it back for a later check.
- **Copying from the IP block now shows that it worked** (2026-12-30): a click on an address, the place or the coordinates makes the words flash (a highlight that fades out) and shows a "Copied" message next to the mouse for a moment. Before, the message was shown when the mouse button went down and Qt closed it again when the button came up, so it was never seen. The click now counts when the button comes up, like a button. Nothing is copied or flashed while the eye button hides the numbers.
- **Settings > Installs: Install / Uninstall hide.me VPN to the system** (2026-12-30), in the AppImage. One button puts hide.me VPN in the application launcher (Internet section) so it starts like any installed app, and takes it out again; a line says whether it is installed and a short text under the button says what it does. The installed copy is `~/.local/bin/hideme-vpn-gui.AppImage` (a fixed name without the version, so a later update can replace the file without the menu entry changing); the file you downloaded is never changed. Install also copies `settings.ini`, `locations.json` and `marks.json` next to the installed copy (settings kept from an earlier install are not overwritten). Uninstall asks in a window: **Keep settings** or **Delete settings**. The installed copy can uninstall itself: it closes afterwards and its settings are deleted when it has ended. Run as a script, the button is not there (use `--install`).
- **The install button now says "Install Hide.me VPN GUI to the system" / "Uninstall Hide.me VPN GUI from the system"** (2026-12-30), and the new texts around it write Hide.me with a capital H.
- **Auto start at boot** (2026-12-30), a new switch in Settings > General, off by default. It adds an entry to the desktop's autostart list (`~/.config/autostart`), so Hide.me VPN GUI starts when you log in. It works for the installed copy, for a portable AppImage and for the script: it starts the installed copy when there is one (its fixed name survives updates), otherwise the file you run now. The entry repairs itself: every start with the option on rewrites an entry that would start something else (a moved file, or an install in between). Switching off, or deleting the entry by hand, switches it off. Uninstalling removes an entry that starts the installed copy.
- **Install asks which settings to use when there are two sets** (2026-12-31): if the system install still has settings from an earlier install and the copy that installs has different ones, a window asks *Use installed settings* or *Use this copy's settings* (Close: no install). Same settings, or nothing there from before: no question.
- **Export settings when uninstalling** (2026-12-31): the uninstall window has an *Export settings ...* button next to Keep / Delete. It packs `settings.ini`, `locations.json` and `marks.json` into a zip file you choose (the window stays open so you can still choose Keep or Delete). Greyed out when there is nothing to export.
- **Auto start hidden in the system tray** (2026-12-31), a new switch under Auto start in Settings > General. With auto start on and the tray option on, the autostart entry carries `--hidden`: at boot the program starts without a splash and without a window, only the tray icon (click it to open the window). Starting it yourself always opens the window. With no tray icon, `--hidden` is ignored and the window opens.
- **Footer version raised to 2.5** (2026-12-30).

### 2.4 (internal, finished 2026-12-30)

- **Map of the place under the globe, in the full window** (2026-12-30): shows where the address API puts your address: the exit place while the VPN is connected (green pin), your real place when it is not (the globe's home colour). It takes the place of the splash picture. Two kinds, chosen in Settings > Globe+Map: **Offline** (default; drawn from the data inside the program: land dots, coast and borders; nothing is downloaded) or **OpenStreetMap** (map pieces from the internet, kept on disk for a week in `tilecache`; with the "(c) OpenStreetMap contributors" credit; if no piece can be had the offline map is shown). The splash picture shows when the map is off, when the eye button hides the addresses (a map would tell the place) or when no place is known. New module `data_hm_vpn/placemap.py` (+ `maptiles.py`).
- **Settings tab "Globe" is now "Globe+Map"** (2026-12-30), with the switch "Show a map under the globe", the map type and a short note with the pros and cons of the chosen type.
- **Shorter log, longer country list** (2026-12-30): the log is 118 pixels high (it was 176) so the list of countries has room again after the IP lines.
- **Dark OpenStreetMap map, with a "Dark map" switch** (2026-12-30): the pieces are made dark on your computer ("invert, then turn the hues back", then the globe's navy is screened in: land dark navy, water teal, parks green, text light). OpenStreetMap's pieces are palette images, so only their colours are changed (nothing extra is downloaded; the files on disk stay as they came, so switching is instant). The switch is the last option of Settings > Globe+Map, on by default, and greyed out while the map is off or the offline map (always dark) is chosen.
- **The provider (ISP) is visible on the location line** (2026-12-30), in grey after the place (`Belgrade, Serbia  ·  Provider`), for the VPN and for the real place; it is cut with "..." when there is no room (it never makes the window wider), and the eye button hides it. The tooltip still shows the whole name.
- **Provider (ISP) tooltip and a "not through hide.me" warning on the location line** (2026-12-30): hovering the VPN / Real location line (its name, flag or text) shows the provider (ISP) that hide.me's address API gives, then "Click to copy"; the eye button hides the provider with the addresses. When the VPN is shown as connected but the API says `connected: false`, the location line turns amber with "(not through hide.me)" and its tooltip explains it. Right after Start that answer is normal (the routes are not up yet), so the first such answer only starts one more look 4 seconds later; the warning shows when that says the same, or at once after the refresh button. One English line goes to the log (no place, no provider, no address). The API answer's `connected` is now True / False / None (a missing value never warns).
- **The connected country is always fully in view at start** (2026-12-30): at some list heights its row could be half cut (the list got taller with the shorter log). The list now centres it again while the window settles (for 2 s, or until the first click, key or wheel turn), and falls back to "fully visible" when the middle is not possible (`CountryList.start_following`).
- **Footer version raised to 2.4** (2026-12-30).

### 2.3 (internal, finished 2026-12-29)

- **IPv4 and IPv6 address and place under the connection status, in the compact and in the full window** (2026-12-29): the exit address and place while the VPN is connected ("VPN IPv4", "VPN IPv6", "VPN location"), your real ones when it is not ("Real ..."). The addresses come from hide.me's own address service (the one its IP check page uses), the place (city, country and flag) from hide.me's address API, over https, asked in the background at the start and about two seconds after every connect or disconnect. If one address service does not answer, the address API's address fills the line when it is of the right kind. A click on an address copies it. The refresh button asks again. The eye button hides the addresses, the place and the flag behind stars (for screenshots) and is remembered. A computer without IPv6 shows "not available". Settings > General > "Show my IP address" turns the block and every request off. The log file says that the check ran, never the addresses or the place.
- **Footer version raised to 2.3** (2026-12-29) so that a test build shows which internal build it is. The credit line wording changes to "Developed by MantaRay2K with Claude AI assist" only at the 2.5 release.

### 2.2 (internal, finished 2026-12-29)

- **Fix: the 3D globe crashed when the window went back to full** (2026-12-28): with *3D Hardware* or *Auto*, changing the window size a little, going to the compact window and back to full (or switching light/dark in between) closed the app (`Assertion '__n < this->size()' failed` or a segmentation fault). Cause: the window parked its widgets on a throw-away widget while it changed layouts, and Qt Quick 3D cannot take a 3D globe out of its window and back. Nothing is moved out of the window any more (`layouts.drop_layout`). The *2D Software* globe was never affected.
- **Install the hide.me CLI program with one button** (2026-12-28): *Settings > Installs* says whether the program is installed and has a button (Install, or Reinstall / update when it is installed) that opens a terminal running the install command from hide.me's website (hide.me's installer asks for your password and your hide.me login, which can only be typed in a terminal). The window notices when the terminal is closed. Without a terminal program the window with the command to copy opens. Konsole, GNOME Terminal, Xfce Terminal, MATE Terminal, kitty, Alacritty, foot and xterm are known. New module `cliinstall.py`.
- **Settings in three tabs** (2026-12-28): *General* (language, splash screen, updates, window layout and the two tray options), *Globe* (the Globe Advanced Settings button with its hint, Globe Engine Type and the start-country choice, all English only) and *Installs* (the custom password message). The window is shorter (about 140 pixels) and opens on *General* every time; Tab skips what is on a hidden tab (this also fixes Tab getting stuck on the greyed-out Globe Advanced Settings button in the compact window). The tabs use the neon look of the globe settings and follow light <-> dark in every case.
- **Tray menu: Start / Stop, and the connection time on hover** (2026-12-28): with *Close button hides to the system tray* on, a right click on the tray icon now also offers **Start** (it connects to the place that was connected last and says its name) or **Stop**, according to what the VPN does; it is greyed out while a command runs. Hovering over the icon shows the status lines and *Connection time: 01:23:45*, kept up to date once a second only while connected.
- **The minimize-to-tray option was tried and removed** (2026-12-28): on Wayland (KDE Plasma) the desktop never tells a program that its window was minimized (Qt bug QTBUG-74310), so the taskbar entry could not be hidden; through XWayland it worked but was sluggish. An old saved value is ignored.

### 2.1 (internal, finished 2026-12-28)

- **Connection timer** (2026-12-27): *Connection time: 01:02:05* at the right end of the *Connected:* line. The start is read from systemd (when the hide.me service went active), so closing and reopening the window never restarts it; it starts again only for a new connection (another country, a reboot, hide.me reconnecting by itself). Real time is counted, suspend included. It only runs while the window is visible. A very long place name (the city servers) leaves no room for the words, and then only the time is shown, so a name is never cut off.
- **System tray** (2026-12-27): a new option in Settings, *Close button hides to the system tray* (off by default). With it on, the X button only hides the window; a tray icon brings it back with a click, and its menu has *Open window* and *Quit*. The icon is the program's icon with a dot, green when connected and red when not (drawn at fixed real sizes, so it is visible on screens with scaling too), and its tooltip shows the status. The tray is only created when the option is on. A desktop without a system tray greys the switch out and the X closes the program as before, so the window can never get lost; logging out of the desktop is never blocked.
- **Fix** (2026-12-27): after the Globe Advanced Settings window had been opened once, switching between light and dark left parts of it in the old mode. It now follows the mode every time.
- **Wording** (2026-12-27): *Hide.me* is written with a capital H where it starts a sentence: *Hide.me CLI:* in the main window, its warning window, the tray tooltip and the KDE password message.
- The Settings window is a little tighter (spacing 9 px) so the extra option does not make it taller than the window.
- Under the hood: new modules `conntimer.py` and `trayicon.py`; the tests grew from 22 to 25 suites (connection timer, system tray, Globe Advanced Settings light/dark); the fake `systemctl` in the tests answers `show`.

## 2.0 (2026-12-26)

- **Animated globe** (2026-12-23): a dotted globe of the world with an arc that flies from your home country to the exit, amber while connecting and green when connected. Drag to turn it, scroll to zoom (the zoom level shows in %), click a country to pick it. The two countries light up, and the view zooms in to fit them. The real connection shows on it too, also when the VPN was started outside the app
- **Two globes** (2026-12-25): a light **2D software** globe (the default, drawn with QPainter only) and a **3D hardware** globe (Qt Quick 3D). *Globe Engine Type* in Settings is Auto, 2D Software or 3D Hardware. The 3D globe is checked in a second process first, the answer is remembered, and a computer without a working OpenGL simply keeps the 2D globe
- **Two window sizes** (2026-12-23): the compact window (500x700, like before) and a full window (1000x700) with the globe and the splash picture on the right. A button next to the search box switches, and *Window Layout at startup* (Full, Compact or Save on exit, 2026-12-24) says which one opens. The compact window pays nothing for the globe
- **Settings window** (2026-12-23): the new cog button opens it. Language Selection is now a drop-down with flags (the language button is gone from the main window), *Show splash screen at start* and *Check for updates at start* moved here as switches, and so did the custom password message button (from About, 2026-12-24)
- **Globe Advanced Settings** (2026-12-24): a window inside the app, opened from Settings in the full window, with Test mode (pick any home and exit to try the globe) and the tabs Look, Zoom and motion, Colors, and Arc and timing: sizes, marker shapes, 112 colors, color duets for the arc, zoom limits, dot detail, glide and speed, each tab with *Reset to defaults*. Everything is saved in `settings.ini`. These settings are in English only
- **City and state servers** (2026-12-24): 41 servers in 11 countries (Australia, Canada, Finland, France, Germany, Italy, Netherlands, Spain, Switzerland, UK, US). A **+** box on the country opens its cities, each with its flag and the Discord, Reddit and Favorite marks. They work like countries everywhere: search, Favorites, Recent, connected state, and a spot of their own on the globe
- **Morocco** (2026-12-23) replaces Saudi Arabia, as in hide.me's current list (still 57 countries)
- **New splash picture** (2026-12-25), also shown under the globe in the full window
- The note *Only one location at a time* left the main window (2026-12-23); starting a new location still stops the old one. The freed space goes to the log
- **Languages** (2026-12-26): everything new is translated into Greek and Hungarian; four texts that are not used any more were removed from all language files
- Under the hood: new modules for the globe and the layouts, the map data in `data_hm_vpn/globe.bin` (Natural Earth, public domain), `tools/` with the two scripts that make it, the AppImage keeps the Qt Quick 3D parts (57 MB instead of 45 MB), `STRUCTURE.md` lists every file, and there are now 21 test suites. README: new screenshots of the compact window (light and dark) and of the full window (dark)

## 1.5 (2026-12-19)

- **Languages**: a 🌐 menu next to the search box (flag, name and a dot for the one in use) switches the whole app instantly and is remembered. English, Greek and Hungarian are built in, the country names are translated too, and the password window and the app-menu entry use your computer's language. Add your own language with one text file (see the README)
- **hide.me CLI check**: a line above the lock shows *Checking ...*, then *Installed* (green) or *Not Installed* (red), and pressing Start or Enable without the program opens a window that says what to do
- **Check for updates at start**: a new tick box, off by default. When a newer release exists the update window opens by itself; otherwise only the log says what happened
- **Log file**: the app now always writes `hideme-vpn-gui.log` in `data_hm_vpn/` with the exact date and time of everything it does: start and close, changed options, favorites and marks, every start, stop, enable and disable with its country, outside changes, errors and everything the log window shows. It rolls over at 1 MB and is never installed or uploaded. A crash is written to it with the full error
- The update window's texts wrap, so long translations are never cut off
- The hide.me CLI is now called a "program" everywhere, not a "client"
- Under the hood: the Flatpak files and mode are gone, the code is split into modules in `data_hm_vpn/` (`hideme-vpn-gui.py` keeps the window and `main`), and there are 16 test suites, including a long-text test that checks every language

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
