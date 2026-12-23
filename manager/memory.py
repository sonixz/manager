"""Loop 005: each session's own access to the memory (the archivist's MCP server).

When the owner names an archivist (MANAGER_MEMORY_URL, and MANAGER_MEMORY_TOKEN_FILE for its owner token), the engine
asks it for an access of each Claude Code or Codex session's own at its launch (POST /mcp/clients), and takes it back
when the session is archived or removed (DELETE /mcp/clients/<id>). The model is Agent Manager GD's engine/brain.py
(one key per session, level propose_items, revoked at the removal), the archivist's own routes, nothing changed in it.

Where things are:
- the archivist's owner token: in the owner's file, read at each call, never written anywhere by the engine, never
  given to a session (Claude Code sessions are denied reading it);
- a session's own token: <home>/memory/<session id>.token (0600, folder 0700), read by the relay (memory_relay.py)
  that the session starts as its MCP server; the session's MCP configuration names the relay, never the token;
- the access's id (not a secret): in the session's record, column brain_client (Agent Manager GD's name).

A call has a timeout of a few seconds: a session whose access could not be made starts without the memory, and its
record says why (memory_note).
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RELAY = os.path.join(HERE, "memory_relay.py")
PREFIX = "manager · "  # the access's name in the archivist starts with it: the owner sees who made it
TIMEOUT_S = 5.0
ID_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class MemoryUnavailable(Exception):
    """The archivist could not be asked: its message says why, without any token."""


class Memory:
    def __init__(
        self, url: str, token_file: str, home: str, level: str = "propose_items", name: str = "memory", timeout: float = TIMEOUT_S
    ):
        self.url = url.rstrip("/")
        self.token_file = token_file
        self.home = home
        self.level = level
        self.name = name
        self.timeout = timeout

    @property
    def folder(self) -> str:
        return os.path.join(self.home, "memory")

    def token_path(self, sid: str) -> str:
        return os.path.join(self.folder, sid + ".token")

    def describe(self) -> dict:
        """What the owner may see of the setting: never the token, nor the token file's content."""
        return {"on": True, "url": self.url, "level": self.level, "name": self.name}

    # ---------------------------------------------------------------- calls to the archivist
    def _owner_token(self) -> str:
        try:
            with open(self.token_file, encoding="utf-8") as f:
                token = f.read().strip()
        except OSError as e:
            raise MemoryUnavailable(f"the archivist's owner token file cannot be read ({e.strerror or 'error'})") from None
        if not token:
            raise MemoryUnavailable("the archivist's owner token file is empty")
        return token

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            self.url + path,
            data=data,
            method=method,
            headers={"Authorization": "Bearer " + self._owner_token(), "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                text = r.read()
        except urllib.error.HTTPError as e:
            raise MemoryUnavailable(f"the archivist answered {e.code} to {method} {path}") from None
        except (OSError, ValueError) as e:  # refused, timed out, unknown host
            reason = getattr(e, "reason", None) or e
            raise MemoryUnavailable(f"the archivist did not answer ({str(reason)[:80]})") from None
        try:
            out = json.loads(text or b"{}")
        except ValueError:
            raise MemoryUnavailable(f"the archivist's answer to {method} {path} is not JSON") from None
        return out if isinstance(out, dict) else {}

    def connect(self, sid: str, label: str) -> str:
        """A new access for this session: its id; its token goes to the session's token file only."""
        out = self._call("POST", "/mcp/clients", {"name": (PREFIX + label)[:60], "level": self.level})
        cid, token = str(out.get("id") or ""), str(out.get("token") or "")
        if not (ID_OK.match(cid) and token):
            raise MemoryUnavailable("the archivist's answer has no access id or token")
        os.makedirs(self.folder, exist_ok=True)
        os.chmod(self.folder, 0o700)
        path = self.token_path(sid)
        tmp = path + ".new"
        try:
            os.remove(tmp)
        except OSError:
            pass
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token)
        os.replace(tmp, path)
        return cid

    def revoke(self, sid: str, cid: str) -> str:
        """Takes the access back and deletes its token file. Returns '' or why the archivist was not told (the file
        is deleted either way: the session can no longer use it)."""
        try:
            os.remove(self.token_path(sid))
        except OSError:
            pass
        if not cid:
            return ""
        try:
            self._call("DELETE", "/mcp/clients/" + cid)
        except MemoryUnavailable as e:
            return str(e)
        return ""

    def server(self, sid: str) -> dict:
        """The stdio server a session starts: the relay, with the archivist's address and the session's token file."""
        return {
            "type": "stdio",
            "command": sys.executable or "python3",
            "args": [RELAY, "--url", self.url, "--token-file", self.token_path(sid)],
        }
