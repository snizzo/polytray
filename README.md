# polytray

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

The `.deb` package ships a system-wide autostart entry
(`/etc/xdg/autostart/polytray.desktop`) — that's the recommended way.

When running from this dev folder instead, create your own entry at
`~/.config/autostart/polytray.desktop` pointing at this folder — but
remove it (or uninstall the package) if you install the `.deb`, or
you'll get two tray icons.

## Packaging (.deb)

```bash
./packaging/build-deb.sh          # -> dist/polytray_1.1.0_all.deb
sudo apt install ./dist/polytray_1.1.0_all.deb
```

The package installs the app to `/opt/polytray`, a launcher at
`/usr/bin/polytray`, and the autostart entry. PySide6 comes from
Ubuntu's apt (`python3-pyside6.qtcore/qtgui/qtwidgets`) — no bundled
wheels, tiny package.