# Area: settings and languages

Read this file when you change the Settings window (its four tabs), the language setting, the translation files or how texts are written.

**Modules**: `settings.py`, `i18n.py`, `language.py`, `styledtabs.py`, `locale/en.txt`, `locale/el.txt`, `locale/hu.txt`; `SettingsOverlay` is in `overlays.py`.
**Tests**: `test_settings_tabs.py`, `test_i18n.py`, `test_language.py`, `test_padded.py`.

## Rules to remember
- Settings tab indexes: General 0, VPN 1, Globe+Map 2, Installs 3. The VPN tab will hold the hide.me CLI options at v3.0.
- The tests share one `settings.ini` in the fake home: a test that needs a clean option removes its keys first (see `forget()` in `tests/test_autoupdate.py`).
- Languages, while building: change ONLY `data_hm_vpn/locale/en.txt`. Greek (el) and Hungarian (hu) are not touched until the author says "release"; anything untranslated shows in English; the tests only print a note. Release pass: translate everything missing (compare `en.txt` with `el.txt` / `hu.txt`; the hide.me CLI is a "program", never a "client"), then run `HIDEME_RELEASE_CHECK=1 QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh`. el and hu are complete up to 2.5.
- The globe and map settings are English only and never in the locale files (see the globe area). Everything else new, including the map options, is localized only at "release". City names and short city labels are not in the locale files (English in `countries.py`).
- Log lines, console messages and the credit line stay English. The password window and the menu entry use the computer's language, not the app's.
- Hide.me is written with a capital H everywhere in the app (new texts too); only the AppImage file name stays `hideme-vpn-gui-X.Y-x86_64` (Linux file names are case sensitive), and commands / units / URLs (`hide.me@rs.service`, `hide.me/api`) stay as they are.
- Only left-to-right languages. Language files: `_name` line, polite form; country names may be translated with `country.<code>` keys; a new language file makes an installed custom password window "outdated" in About (one click on Update fixes it).
- Roadmap ideas: a version tag inside the settings file (future settings may be incompatible); the VPN tab with the hide.me CLI options (3.0).

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

**Windows and layouts** (redesigned 2026-12-23 after the first draft was rejected)

- The cog opens `SettingsOverlay`: Language Selection (drop-down with flag and name), the switches "Show splash screen at start" and "Check for updates at start", "Window Layout at startup" (Full / Compact / Save on exit, saved as `layout_start`; "Save on exit", the default, uses the `layout` value that every window switch writes), the install / update / remove button of the custom password message with its one-line state (moved from About on 2026-12-24; its texts keep their `about.password_*` keys), and the Globe settings button (English only; greyed out with a hint in the compact window). The three text keys kept their old names (`main.splash`, `main.updates_at_start`, `main.updates_at_start_tip`) so the Greek and Hungarian files still fit.

**Working in a new chat**

- Until the release pass, `en.txt` keeps four unused keys (`language.tooltip`, `main.language`, `main.single_note`, `main.single_tip`) because `el.txt` and `hu.txt` still have them and the language test fails on keys English lacks. Delete them from all three files at release.

### Design notes for 2.5

- Settings has four tabs: General, VPN, Globe+Map, Installs (the tab indexes moved: Globe+Map is 2, Installs is 3). The VPN tab is the home of the hide.me CLI's own options at 3.0; until then it holds the **Update list from hide.me** button (moved from the main window on 2026-12-30), a one-line state under it (`SettingsOverlay.show_list_state`: the main window's log is hidden by the Settings panel) and a centred text. The main window has no `btn_update`; it uses `settings_panel.btn_update`.
