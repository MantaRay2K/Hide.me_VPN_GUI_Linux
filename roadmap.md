# Roadmap

Every open idea and to-do for hide.me VPN GUI lives here. `[ ]` means still to do. Finished work is NOT kept here: when an item is finished and the author has tested it, it is ticked and crossed out with the version and the date it was finished, for example `- [x] ~~Idea~~ (v2.6, 2027-02-01)`, and moved to `docs/ARCHIVE.md` (part 2). The archive also has the what, when and why of everything done.

> For Claude: when asked what to do next, read this file. Everything in it is still open.

## 2.x (open ideas)

Every finished item of 2.0 to 2.5 is in `docs/ARCHIVE.md`. Globe settings are English only (never translated, never in the locale files); everything else new is localized at "release".

- [ ] Maybe later: tell a software OpenGL (llvmpipe) from a real graphics card, so that Auto prefers the 2D globe there (PyQt6 cannot read the GL renderer name) (moved from 2.0 on 2026-12-29)
- [ ] Start-country list: an "Auto" item on top that takes the real country from hide.me's address API (`https://hide.me/api/ip`, `country_code`, see the done item about the IP address and place; the program already reads it in `ipinfo.py`); all world countries (needs map data with a centre point and name per country) (moved from 2.0 on 2026-12-29)
- [ ] Maybe: big rounded window corners, only if they cost no resources (moved from 2.0 on 2026-12-29)
- [ ] Install the hide.me CLI with a login form inside the app (user name and password fields, a nice GUI) instead of the terminal; needs the exact prompts and files of hide.me's installer / `hide.me token` (moved from 2.0 on 2026-12-29)
- [ ] More entries in the tray icon menu (Start / Stop and the connection time are done): for example connect to a favorite place (moved from 2.0 on 2026-12-29)
- [ ] Maybe: a `pyproject.toml` (name, version, licence, PyQt6 as a dependency). Only needed for `pipx install` / `pip install` or shared tool settings, so not sure it is needed; if added, it should read the version from `config.py` (moved from 2.0 on 2026-12-29)
- [ ] Maybe: a theme inspired by the hide.me desktop app (Windows-app style) (moved from 2.0 on 2026-12-29)
- [ ] A version tag inside the settings file (idea 2026-12-31, revisit later for fine tuning): future settings may not be compatible with older ones
- [ ] A button to clean the log file (idea 2026-12-31, a later version)
- [ ] Later idea (2026-12-31): a **Restart now** button after an auto update (the tray message / the version window), and a **rollback** button that puts the `.old` copy back
- [ ] Leak tests (idea from 2026-12-29, later version): a button for each of hide.me's own pages, opened in the browser: IP check https://hide.me/en/check, DNS leak test https://hide.me/en/dns-leak-test, WebRTC leak test https://hide.me/en/webrtc-leak-test (WebRTC is a browser feature, so the app can only open the page). Maybe also a general security leak check inside the app (IPv4 / IPv6 address, DNS servers in use, IPv6 leak, kill switch / leak protection state), with a short green / red result
- [ ] Investigate hide.me's multi-hop: can it be used from the Linux CLI, and how? (The "only one location at a time" note left the main window on 2026-12-23 because two connections are not possible for now.)
- [ ] Retro demoscene demo in the About window (code graphics and music), with greetings to fellow programmers and groups
- [ ] Sound effects for certain tasks
- [ ] Maybe: slide-out animation between compact and full window
- [ ] Maybe: shaped frameless windows (chamfered, wavy or fire edges) for About, splash or connecting window

## 3.x

Ideas for later (nothing started):

- [ ] For 3.0: the compact layout uses the short city labels (`countries.short_label`) where room is tight
- [ ] Options window for the hide.me CLI settings (its place is the VPN tab of the Settings, added at 2.5 with the text "Complete VPN Options coming at v3.0")
- [ ] A desktop widget (for the Plasma desktop) with an install / uninstall button for it that works from the user's own files, no root needed (was "Maybe: a Plasma widget" in 2.0; moved on 2026-12-29)
- [ ] A third window layout called Mini, for just the basics
- [ ] Map zoom: zoom in and out on the map under the globe (idea listed in the project status on 2027-01-02; no design yet)
- [ ] The opposite connected case: the program shows no VPN but hide.me's address API says `connected: true` (idea listed in the project status on 2027-01-02; no design yet; the known case is the amber "not through Hide.me" line)

## Decided against, do not revisit

Things that were tried or weighed and rejected on purpose. Do not suggest them again unless the author brings them back himself.

- **Option "minimize button hides the window to the system tray"** (tried and removed 2026-12-28, v2.2 internal build). Why: on KDE Plasma under Wayland the desktop draws the title bar and never tells Qt that the window was minimized (Qt bug QTBUG-74310, closed as "won't fix"), so the app cannot know it was minimized and cannot hide its taskbar entry: the tray icon appears but the taskbar icon stays. Running the app through XWayland (`QT_QPA_PLATFORM=xcb`) made the option work, but the author found the app not very responsive there, so he chose to remove the option instead. What stays: the close button can hide the window to the tray (v2.1), and the tray menu has Start / Stop. The same reason is in `STRUCTURE.md` (design notes for 2.x).
