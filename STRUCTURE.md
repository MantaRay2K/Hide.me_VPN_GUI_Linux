# File structure

What every file in this repo is and what it does for the app. Keep this list up to date: when a file is added, renamed or removed, change it here in the same commit.

Only `hideme-vpn-gui.py` is a program file in the root; everything else the app needs is in `data_hm_vpn/`. Names starting with `test_` are tests (see `tests/README.md`).

## Root

| File | What it is |
| --- | --- |
| `hideme-vpn-gui.py` | The app: the main window (it makes the widgets; `layouts.py` places them), the unit scripts that talk to systemd, and `main()`. New features go into their own module in `data_hm_vpn/`, not in here. |
| `README.md` | The GitHub front page: what the app does, how to install and use it, how to add a language. |
| `CHANGELOG.md` | What changed in every release, newest first, with the release date. |
| `roadmap.md` | The open ideas and to-dos, and "Decided against, do not revisit". Finished items move to `docs/ARCHIVE.md`. |
| `STRUCTURE.md` | This file. |
| `docs/MAP.md` | The documentation map: which area file belongs to which modules and tests, and how to keep the docs up to date. Read it first. |
| `docs/areas/*.md` | One file per area (window, servers, globe, ipmap, settings, install, logtray, release): the rules to remember and the design notes. |
| `docs/ARCHIVE.md` | Finished work: the decision log (what, when, why) and every finished roadmap item. |
| `LICENSE` | GPL-3.0, the licence of the app. |
| `THIRD_PARTY_LICENSES.md` | Licences and credits of other people's work (flag-icons, Natural Earth map data, Qt, PyQt6). |
| `readme_img.png` | The picture at the top of the README. |
| `screenshot.png`, `screenshot-dark.png`, `screenshot-full-dark.png` | The README pictures: the compact window light and dark, and the full window with the globe, dark (made by `tests/render_screenshots.sh`: connected to Serbia, Poland starts at boot, the arc starts in Canada). |
| `.gitignore` | Files git must not upload: settings, favorites, log, builds, the downloaded Natural Earth files. |

## `data_hm_vpn/` (the modules)

| File | What it does |
| --- | --- |
| `__init__.py` | Marks the folder as a Python package. |
| `config.py` | Version number (`__version__`), folders and constants. No Qt. |
| `launcher.py` | Menu entry: `--install` / `--uninstall`. Runs before Qt is loaded. No Qt. |
| `polkit.py` | The custom password window: the polkit policy and the small root helper. No Qt. |
| `i18n.py` | Translations: `t("key")` gives the text in the chosen language, with English as fallback. No Qt. |
| `language.py` | The language setting and the flags of the languages (the drop-down list is in the Settings panel). |
| `theme.py` | Light and Dark palettes, the small painted icons (also the cog) and the marks in the country list. |
| `settings.py` | `settings.ini` and the Light / Dark / System appearance setting. |
| `marks.py` | Favorites, the Discord and Reddit marks (`marks.json`) and the Recent list. |
| `mark_shapes.py` | Outline shapes for the Discord and Reddit marks. |
| `countries.py` | The 57 location codes and their English names (ISO alpha-2, except `uk`), and the 41 city / state servers in 11 countries (`CITIES`; `parent_of`, `cities_of`, `is_city`). A city server is a location like a country: its name goes after the @ (`hide.me@miami.service`). The US names carry the abbreviated state ("Miami, FL"; `STATE_OF` keeps the full state for the search). `SHORT` / `short_label(code)` is the short label of each city server ("LA", "NYC", "FRA1"), used by the Favorites / Recent chips. |
| `locations.py` | hide.me locations: the systemd units, the cached list and the server fetch. |
| `countrylist.py` | The country list: one row per location, painted by hand: the + / - box (a country with city servers) or the L connector (a city), the flag, the name and the marks. A click in the left strip is the mark "expand"; Right / Left open and close a country. |
| `widgets.py` | Small painted widgets shared by the panels: banners (also the Settings banner with the big cog), pills, chips, tabs, links and the smartphone-style `ToggleSwitch`. |
| `styledtabs.py` | `StyledTabs`: the neon-look tab widget of the Settings window and the Globe Advanced Settings. Its style sheet is put on again after a light <-> dark switch (a style sheet holds the colours of the first mode, and holds the widget's own palette back, so the widget is told through its window). |
| `overlays.py` | The pop-up panels over the window: About, Update, Settings (the cog button, four tabs: General = language, splash and update switches, Window Layout at startup, tray and IP options; VPN = the update-list button; Globe+Map; Installs = the hide.me CLI and the custom password message button), Favorites-full and Connecting. |
| `splash.py` | The start-up splash picture with its loading bar, and `SplashPicture`: the same picture without the bar, shown under the globe in the full window. |
| `updatecheck.py` | Asks GitHub in the background whether a newer release exists. |
| `updater.py` | The update engine (2.5), no Qt: the address of a release's files, the `.sha256` file, the download (with the checksum made on the way, https only, can be cancelled), the run of the new file with `--version`, and putting it in place (the installed copy replaced in one step with the old one kept as `.old`, or a portable file saved next to the old one). The test hook `HIDEME_UPDATE_TEST_DIR` makes a folder the "release". `version_tuple` lives here. |
| `updatepanel.py` | The update window (2.5): `UpdateJob` (the engine in a second thread), `UpdateBanner`, `BarArea` (the splash screen's loading bar, later the word COMPLETED) and `UpdateProgressOverlay` (the pop-up: the bar follows the real progress but takes at least 2 s, then fades and COMPLETED fades in; Cancel; nothing else closes it while it works). |
| `clicheck.py` | Checks that the hide.me CLI program is installed. |
| `conntimer.py` | The connection timer (2.1): asks systemd when the service went active (`systemctl show`, `--timestamp=unix`, or the monotonic clock on an old systemd) and keeps it, so the running time survives closing the window. No Qt. |
| `cliinstall.py` | The Install button for the hide.me CLI program (2.2, Settings > Installs): finds a terminal program (konsole, gnome-terminal, ...) and builds the command that runs hide.me's own install command (`clicheck.CLI_INSTALL_COMMAND`) in a temporary folder. Its installer asks for the password and the hide.me login, so it cannot run without a terminal. The main window starts it and looks every second whether the terminal is closed. |
| `trayicon.py` | The system tray (2.1): the icon (the program's icon with a green or red dot), its menu (Open window, Start = the place connected last / Stop, Quit), the tooltip with the status and the connection time (a 1 s timer that runs only while connected), and the option "Close button hides to the system tray". Made only when the option is on and the desktop has a tray. The window provides `tray_menu_state()` and `tray_toggle()`. A minimize-to-tray option was removed in 2.2: Wayland never reports a minimize. |
| `ipinfo.py` | The IP address block (2.3): `IpPanel` shows the public IPv4 and IPv6 address and the place (city, country, flag) under the connection status in both windows (the exit address while the VPN is connected, the real one when it is not), with a refresh button and an eye button that hides the addresses behind stars. The addresses come from hide.me's address service (`config.IP_V4_URL` / `IP_V6_URL`, plain text over https), the place from hide.me's address API (`config.IP_PLACE_URL`, JSON; it also fills an address that its own service did not give), asked in background threads at the start and about 2 s after every connect or disconnect; an answer from an older lookup is dropped. The log file says only that the check ran, never the addresses or the place. Settings > General can turn it off (no request at all). Painted buttons, no Qt Test, no Qt SVG. Since 2.4 the place line shows the provider (ISP) in grey after the place (`ElideLabel`, cut with "...", hidden by the eye) and in the tooltip, and `update_warning()` turns it amber with "(not through hide.me)" when the VPN is shown as connected but the API says `connected: false` (confirmed by a second look after `RETRY_MS`, or at once after the refresh button); `placeChanged` / `map_state()` serve the map. |
| `coordline.py` | The coordinates line of the IP block (2.5): what it says (`Lat 44.8125  ·  Long 20.4612`, stars when hidden, "not available") and what a click copies (`44.8125, 20.4612`: the two numbers only). No Qt; `ipinfo.IpPanel` draws the line. |
| `appinstall.py` | Install / uninstall of the AppImage into the system (2.5), no Qt: where the installed copy (`~/.local/bin/hideme-vpn-gui.AppImage`), the menu entry and its data folder are, whether it is installed, copying the settings over at install (kept ones stay), deleting them at uninstall, and the shell command that deletes them after a copy that uninstalled itself has ended. |
| `installpanel.py` | `InstallJob` (install / uninstall in a second thread), `UninstallOverlay` (the pop-up before an uninstall: Keep settings / Delete settings / Export settings as a zip) and `ChooseSettingsOverlay` (an install that finds two different sets of settings: use the installed ones or this copy's) (2.5). |
| `autostart.py` | Auto start at boot (2.5), no Qt: the entry `~/.config/autostart/hideme-vpn-gui.desktop` (the entry file is the truth; the Settings switch shows whether it is there), what it starts (the installed copy, else the running AppImage, else Python with the script), and `refresh()` that repairs it at every start, and the `--hidden` option (start in the tray without a window). |
| `autoupdate.py` | The Auto update option (2.5, Settings > General): `AutoUpdate` asks GitHub at start (and when the switch is turned on) and then every 24 hours, and runs the update engine in a second thread without a window; only for the installed copy; a failed release is remembered in `settings.ini` and not tried again by itself; QObject, QTimer and signals only. |
| `copyflash.py` | `CopyLabel` (2.5): the words of the IP block that are copied by a click. The click counts on the mouse release; `confirm()` flashes the words (a highlight painted by hand that fades out) and shows the "Copied" message at the mouse. |
| `warntest.py` | The temporary Test button (2.5) that shows the "not through hide.me" warning on purpose (the VPN taken as connected, the address API's answer as `connected: false`). `SHOW_BUTTON` hides it after the visual test; `HIDEME_WARN_TEST=1` brings it back. No Qt. |
| `placemap.py` | The map of the place under the globe (2.4), full window only: `PlaceMap` takes the splash picture's place (`RightPane.show_map`) when it is on in Settings > Globe+Map, the addresses are not hidden (the eye) and a place is known. The place comes from `IpPanel.map_state()` / `placeChanged` (the address API's lat / long, or the country's main city when it has none); green pin while the VPN is on, the globe's home colour when not. Two kinds (`settings.ini` [map] `show` default on, `type` `offline` default / `osm`): offline is drawn from `globe.bin` (land dots, coast, borders, the country's dots in the pin colour; always dark, scale `K` pixels per degree), the online one paints OpenStreetMap pieces and the credit link, and falls back to the offline map when no piece can be had; the `map/dark` setting (default on) makes the pieces dark on screen (`maptiles.darken`), the files on disk stay as they came. Static (no timer); nothing is built or asked for while it is not on screen. The log says only that pieces were asked for, never the place. No Qt Test, no Qt SVG. The plate beside the pin has a second line with the coordinates (`lat: 44.8125   long: 20.4612`, English like the globe's words; `coord_text()`, empty when the answer has no coordinates of its own). |
| `maptiles.py` | OpenStreetMap map pieces for the online map: tile maths (`position`, `layout`, zoom `ZOOM` = 7), `TileFetcher` (background threads, two at a time, own User-Agent, 8 s time-out, PNG check, disk cache `data_hm_vpn/tilecache/` kept a week, at most 300 files; an old piece is used when the server does not answer). `darken()` / `dark_color()` make a piece dark by changing its palette only. `config.OSM_TILE_URL` is a template, so tests point it at files. |
| `logfile.py` | The log file `hideme-vpn-gui.log`: always on, date and time on every line, rolls over at 1 MB. |
| `globedata.py` | Reads the globe map data from `globe.bin` (dots, borders, coastline, country outlines). No Qt. |
| `globecfg.py` | The globe's look and behaviour options: defaults, limits, saving in `settings.ini` (group `globe`). English only, never translated. No Qt. |
| `globelook.py` | The globe's colors (dark and light look, arc color duets), marker shapes and the 3D math (turning, arcs, angles). |
| `globenodes.py` | The places of the 41 city / state servers on the globe (latitude, longitude) and the one country node that is not a hub city: the general United States node, in the middle of the mainland. No Qt. |
| `globesoft.py` | The software globe: a dotted globe drawn with QPainter only (no OpenGL), the lightest of the two globes. Set home and exit, connect and disconnect; it turns, zooms, flies to the arc and can be clicked. |
| `globe3d.py` | The GPU 3D globe (Qt Quick 3D in a `QQuickWidget`): `Globe3D` is a `globesoft.GlobeView` that only draws differently (lit sphere, land texture made in a thread, arc as a tube, marker pictures); also the OpenGL format choice. Only imported when the 3D globe is wanted. |
| `globe3d.qml` | The Qt Quick 3D scene of `globe3d.py` (sphere, atmosphere, stars, arc, pins, markers, rings, names, zoom level). Shipped in the AppImage. |
| `globeegg.py` | A hidden extra (an Easter egg) for both globes: two transparent layers drawn with QPainter, plugged in by `globeegg.attach(view)` as `view.ufo` and `view.hint`. Nothing is said about what it does, on purpose. |
| `globeprobe.py` | Asks in a second process whether this computer can run the 3D globe (`child_main`; `child_command` picks what starts it: the Python inside an AppImage, because there `sys.executable` is the AppImage itself and would start the whole app again and again, and the environment variable `HIDEME_GLOBE_PROBE=1` makes `hideme-vpn-gui.py` do only the check), remembers the answer in `settings.ini` (`[probe3d]`, per Qt / platform / app version), marks `trying` so that a crash is remembered, and gives the line under "Globe Engine Type". |
| `globepanel.py` | The globe panel of the full window: the software or the 3D globe (it swaps them: `swap_view`), and the Test mode controls built as `test_page` for the Globe settings window. With Test mode off it shows the real home and the real connection. English only. |
| `globesettings.py` | The Globe Advanced Settings window: a panel that floats inside the main window, opens over the left half (never over the globe) and is dragged by its picture header (a globe and a cog, the title below; the tabs have a neon-blue outline). Tabs: Test mode, then the prototype's four tabs from `globetabs.py`. English only. |
| `globetabs.py` | The prototype's settings tabs Look, Zoom and motion, Colors, Arc and timing (sliders, check boxes, the 112-color palette button, Reset to defaults on every tab). Each control changes one option of the globe through `GlobePanel.set_option`, which draws it and saves it 0.6 s later (`globecfg.save_keys`). English only. |
| `layouts.py` | Where every widget of the main window goes: the compact and the full window (with the small `RightPane` that makes the globe square and puts the splash picture under it), and the switch between them. To change or add a layout, change or add a function here. |
| `flags.py` | The flag pictures as embedded base64 PNG (data only, large; artwork from flag-icons) and the code that draws them. Never open or print it in full. |

## `data_hm_vpn/` (data files)

| File | What it is |
| --- | --- |
| `globe.bin` | Binary map data for the globe, made from Natural Earth (public domain) with the scripts in `tools/` (`make_data.py`, then `make_globe_bin.py`). Do not edit by hand. |
| `locale/en.txt` | All English texts of the app. The master file: every new text goes here first. |
| `locale/el.txt`, `locale/hu.txt` | Greek and Hungarian translations. Texts missing here show in English. |
| `images/app_icon.png` | The app icon. |
| `images/splash.png` | The start-up splash picture. |
| `images/loading_bar.png` | The loading bar of the splash. |

## `tests/`

Run all with `QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh`. Everything runs against fake commands in a temporary home, so your real settings, systemd and VPN are never touched.

| File | What it does |
| --- | --- |
| `run_tests.sh` | Runs every suite and prints one line each. |
| `env.sh` | Builds the fake environment (fake home, fake installed hide.me CLI, fake polkit root). |
| `common.py` | Shared test helpers (`check`, `finish`, `load_gui`). |
| `fakes/` | Fake `systemctl`, `busctl`, `journalctl` and `pkexec`. |
| `README.md` | How the tests work. |
| `check_appimage.sh` | Smoke test of a built AppImage (also: a 3D engine setting must not make it start itself again and again). Also checks that the `.sha256` file next to it matches. |
| `render_screenshots.sh`, `render_screenshots.py` | Re-make the three README screenshots with fake data. The IP block and the map get fake answers from files (documentation addresses, a made-up provider), so the pictures show Belgrade, Serbia and no real address. |
| `render_wiki_images.sh`, `render_wiki_images.py` | Re-make the pictures of the wiki (all DARK, 2x, from the real app with fake data: the compact and the full window with numbered boxes, the Settings tabs, the update and uninstall windows, the IP block and the map). `bash tests/render_wiki_images.sh <folder>`, then copy the PNGs into the wiki clone. |
| `test_data.py` | Country data, embedded flags, version consistency across the repo files. |
| `test_docsmap.py` | `docs/MAP.md` lists every module and every test, and every area file exists. |
| `test_globedata.py` | The globe map file and its loader, including damaged and missing files. |
| `test_globe3d.py` | What is remembered about 3D, the check in a second process (also through a launcher that would start the whole app, like an AppImage does), the swap of the two globes in the panel; with OpenGL (run it under `xvfb-run`) also the 3D drawing, city exits and picking. |
| `test_globeegg.py` | The Easter egg: plugging into both globes, every moment drawn, where it starts, the layers stop when the globe is hidden; with OpenGL (run it under `xvfb-run`) also over the 3D globe. |
| `test_globesoft.py` | The globe options (limits, saving, damaged settings) and the software globe (connect, switch, disconnect, picking, looks, CPU saving). |
| `test_layouts.py` | The compact and full window, the window-switch button, the Settings panel and the Globe settings window, the globe panel, the real connection on the globe and Test mode. |
| `test_cli.py` | `--version`, `--install`, `--uninstall`. |
| `test_i18n.py` | Translation files, fallbacks and language discovery. |
| `test_language.py` | Choosing a language and the drop-down list in the Settings panel. |
| `test_clicheck.py` | The hide.me CLI check and its warning window. |
| `test_padded.py` | Long texts are never cut off, in every language. |
| `test_updatestart.py` | The option "Check for updates at start". |
| `test_autoupdate.py` | The Auto update option: the switch (off by default, greyed out without the installed copy, turning it on locks "Check for updates at start" on), a silent update of the installed copy (`.old` kept, no window, log line and tray message), the version window afterwards (already installed, no second Update button), the 24-hour rounds, up to date, no answer from GitHub, a bad checksum (nothing changed, not tried again by itself, the usual check opens the version window at the next start, a newer release is tried again), the update window and an auto update never running together, closing the program or switching off cancels a running update. |
| `test_update.py` | The update engine with a fake release folder and a small script as the new AppImage: the checksum file, the installed copy replaced (the old one kept as `.old`, a link or a copy), a portable file saved next to the old one, a wrong checksum, no checksum file, a file that does not start / says another version / does not answer, the same or an older version, cancel (before and in the middle), a running copy that keeps its file, the auto start entry after a portable update, uninstall removing `.old`. |
| `test_updatewindow.py` | The Update button of the version window (only with a newer release and as an AppImage) and the update window: Cancel and nothing else closes it, the bar never ahead of the clock (at least 2 s), working -> fading -> COMPLETED, the note for an installed and a portable update, a failure (nothing changed, the reason shown), Cancel in the middle, Cancel too late, the bar drawn at every value. |
| `test_conntimer.py` | The connection timer: the text, asking systemd (fake `systemctl show`), when it asks again, the clock in the window. |
| `test_settings_tabs.py` | The Settings window in four tabs (General, VPN, Globe+Map, Installs): what is on which tab, opens on General, the Tab key skips hidden tabs, nothing cut off, light <-> dark (closed and open). |
| `test_cliinstall.py` | The CLI install button: which terminal is chosen, the script run with a fake download and a fake `sudo` (temporary folder removed, failed download), the Settings line and button, no terminal (the window with the command opens), a fake terminal and the window noticing it was closed. |
| `test_layouts3d.py` | Compact <-> full: no widget changes its parent while the layouts change (the 2026-12-28 crash); under `xvfb-run` with `QT_QPA_PLATFORM=xcb` also the real 3D globe through size changes and light/dark. |
| `test_gas_theme.py` | Globe Advanced Settings after being opened once: switching light <-> dark still changes all of it (tab bar, tab pane), both directions. |
| `test_tray.py` | The option "Close button hides to the system tray": off by default, hide / bring back, Quit, logout, no tray, globe stops. |
| `test_ipinfo.py` | The IP address block: parsing the service's answer, both addresses, no IPv6, the eye (hidden stays hidden, remembered), copy by click, connect / disconnect (old answers dropped, names VPN / Real), the refresh button, the Settings switch (off: no request), compact and full window, the painted buttons. The addresses are files, never the network. |
| `test_ipwarn.py` | The provider (ISP) tooltip and the "not through hide.me" warning: the answer's True / False / None, the second look, the refresh button, hidden addresses, the log without place or provider. |
| `test_appinstall.py` | Install / uninstall into the system with a fake AppImage and the fake home: the copy and the menu entry, the settings that come along (kept ones win), keep / delete at uninstall, the installed copy that removes itself (deferred delete, then it closes), a failed install, a script (no button), and the Install / Uninstall button in Settings > Installs. |
| `test_autostart.py` | Auto start at boot: the entry and what it starts, the repair (file moved, installed in the meantime), what install / uninstall do to it, the switch in Settings > General (off by default, deleted by hand, a failure), and that every start repairs a stale entry. |
| `test_copyflash.py` | The click-to-copy answer: the click counts on the release (not on the press, not with the right button, not away from the label), the flash and its fade, the "Copied" message that stays after the button is up, nothing when the numbers are hidden or not available. Mouse driven with plain events, no Qt Test. |
| `test_coords.py` | The coordinates line (numbers, copy, eye, hidden, no numbers), the buttons right above the log, Settings > VPN (update button and its state line), and the Test button for the warning (on, back, refresh, hidden by `SHOW_BUTTON` / `HIDEME_WARN_TEST`). |
| `test_placemap.py` | The map under the globe: tile maths, disk cache, offline and online map, when it shows instead of the splash picture, the Globe+Map options, the log without the place. Pieces are files, never the network. |
| `test_logfile.py` | The log file. |
| `test_functional.py` | Button logic: start, switch, enable, disable, stop, search. |
| `test_errors.py` | Failure paths. |
| `test_status_ui.py` | Window title, footer and the status area. The footer's middle wording must be centred (compact and full). |
| `test_marks.py` | Marks, favorites, Recent. |
| `test_cities.py` | City / state servers: the table, the names (US state abbreviated) and short labels, the + / - box, rows, search (also by the full state), connected state, favorites and their chips, the globe. |
| `test_connecting.py` | The connecting panel. |
| `test_polkit.py` | The custom password window. |
| `test_theme.py` | Light, Dark and System appearance. |

## `packaging/`

| File | What it does |
| --- | --- |
| `build-appimage.sh` | Builds the portable AppImage (`dist/hideme-vpn-gui-<version>-x86_64.AppImage`). `APP_VERSION=0.1 bash packaging/build-appimage.sh` makes a test build that says it is version 0.1 (for trying the update; the repo files stay as they are). It also writes `dist/<AppImage name>.sha256` (`sha256sum` output, no folder in the name): attach it to the GitHub release; the update feature downloads it. |

## `tools/` (developer tools, not part of the app)

| File | What it does |
| --- | --- |
| `make_data.py` | Step 1: builds `globe_data.py` (dots in 3 levels, borders, coastline, country outlines, hub cities) from the Natural Earth GeoJSON files. Needs shapely and numpy. `python3 tools/make_data.py [folder with the GeoJSON files] [output file]`, default folder `tools/ne/`, default output `tools/globe_data.py` (both are in `.gitignore`). |
| `make_globe_bin.py` | Step 2: turns `globe_data.py` into `data_hm_vpn/globe.bin`. `python3 tools/make_globe_bin.py [globe_data.py] [globe.bin]`. Knows nothing of `globenodes.py`: the city / state spots and the US node are plain Python in `data_hm_vpn/globenodes.py`, not in `globe.bin`. |

Checked 2026-12-26: with the Natural Earth files from github.com/nvkelso/natural-earth-vector (folder `geojson`) the two steps give exactly the shipped `globe.bin`.

## Made by the app while it runs (never uploaded)

In `data_hm_vpn/` next to the app: `settings.ini` (your choices), `locations.json` (cached server list), `marks.json` (favorites and marks), `hideme-vpn-gui.log` and, with the online map, `tilecache/` (OpenStreetMap map pieces, at most 300 small files).

## Outside the repo (developer's computer only)

`~/MyProjects/ProjectHidemeVPN/globe_lab/`: the throwaway globe prototypes (`v1.0` to `v1.3`) and `CHANGES.txt`. The two map-data scripts now live in `tools/` in the repo (the lab copies are the old ones).

## Design notes

The design notes (how the pieces work together, and what was decided and why) moved on 2027-01-02 into one file per area in `docs/areas/`. `docs/MAP.md` says which area file belongs to which modules. Finished work is in `docs/ARCHIVE.md`; `roadmap.md` holds the open ideas and "Decided against, do not revisit".

