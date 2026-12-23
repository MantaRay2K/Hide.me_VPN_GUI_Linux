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
| `screenshot.png`, `screenshot-dark.png` | Light and dark window pictures for the README (made by `tests/render_screenshots.sh`). |
| `.gitignore` | Files git must not upload: settings, favorites, log, builds. |

## `data_hm_vpn/` (the modules)

| File | What it does |
| --- | --- |
| `__init__.py` | Marks the folder as a Python package. |
| `config.py` | Version number (`__version__`), folders and constants. No Qt. |
| `launcher.py` | Menu entry: `--install` / `--uninstall`. Runs before Qt is loaded. No Qt. |
| `polkit.py` | The custom password window: the polkit policy and the small root helper. No Qt. |
| `i18n.py` | Translations: `t("key")` gives the text in the chosen language, with English as fallback. No Qt. |
| `language.py` | The language setting and the language menu. |
| `theme.py` | Light and Dark palettes, the small painted icons and the marks in the country list. |
| `settings.py` | `settings.ini` and the Light / Dark / System appearance setting. |
| `marks.py` | Favorites, the Discord and Reddit marks (`marks.json`) and the Recent list. |
| `mark_shapes.py` | Outline shapes for the Discord and Reddit marks. |
| `countries.py` | The 57 location codes and their English names (ISO alpha-2, except `uk`). |
| `locations.py` | hide.me locations: the systemd units, the cached list and the server fetch. |
| `countrylist.py` | The country list: one row per location with flag, name and marks. |
| `widgets.py` | Small painted widgets shared by the panels: banners, pills, chips, tabs, links. |
| `overlays.py` | The pop-up panels over the window: About, Update, Favorites-full and Connecting. |
| `splash.py` | The start-up splash picture with its loading bar. |
| `updatecheck.py` | Asks GitHub in the background whether a newer release exists. |
| `clicheck.py` | Checks that the hide.me CLI program is installed. |
| `logfile.py` | The log file `hideme-vpn-gui.log`: always on, date and time on every line, rolls over at 1 MB. |
| `globedata.py` | Reads the globe map data from `globe.bin` (dots, borders, coastline, country outlines). No Qt. |
| `globecfg.py` | The globe's look and behaviour options: defaults, limits, saving in `settings.ini` (group `globe`). English only, never translated. No Qt. |
| `globelook.py` | The globe's colors (dark and light look, arc color duets), marker shapes and the 3D math (turning, arcs, angles). |
| `globesoft.py` | The software globe: a dotted globe drawn with QPainter only (no OpenGL), the lightest of the two globes. Set home and exit, connect and disconnect; it turns, zooms, flies to the arc and can be clicked. |
| `globepanel.py` | The globe panel of the full window: the software globe plus the Test mode row (Home, Exit, Connect, Disconnect, Auto demo). With Test mode off it shows the real home and the real connection. English only. |
| `layouts.py` | Where every widget of the main window goes: the compact and the full window, and the switch between them. To change or add a layout, change or add a function here. |
| `flags.py` | The flag pictures as embedded base64 PNG (data only, large; artwork from flag-icons) and the code that draws them. Never open or print it in full. |

## `data_hm_vpn/` (data files)

| File | What it is |
| --- | --- |
| `globe.bin` | Binary map data for the globe, made from Natural Earth (public domain) with the scripts in `globe_lab` (`make_data.py`, then `make_globe_bin.py`). Do not edit by hand. |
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
| `check_appimage.sh` | Smoke test of a built AppImage. |
| `render_screenshots.sh`, `render_screenshots.py` | Re-make the README screenshots with fake data. |
| `test_data.py` | Country data, embedded flags, version consistency across the repo files. |
| `test_globedata.py` | The globe map file and its loader, including damaged and missing files. |
| `test_globesoft.py` | The globe options (limits, saving, damaged settings) and the software globe (connect, switch, disconnect, picking, looks, CPU saving). |
| `test_layouts.py` | The compact and full window, the window-switch button, the globe panel, the real connection on the globe and Test mode. |
| `test_cli.py` | `--version`, `--install`, `--uninstall`. |
| `test_i18n.py` | Translation files, fallbacks and language discovery. |
| `test_language.py` | Choosing a language and the language menu. |
| `test_clicheck.py` | The hide.me CLI check and its warning window. |
| `test_padded.py` | Long texts are never cut off, in every language. |
| `test_updatestart.py` | The option "Check for updates at start". |
| `test_logfile.py` | The log file. |
| `test_functional.py` | Button logic: start, switch, enable, disable, stop, search. |
| `test_errors.py` | Failure paths. |
| `test_status_ui.py` | Window title, footer and the status area. |
| `test_marks.py` | Marks, favorites, Recent. |
| `test_connecting.py` | The connecting panel. |
| `test_polkit.py` | The custom password window. |
| `test_theme.py` | Light, Dark and System appearance. |

## `packaging/`

| File | What it does |
| --- | --- |
| `build-appimage.sh` | Builds the portable AppImage (`dist/hideme-vpn-gui-<version>-x86_64.AppImage`). |

## Made by the app while it runs (never uploaded)

In `data_hm_vpn/` next to the app: `settings.ini` (your choices), `locations.json` (cached server list), `marks.json` (favorites and marks) and `hideme-vpn-gui.log`.

## Outside the repo (developer's computer only)

`~/MyProjects/ProjectHidemeVPN/globe_lab/`: the throwaway globe prototypes (`v1.0` to `v1.3`), `CHANGES.txt`, `make_data.py` (builds `globe_data.py` from Natural Earth) and `make_globe_bin.py` (turns it into `globe.bin`).
