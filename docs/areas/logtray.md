# Area: log and tray

Read this file when you change the log file, the log window or the system tray icon and its menu.

**Modules**: `logfile.py`, `trayicon.py`.
**Tests**: `test_logfile.py`, `test_tray.py`.

## Rules to remember
- The log file `hideme-vpn-gui.log` (in `data_hm_vpn`, always on, no option, exact date and time on every line) rolls over at 1 MB and keeps `.1` to `.3`; it is ignored by git and by `--install`. It logs app open / close, option changes, favorites and marks, service start / stop / switch, enable / disable at boot and what the log window shows. It never holds IP addresses, providers or places.
- Log lines, console messages and the credit line stay English.
- A log spy in a test gets the text as `args[1]` of `logfile.event`.
- The log window is 118 px high (`LOG_HEIGHT`, see the window area).
- Tray (2.1 / 2.2): the icon is the program's icon with a green or red dot; option "Close button hides to the system tray" (off by default); tray menu Start (the place connected last) / Stop; the connection time is in the tooltip.
- DECIDED AGAINST: an option "minimize button hides the window to the tray" (tried and removed 2026-12-28). The reason is in the design note below and in `roadmap.md` ("Decided against, do not revisit").
- Open ideas (see `roadmap.md`): more tray menu entries (e.g. connect to a favorite place); a button to clean the log file.

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

### Design notes for 2.x (decided against, do not revisit)

**No "minimize to tray" option** (tried 2026-12-28 in the internal build 2.2, removed the same day). On KDE Plasma under Wayland the desktop draws the title bar itself and never tells Qt that the window was minimized (Qt bug QTBUG-74310, closed as "won't fix"). The app therefore never sees a minimize, and the taskbar entry cannot be hidden: the tray icon appeared, but the taskbar icon stayed. Running through XWayland (`QT_QPA_PLATFORM=xcb`) made it work, but the author found the app not very responsive there, so the option was dropped instead of forcing XWayland. What exists instead: the close button hides the window to the tray (option, 2.1) and the tray menu has Start (the place connected last) / Stop with the connection time in the tooltip (2.2). The list is also in `roadmap.md`, part "Decided against, do not revisit".
