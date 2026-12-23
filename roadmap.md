# Roadmap

Every idea and to-do for hide.me VPN GUI lives here. `[ ]` means still to do. When something is finished it
gets ticked, crossed out and tagged with the version it was added in, for example `- [x] ~~Idea~~ (v1.3)`.

> For Claude: when asked what to do next, read this file and ignore everything that is ticked.

## 2.0 (the big one)

Built on the git branch `v2.0` (main stays at 1.5 until the release). Simple and stable first, extras after.
Globe settings are English only (never translated, never in the locale files). Everything else new is localized at "release".

- [ ] Branch `v2.0` and this roadmap committed
- [ ] Globe data as a small binary file (made from the approved globe_lab v1.3 `globe_data.py`) plus a loader module, no numpy, replaces nothing in 1.5
- [ ] hide.me's list changed: Saudi Arabia (`sa`) is gone and Morocco (`ma`) is new (still 57 countries). Update `COUNTRIES` in countries.py, the flags (add `ma`, drop `sa`), the globe data (needs `make_data.py`) and the language files at release; `tests/test_globedata.py` fails until the map knows every country of the list
- [ ] Software globe (QPainter dotted globe): the default and lightest; arc from home to exit, amber while connecting, green when connected
- [ ] GPU 3D globe (Qt Quick 3D); options menu lets me choose between the two (names to be decided)
  - [ ] Automatic fallback to the software globe if no OpenGL format works or Qt Quick 3D is missing (quiet probe in a child process, Qt Quick 3D's choice first, result remembered)
- [ ] Defaults in the app: dot detail Low, borders on, coastline on, marker size 1.5, show speed OFF; all globe values stored in `settings.ini`
- [ ] Advanced globe settings (the prototype tabs Connection, Look, Zoom and motion, Colors, Arc and timing, each with Reset to defaults), mostly hidden, English only
- [ ] Test mode (dummy mode) switch: on = I pick home and exit as in the prototype; off = Home, Exit, Connect/Disconnect and Auto demo greyed out, real values used
- [ ] Real Home = the country of the computer's locale, changeable in the options
- [ ] Two window modes, switched by a button/option (no slide-out animation): compact (today's window, also the fallback) and full (about 1000x700: left = Favorites row, Recent row, full list; right = globe on top, buttons/options/log below)
- [ ] Layout code in its own `layouts` module so layouts are easy to rearrange
- [ ] New settings button with a cog symbol next to About, language and theme (what it opens: designed together later)
- [ ] City servers: a country with several city servers gets a + before its flag (turns into -) that opens a sub list, indented like a tab with an L symbol, each city with its country's flag and the city name (41 cities in 11 countries: au, ca, fi, fr, de, it, nl, es, ch, uk, us; hostname `<city>.hideservers.net`; ask how the CLI is called for a city)
- [ ] Easter egg kept: zoom all the way out, click in space (UFO, cow, alien, Mulder and Scully); don't spoil it
- [ ] AppImage keeps the Qt Quick 3D parts (the build script prunes them now); report the new size
- [ ] Maybe: big rounded window corners, only if they cost no resources
- [ ] Release: `packaging/build-appimage.sh` must also copy `data_hm_vpn/globe.bin` (it only copies *.py, images and locale now), then check that file in `tests/check_appimage.sh`; also version, README, CHANGELOG, Natural Earth courtesy line (public domain map data), language pass (Greek, Hungarian), tests, AppImage
- [ ] Maybe: tray icon or Plasma widget
- [ ] Maybe: a theme inspired by the hide.me desktop app (Windows-app style)
- [ ] Update the wiki (it is only updated on special releases like 2.0)
  - Wiki note (languages): the first time a real translation file is added, an installed custom password window shows as "outdated" in About. One click on Update, with your password, adds the translation. (The password window and the menu entry use the language of the computer, not the one chosen in the app.)

## 2.x

- [ ] Option: show the exit IPs (IPv4 and IPv6) and the exact geolocation (the hide.me endpoint will be given later)
- [ ] A timer showing how long the VPN has been on
- [ ] Options window for the hide.me CLI settings
- [ ] Retro demoscene demo in the About window (code graphics and music), with greetings to fellow programmers and groups
- [ ] Sound effects for certain tasks
- [ ] Maybe: slide-out animation between compact and full window
- [ ] Maybe: shaped frameless windows (chamfered, wavy or fire edges) for About, splash or connecting window
- [ ] Install the hide.me CLI with the press of a button (the "hide.me CLI not found" window already shows the install command)

## Done

- [x] ~~Remove the Flatpak from everywhere: the `flatpak/` folder, the Flatpak mode, its tests and docs~~ (v1.5, started in the internal 1.4)
- [x] ~~Split the code into modules in `data_hm_vpn/`~~ (v1.5, started in the internal 1.4)
- [x] ~~Multi-language framework: language menu with flags, text files in `data_hm_vpn/locale/`, real Greek and Hungarian~~ (v1.5)
- [x] ~~At start, check that the hide.me CLI program is installed, and warn the user if it is missing~~ (v1.5)
- [x] ~~Option: check for updates when the app starts, and warn with the same pop-up window as clicking the version number~~ (v1.5)
- [x] ~~Save the built-in log to a file (now `hideme-vpn-gui.log`, always on, with exact date and time)~~ (v1.5)
- [x] ~~README top picture `readme_img.png`, made by the user, without a version number~~ (v1.5)
- [x] ~~Favorites (up to 5, ★ on each row) and Recent (last 5 connected countries) tabs~~ (v1.3)
- [x] ~~Discord and Reddit marks per country~~ (v1.3)
- [x] ~~Themed connecting window with flag and progress ring, open until the command finishes~~ (v1.3)
- [x] ~~Custom password message through a polkit policy and a small root helper, one-time install~~ (v1.3; KDE always shows its own lock icon)
- [x] ~~README: new top picture, hide.me CLI install steps, AppImage "Is executable" in the file manager~~ (v1.3)
