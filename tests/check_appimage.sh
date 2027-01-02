#!/usr/bin/env bash
# Smoke-test a built AppImage (needs xvfb-run for the launch checks; they are skipped without it).
#   bash tests/check_appimage.sh dist/hideme-vpn-gui-1.5-x86_64.AppImage
# On a system without FUSE 2:  NO_FUSE=1 bash tests/check_appimage.sh <file>
set -u
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
A="$(realpath "${1:?usage: check_appimage.sh <AppImage>}")"
[ -n "${NO_FUSE:-}" ] && export APPIMAGE_EXTRACT_AND_RUN=1
bad=0
ok()   { echo "ok    $1"; }
fail() { echo "FAIL  $1"; bad=$((bad + 1)); }

want="${APP_VERSION:-$(sed -n 's/^__version__ = "\(.*\)".*/\1/p' "$REPO/data_hm_vpn/config.py")}"      # (APP_VERSION: a test build, see packaging/build-appimage.sh)
got="$("$A" --version 2>&1)"
[ "$got" = "Hide.me VPN GUI $want" ] && ok "--version -> $got" || fail "--version gave '$got' (expected $want)"

# the .sha256 file that goes to the GitHub release (made by packaging/build-appimage.sh) must match this AppImage
if [ -f "$A.sha256" ]; then
  ( cd "$(dirname "$A")" && sha256sum -c "$(basename "$A").sha256" >/dev/null 2>&1 ) && ok "the .sha256 file matches the AppImage" || fail "the .sha256 file does not match the AppImage"
else
  echo "skip  no .sha256 file next to the AppImage"
fi

# what is inside: language files and the translated menu entry, and none of your own files
ex="$FAKE_ROOT/extract"; mkdir -p "$ex"
( cd "$ex" && "$A" --appimage-extract >/dev/null 2>&1 )
inside="$ex/squashfs-root"
miss=""; for code in en el hu; do [ -f "$inside/data_hm_vpn/locale/$code.txt" ] || miss="$miss $code.txt"; done
[ -z "$miss" ] && ok "language files are inside (en, el, hu)" || fail "language files missing:$miss"
grep -rqs '^GenericName\[el\]=' "$inside" --include='*.desktop' && grep -rqs '^Comment\[hu\]=' "$inside" --include='*.desktop' \
  && ok "the app-menu entry has translated lines" || fail "the .desktop file has no GenericName[xx]/Comment[xx] lines"
miss=""; for f in globe.bin globe3d.qml globe3d.py globeprobe.py; do [ -f "$inside/data_hm_vpn/$f" ] || miss="$miss $f"; done
[ -z "$miss" ] && ok "the globe files are inside (map data, 3D scene)" || fail "globe files missing:$miss"
own="$(find "$inside/data_hm_vpn" -maxdepth 1 \( -name 'settings.ini' -o -name 'locations.json' -o -name 'marks.json*' -o -name 'hideme-vpn-gui.log*' -o -name 'tilecache' \))"
[ -z "$own" ] && ok "none of your own files are inside" || fail "personal files inside: $own"

launch() {   # launch <label> [env assignments...]: still running after 5 s means it started fine
  local label="$1"; shift
  if ! command -v xvfb-run >/dev/null; then echo "skip  $label (no xvfb-run)"; return; fi
  env -u QT_QPA_PLATFORM "$@" timeout 5 xvfb-run -a "$A" >"$FAKE_ROOT/launch.txt" 2>&1
  [ $? -eq 124 ] && ok "$label" || { fail "$label"; tail -n 8 "$FAKE_ROOT/launch.txt" | sed 's/^/        /'; }
}
launch "starts under a virtual X11 display"

dir="$(fc-list : file 2>/dev/null | grep -vi emoji | head -n1 | sed 's|/[^/]*:.*||')"
if [ -n "$dir" ]; then   # flags are embedded, so they must not depend on an emoji font
  printf '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><dir>%s</dir><cachedir>%s/fc</cachedir></fontconfig>' \
    "$dir" "$FAKE_ROOT" > "$FAKE_ROOT/nofonts.conf"
  launch "starts with no emoji font installed" "FONTCONFIG_FILE=$FAKE_ROOT/nofonts.conf"
fi

# the 2.0 bug: with a 3D engine chosen, the check in a second process started the whole AppImage again, again and again
if command -v xvfb-run >/dev/null; then
  loop="$FAKE_ROOT/loop"; mkdir -p "$loop/data_hm_vpn"; cp "$A" "$loop/app.AppImage"
  printf '[General]\nlayout=full\nlayout_start=full\n[globe]\nengine=3d\n' > "$loop/data_hm_vpn/settings.ini"
  before="$(pgrep -fc 'hideme-vpn-gui[.]py')"
  ( env -u QT_QPA_PLATFORM timeout 14 xvfb-run -a "$loop/app.AppImage" >/dev/null 2>&1 & )
  sleep 12
  during=$(( $(pgrep -fc 'hideme-vpn-gui[.]py') - before ))
  sleep 3
  [ "$during" -le 4 ] && ok "3D engine chosen: the app does not start itself again and again ($during processes)" \
    || fail "3D engine chosen: $during processes of the app are running (it starts itself again and again)"
else
  echo "skip  3D engine start-up check (no xvfb-run)"
fi

"$A" --install >/dev/null 2>&1
inst="$HOME/.local/bin/hideme-vpn-gui.AppImage"
[ -x "$inst" ] && [ "$("$inst" --version 2>&1)" = "Hide.me VPN GUI $want" ] && ok "--install copies a working AppImage" || fail "--install"
"$A" --uninstall >/dev/null 2>&1
[ ! -e "$inst" ] && ok "--uninstall removes it" || fail "--uninstall"

echo; [ $bad -eq 0 ] && echo "AppImage looks good." || { echo "$bad check(s) failed."; exit 1; }
