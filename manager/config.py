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
    "MANAGER_CLAUDE_DIR": "where Claude Code keeps its conversation logs, for token usage (default projects in "
    "$CLAUDE_CONFIG_DIR, else ~/.claude/projects)",
    "MANAGER_CODEX_DIR": "where Codex keeps its session logs, for token usage (default sessions in $CODEX_HOME, "
    "else ~/.codex/sessions)",
    "MANAGER_CODEX_NETWORK": "levels, separated by commas (ask, edits, auto), at which Codex's own sandbox has the "
    "network; empty (default): none",
    "MANAGER_SERVERS_FILE": "an absolute path: a JSON file of MCP servers given to every Claude Code or Codex session at "
    "its launch; it names variables, never a value; empty (default): none",
    "MANAGER_CLIENT_MAX_RUNNING": "sessions a client from outside may have running at once, its own and those under "
    "them (default 2); 0: no limit",
    "MANAGER_CLIENT_GIT": "on: a client's sessions may git push, merge and rebase by default; off (default): they may "
    "not until the owner allows it for a session",
    "MANAGER_CLIENT_FULL": "on: this machine is a sandbox, the owner may give a client from outside the cap full (no "
    "permission prompts); off (default): a client's cap stops at auto",
    "MANAGER_MEMORY_URL": "the archivist's address, e.g. http://127.0.0.1:8770: each Claude Code or Codex session then "
    "gets an access of its own to the memory (empty, the default: none)",
    "MANAGER_MEMORY_TOKEN_FILE": "an absolute path: the file that holds the archivist's owner token (read at each call, "
    "never given to a session)",
    "MANAGER_MEMORY_LEVEL": "a session's level in the memory: read, propose_items (default) or propose_changes",
    "MANAGER_MEMORY_NAME": "the memory's server name, as an agent sees it (default memory)",
    "MANAGER_GH": "the GitHub CLI the engine runs for the owner (default gh, found on the PATH): a command name or an "
    "absolute path; its sign-in is the owner's, typed in a terminal he sees",
    "MANAGER_SECRETS_COMMAND": "an absolute path: the program that gives a session's secrets by name (names on its "
    "standard input, values or a sentence on its standard output); empty (default): no session gets a secret",
    "MANAGER_TOOL_TRUST": "on (default): before Claude Code starts in a clone a provisioning made in the owner's roots, "
    "or in a worktree the engine made beside it, that folder is recorded as trusted in the tool's state file "
    "($CLAUDE_CONFIG_DIR/.claude.json, else ~/.claude.json), nothing else; off: never",
}

MEMORY_LEVELS = ("read", "propose_items", "propose_changes")
DEFAULT_MEMORY_LEVEL = "propose_items"
DEFAULT_MEMORY_NAME = "memory"
MEMORY_URL_OK = re.compile(r"^https?://[A-Za-z0-9.\-\[\]:]+(:[0-9]{1,5})?/?$")
SERVER_NAME_OK = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
PROGRAM_OK = re.compile(r"^[A-Za-z0-9_./+-]{1,200}$")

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
    client_full: bool = False
    memory_url: str = ""
    memory_token_file: str = ""
    memory_level: str = DEFAULT_MEMORY_LEVEL
    memory_name: str = DEFAULT_MEMORY_NAME
    gh: str = "gh"
    secrets_command: str = ""
    tool_trust: bool = True
    tool_state_file: str = ""
    codex_network: str = ""
    servers_file: str = ""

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

    raw, var = setting("CLIENT_FULL", env)   # Loop 007
    client_full = False
    if raw:
        if raw.strip().lower() not in ON_OFF:
            raise ConfigError(f"{var}: {raw!r} is not on or off")
        client_full = ON_OFF[raw.strip().lower()]

    raw, var = setting("MEMORY_URL", env)
    memory_url = raw.strip().rstrip("/")
    if memory_url and not MEMORY_URL_OK.match(memory_url):
        raise ConfigError(f"{var}: {raw!r} is not an address (http://host:port, no path)")
    raw, var = setting("MEMORY_TOKEN_FILE", env)
    memory_token_file = _expand(raw.strip(), env) if raw else ""
    if memory_token_file and not os.path.isabs(memory_token_file):
        raise ConfigError(f"{var}: {raw!r} is not an absolute path")
    if memory_url and not memory_token_file:
        raise ConfigError("MANAGER_MEMORY_TOKEN_FILE: needed with MANAGER_MEMORY_URL (the file of the archivist's owner token)")
    raw, var = setting("MEMORY_LEVEL", env)
    memory_level = raw.strip() or DEFAULT_MEMORY_LEVEL
    if memory_level not in MEMORY_LEVELS:
        raise ConfigError(f"{var}: {raw!r} is not one of {', '.join(MEMORY_LEVELS)}")
    raw, var = setting("MEMORY_NAME", env)
    memory_name = raw.strip() or DEFAULT_MEMORY_NAME
    if not SERVER_NAME_OK.match(memory_name) or memory_name == "manager":
        raise ConfigError(f"{var}: {raw!r} is not a server name (letters, digits, dash, underscore; not manager)")

    raw, var = setting("GH", env)
    gh = _expand(raw.strip(), env) if raw.strip() else "gh"
    if not PROGRAM_OK.match(gh) or ("/" in gh and not os.path.isabs(gh)):
        raise ConfigError(f"{var}: {raw!r} is not a program (a command name, or an absolute path)")

    raw, var = setting("SECRETS_COMMAND", env)   # Loop 008
    secrets_command = _expand(raw.strip(), env) if raw.strip() else ""
    if secrets_command and (not os.path.isabs(secrets_command) or not PROGRAM_OK.match(secrets_command)):
        raise ConfigError(f"{var}: {raw!r} is not an absolute path to a program")

    raw, var = setting("TOOL_TRUST", env)   # Loop 010, finding M32
    tool_trust = True
    if raw:
        if raw.strip().lower() not in ON_OFF:
            raise ConfigError(f"{var}: {raw!r} is not on or off")
        tool_trust = ON_OFF[raw.strip().lower()]
    raw, var = setting("CODEX_NETWORK", env)   # Loop 011
    codex_network = ",".join(x.strip() for x in raw.split(",") if x.strip())
    wrong = [x for x in codex_network.split(",") if x and x not in ("ask", "edits", "auto")]
    if wrong:
        raise ConfigError(f"{var}: {raw!r}: levels among ask, edits, auto (full has no sandbox)")
    raw, var = setting("SERVERS_FILE", env)
    servers_file = _expand(raw.strip(), env) if raw.strip() else ""
    if servers_file and not os.path.isabs(servers_file):
        raise ConfigError(f"{var}: {raw!r} is not an absolute path")

    cdir = env.get("CLAUDE_CONFIG_DIR", "").strip()
    tool_state_file = os.path.join(_expand(cdir, env), ".claude.json") if cdir else _expand("~/.claude.json", env)

    return Config(
        host=host,
        port=port,
        home=home,
        socket=socket,
        host_sample=host_sample,
        client_max_running=client_max_running,
        client_git=client_git,
        client_full=client_full,
        memory_url=memory_url,
        memory_token_file=memory_token_file,
        memory_level=memory_level,
        memory_name=memory_name,
        gh=gh,
        secrets_command=secrets_command,
        tool_trust=tool_trust,
        tool_state_file=tool_state_file,
        codex_network=codex_network,
        servers_file=servers_file,
    )
