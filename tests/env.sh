# Sourced by the other scripts. Builds a throw-away fake environment, so tests never touch the
# real systemd, polkit, hide.me, your settings or your home directory.
_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(dirname "$_HERE")"
PYTHON="${PYTHON:-python3}"                       # may include flags, e.g. "python3 -s"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"   # keep the real font cache: faster
FAKE_ROOT="$(mktemp -d)"
trap 'rm -rf "$FAKE_ROOT"' EXIT
export FAKE_ROOT FAKE_STATE="$FAKE_ROOT/state" FAKE_UNITS="$FAKE_ROOT/units" \
       FAKE_SCHEME="$FAKE_ROOT/scheme"
export HOME="$FAKE_ROOT/home" XDG_CONFIG_HOME="$FAKE_ROOT/config"
export HIDEME_POLKIT_ROOT="$FAKE_ROOT/polkit-root"   # --install-polkit writes here, never into the real /usr
# Use *copies* of the fakes: works even where the exec bit is lost (GitHub web upload, some mounts).
mkdir -p "$FAKE_ROOT/bin" && cp "$_HERE"/fakes/* "$FAKE_ROOT/bin/" && chmod +x "$FAKE_ROOT"/bin/*
export PATH="$FAKE_ROOT/bin:$PATH"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"

reset_env() {   # clean slate: no active/enabled units, no saved settings, no failure flags
  rm -rf "$FAKE_STATE" "$FAKE_UNITS" "$XDG_CONFIG_HOME" "$HOME" "$HIDEME_POLKIT_ROOT"
  mkdir -p "$FAKE_STATE" "$FAKE_UNITS/multi-user.target.wants" "$XDG_CONFIG_HOME" "$HOME"
  rm -f "$FAKE_ROOT"/fail_start "$FAKE_ROOT"/fail_notfound "$FAKE_ROOT"/cancel_pkexec "$FAKE_ROOT"/slow "$FAKE_ROOT"/activating "$FAKE_ROOT"/no_timestamp_opt "$FAKE_ROOT"/since_* "$FAKE_ROOT"/mono_*
  echo 0 > "$FAKE_SCHEME"
  touch "$FAKE_UNITS/hide.me@.service"     # the hide.me CLI counts as installed
}
reset_env
