"""A client of the engine's local API, standard library only: what the panel uses, and what any script may use.

It talks to 127.0.0.1 and to nothing else. It holds the token it was given and never prints it: an error names the
route and the engine's own message, not the request's headers.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import quote

LOOPBACK = "127.0.0.1"


class EngineError(Exception):
    """kind: « down » (nothing answers on the port), « timeout », « refused » (401: not this engine's token), « http »
    (any other error status: `status` and the engine's message)."""

    def __init__(self, message: str, kind: str = "http", status: int = 0) -> None:
        super().__init__(message)
        self.kind, self.status = kind, status


class Client:
    def __init__(self, port: int, token: str, timeout: float = 5.0) -> None:
        self.port, self.timeout = port, timeout
        self._token = token
        self.base = f"http://{LOOPBACK}:{port}"

    def __repr__(self) -> str:  # never the token
        return f"Client({self.base})"

    def call(self, method: str, path: str, body: dict[str, Any] | None = None, timeout: float | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Authorization", "Bearer " + self._token)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            try:
                said = str(json.loads(e.read().decode("utf-8")).get("error", ""))
            except (ValueError, AttributeError, OSError):
                said = ""
            if e.code == 401:
                raise EngineError("the engine refused the token: it is not this engine's (MANAGER_HOME)", "refused", 401)
            raise EngineError(said or f"{method} {path}: HTTP {e.code}", "http", e.code)
        except (socket.timeout, TimeoutError):
            raise EngineError(f"the engine did not answer in time ({method} {path})", "timeout")
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise EngineError(f"the engine did not answer in time ({method} {path})", "timeout")
            raise EngineError(f"no engine answers on {LOOPBACK}:{self.port}", "down")
        except (ConnectionError, OSError):
            raise EngineError(f"no engine answers on {LOOPBACK}:{self.port}", "down")

    # -------------------------------------------------------------- reads
    def health(self) -> dict[str, Any]:
        return dict(self.call("GET", "/health", timeout=2.0))

    def tools(self) -> dict[str, Any]:
        """Each tool: {"label", "program", "installed", "install"} (since 0.2.1)."""
        return dict(self.call("GET", "/tools"))

    def tree(self) -> dict[str, Any]:
        return dict(self.call("GET", "/tree"))

    def session(self, sid: str) -> dict[str, Any]:
        return dict(self.call("GET", f"/sessions/{quote(sid)}"))

    def preview(self, sid: str, lines: int = 40) -> str:
        return str(self.call("GET", f"/sessions/{quote(sid)}/preview?lines={int(lines)}").get("text", ""))

    def attach_command(self, sid: str) -> list[str]:
        return [str(x) for x in self.call("GET", f"/sessions/{quote(sid)}/attach").get("command", [])]

    def host(self) -> dict[str, Any]:
        return dict(self.call("GET", "/host", timeout=10.0))

    def usage(self) -> dict[str, Any]:
        return dict(self.call("GET", "/usage", timeout=20.0))

    # -------------------------------------------------------------- actions
    def create(self, **fields: Any) -> dict[str, Any]:
        return dict(self.call("POST", "/sessions", fields))

    def send(self, sid: str, text: str, enter: bool = True) -> None:
        self.call("POST", f"/sessions/{quote(sid)}/send", {"text": text, "enter": enter})

    def keys(self, sid: str, keys: list[str]) -> None:
        self.call("POST", f"/sessions/{quote(sid)}/keys", {"keys": keys})

    def stop(self, sid: str) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/stop", {}))

    def restart(self, sid: str) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/restart", {}))

    def archive(self, sid: str) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/archive", {}))

    # Loop 003: what the tree of the two-pane panel does to a session or a group
    def rename(self, sid: str, name: str) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/rename", {"name": name}))

    def move(self, sid: str, group: str, index: int = 1_000_000) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/move", {"group": group, "index": index}))

    def fold(self, group: str, folded: bool) -> dict[str, Any]:
        return dict(self.call("POST", f"/groups/{quote(group, safe='')}/fold", {"folded": folded}))

    def conversations(self, sid: str) -> list[dict[str, Any]]:
        return list(self.call("GET", f"/sessions/{quote(sid)}/conversations").get("conversations", []))

    def resume(self, sid: str, conversation: str = "") -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/resume", {"conversation": conversation}))

    def fork(self, sid: str, name: str = "") -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/fork", {"name": name}))

    def wrap_up(self, sid: str, archive: bool = True) -> dict[str, Any]:
        return dict(self.call("POST", f"/sessions/{quote(sid)}/wrapup", {"archive": archive}))

    def remove(self, sid: str) -> None:
        self.call("DELETE", f"/sessions/{quote(sid)}")
