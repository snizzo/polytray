"""Launch scripts in the user's terminal emulator.

For interactive scripts (e.g. PolyStrata's setup.sh, which may prompt for a
sudo password) that need a real TTY. Processes that the app monitors internally
belong to PSEngine instead.
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Sequence


class TermLauncher:
    # Terminal emulators to probe, in order: (name, argv builder).
    _TERMINALS = [
        ("ptyxis", lambda cmd, title: (
            ["ptyxis"]
            + (["--title=" + title] if title else [])
            + ["--"] + cmd)),
        ("gnome-terminal", lambda cmd, title: (
            ["gnome-terminal"]
            + (["--title=" + title] if title else [])
            + ["--"] + cmd)),
        ("konsole", lambda cmd, title: (
            ["konsole"] + (["--title", title] if title else [])
            + ["-e"] + cmd)),
        ("xfce4-terminal", lambda cmd, title: (
            ["xfce4-terminal"] + (["--title=" + title] if title else [])
            + ["-x"] + cmd)),
        ("kitty", lambda cmd, title: (
            ["kitty"] + (["--title", title] if title else []) + cmd)),
        ("xterm", lambda cmd, title: (
            ["xterm"] + (["-title", title] if title else []) + ["-e"] + cmd)),
    ]

    # Desktop-environment preference: which terminal fits the current DE.
    # Keys are substrings matched (case-insensitive) against $XDG_CURRENT_DESKTOP
    # and $DESKTOP_SESSION; values are terminal names, best match first.
    _DE_PREFERENCE = {
        "gnome": ["gnome-terminal", "ptyxis"],
        "kde": ["konsole"],
        "plasma": ["konsole"],
        "xfce": ["xfce4-terminal"],
        "lxqt": ["qterminal", "xfce4-terminal"],
        "lxde": ["lxterminal", "xfce4-terminal"],
        "cinnamon": ["gnome-terminal", "xfce4-terminal"],
        "mate": ["mate-terminal", "gnome-terminal"],
        "deepin": ["deepin-terminal"],
        "ubuntu": ["gnome-terminal", "ptyxis"],
    }

    @classmethod
    def _desktop_terminals(cls) -> list[str]:
        """Terminal names preferred for the current desktop environment."""
        desktop = " ".join([
            os.environ.get("XDG_CURRENT_DESKTOP", ""),
            os.environ.get("DESKTOP_SESSION", ""),
        ]).lower()
        prefs: list[str] = []
        for key, terms in cls._DE_PREFERENCE.items():
            if key in desktop:
                prefs.extend(t for t in terms if t not in prefs)
        return prefs

    @staticmethod
    def available_terminal() -> Optional[str]:
        """Return the best terminal for this desktop, or the first installed one.

        Order: the desktop-environment's own terminal (e.g. gnome-terminal on
        GNOME), then $TERMINAL, then the generic probe list.
        """
        known = dict(TermLauncher._TERMINALS)
        prefs = TermLauncher._desktop_terminals()
        for name in prefs:
            if shutil.which(name):
                print(f"[TermLauncher] using DE terminal: {name}")
                return name
        if prefs:
            missing = ", ".join(f"{n} (which={shutil.which(n)})" for n in prefs)
            print(f"[TermLauncher] DE prefers {prefs} but none found in PATH: {missing}")
        env_term = os.environ.get("TERMINAL")
        if env_term and shutil.which(env_term):
            print(f"[TermLauncher] DE terminal not found; using $TERMINAL: {env_term}")
            return env_term
        for name in known:
            if shutil.which(name):
                print(f"[TermLauncher] no DE terminal or $TERMINAL; falling back to: {name}")
                return name
        print("[TermLauncher] no terminal emulator found")
        return None

    @staticmethod
    def launch(
        cmd: Sequence[str],
        keep_open: bool = True,
        title: Optional[str] = None,
    ) -> bool:
        """Run cmd in a terminal window. Returns False if none is available.

        With keep_open=True the window stays after the command exits, so error
        messages remain readable ("press Enter to close").
        """
        terminal = TermLauncher.available_terminal()
        if terminal is None:
            return False

        argv = list(cmd)
        if keep_open:
            # Wrap in bash so the pause works even for terminals using -e.
            prompt = 'printf "\\nDone - press Enter to close... "; read -r _'
            argv = ["bash", "-c", " ".join(cmd) + "; " + prompt]

        env_term = os.environ.get("TERMINAL")
        if terminal == env_term:
            # $TERMINAL: assume simple semantics like xterm's (-e runs a command).
            argv = [terminal, "-e"] + argv
        elif terminal in dict(TermLauncher._TERMINALS):
            builder = dict(TermLauncher._TERMINALS)[terminal]
            argv = builder(argv, title)
        else:
            # DE-preferred terminal without a known flag syntax: assume
            # xterm-like (-e runs a command), which covers most of them.
            argv = [terminal, "-e"] + argv

        subprocess.Popen(argv)
        return True

    @staticmethod
    def run_script(
        script: Path,
        args: Optional[Sequence[str]] = None,
        keep_open: bool = True,
        title: Optional[str] = None,
    ) -> bool:
        """Convenience: launch a project script (e.g. setup.sh) in a terminal."""
        cmd = ["bash", str(script)] + list(args or [])
        return TermLauncher.launch(cmd, keep_open=keep_open, title=title or script.name)

    @staticmethod
    def run_test() -> bool:
        """Sanity check: run the repo's testrunner.sh in a terminal."""
        script = Path(__file__).resolve().parent / "testrunner.sh"
        return TermLauncher.run_script(script, keep_open=True, title="Run Test")

    
