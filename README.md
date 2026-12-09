# polymanager

Small always-in-tray utility app (Python + PySide6).

## Run

```bash
source .venv/bin/activate
python main.py
```

## GNOME tray icons

GNOME removed the legacy tray. Install the extension
**"AppIndicator and KStatusNotifierItem Support"**
(Search: https://extensions.gnome.org, or via `gnome-shell-extension-appindicator` package)
and log out/in. Then the tray icon appears in the top bar.

## Behavior

- Pure tray app: no window, everything is in the tray menu
- Status refreshes every 3 s (🟢/🔴)
- Quit via tray menu → "Quit"

## Autostart

A user-level autostart entry is already installed at
`~/.config/autostart/polymanager.desktop` (points at this dev folder).
The `.deb` package ships its own system-wide entry
(`/etc/xdg/autostart/polymanager.desktop`) — remove the user one if you
install the package, or you'll get two instances.

## Packaging (.deb)

```bash
./packaging/build-deb.sh          # -> dist/polymanager_1.1.0_all.deb
sudo apt install ./dist/polymanager_1.1.0_all.deb
```

The package installs the app to `/opt/polymanager`, a launcher at
`/usr/bin/polymanager`, and the autostart entry. PySide6 comes from
Ubuntu's apt (`python3-pyside6.qtcore/qtgui/qtwidgets`) — no bundled
wheels, tiny package.