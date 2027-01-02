# Map of the documentation

Start here. Read this file, then ONLY the area file(s) for the files you are about to change. Do not load the other areas.

## Areas

| Area file (`docs/areas/`) | Modules it covers | Tests |
| --- | --- | --- |
| `window.md` (main window, layouts, footer, themes, pop-up panels) | `hideme-vpn-gui.py`, `__init__.py`, `config.py`, `layouts.py`, `widgets.py`, `theme.py`, `splash.py`, `overlays.py` | `test_layouts.py`, `test_layouts3d.py`, `test_status_ui.py`, `test_theme.py` |
| `servers.md` (country / city list, Favorites, Recent, marks, Start / Stop, connecting window, errors, password window, connection timer) | `countries.py`, `locations.py`, `countrylist.py`, `marks.py`, `mark_shapes.py`, `polkit.py`, `conntimer.py`, `flags.py` | `test_data.py`, `test_cities.py`, `test_functional.py`, `test_errors.py`, `test_marks.py`, `test_connecting.py`, `test_polkit.py`, `test_conntimer.py` |
| `globe.md` (software and 3D globe, its options, Globe Advanced Settings, map data, Easter egg) | `globedata.py`, `globecfg.py`, `globelook.py`, `globenodes.py`, `globesoft.py`, `globe3d.py`, `globe3d.qml`, `globeegg.py`, `globeprobe.py`, `globepanel.py`, `globesettings.py`, `globetabs.py`, `globe.bin`, `tools/make_data.py`, `tools/make_globe_bin.py` | `test_globedata.py`, `test_globesoft.py`, `test_globe3d.py`, `test_globeegg.py`, `test_gas_theme.py` |
| `ipmap.md` (IP block, coordinates line, copy flash, connected warning, map under the globe) | `ipinfo.py`, `coordline.py`, `copyflash.py`, `warntest.py`, `placemap.py`, `maptiles.py` | `test_ipinfo.py`, `test_ipwarn.py`, `test_coords.py`, `test_copyflash.py`, `test_placemap.py` |
| `settings.md` (Settings window and its four tabs, language setting, translation files, wording rules) | `settings.py`, `i18n.py`, `language.py`, `styledtabs.py`, `SettingsOverlay` in `overlays.py`, `locale/*.txt` | `test_settings_tabs.py`, `test_i18n.py`, `test_language.py`, `test_padded.py` |
| `install.md` (hide.me CLI check / install, install to the system, auto start, update, auto update) | `launcher.py`, `appinstall.py`, `installpanel.py`, `autostart.py`, `updatecheck.py`, `updater.py`, `updatepanel.py`, `autoupdate.py`, `clicheck.py`, `cliinstall.py` | `test_cli.py`, `test_appinstall.py`, `test_autostart.py`, `test_update.py`, `test_updatewindow.py`, `test_updatestart.py`, `test_autoupdate.py`, `test_clicheck.py`, `test_cliinstall.py` |
| `logtray.md` (log file and window, system tray) | `logfile.py`, `trayicon.py` | `test_logfile.py`, `test_tray.py` |
| `release.md` (tests, sandbox, AppImage build, release pass, README pictures, wiki) | `tests/` infrastructure, `packaging/build-appimage.sh`, `tools/`, `README.md`, `CHANGELOG.md` | `test_docsmap.py` |

A change that touches two areas (for example a new Settings switch for the tray): read both area files.

## The other documents

- `STRUCTURE.md`: every file with one line. Grep it, do not read it whole.
- `roadmap.md`: the open ideas and "Decided against, do not revisit". Read the "Decided against" part at the start of every chat.
- `docs/ARCHIVE.md`: finished work (what, when, why). Grep it only when the history matters.
- `CHANGELOG.md`: the public list of changes per release.
- `tests/README.md`: how the tests work and what each one covers.

## Keeping the docs up to date (after every batch)

- New module: a row in `STRUCTURE.md`, its name in the table above (`test_docsmap.py` fails if it is missing) and a note in its area file.
- New test: a row in `STRUCTURE.md` and `tests/README.md`, its name in the table above, and a line in `tests/run_tests.sh`.
- A design decision or a rule to remember: the area file, not the project instructions. A decision about something finished: one line in part 1 of `docs/ARCHIVE.md` (what, when, why).
- An idea that is done and tested: move its line from `roadmap.md` to part 2 of `docs/ARCHIVE.md` with the version and date tag (`(v2.6, 2027-02-01)`); `roadmap.md` keeps only what is still to come.
- `CHANGELOG.md` gets a dated bullet in the newest `###` part for every change the user can see.

History: the design notes were written from 2026-12-23 in `STRUCTURE.md` "so that nothing is forgotten between chats"; on 2027-01-02 they were moved word for word into the area files.
