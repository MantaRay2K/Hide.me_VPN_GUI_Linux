# Roadmap

Every idea and to-do for hide.me VPN GUI lives here. `[ ]` means still to do. When something is finished it
gets ticked, crossed out and tagged with the version and the date it was finished, for example `- [x] ~~Idea~~ (v1.3, 2026-12-16)`.

> For Claude: when asked what to do next, read this file and ignore everything that is ticked.

## 2.0 (the big one)

Released 2026-12-27 (merged into main, tag `v2.0`, GitHub release with the AppImage). **Closed 2026-12-29: no open items are left here.** The ideas that were still open were moved to 2.x (or 3.x) on 2026-12-29; each moved item says so. Simple and stable first, extras after.
Globe settings are English only (never translated, never in the locale files). Everything else new is localized at "release".

- [x] ~~Branch `v2.0` and this roadmap committed~~ (v2.0, 2026-12-23)
- [x] ~~Globe data as a small binary file `globe.bin` (made from the approved globe_lab v1.3 data) plus the loader module `globedata.py`, no numpy~~ (v2.0, 2026-12-23)
- [x] ~~hide.me's list changed: Saudi Arabia (`sa`) is gone, Morocco (`ma`) is new (still 57 countries)~~ (v2.0, 2026-12-23: country list, flag from flag-icons, map data and `en.txt` done; the two old Saudi Arabia lines were removed from `el.txt` and `hu.txt`; the Greek and Hungarian name for Morocco comes at release)
- [x] ~~Software globe (QPainter dotted globe): the default and lightest; arc from home to exit, amber while connecting, green when connected~~ (v2.0, 2026-12-27)
  - [x] ~~The globe widget `globesoft.py`, its options `globecfg.py` and colors/math `globelook.py`, ported from lab v1.3, with tests; it pauses when hidden and needs only 30 frames a second unless you drag or it flies~~ (v2.0, 2026-12-23)
  - [x] ~~Shown in the full window~~ (v2.0, 2026-12-23)
- [x] ~~GPU 3D globe (Qt Quick 3D); options menu lets me choose between the two~~ (v2.0, 2026-12-25: `globe3d.py` + `globe3d.qml`, ported from lab v1.3; same rules as the 2D globe: city exits, the country lights up, pins, US node, zoom level; Globe Engine Type Auto / 2D Software / 3D Hardware is wired, the panel swaps the globes live; **to test on the real KDE Wayland machine**)
  - [x] ~~Automatic fallback to the software globe if no OpenGL format works or Qt Quick 3D is missing (probe in a child process, result remembered, a crash is remembered too)~~ (v2.0, 2026-12-25: `globeprobe.py`)
- [x] ~~Defaults in the app: dot detail Low, borders on, coastline on, marker size 1.5, show speed OFF; all globe values stored in `settings.ini`~~ (v2.0, 2026-12-24)
- [x] ~~Advanced globe settings in the Globe settings window: the prototype tabs Look, Zoom and motion, Colors, Arc and timing, each with Reset to defaults, English only~~ (v2.0, 2026-12-24; saved in `settings.ini`)
- [x] ~~Test mode (dummy mode) switch: on = I pick home and exit as in the prototype; off = Home, Exit, Connect/Disconnect and Auto demo greyed out, real values used~~ (v2.0, 2026-12-23; moved into the Globe settings window's Test mode tab the same day)
- [x] ~~Globe settings window renamed Globe Advanced Settings, with a picture header (globe and cog) and neon-blue tabs; the globe is dark by default in every app look and "Light globe" is the user's saved choice~~ (v2.0, 2026-12-24)
- [x] ~~"Globe Engine Type" (Auto / 2D Software / 3D Hardware, default 2D Software) and "Select your country for globe start point" (the countries with map data, with flags) in the Settings window~~ (v2.0, 2026-12-24; the engine choice is only saved until the 3D globe exists)
- [x] ~~Globe Advanced Settings still to add: the idle spin default and the names of the two globes~~ (v2.0, 2026-12-24: idle spin default 3 degrees a second; names stay 2D Software / 3D Hardware)
- [x] ~~Option "Window Layout at startup" (Full, Compact or Save on exit) in the Settings window~~ (v2.0, 2026-12-24)
- [x] ~~The custom password message button and its description moved from About to the Settings window~~ (v2.0, 2026-12-24)
- [x] ~~Real Home = the country of the computer's locale, changeable in the options~~ (v2.0, 2026-12-23 the locale part, 2026-12-24 the choice in the Settings window; falls back to Germany for a country hide.me does not have)
- [x] ~~Two window modes, switched by a button (no slide-out animation): compact 500x700 (the fallback) and full 1000x700 (the compact column on the left, globe 482x482 and the splash picture on the right)~~ (v2.0, 2026-12-23, redesigned the same day after the first draft; zoom level shown as % on the globe)
- [x] ~~Layout code in its own `layouts` module so layouts are easy to rearrange~~ (v2.0, 2026-12-23)
- [x] ~~New settings button with a cog symbol next to About and theme~~ (v2.0, 2026-12-23: the Settings panel with Language Selection, the two start-up switches and the Globe settings button; the language button is gone from the main window)
- [x] ~~City servers: a country with several city servers gets a + before its flag (turns into -) that opens a sub list, indented like a tab with an L symbol, each city with its country's flag and the city name (41 cities in 11 countries: au, ca, fi, fr, de, it, nl, es, ch, uk, us; hostname `<city>.hideservers.net`; ask how the CLI is called for a city) How it is started (2026-12-24): the CLI is called as for a country, with the city/state server name after the @ instead of the country; every city row shows its country's flag before the name and the Discord, Reddit and Favorite icons.~~ (v2.0, 2026-12-24)
- [x] ~~City / state servers: the + / - box is centred and selects its country without the list jumping; open countries are no longer remembered (all closed at start, except the country of a connected city, which opens with the city selected); the globe has a spot for every city / state server and the general US node is in the middle of the mainland~~ (v2.0, 2026-12-24)
- [x] ~~Easter egg kept (`globeegg.py`, works on both globes); don't spoil it~~ (v2.0, 2026-12-25)
- [x] ~~AppImage keeps the Qt Quick 3D parts~~ (v2.0, 2026-12-25: 44.8 MB -> 57 MB; it also had no `globe.bin` before: now copied)
- [x] ~~Release: `tools/` folder with `make_data.py` and `make_globe_bin.py` (relative paths; rebuilding `globe.bin` from the Natural Earth files gives the same file byte for byte), `STRUCTURE.md` and `THIRD_PARTY_LICENSES.md` updated, the AppImage script copies `globe.bin` and `check_appimage.sh` checks it, version 2.0, README (new screenshots: compact light and dark, full dark), CHANGELOG, Natural Earth courtesy line, language pass (Greek and Hungarian, four unused texts removed), tests, AppImage~~ (v2.0, 2026-12-26)
- [x] ~~Tray icon: shows whether the VPN is on, and an option so that the window's close button hides the window to the tray~~ (v2.1, 2026-12-27; internal build, no release yet)
- [x] ~~Settings window in three tabs: General, Globe, Installs~~ (v2.2, 2026-12-28; internal build)
- [x] ~~Option: the minimize button hides the window to the system tray (default off)~~ (v2.2, 2026-12-28; tried and REMOVED the same day: on Wayland the desktop never reports a minimize, XWayland works but is sluggish)
- [x] ~~One-button install of the hide.me CLI in the Installs tab, from the instructions on hide.me's site (the command comes from the author)~~ (v2.2, 2026-12-28; internal build: opens a terminal with the command, because hide.me's installer asks for the password and the login)
- [x] ~~Fix: the 3D globe crashed when going from compact back to full after a size change or a light/dark switch~~ (v2.2, 2026-12-28)
- [x] ~~Tray menu: Start (the place connected last) / Stop, and the connection time in the tray tooltip~~ (v2.2, 2026-12-28)
- [x] ~~Fix: the Globe Advanced Settings window kept the old light/dark colours when the mode was switched after it had been opened once~~ (v2.1, 2026-12-27; internal build)
- [x] ~~Update the wiki (it is only updated on special releases like 2.0)~~ (v2.0, 2026-12-26)
  - Wiki note (languages): the first time a real translation file is added, an installed custom password window shows as "outdated" in About. One click on Update, with your password, adds the translation. (The password window and the menu entry use the language of the computer, not the one chosen in the app.)

## 2.x

Internal builds: 2.1 was finished on 2026-12-28, 2.2 and 2.3 on 2026-12-29 and 2.4 on 2026-12-30; the next one is 2.5 (the last one, with the release). They are released together as **2.5** (one AppImage, one GitHub release). Every finished item is logged with its date in the *Unreleased* part of `CHANGELOG.md`.

Ideas moved here from 2.0 on 2026-12-29 (so that 2.0 has no open items):

- [ ] Maybe later: tell a software OpenGL (llvmpipe) from a real graphics card, so that Auto prefers the 2D globe there (PyQt6 cannot read the GL renderer name) (moved from 2.0 on 2026-12-29)
- [ ] Start-country list: an "Auto" item on top that takes the real country from hide.me's address API (`https://hide.me/api/ip`, `country_code`, see the done item about the IP address and place; the program already reads it in `ipinfo.py`); all world countries (needs map data with a centre point and name per country) (moved from 2.0 on 2026-12-29)
- [ ] Maybe: big rounded window corners, only if they cost no resources (moved from 2.0 on 2026-12-29)
- [x] ~~Maybe: an option to start hidden in the tray (for starting at login)~~ (done as "Auto start hidden in the system tray", v2.5, 2026-12-31)
- [ ] Install the hide.me CLI with a login form inside the app (user name and password fields, a nice GUI) instead of the terminal; needs the exact prompts and files of hide.me's installer / `hide.me token` (moved from 2.0 on 2026-12-29)
- [ ] More entries in the tray icon menu (Start / Stop and the connection time are done): for example connect to a favorite place (moved from 2.0 on 2026-12-29)
- [ ] Maybe: a `pyproject.toml` (name, version, licence, PyQt6 as a dependency). Only needed for `pipx install` / `pip install` or shared tool settings, so not sure it is needed; if added, it should read the version from `config.py` (moved from 2.0 on 2026-12-29)
- [ ] Maybe: a theme inspired by the hide.me desktop app (Windows-app style) (moved from 2.0 on 2026-12-29)

New ideas (2026-12-29):

- [ ] Main window footer (at the 2.5 release, decided 2026-12-29): fix the centre balance of the middle wording (the text is not centred) and change the credit line to "Developed by MantaRay2K with Claude AI assist" (`config.CREDIT`: footer and About; the line stays English; update the exact line in the project instructions too). Until then the footer only shows the raised version number of each internal build
- [x] ~~Auto start at boot (2.5, built 2026-12-30): a switch in Settings > General, off by default, for the installed copy, a portable AppImage and the script (`autostart.py`)~~ (v2.5, 2026-12-30)
- [x] ~~Auto start hidden in the system tray (2.5, built 2026-12-31: `--hidden`, a switch under Auto start)~~ (v2.5, 2026-12-31)
- [x] ~~Install: a window to choose between the installed settings and the portable copy's when they differ; Uninstall: Export settings (2.5, built 2026-12-31)~~ (v2.5, 2026-12-31)
- [ ] A version tag inside the settings file (idea 2026-12-31, revisit later for fine tuning): future settings may not be compatible with older ones
- [ ] A button to clean the log file (idea 2026-12-31, a later version)
- [x] ~~AppImage: an Install button that integrates it into the application launcher, with an Uninstall (2.5, built 2026-12-30: Settings > Installs, `appinstall.py` + `installpanel.py`; installed copy `~/.local/bin/hideme-vpn-gui.AppImage`; Uninstall asks Keep / Delete settings)~~ (v2.5, 2026-12-30)
- [x] ~~AppImage: **Update button** in the version window, the update engine and the update window (`updater.py`, `updatepanel.py`): downloads the AppImage and its `.sha256` file from the GitHub release, checks the checksum, runs the new file once with `--version`, replaces the installed copy in one step (old one kept as `.old`) or saves a portable file's new version next to it; failed or cancelled changes nothing; the loading bar window ends with COMPLETED. Test builds: `APP_VERSION=0.1 bash packaging/build-appimage.sh` and `HIDEME_UPDATE_TEST_DIR`~~ (v2.5, 2026-12-31)
- [x] ~~AppImage: **Auto update** option, only for the installed copy, off by default, silent, at start and every 24 h (`autoupdate.py`, Settings > General; a failed release is not tried again by itself)~~ (v2.5, 2026-12-31)
- [ ] Later idea (2026-12-31): a **Restart now** button after an auto update (the tray message / the version window), and a **rollback** button that puts the `.old` copy back
- [x] ~~For 2.5: shorten the names of the city / state servers: the US state abbreviated ("Los Angeles, CA") in the lists and on the status line, a short city label ("LA", "NYC") on the Favorites / Recent chips (`countries.SHORT`)~~ (v2.5, 2026-12-31)
- [ ] For 3.0: the compact layout uses the short city labels (`countries.short_label`) where room is tight

- [x] ~~Map of the place in the full window (under the globe, instead of the splash picture): switch and kind (offline from `globe.bin` / OpenStreetMap tiles) in Settings > Globe+Map, with a note on the pros and cons~~ (v2.4, 2026-12-30; `placemap.py`, `maptiles.py`; hidden by the eye button; falls back to the offline map when no tile can be had). Done later in 2.4 (2026-12-30): a dark look for the online tiles (Dark map switch) and the ISP on the location line. Ideas left: zoom in / out on the map
- [x] ~~ISP tooltip and a warning when hide.me's address API says `connected: false` while the program thinks the VPN is up~~ (v2.4, 2026-12-30; `ipinfo.py`; the first such answer is asked again after 4 s before warning). Idea left: the opposite case (the program shows no VPN but the API says `connected: true`)
- [x] ~~2.5: Settings tab **VPN** after General with the update-list button (moved from the main window); the **coordinates line** (lat and long, a click copies the numbers only) in the freed space; a temporary **Test button** for the "not through hide.me" warning~~ (v2.5, 2026-12-30; tested on the author's computer; the Test button is hidden by default, `warntest.SHOW_BUTTON`; `HIDEME_WARN_TEST=1` brings it back)
- [x] ~~Copying from the IP block shows that it worked: a flash on the words and a "Copied" message at the mouse~~ (v2.5, 2026-12-30; `copyflash.py`)
- [x] ~~**2.5 release pass** (asked 2026-12-30)~~ (v2.5, 2027-01-02).
  - [x] ~~Write **Hide.me** with a capital H everywhere in the app, even in the window title bar and the menu entry (only the AppImage file name stays `hideme-vpn-gui-X.Y-x86_64`, Linux file names are case sensitive)~~ (v2.5, 2027-01-02).
  - [x] ~~Settings > Globe+Map: rename the option "Dark map" to **Dark map for OpenStreetMaps**; its hover text 3 lines; the hover text of "Show a map under the globe" 3 to 4 lines; the hover text of "Show my IP address" 4 lines~~ (v2.5, 2027-01-02).
  - [x] ~~On the map, the label next to the pin (the place under the flag) also shows the coordinates, with `lat:` and `long:`~~ (v2.5, 2027-01-02).
  - [x] ~~Every release needs the file `<AppImage name>.sha256` (made with `sha256sum`) next to the AppImage: the update feature downloads it and checks the AppImage against it~~ (v2.5, 2027-01-02).
- [ ] Leak tests (idea from 2026-12-29, later version): a button for each of hide.me's own pages, opened in the browser: IP check https://hide.me/en/check, DNS leak test https://hide.me/en/dns-leak-test, WebRTC leak test https://hide.me/en/webrtc-leak-test (WebRTC is a browser feature, so the app can only open the page). Maybe also a general security leak check inside the app (IPv4 / IPv6 address, DNS servers in use, IPv6 leak, kill switch / leak protection state), with a short green / red result

- [ ] Investigate hide.me's multi-hop: can it be used from the Linux CLI, and how? (The "only one location at a time" note left the main window on 2026-12-23 because two connections are not possible for now.)
- [x] ~~Show the IPv4 and IPv6 address and the place (flag, city and country): the exit address and place when the VPN is connected, the real ones when it is not. Both windows, under the connection status; `ipinfo.py`; an eye button hides them behind stars, a refresh button, a Settings switch, click to copy~~ (v2.3, 2026-12-29). Facts (2026-12-29): the addresses come from `https://v4.myipstack.com/` and `https://v6.myipstack.com/` (plain text, only the address, with and without the VPN; `ds.myipstack.com` is the dual-stack name and is not needed). The place comes from **`https://hide.me/api/ip`** (a plain GET answers; the check page sends a POST; it works with and without the VPN and Cloudflare did not block curl): JSON `{"locality": "Warsaw, Poland", "country_code": "PL", "lat": 52.2333, "long": 21.0167, "ip": "149.102.244.5", "isp": null, "connected": true, "extension": false}`. `connected` says whether the address is a hide.me exit, `isp` is the provider's name when it is not. The program reads them but shows neither yet. The hide.me CLI itself asks `http://ipcheck.hideservers.net` / `http://ipcheck-v6.hideservers.net` (plain http) and has `GET /externalIps` on its control socket, but nothing about the place. The other GUI Celata only shows the CLI's `/externalIps` while connected, no real address and no place. Ideas: an ISP line; compare the exit address with the real one before connecting as a first leak check; use `connected` for a warning when the program says "connected" but hide.me says "not"
- [x] ~~A timer showing how long the VPN has been on (read from systemd, so it survives closing the window)~~ (v2.1, 2026-12-27; internal build, no release yet)
- [ ] Options window for the hide.me CLI settings (its place is the VPN tab of the Settings, added at 2.5 with the text "Complete VPN Options coming at v3.0")
- [ ] Retro demoscene demo in the About window (code graphics and music), with greetings to fellow programmers and groups
- [ ] Sound effects for certain tasks
- [ ] Maybe: slide-out animation between compact and full window
- [ ] Maybe: shaped frameless windows (chamfered, wavy or fire edges) for About, splash or connecting window
- [x] ~~Install the hide.me CLI with the press of a button~~ (v2.2, 2026-12-28, see above)

## 3.x

Ideas for later (nothing started):

- [ ] A desktop widget (for the Plasma desktop) with an install / uninstall button for it that works from the user's own files, no root needed (was "Maybe: a Plasma widget" in 2.0; moved on 2026-12-29)
- [ ] A third window layout called Mini, for just the basics

## Decided against, do not revisit

Things that were tried or weighed and rejected on purpose. Do not suggest them again unless the author brings them back himself.

- **Option "minimize button hides the window to the system tray"** (tried and removed 2026-12-28, v2.2 internal build). Why: on KDE Plasma under Wayland the desktop draws the title bar and never tells Qt that the window was minimized (Qt bug QTBUG-74310, closed as "won't fix"), so the app cannot know it was minimized and cannot hide its taskbar entry: the tray icon appears but the taskbar icon stays. Running the app through XWayland (`QT_QPA_PLATFORM=xcb`) made the option work, but the author found the app not very responsive there, so he chose to remove the option instead. What stays: the close button can hide the window to the tray (v2.1), and the tray menu has Start / Stop. The same reason is in `STRUCTURE.md` (design notes for 2.x).

## Done

- [x] ~~Remove the Flatpak from everywhere: the `flatpak/` folder, the Flatpak mode, its tests and docs~~ (v1.5, 2026-12-19; done 2026-12-17 in the internal 1.4)
- [x] ~~Split the code into modules in `data_hm_vpn/`~~ (v1.5, 2026-12-19; done 2026-12-17 in the internal 1.4)
- [x] ~~Multi-language framework: language menu with flags, text files in `data_hm_vpn/locale/`, real Greek and Hungarian~~ (v1.5, 2026-12-19; engine 2026-12-17, Greek and Hungarian 2026-12-18, language menu with flags 2026-12-19)
- [x] ~~At start, check that the hide.me CLI program is installed, and warn the user if it is missing~~ (v1.5, 2026-12-19)
- [x] ~~Option: check for updates when the app starts, and warn with the same pop-up window as clicking the version number~~ (v1.5, 2026-12-19)
- [x] ~~Save the built-in log to a file (now `hideme-vpn-gui.log`, always on, with exact date and time)~~ (v1.5, 2026-12-19)
- [x] ~~README top picture `readme_img.png`, made by the user, without a version number~~ (v1.5, 2026-12-19; picture added 2026-12-17)
- [x] ~~Favorites (up to 5, ★ on each row) and Recent (last 5 connected countries) tabs~~ (v1.3, 2026-12-16)
- [x] ~~Discord and Reddit marks per country~~ (v1.3, 2026-12-16)
- [x] ~~Themed connecting window with flag and progress ring, open until the command finishes~~ (v1.3, 2026-12-16)
- [x] ~~Custom password message through a polkit policy and a small root helper, one-time install~~ (v1.3, 2026-12-16; KDE always shows its own lock icon)
- [x] ~~README: new top picture, hide.me CLI install steps, AppImage "Is executable" in the file manager~~ (v1.3, 2026-12-16)
