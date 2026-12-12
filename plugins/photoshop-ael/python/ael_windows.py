"""Start the Photoshop runner without POSIX shell commands on Windows.

MIT License — Copyright (c) 2026 Pere Guerra Serra.
Processed with Agentic Eclipse Library by Pere Guerra —
https://github.com/PeterWar/Agentic-Eclipse-Library
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

# Only the supervisor owns the worker handle. Never signal a PID read from a file.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def supervise(root: Path, runner: Path, grace: float = 15) -> None:
    engine = json.loads((root / "engine.json").read_text(encoding="utf-8-sig"))
    env = dict(os.environ, PYTHONPATH=engine, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    env.pop("PYTHONHOME", None)
    worker = root / "worker.json"
    command = [sys.executable, "-B", str(runner), str(root / "config.json"), str(worker)]
    cancelled = None
    operation = json.loads((root / "config.json").read_text(encoding="utf-8-sig")).get("operation")
    deadline = time.monotonic() + 90 if operation == "probe" else None
    with (root / "python.log").open("ab") as log:
        proc = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        try:
            while proc.poll() is None:
                if deadline and time.monotonic() > deadline:
                    raise TimeoutError("Python did not complete its dependency check in 90 seconds")
                try:
                    (root / "alive").touch()
                except PermissionError:
                    # A Windows reader can briefly hold the file. The next tick will refresh it.
                    pass
                if (root / "cancel").exists():
                    if cancelled is None:
                        cancelled = time.monotonic()
                    if time.monotonic() - cancelled >= grace:
                        break
                time.sleep(0.5)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    if cancelled is not None or (root / "cancel").exists():
        raise RuntimeError("Cancelled")
    if not worker.is_file():
        raise RuntimeError(f"Python stopped without an answer (exit {proc.returncode}). See python.log.")
    # Do not publish a partial JSON file, even if Python stopped mid-write.
    answer = json.loads(worker.read_text(encoding="utf-8"))
    if proc.returncode and answer.get("ok"):
        raise RuntimeError(f"Python exited with code {proc.returncode}.")
    worker.replace(root / "result.json")


def main(mode: str, root: Path) -> None:
    try:
        if mode == "start":
            # Return to Photoshop immediately so its progress and Cancel button stay responsive.
            subprocess.Popen([sys.executable, "-E", "-B", __file__, "watch", str(root)],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            return
        if mode not in ("sync", "watch"):
            raise ValueError("Unknown Photoshop launch mode")
        supervise(root, Path(__file__).with_name("ael_photoshop.py"))
    except Exception as exc:
        error = root / "failure.tmp"
        error.write_text(json.dumps({"ok": False, "message": str(exc)}), encoding="utf-8")
        error.replace(root / "result.json")


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
