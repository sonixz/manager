"""The owner's GitHub CLI (Loop 006). Carried from agent-manager-gd's engine/gh.py at a268bea (MIT, same owner), cut
to what this engine needs.

What it does with the owner's own `gh` (their sign-in, their configuration), never reading its token:
- reads its state from `gh auth status`, which masks the token: installed, version, the account, the token's scopes and
  where gh keeps it (the system's keyring, a plain file, or the environment). The token line is never kept;
- gives the command the owner types in a terminal he sees to sign in or out (`gh auth login --web`): the engine never
  types it and never runs it. That command never makes nor uploads an SSH key of the account (`--skip-ssh-key`, read
  from gh's own help; a gh without it is given the https protocol, where gh offers no key): such a key, in the home of
  the user every session runs as, would reach every repository of the account, which is what a repository's own deploy
  key avoids. The engine clones with each repository's key and its own GIT_SSH_COMMAND, so gh's protocol is not used;
- says when the engine's user has an SSH key of its own (a file `id_*` in its `.ssh`: its name only, never read), so a
  console can warn that it may be a key of the whole account;
- adds a connected repository's deploy key (its public key only), then reads back from GitHub's API that it is there
  and whether it may push;
- says whether a repository exists, creates one (private unless public is asked), reads GitHub's published SSH host keys.

Every command runs without a shell, with GH_TOKEN and GITHUB_TOKEN removed from its environment (the owner's own sign-in
is used, never a token handed down) and gh's prompts turned off.

Where gh keeps its token on a machine without a keyring: in a plain file of the owner's configuration folder
(~/.config/gh/hosts.yml, or $GH_CONFIG_DIR). This engine can say so (storage « file »), keep Claude Code sessions from
reading that folder (deny rules), and never read it itself. It cannot protect the file from a program run as the same
user: only running sessions as another user would (finding M10)."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import time

LOGIN = "auth login --hostname github.com --web --git-protocol ssh --skip-ssh-key"
LOGIN_OLD_GH = "auth login --hostname github.com --web --git-protocol https"   # a gh with no --skip-ssh-key: no key is offered
OLD_GH_NOTE = ("this gh has no --skip-ssh-key: the sign-in uses the https protocol, where gh offers no SSH key; if it asks "
               "to authenticate Git with the GitHub credentials, answer No")
LOGOUT = "auth logout --hostname github.com"
NAME_OK = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
OWNER_REPO = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")
FILE_NOTE = (
    "gh keeps its token in a plain file of the owner's home folder (no keyring on this machine): every program run as "
    "this user, an agent's included, can read it. Claude Code sessions are denied that folder; other programs are not."
)
ACCOUNT_KEY_NOTE = (
    "the engine's user has an SSH key of its own ({names}): if it is a key of the GitHub account (gh offers to make and "
    "upload one at sign-in), every session run as this user reaches every repository of the account. Remove it from the "
    "account (GitHub, Settings, SSH keys) and from this folder; repositories use their own deploy keys."
)


def account_keys(home: str) -> list[str]:
    """The SSH keys of the user itself: names of files id_* in its .ssh (private halves first), never their content."""
    d = os.path.join(home, ".ssh")
    try:
        names = os.listdir(d)
    except OSError:
        return []
    keys = sorted({n[:-4] if n.endswith(".pub") else n for n in names if n.startswith("id_")})
    return ["~/.ssh/" + n for n in keys]


def parse_status(text: str) -> dict:
    """`gh auth status` in words: the account, where its token is kept, its scopes. No token line is kept."""
    out: dict = {"logged_in": False, "account": "", "storage": "", "scopes": [], "protocol": ""}
    for line in text.splitlines():
        s = line.strip().lstrip("✓✗X-* ").strip()
        m = re.match(r"Logged in to github\.com (?:account|as) (\S+) \(([^)]*)\)", s)
        if m:
            out["logged_in"] = True
            out["account"] = m.group(1)
            where = m.group(2)
            out["storage"] = (
                "keyring" if where == "keyring" else ("environment" if where.upper() in ("GH_TOKEN", "GITHUB_TOKEN") else "file")
            )
            continue
        m = re.match(r"Token scopes: (.*)$", s)
        if m:
            out["scopes"] = [x.strip(" '\"") for x in m.group(1).split(",") if x.strip(" '\"")]
            continue
        m = re.match(r"Git operations protocol: (\S+)", s)
        if m:
            out["protocol"] = m.group(1)
    return out


class GitHub:
    def __init__(self, gh: str = "gh", home: str = ""):
        self.gh = gh or "gh"
        self.home = home   # the engine's user's home; empty: ~ at the time of asking
        self._state: tuple[float, dict] | None = None
        self._skip_key: bool | None = None

    def _run(self, *args: str, timeout: int = 60) -> tuple[int, str]:
        env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
        env["GH_PROMPT_DISABLED"] = "1"
        env["NO_COLOR"] = "1"
        try:
            out = subprocess.run(
                [self.gh, *args], capture_output=True, text=True, timeout=timeout, env=env, stdin=subprocess.DEVNULL
            )
        except FileNotFoundError:
            return 127, "gh is not installed"
        except subprocess.TimeoutExpired:
            return 124, "gh did not answer in time"
        return out.returncode, (out.stdout + out.stderr).strip()

    def command(self, what: str) -> str:
        """The command the owner types in a terminal he sees, with this gh."""
        base = {"login": LOGIN, "logout": LOGOUT}.get(what)
        if not base:
            raise ValueError("login or logout")
        if what == "login" and not self.skips_ssh_key():
            base = LOGIN_OLD_GH
        return shlex.quote(self.gh) + " " + base

    def skips_ssh_key(self) -> bool:
        """Does this gh's own help list --skip-ssh-key? Asked once; a gh that cannot answer counts as without."""
        if self._skip_key is None:
            rc, out = self._run("auth", "login", "--help", timeout=20) if self.installed() else (1, "")
            self._skip_key = "--skip-ssh-key" in out
        return self._skip_key

    def installed(self) -> bool:
        return bool(shutil.which(self.gh)) or (os.path.isabs(self.gh) and os.access(self.gh, os.X_OK))

    def status(self, fresh: bool = False) -> dict:
        """gh's state, kept a minute (gh asks GitHub), with the user's own SSH keys read each time. Never a token."""
        st = dict(self._gh_state(fresh))
        st["account_keys"] = account_keys(self.home or os.path.expanduser("~"))
        st["account_key_note"] = ACCOUNT_KEY_NOTE.format(names=", ".join(st["account_keys"])) if st["account_keys"] else ""
        return st

    def _gh_state(self, fresh: bool) -> dict:
        if self._state and not fresh and time.monotonic() - self._state[0] < 60:
            return self._state[1]
        st: dict = {
            "installed": self.installed(),
            "version": "",
            "logged_in": False,
            "account": "",
            "storage": "",
            "scopes": [],
            "protocol": "",
            "can_add_keys": False,
            "can_create": False,
            "login": self.command("login"),
            "logout": self.command("logout"),
            "note": "",
            "login_note": OLD_GH_NOTE if self.installed() and not self.skips_ssh_key() else "",
        }
        if st["installed"]:
            rc, out = self._run("--version", timeout=20)
            st["version"] = out.splitlines()[0].replace("gh version ", "").split(" ")[0] if rc == 0 and out else ""
            rc, out = self._run("auth", "status", "--hostname", "github.com", timeout=30)
            st.update(parse_status(out))
            scopes = set(st["scopes"])
            st["can_add_keys"] = st["logged_in"] and bool(scopes & {"repo", "admin:public_key"} or not scopes)
            st["can_create"] = st["logged_in"] and ("repo" in scopes or not scopes)
            if st["storage"] == "file":
                st["note"] = FILE_NOTE
            elif not st["logged_in"]:
                st["note"] = "gh is not signed in: the owner types the login command in a terminal he sees"
        else:
            st["note"] = "gh is not installed (MANAGER_GH): the owner installs it, the engine never does"
        self._state = (time.monotonic(), st)
        return st

    def forget(self) -> None:
        self._state = None
        self._skip_key = None


    # ---------------------------------------------------------------- a repository's deploy key
    def add_deploy_key(self, owner_repo: str, pub_path: str, title: str, write: bool) -> dict:
        if not OWNER_REPO.match(owner_repo):
            raise ValueError("owner/repository")
        args = ["repo", "deploy-key", "add", pub_path, "--repo", owner_repo, "--title", title[:100]]
        if write:
            args.append("--allow-write")
        rc, out = self._run(*args, timeout=60)
        if rc != 0 and "already in use" not in out.lower() and "key is already" not in out.lower():
            raise ValueError("gh could not add the deploy key: " + out[-300:])
        return self.deploy_key(owner_repo, pub_path)

    def deploy_key(self, owner_repo: str, pub_path: str) -> dict:
        """Is this public key among the repository's deploy keys, and may it push? Read from GitHub's API."""
        with open(pub_path, encoding="utf-8") as f:
            ours = " ".join(f.read().split()[:2])
        rc, out = self._run("api", f"repos/{owner_repo}/keys", timeout=60)
        if rc != 0:
            return {"found": None, "write": None, "error": out[-200:]}
        try:
            keys = json.loads(out)
        except ValueError:
            return {"found": None, "write": None, "error": "GitHub's answer could not be read"}
        mine = next((k for k in keys if " ".join(str(k.get("key", "")).split()[:2]) == ours), None)
        return {
            "found": bool(mine),
            "write": (not mine.get("read_only", True)) if mine else None,
            "title": mine.get("title", "") if mine else "",
            "error": "",
        }

    # ---------------------------------------------------------------- what provisioning reads first
    def repo_info(self, owner_repo: str) -> dict:
        """Whether it exists (True, False, or None when gh could not say), its visibility, whether it is empty."""
        rc, out = self._run("repo", "view", owner_repo, "--json", "visibility,isEmpty", timeout=60)
        if rc == 0:
            try:
                d = json.loads(out)
                return {
                    "exists": True,
                    "visibility": str(d.get("visibility", "")).lower(),
                    "empty": bool(d.get("isEmpty")),
                    "error": "",
                }
            except ValueError:
                return {"exists": None, "error": "GitHub's answer could not be read"}
        if "could not resolve to a repository" in out.lower() or "not found" in out.lower():
            return {"exists": False, "error": ""}
        return {"exists": None, "error": out[-200:]}

    def ssh_host_keys(self) -> list[str]:
        """GitHub's SSH host keys as its API publishes them (over HTTPS, checked by gh): « type base64 » each."""
        rc, out = self._run("api", "meta", timeout=60)
        if rc != 0:
            raise ValueError("gh could not read GitHub's host keys: " + out[-200:])
        try:
            keys = json.loads(out).get("ssh_keys") or []
        except ValueError:
            raise ValueError("GitHub's host keys could not be read") from None
        return [" ".join(str(k).split()[:2]) for k in keys if len(str(k).split()) >= 2]

    # ---------------------------------------------------------------- a new repository
    def create_repo(self, name: str, visibility: str = "private", description: str = "") -> dict:
        """A new repository under the signed-in account: private unless public was asked. Its SSH address."""
        if not NAME_OK.match(name or ""):
            raise ValueError("a repository name of letters, digits, dots, dashes or underscores")
        if visibility not in ("private", "public"):
            raise ValueError("private or public")
        args = ["repo", "create", name, "--" + visibility]
        if description:
            args += ["--description", description[:300]]
        rc, out = self._run(*args, timeout=90)
        if rc != 0:
            raise ValueError("gh could not create the repository: " + out[-300:])
        m = re.search(r"https://github\.com/([\w.-]+/[\w.-]+)", out)
        owner_repo = m.group(1) if m else f"{self.status().get('account', '')}/{name}"
        return {"owner_repo": owner_repo, "url": f"git@github.com:{owner_repo}.git", "visibility": visibility}
