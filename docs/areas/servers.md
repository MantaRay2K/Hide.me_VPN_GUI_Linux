# Area: servers and connection

Read this file when you change the country / city list, Favorites and Recent, the Discord / Reddit marks, Start / Stop / Enable / Disable, the connecting window, errors, the password window (polkit) or the connection timer.

**Modules**: `countries.py`, `locations.py`, `countrylist.py`, `marks.py`, `mark_shapes.py`, `polkit.py`, `conntimer.py`, `flags.py` (data only, large base64: never print it).
**Tests**: `test_data.py`, `test_cities.py`, `test_functional.py`, `test_errors.py`, `test_marks.py`, `test_connecting.py`, `test_polkit.py`, `test_conntimer.py`.

## Rules to remember
- Location codes are ISO alpha-2, except `uk`; city / state servers use their server name and count as their country for flags. No emoji flags.
- City names (`countries.py`, English only, never in the locale files): US names write the state abbreviated ("Los Angeles, CA"; "Washington, D.C."); `STATE_OF` keeps the full state for the search. `countries.SHORT` / `short_label(code)` is the short label of each of the 41 city servers ("LA", "NYC", ...), used by the Favorites / Recent chips; the 3.0 compact layout is meant to use it too (roadmap). The big text of the connecting banner still shows the server code.
- The hide.me CLI is a "program", never a "client" (in Greek "client" means a customer).
- Log lines and console messages stay English; the password window and the menu entry use the computer's language.
- The list of hide.me servers (57 countries, 41 city servers in 11 countries, hostname pattern) is in the author's file `hideme_servers.md` (not in the repo): ask for it again when city servers change.
- The flag pictures in `flags.py` come from lipis/flag-icons (credited in the README); it is a separate read-only data file on purpose (saves tokens).
- On KDE the polkit password prompt always shows KDE's own lock icon, so only the custom message shows there. The password is asked once and KDE remembers it for a few minutes.
- `marks.json` (favorites, Discord / Reddit tags) sits in `data_hm_vpn` next to `settings.ini`; `settings.ini`, `locations.json` and `marks.json` never go into the repo or the AppImage.

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

**Working in a new chat**

- City servers (2026-12-24, changed 2026-12-24 after the first test): the list always holds the 57 countries and their 41 cities as items (98); a city row is hidden while its country is closed (`apply_filter`). A search shows the matching cities (and their country) whatever is open. `select_code` opens the country of a city that is picked from a chip, the Recent list or a pin on the globe. A city has the flag of its country (`flag_pixmap` asks `countries.parent_of`). A country row also says "connected" / "starts at boot" when one of its city servers does, so a closed country never hides it. Favorites, Recent and the Discord / Reddit marks accept city codes like country codes.
- Open countries are NOT remembered (decided 2026-12-24; the old `expanded` key is removed from `settings.ini` at start). Every start is all closed, except the country of a city server that is connected right now: it opens and the connected city is selected (`refresh_state(select=True)`). A city that only starts at boot selects its country row, which stays closed. The + / - box selects its country and keeps that row on the same line of the screen (`toggle_expand`, `keep_row_at`), so the list never jumps to an old selection. The box is 13 pixels (an odd size, so the sign is exactly in the middle).

### Design notes for 2.5

- Short names of the city servers (2.5, decided 2026-12-31): two names per place. The name shown nearly everywhere (lists, status line, hover texts, connecting window, log) writes the US state abbreviated ("Los Angeles, CA"; the other countries as hide.me lists them); search also finds the full state ("texas", "california") and the abbreviation ("tx"). The Favorites / Recent chips show the city abbreviation only (`countries.short_label`: "LA", "NYC", "SLC", "FRA1", "CAL"), because their flag already shows the country; five of the widest chips take about 400 of the 482 px of the row. The same table is meant for the compact layout of 3.0. The big text of the connecting banner still shows the server code in capitals (it fits).
