# File structure

What every file in this repo is and what it does for the app. Keep this list up to date: when a file is added, renamed or removed, change it here in the same commit.

Only `hideme-vpn-gui.py` is a program file in the root; everything else the app needs is in `data_hm_vpn/`. Names starting with `test_` are tests (see `tests/README.md`).

## Root

| File | What it is |
| --- | --- |
| `hideme-vpn-gui.py` | The app: the main window (it makes the widgets; `layouts.py` places them), the unit scripts that talk to systemd, and `main()`. New features go into their own module in `data_hm_vpn/`, not in here. |
| `README.md` | The GitHub front page: what the app does, how to install and use it, how to add a language. |
| `CHANGELOG.md` | What changed in every release, newest first, with the release date. |
| `roadmap.md` | Ideas and to-dos. Finished items are ticked and carry the version and the date. |
| `STRUCTURE.md` | This file. |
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
| `countries.py` | The 57 location codes and their English names (ISO alpha-2, except `uk`), and the 41 city / state servers in 11 countries (`CITIES`; `parent_of`, `cities_of`, `is_city`). A city server is a location like a country: its name goes after the @ (`hide.me@miami.service`). |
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
| `copyflash.py` | `CopyLabel` (2.5): the words of the IP block that are copied by a click. The click counts on the mouse release; `confirm()` flashes the words (a highlight painted by hand that fades out) and shows the "Copied" message at the mouse. |
| `warntest.py` | The temporary Test button (2.5) that shows the "not through hide.me" warning on purpose (the VPN taken as connected, the address API's answer as `connected: false`). `SHOW_BUTTON` hides it after the visual test; `HIDEME_WARN_TEST=1` brings it back. No Qt. |
| `placemap.py` | The map of the place under the globe (2.4), full window only: `PlaceMap` takes the splash picture's place (`RightPane.show_map`) when it is on in Settings > Globe+Map, the addresses are not hidden (the eye) and a place is known. The place comes from `IpPanel.map_state()` / `placeChanged` (the address API's lat / long, or the country's main city when it has none); green pin while the VPN is on, the globe's home colour when not. Two kinds (`settings.ini` [map] `show` default on, `type` `offline` default / `osm`): offline is drawn from `globe.bin` (land dots, coast, borders, the country's dots in the pin colour; always dark, scale `K` pixels per degree), the online one paints OpenStreetMap pieces and the credit link, and falls back to the offline map when no piece can be had; the `map/dark` setting (default on) makes the pieces dark on screen (`maptiles.darken`), the files on disk stay as they came. Static (no timer); nothing is built or asked for while it is not on screen. The log says only that pieces were asked for, never the place. No Qt Test, no Qt SVG. |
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
| `check_appimage.sh` | Smoke test of a built AppImage (also: a 3D engine setting must not make it start itself again and again). |
| `render_screenshots.sh`, `render_screenshots.py` | Re-make the three README screenshots with fake data. |
| `test_data.py` | Country data, embedded flags, version consistency across the repo files. |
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
| `test_status_ui.py` | Window title, footer and the status area. |
| `test_marks.py` | Marks, favorites, Recent. |
| `test_cities.py` | City / state servers: the table, the + / - box, rows, search, connected state, favorites, the globe. |
| `test_connecting.py` | The connecting panel. |
| `test_polkit.py` | The custom password window. |
| `test_theme.py` | Light, Dark and System appearance. |

## `packaging/`

| File | What it does |
| --- | --- |
| `build-appimage.sh` | Builds the portable AppImage (`dist/hideme-vpn-gui-<version>-x86_64.AppImage`). `APP_VERSION=0.1 bash packaging/build-appimage.sh` makes a test build that says it is version 0.1 (for trying the update; the repo files stay as they are). |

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

## Design notes for 2.0 (how the pieces work together, and what was decided)

Written 2026-12-23 so that nothing is forgotten between chats. The master plan is the 2.0 section of `roadmap.md`.

**Map data and Morocco**
- `globe.bin` is made in three steps outside the app: Natural Earth GeoJSON (`ne_50m_admin_0_countries`, `ne_110m`/`ne_50m` `boundary_lines_land` and `coastline`, from github.com/nvkelso/natural-earth-vector, folder `geojson`) -> `tools/make_data.py` (needs shapely and numpy; makes `globe_data.py`) -> `tools/make_globe_bin.py` (makes `globe.bin`). Rebuilding with the same Natural Earth files reproduces the shipped `globe.bin` exactly (checked 2026-12-26).
- The scripts live in `tools/` since 2.0 and use paths relative to themselves (see the `tools/` table above).
- File format of `globe.bin`: `HMGLOBE1`, a count, a table of (name, offset, length) and zlib pieces (`meta` as JSON, `dotsN`, `ownerN`, `bordersN`, `coastN`, `o_<code>`). `globedata.py` reads a piece only when it is asked for and never crashes on a damaged file.
- 2026-12-23: Morocco (`ma`, hub city Casablanca, flag from flag-icons) replaced Saudi Arabia (`sa`), as in hide.me's list. A location the map does not know gets no marker and no error. Greek and Hungarian names for Morocco come at release.

**The globe**
- `globesoft.py` is the lab v1.3 globe drawn with QPainter only. Changes from the lab: dot levels are made when first needed (Low is the default), its own random generator, unknown codes are ignored, the Easter egg is not in this file (`globeegg.attach` plugs it in through `view.ufo` and `view.hint`; the globe panel calls it for every new globe).
- CPU rules: the timer stops when the globe is hidden; 60 frames a second only while dragging, flying, gliding or while the arc grows; otherwise 30. The idle spin (default 3 degrees a second since 2026-12-24, before that 6) keeps the globe busy while it is visible: about 10 ms a frame in the sandbox's software drawing. The default was decided with the options (see the end of this file).
- Globe options are English only, never in the locale files. They live in `settings.ini`, group `[globe]`; only values that differ from the defaults are written (`globecfg.py`). `home` ("" = the country of the computer's locale) and `test_mode` are kept by the panel.
- The globe's light or dark look follows the app's appearance (`GlobePanel.follow_theme`).
- Real connection on the globe: `set_hold(True)` makes the arc wait at its end until the real command is done; `snap_connected(code)` shows "connected" at once (window opened while connected). The window calls `real_selected`, `real_start`, `real_start_done`, `real_stop` and `real_state` of the panel; all of them do nothing while Test mode is on.
- The GPU 3D globe (2026-12-25, ported from `globe_demo_3d.py`): `Globe3D` subclasses the software `GlobeView`, so state, timing, camera, picking, arc timing and signals are the same code; only drawing differs (the marker, arc and label use `node_vec`, so a city exit works). It is a `QQuickWidget` over a transparent-to-mouse area; PyQt6 cannot use `QQuickRenderControl`, and a hidden QQuickWidget or QQuickView draws no 3D, so a real widget is the only way. **Known cost: the first time a QQuickWidget goes into a window that is already open Qt makes the platform window again (flicker; on Wayland KDE may place the new window itself).** Starting in the full window avoids it (the globe is made before the window is shown). Without OpenGL Qt Quick silently falls back to a software renderer that draws nothing: `on_swap` checks the graphics API and gives up. Format: the first one that works (Qt Quick 3D's choice, OpenGL 3.3 core, ES 3.0, ES 3.2, 3.3 compatibility, plain), found by the probe and then used directly (no more error 3009 messages).
- Engine logic (`globepanel.pick_engine`, `globeprobe.decide`): 2D Software = always 2D. Auto and 3D Hardware = the 3D globe if the stored answer says ok; no answer = the 2D globe starts at once, the probe runs in a second process (a tiny window may flash once) and the panel swaps to 3D when it passes; a bad answer or a crash (`trying` left behind) = 2D. Choosing 3D again in Settings forgets the answer and asks again. Difference between the two: 3D Hardware shows the reason in the Settings note when it is not possible; Auto says nothing. The state is carried over in a swap (options, home, exit, camera, connection).
- The AppImage keeps Qt Quick 3D: PyQt6 modules QtQml, QtQuick, QtQuickWidgets, QtQuick3D, QtNetwork; Qt libs Qml, QmlMeta, QmlModels, QmlWorkerScript, Quick, QuickWidgets, Quick3D, Quick3DRuntimeRender, Quick3DUtils, ShaderTools; qml folders QtQml, QtQuick, QtQuick3D (plugins only). `globe.bin` and `globe3d.qml` are copied too (they were not before). Use `BASE_IMAGE=... bash packaging/build-appimage.sh` when GitHub's API says 403.
- `globeegg.py` is the lab v1.3 Easter egg, copied as it was (the drawing is plain QPainter, so one copy serves both globes) plus `attach()`. `globepanel.install_view` calls `attach` for every new globe, so the code is loaded only with the full window. `Globe3D` is a `GlobeView`, so the hooks (`hint.check()` while it moves, `maybe_ufo` on a click) are inherited; `Globe3D.raise_layers()` keeps the layers above the Qt Quick picture. Differences from the lab: the layers stop and the show ends when the globe is hidden (no CPU in the compact window), and the clue goes on when the globe is shown again. Tested over both globes (`test_globeegg.py`, the 3D part under `xvfb-run`).

**Windows and layouts** (redesigned 2026-12-23 after the first draft was rejected)
- The main window makes every widget once. `layouts.py` only places them. **Never move a widget out of the window while the layouts change** (`layouts.drop_layout` deletes the old layout and leaves its widgets where they are): a 3D globe (QQuickWidget) that leaves its window and comes back crashes Qt Quick 3D (found 2026-12-28; `test_layouts3d.py` guards it). Compact is 500x700: the search bar with four small buttons (About, Settings cog, Appearance, Window size), the Favorites/Recent strip, the list, the status, the buttons and the log. Full is 1000x700: the same column on the left and, on the right, a `RightPane` (the globe as a square as wide as the pane, its top level with the search bar, and the splash picture in the space below it, bottom level with the log, centred under the globe). The footer runs under both halves. Each half has the window margin, so the globe is 482x482, not 500.
- Nested layouts inherit the spacing of their parent, so `layouts.spacing()` writes the same gap into every layout. If the left half of the full window ever stops looking like the compact window, look there first.
- First sizes: `layouts.SIZES`; narrowest: `layouts.MIN_WIDTH` (460 / 920); later each mode keeps the size it was left at (for the session).
- The log has a fixed height (`LOG_HEIGHT` in the main file): the space freed by the options that moved to Settings.
- The mode is saved in `settings.ini` as `layout`. Without `globe.bin` there is no full window (a line in the log).
- The cog opens `SettingsOverlay`: Language Selection (drop-down with flag and name), the switches "Show splash screen at start" and "Check for updates at start", "Window Layout at startup" (Full / Compact / Save on exit, saved as `layout_start`; "Save on exit", the default, uses the `layout` value that every window switch writes), the install / update / remove button of the custom password message with its one-line state (moved from About on 2026-12-24; its texts keep their `about.password_*` keys), and the Globe settings button (English only; greyed out with a hint in the compact window). The three text keys kept their old names (`main.splash`, `main.updates_at_start`, `main.updates_at_start_tip`) so the Greek and Hungarian files still fit.
- The saved globe options are only the ones that differ from the defaults, in `[globe]`. The globe is dark by default in every app look; "Light globe" in the Look tab is the user's own, saved choice (decided 2026-12-24; it no longer follows the app).
- Under the Globe Advanced Settings button the Settings panel has two globe options (English only): "Globe Engine Type" (Auto / 2D Software / 3D Hardware, saved as `globe/engine`, default 2D Software = the safe choice) and "Select your country for globe start point" (saved as `globe/home`; the list is the countries with map data = the hide.me countries, with flags; nothing saved = the country of the computer's locale). The engine value is used by the panel (see the engine logic above); under the engine box a grey line says what the chosen engine does on this computer.
- Later: an "Auto" item at the top of the start-country list when the geolocation option exists; all world countries in that list need new map data (a centre point and name per country, in `make_globe_bin.py`).
- Globe settings window: a child of the main window, not a separate window, because Wayland does not let an app place or move its own windows. It is closed when the window goes compact.
- On the globe the only text is the zoom level top left as a percentage (`GlobeView.draw_zoom_label`); the debug frame-rate line moved to the bottom left.
- In tests the offscreen screen is only 800x600, so `test_layouts.py` switches off `layouts.keep_on_screen`.

**Decisions and open questions (2026-12-23)**
- Decided: window-switch as a button; no slide-out animation for now; Test mode starts off; `tools/` folder with the two data scripts goes into the repo at release; flags come from lipis/flag-icons (credited in the README).
- Settled 2026-12-23: the globe area (a square on the right), Test mode (now in the Globe settings window), no language button. Decided 2026-12-24: the idle spin default is slow (3 degrees a second; in the compact window the globe is hidden, so nothing runs there, and there is no battery check), and the two globes keep the names "2D Software" and "3D Hardware".

**Working in a new chat**
- The sandbox has PyQt6 6.12 (yours is 6.11), so also check anything version-sensitive on your computer. Useful in the sandbox: `pip install PyQt6 shapely numpy pillow pyflakes`; tests with `QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh`.
- Upload `globe_lab_v1.3.zip` again when something more is ported from it, and `hideme_servers.md` for the city servers.
- Until the release pass, `en.txt` keeps four unused keys (`language.tooltip`, `main.language`, `main.single_note`, `main.single_tip`) because `el.txt` and `hu.txt` still have them and the language test fails on keys English lacks. Delete them from all three files at release.
- City servers (2026-12-24, changed 2026-12-24 after the first test): the list always holds the 57 countries and their 41 cities as items (98); a city row is hidden while its country is closed (`apply_filter`). A search shows the matching cities (and their country) whatever is open. `select_code` opens the country of a city that is picked from a chip, the Recent list or a pin on the globe. A city has the flag of its country (`flag_pixmap` asks `countries.parent_of`). A country row also says "connected" / "starts at boot" when one of its city servers does, so a closed country never hides it. Favorites, Recent and the Discord / Reddit marks accept city codes like country codes.
- Open countries are NOT remembered (decided 2026-12-24; the old `expanded` key is removed from `settings.ini` at start). Every start is all closed, except the country of a city server that is connected right now: it opens and the connected city is selected (`refresh_state(select=True)`). A city that only starts at boot selects its country row, which stays closed. The + / - box selects its country and keeps that row on the same line of the screen (`toggle_expand`, `keep_row_at`), so the list never jumps to an old selection. The box is 13 pixels (an odd size, so the sign is exactly in the middle).
- City nodes on the globe (2026-12-24): `globenodes.py` holds the 41 spots; `GlobeView.loc` has every country (name, lat, lon of its hub city) and every city (English name). `node_vec` is where a marker or the arc ends (the exit can be a city: its country lights up, the marker sits on the city, and the label says "Miami, Florida"); `pin_vec` is what is drawn as a pin and can be picked: countries first, then the cities, leaving out a place that has the same spot (within 0.15 degrees) as one already there (Paris, Berlin's Frankfurt servers, Amsterdam, Helsinki, London, Madrid, Zurich sit on their country's hub). A click on a state's pin selects that state in the list. `GlobePanel` passes city codes through; Test mode's boxes only have countries. Names of all countries (option) still show countries only.
- The general United States node (the US row) is at 41.55 N, 99.55 W: the middle of the 48 states (39.83 N, 98.73 W, worked out from the map dots without Alaska, Hawaii and islands) moved north-west so that it keeps at least 4.5 degrees from every state node (`globenodes.MIN_GAP`; the nearest, Kansas City, is 3.3 degrees from the plain middle). Other countries with city servers keep their hub city as the country node (Frankfurt for Germany and so on), which is the same spot as one of their city servers.

## Design notes for 2.x (decided against, do not revisit)

**No "minimize to tray" option** (tried 2026-12-28 in the internal build 2.2, removed the same day). On KDE Plasma under Wayland the desktop draws the title bar itself and never tells Qt that the window was minimized (Qt bug QTBUG-74310, closed as "won't fix"). The app therefore never sees a minimize, and the taskbar entry cannot be hidden: the tray icon appeared, but the taskbar icon stayed. Running through XWayland (`QT_QPA_PLATFORM=xcb`) made it work, but the author found the app not very responsive there, so the option was dropped instead of forcing XWayland. What exists instead: the close button hides the window to the tray (option, 2.1) and the tray menu has Start (the place connected last) / Stop with the connection time in the tooltip (2.2). The list is also in `roadmap.md`, part "Decided against, do not revisit".

## Design notes for 2.4 (the map under the globe)

- Layout balance: the log is 118 px (`LOG_HEIGHT`), so the list of countries gets about 218 px (7 rows) in the full window; the map is 482 x 164 px (the right pane under the 482 px globe, minus an 8 px gap) and fits at the 700 px window height, so the height stays 700 (720 was kept in mind, not needed).
- The map is hidden, and the splash picture shown, when the eye hides the addresses (a map would tell the place; the flag only tells the country), when the IP block is off, and when no place is known. While a new lookup runs the last place stays under a veil.
- Online map = a third party sees the address that asks and the area shown: the Settings note says so; offline is the default.
- Map texts are in `en.txt` (translated at the release); the tab name "Globe+Map" is English only like the globe settings.

## Design notes for 2.5

- Settings has four tabs: General, VPN, Globe+Map, Installs (the tab indexes moved: Globe+Map is 2, Installs is 3). The VPN tab is the home of the hide.me CLI's own options at 3.0; until then it holds the **Update list from hide.me** button (moved from the main window on 2026-12-30), a one-line state under it (`SettingsOverlay.show_list_state`: the main window's log is hidden by the Settings panel) and a centred text. The main window has no `btn_update`; it uses `settings_panel.btn_update`.
- The main window's column is now: search bar, Favorites / Recent, list, status block (CLI line, status, IP block), the four buttons, log. The coordinates line is the fourth line of the IP block (`ipinfo.IpPanel.coord_value`, not one of the lookup `ROWS`), so it has the same name column and goes away with the block. The numbers come from the same answer as the place (`lat`, `long`); a click copies `lat, lon` with four decimals only.
- Copying from the IP block: the labels are `copyflash.CopyLabel`. A message that Qt shows while the mouse button is down is closed again by the release, so the click counts on the release and `confirm()` shows the "Copied" message and starts the flash then.
- The Test button for the warning is temporary and hidden by default since the visual test (2026-12-30): it sits at the right end of the coordinates line only while `warntest.enabled()` (`HIDEME_WARN_TEST=1`); pressing it sets `IpPanel.simulated` (a made-up `connected: false`, the VPN taken as connected). A real lookup, a connect or a disconnect ends the test.
- Install / uninstall into the system (Settings > Installs, 2.5): only an AppImage can do it (`$APPIMAGE`). The installed copy always has the fixed name `~/.local/bin/hideme-vpn-gui.AppImage` (no version), so a later update can replace the file without the menu entry changing; the downloaded file is never touched or renamed. The copy is written under a temporary name and moved into place (a running copy cannot be written over). Settings stay portable: the copy has its own `data_hm_vpn` in `~/.local/bin`; install copies `settings.ini`, `locations.json` and `marks.json` there, but what is already there (kept at an earlier uninstall) wins. Uninstall asks Keep / Delete (`UninstallOverlay`). The installed copy that uninstalls itself cannot delete its settings while it runs (it still writes its log), so a small shell command deletes them after it has ended, and the window closes.
- Auto start at boot (Settings > General, 2.5): an XDG autostart entry, `~/.config/autostart/hideme-vpn-gui.desktop`. It works for the installed copy, for a portable AppImage and for the script. It always starts the installed copy when there is one (the fixed name survives updates), else the file that runs now. `autostart.refresh()` runs at every start with the option on and rewrites an entry that would start something else (so a moved file repairs itself the next time it is started by hand). Uninstall removes an entry that starts the installed copy; an entry that starts a portable file is left alone. The entry starts the normal window, or with `--hidden` (the option below) hidden in the tray.
- Two sets of settings at install (2.5): `appinstall.settings_differ()` names the settings files that both the installing copy and the installed copy's folder have with different content; then `ChooseSettingsOverlay` asks, and the answer is `overwrite_settings` for `launcher.install_launcher` (the copy's settings replace the installed ones, or the installed ones stay and only missing files are copied). Export at uninstall is `appinstall.export_settings()` (a zip of the three files, from the installed copy's folder). The file window is another window and takes the focus, which would close an overlay (an overlay closes when its window is deactivated): `Overlay.keep_open` stops that while the file window is open.
- Start hidden in the tray (2.5): the autostart entry's command line ends in `--hidden` (setting `autostart_hidden` in settings.ini, switch in Settings > General, greyed out unless auto start and the tray option are on). `main()` skips the splash for `--hidden`, then `Window.start_hidden()` keeps the window hidden when the tray icon is in use, else the window opens as usual (a program nobody can reach is worse than a window at login).
- The update (2.5, Update button of the version window): only an AppImage updates (`updater.can_update()`). What is replaced is what runs: the installed copy (fixed name, so the menu entry and the auto start entry never change), or, for a downloaded file, a new file with the new versioned name is saved next to it (the old file is never touched; if an auto start entry started the old portable file it is moved to the new one, `autostart.refresh(..., appimage=)`). Every step must work before the next: download (checksum made while it runs), checksum, `--version` of the new file in a normal environment (`updater.run_env`: nothing of the running AppImage, not the 3D probe variable), then one `os.replace`. The old installed copy is kept as `<name>.old` (a hard link, no second 57 MB; a copy when the disk cannot link); uninstall removes it. The bar of the update window never runs ahead of `MIN_MS` (2 s) and its words follow the bar, not the engine. The sha256 file comes from the same release as the AppImage, so it protects against a broken or cut-off download, not against a changed release (that is what the https connection to GitHub is for). Decided 2026-12-31: a portable file that updates does not update an installed copy that may exist next to it.
