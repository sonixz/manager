"""Configuration from the environment only, checked at start: a wrong value stops the start with one line that
names its variable.

Every setting is read from MANAGER_<NAME>. The variables of Agent Manager GD (AGMGD_<NAME>) are still read when the
MANAGER_ one is not set, except inside a session of Agent Manager GD (AGMGD_SESSION is set there): in such a session
those variables describe the engine that started it, and following them would land on its port and data folder.

The defaults are new values, never those of Agent Manager GD (port 8790, tmux socket agmgd, data folder
agent-manager-gd), which may run on the same machine, and the default port is outside 8765 to 8789 (Archivist's
engines). Those three values are refused outright: a trial must never reach the live engine's sessions.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8730
DEFAULT_SOCKET = "manaiger"
DEFAULT_FOLDER = "manaiger"

# Agent Manager GD's own values: refused, so a trial never touches the live engine or its sessions.
LIVE_PORT = 8790
LIVE_SOCKET = "agmgd"
LIVE_FOLDER = "agent-manager-gd"
ARCHIVIST_PORTS = range(8765, 8790)  # Archivist's engines: the default stays outside

LOCAL_HOSTS = ("127.0.0.1", "localhost")
SOCKET_OK = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

# Every variable the engine reads, with what it does (README and .env.example list the same).
VARIABLES = {
    "MANAGER_HOST": "address to bind: 127.0.0.1 only (localhost is accepted and means the same)",
    "MANAGER_PORT": f"HTTP port of the local API (default {DEFAULT_PORT})",
    "MANAGER_HOME": f"data folder: token, database, per-session files (default $XDG_DATA_HOME/{DEFAULT_FOLDER})",
    "MANAGER_TMUX_SOCKET": f"name of the private tmux server's socket, tmux -L <name> (default {DEFAULT_SOCKET})",
    "MANAGER_HOST_SAMPLE": "seconds between two readings of memory and processor (default 30); 0 or off stops them",
    "MANAGER_CLAUDE_DIR": "where Claude Code keeps its conversation logs, for token usage (default ~/.claude/projects)",
    "MANAGER_CODEX_DIR": "where Codex keeps its session logs, for token usage (default ~/.codex/sessions)",
    "MANAGER_CLIENT_MAX_RUNNING": "sessions a client from outside may have running at once, its own and those under "
    "them (default 2); 0: no limit",
    "MANAGER_CLIENT_GIT": "on: a client's sessions may git push, merge and rebase by default; off (default): they may "
    "not until the owner allows it for a session",
}

DEFAULT_CLIENT_MAX_RUNNING = 2
ON_OFF = {"on": True, "yes": True, "true": True, "1": True, "off": False, "no": False, "false": False, "0": False}


class ConfigError(ValueError):
    """A wrong configuration value; its message names the variable."""


def _expand(path: str, env) -> str:
    """~ as the HOME of the environment read (os.path.expanduser always reads the process's own)."""
    if path == "~" or path.startswith("~/"):
        return (env.get("HOME") or os.path.expanduser("~")) + path[1:]
    return path


def setting(name: str, env=None) -> tuple[str, str]:
    """(value, the variable it came from) for MANAGER_<name>, else AGMGD_<name> outside an Agent Manager GD session;
    ("", "") when neither is set."""
    env = os.environ if env is None else env
    value = env.get("MANAGER_" + name, "")
    if value != "":
        return value, "MANAGER_" + name
    if not env.get("AGMGD_SESSION"):
        value = env.get("AGMGD_" + name, "")
        if value != "":
            return value, "AGMGD_" + name
    return "", ""


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    home: str
    socket: str
    host_sample: str
    client_max_running: int = DEFAULT_CLIENT_MAX_RUNNING
    client_git: bool = False

    @property
    def token_path(self) -> str:
        return os.path.join(self.home, "runtime", "api_token")


def load(env=None) -> Config:
    """The configuration, or ConfigError on the first wrong value."""
    env = os.environ if env is None else env

    raw, var = setting("HOST", env)
    if raw and raw not in LOCAL_HOSTS:
        raise ConfigError(f"{var}: {raw!r} is refused: the engine binds 127.0.0.1 only (it is not safe on a network)")
    host = DEFAULT_HOST

    raw, var = setting("PORT", env)
    port = DEFAULT_PORT
    if raw:
        if not raw.isdigit() or not 1 <= int(raw) <= 65535:
            raise ConfigError(f"{var}: {raw!r} is not a port (a whole number from 1 to 65535)")
        port = int(raw)
        if port == LIVE_PORT:
            raise ConfigError(f"{var}: {LIVE_PORT} is the port of Agent Manager GD: choose another one")

    raw, var = setting("HOME", env)
    if raw:
        home = _expand(raw, env)
        if not os.path.isabs(home):
            raise ConfigError(f"{var}: {raw!r} is not an absolute folder")
        if os.path.exists(home) and not os.path.isdir(home):
            raise ConfigError(f"{var}: {raw!r} is a file, not a folder")
    else:
        var = "MANAGER_HOME"
        base = env.get("XDG_DATA_HOME") or _expand("~/.local/share", env)
        home = os.path.join(base, DEFAULT_FOLDER)
    home = os.path.normpath(home)
    if os.path.basename(home) == LIVE_FOLDER:
        raise ConfigError(f"{var}: {home} is the data folder of Agent Manager GD: choose another one")

    raw, var = setting("TMUX_SOCKET", env)
    socket = raw or DEFAULT_SOCKET
    if raw and not SOCKET_OK.match(raw):
        raise ConfigError(f"{var}: {raw!r} is not a socket name (letters, digits, dot, dash, underscore; 1 to 64)")
    if socket == LIVE_SOCKET:
        raise ConfigError(f"{var}: {LIVE_SOCKET} is the tmux socket of Agent Manager GD: choose another one")

    raw, var = setting("HOST_SAMPLE", env)
    if raw and raw.strip().lower() not in ("off", "no", "false"):
        try:
            float(raw)
        except ValueError:
            raise ConfigError(f"{var}: {raw!r} is not a number of seconds (or off)") from None

    host_sample = raw

    raw, var = setting("CLIENT_MAX_RUNNING", env)
    client_max_running = DEFAULT_CLIENT_MAX_RUNNING
    if raw:
        if not raw.isdigit() or int(raw) > 1000:
            raise ConfigError(f"{var}: {raw!r} is not a number of sessions (a whole number from 0, no limit, to 1000)")
        client_max_running = int(raw)

    raw, var = setting("CLIENT_GIT", env)
    client_git = False
    if raw:
        if raw.strip().lower() not in ON_OFF:
            raise ConfigError(f"{var}: {raw!r} is not on or off")
        client_git = ON_OFF[raw.strip().lower()]

    return Config(
        host=host,
        port=port,
        home=home,
        socket=socket,
        host_sample=host_sample,
        client_max_running=client_max_running,
        client_git=client_git,
    )
