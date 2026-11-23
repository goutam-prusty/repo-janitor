"""Small JSON state store, run lock and emergency stop. No database needed."""
from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .errors import EmergencyStop, JanitorError


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        handle = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied means the process exists
        try:
            code = wintypes.DWORD()
            if k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == 259  # STILL_ACTIVE
            return True
        finally:
            k32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


class State:
    def __init__(self, state_dir: Path):
        self.dir = Path(state_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "state.json"
        self.lock_file = self.dir / "run.lock"
        self.stop_file = self.dir / "STOP"

    # ---- persistence -------------------------------------------------
    def load(self) -> dict:
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def save(self, data: dict) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.dir, prefix="state-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True, default=str)
        os.replace(tmp, self.file)  # atomic

    def update(self, **kw) -> dict:
        d = self.load()
        d.update(kw)
        self.save(d)
        return d

    # ---- emergency stop ---------------------------------------------
    def request_stop(self, reason: str = "manual") -> None:
        self.stop_file.write_text(f"{datetime.now(timezone.utc).isoformat()} {reason}\n", encoding="utf-8")

    def clear_stop(self) -> None:
        self.stop_file.unlink(missing_ok=True)

    def stop_requested(self) -> bool:
        return self.stop_file.exists()

    def check_stop(self) -> None:
        if self.stop_requested():
            raise EmergencyStop("emergency stop is active (run `--resume` to clear it)")

    # ---- run lock (no overlapping executions, stale-lock recovery) ----
    @contextmanager
    def run_lock(self):
        if self.lock_file.exists():
            try:
                pid = int(self.lock_file.read_text().split()[0])
            except (ValueError, IndexError):
                pid = -1
            if _pid_alive(pid) and pid != os.getpid():
                raise JanitorError(f"another run is active (pid {pid})")
            self.lock_file.unlink(missing_ok=True)  # stale lock after crash/restart
        self.lock_file.write_text(f"{os.getpid()} {datetime.now(timezone.utc).isoformat()}\n")
        try:
            yield
        finally:
            self.lock_file.unlink(missing_ok=True)
