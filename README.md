# Polytray

A small always-in-tray utility app (Python + PySide6) that manages strata / polystrata engines with a nice gui and no to minimal configuration. Polytray **is not a harness** and **is not an inference engine**, it's just a comfy and user friendly way to set up and use other inference engines providing a local API endpoint.

<div align="center">
  <img src="assets/screenshot1.png" alt="Polytray" width="50%">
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

## Features

### Supported
 - starting engine
 - stopping engine
 - opening web panel

### Work in progress
 - Arch distro packages
 - Update engine
 - Multi model support
 - Per model settings editing

**Do you want a feature?** Open a ticket in our Issues flagged as feature request and enhancement!

## Limitations

 - **Polystrata folder**: polytray currently looks for a folder called "polystrata" that contains a "setup.sh" script inside your home folder or a subfolder. Folders named differently will not work and multiple folders can result in undefined behaviour.
 - **No multiple models**: polytray runs "setup.sh --yes" as an engine start. This will just run your currently installed and configured (already with models) polystrata engine but won't provide tools to manage it.

## Packages

We currently provide packages for: debian-based systems (Ubuntu).

The package installs the app to `/opt/polytray`, a launcher at
`/usr/bin/polytray`, and the autostart entry.