"""Per-session tokens: each session's own key to the local API, with that session's rights only.

A token is made when the session's tmux session is made (its program gets it in MANAGER_SESSION_TOKEN, and so does
the manager MCP server it starts), replaced when the tmux session is made again, and revoked when the session is
archived or removed. Only a SHA-256 digest is kept, in a table of its own beside the session records; the token
itself is never written to a file. The engine's full token is never given to a session.
"""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
import threading
import time
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS session_tokens (
    session_id TEXT PRIMARY KEY,
    digest TEXT NOT NULL UNIQUE,
    created REAL NOT NULL
);
"""


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SessionTokens:
    def __init__(self, path: str) -> None:
        self.path = path
        self._lock = threading.Lock()
        with closing(self._db()) as db, db:
            db.executescript(SCHEMA)

    def _db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def issue(self, sid: str) -> str:
        """A new token for this session; the one it had stops working."""
        token = secrets.token_urlsafe(32)
        with self._lock, closing(self._db()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO session_tokens (session_id, digest, created) VALUES (?, ?, ?)",
                (sid, digest(token), time.time()),
            )
        return token

    def revoke(self, sid: str) -> None:
        with self._lock, closing(self._db()) as db, db:
            db.execute("DELETE FROM session_tokens WHERE session_id = ?", (sid,))

    def session_of(self, token: str) -> str:
        """The session this token belongs to, or '' (unknown, revoked or empty)."""
        if not token:
            return ""
        with closing(self._db()) as db:
            row = db.execute("SELECT session_id FROM session_tokens WHERE digest = ?", (digest(token),)).fetchone()
        return row[0] if row else ""

    def digests(self) -> set[str]:
        """The digest of every live session token (masked wherever a client reads)."""
        with closing(self._db()) as db:
            return {r[0] for r in db.execute("SELECT digest FROM session_tokens")}
