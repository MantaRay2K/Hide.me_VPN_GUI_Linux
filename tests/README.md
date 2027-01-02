# Tests

Headless tests for Hide.me VPN GUI. They need only `python3` and PyQt6. They never touch your real
`systemctl`, `pkexec`, Hide.me install, settings or home directory: every run uses fake commands from
[`fakes/`](fakes) and a throw-away `HOME`.

```bash
bash tests/run_tests.sh          # one line per suite
bash tests/run_tests.sh -v       # every individual check
bash tests/render_wiki_images.sh <folder>   # re-render the wiki pictures (dark, 2x), then copy them into the wiki clone
bash tests/render_screenshots.sh # re-render screenshot.png, screenshot-dark.png (compact) and screenshot-full-dark.png (full window), fake data
bash tests/check_appimage.sh dist/hideme-vpn-gui-2.5-x86_64.AppImage   # smoke-test a build (also checks the .sha256 file next to it)
```

Test another copy of the app (for example the one inside a built AppDir):
`HIDEME_GUI=build/AppDir/hideme-vpn-gui.py PYTHON="build/AppDir/usr/bin/python3.12 -s" APPDIR=$PWD/build/AppDir bash tests/run_tests.sh`

## Suites

| File | Covers |
|---|---|
| `test_data.py` | 57 countries, embedded flags decode, `uk` code, README/CHANGELOG match `__version__` |
| `test_docsmap.py` | the documentation map `docs/MAP.md`: every module and every test is listed, every area file exists and is named |
| `test_cli.py` | `--version`, `--install` / `--uninstall` (source mode and AppImage mode; your own settings, locations and marks are not copied) |
| `test_i18n.py` | translation files: format, English fallback, safe `{name}` filling, language list, same keys as English |
| `test_language.py` | choosing a language: saved in settings.ini, read at start, all texts redrawn at once, the language menu |
| `test_clicheck.py` | the hide.me CLI check: real check, animated status line, warning window, Start/Enable guard |
| `test_padded.py` | long texts (a fake language and every real one): nothing in the window or the panels may be cut off |
| `test_conntimer.py` | the connection timer: the text, asking systemd (fake `systemctl show`), when it asks again, the clock in the window, closing and reopening the window |
| `test_settings_tabs.py` | the Settings window in four tabs (General, VPN, Globe+Map, Installs): what is on which tab, opens on General, Tab skips hidden tabs, nothing cut off, light <-> dark (closed and open) |
| `test_gas_theme.py` | Globe Advanced Settings: after being opened once, a light <-> dark switch still changes all of it (both directions) |
| `test_tray.py` | the option "Close button hides to the system tray" (a tray is pretended): off by default, hide and bring back, Quit, logout, no tray, the globe stops while hidden |
| `test_ipinfo.py` | the IP address block (the two address services are pointed at files): parsing, both addresses, no IPv6, the eye, copy, connect / disconnect, refresh, the Settings switch, both windows |
| `test_ipwarn.py` | the provider (ISP) on the location line and in its tooltip, and the "not through hide.me" warning of the IP block (2.4): True / False / None answers, the second look before warning, the refresh button, the eye, the log without place or provider |
| `test_coords.py` | the coordinates line of the IP block (2.5: numbers, copy of the two numbers only, eye, no numbers), the buttons right above the log, Settings > VPN with the update button and its state line, and the temporary Test button for the warning |
| `test_appinstall.py` | install / uninstall into the system with a fake AppImage and the fake home (2.5): the copy, the menu entry, the settings that come along, keep / delete, the installed copy that removes itself, a failed install, and the Install / Uninstall button in Settings > Installs, the choice between two sets of settings, and the export at uninstall |
| `test_autostart.py` | auto start at boot (2.5): the entry and what it starts, the repair, what install / uninstall do to it, the switch in Settings > General, and the start hidden in the tray |
| `test_copyflash.py` | the click-to-copy answer of the IP block (2.5): the click counts on the release, the flash on the words and its fade, the "Copied" message that stays after the button is up, nothing when the numbers are hidden |
| `test_placemap.py` | the map of the place under the globe (2.4; the coordinates line on the plate, 2.5): tile maths and disk cache of OpenStreetMap pieces (files, never the network), the offline and the online map, when it shows instead of the splash picture (eye, Settings switch, IP option, no place), the dark map pieces and switch, the Globe+Map options, nothing but "pieces asked for" in the log |
| `test_cliinstall.py` | the Install button for the hide.me CLI program: the terminal that is chosen, the script with a fake download and fake `sudo`, the Settings line and button, no terminal, a fake terminal that is closed |
| `test_updatestart.py` | the option "Check for updates at start": off by default, saved, quiet check that opens the update panel only when there is news |
| `test_autoupdate.py` | the Auto update option (2.5): the switch and its greying, a silent update of the installed copy, the version window afterwards, the 24-hour rounds, a failed release not tried again by itself, no overlap with the update window, cancel at close and when switched off |
| `test_update.py` | the update engine (2.5) with a fake release folder: checksum file, installed copy replaced (`.old` kept), a portable file saved next to the old one, every way it can fail (nothing changed), cancel, the auto start entry, uninstall removing `.old` |
| `test_updatewindow.py` | the Update button of the version window and the update window (2.5): bar at least 2 s, working -> fading -> COMPLETED, failure, Cancel in the middle and too late |
| `test_logfile.py` | the log file hideme-vpn-gui.log: a whole run (start, close, crash), service actions, options, favorites and marks, errors, size limit, an unwritable folder |
| `test_functional.py` | Start / Stop / Enable / Disable, one-location-at-a-time, search, outside changes, list position at start |
| `test_errors.py` | failed start (+ journal tail), missing hide.me CLI program, cancelled password prompt, busy state |
| `test_globedata.py` | the globe's map data (`globe.bin`): countries, dots, borders, outlines |
| `test_globeegg.py` | the Easter egg on both globes (plugging in, drawing, start, stopping when hidden); with OpenGL (`xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_globeegg.py`) also over the 3D globe |
| `test_globesoft.py` | the globe options (limits, saving, damaged settings) and the software globe |
| `test_layouts.py` | compact and full window, the globe panel, the Settings panel and its globe options |
| `test_globe3d.py` | the 3D globe's check in a second process (also through a launcher that starts the whole app, like an AppImage: it must still answer), what is remembered about it, the swap of the two globes in the panel; with OpenGL (`xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_globe3d.py`) also the 3D drawing, city exits and picking. Without OpenGL it prints a note and tests the fall-back |
| `test_layouts3d.py` | going back and forth between compact and full: no widget may change its parent (a 3D globe that leaves its window crashed Qt Quick 3D, fixed 2026-12-28); with OpenGL (`xvfb-run -a env QT_QPA_PLATFORM=xcb python3 tests/test_layouts3d.py`) also the real 3D globe through dark/light and size changes |
| `test_cities.py` | city and state servers: names and short labels, the + / - list, search (also by state), marks, the chips, the globe spots |
| `test_status_ui.py` | window title, footer (and that its middle wording is centred), lock icons, flags in the status area, About and update windows (with a local stand-in for GitHub) |
| `test_theme.py` | Light / Dark / System, live desktop changes, persistence (`test_theme.py Windows` pretends a native style) |
| `test_marks.py` | favorite ★ and Discord/Reddit marks, Favorites / Recent tabs, `marks.json`, row look in both themes |
| `test_connecting.py` | the connecting window: opens, stays until the command ends, closes after a success, stays on an error |
| `test_polkit.py` | the root helper and its refusals, the policy, install / remove (into a temp folder), the About button |

## How the fakes work

`env.sh` copies `tests/fakes` into a temp folder (so file permissions don't matter), puts it first on `PATH`, and exports a temp state directory:

| Fake | Behavior |
|---|---|
| `systemctl` | tracks "active" units as files in `$FAKE_STATE` and "enabled" ones as symlinks in `$FAKE_UNITS/multi-user.target.wants`; `show` answers the start time (flag files `activating`, `no_timestamp_opt`; `since_<unit>`, `mono_<unit>`) |
| `pkexec` | runs the command as-is, with no root |
| `busctl` | answers the desktop's dark/light question from `$FAKE_SCHEME` (0 none, 1 dark, 2 light) |
| `journalctl` | prints `fake journal line` |

Failure switches (create a file in `$FAKE_ROOT`; `common.flag("name")` does it): `fail_start`
(start exits 1), `fail_notfound` (unit not found), `cancel_pkexec` (password dialog dismissed),
`slow` (start takes 1 s).

## Adding a test

Copy a small suite such as `test_errors.py`: `import common as t`, `gui = t.load_gui()`, build a
`QApplication` and a `gui.Window()`, drive the buttons with `t.click(app, w, w.btn_start)`, assert with
`check(...)`, and end with `t.finish()`. Then add one `run` line to `run_tests.sh`.

## Not covered (needs real hardware)

Real hide.me server codes and the online list, a Wayland window, KDE's dark/light setting through the
real portal, and a real polkit password prompt.

## Translations while building and at release

While a feature is built, only `en.txt` gets the new texts. A language that lacks a text shows it in English,
so the tests only print a note ("not translated yet"). Before a release, run the strict check, which fails
if any language lacks any English text:

```
HIDEME_RELEASE_CHECK=1 QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh
```
