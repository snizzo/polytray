# Polytray

A small always-in-tray utility app (Python + PySide6) that manages strata / polystrata engines with a nice gui and no to minimal configuration. Polytray **is not a harness** and **is not an inference engine**, it's just a comfy and user friendly way to set up and use other inference engines providing a local API endpoint.

<div align="center">
  <img src="assets/screenshot2.png" alt="Polytray" width="49%">
  <img src="assets/screenshot3.png" alt="Polytray" width="49%">
</div>

## Run from Git

We have to install PySide (Qt) as a dependency on your system. You can choose the preferred way of running it, using venv, pip or your distro package manager.

### Using venv 
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install PySide6
python main.py
``` 

### Ubuntu
```bash
sudo apt install python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets
python3 main.py
```

## Autostart

The `.deb` package ships a system-wide autostart entry
(`/etc/xdg/autostart/polytray.desktop`) — that's the recommended way.
It also installs an app-menu entry (`/usr/share/applications/polytray.desktop`),
so "Polytray" shows up in your launcher too.

## Configuration

Settings live in `~/.config/polytray/config.json`, written with defaults on
first run so it's easy to find and edit:

```json
{
  "engine_repo_url": "https://github.com/simplexai-labs/PolyStrata.git",
  "engine_dir": "~/PolyStrata",
  "panel_url": "http://localhost:8080"
}
```

Missing or invalid entries fall back to the built-in defaults, so a partial or
corrupt file never stops the app. `engine_dir` can also be changed from the
tray menu (Settings → Set Engine Path) and is then saved back to the file.

Logs go to `~/.local/share/polytray/`: `engine.log`, `install.log` and
`model-<name>.log`.

## Features

### Supported
 - engine: install (clone), setup, update, start, stop
 - live engine status: running / loading / stopped / installing
 - models: list, start, configure (opens the model JSON in your editor), delete
 - opening the engine web panel
 - selectable engine folder

### Work in progress
 - Arch distro packages
 - stopping a single model (Stop is engine-wide for now)

**Do you want a feature?** Open a ticket in our Issues flagged as feature request and enhancement!

## Limitations

 - **Engine folder**: polytray looks for a folder named `PolyStrata` or
   `Strata` (any case) containing a `setup.sh`, starting from the configured
   engine directory and then your home folder down to four levels deep. If
   several match, the one that is already set up (has `terminal/.venv`) wins.
   Point it elsewhere with Settings → Set Engine Path.
 - **Models come from the engine**: polytray lists what the engine installed —
   a `strata-<name>.json` plus its `run-<name>.sh` in the engine's `terminal`
   folder, with matching `models/` and `packs/` folders in the sibling
   `<Engine>-data` directory. It starts, configures and deletes those, but it
   does not download or create models itself.
 - **One engine at a time**: a single engine is managed per running polytray.

## Packages

We currently provide packages for: debian-based systems (Ubuntu).

The package installs the app to `/opt/polytray`, a launcher at
`/usr/bin/polytray`, the autostart entry and an app-menu entry.