#!/usr/bin/env bash
# Build the Hide.me VPN GUI AppImage (x86_64) from the files in this repo.
#
#   bash packaging/build-appimage.sh
#
# Output: dist/hideme-vpn-gui-<version>-x86_64.AppImage   (version comes from the script)
# Test build for the update feature (2.5): APP_VERSION=0.1 bash packaging/build-appimage.sh makes an AppImage that says it is
#         version 0.1 (name and --version; the files in the repo stay as they are), so that it can update itself to a newer one.
# Needs:  python3 (with venv), curl, internet access. FUSE is NOT needed.
# How:    python-appimage supplies a relocatable Python 3.12; PyQt6 is pip-installed into it;
#         unused Qt parts are pruned (340 MB -> ~140 MB); appimagetool + the new static
#         "type2" runtime pack it as a zstd-compressed AppImage (no libfuse2 needed to build).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$REPO/build"
DIST="$REPO/dist"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/hideme-vpn-gui-build"
PYTHON_VERSION="3.12"
# BASE_IMAGE=/path/python3.12.x-cp312-cp312-manylinux2014_x86_64.AppImage uses a downloaded Python image (when GitHub's API says 403)
PYQT6_VERSION="${PYQT6_VERSION:-6.12.1}"      # pinned for repeatable builds; override to upgrade
APP_ID="hideme-vpn-gui"
VERSION="${APP_VERSION:-$(python3 "$REPO/$APP_ID.py" --version | awk '{print $NF}')}"
[[ "$VERSION" =~ ^[0-9]+(\.[0-9]+)*$ ]] || { echo "!! the version '$VERSION' is not a number like 2.5"; exit 1; }
OUT="$APP_ID-$VERSION-x86_64.AppImage"

echo "==> Building $OUT (PyQt6 $PYQT6_VERSION, Python $PYTHON_VERSION)"
rm -rf "$WORK"
mkdir -p "$WORK/recipe" "$WORK/out" "$DIST" "$CACHE"

# ---- 1. recipe for python-appimage ---------------------------------------------------
cat > "$WORK/recipe/entrypoint.sh" <<'EOS'
#! /bin/bash
{{ python-executable }} -s "${APPDIR}/hideme-vpn-gui.py" "$@"
EOS
echo "PyQt6==$PYQT6_VERSION" > "$WORK/recipe/requirements.txt"
cp "$REPO/data_hm_vpn/images/app_icon.png" "$WORK/recipe/$APP_ID.png"
# GenericName / Comment in English plus one line per built-in language (GenericName[el]=..., Comment[hu]=...),
# made by the app's own launcher module from the language files, so the app menu speaks the computer's language
DESKTOP_TEXTS="$(PYTHONPATH="$REPO" python3 - <<'EOP'
from data_hm_vpn import launcher
print(launcher.desktop_lines("GenericName", "desktop.generic_name", "VPN Control"))
print(launcher.desktop_lines("Comment", "desktop.comment", "Start, stop and enable Hide.me VPN locations"))
EOP
)"
cat > "$WORK/recipe/$APP_ID.desktop" <<EOS
[Desktop Entry]
Type=Application
Name=Hide.me VPN
$DESKTOP_TEXTS
Exec=$APP_ID
Icon=$APP_ID
Terminal=false
Categories=Network;Security;
StartupWMClass=$APP_ID
X-AppImage-Version=$VERSION
EOS

# ---- 2. Python + PyQt6 AppDir ----------------------------------------------------------
python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q python-appimage
( cd "$WORK/out" &&
  "$WORK/venv/bin/python-appimage" build app -p "$PYTHON_VERSION" -l manylinux2014_x86_64 ${BASE_IMAGE:+-b "$BASE_IMAGE"} \
      --no-packaging "$WORK/recipe" -x "$REPO/$APP_ID.py" )
mv "$WORK"/out/*-x86_64 "$WORK/AppDir"
APPDIR="$WORK/AppDir"
# code, images and language files (only .py, .png and locale/*.txt: never your own settings, marks or log file)
mkdir -p "$APPDIR/data_hm_vpn/images" "$APPDIR/data_hm_vpn/locale"
cp "$REPO"/data_hm_vpn/*.py "$REPO"/data_hm_vpn/*.qml "$REPO"/data_hm_vpn/globe.bin "$APPDIR/data_hm_vpn/"   # code, the 3D scene and the map data
cp "$REPO"/data_hm_vpn/images/*.png "$APPDIR/data_hm_vpn/images/"
cp "$REPO"/data_hm_vpn/locale/*.txt "$APPDIR/data_hm_vpn/locale/"
if [ -n "${APP_VERSION:-}" ]; then      # a test build with another version number (only the copy in the AppDir changes)
  sed -i "s/^__version__ = \".*\"/__version__ = \"$APP_VERSION\"/" "$APPDIR/data_hm_vpn/config.py"
  grep -q "^__version__ = \"$APP_VERSION\"" "$APPDIR/data_hm_vpn/config.py" || { echo "!! could not set the test version"; exit 1; }
  echo "==> TEST BUILD: this AppImage says it is version $APP_VERSION"
fi
for code in en el hu; do
  [ -f "$APPDIR/data_hm_vpn/locale/$code.txt" ] || { echo "!! language file $code.txt is missing in the AppDir"; exit 1; }
done
grep -rqs '^GenericName\[el\]=' "$APPDIR" --include='*.desktop' || { echo "!! the .desktop file has no translated lines"; exit 1; }

# ---- 3. prune what the app never uses ----------------------------------------------------
SP="$(ls -d "$APPDIR"/opt/python3*/lib/python3*/site-packages)"
PYLIB="$(dirname "$SP")"
Q="$SP/PyQt6"
for f in "$Q"/*.abi3.so; do          # keep only the modules the app imports (the last five are for the 3D globe)
  case "$(basename "$f")" in QtCore.abi3.so|QtGui.abi3.so|QtWidgets.abi3.so|QtNetwork.abi3.so|QtQml.abi3.so|QtQuick.abi3.so|QtQuickWidgets.abi3.so|QtQuick3D.abi3.so) ;; *) rm -f "$f";; esac
done
rm -f "$Q"/*.pyi
rm -rf "$Q/bindings" "$Q/uic" "$Q/lupdate" "$Q/Qt6/qsci" "$Q/Qt6/translations" \
       "$Q/Qt6/libexec" "$Q/Qt6/metatypes" "$Q/Qt6/modules" "$Q/Qt6/resources"
( cd "$Q/Qt6/lib" && for f in *; do          # Qt libraries: allowlist
    case "$f" in
      libQt6Core.so*|libQt6Gui.so*|libQt6Widgets.so*|libQt6DBus.so*|libQt6Network.so*|\
      libQt6OpenGL.so*|libQt6Svg.so*|libQt6Xml.so*|libQt6Concurrent.so*|libQt6XcbQpa.so*|\
      libQt6WaylandClient.so*|libQt6WlShellIntegration.so*|libicu*) ;;
      libQt6Qml.so*|libQt6QmlMeta.so*|libQt6QmlModels.so*|libQt6QmlWorkerScript.so*|libQt6Quick.so*|libQt6QuickWidgets.so*) ;;     # the 3D globe:
      libQt6Quick3D.so*|libQt6Quick3DRuntimeRender.so*|libQt6Quick3DUtils.so*|libQt6ShaderTools.so*) ;;                          # Qt Quick 3D, nothing more
      *) rm -rf "$f";;
    esac
  done )
( cd "$Q/Qt6/qml" && rm -rf QtMultimedia QtNetwork QtPositioning QtRemoteObjects QtSensors QtTest QtTextToSpeech QtWebChannel QtWebSockets QtCore \
    QtQml/DesignSupport QtQml/StateMachine QtQml/XmlListModel QtQml/WorkerScript \
    QtQuick/Controls QtQuick/Dialogs QtQuick/Effects QtQuick/Layouts QtQuick/LocalStorage QtQuick/Particles QtQuick/Scene2D QtQuick/Scene3D \
    QtQuick/Shapes QtQuick/Templates QtQuick/Timeline QtQuick/VectorImage QtQuick/tooling QtQuick/Window \
    QtQuick3D/AssetUtils QtQuick3D/Effects QtQuick3D/Helpers QtQuick3D/LightmapperOutputWindow.qml QtQuick3D/MaterialEditor \
    QtQuick3D/ParticleEffects QtQuick3D/Particles3D QtQuick3D/Physics QtQuick3D/SpatialAudio QtQuick3D/Xr QtQuick3D/designer QtQuick3D/lightmapviewer )
( cd "$Q/Qt6/plugins" && for d in *; do      # Qt plugins: allowlist
    case "$d" in
      platforms|platformthemes|platforminputcontexts|xcbglintegrations|imageformats|iconengines|generic|\
      wayland-decoration-client|wayland-graphics-integration-client|wayland-shell-integration) ;;
      *) rm -rf "$d";;
    esac
  done
  cd platforms && for f in *; do
    case "$f" in libqxcb.so|libqwayland*.so|libqoffscreen.so) ;; *) rm -f "$f";; esac
  done )
rm -rf "$SP"/pip "$SP"/pip-*.dist-info "$SP"/build "$SP"/build-*.dist-info
rm -rf "$PYLIB"/test "$PYLIB"/idlelib "$PYLIB"/ensurepip "$PYLIB"/tkinter "$PYLIB"/turtledemo \
       "$PYLIB"/lib2to3 "$PYLIB"/config-* "$APPDIR"/opt/python3*/include
rm -f "$APPDIR"/usr/bin/pip "$APPDIR"/usr/bin/pip3 "$APPDIR"/usr/bin/pip3.* \
      "$APPDIR"/usr/bin/pylupdate6 "$APPDIR"/usr/bin/pyuic6 "$APPDIR"/usr/share/metainfo/python*.xml

# ---- 4. AppRun, icon link, license files --------------------------------------------------
PYBIN="$(basename "$(ls "$APPDIR"/usr/bin/python3.* | head -n1)")"
cat > "$APPDIR/AppRun" <<EOS
#! /bin/bash
# If running from an extracted image (not via the AppImage runtime), set APPDIR
if [ -z "\${APPIMAGE}" ]; then
    self="\$(readlink -f -- "\$0")"
    export APPDIR="\${self%/*}"
fi
exec "\${APPDIR}/usr/bin/$PYBIN" -s "\${APPDIR}/$APP_ID.py" "\$@"
EOS
chmod +x "$APPDIR/AppRun"
rm -f "$APPDIR/.DirIcon" && ln -s "$APP_ID.png" "$APPDIR/.DirIcon"
for f in THIRD_PARTY_LICENSES.md LICENSE; do [ -f "$REPO/$f" ] && cp "$REPO/$f" "$APPDIR/"; done

# ---- 5. appimagetool + runtime (cached), then pack ------------------------------------------
if [ ! -x "$CACHE/appimagetool" ]; then
  curl -fsSL -o "$CACHE/appimagetool" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$CACHE/appimagetool"
fi
if [ ! -x "$CACHE/runtime-x86_64" ]; then
  curl -fsSL -o "$CACHE/runtime-x86_64" \
    https://github.com/AppImage/type2-runtime/releases/download/continuous/runtime-x86_64
  chmod +x "$CACHE/runtime-x86_64"
fi
rm -f "$DIST/$OUT"
ARCH=x86_64 "$CACHE/appimagetool" --appimage-extract-and-run --no-appstream --comp zstd \
    --runtime-file "$CACHE/runtime-x86_64" "$APPDIR" "$DIST/$OUT" >/dev/null

echo "==> Done: $DIST/$OUT"
ls -lh "$DIST/$OUT" | awk '{print "    size:", $5}'
# The .sha256 file goes to the GitHub release next to the AppImage: the update feature downloads it and checks the AppImage against it.
# (made inside $DIST so the file name in it has no folder: the same format as `sha256sum -c` reads)
( cd "$DIST" && sha256sum "$OUT" > "$OUT.sha256" )
awk '{print "    sha256:", $1}' "$DIST/$OUT.sha256"
echo "    checksum file: $DIST/$OUT.sha256"
