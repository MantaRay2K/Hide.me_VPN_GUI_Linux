# Area: IP block and map

Read this file when you change the IP address block, the coordinates line, click-to-copy, the "not through Hide.me" warning, the map under the globe or the map pieces.

**Modules**: `ipinfo.py`, `coordline.py`, `copyflash.py`, `warntest.py`, `placemap.py`, `maptiles.py`.
**Tests**: `test_ipinfo.py`, `test_ipwarn.py`, `test_coords.py`, `test_copyflash.py`, `test_placemap.py`.

## Rules to remember
- IP block (`data_hm_vpn/ipinfo.py`): the addresses come from `v4.myipstack.com` / `v6.myipstack.com`, the place from `https://hide.me/api/ip` (JSON: `locality`, `country_code`, `lat`, `long`, `ip`, `isp`, `connected`). Four lines: IPv4, IPv6, the place (+ the provider in grey; the eye button hides it) and the coordinates line (`coordline.py`: "Lat 44.8125 · Long 20.4612"; a click copies "44.8125, 20.4612" only).
- Clicking a copyable word copies on the mouse RELEASE and answers with a flash (`copyflash.CopyLabel`).
- Connected shown but the API says `connected: false`: the place line turns amber ("not through Hide.me"). The temporary Test button (`warntest.py`) is hidden by default (`HIDEME_WARN_TEST=1` shows it).
- Map under the globe (`placemap.py` + `maptiles.py`): full window only; offline (default) or OpenStreetMap pieces (tile cache of at most 300 files; own User-Agent, at most 2 connections, credit link). The "Dark map for OpenStreetMaps" switch. The plate beside the pin has a second line "lat: .. long: .." (`coord_text()`, empty when the answer has no coordinates). The words "lat:" and "long:" are English only.
- The log file never holds IP addresses, providers or places.
- hide.me's website is blocked for `web_fetch` and the sandbox cannot reach it (nor `tile.openstreetmap.org`; tests use files): the author gives the facts (DevTools screenshots, curl output).
- A test that drives the IP block's connected state must stop the window's polling timer (`w.timer.stop()`); a log spy gets the text as `args[1]` of `logfile.event`.
- Pictures (README / wiki) use made-up documentation addresses (203.0.113.x, 2001:db8::), never a real address.
- Open ideas (see `roadmap.md`): leak tests (buttons for hide.me's own check pages), map zoom, the opposite connected case (no VPN shown but the API says `connected: true`).

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

**Footer (2.5)**

- The map's plate (`placemap.paint_label`) shows `lat:` and `long:` in English; they are not in the locale files (like the globe's words).

### Design notes for 2.4 (the map under the globe)

- Layout balance: the log is 118 px (`LOG_HEIGHT`), so the list of countries gets about 218 px (7 rows) in the full window; the map is 482 x 164 px (the right pane under the 482 px globe, minus an 8 px gap) and fits at the 700 px window height, so the height stays 700 (720 was kept in mind, not needed).
- The map is hidden, and the splash picture shown, when the eye hides the addresses (a map would tell the place; the flag only tells the country), when the IP block is off, and when no place is known. While a new lookup runs the last place stays under a veil.
- Online map = a third party sees the address that asks and the area shown: the Settings note says so; offline is the default.
- Map texts are in `en.txt` (translated at the release); the tab name "Globe+Map" is English only like the globe settings.

### Design notes for 2.5

- The main window's column is now: search bar, Favorites / Recent, list, status block (CLI line, status, IP block), the four buttons, log. The coordinates line is the fourth line of the IP block (`ipinfo.IpPanel.coord_value`, not one of the lookup `ROWS`), so it has the same name column and goes away with the block. The numbers come from the same answer as the place (`lat`, `long`); a click copies `lat, lon` with four decimals only.
- Copying from the IP block: the labels are `copyflash.CopyLabel`. A message that Qt shows while the mouse button is down is closed again by the release, so the click counts on the release and `confirm()` shows the "Copied" message and starts the flash then.
- The Test button for the warning is temporary and hidden by default since the visual test (2026-12-30): it sits at the right end of the coordinates line only while `warntest.enabled()` (`HIDEME_WARN_TEST=1`); pressing it sets `IpPanel.simulated` (a made-up `connected: false`, the VPN taken as connected). A real lookup, a connect or a disconnect ends the test.
