#!/usr/bin/env bash
# Builds the polytray .deb package.
# Usage: ./packaging/build-deb.sh [version]   (default: 1.4.0)
set -euo pipefail

VERSION="${1:-1.4.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$(mktemp -d)"
PKG="$STAGE/polytray_${VERSION}_all"

mkdir -p "$PKG/DEBIAN" "$PKG/opt/polytray/src" \
         "$PKG/etc/xdg/autostart" "$PKG/usr/bin" "$ROOT/dist"

# --- app code -----------------------------------------------------------
# main.py at the root, modules in src/ (main.py adds src/ to sys.path).
# menu_mockup.py is a throwaway — never package it.
cp "$ROOT"/main.py "$PKG/opt/polytray/"
for f in "$ROOT"/src/*.py; do
    [ "$(basename "$f")" = "menu_mockup.py" ] && continue
    cp "$f" "$PKG/opt/polytray/src/"
done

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

# --- system-wide autostart entry ---------------------------------------
cat > "$PKG/etc/xdg/autostart/polytray.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Polytray
Comment=PolyStrata engine tray controller
Exec=/usr/bin/polytray
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

# --- control file -------------------------------------------------------
cat > "$PKG/DEBIAN/control" <<EOF
Package: polytray
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtwidgets
Maintainer: Claudio Desideri <happy.snizzo@gmail.com>
Description: Tray app to control the PolyStrata inference engine
 Polytray lives in the system tray and offers start/stop
 controls, per-model install and start (via setup.sh), a
 live three-state status indicator (running / loading /
 stopped) and a shortcut to the engine web panel.
EOF

dpkg-deb --build --root-owner-group "$PKG" \
    "$ROOT/dist/polytray_${VERSION}_all.deb"
rm -rf "$STAGE"
echo "Built: dist/polytray_${VERSION}_all.deb"