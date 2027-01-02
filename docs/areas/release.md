# Area: tests, release and packaging

Read this file for anything about the tests, the sandbox, building the AppImage, the README / screenshots, the wiki and the release pass.

**Files**: `tests/` (`run_tests.sh`, `env.sh`, `common.py`, `fakes/`, `README.md`, `check_appimage.sh`, `render_screenshots.sh` + `.py`, `render_wiki_images.sh` + `.py`, `test_docsmap.py`), `packaging/build-appimage.sh`, `tools/`, `README.md`, `CHANGELOG.md`, `THIRD_PARTY_LICENSES.md`.

## Tests
- Run everything: `QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh` (39 runs; `test_theme.py` runs twice). They must also pass on the AppImage's own Python. To run ONE file by hand: `( source tests/env.sh && QT_QPA_PLATFORM=offscreen python3 tests/<file>.py | tail -2 )`.
- `tests/common.py` `finish()` uses `os._exit`; its `load_gui()` points every web address at files, so the tests never touch the network. `tests/env.sh` sets `HOME`, `XDG_CONFIG_HOME`, `HIDEME_POLKIT_ROOT` and fakes an installed hide.me CLI. After `source tests/env.sh` HOME is a fake folder: use absolute `/root/work/...` paths then.
- New modules and tests must not import `PyQt6.QtTest` or `QtSvg` (tests also run on the AppImage's Python): drive the mouse with plain `QMouseEvent` via `QApplication.sendEvent`.
- The sandbox PyQt6 can be newer than the author's (6.12 vs 6.11): make tests robust (list heights, fonts, text widths; a test must never depend on how wide a real place name is in a font).
- A spy on `subprocess.Popen` must only catch the program it is about.
- The offscreen test screen is narrow: after switching to the full window, resize it to `layouts.SIZES[FULL]` before taking a picture.
- The tests share one `settings.ini` in the fake home: a test that needs a clean option removes its keys first (`forget()` in `tests/test_autoupdate.py`).
- A single sandbox command is stopped after 300 s: run the whole suite (about 3 min) and the AppImage builds detached (`setsid nohup ... &`) and poll the output file. If a detached full run stops early (it once died after 34 of 38 suites), run the missing suites one by one.
- If PyQt6 is missing: `pip install PyQt6 pyflakes Pillow --break-system-packages`. The sandbox cannot open hide.me, cannot reach `tile.openstreetmap.org` and cannot run real KDE / polkit / Wayland: say what could not be tested. It CAN render Qt Quick 3D (see the globe area).
- `test_docsmap.py` checks that `docs/MAP.md` lists every module and every test and that every area file exists.

## AppImage
- Build: `bash packaging/build-appimage.sh` (about 40 s). python-appimage gets HTTP 403 from `api.github.com` in the sandbox: get the base image name with `curl -sL https://github.com/niess/python-appimage/releases/expanded_assets/python3.12 -o assets.html` and grep the href ending in `cp312-cp312-manylinux2014_x86_64.AppImage`, download it from `github.com/niess/python-appimage/releases/download/python3.12/<name>` keeping that exact name, `chmod +x` it and pass it with `BASE_IMAGE=/path`. The build prints the size and sha256 and writes `dist/<AppImage name>.sha256`; the update feature downloads that file and checks the AppImage against it. Build again after the LAST source change so the AppImage matches the repo.
- Check: `tests/check_appimage.sh` on it (`NO_FUSE=1`; it also checks the `.sha256` file). Run the tests with the AppImage's own Python: extract with `APPIMAGE_EXTRACT_AND_RUN=1 dist/<file> --appimage-extract`, then `HIDEME_GUI=<squashfs-root>/hideme-vpn-gui.py PYTHON="<squashfs-root>/opt/python3.12/bin/python3.12 -s" bash tests/run_tests.sh`. Send it as a card (57 MB).
- AppImages are not in git. A test build made with `APP_VERSION=0.1` makes four suites fail on their "older release" checks (expected).
- The AppImage keeps Qt Quick 3D (see the globe design notes).

## "Release" means
Version (`config.py` `__version__`, raised once per release; only 1.x / 2.x, never 1.x.y; ask the author for the number), README (screenshots via `tests/render_screenshots.sh`: compact light and dark side by side and the full window dark below, each with a centred caption; fake data, connected to Serbia, starts at boot Poland), CHANGELOG (dates on finished items; one entry `## X.Y (date)` with parts `### Release pass` and `### Build 2.x (finished ...)`; a test checks a `## X.Y` heading for the version), licences if needed (`THIRD_PARTY_LICENSES.md`), language pass (see the settings area), tests (with `HIDEME_RELEASE_CHECK=1`), tick `roadmap.md` (and move the finished items to `docs/ARCHIVE.md`), the AppImage (Claude builds it in the sandbox), and the WIKI on every big release. Never include `settings.ini`, `locations.json`, `marks.json`, `hideme-vpn-gui.log` or the tilecache folder. The README top picture is `readme_img.png` in the repo root (the author makes it). New splash: the author sends a PNG (already 256 colors, or shrink it with `pngquant`) as `data_hm_vpn/images/splash.png`. After the merge into main: `git tag -a vX.Y`, GitHub release with the AppImage + `.sha256` attached under their exact names (done in the browser; the author gets the release notes text from Claude). The author tests the batch on his computer BEFORE commit / merge / tag.

## README and pictures
- README and wiki: explain first how to do things with the GUI (buttons, Settings), and give the CLI commands only afterwards as a backup / last resort.
- README pictures: `tests/render_screenshots.sh` (3 pictures). Wiki pictures: `tests/render_wiki_images.sh <folder>` (18 pictures, all DARK, 2x, from the real app; numbered orange boxes; the settings windows are cut out of the window with a little dimmed window around). Both use fake data and made-up documentation addresses (203.0.113.x, 2001:db8::), never a real address.
- The README keeps its classic pair (compact light + dark, full window dark); the wiki is always dark.
- Wiki: copy the PNGs + pages into the wiki clone; wiki files are shared with the prefix `wiki_` and copied with `cp`. The wiki is redone on every big release. Wiki note (languages): the first time a real translation file is added, an installed custom password window shows as "outdated" in About. One click on Update, with your password, adds the translation. (The password window and the menu entry use the language of the computer, not the one chosen in the app.)
- README credits flag-icons (lipis) and Natural Earth; the flag pictures and map data are credited in `THIRD_PARTY_LICENSES.md`.

## Design notes (moved word for word from STRUCTURE.md on 2027-01-02)

**Working in a new chat**

- The sandbox has PyQt6 6.12 (yours is 6.11), so also check anything version-sensitive on your computer. Useful in the sandbox: `pip install PyQt6 shapely numpy pillow pyflakes`; tests with `QT_QPA_PLATFORM=offscreen bash tests/run_tests.sh`.
- Upload `globe_lab_v1.3.zip` again when something more is ported from it, and `hideme_servers.md` for the city servers.
