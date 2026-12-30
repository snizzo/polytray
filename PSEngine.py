"""Start/stop helpers plus live streaming of a child process's output."""

import os
import re
import selectors
import subprocess
from typing import Optional

from PySide6.QtCore import QObject, QThread, Signal


class _ReaderThread(QThread):
    """Reads a child process's pipe until EOF and forwards lines to the stream.

    Runs off the GUI thread; the stream's signals are emitted from here, so Qt
    delivers them to the GUI thread through queued connections.
    """

    def __init__(self, proc: subprocess.Popen, stream: "ProcessStream") -> None:
        super().__init__()
        self.proc = proc
        self.stream = stream
        self._buffer = b""

    def run(self) -> None:
        try:
            # Poll with a timeout so `cancelled` is noticed even while the
            # pipe is idle (otherwise a still-running child hangs this thread
            # forever and Qt aborts when the app quits).
            sel = selectors.DefaultSelector()
            sel.register(self.proc.stdout, selectors.EVENT_READ)
            try:
                while not self.stream.cancelled:
                    if not sel.select(0.2):
                        continue
                    chunk = self.proc.stdout.read(4096)
                    if not chunk:
                        break
                    self._feed(self._buffer + chunk)
                if not self.stream.cancelled and self._buffer:
                    self._emit(self._buffer)
                    self._buffer = b""
            finally:
                sel.close()
        finally:
            try:
                self.proc.stdout.close()
            except Exception:
                pass
            if not (self.stream.detached and self.proc.poll() is None):
                # A detached child outlives the app on purpose: don't wait on it.
                self.stream.emit_finished(self.proc.wait())

    def _feed(self, data: bytes) -> None:
        """Split on \\n and \\r so progress updates (which use \\r) each fire."""
        data = data.replace(b"\r\n", b"\n")
        parts = data.split(b"\n")
        self._buffer = parts.pop()  # keep the trailing partial line
        for part in parts:
            if part:
                self._emit(part)

    def _emit(self, chunk: bytes) -> None:
        text = chunk.decode("utf-8", "replace")
        # A single chunk can hold several \r-separated progress updates.
        for piece in text.split("\r"):
            if piece.strip():
                self.stream.emit_line(piece.strip())


class ProcessStream(QObject):
    """Live view of a running child process.

    Signals:
      output(line)          every line of merged stdout+stderr, as it appears
      progress(pct, line)   only when a "NN%" value changes
      finished(code)        process exit code, emitted once
    """

    output = Signal(str)
    progress = Signal(int, str)
    finished = Signal(int)

    PERCENT_RE = re.compile(r"(\d+)%")

    def __init__(
        self,
        cmd: list[str],
        track_progress: bool = True,
        cwd: Optional[os.PathLike] = None,
        env: Optional[dict] = None,
        start_new_session: bool = False,
    ) -> None:
        super().__init__()
        self.cmd = cmd
        self.track_progress = track_progress
        self.cwd = cwd
        self.env = env
        self.start_new_session = start_new_session
        self.cancelled = False
        self.detached = False  # True via shutdown(): child may keep running
        self.proc: Optional[subprocess.Popen] = None
        self._thread: Optional[_ReaderThread] = None
        self._last_pct: Optional[str] = None

    def start(self) -> "ProcessStream":
        self.proc = subprocess.Popen(
            self.cmd,
            stdin=subprocess.PIPE,  # lets the GUI answer prompts via send_input()
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,  # one pipe: no deadlock from two unread ones
            cwd=self.cwd,
            env=self.env,
            bufsize=0,  # we split lines ourselves (progress uses \r)
            start_new_session=self.start_new_session,
        )
        self._thread = _ReaderThread(self.proc, self)
        self._thread.start()
        return self

    def send_input(self, text: str) -> None:
        """Write one line to the child's stdin, e.g. to answer a prompt."""
        if self.proc is not None and self.proc.stdin is not None:
            self.proc.stdin.write((text + "\n").encode())
            self.proc.stdin.flush()

    def cancel(self) -> None:
        """Terminate the child; the reader stops and `finished` still fires."""
        self.cancelled = True
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()

    def shutdown(self, wait_ms: int = 2000) -> None:
        """Stop watching output but leave the child running (app exit).

        The reader thread wakes within its poll timeout and exits without
        waiting on the child, so no QThread is destroyed mid-run.
        """
        self.detached = True
        self.cancelled = True
        if self._thread is not None:
            self._thread.wait(wait_ms)

    def wait(self, timeout_ms: Optional[int] = None) -> Optional[int]:
        """Block until the reader thread is done; returns the exit code."""
        if self._thread is not None:
            self._thread.wait(timeout_ms)
        return self.proc.wait() if self.proc is not None else None

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    # Emitted from the reader thread.
    def emit_line(self, line: str) -> None:
        self.output.emit(line)
        if not self.track_progress:
            return
        match = self.PERCENT_RE.search(line)
        if match and match.group(1) != self._last_pct:
            self._last_pct = match.group(1)
            self.progress.emit(int(match.group(1)), line)

    def emit_finished(self, code: int) -> None:
        self.finished.emit(code)


class PSEngine:
    # Process name that means "engine is up", and what Stop kills.
    RUN_PATTERN = "strata-poly"
    # "--serve" on the command line marks a model server run as up
    # (\b so --server-foo etc. don't match).
    SERVE_FLAG = r"--serve\b"
    STOP_PATTERNS = ("strata-poly", "serve/server.py")

    @staticmethod
    def isRunning():
        result = subprocess.run(
            ["pgrep", "-f", f"{PSEngine.RUN_PATTERN}|{PSEngine.SERVE_FLAG}"],
            capture_output=True,
        )
        return result.returncode == 0

    @staticmethod
    def stop() -> None:
        for pattern in PSEngine.STOP_PATTERNS:
            subprocess.run(["pkill", "-f", pattern], capture_output=True)

    @staticmethod
    def stream(
        cmd: list[str],
        track_progress: bool = True,
        cwd: Optional[os.PathLike] = None,
        env: Optional[dict] = None,
        start_new_session: bool = False,
    ) -> ProcessStream:
        """Run `cmd` and return an already-started live ProcessStream.

        git only prints percentages with a TTY or `--progress`, so add that
        flag to clone/fetch commands. Set `start_new_session` to detach the
        child from the app's process group (survives app quit).
        """
        return ProcessStream(
            cmd, track_progress, cwd, env, start_new_session
        ).start()
