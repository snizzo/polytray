#!/usr/bin/env bash
# Builds the polytray .deb package.
# Usage: ./packaging/build-deb.sh [version]   (default: 1.5.0)
set -euo pipefail

VERSION="${1:-1.5.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$(mktemp -d)"
PKG="$STAGE/polytray_${VERSION}_all"

mkdir -p "$PKG/DEBIAN" "$PKG/opt/polytray" \
         "$PKG/etc/xdg/autostart" "$PKG/usr/bin" "$PKG/usr/share/applications" \
         "$ROOT/dist"

# --- app code -----------------------------------------------------------
# Every top-level module is shipped, so new ones (Model, PSEngine, ...) are
# picked up automatically instead of being forgotten in a copy list.
shopt -s nullglob
modules=("$ROOT"/*.py)
shopt -u nullglob
if [ ${#modules[@]} -eq 0 ]; then
    echo "No .py modules found in $ROOT" >&2
    exit 1
fi
cp "${modules[@]}" "$PKG/opt/polytray/"

# --- scripts run from the app folder (testrunner.sh) ---------------------
if [ -f "$ROOT/testrunner.sh" ]; then
    install -m 755 "$ROOT/testrunner.sh" "$PKG/opt/polytray/testrunner.sh"
fi

# --- assets (tray icon, etc.) ------------------------------------------
if [ -d "$ROOT/assets" ]; then
    cp -r "$ROOT/assets" "$PKG/opt/polytray/"
fi

# --- launcher -----------------------------------------------------------
cat > "$PKG/usr/bin/polytray" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /opt/polytray/main.py "$@"
EOF
chmod 755 "$PKG/usr/bin/polytray"

# --- desktop entries -----------------------------------------------------
# Same entry in two places: /usr/share/applications makes it appear in the app
# menu / launcher search, /etc/xdg/autostart starts it at login.
ICON_LINE=""
if [ -f "$ROOT/assets/icon.png" ]; then
    ICON_LINE="Icon=/opt/polytray/assets/icon.png"
fi

cat > "$PKG/etc/xdg/autostart/polytray.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Polytray
Comment=PolyStrata engine tray controller
Exec=/usr/bin/polytray
Terminal=false
X-GNOME-Autostart-enabled=true
$ICON_LINE
EOF

cat > "$PKG/usr/share/applications/polytray.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Polytray
GenericName=Engine manager
Comment=Tray app to control the PolyStrata inference engine
Exec=/usr/bin/polytray
Terminal=false
Categories=Utility;
StartupNotify=false
X-GNOME-Autostart-enabled=true
$ICON_LINE
EOF

# --- control file -------------------------------------------------------
cat > "$PKG/DEBIAN/control" <<EOF
Package: polytray
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets, git
Maintainer: Claudio Desideri <happy.snizzo@gmail.com>
Description: Tray app to control the PolyStrata inference engine
 Polytray lives in the system tray and offers start/stop
 controls, a live three-state status indicator (running /
 loading / stopped) and a shortcut to the engine web panel.
EOF

dpkg-deb --build --root-owner-group "$PKG" \
    "$ROOT/dist/polytray_${VERSION}_all.deb"
rm -rf "$STAGE"
echo "Built: dist/polytray_${VERSION}_all.deb"