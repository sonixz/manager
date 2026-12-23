"""Connected repositories (Loop 006): one key per repository. Carried from agent-manager-gd's engine/repos.py at
a268bea (MIT, same owner), cut to what this engine needs: no Windows paths, no reading aside in a pool, no copies to
remove.

The owner gives a repository's SSH address; the engine makes a key for that repository only (private key in
<home>/keys/<id>/, 0600, folder 0700, never in an answer, a log or a repository), shows the public key to add on the
host, checks it (`git ls-remote` with that key only) and gives it to the sessions working in that repository's folder
(GIT_SSH_COMMAND names the key's path, never its content).

What the key opens depends on the host, and the answer says which:
- GitHub: a deploy key opens one repository; « write » lets a session push.
- Azure DevOps has no key per repository: the key goes on the user's profile and opens everything that account
  reaches; it takes RSA keys only, so the key made for it is RSA 3072.
- Any other SSH git host: an ed25519 key; what it opens is that host's business.
"""

from __future__ import annotations

import os
import re
import secrets
import shlex
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from urllib.parse import unquote

SSH_URL = re.compile(r"^(?:ssh://)?(?:[\w.-]+@)?([\w.-]+)[:/]([\w.%-]+(?:/[\w.%-]+)*)/?$")
AZURE_HOSTS = ("ssh.dev.azure.com", "vs-ssh.visualstudio.com")
GITHUB_EXAMPLE = "git@github.com:owner/repo.git"
AZURE_EXAMPLE = "git@ssh.dev.azure.com:v3/organization/project/repository"
SCHEMA = """
CREATE TABLE IF NOT EXISTS repos (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    local_path TEXT NOT NULL DEFAULT '',
    fingerprint TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'waiting',
    message TEXT NOT NULL DEFAULT '',
    created REAL NOT NULL,
    checked_at REAL NOT NULL DEFAULT 0,
    last_used REAL NOT NULL DEFAULT 0,
    key_made REAL NOT NULL DEFAULT 0,
    key_type TEXT NOT NULL DEFAULT 'ed25519'
);
"""


def host_kind(host: str) -> str:
    """github, azure or other: what decides the key's type, what it opens and the words shown."""
    h = host.lower()
    if h == "github.com":
        return "github"
    return "azure" if h in AZURE_HOSTS else "other"


def ssh_form(url: str) -> str:
    """The SSH address of a repository given by its web address, for the two hosts whose shape is known; "" otherwise."""
    m = re.match(r"^https?://(?:[^@/]+@)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url)
    if m:
        return f"git@github.com:{m.group(1)}/{m.group(2)}.git"
    m = re.match(r"^https?://(?:[^@/]+@)?dev\.azure\.com/([\w.%-]+)/([\w.%-]+)/_git/([\w.%-]+)/?$", url)
    if m:
        return f"git@ssh.dev.azure.com:v3/{m.group(1)}/{m.group(2)}/{m.group(3)}"
    return ""


def parse_url(url: str) -> tuple[str, str]:
    """(host, path) of an SSH git address."""
    url = url.strip()
    if url.startswith(("http://", "https://")):
        known = ssh_form(url)
        raise ValueError(
            f"use the SSH address, not https: {known or GITHUB_EXAMPLE}"
            + ("" if known else f" (Azure DevOps: {AZURE_EXAMPLE})")
            + ". The key works over SSH"
        )
    m = SSH_URL.match(url)
    if not m or url.startswith("-") or ("/" not in m.group(2) and m.group(1) in ("github.com", "gitlab.com", "bitbucket.org")):
        raise ValueError(f"an SSH address like {GITHUB_EXAMPLE}, or for Azure DevOps {AZURE_EXAMPLE}")
    host, path = m.group(1), m.group(2).removesuffix(".git")
    if host_kind(host) == "azure" and not re.match(r"^v3/[^/]+/[^/]+/[^/]+$", path):
        raise ValueError(f"an Azure DevOps SSH address like {AZURE_EXAMPLE}")
    return host, path


def same_remote(a: str, b: str) -> bool:
    def clean(u: str) -> str:
        return u.strip().lower().removesuffix("/").removesuffix(".git").replace("ssh://", "").replace("git@", "")

    return clean(a).replace(":", "/") == clean(b).replace(":", "/")


def _git(path: str, *args: str, timeout: int = 30) -> tuple[int, str]:
    out = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, timeout=timeout)
    return out.returncode, out.stdout.strip()


class Repos:
    def __init__(self, db_path: str, home: str):
        self.db_path = db_path
        self.home = home
        self.keys = os.path.join(home, "keys")
        with closing(self._db()) as db, db:
            db.executescript(SCHEMA)

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.db_path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    # ---------------------------------------------------------------- keys
    @staticmethod
    def key_type_for(host: str) -> str:
        return "rsa" if host_kind(host) == "azure" else "ed25519"

    def key_path(self, rid: str) -> str:
        folder = os.path.join(self.keys, rid)
        rsa = os.path.join(folder, "id_rsa")
        return rsa if os.path.exists(rsa) else os.path.join(folder, "id_ed25519")

    def known_hosts(self) -> str:
        return os.path.join(self.keys, "known_hosts")

    def _make_key(self, rid: str, name: str, kind: str = "ed25519") -> str:
        """A new key pair for this repository only (ssh-keygen on the PATH); its fingerprint."""
        if not re.match(r"^[0-9a-f]{8}$", rid):
            raise ValueError("a repository id")
        os.makedirs(self.keys, mode=0o700, exist_ok=True)
        os.chmod(self.keys, 0o700)
        folder = os.path.join(self.keys, rid)
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder, mode=0o700)
        path = os.path.join(folder, "id_rsa" if kind == "rsa" else "id_ed25519")
        how = ["-t", "rsa", "-b", "3072"] if kind == "rsa" else ["-t", "ed25519"]
        label = re.sub(r"[^\w.-]", "-", name)[:40]
        out = subprocess.run(
            ["ssh-keygen", "-q", *how, "-N", "", "-C", f"manager:{label}", "-f", path],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        if out.returncode != 0 or not os.path.exists(path + ".pub"):
            shutil.rmtree(folder, ignore_errors=True)
            raise RuntimeError("ssh-keygen could not make the key")
        os.chmod(path, 0o600)
        fp = subprocess.run(["ssh-keygen", "-lf", path + ".pub"], capture_output=True, text=True, timeout=10)
        return fp.stdout.split()[1] if len(fp.stdout.split()) > 1 else ""

    def public_key(self, rid: str) -> str:
        with open(self.key_path(rid) + ".pub", encoding="utf-8") as f:
            return f.read().strip()

    def ssh_command(self, rid: str, strict: bool = False) -> str:
        """For GIT_SSH_COMMAND: this repository's key only, the engine's own known_hosts. A host key is accepted on
        first use, unless strict (provisioning adds GitHub's published keys first, then asks for a match)."""
        return " ".join(
            shlex.quote(x)
            for x in [
                "ssh",
                "-i",
                self.key_path(rid),
                "-o",
                "IdentitiesOnly=yes",
                "-o",
                "StrictHostKeyChecking=" + ("yes" if strict else "accept-new"),
                "-o",
                f"UserKnownHostsFile={self.known_hosts()}",
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=15",
            ]
        )

    def env(self, rid: str, strict: bool = False) -> dict:
        return {"GIT_SSH_COMMAND": self.ssh_command(rid, strict), "GIT_TERMINAL_PROMPT": "0"}

    # ---------------------------------------------------------------- the folder
    @staticmethod
    def check_folder(path: str) -> str:
        """An existing git repository (its top folder), or an empty folder to clone into; anything else is refused."""
        if not os.path.isabs(path) or not os.path.isdir(path):
            raise ValueError(f"no such folder: {path}")
        if os.path.exists(os.path.join(path, ".git")):
            return "git"
        if not os.listdir(path):
            return "empty"
        rc, top = _git(path, "rev-parse", "--show-toplevel")
        hint = f" (its top folder is {top})" if rc == 0 and top else ""
        raise ValueError(f"{path} is not the top folder of a git repository{hint}: choose that folder, or an empty one")

    def folder_state(self, r: dict) -> dict:
        """What the folder holds: a repository? its origin (the same address, none, another one), its branch, how far
        from what it follows (from the disk: nothing is fetched), how many files changed."""
        path = r.get("local_path") or ""
        st: dict = {
            "path": path,
            "exists": bool(path) and os.path.isdir(path),
            "git": bool(path) and os.path.exists(os.path.join(path, ".git")),
        }
        if not st["git"]:
            return st
        rc, origin = _git(path, "remote", "get-url", "origin")
        st["origin"] = origin if rc == 0 else ""
        st["origin_state"] = (
            "same" if st["origin"] and same_remote(st["origin"], r["url"]) else ("missing" if not st["origin"] else "other")
        )
        st.update(branch="", upstream="", ahead=0, behind=0, changed=0)
        rc, out = _git(path, "status", "--porcelain=v2", "--branch")
        for line in out.splitlines() if rc == 0 else []:
            if line.startswith("# branch.head "):
                head = line[14:].strip()
                st["branch"] = "" if head == "(detached)" else head
            elif line.startswith("# branch.upstream "):
                st["upstream"] = line[18:].strip()
            elif line.startswith("# branch.ab "):
                ab = line[12:].split()
                if len(ab) == 2:
                    st["ahead"], st["behind"] = abs(int(ab[0])), abs(int(ab[1]))
            elif line and not line.startswith("#"):
                st["changed"] += 1
        return st

    def owner_of(self, folder: str) -> str:
        """The connected repository a folder belongs to (its folder, a subfolder, or one of its worktrees), or ""."""
        f = os.path.realpath(folder)
        rc, common = _git(f, "rev-parse", "--path-format=absolute", "--git-common-dir") if os.path.isdir(f) else (1, "")
        top = os.path.dirname(os.path.realpath(common)) if rc == 0 and common else ""
        for r in self._rows():
            lp = os.path.realpath(r["local_path"]) if r["local_path"] else ""
            if lp and (f == lp or f.startswith(lp + os.sep) or top == lp):
                return r["id"]
        return ""

    # ---------------------------------------------------------------- records
    def _rows(self) -> list[dict]:
        with closing(self._db()) as db:
            return [dict(r) for r in db.execute("SELECT * FROM repos ORDER BY name")]

    def row(self, rid: str) -> dict | None:
        """Its record as stored: no file read, no git command."""
        with closing(self._db()) as db:
            r = db.execute("SELECT * FROM repos WHERE id = ?", (rid,)).fetchone()
        return dict(r) if r else None

    def find(self, url: str) -> dict | None:
        return next((r for r in self._rows() if same_remote(r["url"], url)), None)

    def add(self, url: str, local_path: str = "", name: str = "") -> dict:
        host, path = parse_url(url)
        if self.find(url):
            raise ValueError("this repository is connected already")
        local = os.path.normpath(os.path.expanduser(local_path.strip())) if local_path.strip() else ""
        if local:
            self.check_folder(local)
        rid = secrets.token_hex(4)
        name = (name or unquote(path.rsplit("/", 1)[-1])).strip()[:60]
        if not name:
            raise ValueError("a name for the repository")
        kind = self.key_type_for(host)
        fp = self._make_key(rid, name, kind)
        try:
            with closing(self._db()) as db, db:
                now = time.time()
                db.execute(
                    "INSERT INTO repos (id, name, url, local_path, fingerprint, created, key_made, key_type) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (rid, name, url.strip(), local, fp, now, now, kind),
                )
        except sqlite3.IntegrityError:
            shutil.rmtree(os.path.join(self.keys, rid), ignore_errors=True)
            raise ValueError("this repository is connected already") from None
        return self.get(rid)

    def get(self, rid: str) -> dict:
        with closing(self._db()) as db:
            r = db.execute("SELECT * FROM repos WHERE id = ?", (rid,)).fetchone()
        if not r:
            raise KeyError(rid)
        return self.describe(dict(r))

    def all(self) -> list[dict]:
        """Every repository; no git command is run (the folder is read by get)."""
        return [self.describe(r, folder=False) for r in self._rows()]

    def describe(self, r: dict, folder: bool = True) -> dict:
        try:
            host, path = parse_url(r["url"])
        except ValueError:
            host, path = "", ""
        kind = host_kind(host)
        r["host"] = host
        r["host_kind"] = kind
        r["owner_repo"] = path if kind == "github" else ""
        r["key_scope"] = {"github": "repository", "azure": "account"}.get(kind, "unknown")
        r["key_page"] = f"https://github.com/{path}/settings/keys/new" if kind == "github" else ""
        r["public_key"] = self.public_key(r["id"]) if os.path.exists(self.key_path(r["id"]) + ".pub") else ""
        r["cloned"] = bool(r["local_path"]) and os.path.exists(os.path.join(r["local_path"], ".git"))
        if folder:
            r["folder"] = self.folder_state(r)
        return r

    def _set(self, rid: str, **f) -> None:
        sets = ", ".join(f"{k} = ?" for k in f)
        with closing(self._db()) as db, db:
            db.execute(f"UPDATE repos SET {sets} WHERE id = ?", (*f.values(), rid))

    # ---------------------------------------------------------------- checking the key
    @staticmethod
    def _hint(kind: str, err: str) -> str:
        low = err.lower()
        if kind == "azure":
            if "expired" in low:
                return "this key has expired on Azure DevOps: rotate it, then add the new one to the profile"
            if "permission denied" in low or "publickey" in low:
                return (
                    "the key is not on the Azure DevOps profile yet (User settings › SSH public keys): add it, then check again"
                )
            return err[-300:]
        if "permission denied" in low or "publickey" in low or "not found" in low:
            return "the key is not on the repository yet: add it as a deploy key, then check again"
        return err[-300:]

    def check(self, rid: str, strict: bool = False) -> dict:
        """Can this key reach the repository? (read access; write access shows at the first push)."""
        r = self.get(rid)
        try:
            out = subprocess.run(
                ["git", "ls-remote", "--heads", "--", r["url"]],
                capture_output=True,
                text=True,
                timeout=45,
                stdin=subprocess.DEVNULL,
                env={**os.environ, **self.env(rid, strict)},
            )
            ok, err = out.returncode == 0, out.stderr.strip()
        except subprocess.TimeoutExpired:
            ok, err = False, "the host did not answer in time"
        if ok:
            self._set(rid, status="connected", message="", checked_at=time.time())
        else:
            self._set(rid, status="failed", message=self._hint(r["host_kind"], err), checked_at=time.time())
        return self.get(rid)

    def rotate(self, rid: str) -> dict:
        r = self.get(rid)
        old = r["fingerprint"]
        fp = self._make_key(rid, r["name"], self.key_type_for(r["host"]))
        where = "on the Azure DevOps profile" if r["host_kind"] == "azure" else "on the repository"
        self._set(
            rid,
            fingerprint=fp,
            status="waiting",
            key_made=time.time(),
            message=f"new key: add it {where} and delete the old one ({old})",
        )
        return self.get(rid)

    def disconnect(self, rid: str) -> dict:
        r = self.get(rid)
        shutil.rmtree(os.path.join(self.keys, rid), ignore_errors=True)
        with closing(self._db()) as db, db:
            db.execute("DELETE FROM repos WHERE id = ?", (rid,))
        where = "from the Azure DevOps profile" if r["host_kind"] == "azure" else "on the repository"
        return {"disconnected": rid, "reminder": f"delete the key {r['fingerprint']} {where} too; its folder is kept"}

    def clone(self, rid: str, path: str = "") -> dict:
        """The repository's folder, cloned with its key when it is not there yet: the folder given, its own, or
        <home>/repos/<name>. A folder that is not empty and not this repository is never written over."""
        r = self.get(rid)
        target = (
            os.path.normpath(os.path.expanduser(path.strip()))
            if path.strip()
            else (r["local_path"] or os.path.join(self.home, "repos", r["name"]))
        )
        if not os.path.isabs(target):
            raise ValueError("an absolute folder")
        if not os.path.exists(os.path.join(target, ".git")):
            if os.path.exists(target) and (not os.path.isdir(target) or os.listdir(target)):
                raise ValueError(f"{target} exists and is not empty: it is never written over")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            out = subprocess.run(
                ["git", "clone", "--", r["url"], target],
                capture_output=True,
                text=True,
                timeout=600,
                stdin=subprocess.DEVNULL,
                env={**os.environ, **self.env(rid)},
            )
            if out.returncode != 0:
                raise ValueError("clone failed: " + self._hint(r["host_kind"], out.stderr.strip()))
        self._set(rid, local_path=target, last_used=time.time())
        return self.get(rid)

    # ---------------------------------------------------------------- the branches
    def branches(self, rid: str, limit: int = 24) -> dict:
        """Its local branches: the base (the main folder's), and for every other one how far it is from the base and
        where it is checked out. Read from the disk: nothing is fetched."""
        r = self.get(rid)
        path = r["local_path"] or ""
        if not path or not os.path.exists(os.path.join(path, ".git")):
            return {"read": False, "why": "no folder yet: the branches show once the repository is cloned"}
        sep = "\x1f"
        rc, out = _git(
            path,
            "for-each-ref",
            "refs/heads",
            "--sort=-committerdate",
            "--format=%(refname:short)"
            + sep
            + "%(objectname:short)"
            + sep
            + "%(committerdate:unix)"
            + sep
            + "%(upstream:short)"
            + sep
            + "%(contents:subject)",
        )
        if rc != 0:
            return {"read": False, "why": "git could not list the branches"}
        found: list[dict] = []
        for line in out.splitlines():
            p = line.split(sep)
            if len(p) >= 5 and p[0]:
                found.append({"name": p[0], "tip": p[1], "date": float(p[2] or 0), "upstream": p[3], "subject": p[4][:120]})
        where: dict[str, str] = {}
        main_branch, folder, folders = "", "", 0
        rc, out = _git(path, "worktree", "list", "--porcelain")
        for line in out.splitlines() if rc == 0 else []:
            if line.startswith("worktree "):
                folder = line[9:].strip()
                folders += 1
            elif line.startswith("branch refs/heads/"):
                name = line[18:].strip()
                where[name] = folder
                if folders == 1:
                    main_branch = name
        names = [b["name"] for b in found]
        base = (
            main_branch
            if main_branch in names
            else next((n for n in ("main", "master") if n in names), names[0] if names else "")
        )
        if not base:
            return {
                "read": True,
                "base": None,
                "branches": [],
                "worktrees": folders,
                "more": 0,
                "why": "empty: no branch yet, the first push makes one",
            }
        others = [b for b in found if b["name"] != base]
        rows = []
        for b in others[:limit]:
            rc, counts = _git(path, "rev-list", "--left-right", "--count", f"{base}...{b['name']}")
            two = counts.split()
            behind, ahead = (int(two[0]), int(two[1])) if rc == 0 and len(two) == 2 else (0, 0)
            rows.append({**b, "behind": behind, "ahead": ahead, "merged": ahead == 0, "worktree": where.get(b["name"], "")})
        base_row = next(b for b in found if b["name"] == base)
        return {
            "read": True,
            "base": {**base_row, "worktree": where.get(base, "")},
            "branches": rows,
            "worktrees": folders,
            "more": max(0, len(others) - limit),
        }
