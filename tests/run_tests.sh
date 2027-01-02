#!/usr/bin/env bash
# Headless test suite for hide.me VPN GUI. Needs python3 + PyQt6; no real systemd, polkit,
# hide.me or display. Everything runs against fake commands (see tests/fakes) in a temp home.
#
#   bash tests/run_tests.sh             one line per suite
#   bash tests/run_tests.sh -v          every single check
#   HIDEME_GUI=/path/to/hideme-vpn-gui.py PYTHON="/path/to/python -s" bash tests/run_tests.sh
#                                       test another copy, e.g. the one inside a built AppDir
set -u
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
VERBOSE=0; [ "${1:-}" = "-v" ] && VERBOSE=1

if ! $PYTHON -c "import PyQt6.QtWidgets" 2>/dev/null; then
  echo "PyQt6 is not available for '$PYTHON'. Install it (sudo dnf install python3-pyqt6) or set PYTHON." >&2
  exit 2
fi

fails=0
run() {   # run <title> <test file> [args...]
  local title="$1" file="$2"; shift 2
  reset_env
  $PYTHON "$_HERE/$file" "$@" > "$FAKE_ROOT/out.txt" 2>&1
  local code=$?
  grep -v 'propagateSizeHints\|does not support raise\|grabbing the keyboard' "$FAKE_ROOT/out.txt" > "$FAKE_ROOT/clean.txt"
  local summary; summary="$(grep -E '^== ' "$FAKE_ROOT/clean.txt" | tail -n1)"
  if [ $code -eq 0 ]; then
    printf 'ok    %-34s %s\n' "$title" "${summary#== }"
  else
    printf 'FAIL  %-34s %s\n' "$title" "${summary#== }"
    grep -E '^FAIL' "$FAKE_ROOT/clean.txt" | sed 's/^/        /'
    [ -z "$summary" ] && tail -n 15 "$FAKE_ROOT/clean.txt" | sed 's/^/        /'
    fails=$((fails + 1))
  fi
  [ $VERBOSE -eq 1 ] && grep -E '^(PASS|FAIL|SKIP|#)' "$FAKE_ROOT/clean.txt" | sed 's/^/        /'
}

run "data, flags, version consistency" test_data.py
run "documentation map (docs/MAP.md)"    test_docsmap.py
run "command line (--version/--install)" test_cli.py
run "languages (translation files)"      test_i18n.py
run "language setting and menu"          test_language.py
run "Hide.me CLI check and warning"        test_clicheck.py
run "long texts (nothing cut off)"         test_padded.py
run "check for updates at start"           test_updatestart.py
run "update engine (download, check, put in place)" test_update.py
run "update button and update window"      test_updatewindow.py
run "auto update (installed copy)"         test_autoupdate.py
run "connection timer"                     test_conntimer.py
run "system tray option"                   test_tray.py
run "IP address block"                     test_ipinfo.py
run "IP provider tooltip and warning"      test_ipwarn.py
run "coordinates, VPN tab, test button"    test_coords.py
run "copy flash and Copied message"        test_copyflash.py
run "install to the system (AppImage)"     test_appinstall.py
run "auto start at boot"                   test_autostart.py
run "map of the place under the globe"     test_placemap.py
run "GAS light/dark switch"                test_gas_theme.py
run "Settings in four tabs"                test_settings_tabs.py
run "install the Hide.me CLI button"       test_cliinstall.py
run "log file"                             test_logfile.py
run "globe map data"                      test_globedata.py
run "software globe and its options"      test_globesoft.py
run "compact and full window, globe panel" test_layouts.py
run "3D globe, its check, engine swap"     test_globe3d.py
run "window switch with the globe"         test_layouts3d.py
run "Easter egg on both globes"            test_globeegg.py
run "buttons and status logic"          test_functional.py
run "error handling"                    test_errors.py
run "status area, title, footer"        test_status_ui.py
run "favorites, marks, recent"          test_marks.py
run "city / state servers"              test_cities.py
run "connecting panel"                  test_connecting.py
run "password window (polkit)"          test_polkit.py
run "appearance (Fusion, like AppImage)" test_theme.py
run "appearance (native style)"         test_theme.py Windows

echo
if [ $fails -eq 0 ]; then echo "All suites passed."; else echo "$fails suite(s) failed."; exit 1; fi
