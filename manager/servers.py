"""The MCP servers the owner names for his sessions (Loop 011, finding M52): one file, given at each launch whatever the
tool. It holds names and addresses, never a value that opens something: a key is named, and the tool reads it from the
session's environment (a session's secrets, Loop 008).

  {"mcpServers": {"docs": {"url": "https://example.org/mcp"},
                  "issues": {"url": "https://example.org/issues", "bearer_env": "ISSUES_TOKEN"},
                  "files": {"command": "/usr/bin/files-mcp", "args": ["--read"], "env_vars": ["FILES_ROOT"]}}}"""

from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlsplit

from .config import SERVER_NAME_OK
from .mcp_clients import mask

VARIABLE_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
KEYS = {"type", "url", "bearer_env", "command", "args", "env_vars"}
MAX_SERVERS = 20
_cache: dict[str, tuple[tuple[int, int], dict[str, dict[str, Any]], str]] = {}


class ServersError(ValueError):
    """The file cannot be used; the message says why and repeats no value of it."""


def _one(name: str, raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ServersError(f"{name}: not an object")
    for word in ("env", "headers"):
        if word in raw:
            raise ServersError(f"{name}: « {word} » would hold a value: name the variable instead (env_vars, bearer_env)")
    unknown = sorted(set(raw) - KEYS)
    if unknown:
        raise ServersError(f"{name}: unknown key {mask(str(unknown[0]))[:40]}")
    if ("url" in raw) == ("command" in raw):
        raise ServersError(f"{name}: a url or a command, one of them")
    if "url" in raw:
        url = str(raw["url"])
        try:
            parts = urlsplit(url)
        except ValueError:
            raise ServersError(f"{name}: its url cannot be read") from None
        if parts.scheme not in ("http", "https") or not parts.hostname or re.search(r"\s", url):
            raise ServersError(f"{name}: its url is not an http address")
        if "@" in parts.netloc or parts.query or parts.fragment or mask(url) != url:
            raise ServersError(f"{name}: its url carries more than an address (a user, a query or a key)")
        bearer = str(raw.get("bearer_env") or "")
        if bearer and not VARIABLE_OK.match(bearer):
            raise ServersError(f"{name}: bearer_env is the name of a variable")
        return {"type": "http", "url": url, "bearer_env": bearer}
    command, args, names = raw["command"], raw.get("args") or [], raw.get("env_vars") or []
    if not isinstance(command, str) or not command.strip():
        raise ServersError(f"{name}: its command is not a program")
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise ServersError(f"{name}: args is a list of words")
    if any(mask(a) != a for a in [command, *args]):
        raise ServersError(f"{name}: a word of its command looks like a key: name a variable instead (env_vars)")
    if not isinstance(names, list) or not all(isinstance(n, str) and VARIABLE_OK.match(n) for n in names):
        raise ServersError(f"{name}: env_vars is a list of names")
    return {"type": "stdio", "command": command, "args": list(args), "env_vars": list(names)}


def parse(text: str, taken: tuple[str, ...] = ()) -> dict[str, dict[str, Any]]:
    try:
        data = json.loads(text)
    except ValueError:
        raise ServersError("not JSON") from None
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict):
        raise ServersError("no « mcpServers » object")
    if len(servers) > MAX_SERVERS:
        raise ServersError(f"more than {MAX_SERVERS} servers")
    out = {}
    for name, raw in servers.items():
        if not SERVER_NAME_OK.match(name):
            raise ServersError("a server's name is letters, digits, dash and underscore")
        if name in taken:
            raise ServersError(f"{name}: this name is the engine's own")
        out[name] = _one(name, raw)
    return out


def load(path: str, taken: tuple[str, ...] = ()) -> tuple[dict[str, dict[str, Any]], str]:
    """(the servers, why there is none). Read again when the file changes; a file with one wrong entry gives none."""
    if not path:
        return {}, ""
    try:
        st = os.stat(path)
        stamp = (st.st_mtime_ns, st.st_size)
        hit = _cache.get(path)
        if hit and hit[0] == stamp:
            return hit[1], hit[2]
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return {}, "the owner's servers: not given (their file could not be read)"
    try:
        found, why = parse(text, taken), ""
    except ServersError as e:
        found, why = {}, f"the owner's servers: not given ({e})"
    _cache[path] = (stamp, found, why)
    return found, why


def for_claude(server: dict[str, Any]) -> dict[str, Any]:
    """One entry of Claude Code's --mcp-config. A key stays a name there: the tool fills it from its environment."""
    if server["type"] == "http":
        out = {"type": "http", "url": server["url"]}
        if server.get("bearer_env"):
            out["headers"] = {"Authorization": "Bearer ${" + server["bearer_env"] + "}"}
        return out
    return {"type": "stdio", "command": server["command"], "args": server["args"]}  # it starts with the session's variables


def for_codex(name: str, server: dict[str, Any]) -> list[str]:
    """One server as options of Codex. Codex starts a server with a short list of variables of its own: the others it needs
    are named here, or it gets none of them."""
    pairs = {}
    if server["type"] == "http":
        pairs["url"] = server["url"]
        if server.get("bearer_env"):
            pairs["bearer_token_env_var"] = server["bearer_env"]
    else:
        pairs["command"], pairs["args"] = server["command"], server["args"]
        if server.get("env_vars"):
            pairs["env_vars"] = server["env_vars"]
    return [x for k, v in pairs.items() for x in ("-c", f"mcp_servers.{name}.{k}=" + json.dumps(v))]
