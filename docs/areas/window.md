# Area: window and layouts

Read this file when you change the main window, the compact / full layouts, the footer, themes, the splash or the pop-up panels.

**Modules**: `hideme-vpn-gui.py` (main window, unit scripts, `main()`), `config.py` (version, folders, `CREDIT`), `layouts.py`, `widgets.py`, `theme.py`, `splash.py`, `overlays.py` (About, Update, Favorites-full, Connecting and the shared `Overlay` base; `SettingsOverlay` is described in the settings area).
**Tests**: `test_layouts.py`, `test_layouts3d.py`, `test_status_ui.py`, `test_theme.py`.

## Rules to remember
- The compact window must cost nothing for the globe: its code is only loaded the first time the full window is used, and the globe timer stops while it is hidden.
- Footer: two side cells of the same stretch and the middle credit with its own width (exactly centred whatever the font; `test_status_ui.py` measures it). The credit line (English only, in the footer and About) is `config.CREDIT` = "Developed by MantaRay2K with Claude AI assist".
- Wayland ignores window opacity, so paint fades; an app cannot place or move its own windows.
- The log is 118 px high (`LOG_HEIGHT`); the full window stays 700 px high.
- The offscreen test screen is narrow: after switching to the full window, resize it to `layouts.SIZES[FULL]` before taking a picture.
- `Overlay.keep_open` stops an overlay from closing while a file window is open.
- Tests reach moved names as `gui.<module>.NAME`.
- Open ideas (see `roadmap.md`): the compact layout at 3.0 uses the short city labels (`countries.short_label`); a third layout called Mini; big rounded corners (only if free); slide-out animation and shaped frameless windows (maybe).

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

**Windows and layouts** (redesigned 2026-12-23 after the first draft was rejected)

- The main window makes every widget once. `layouts.py` only places them. **Never move a widget out of the window while the layouts change** (`layouts.drop_layout` deletes the old layout and leaves its widgets where they are): a 3D globe (QQuickWidget) that leaves its window and comes back crashes Qt Quick 3D (found 2026-12-28; `test_layouts3d.py` guards it). Compact is 500x700: the search bar with four small buttons (About, Settings cog, Appearance, Window size), the Favorites/Recent strip, the list, the status, the buttons and the log. Full is 1000x700: the same column on the left and, on the right, a `RightPane` (the globe as a square as wide as the pane, its top level with the search bar, and the splash picture in the space below it, bottom level with the log, centred under the globe). The footer runs under both halves. Each half has the window margin, so the globe is 482x482, not 500.
- Nested layouts inherit the spacing of their parent, so `layouts.spacing()` writes the same gap into every layout. If the left half of the full window ever stops looking like the compact window, look there first.
- First sizes: `layouts.SIZES`; narrowest: `layouts.MIN_WIDTH` (460 / 920); later each mode keeps the size it was left at (for the session).
- The log has a fixed height (`LOG_HEIGHT` in the main file): the space freed by the options that moved to Settings.
- The mode is saved in `settings.ini` as `layout`. Without `globe.bin` there is no full window (a line in the log).
- In tests the offscreen screen is only 800x600, so `test_layouts.py` switches off `layouts.keep_on_screen`.

**Decisions and open questions (2026-12-23)**

- Decided: window-switch as a button; no slide-out animation for now; Test mode starts off; `tools/` folder with the two data scripts goes into the repo at release; flags come from lipis/flag-icons (credited in the README).

**Footer (2.5)**

- Three cells: the version link on the left, the credit in the middle (`config.CREDIT`, split into "Developed by" / the author link / "with Claude AI assist" by `hideme-vpn-gui.py`), the licence link on the right. The two side cells have the same stretch and the middle its own width, so the credit is exactly centred whatever the font (`test_status_ui.py` measures it); before, the middle had a stretch of 3 and could be pushed off-centre by a long wording. Only the words are clickable (the side cells are spacers).
