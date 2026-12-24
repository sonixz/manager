"""A new repository for a client, made end to end in recorded steps (Loop 006). Carried from agent-manager-gd's
engine/provision.py at a268bea (MIT, same owner), cut to this engine: a GitHub repository, its folder in a root the owner
named, its own key added as its deploy key, the clone checked, the repository ticked for that client.

- The owner's policy (in the settings table) says where (roots: folders the owner names; none, and provisioning is
  off), whether a public repository may be made, whether deploy keys may write (not by default), and which GitHub
  accounts (any one gh is signed in to, when the list is empty). A client may provision only when its profile says so
  (off by default) and its level is « drive ».
- plan() changes nothing: every check, every step, what would be made. provision() runs the steps not done yet and
  records each, so a call that stopped midway (gh down, a key refused) is taken up again by calling it again.
- Nothing is overwritten nor deleted: a repository that exists on GitHub, a folder that is not empty, a connection that
  exists, are refusals that say what to do. The visibility of a repository is never changed.
- Only the public key leaves the machine (gh repo deploy-key add <key>.pub). The private key, gh's token and the
  owner's paths outside the roots never appear in an answer. Every command runs without a shell.
- GitHub's SSH host keys come from GitHub's API (gh, over HTTPS): they are added to the engine's known_hosts before
  the first SSH contact, and a host key that differs stops the provisioning: the host key check is never bypassed.
- An empty repository has no branch: the clone is checked as « empty, its first push makes the branch ».

Loop 009 (the hosted lab's M23): a client may also connect a GitHub repository that exists, with the same recorded steps
without « create » (plan_connect, connect). The policy line « connect » says it: off (the default), listed (only the
owner/name in « connect_repos ») or any (any repository the owner's sign-in reaches). The sign-in must be an admin of
the repository (adding a deploy key needs it): read in the plan, before anything is made. A repository the engine has
connected already is refused: ticking it for a client stays the owner's act.

Loop 010: the owner's own route (POST /provisions/plan, POST /provisions, for the lab's console): the same plan, steps
and record, under the policy alone (the owner has no profile). Recorded as OWNER_ID; its last step ticks it for nobody.
made_clone() tells the sessions which folders a provisioning cloned (the tool's trust, finding M32).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import subprocess
import threading
import time
from contextlib import closing

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
ACCOUNT = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
STEPS = ("create", "folder", "connect", "host_key", "deploy_key", "clone", "check", "give")
STEPS_BY_KIND = {"create": STEPS, "connect": STEPS[1:]}
CONNECT_MODES = ("off", "listed", "any")
OWNER_REPO = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")
DEFAULT_POLICY: dict = {"roots": [], "public": False, "write": False, "accounts": [], "connect": "off", "connect_repos": []}
POLICY_KEY = "provision_policy"

SCHEMA = """
CREATE TABLE IF NOT EXISTS provisions (
    id TEXT PRIMARY KEY,
    client_id TEXT NOT NULL,
    owner_repo TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    visibility TEXT NOT NULL,
    write INTEGER NOT NULL,
    local_path TEXT NOT NULL,
    repo_id TEXT NOT NULL DEFAULT '',
    steps TEXT NOT NULL DEFAULT '{}',
    state TEXT NOT NULL DEFAULT 'planned',
    created REAL NOT NULL,
    updated REAL NOT NULL,
    kind TEXT NOT NULL DEFAULT 'create'
);
"""


OWNER_ID = "owner"   # a client's id is ten hexadecimal digits: never this
OWNER = {"id": OWNER_ID, "name": "the owner", "level": "drive", "profile": {"provision": True}, "repos": []}


def repo_of(what: str) -> str:
    """owner/name of a GitHub repository given as owner/name, its SSH address or its web address; ValueError else."""
    s = str(what or "").strip()
    m = (re.match(r"^(?:ssh://)?git@github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", s)
         or re.match(r"^https?://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?$", s))
    full = m.group(1) if m else s.removesuffix(".git")
    if not OWNER_REPO.match(full) or full.split("/")[1] in (".", ".."):
        raise ValueError("a GitHub repository as owner/name, git@github.com:owner/name.git or https://github.com/owner/name")
    return full


def _clean_text(t: str, n: int) -> str:
    return "".join(c for c in str(t or "") if c.isprintable())[:n].strip()


class Provisioner:
    def __init__(self, sessions):
        self.s = sessions
        self._lock = threading.Lock()
        with closing(self._db()) as db, db:
            db.executescript(SCHEMA)
            cols = {r[1] for r in db.execute("PRAGMA table_info(provisions)")}
            if "kind" not in cols:   # a store made before Loop 009: every record there is a creation
                db.execute("ALTER TABLE provisions ADD COLUMN kind TEXT NOT NULL DEFAULT 'create'")

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.s.store.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    # ---------------------------------------------------------------- the owner's policy
    def policy(self) -> dict:
        try:
            p = json.loads(self.s.store.setting(POLICY_KEY, "") or "{}")
        except ValueError:
            p = {}
        return {**DEFAULT_POLICY, **{k: v for k, v in p.items() if k in DEFAULT_POLICY}}

    def set_policy(self, p: dict) -> dict:
        """The owner's only: roots that exist, are folders and are not links, outside the engine's data folder."""
        if not isinstance(p, dict) or any(k not in DEFAULT_POLICY for k in p):
            raise ValueError("policy: roots, public, write, accounts, connect, connect_repos")
        out = {**self.policy(), **p}
        home = os.path.realpath(self.s.home)
        roots = []
        if not isinstance(out["roots"], list):
            raise ValueError("policy roots: a list of folders")
        for r in out["roots"]:
            path = os.path.normpath(str(r or ""))
            if not os.path.isabs(path) or path == "/" or not os.path.isdir(path):
                raise ValueError(f"no such folder: {r}")
            if os.path.realpath(path) != path:
                raise ValueError(f"{r} goes through a link: give the folder it leads to ({os.path.realpath(path)})")
            if path == home or path.startswith(home + os.sep):
                raise ValueError("a root inside the engine's own data folder is refused")
            roots.append(path)
        out["roots"] = list(dict.fromkeys(roots))
        for k in ("public", "write"):
            if not isinstance(out[k], bool):
                raise ValueError(f"policy {k}: true or false")
        if not isinstance(out["accounts"], list) or not all(isinstance(a, str) and ACCOUNT.match(a) for a in out["accounts"]):
            raise ValueError("policy accounts: GitHub account names")
        if out["connect"] not in CONNECT_MODES:
            raise ValueError("policy connect: off, listed or any")
        if not isinstance(out["connect_repos"], list):
            raise ValueError("policy connect_repos: a list of owner/name")
        listed = []
        for r in out["connect_repos"]:
            try:
                listed.append(repo_of(r))
            except ValueError:
                raise ValueError(f"policy connect_repos: {r} is not owner/name") from None
        out["connect_repos"] = list(dict.fromkeys(listed))
        self.s.store.set_setting(POLICY_KEY, json.dumps(out))
        return out

    def capability(self, client: dict) -> dict:
        """What a client is told of provisioning (nothing secret, no gh call)."""
        p = self.policy()
        allowed = bool((client.get("profile") or {}).get("provision")) and client.get("level") == "drive"
        note = ""
        if not allowed:
            note = "the owner allows provisioning in your profile (provision: true, level drive)"
        elif not p["roots"]:
            note = "the owner names a root folder in the provisioning policy"
        return {
            "allowed": allowed and bool(p["roots"]),
            "permission": allowed,
            "roots": [os.path.basename(r) for r in p["roots"]],
            "public_allowed": p["public"],
            "write_keys": p["write"],
            "accounts": p["accounts"],
            "connect": p["connect"] if allowed and p["roots"] else "off",
            "connect_repos": p["connect_repos"] if p["connect"] == "listed" and allowed else [],
            "note": note,
        }

    # ---------------------------------------------------------------- records
    def made_clone(self, path: str) -> bool:
        """Whether a provisioning (create or connect) cloned this folder: its clone step done."""
        real = os.path.realpath(path)
        with closing(self._db()) as db:
            rows = db.execute("SELECT local_path, steps FROM provisions").fetchall()
        return any(os.path.realpath(r["local_path"]) == real
                   and json.loads(r["steps"] or "{}").get("clone", {}).get("state") == "done" for r in rows)

    def record(self, owner_repo: str) -> dict | None:
        with closing(self._db()) as db:
            r = db.execute("SELECT * FROM provisions WHERE lower(owner_repo) = lower(?)", (owner_repo,)).fetchone()
        return self._out(r) if r else None

    def get(self, pid: str, client: dict | None = None) -> dict:
        with closing(self._db()) as db:
            r = db.execute("SELECT * FROM provisions WHERE id = ?", (pid,)).fetchone()
        if not r or (client is not None and r["client_id"] != client["id"]):
            raise KeyError(pid)
        return self._out(r)

    def find(self, client: dict, what: str) -> dict:
        """A client's provisioning by its id, its name or owner/name."""
        with closing(self._db()) as db:
            rows = db.execute("SELECT * FROM provisions WHERE client_id = ?", (client["id"],)).fetchall()
        for r in rows:
            if what in (r["id"], r["name"], r["owner_repo"]):
                return self.view(self._out(r))
        raise KeyError(what)

    def all(self, client: dict | None = None) -> list[dict]:
        with closing(self._db()) as db:
            rows = db.execute("SELECT * FROM provisions ORDER BY created DESC").fetchall()
        return [self.view(self._out(r)) for r in rows if client is None or r["client_id"] == client["id"]]

    @staticmethod
    def _out(r) -> dict:
        d = dict(r)
        d["steps"] = json.loads(d.get("steps") or "{}")
        d["write"] = bool(d["write"])
        return d

    def _save(self, pid: str, **f) -> None:
        if "steps" in f:
            f["steps"] = json.dumps(f["steps"], ensure_ascii=False)
        f["updated"] = time.time()
        sets = ", ".join(f"{k} = ?" for k in f)
        with closing(self._db()) as db, db:
            db.execute(f"UPDATE provisions SET {sets} WHERE id = ?", (*f.values(), pid))

    # ---------------------------------------------------------------- host keys
    def host_key_state(self, published: list[str]) -> tuple[str, str]:
        """known (every github.com key known here is a published one), absent (none known yet: the published ones are
        added), mismatch (a key known here is not published: stop)."""
        path = self.s.repos.known_hosts()
        if not os.path.exists(path):
            return "absent", "no host key known yet: GitHub's published keys are added before the first contact"
        mine = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 3 and "github.com" in parts[0].split(","):
                    mine.append(" ".join(parts[1:3]))
        if not mine:
            return "absent", "no github.com host key known yet: GitHub's published keys are added before the first contact"
        if any(k not in published for k in mine):
            return "mismatch", (
                "a github.com host key known here is not one GitHub publishes: nothing is done; the owner "
                "checks the engine's known_hosts (keys/known_hosts in its data folder)"
            )
        return "known", "github.com's host key is known here and matches what GitHub publishes"

    def _add_host_keys(self, published: list[str]) -> None:
        os.makedirs(os.path.dirname(self.s.repos.known_hosts()), mode=0o700, exist_ok=True)
        with open(self.s.repos.known_hosts(), "a", encoding="utf-8") as f:
            for k in published:
                f.write(f"github.com {k}\n")

    # ---------------------------------------------------------------- what would be done
    def _args(self, a: dict) -> dict:
        pol = self.policy()
        name = str(a.get("name") or "").strip()
        vis = str(a.get("visibility") or "private").lower()
        write = pol["write"] if a.get("write") is None else bool(a["write"])
        root = str(a.get("root") or "")
        by_name = {os.path.basename(r): r for r in pol["roots"]}
        root = by_name.get(root, root) if root else (pol["roots"][0] if pol["roots"] else "")
        return {
            "name": name,
            "visibility": vis,
            "write": write,
            "root": root,
            "description": _clean_text(a.get("description", ""), 300),
            "policy": pol,
        }

    def plan(self, client: dict, a: dict) -> dict:
        """Every check and every step, nothing changed (gh is asked to read only)."""
        x = self._args(a)
        pol, name, root = x["policy"], x["name"], x["root"]
        checks: list[dict] = []

        def check(what, ok, detail="", action=""):
            checks.append({"check": what, "ok": bool(ok), "detail": detail, **({"action": action} if action and not ok else {})})
            return bool(ok)

        cap = self.capability(client)
        check(
            "permission",
            cap["permission"],
            "provisioning is allowed for this client" if cap["permission"] else "this client may not provision repositories",
            "the owner sets provision: true in its profile (level drive)",
        )
        check(
            "root",
            root and root in pol["roots"],
            f"in {os.path.basename(root)}"
            if root in pol["roots"]
            else ("no root is named by the owner" if not pol["roots"] else "this folder is not one of the owner's roots"),
            "the owner names root folders in the provisioning policy"
            if not pol["roots"]
            else "use one of: " + ", ".join(os.path.basename(r) for r in pol["roots"]),
        )
        name_ok = check(
            "name",
            NAME.match(name) and not name.lower().endswith(".git"),
            f"« {name} »"
            if NAME.match(name or "")
            else "a name of letters, digits, dots, dashes or underscores, starting with a letter or a digit, 100 at most",
            "choose another name",
        )
        check(
            "visibility",
            x["visibility"] == "private" or (x["visibility"] == "public" and pol["public"]),
            x["visibility"] if x["visibility"] in ("private", "public") else "private or public",
            "the owner allows public repositories in the provisioning policy" if x["visibility"] == "public" else "",
        )
        check(
            "write",
            not x["write"] or pol["write"],
            "its deploy key may push" if x["write"] else "its deploy key reads only",
            "ask write: false (the owner's policy gives read-only keys)",
        )
        gh = self.s.github.status(fresh=True)
        check(
            "gh",
            gh["installed"] and gh["logged_in"] and gh["can_create"] and gh["can_add_keys"],
            f"gh {gh.get('version', '')} signed in as {gh.get('account', '')}"
            if gh["logged_in"]
            else (
                "gh is not installed" if not gh["installed"] else "gh is not signed in, or its token cannot create repositories"
            ),
            "the owner signs gh in, in a terminal he sees (GET /github gives the command)",
        )
        account = gh.get("account", "")
        check(
            "account",
            account and (not pol["accounts"] or account in pol["accounts"]),
            f"under {account}" if account else "no GitHub account",
            "the owner adds this account to the policy, or signs gh in to another",
        )
        owner_repo = f"{account}/{name}" if account and name_ok else ""
        rec = self.record(owner_repo) if owner_repo else None
        if rec and rec["client_id"] != client["id"]:
            check("record", False, "another client provisions this repository", "choose another name")
            rec = None
        target = os.path.join(root, name) if root and name_ok else ""
        self._check_folder(check, pol, root, name, target, rec)
        if owner_repo and gh["logged_in"]:
            info = self.s.github.repo_info(owner_repo)
            mine = bool(rec and rec["steps"].get("create", {}).get("state") == "done")
            if info["exists"] is None:
                check("github", False, "GitHub could not be asked: " + info["error"], "try again")
            elif info["exists"] and not mine and not (rec and info.get("empty")):
                check(
                    "github",
                    False,
                    f"{owner_repo} exists on GitHub already: it is never taken over",
                    "choose another name, or connect it (connect_repo) where the owner's policy allows it",
                )
            elif (
                info["exists"] and info.get("visibility") and info["visibility"] != (rec or {}).get("visibility", x["visibility"])
            ):
                check(
                    "github", False, f"{owner_repo} is {info['visibility']}: a visibility is never changed", "the owner decides"
                )
            else:
                check("github", True, f"{owner_repo} " + ("made by this provisioning" if info["exists"] else "is free"))
        self._check_tail(check, owner_repo, rec, gh)
        steps = {k: (rec["steps"].get(k) if rec else None) or {"state": "to do"} for k in STEPS}
        return {
            "ready": all(c["ok"] for c in checks),
            "owner_repo": owner_repo,
            "url": f"git@github.com:{owner_repo}.git" if owner_repo else "",
            "folder": (os.path.basename(root) + "/" + name) if target else "",
            "visibility": x["visibility"],
            "write": x["write"],
            "checks": checks,
            "steps": steps,
            "provision": rec["id"] if rec else "",
            "resumes": bool(rec),
        }

    def _check_folder(self, check, pol, root, name, target, rec) -> None:
        if target and root in pol["roots"]:
            if not os.path.isdir(root) or os.path.realpath(root) != root:
                check(
                    "folder",
                    False,
                    f"the root {os.path.basename(root)} is gone or now goes through a link",
                    "the owner checks its roots",
                )
            elif os.path.islink(target):
                check("folder", False, f"{name} is a link", "choose another name")
            elif os.path.exists(target) and not os.path.isdir(target):
                check("folder", False, f"{name} is a file", "choose another name")
            elif os.path.isdir(target) and os.listdir(target) and not (rec and rec["local_path"] == target):
                check(
                    "folder",
                    False,
                    f"{name} exists in the root and is not empty: it is never written over",
                    "choose another name",
                )
            elif not os.path.isdir(target) and any(e.lower() == name.lower() for e in os.listdir(root)):
                check("folder", False, "another folder of the root has this name in other letters", "choose another name")
            else:
                check(
                    "folder",
                    True,
                    os.path.basename(root) + "/" + name + (" (made, empty)" if os.path.isdir(target) else " (to make)"),
                )

    def _check_tail(self, check, owner_repo, rec, gh) -> None:
        """The connection in the engine and GitHub's host key: the same for a creation and a connection."""
        url = f"git@github.com:{owner_repo}.git" if owner_repo else ""
        if url:
            have = self.s.repos.find(url)
            if have and not (rec and rec["repo_id"] == have["id"]):
                check(
                    "connection", False, f"{owner_repo} is connected in the engine already", "the owner ticks it for this client"
                )
            else:
                check("connection", True, "its own key is made" if not have else "its connection is taken up again")
        if gh["logged_in"]:
            try:
                hk, detail = self.host_key_state(self.s.github.ssh_host_keys())
            except ValueError as e:
                hk, detail = "unknown", str(e)
            check(
                "host_key",
                hk in ("known", "absent"),
                detail,
                "the owner checks the host key" if hk == "mismatch" else "try again",
            )

    # ---------------------------------------------------------------- an existing repository (Loop 009)
    def plan_connect(self, client: dict, a: dict) -> dict:
        """Every check and every step of connecting an existing repository, nothing changed (gh reads only)."""
        pl = self._plan_connect(client, a)
        return {k: v for k, v in pl.items() if not k.startswith("_")}

    def _plan_connect(self, client: dict, a: dict) -> dict:
        pol = self.policy()
        checks: list[dict] = []

        def check(what, ok, detail="", action=""):
            checks.append({"check": what, "ok": bool(ok), "detail": detail, **({"action": action} if action and not ok else {})})
            return bool(ok)

        cap = self.capability(client)
        check(
            "permission",
            cap["permission"],
            "this client may bring repositories in" if cap["permission"] else "this client may not provision repositories",
            "the owner sets provision: true in its profile (level drive)",
        )
        try:
            owner_repo = repo_of(a.get("repo", ""))
            check("repo", True, owner_repo)
        except ValueError as e:
            owner_repo = ""
            check("repo", False, str(e), "give the repository as owner/name")
        mode = pol["connect"]
        if mode == "off":
            check("connect", False, "connecting a repository is off in the owner's provisioning policy (connect: off)",
                  "the owner sets connect to listed or any in the provisioning policy")
        elif mode == "listed" and owner_repo and owner_repo.lower() not in [r.lower() for r in pol["connect_repos"]]:
            check("connect", False, f"{owner_repo} is not among the repositories the owner listed (connect_repos)",
                  "the owner adds it to connect_repos in the provisioning policy")
        else:
            check("connect", True, "the owner's policy lets this client connect "
                  + ("the repositories he listed" if mode == "listed" else "any repository his sign-in reaches"))
        if not all(c["ok"] for c in checks):
            # the right, the address or the policy refuses: stop here. GitHub is not asked and nothing is said of the
            # repository, so that a caller cannot learn, name by name, what the owner's sign-in sees (the lab's M26)
            return {"ready": False, "owner_repo": owner_repo, "url": "", "folder": "", "visibility": "", "write": False,
                    "checks": checks, "steps": {k: {"state": "to do"} for k in STEPS_BY_KIND["connect"]},
                    "provision": "", "resumes": False, "_root": "", "_name": ""}
        write = pol["write"] if a.get("write") is None else bool(a["write"])
        root = str(a.get("root") or "")
        by_name = {os.path.basename(r): r for r in pol["roots"]}
        root = by_name.get(root, root) if root else (pol["roots"][0] if pol["roots"] else "")
        check(
            "root",
            root and root in pol["roots"],
            f"in {os.path.basename(root)}"
            if root in pol["roots"]
            else ("no root is named by the owner" if not pol["roots"] else "this folder is not one of the owner's roots"),
            "the owner names root folders in the provisioning policy"
            if not pol["roots"]
            else "use one of: " + ", ".join(os.path.basename(r) for r in pol["roots"]),
        )
        rec = self.record(owner_repo) if owner_repo else None
        if rec and rec["client_id"] != client["id"]:
            check("record", False, "another client brought this repository in", "the owner ticks it for this client")
            rec = None
        elif rec and rec.get("kind") != "connect":
            check("record", False, "this client made it with create_repo", "call create_repo again, or repo_status")
            rec = None
        name = str(a.get("name") or (owner_repo.split("/")[1] if owner_repo else "")).strip()
        if rec:   # taken up again: its folder is the one recorded
            name, root = rec["name"], os.path.dirname(rec["local_path"])
        name_ok = check(
            "name",
            NAME.match(name) and not name.lower().endswith(".git"),
            f"its folder « {name} »" if NAME.match(name or "") else "a folder name of letters, digits, dots, dashes or underscores",
            "give another folder name (name)",
        )
        check(
            "write",
            not write or pol["write"],
            "its deploy key may push" if write else "its deploy key reads only",
            "ask write: false (the owner's policy gives read-only keys: write)",
        )
        gh = self.s.github.status(fresh=True)
        check(
            "gh",
            gh["installed"] and gh["logged_in"] and gh["can_add_keys"],
            f"gh {gh.get('version', '')} signed in as {gh.get('account', '')}"
            if gh["logged_in"]
            else ("gh is not installed" if not gh["installed"] else "gh is not signed in, or its token cannot add keys"),
            "the owner signs gh in, in a terminal he sees (GET /github gives the command)",
        )
        account = gh.get("account", "")
        check(
            "account",
            account and (not pol["accounts"] or account in pol["accounts"]),
            f"signed in as {account}" if account else "no GitHub account",
            "the owner adds this account to the policy (accounts), or signs gh in to another",
        )
        target = os.path.join(root, name) if root and name_ok else ""
        self._check_folder(check, pol, root, name, target, rec)
        visibility = (rec or {}).get("visibility", "")
        if owner_repo and gh["logged_in"]:
            info = self.s.github.repo_info(owner_repo)
            if info["exists"] is None:
                check("github", False, "GitHub could not be asked: " + info["error"], "try again")
            elif not info["exists"]:
                check("github", False, f"{owner_repo} does not exist on GitHub, or the owner's sign-in cannot see it",
                      "check the name, or make it (create_repo)")
            elif info.get("permission") and info["permission"] != "admin":
                check("github", False, f"the owner's sign-in is not an admin of {owner_repo} ({info['permission']}): "
                      "a deploy key cannot be added", "the owner connects it himself, or gives admin to the account")
            else:
                visibility = info.get("visibility") or visibility
                check("github", True, f"{owner_repo} exists ({visibility or 'visibility unknown'}); it is never changed")
        self._check_tail(check, owner_repo, rec, gh)
        steps = {k: (rec["steps"].get(k) if rec else None) or {"state": "to do"} for k in STEPS_BY_KIND["connect"]}
        return {
            "ready": all(c["ok"] for c in checks),
            "owner_repo": owner_repo,
            "url": f"git@github.com:{owner_repo}.git" if owner_repo else "",
            "folder": (os.path.basename(root) + "/" + name) if target else "",
            "visibility": visibility,
            "write": write,
            "checks": checks,
            "steps": steps,
            "provision": rec["id"] if rec else "",
            "resumes": bool(rec),
            "_root": root,
            "_name": name,
        }

    def connect(self, client: dict, a: dict) -> dict:
        with self._lock:
            pl = self._plan_connect(client, a)
            root, name = pl.pop("_root"), pl.pop("_name")
            if not pl["ready"]:
                return {**pl, "state": "refused", "error": "not connected: "
                        + "; ".join(f"{c['check']}: {c['detail']}" for c in pl["checks"] if not c["ok"])}
            rec = self.record(pl["owner_repo"])
            if not rec:
                rec = self._insert(client, pl["owner_repo"], name, pl["visibility"], pl["write"],
                                   os.path.join(root, name), "connect")
            return self._run_steps(rec, {"description": ""}, client)

    # ---------------------------------------------------------------- doing it
    def provision(self, client: dict, a: dict) -> dict:
        with self._lock:
            return self._provision(client, a)

    def _provision(self, client: dict, a: dict) -> dict:
        pl = self.plan(client, a)
        if not pl["ready"]:
            return {
                **pl,
                "state": "refused",
                "error": "not provisioned: " + "; ".join(f"{c['check']}: {c['detail']}" for c in pl["checks"] if not c["ok"]),
            }
        x = self._args(a)
        rec = self.record(pl["owner_repo"])
        if not rec:
            rec = self._insert(client, pl["owner_repo"], x["name"], x["visibility"], x["write"],
                               os.path.join(x["root"], x["name"]), "create")
        return self._run_steps(rec, x, client)

    def _insert(self, client: dict, owner_repo: str, name: str, visibility: str, write: bool, path: str, kind: str) -> dict:
        pid = secrets.token_hex(4)
        now = time.time()
        with closing(self._db()) as db, db:
            db.execute(
                "INSERT INTO provisions (id, client_id, owner_repo, name, visibility, write, local_path, created, "
                "updated, kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (pid, client["id"], owner_repo, name, visibility, int(write), path, now, now, kind),
            )
        return self.get(pid)

    def _run_steps(self, rec: dict, x: dict, client: dict) -> dict:
        """The steps of its kind not done yet, each recorded; a failed one is said and the next call starts from it."""
        order = STEPS_BY_KIND.get(rec.get("kind") or "create", STEPS)
        again = "connect_repo" if rec.get("kind") == "connect" else "create_repo"
        steps = {k: rec["steps"].get(k) or {"state": "to do"} for k in order}
        self._save(rec["id"], state="running", steps=steps)
        for step in order:
            if steps[step].get("state") == "done":
                continue
            try:
                steps[step] = {"state": "done", "at": time.time(), **(getattr(self, "_step_" + step)(rec, x, client) or {})}
            except Exception as e:  # noqa: BLE001 (the step is said, the next call starts again from it)
                steps[step] = {
                    "state": "failed",
                    "at": time.time(),
                    "detail": str(e)[:300],
                    "action": f"call {again} again with the same arguments once this is fixed",
                }
                self._save(rec["id"], state="partial", steps=steps)
                return {**self.view(self.get(rec["id"])), "error": f"stopped at « {step} »: {str(e)[:300]}"}
            self._save(rec["id"], steps=steps)
            rec = self.get(rec["id"])
        self._save(rec["id"], state="done")
        return self.view(self.get(rec["id"]))

    def view(self, rec: dict) -> dict:
        """A provisioning as a client may read it: its folder by its root's name, never a full path."""
        out = {k: rec[k] for k in ("id", "owner_repo", "name", "visibility", "write", "repo_id", "state", "steps")}
        out["kind"] = rec.get("kind") or "create"
        out["client"] = rec["client_id"]   # who brought it in (its id); « steps » say what was done and when
        out["provision"] = out.pop("id")
        lp = rec["local_path"]
        out["folder"] = os.path.basename(os.path.dirname(lp)) + "/" + os.path.basename(lp)
        if rec["repo_id"]:
            try:
                r = self.s.repos.get(rec["repo_id"])
                out["repo"] = {"id": r["id"], "status": r["status"], "url": r["url"], "fingerprint": r["fingerprint"]}
            except KeyError:
                out["repo"] = None
        return out

    def _step_create(self, rec, x, client):
        info = self.s.github.repo_info(rec["owner_repo"])
        if info["exists"]:  # made before an interruption (the plan let only this record's own, empty one through)
            return {"detail": f"{rec['owner_repo']} found on GitHub ({info['visibility']}): taken up again"}
        made = self.s.github.create_repo(rec["name"], rec["visibility"], x["description"])
        if made["owner_repo"].lower() != rec["owner_repo"].lower():
            raise ValueError(f"gh made {made['owner_repo']}, not {rec['owner_repo']}: the owner checks it")
        return {"detail": f"{made['owner_repo']} made, {rec['visibility']}"}

    def _step_folder(self, rec, x, client):
        path = rec["local_path"]
        root = os.path.dirname(path)
        if root not in self.policy()["roots"] or os.path.realpath(root) != root:
            raise ValueError("its root is no longer one of the owner's roots")
        if os.path.islink(path):
            raise ValueError("its folder became a link")
        if not os.path.isdir(path):
            os.mkdir(path, 0o755)
        elif os.listdir(path) and not os.path.exists(os.path.join(path, ".git")):
            raise ValueError("its folder is no longer empty")
        return {"detail": os.path.basename(root) + "/" + rec["name"]}

    def _step_connect(self, rec, x, client):
        if rec["repo_id"]:
            try:
                self.s.repos.get(rec["repo_id"])
                return {"detail": "its connection is there: its key is kept"}
            except KeyError:
                pass
        r = self.s.repos.add(f"git@github.com:{rec['owner_repo']}.git", rec["local_path"], rec["name"])
        self._save(rec["id"], repo_id=r["id"])
        return {"detail": f"connected with its own {r['key_type']} key ({r['fingerprint']})"}

    def _step_host_key(self, rec, x, client):
        published = self.s.github.ssh_host_keys()
        if not published:
            raise ValueError("GitHub published no host key")
        state, detail = self.host_key_state(published)
        if state == "mismatch":
            raise ValueError(detail)
        if state == "absent":
            self._add_host_keys(published)
            return {"detail": f"{len(published)} host keys GitHub publishes added to the engine's known_hosts"}
        return {"detail": detail}

    def _step_deploy_key(self, rec, x, client):
        rid = self.get(rec["id"])["repo_id"]
        pub = self.s.repos.key_path(rid) + ".pub"
        got = self.s.github.add_deploy_key(rec["owner_repo"], pub, f"manager · {rec['name']}", rec["write"])
        if not got.get("found"):
            raise ValueError("GitHub does not list the key: " + (got.get("error") or "not found"))
        if bool(got.get("write")) != rec["write"]:
            raise ValueError(
                f"the key on GitHub {'may' if got.get('write') else 'may not'} push, and "
                f"{'write' if rec['write'] else 'read only'} was asked: the owner checks it"
            )
        return {"detail": "its public key added as its deploy key" + (", write access" if rec["write"] else ", read only")}

    def _step_clone(self, rec, x, client):
        rid = self.get(rec["id"])["repo_id"]
        path = rec["local_path"]
        if not os.path.exists(os.path.join(path, ".git")):
            out = subprocess.run(
                ["git", "clone", "--", self.s.repos.get(rid)["url"], path],
                capture_output=True,
                text=True,
                timeout=600,
                stdin=subprocess.DEVNULL,
                env={**os.environ, **self.s.repos.env(rid, strict=True)},
            )
            if out.returncode != 0:
                raise ValueError("clone failed: " + out.stderr.strip()[-300:])
        return self.sync_state(path)

    @staticmethod
    def sync_state(path: str) -> dict:
        """The clone as it is: a branch with commits, or empty (its first push makes the branch)."""

        def git(*a):
            o = subprocess.run(["git", "-C", path, *a], capture_output=True, text=True, timeout=30)
            return o.returncode, o.stdout.strip()

        rc, head = git("symbolic-ref", "--quiet", "--short", "HEAD")
        has = git("rev-parse", "--verify", "--quiet", "HEAD")[0] == 0
        return {
            "empty": not has,
            "branch": head if rc == 0 and has else "",
            "detail": (f"empty: no branch yet, its first push makes « {head} »" if not has else f"on {head}"),
        }

    def _step_check(self, rec, x, client):
        rid = self.get(rec["id"])["repo_id"]
        r = self.s.repos.check(rid, strict=True)
        if r["status"] != "connected":
            raise ValueError(r.get("message") or "the key does not reach the repository yet")
        return {"detail": "git reaches it with its own key"}

    def _step_give(self, rec, x, client):
        rid = self.get(rec["id"])["repo_id"]
        if client["id"] == OWNER_ID:   # Loop 010: the owner's own: ticking it for a caller stays a separate act
            return {"detail": f"kept for the owner, ticked for no caller (repo {rec['name']}, id {rid})"}
        cur = self.s.mcp_clients.get(client["id"])
        if rid not in cur["repos"]:  # the repository it made, and only it
            self.s.mcp_clients.set(client["id"], repos=cur["repos"] + [rid])
        return {"detail": f"ticked for {cur['name']}: start_session may use it (repo {rec['name']})"}
