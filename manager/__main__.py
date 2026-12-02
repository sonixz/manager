"""manager [serve | token | config | doctor]: the manAIger engine (runs where tmux is: Linux or WSL).

Configuration comes from the environment only (manager/config.py); a wrong value, a missing tmux or a busy port stops
the start with one line that names the cause.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

from . import config
from .api import VERSION, load_token, port_free, serve
from .sessions import Sessions
from .store import Store
from .tmux import Tmux

DOCTOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "doctor.sh")

# exit codes
CONFIG_ERROR = 4
NO_TMUX = 2
PORT_BUSY = 3
NO_TOKEN = 5


def fail(message: str, code: int) -> int:
    print(f"manager: {message}", file=sys.stderr)
    return code


def run_serve(cfg: config.Config) -> int:
    tmux = Tmux(cfg.socket)
    if not tmux.available():
        return fail("tmux is not installed (install it yourself, e.g. sudo apt install tmux)", NO_TMUX)
    if not port_free(cfg.port):
        return fail(f"port {cfg.port} is busy (MANAGER_PORT): is an engine already running there?", PORT_BUSY)
    try:
        os.makedirs(cfg.home, exist_ok=True)
    except OSError as e:
        return fail(f"cannot create the data folder {cfg.home} (MANAGER_HOME): {e.strerror}", CONFIG_ERROR)
    sessions = Sessions(Store(os.path.join(cfg.home, "data", "sessions.sqlite3")), tmux, cfg.home)
    sessions.port = cfg.port
    try:
        srv = serve(sessions, load_token(cfg.home), cfg.port)
    except OSError as e:
        return fail(f"port {cfg.port} cannot be used (MANAGER_PORT): {e.strerror}", PORT_BUSY)
    from . import host_history

    sessions.host_watch = host_history.start(sessions, cfg.home)  # type: ignore[attr-defined]  # read by api.py
    print(f"manager {VERSION} ready on http://127.0.0.1:{cfg.port} (data: {cfg.home}, tmux socket: {cfg.socket})", flush=True)
    print(f"token: run `manager token` (kept in {cfg.token_path}, 0600)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def run_token(cfg: config.Config) -> int:
    try:
        with open(cfg.token_path, encoding="utf-8") as f:
            print(f.read().strip())
        return 0
    except OSError:
        return fail(f"no token yet in {cfg.token_path}: start the engine once (manager serve)", NO_TOKEN)


def run_config(cfg: config.Config) -> int:
    print(f"host={cfg.host}\nport={cfg.port}\nhome={cfg.home}\ntmux_socket={cfg.socket}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="manager",
        description="The manAIger engine: agent sessions in a private tmux "
        "server, a local API on 127.0.0.1, an MCP server for agents. Settings: MANAGER_* "
        "environment variables (see .env.example).",
    )
    ap.add_argument("--version", action="version", version=f"manager {VERSION}")
    ap.add_argument(
        "command",
        nargs="?",
        default="serve",
        choices=("serve", "token", "config", "doctor"),
        help="serve (default): start the engine; token: print its token; config: print the settings it "
        "would use; doctor: what it needs, found or not",
    )
    a = ap.parse_args(argv)
    if a.command == "doctor":
        return subprocess.run(["bash", DOCTOR], check=False).returncode
    try:
        cfg = config.load()
    except config.ConfigError as e:
        return fail(str(e), CONFIG_ERROR)
    return {"serve": run_serve, "token": run_token, "config": run_config}[a.command](cfg)


if __name__ == "__main__":
    sys.exit(main())
