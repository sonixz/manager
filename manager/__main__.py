"""manager [serve | panel | status | stop | token | config | doctor]: the manAIger engine (Linux or WSL, with tmux).

Configuration comes from the environment only (manager/config.py); a wrong value, a missing tmux or a busy port stops
the start with one line that names the cause.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import signal
import subprocess
import sys
import time

from . import config, engine
from .api import VERSION, load_token, port_free, serve
from .client import Client, EngineError
from .gh import GitHub
from .memory import Memory
from .sessions import Sessions
from .store import Store
from .tmux import Tmux

DOCTOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "doctor.sh")

# exit codes
CONFIG_ERROR = 4
NO_TMUX = 2
PORT_BUSY = 3
NO_TOKEN = 5
NO_PANEL_LIBRARY = 6
NO_ENGINE = 7
NOT_OURS = 8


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
    sessions.client_max_running = cfg.client_max_running  # Loop 004: clients from outside
    sessions.client_git = cfg.client_git
    sessions.mcp_clients.allow_full = cfg.client_full   # Loop 007
    if cfg.memory_url:   # Loop 005: each session's own access to the memory
        sessions.memory = Memory(cfg.memory_url, cfg.memory_token_file, cfg.home, cfg.memory_level, cfg.memory_name)
    sessions.github = GitHub(cfg.gh)   # Loop 006: the owner's GitHub CLI, never its token
    sessions.secretgate.command = cfg.secrets_command   # Loop 008: the provider of secrets, by name
    sessions.trust_file = cfg.tool_state_file if cfg.tool_trust else ""   # Loop 010 (M32)
    sessions.servers_file = cfg.servers_file   # Loop 011: the MCP servers the owner names for his sessions
    try:
        srv = serve(sessions, load_token(cfg.home), cfg.port)
    except OSError as e:
        return fail(f"port {cfg.port} cannot be used (MANAGER_PORT): {e.strerror}", PORT_BUSY)
    from . import host_history

    sessions.host_watch = host_history.start(sessions, cfg.home)  # type: ignore[attr-defined]  # read by api.py
    instance = engine.new_instance()
    sessions.instance = instance  # type: ignore[attr-defined]  # answered by GET /health
    engine.write_record(cfg.home, cfg.port, instance, VERSION, cfg.socket, os.environ.get("TMUX_TMPDIR", ""))
    print(f"manager {VERSION} ready on http://127.0.0.1:{cfg.port} (data: {cfg.home}, tmux socket: {cfg.socket})", flush=True)
    print(f"token: run `manager token` (kept in {cfg.token_path}, 0600)", flush=True)

    def on_term(signum: int, frame: object) -> None:  # `manager stop`: end like Ctrl+C, the sessions stay in tmux
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, on_term)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        engine.drop_record(cfg.home, instance)
    return 0


def run_token(cfg: config.Config) -> int:
    try:
        with open(cfg.token_path, encoding="utf-8") as f:
            print(f.read().strip())
        return 0
    except OSError:
        return fail(f"no token yet in {cfg.token_path}: start the engine once (manager serve)", NO_TOKEN)


def run_panel(cfg: config.Config, one_screen: bool = False) -> int:
    """The panel, on this data folder's engine on MANAGER_PORT. When nothing answers there, it starts one in the
    background (its own session, its output in runtime/engine.log), which keeps running when the panel quits."""
    if importlib.util.find_spec("textual") is None:
        return fail('the panel needs Textual, an optional extra: pip install "manager[panel]"', NO_PANEL_LIBRARY)
    said = ""
    found = engine.identify(cfg.home, cfg.port)
    if not found.running and found.answers and not os.path.exists(cfg.token_path):
        return fail(f"port {cfg.port} answers, but not as an engine of the data folder {cfg.home}: set MANAGER_PORT to a free port", NO_ENGINE)  # fmt: skip
    if not found.running and not found.answers:
        if not port_free(cfg.port):
            return fail(f"port {cfg.port} is busy and nothing answers there as an engine: set MANAGER_PORT to a free port", PORT_BUSY)  # fmt: skip
        try:
            pid = engine.start_detached(cfg.home, cfg.port)
        except RuntimeError as e:
            return fail(f"{e} (log: {engine.log_path(cfg.home)})", NO_ENGINE)
        said = (
            f"no engine answered on 127.0.0.1:{cfg.port}, so one was started in the background (pid {pid}, log: "
            f"{engine.log_path(cfg.home)}); it keeps running after the panel: `manager stop` stops it"
        )
        print(f"manager: {said}", file=sys.stderr, flush=True)
        said = f"an engine was started for you (pid {pid}); it keeps running after the panel: `manager stop` stops it"
    try:
        with open(cfg.token_path, encoding="utf-8") as f:
            token = f.read().strip()
    except OSError:
        return fail(f"no token in {cfg.token_path}: the engine on port {cfg.port} is not this data folder's", NO_ENGINE)
    client = Client(cfg.port, token)
    try:
        client.health()
        client.tools()  # the token is this engine's
    except EngineError as e:
        if e.kind == "refused":
            return fail(
                f"the engine on port {cfg.port} does not take the token of {cfg.home}: is MANAGER_HOME the engine's?", NO_ENGINE
            )
        return fail(f"no engine answers on 127.0.0.1:{cfg.port}: {e}", NO_ENGINE)
    from . import panel

    inner = os.environ.get("MANAGER_PANEL_SESSION", "")
    if inner:  # the tree pane of a panel session (Loop 003)
        return panel.run_tree(client, cfg.home, inner, os.environ.get("MANAGER_TMUX_SOCKET") or cfg.socket)
    if one_screen or not sys.stdin.isatty():
        return panel.run(client, cfg.home, said=said)
    code, why = panel.two_panes(cfg.home, cfg.port, cfg.socket, said)
    if why:
        return fail(why, code)
    return code


def run_status(cfg: config.Config) -> int:
    """Whether this data folder's engine runs on MANAGER_PORT: 0 it runs, 7 it does not, 8 the port is someone else's."""
    found = engine.identify(cfg.home, cfg.port)
    if found.running:
        since = time.strftime("%Y-%m-%d %H:%M", time.localtime(found.started)) if found.started else "?"
        print(f"running: pid {found.pid}, port {cfg.port}, version {found.version}, since {since}")
        print(f"data: {cfg.home} · log (when started by the panel): {engine.log_path(cfg.home)}")
        return 0
    if found.answers:
        print(f"not this data folder's engine: {found.why}")
        return NOT_OURS
    print(f"not running on port {cfg.port}" + (f" ({found.why})" if found.why else ""))
    return NO_ENGINE


def run_stop(cfg: config.Config) -> int:
    """Stops this data folder's engine on MANAGER_PORT, by its pid; the sessions keep running in tmux."""
    stopped, said = engine.stop(cfg.home, cfg.port)
    if stopped:
        print(f"{said}; its sessions keep running in tmux, and the next start finds them")
        return 0
    if said.startswith("nothing stopped"):
        return fail(said, NOT_OURS)
    print(said)
    return 0


def run_config(cfg: config.Config) -> int:
    print(f"host={cfg.host}\nport={cfg.port}\nhome={cfg.home}\ntmux_socket={cfg.socket}")
    print(f"client_max_running={cfg.client_max_running}\nclient_git={'on' if cfg.client_git else 'off'}\nclient_full={'on' if cfg.client_full else 'off'}")
    print(f"memory_url={cfg.memory_url or 'off'}\nmemory_token_file={cfg.memory_token_file}")
    print(f"memory_level={cfg.memory_level}\nmemory_name={cfg.memory_name}")
    print(f"gh={cfg.gh}")
    print(f"secrets_command={cfg.secrets_command or '(none)'}")
    print(f"tool_trust={'on' if cfg.tool_trust else 'off'}\ntool_state_file={cfg.tool_state_file}")
    print(f"codex_network={cfg.codex_network or '(none)'}\nservers_file={cfg.servers_file or '(none)'}")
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
        choices=("serve", "panel", "status", "stop", "token", "config", "doctor"),
        help="serve (default): start the engine in this terminal; panel: the panel in the terminal (needs the extra "
        "« panel »; starts an engine in the background when none answers); status: whether the engine runs; stop: "
        "stop it (the sessions keep running); token: print its token; config: print the settings it would use; "
        "doctor: what it needs, found or not",
    )
    ap.add_argument("--one-screen", action="store_true", help="panel: the one screen of 0.2 instead of the two panes")
    a = ap.parse_args(argv)
    if a.command == "doctor":
        return subprocess.run(["bash", DOCTOR], check=False).returncode
    try:
        cfg = config.load()
    except config.ConfigError as e:
        return fail(str(e), CONFIG_ERROR)
    if a.command == "panel":
        return run_panel(cfg, a.one_screen)
    commands = {"serve": run_serve, "panel": run_panel, "status": run_status, "stop": run_stop, "token": run_token}
    return {**commands, "config": run_config}[a.command](cfg)


if __name__ == "__main__":
    sys.exit(main())
