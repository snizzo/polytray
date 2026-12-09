#!/usr/bin/env bash
# Builds the polymanager .deb package.
# Usage: ./packaging/build-deb.sh [version]   (default: 1.2.0)
set -euo pipefail

VERSION="${1:-1.2.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$(mktemp -d)"
PKG="$STAGE/polymanager_${VERSION}_all"

mkdir -p "$PKG/DEBIAN" "$PKG/opt/polymanager" \
         "$PKG/etc/xdg/autostart" "$PKG/usr/bin" "$ROOT/dist"

# --- app code -----------------------------------------------------------
cp "$ROOT"/main.py "$ROOT"/tray_app.py "$ROOT"/engine.py "$ROOT"/utils.py \
   "$PKG/opt/polymanager/"

# --- assets (tray icon, etc.) ------------------------------------------
if [ -d "$ROOT/assets" ]; then
    cp -r "$ROOT/assets" "$PKG/opt/polymanager/"
fi

# --- launcher -----------------------------------------------------------
cat > "$PKG/usr/bin/polymanager" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /opt/polymanager/main.py "$@"
EOF
chmod 755 "$PKG/usr/bin/polymanager"

# --- system-wide autostart entry ---------------------------------------
cat > "$PKG/etc/xdg/autostart/polymanager.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Polymanager
Comment=PolyStrata engine tray controller
Exec=/usr/bin/polymanager
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

# --- control file -------------------------------------------------------
cat > "$PKG/DEBIAN/control" <<EOF
Package: polymanager
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets
Maintainer: Claudio Desideri <happy.snizzo@gmail.com>
Description: Tray app to control the PolyStrata inference engine
 Polymanager lives in the system tray and offers start/stop
 controls, a live three-state status indicator (running /
 loading / stopped) and a shortcut to the engine web panel.
EOF

dpkg-deb --build --root-owner-group "$PKG" \
    "$ROOT/dist/polymanager_${VERSION}_all.deb"
rm -rf "$STAGE"
echo "Built: dist/polymanager_${VERSION}_all.deb"