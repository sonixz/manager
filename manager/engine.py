"""The engine as a process: its record, how to tell it is this data folder's engine, a start in the background, a stop.

The engine writes `<home>/runtime/engine.json` when it is ready: its pid, the start mark of that process, its port and
a random instance id that `GET /health` also answers. An engine is « ours » only when all of these agree: the pid is
alive and is still the same process (same start mark), and the port named answers `/health` with the same instance
id. `manager stop` signals that one pid and nothing else; never a pattern.
"""

from __future__ import annotations

import json
import os
import secrets
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any

from .client import Client, EngineError

START_TIMEOUT_S = 20.0
STOP_TIMEOUT_S = 10.0
LOG_MAX_BYTES = 1_000_000
PACKAGE_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def record_path(home: str) -> str:
    return os.path.join(home, "runtime", "engine.json")


def log_path(home: str) -> str:
    return os.path.join(home, "runtime", "engine.log")


def new_instance() -> str:
    return secrets.token_hex(8)


def process_mark(pid: int) -> str | None:
    """What tells this process from a later one given the same pid: its start, in clock ticks since boot (field 22 of
    /proc/<pid>/stat). It never moves, unlike a start time on the wall clock (which steps under WSL)."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as f:
            fields = f.read().rsplit(b")", 1)[1].split()
        if fields[0] == b"Z":  # ended, not yet reaped: not running
            return None
        return fields[19].decode()
    except (OSError, IndexError):
        return None


def write_record(home: str, port: int, instance: str, version: str, tmux_socket: str = "", tmux_tmpdir: str = "") -> None:
    """Written by the engine itself once it listens (0600, replaced whole). The tmux socket and TMUX_TMPDIR it uses
    tell the panel which tmux server to build its panes on (Loop 003)."""
    os.makedirs(os.path.join(home, "runtime"), exist_ok=True)
    pid = os.getpid()
    rec = {"pid": pid, "mark": process_mark(pid), "port": port, "instance": instance, "version": version,
           "started": time.time(), "tmux_socket": tmux_socket, "tmux_tmpdir": tmux_tmpdir}  # fmt: skip
    tmp = record_path(home) + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(rec, f)
    os.replace(tmp, record_path(home))


def read_record(home: str) -> dict[str, Any] | None:
    try:
        with open(record_path(home), encoding="utf-8") as f:
            rec = json.load(f)
        return rec if isinstance(rec, dict) and isinstance(rec.get("pid"), int) else None
    except (OSError, ValueError):
        return None


def drop_record(home: str, instance: str | None = None) -> None:
    """Removes the record; with `instance`, only if it is still that engine's (a newer engine's record stays)."""
    rec = read_record(home)
    if rec is None or instance is None or rec.get("instance") == instance:
        try:
            os.remove(record_path(home))
        except OSError:
            pass


@dataclass
class Found:
    """What `identify` found. `running`: this data folder's engine answers on `port`. Otherwise `why` says what is
    there instead ('' when nothing is: no record and a free port)."""

    running: bool
    port: int
    pid: int | None = None
    version: str = ""
    started: float = 0.0
    why: str = ""
    answers: bool = False  # something answers /health on the port


def identify(home: str, port: int) -> Found:
    rec = read_record(home)
    try:
        health = Client(port, "", timeout=2.0).health()
        answers = True
    except EngineError as e:
        health, answers = {}, e.kind != "down"
    except ValueError:  # something answers, not in JSON
        health, answers = {}, True
    if rec is None:
        why = f"port {port} answers, but no engine of this data folder has written its record" if answers else ""
        return Found(False, port, why=why, answers=answers)
    pid = int(rec["pid"])
    alive = rec.get("mark") is not None and process_mark(pid) == rec.get("mark")
    if not alive:
        return Found(False, port, why=f"its last engine (pid {pid}) is gone", answers=answers)
    if int(rec.get("port") or 0) != port:
        return Found(False, port, pid=pid, why=f"this data folder's engine (pid {pid}) listens on port {rec.get('port')}, not {port}", answers=answers)  # fmt: skip
    if not answers:
        return Found(False, port, pid=pid, why=f"its engine (pid {pid}) is alive but does not answer on port {port}")
    if health.get("instance") != rec.get("instance"):
        return Found(False, port, pid=pid, why=f"port {port} answers, but not as this data folder's engine (pid {pid})", answers=True)  # fmt: skip
    return Found(True, port, pid=pid, version=str(health.get("version", "")), started=float(rec.get("started") or 0))


def start_detached(home: str, port: int, environ: dict[str, str] | None = None) -> int:
    """Starts `python -m manager serve` in a session of its own (it outlives the panel and its terminal), its output
    appended to the log. Waits until it answers as this data folder's engine; returns its pid. RuntimeError with the
    engine's own words when it stops or does not answer in time."""
    os.makedirs(os.path.join(home, "runtime"), exist_ok=True)
    log = log_path(home)
    try:
        if os.path.getsize(log) > LOG_MAX_BYTES:
            os.replace(log, log + ".1")
    except OSError:
        pass
    env = dict(os.environ if environ is None else environ)
    env.pop("TMUX", None)
    env["PYTHONPATH"] = PACKAGE_PARENT + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONUNBUFFERED"] = "1"
    fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "ab") as out:
        out.write(f"--- start {time.strftime('%Y-%m-%dT%H:%M:%S%z')} port {port}\n".encode())
        out.flush()
        proc = subprocess.Popen(
            [sys.executable, "-m", "manager", "serve"],
            cwd=home,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    end = time.monotonic() + START_TIMEOUT_S
    while time.monotonic() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"the engine stopped while starting (exit {proc.returncode}){last_words(home)}")
        found = identify(home, port)
        if found.running and found.pid == proc.pid:
            return proc.pid
        time.sleep(0.1)
    terminate(proc.pid, process_mark(proc.pid))
    raise RuntimeError(f"the engine did not answer on port {port} within {START_TIMEOUT_S:.0f} s{last_words(home)}")


def stop(home: str, port: int) -> tuple[bool, str]:
    """Stops this data folder's engine on `port`, by its pid. (stopped, what was done or why not)."""
    found = identify(home, port)
    if not found.running or found.pid is None:
        if found.why and found.answers:
            return False, f"nothing stopped: {found.why}"
        if found.pid is None and not found.answers:
            drop_record(home)
        return False, f"no engine runs on port {port} for this data folder" + (f" ({found.why})" if found.why else "")
    rec = read_record(home) or {}
    forced = terminate(found.pid, rec.get("mark"))
    drop_record(home, rec.get("instance"))
    return True, f"stopped the engine (pid {found.pid}, port {port})" + (" after it was forced" if forced else "")


def terminate(pid: int, mark: str | None) -> bool:
    """SIGTERM to this pid, if it is still the same process; SIGKILL to it after a delay. True if it was forced."""

    def same() -> bool:
        return mark is not None and process_mark(pid) == mark

    if not same():
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    end = time.monotonic() + STOP_TIMEOUT_S
    while time.monotonic() < end:
        if not same():
            return False
        time.sleep(0.05)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        return False
    return True


def last_words(home: str) -> str:
    """The engine's own `manager: ...` line since its last start, else its last line; '' when there is none."""
    try:
        with open(log_path(home), "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 8000))
            text = f.read().decode("utf-8", "replace").rsplit("--- start ", 1)[-1]
    except OSError:
        return ""
    lines = [ln for ln in text.splitlines()[1:] if ln.strip()]
    own = [ln for ln in lines if ln.startswith("manager: ")]
    said = own[-1][len("manager: ") :] if own else (lines[-1] if lines else "")
    return f": {said[:300]}" if said else ""
