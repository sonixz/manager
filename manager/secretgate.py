"""Loop 008: secrets given to a session, by name. The engine keeps no vault and writes no value.

The model is Agent Manager GD's (engine/sessions.py with_secrets and redeem_ticket, engine/secret_launch.py; MIT, same
owner), with one change: the values come from a provider the owner names, never from a store of the engine's own.

- A session's record holds the NAMES of its secrets (column `secrets`, JSON, at most 32).
- The provider is a command (MANAGER_SECRETS_COMMAND, an absolute path), run without a shell and with an environment of
  four variables. On its standard input: {"names": [...], "session": {"id": ..., "name": ...}}. On its standard
  output: {"values": {NAME: value}} or {"error": "a sentence the owner understands"} (« the vault is closed »).
  The engine holds no credential for it: the command decides how it reaches its vault.
- The values are asked at the start, before anything is made: a provider that cannot give them refuses the start.
  They stay in this process's memory with a single-use ticket, 90 seconds at most, until the launcher
  (secret_launch.py) trades the ticket on 127.0.0.1 (POST /secret-ticket, no token: the ticket is the right), sets them
  in its own environment and becomes the program. No file, no tmux environment, no command line holds a value.
- A journal (table secret_journal) says when, which session, which names and what happened, never a value.
- The SHA-256 of every value given since the engine started is kept in memory, so what a client reads masks them.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import subprocess
import threading
import time
from contextlib import closing

NAME_OK = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
RESERVED = {
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "SHELL",
    "TERM",
    "LANG",
    "PWD",
    "TMPDIR",
    "TMUX",
    "TMUX_TMPDIR",
    "LD_PRELOAD",
    "LD_LIBRARY_PATH",
    "PYTHONPATH",
    "PYTHONHOME",
    "NODE_OPTIONS",
    "GIT_SSH_COMMAND",
    "SSH_AUTH_SOCK",
    "BASH_ENV",
    "ENV",
}
RESERVED_PREFIXES = ("MANAGER_", "AGMGD_", "CLAUDE_", "CODEX_")
MAX_NAMES = 32
MAX_VALUE = 16_000
TICKET_LIFE = 90.0
PROVIDER_TIMEOUT = 10.0
JOURNAL_KEEP = 2000

SCHEMA = """
CREATE TABLE IF NOT EXISTS secret_journal (
    at REAL NOT NULL,
    session TEXT NOT NULL,
    names TEXT NOT NULL,
    what TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
"""


class SecretsRefused(Exception):
    """A start refused because its secrets cannot be given: the message is said to the owner, and holds no value."""


def clean_names(names) -> list[str]:
    """Names checked: a list of at most 32, each like API_KEY, none of the reserved ones."""
    if names in (None, ""):
        return []
    if not isinstance(names, list):
        raise ValueError("secrets: a list of names")
    out: list[str] = []
    for n in names:
        n = str(n or "").strip()
        if not NAME_OK.match(n):
            raise ValueError(f"secret name {n!r}: capital letters, digits and _, starting with a letter (2 to 64)")
        if n in RESERVED or n.startswith(RESERVED_PREFIXES):
            raise ValueError(f"secret name {n}: reserved (the session's own variables)")
        if n not in out:
            out.append(n)
    if len(out) > MAX_NAMES:
        raise ValueError(f"at most {MAX_NAMES} secrets for a session")
    return out


class SecretGate:
    def __init__(self, db_path: str, command: str = ""):
        self.db_path = db_path
        self.command = command
        self._tickets: dict[str, tuple[str, dict, float]] = {}
        self._lock = threading.Lock()
        self.digests: set[str] = set()
        with closing(sqlite3.connect(db_path, timeout=5)) as db, db:
            db.executescript(SCHEMA)

    # ------------------------------------------------------------------ the journal (never a value)
    def journal(self, sid: str, names: list[str], what: str, note: str = "") -> None:
        with closing(sqlite3.connect(self.db_path, timeout=5)) as db, db:
            db.execute(
                "INSERT INTO secret_journal (at, session, names, what, note) VALUES (?, ?, ?, ?, ?)",
                (time.time(), sid, json.dumps(names), what, note[:300]),
            )
            db.execute(
                "DELETE FROM secret_journal WHERE rowid NOT IN (SELECT rowid FROM secret_journal ORDER BY at DESC LIMIT ?)",
                (JOURNAL_KEEP,),
            )

    def lines(self, limit: int = 50) -> list[dict]:
        with closing(sqlite3.connect(self.db_path, timeout=5)) as db:
            rows = db.execute(
                "SELECT at, session, names, what, note FROM secret_journal ORDER BY at DESC, rowid DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{"at": r[0], "session": r[1], "names": json.loads(r[2]), "what": r[3], "note": r[4]} for r in rows]

    def describe(self) -> dict:
        return {
            "provider": bool(self.command),
            "command": os.path.basename(self.command) if self.command else "",
            "ticket_life_s": TICKET_LIFE,
            "journal": self.lines(),
        }

    # ------------------------------------------------------------------ the provider
    def fetch(self, sid: str, label: str, names: list[str]) -> dict[str, str]:
        """The values of these names, from the provider; SecretsRefused with a sentence otherwise. Nothing is kept
        but in the ticket that follows."""
        if not names:
            return {}
        if not self.command:
            self.journal(sid, names, "refused", "no provider")
            raise SecretsRefused(
                "this session needs secrets (" + ", ".join(names) + ") and the engine has no provider "
                "of secrets: the owner sets MANAGER_SECRETS_COMMAND"
            )
        if not (os.path.isfile(self.command) and os.access(self.command, os.X_OK)):
            self.journal(sid, names, "refused", "provider cannot be run")
            raise SecretsRefused(
                f"the provider of secrets ({os.path.basename(self.command)}) cannot be run: the owner "
                "checks MANAGER_SECRETS_COMMAND"
            )
        env = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": os.environ.get("HOME", "/"),
            "LANG": "C.UTF-8",
            "MANAGER_SECRETS_FOR": sid,
        }
        try:
            out = subprocess.run(
                [self.command],
                input=json.dumps({"names": names, "session": {"id": sid, "name": label}}),
                capture_output=True,
                text=True,
                timeout=PROVIDER_TIMEOUT,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self.journal(sid, names, "refused", "provider timed out")
            raise SecretsRefused(f"the provider of secrets did not answer within {PROVIDER_TIMEOUT:.0f} seconds") from None
        except OSError as e:
            self.journal(sid, names, "refused", "provider failed")
            raise SecretsRefused(f"the provider of secrets could not be run ({e.strerror})") from None
        try:
            ans = json.loads(out.stdout or "{}")
        except ValueError:
            ans = None
        if not isinstance(ans, dict):
            self.journal(sid, names, "refused", f"provider's answer unreadable (exit {out.returncode})")
            raise SecretsRefused(f"the provider of secrets gave no readable answer (exit {out.returncode})")
        if ans.get("error") or out.returncode != 0:
            said = str(ans.get("error") or f"it ended with status {out.returncode}")[:200]
            self.journal(sid, names, "refused", said)
            raise SecretsRefused("the secrets could not be given: " + said)
        got = ans.get("values")
        values: dict = got if isinstance(got, dict) else {}
        missing = [n for n in names if not isinstance(values.get(n), str) or not values.get(n)]
        if missing:
            self.journal(sid, names, "refused", "missing: " + ", ".join(missing))
            raise SecretsRefused("the provider has no value for " + ", ".join(missing))
        bad = [n for n in names if len(values[n]) > MAX_VALUE or "\x00" in values[n]]
        if bad:
            self.journal(sid, names, "refused", "too long or not text: " + ", ".join(bad))
            raise SecretsRefused("a value is too long or not text: " + ", ".join(bad))
        return {n: values[n] for n in names}

    # ------------------------------------------------------------------ the ticket
    def issue(self, sid: str, env: dict[str, str]) -> str:
        ticket = secrets.token_urlsafe(32)
        with self._lock:
            self._purge()
            self._tickets[ticket] = (sid, env, time.monotonic() + TICKET_LIFE)
        self.digests.update(hashlib.sha256(v.encode("utf-8")).hexdigest() for v in env.values())
        return ticket

    def _purge(self) -> None:
        now = time.monotonic()
        for t, (sid, env, until) in list(self._tickets.items()):
            if until < now:
                del self._tickets[t]
                self.journal(sid, sorted(env), "expired", "the launcher did not come within the ticket's life")

    def redeem(self, ticket: str) -> dict | None:
        """Single use: the session's values, once; None for a ticket unknown, used or expired."""
        with self._lock:
            self._purge()
            got = self._tickets.pop(str(ticket or ""), None)
        if not got:
            return None
        sid, env, _ = got
        self.journal(sid, sorted(env), "given")
        return {"session": sid, "env": env}

    def drop(self, sid: str) -> None:
        """Tickets of a session whose start failed afterwards: their values are forgotten at once."""
        with self._lock:
            for t, (s, _, _) in list(self._tickets.items()):
                if s == sid:
                    del self._tickets[t]
