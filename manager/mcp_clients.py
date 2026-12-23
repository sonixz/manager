"""Clients of manager's MCP from outside, each with a level. Carried from agent-manager-gd's engine/mcp_clients.py at
a268bea (MIT, same owner), cut to what Loop 004 needs: no loans of sessions, no experts, no Second Brain. Places are folders the owner names
for a client; Loop 006 adds repositories ticked for it and provisioning when its profile allows it.

A client (an assistant outside the machine, through a tunnel that starts a command, for one) is made by the owner. It gets its own token, written in
<home>/mcp-clients/<id>.token (0600, folder 0700) for the command that starts the MCP server
(`mcp_agents.py --client <id>`); the engine keeps only its SHA-256. With that token the engine answers only the
/client routes, and only those its level allows; the engine's own token never leaves the machine's files.

Levels:
- read: the sessions (list, state), their screens with secrets masked.
- drive: read, plus starting Claude Code or Codex sessions of its own in the places named for it, writing to those,
  waiting for them, stopping or interrupting them and those they started; their level never above the client's cap.
  Never a shell, a folder of its choosing, nor a session it did not start.
Revoking deletes the token at once: the next call gets 401.

The profile is the defaults and the ceiling of the sessions it starts: the level (at most its cap) and Claude Code's
Remote Control, and (Loop 006) whether it may provision repositories. A call may narrow it, never widen it.

Loop 006 (finding M12): a revoked client can be removed by the owner, its row and its token file with it; a client
that is not revoked must be revoked first.

Loop 007: the cap « full » (no permission prompts) exists for a client only when the engine's setting MANAGER_CLIENT_FULL
says the machine is a sandbox; with it off, a stored « full » acts as « auto » and the owner's view says so. The profile
also holds the file access (open, contained, readonly) and the operating system's sandbox: the defaults and the floor
of every session the client starts.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing

from .secretgate import clean_names

LEVELS = ("read", "drive")
CAPS = ("ask", "edits", "auto")          # « full » only when the engine allows it (Loop 007); never « config »
FULL_CAPS = CAPS + ("full",)
ACCESS = ("open", "contained", "readonly")   # from the least to the most restricted (sessions.ACCESS)
NAME_OK = re.compile(r"^[\w .·'-]{1,40}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS mcp_clients (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    level TEXT NOT NULL DEFAULT 'read',
    cap TEXT NOT NULL DEFAULT 'edits',
    repos TEXT NOT NULL DEFAULT '[]',
    token_sha256 TEXT NOT NULL,
    created REAL NOT NULL,
    revoked REAL NOT NULL DEFAULT 0,
    last_call REAL NOT NULL DEFAULT 0,
    calls INTEGER NOT NULL DEFAULT 0
);
"""

# The launch profile of a client's sessions: the defaults and the ceiling. « level » empty means its cap.
DEFAULT_PROFILE = {"level": "", "remote": False, "provision": False, "access": "contained", "sandbox": False,
                   "secrets": []}   # Loop 008: names of secrets its sessions may ask for
REPO_ID = re.compile(r"^[0-9a-f]{8}$")


def _sha(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def place_name(path: str) -> str:
    return os.path.basename(os.path.normpath(path))


class McpClients:
    allow_full = False   # Loop 007: MANAGER_CLIENT_FULL, set by __main__ (the machine is a sandbox)

    def __init__(self, path: str, home: str):
        self.path = path
        self.folder = os.path.join(home, "mcp-clients")
        with closing(self._db()) as db, db:
            db.executescript(SCHEMA)
            cols = {r[1] for r in db.execute("PRAGMA table_info(mcp_clients)")}
            if "profile" not in cols:   # the source's Loop 51b
                db.execute("ALTER TABLE mcp_clients ADD COLUMN profile TEXT NOT NULL DEFAULT ''")
            if "places" not in cols:    # manager's Loop 004: the folders a client may start sessions in
                db.execute("ALTER TABLE mcp_clients ADD COLUMN places TEXT NOT NULL DEFAULT '[]'")

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def token_path(self, cid: str) -> str:
        return os.path.join(self.folder, cid + ".token")

    def caps(self) -> tuple:
        return FULL_CAPS if self.allow_full else CAPS

    def _out(self, r: sqlite3.Row) -> dict:
        d = dict(r)
        if d.get("cap") == "full" and not self.allow_full:   # Loop 007: the engine no longer allows it
            d["cap"], d["cap_note"] = "auto", "cap full stored, acts as auto: the engine's MANAGER_CLIENT_FULL is off"
        d.pop("token_sha256", None)
        try:   # Loop 006: the connected repositories ticked for it (ids; one the engine does not know is ignored)
            d["repos"] = [x for x in json.loads(d.get("repos") or "[]") if isinstance(x, str) and REPO_ID.match(x)]
        except ValueError:
            d["repos"] = []
        d["places"] = json.loads(d.get("places") or "[]")
        stored = d.pop("profile", "") or ""
        try:
            prof = json.loads(stored) if stored else {}
        except ValueError:
            prof = {}
        d["profile"] = self._profile_out(prof, d.get("cap", "edits"))
        return d

    def _profile_out(self, p: dict, cap: str) -> dict:
        """A profile as used: every key present, its level never above the cap (lowering the cap lowers it too)."""
        caps = self.caps()
        out = {**DEFAULT_PROFILE, **{k: v for k, v in (p or {}).items() if k in DEFAULT_PROFILE}}
        if out["level"] and (out["level"] not in caps or caps.index(out["level"]) > caps.index(cap if cap in caps else "edits")):
            out["level"] = ""
        out["remote"] = bool(out["remote"])
        out["provision"] = bool(out["provision"])
        out["access"] = out["access"] if out["access"] in ACCESS else DEFAULT_PROFILE["access"]
        out["sandbox"] = bool(out["sandbox"])
        try:
            out["secrets"] = clean_names(out["secrets"])
        except ValueError:
            out["secrets"] = []
        return out

    def _profile_check(self, p: dict, cap: str) -> str:
        """The profile the owner sets, checked: the level at most the cap, Remote Control true or false."""
        if not isinstance(p, dict):
            raise ValueError("profile: an object")
        unknown = [k for k in p if k not in DEFAULT_PROFILE]
        if unknown:
            raise ValueError("profile: unknown " + ", ".join(sorted(unknown)) + " (known: " + ", ".join(DEFAULT_PROFILE) + ")")
        out = {**DEFAULT_PROFILE, **p}
        lvl = str(out["level"] or "")
        caps = self.caps()
        if lvl and lvl not in caps:
            raise ValueError("profile level: " + ", ".join(caps) + " (or empty: its cap)")
        if lvl and caps.index(lvl) > caps.index(cap):
            raise ValueError(f"profile level « {lvl} » is above its cap « {cap} »")
        if not isinstance(out["remote"], bool):
            raise ValueError("profile remote: true or false")
        if not isinstance(out["provision"], bool):
            raise ValueError("profile provision: true or false")
        if out["access"] not in ACCESS:
            raise ValueError("profile access: " + ", ".join(ACCESS))
        if not isinstance(out["sandbox"], bool):
            raise ValueError("profile sandbox: true or false")
        out["secrets"] = clean_names(out["secrets"])
        out["level"] = lvl
        return json.dumps(out, ensure_ascii=False)

    @staticmethod
    def _places_check(places: list) -> str:
        """Absolute folders that exist, each with a name (its last part) no other place of this client has."""
        if not isinstance(places, list):
            raise ValueError("places: a list of folders")
        out, names = [], set()
        for p in places:
            p = os.path.normpath(str(p or ""))
            if not os.path.isabs(p) or not os.path.isdir(p):
                raise ValueError(f"place {p!r}: an absolute folder that exists")
            name = place_name(p)
            if not name or name in names:
                raise ValueError(f"place {p!r}: its name « {name} » is already a place of this client")
            names.add(name)
            out.append(p)
        return json.dumps(out, ensure_ascii=False)

    @staticmethod
    def _repos_check(repos: list) -> str:
        if not isinstance(repos, list) or not all(isinstance(x, str) and REPO_ID.match(x) for x in repos):
            raise ValueError("repos: a list of repository ids")
        return json.dumps(list(dict.fromkeys(repos)))

    def all(self, revoked: bool = False) -> list[dict]:
        """The clients that may call (revoked=False), or those revoked and not removed yet (revoked=True)."""
        with closing(self._db()) as db:
            rows = db.execute("SELECT * FROM mcp_clients WHERE " + ("revoked > 0" if revoked else "revoked = 0")
                              + " ORDER BY created").fetchall()
        return [self._out(r) for r in rows]

    def get(self, cid: str) -> dict:
        with closing(self._db()) as db:
            r = db.execute("SELECT * FROM mcp_clients WHERE id = ? AND revoked = 0", (cid,)).fetchone()
        if not r:
            raise KeyError(cid)
        return self._out(r)

    def _check(self, level: str, cap: str) -> tuple[str, str]:
        if level not in LEVELS:
            raise ValueError("level must be read or drive")
        if cap == "full" and not self.allow_full:
            raise ValueError("cap full: the engine allows it only on a machine set as a sandbox (MANAGER_CLIENT_FULL=on)")
        if cap not in self.caps():
            raise ValueError("cap must be " + ", ".join(self.caps()))
        return level, cap

    def add(self, name: str, level: str = "read", cap: str = "edits", places: list | None = None,
            profile: dict | None = None, repos: list | None = None) -> dict:
        name = (name or "").strip()
        if not NAME_OK.match(name):
            raise ValueError("a name of 1 to 40 characters (letters, digits, spaces)")
        level, cap = self._check(level, cap)
        pl = self._places_check(places or [])
        pj = self._profile_check(profile or {}, cap)
        rj = self._repos_check(repos or [])
        cid = secrets.token_hex(5)
        token = secrets.token_urlsafe(32)
        os.makedirs(self.folder, mode=0o700, exist_ok=True)
        os.chmod(self.folder, 0o700)
        fd = os.open(self.token_path(cid), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(token)
        with closing(self._db()) as db, db:
            db.execute("INSERT INTO mcp_clients (id, name, level, cap, token_sha256, created, profile, places, repos) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (cid, name, level, cap, _sha(token), time.time(), pj, pl, rj))
        return self.get(cid)

    def set(self, cid: str, level: str | None = None, cap: str | None = None, places: list | None = None,
            profile: dict | None = None, name: str | None = None, repos: list | None = None) -> dict:
        """Its name, level, cap, places and launch profile (a dict of the keys to change). The profile's level stays at
        most the cap."""
        cur = self.get(cid)
        if not cap and cur.get("cap_note"):   # a stored « full » the engine does not allow now: kept, acting as auto
            level, stored_cap = self._check(level or cur["level"], "auto")[0], "full"
            cap = "auto"
        else:
            level, cap = self._check(level or cur["level"], cap or cur["cap"])
            stored_cap = cap
        pl = self._places_check(cur["places"] if places is None else places)
        pj = self._profile_check({**cur["profile"], **(profile or {})}, cap) if profile is not None else \
            json.dumps(self._profile_out(cur["profile"], cap), ensure_ascii=False)   # a lower cap lowers its level
        rj = self._repos_check(cur["repos"] if repos is None else repos)
        nm = cur["name"] if name is None else (name or "").strip()
        if not NAME_OK.match(nm):
            raise ValueError("a name of 1 to 40 characters (letters, digits, spaces)")
        with closing(self._db()) as db, db:
            db.execute("UPDATE mcp_clients SET name = ?, level = ?, cap = ?, places = ?, profile = ?, repos = ? WHERE id = ?",
                       (nm, level, stored_cap, pl, pj, rj, cid))
        return self.get(cid)

    def revoke(self, cid: str) -> dict:
        self.get(cid)
        with closing(self._db()) as db, db:
            db.execute("UPDATE mcp_clients SET revoked = ? WHERE id = ?", (time.time(), cid))
        try:
            os.remove(self.token_path(cid))
        except OSError:
            pass
        return {"ok": True, "clients": self.all()}

    def remove(self, cid: str) -> dict:
        """Finding M12: a revoked client, removed with its token file. One that is not revoked is refused."""
        with closing(self._db()) as db:
            r = db.execute("SELECT revoked FROM mcp_clients WHERE id = ?", (cid,)).fetchone()
        if not r:
            raise KeyError(cid)
        if not r["revoked"]:
            raise PermissionError("this client is not revoked: revoke it first (POST /mcp-clients/<id>/revoke)")
        with closing(self._db()) as db, db:
            db.execute("DELETE FROM mcp_clients WHERE id = ? AND revoked > 0", (cid,))
        try:
            os.remove(self.token_path(cid))
        except OSError:
            pass
        return {"removed": cid, "clients": self.all(), "revoked": self.all(revoked=True)}

    def digests(self) -> set[str]:
        """The SHA-256 of every client's token, revoked ones too (masked wherever a client reads)."""
        with closing(self._db()) as db:
            return {r[0] for r in db.execute("SELECT token_sha256 FROM mcp_clients")}

    def authenticate(self, header: str) -> dict | None:
        """The client a « Bearer <token> » header belongs to, or None (unknown or revoked)."""
        if not header.startswith("Bearer "):
            return None
        got = _sha(header[7:].strip())
        with closing(self._db()) as db:
            rows = db.execute("SELECT * FROM mcp_clients WHERE revoked = 0").fetchall()
        for r in rows:
            if hmac.compare_digest(r["token_sha256"], got):
                with closing(self._db()) as db, db:
                    db.execute("UPDATE mcp_clients SET last_call = ?, calls = calls + 1 WHERE id = ?", (time.time(), r["id"]))
                return self._out(r)
        return None


# ------------------------------------------------------------------ masking secrets in what a client reads
_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S),
    re.compile(r"\b(sk|rk|pk)-[A-Za-z0-9_\-]{16,}"),                 # model providers' keys (sk-…, sk-ant-…), Stripe
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),          # GitHub
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),                   # Slack
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                              # AWS access key id
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),                         # Google API key
    re.compile(r"\bFlyV1 [A-Za-z0-9_+/=,\-]{20,}"),                   # a cloud host's FlyV1 token
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),   # a JWT
]
_BEARER = re.compile(r"(?i)\b(bearer|token|authorization:)\s+[A-Za-z0-9._~+/=\-]{12,}")
_ASSIGN = re.compile(r"(?i)\b([A-Z0-9_]*(KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIALS?)[A-Z0-9_]*)(\s*[=:]\s*)(['\"]?)([^\s'\"]{6,})")
_WORD = re.compile(r"[^\s'\"=:,;()\[\]{}<>`]{8,}")
MASK = "••••"


def mask(text: str, known: set[str] | None = None) -> str:
    """The text with what looks like a secret replaced by ••••: known values (by their SHA-256, never kept in clear),
    then the well-known shapes (API keys, tokens, private keys, NAME_KEY=value). Best effort, never a guarantee."""
    if not text:
        return text
    if known:
        def hide(m: re.Match) -> str:
            w = m.group(0)
            core = w.rstrip(".!?")   # a value at the end of a sentence
            return MASK + w[len(core):] if _sha(w) in known or _sha(core) in known else w
        text = _WORD.sub(hide, text)
    for p in _PATTERNS:
        text = p.sub(MASK, text)
    text = _BEARER.sub(lambda m: m.group(1) + " " + MASK, text)
    return _ASSIGN.sub(lambda m: m.group(1) + m.group(3) + m.group(4) + MASK, text)
