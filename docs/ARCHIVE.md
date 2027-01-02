# Archive: what was done, when and why

`roadmap.md` only holds what is still to come. Everything finished lives here. **Part 1** is the decision log (what was decided, when and why, by version). **Part 2** holds every ticked roadmap item, moved word for word. The public list of changes per release is `CHANGELOG.md`; how things work now is in `docs/areas/` (see `docs/MAP.md`).

How to add to it: when an item is finished and tested by the author, move its line from `roadmap.md` to part 2 (keep the version and date tag) and, if something was decided on the way, add a line to part 1 (what, when, why). Grep this file; do not read it whole.

## 1. Decision log

### 1.3 (released 2026-12-16)
- Favorites and Recent share one row with two tabs (saves space). A star button and a right-click menu mark favorites; at most 5 (a 6th opens a warning window that also shows the 5 so one can be swapped out). Discord and Reddit marks per country (their server lists change over time), shown as faded grey when off. All in a new `marks.json` (favorites + tags) because it is future-proof; `settings.ini` keeps appearance, splash and the Recent list (last 5 connected, newest first). Toggles apply and save at once, no confirmation.
- Connecting window: themed, open until the command finishes, the result shown 1-2 s, errors stay open until closed.
- Custom KDE password message through a polkit policy + a small root helper, installable by a command (`--install-polkit`) and by a button. The password is asked once and remembered by KDE for a few minutes. The KDE prompt always shows KDE's own lock icon, so only the message is custom.
- README top picture = the author's own picture (later `readme_img.png`, no version number). Tests must not use QtTest / QtSvg (they also run on the AppImage's Python).

### 1.4 (internal) and 1.5 (released 2026-12-19)
- 1.4: the Flatpak was removed everywhere, and the main file was split into modules in `data_hm_vpn/` (the main file kept growing, which costs tokens every pass). The version moved to `data_hm_vpn/config.py`.
- 1.5 multilingual: one text file per language in `data_hm_vpn/locale/`, English by default, the language list is built from the folder, changing the language redraws at once; only left-to-right languages. Real Greek and Hungarian were written by Claude (it knows the program's context); rule: the hide.me CLI is a "program", never a "client" (in Greek "client" means a customer). Country names are translatable (search ignores accents and also finds English names). Polkit message and `.desktop` get translated entries for the built-in languages. `test_padded.py` checks that nothing is cut off, also with a fake very long language.
- 1.5: the hide.me CLI check line (blinking dot / ring, then green or red) and a warning window on Start / Enable without the CLI; English flag = USA flag; "Check for updates at start" (option, off by default); the log file is always on (no option, community-standard name, exact date and time).
- Working rule from 1.5 on: while building, only `en.txt` changes; el / hu are translated at "release" (`HIDEME_RELEASE_CHECK=1`).

### 2.0 (released 2026-12-27)
- The globes were first built as throwaway prototypes in a lab (`globe_lab`, v1.0 to v1.3, approved 2026-12-22) and then integrated. Both globes are in the app: the software globe (QPainter, lightest, default) and the GPU 3D globe (Qt Quick 3D); the user chooses in Settings. Why both: both were wanted, and the author's graphics only give OpenGL ES 3.2, so the 3D globe needs format probing and a fallback.
- Defaults: dot detail Low, borders and coastline on, marker size 1.5, show speed off, idle spin 3 degrees a second (slow; the compact window runs nothing), engine "2D Software" (the safe choice), the globe is dark by default in every app look, Test mode starts off, Arc view tilt 0 (2026-12-27). Globe settings are English only (never in the locale files).
- Layout: compact 500x700 and full 1000x700 (the same column plus a right pane), switched by a button, no slide-out animation. The first full-window draft was rejected on 2026-12-23. The top row is About, Settings cog, Theme, Mode switch; the language moved into Settings; "Only one location at a time" was removed (multi-hop is an open question).
- City servers: a + / - box on a country with city servers; open countries are NOT remembered (every start is closed, except the connected city's country); the + / - sign exactly in the middle; state pins on the globe are clickable; the US node sits at 41.55 N, 99.55 W, at least 4.5 degrees from every state node. Morocco replaced Saudi Arabia (hide.me's list).
- The Easter egg (UFO, cow, cartoon agents) was ported as `globeegg.py`.
- Bug 2026-12-26: switching to 3D made the AppImage restart itself endlessly (`sys.executable` is the AppImage); fixed with a guard (`globeprobe.child_command`, `HIDEME_GLOBE_PROBE`).
- Release: `tools/` with `make_data.py` and `make_globe_bin.py` (rebuilding reproduces `globe.bin` exactly); flags from lipis/flag-icons; the wiki was rewritten for 2.0.

### 2.1 to 2.4 (internal builds, 2026-12-27 to 2026-12-30; released together as 2.5)
- 2.1: the connection timer reads the start time from systemd (active-since), so closing the window does not restart it; it restarts only on a new connection; real wall-clock time; counts only once "connected". System tray icon and the option "Close button hides to the system tray".
- 2.2: the Settings window got tabs (General, Globe, Installs) because it was crowded; one-button install of the hide.me CLI; tray menu Start (last place) / Stop and the time in the tooltip; fix: the 3D globe crashed after compact <-> full (a widget must never leave its window); the minimize-to-tray option was tried and REMOVED (see `roadmap.md`, "Decided against").
- 2.3: the IP block (IPv4, IPv6, the place with flag, in both layouts, eye button masks the addresses, refresh) from hide.me's own address API. Another GUI ("celata") was looked at for comparison; the goal is the best unofficial hide.me GUI. Credit wording decided 2026-12-29: "Developed by MantaRay2K with Claude AI assist" (software development rather than coding), changed at the 2.5 release.
- 2.4: the map under the globe (offline from `globe.bin` by default, or OpenStreetMap; the Settings note says a third party then sees the address), the Globe+Map tab, the log shortened to 118 px so the list gets 7 rows, the ISP tooltip, the "not through Hide.me" warning, the dark OpenStreetMap switch. The window height stays 700.

### 2.5 (released 2027-01-02, tag v2.5, main 32d1a51)
- VPN tab (the update-list button moved there), the coordinates line (a click copies the numbers only), copy flash + "Copied" message, the Test button hidden by default.
- Install / Uninstall into the system with a fixed file name (so updates do not change the menu entry); settings stay portable; choose-settings window and export at uninstall; auto start at boot (+ hidden in the tray); update engine, Update button and window; Auto update (decisions: only the installed copy, silent, at start and every 24 h, failed release not retried, `.old` kept, off by default). Details in `docs/areas/install.md`.
- Short city names (US state abbreviated; chips show "LA", "NYC", ...). Hide.me with a capital H everywhere. Footer centred exactly; credit line "Developed by MantaRay2K with Claude AI assist". Wiki rewritten GUI-first.
- Docs reorganisation 2027-01-02: design notes split into `docs/areas/`, a map (`docs/MAP.md`) and this archive, so that each chat reads only what it needs.

## 2. Finished roadmap items (moved word for word from roadmap.md on 2027-01-02)

### From the 2.0 section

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

### From the 2.x section (2.1 to 2.5)

Internal builds: 2.1 was finished on 2026-12-28, 2.2 and 2.3 on 2026-12-29 and 2.4 on 2026-12-30; the next one is 2.5 (the last one, with the release). They are released together as **2.5** (one AppImage, one GitHub release). Every finished item is logged with its date in the *Unreleased* part of `CHANGELOG.md`.

- [x] ~~Maybe: an option to start hidden in the tray (for starting at login)~~ (done as "Auto start hidden in the system tray", v2.5, 2026-12-31)
- [x] ~~Main window footer (at the 2.5 release, decided 2026-12-29): fix the centre balance of the middle wording (the text is not centred) and change the credit line to "Developed by MantaRay2K with Claude AI assist" (`config.CREDIT`: footer and About; the line stays English; update the exact line in the project instructions too). Until then the footer only shows the raised version number of each internal build~~ (v2.5, 2027-01-02)
- [x] ~~Auto start at boot (2.5, built 2026-12-30): a switch in Settings > General, off by default, for the installed copy, a portable AppImage and the script (`autostart.py`)~~ (v2.5, 2026-12-30)
- [x] ~~Auto start hidden in the system tray (2.5, built 2026-12-31: `--hidden`, a switch under Auto start)~~ (v2.5, 2026-12-31)
- [x] ~~Install: a window to choose between the installed settings and the portable copy's when they differ; Uninstall: Export settings (2.5, built 2026-12-31)~~ (v2.5, 2026-12-31)
- [x] ~~AppImage: an Install button that integrates it into the application launcher, with an Uninstall (2.5, built 2026-12-30: Settings > Installs, `appinstall.py` + `installpanel.py`; installed copy `~/.local/bin/hideme-vpn-gui.AppImage`; Uninstall asks Keep / Delete settings)~~ (v2.5, 2026-12-30)
- [x] ~~AppImage: **Update button** in the version window, the update engine and the update window (`updater.py`, `updatepanel.py`): downloads the AppImage and its `.sha256` file from the GitHub release, checks the checksum, runs the new file once with `--version`, replaces the installed copy in one step (old one kept as `.old`) or saves a portable file's new version next to it; failed or cancelled changes nothing; the loading bar window ends with COMPLETED. Test builds: `APP_VERSION=0.1 bash packaging/build-appimage.sh` and `HIDEME_UPDATE_TEST_DIR`~~ (v2.5, 2026-12-31)
- [x] ~~AppImage: **Auto update** option, only for the installed copy, off by default, silent, at start and every 24 h (`autoupdate.py`, Settings > General; a failed release is not tried again by itself)~~ (v2.5, 2026-12-31)
- [x] ~~For 2.5: shorten the names of the city / state servers: the US state abbreviated ("Los Angeles, CA") in the lists and on the status line, a short city label ("LA", "NYC") on the Favorites / Recent chips (`countries.SHORT`)~~ (v2.5, 2026-12-31)
- [x] ~~Map of the place in the full window (under the globe, instead of the splash picture): switch and kind (offline from `globe.bin` / OpenStreetMap tiles) in Settings > Globe+Map, with a note on the pros and cons~~ (v2.4, 2026-12-30; `placemap.py`, `maptiles.py`; hidden by the eye button; falls back to the offline map when no tile can be had). Done later in 2.4 (2026-12-30): a dark look for the online tiles (Dark map switch) and the ISP on the location line. Ideas left: zoom in / out on the map
- [x] ~~ISP tooltip and a warning when hide.me's address API says `connected: false` while the program thinks the VPN is up~~ (v2.4, 2026-12-30; `ipinfo.py`; the first such answer is asked again after 4 s before warning). Idea left: the opposite case (the program shows no VPN but the API says `connected: true`)
- [x] ~~2.5: Settings tab **VPN** after General with the update-list button (moved from the main window); the **coordinates line** (lat and long, a click copies the numbers only) in the freed space; a temporary **Test button** for the "not through hide.me" warning~~ (v2.5, 2026-12-30; tested on the author's computer; the Test button is hidden by default, `warntest.SHOW_BUTTON`; `HIDEME_WARN_TEST=1` brings it back)
- [x] ~~Copying from the IP block shows that it worked: a flash on the words and a "Copied" message at the mouse~~ (v2.5, 2026-12-30; `copyflash.py`)
- [x] ~~**2.5 release pass** (asked 2026-12-30)~~ (v2.5, 2027-01-02).
  - [x] ~~Write **Hide.me** with a capital H everywhere in the app, even in the window title bar and the menu entry (only the AppImage file name stays `hideme-vpn-gui-X.Y-x86_64`, Linux file names are case sensitive)~~ (v2.5, 2027-01-02).
  - [x] ~~Settings > Globe+Map: rename the option "Dark map" to **Dark map for OpenStreetMaps**; its hover text 3 lines; the hover text of "Show a map under the globe" 3 to 4 lines; the hover text of "Show my IP address" 4 lines~~ (v2.5, 2027-01-02).
  - [x] ~~On the map, the label next to the pin (the place under the flag) also shows the coordinates, with `lat:` and `long:`~~ (v2.5, 2027-01-02).
  - [x] ~~Every release needs the file `<AppImage name>.sha256` (made with `sha256sum`) next to the AppImage: the update feature downloads it and checks the AppImage against it~~ (v2.5, 2027-01-02).
- [x] ~~Show the IPv4 and IPv6 address and the place (flag, city and country): the exit address and place when the VPN is connected, the real ones when it is not. Both windows, under the connection status; `ipinfo.py`; an eye button hides them behind stars, a refresh button, a Settings switch, click to copy~~ (v2.3, 2026-12-29). Facts (2026-12-29): the addresses come from `https://v4.myipstack.com/` and `https://v6.myipstack.com/` (plain text, only the address, with and without the VPN; `ds.myipstack.com` is the dual-stack name and is not needed). The place comes from **`https://hide.me/api/ip`** (a plain GET answers; the check page sends a POST; it works with and without the VPN and Cloudflare did not block curl): JSON `{"locality": "Warsaw, Poland", "country_code": "PL", "lat": 52.2333, "long": 21.0167, "ip": "149.102.244.5", "isp": null, "connected": true, "extension": false}`. `connected` says whether the address is a hide.me exit, `isp` is the provider's name when it is not. The program reads them but shows neither yet. The hide.me CLI itself asks `http://ipcheck.hideservers.net` / `http://ipcheck-v6.hideservers.net` (plain http) and has `GET /externalIps` on its control socket, but nothing about the place. The other GUI Celata only shows the CLI's `/externalIps` while connected, no real address and no place. Ideas: an ISP line; compare the exit address with the real one before connecting as a first leak check; use `connected` for a warning when the program says "connected" but hide.me says "not"
- [x] ~~A timer showing how long the VPN has been on (read from systemd, so it survives closing the window)~~ (v2.1, 2026-12-27; internal build, no release yet)
- [x] ~~Install the hide.me CLI with the press of a button~~ (v2.2, 2026-12-28, see above)

### Done before 2.0 (1.3 to 1.5)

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
