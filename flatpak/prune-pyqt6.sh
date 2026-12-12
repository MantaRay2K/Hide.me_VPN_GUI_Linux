#!/bin/sh
# Remove the Qt modules this app never uses, roughly halving the installed size.
# Usage: prune-pyqt6.sh <install prefix, e.g. /app>
set -e
Q=$(find "$1" -type d -path '*-packages/PyQt6' | head -n1)
[ -n "$Q" ] || { echo "PyQt6 not found under $1, nothing to prune"; exit 0; }

# Python modules: keep only what the app imports
for f in "$Q"/*.abi3.so; do
  case "$(basename "$f")" in QtCore.abi3.so|QtGui.abi3.so|QtWidgets.abi3.so) ;; *) rm -f "$f";; esac
done
rm -f "$Q"/*.pyi
rm -rf "$Q/bindings" "$Q/uic" "$Q/lupdate" "$Q/Qt6/qml" "$Q/Qt6/qsci" "$Q/Qt6/translations" \
       "$Q/Qt6/libexec" "$Q/Qt6/metatypes" "$Q/Qt6/modules" "$Q/Qt6/resources"
rm -f "$1"/bin/pyuic6 "$1"/bin/pylupdate6 "$1"/bin/pyqt6-*

# Qt libraries: allowlist
( cd "$Q/Qt6/lib" && for f in *; do
    case "$f" in
      libQt6Core.so*|libQt6Gui.so*|libQt6Widgets.so*|libQt6DBus.so*|libQt6Network.so*|\
      libQt6OpenGL.so*|libQt6Svg.so*|libQt6Xml.so*|libQt6Concurrent.so*|libQt6XcbQpa.so*|\
      libQt6WaylandClient.so*|libQt6WlShellIntegration.so*|libicu*) ;;
      *) rm -rf "$f";;
    esac
  done )

# Qt plugins: allowlist
( cd "$Q/Qt6/plugins" && for d in *; do
    case "$d" in
      platforms|platformthemes|platforminputcontexts|xcbglintegrations|imageformats|iconengines|generic|\
      wayland-decoration-client|wayland-graphics-integration-client|wayland-shell-integration) ;;
      *) rm -rf "$d";;
    esac
  done
  cd platforms && for f in *; do
    case "$f" in libqxcb.so|libqwayland*.so|libqoffscreen.so) ;; *) rm -f "$f";; esac
  done )
echo "Pruned PyQt6 at $Q"
