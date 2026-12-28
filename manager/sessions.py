"""Sessions: a record (store) plus a tmux session named am_<id>. tmux is the truth for what is alive."""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import uuid
import subprocess
import shutil

from . import gemini, opencode, servers, tools
from .gh import GitHub
from .mcp_clients import McpClients, _sha, mask, place_name
from .secretgate import SecretGate, clean_names
from .memory import Memory, MemoryUnavailable
from .provision import Provisioner
from .repos import Repos
from .store import Store
from .tmux import CONF, PREFIX, Tmux
from .tokens import SessionTokens

# What each tool runs: the user's own installed CLI, with their own login and config, never a token of ours. Loop 011: each
# is described once, in tools.py; these are the shapes the engine and its callers read.
TOOLS = {k: {"label": t.label, "command": list(t.command)} for k, t in tools.REGISTRY.items()}
INSTALL = {k: t.install for k, t in tools.REGISTRY.items() if t.install}
# Looked in after the PATH: Claude Code's installer puts its program there, and a fresh login adds the folder to the
# PATH only if it existed already (so the engine of a shell opened before the install would not see it).
EXTRA_BIN = ("~/.local/bin",)
EXIT_MEANING = {0: "it ended by itself", 126: "its program could not be run", 127: "its program was not found",
                130: "interrupted (Ctrl+C)"}


def session_path() -> str:
    """The PATH a session gets: the engine's own, then the folders of EXTRA_BIN that exist and are not in it."""
    parts = [p for p in os.environ.get("PATH", os.defpath).split(os.pathsep) if p]
    for d in EXTRA_BIN:
        d = os.path.expanduser(d)
        if os.path.isdir(d) and d not in parts:
            parts.append(d)
    return os.pathsep.join(parts)


def find_program(tool: str) -> str | None:
    """Where the tool's program is, looked up now (a program installed after the engine started is found); a shell
    session runs the default shell, always there."""
    program = (TOOLS.get(tool) or {}).get("command", [])
    if not program:
        return os.environ.get("SHELL") or "/bin/sh"
    return shutil.which(program[0], path=session_path())


def tools_status() -> dict:
    """GET /tools: each tool, its program and whether it is installed where the engine looks."""
    out = {}
    for key, t in TOOLS.items():
        out[key] = {"label": t["label"], "program": (t["command"] or ["(the default shell)"])[0],
                    "installed": find_program(key) is not None, "install": INSTALL.get(key, ""),
                    "sign_in": tools.sign_in(key)}   # Loop 011: seen or not, never opened
    return out


def need_program(tool: str) -> None:
    """Refuses, in one sentence, a tool whose program is not found: a session of it would only show a dead pane."""
    if find_program(tool) is None:
        program = TOOLS[tool]["command"][0]
        raise ValueError(f"{TOOLS[tool]['label']} is not installed here: no program « {program} » on the engine's PATH "
                         f"or in {', '.join(EXTRA_BIN)}; {INSTALL.get(tool, 'install it')}, then start the session again")


NAME_OK = re.compile(r"^[^\x00-\x1f]{1,60}$")
WIN_PATH = re.compile(r"^([A-Za-z]):[\\/](.*)$")
WSL_UNC = re.compile(r"^[\\/]{2}wsl(?:\.localhost|\$)[\\/][^\\/]+(?:[\\/](.*))?$", re.I)  # \\wsl.localhost\Ubuntu\home\x


def host_path(path: str) -> str:
    """A Windows path (C:\\git\\x) as WSL sees it (/mnt/c/git/x); other paths unchanged."""
    m = WIN_PATH.match(path or "")
    if m and os.path.isdir("/mnt/" + m.group(1).lower()):
        return "/mnt/" + m.group(1).lower() + "/" + m.group(2).replace("\\", "/")
    u = WSL_UNC.match(path or "")  # a WSL folder picked from Windows: the same folder inside WSL
    if u:
        return "/" + (u.group(1) or "").replace("\\", "/").rstrip("/")
    return path


HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hook.py")
SECRET_LAUNCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "secret_launch.py")   # Loop 008
AGENTS_MCP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_agents.py")
# Loop 011: what the engine's MCP server reads in its environment, by name (Codex passes a server no other variable)
SESSION_VARS = ["MANAGER_SESSION", "MANAGER_SESSION_TOKEN", "MANAGER_PORT", "MANAGER_HOME"]
CLAUDE_EVENTS = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Notification", "Stop",
                 "SubagentStop", "PreCompact", "SessionEnd"]
SHELLS = {"bash", "zsh", "fish", "sh", "dash", "pwsh", "nu"}
APPROVAL_HINTS = re.compile(r"(allow|approve|run this command|would you like to|do you want to)", re.I)
ACTIVE_SECONDS = 2.5
CLAUDE_BUSY = re.compile(r"esc to interrupt", re.I)   # what Claude Code shows while it works
STALE_WORKING_SECONDS = 15

# Loop 25: the orchestrator. Sessions started by agents are capped: how many run at once under one root session, and
# how deep the tree goes (the orchestrator, its sessions, their helpers). Pushing and merging stay the owner's.
MAX_RUNNING_CHILDREN = 4
MAX_DEPTH = 2
GIT_PUSH_RULES = ["Bash(git push)", "Bash(git push *)"]
GIT_MERGE_RULES = ["Bash(git merge *)", "Bash(git rebase *)"]
OWNER_ONLY_GIT = GIT_PUSH_RULES + GIT_MERGE_RULES

# Loop 24: permission levels, from the fewest rights to the most. Claude Code and Codex flags of this launch only.
LEVELS = ["ask", "edits", "auto", "full"]
# « config » (Loop 27): manager passes no level option, so the owner's own Claude Code or Codex settings decide;
# only for a session the owner starts (an agent's child gets a known level)
OWNER_LEVELS = LEVELS + ["config"]
LEVEL_FLAGS = {k: {lv: list(f) for lv, f in tools.REGISTRY[k].flags.items()} for k in tools.AGENTS}
APPLY_WHEN = ("now", "turn", "next")
# Loop 29: file access, from the least to the most restricted. Claude Code's own keys do it (v2.1.314+): its file tools
# refuse reads and writes outside its working directories; « readonly » also refuses edits inside. Shell commands are not
# covered (only an OS sandbox does that, Loop 30). Codex: readonly is its own read-only sandbox.
ACCESS = ["open", "contained", "readonly"]   # restart at once, at the end of its turn, or at its next start


def login_shell() -> str:
    """The shell tmux would start for a shell session: $SHELL, else the user's own, else /bin/sh."""
    sh = os.environ.get("SHELL", "")
    if not (sh and os.path.isabs(sh) and os.access(sh, os.X_OK)):
        try:
            import pwd
            sh = pwd.getpwuid(os.getuid()).pw_shell
        except (ImportError, KeyError):
            sh = ""
    return sh if sh and os.access(sh, os.X_OK) else "/bin/sh"


def level_rank(level: str) -> int:
    """For caps: « config » counts as « auto » (what Claude Code does by default)."""
    return LEVELS.index(level if level in LEVELS else "auto")

WRAPUP_PROMPT = (
    "manAIger is closing this session. Please write a short summary of it in Markdown to the file {path} "
    "with these sections: ## What was done, ## Decisions (and why), ## Files touched, ## What is left, "
    "## How to continue. Be concrete (names, paths, commands), at most about 300 words. "
    "Then answer only: summary written.")
BRIEF_PROMPT = ("Context from earlier sessions on this project, kept by manAIger: read {path} (the latest "
                "session summary). Then say in two lines what you understood and wait for instructions.")



def _after(ours: tuple, hs: dict, margin: float = 0.0, hook_first: bool = False) -> bool:
    """Event order between something the engine did (ours: wall time, monotonic time) and the agent's last hook.
    hook_first=False: our action came after the hook; True: the hook came more than `margin` after our action.
    The monotonic clock is used when the hook wrote it (the wall clock can step back under WSL)."""
    if "mono" in hs:
        a, b = ours[1], float(hs["mono"])
    else:
        a, b = ours[0], float(hs.get("time", 0) or 0)
    return b > a + margin if hook_first else a > b


class Sessions:
    def __init__(self, store: Store, tmux: Tmux, home: str = ""):
        self._wrapping: dict = {}  # per engine (the class-level dict was shared by every instance in one process)
        self._pending_level: dict[str, bool] = {}  # session id -> a new level waits for the end of its turn (Loop 27)
        self._revived: dict[str, dict] = {}    # session id -> which session brought it back (restart_session), and when
        self._conv_seen: dict[tuple, float] = {}  # (session id, conversation) -> when « seen now » was last written
        self._once = threading.local()  # what list() looks up once for everybody, in the thread that runs it
        self._answered: dict[str, tuple] = {}  # session id -> (wall time, monotonic time) of your answer from the app  # session id -> when you answered it (Approve, Refuse, a reply) from the app
        self.store = store
        self.tmux = tmux
        self.home = home or os.path.dirname(os.path.dirname(store.path))
        self.tokens = SessionTokens(store.path)   # each session's own key to the API (tokens.py)
        self.mcp_clients = McpClients(store.path, self.home)   # clients from outside (Loop 004)
        self._client_lock = threading.Lock()   # a client's limit is checked and its session made as one step
        self.memory: Memory | None = None   # Loop 005: the archivist, when the owner names one (set by __main__)
        self.repos = Repos(store.path, self.home)   # Loop 006: connected repositories, one key each
        self.github = GitHub()   # the owner's gh (MANAGER_GH, set by __main__)
        self.provisioner = Provisioner(self)   # a client's new repository, in recorded steps
        self.secretgate = SecretGate(store.path)   # Loop 008: secrets by name (MANAGER_SECRETS_COMMAND, set by __main__)
        self.trust_file = ""   # Loop 010 (M32): the tool's state file, set by __main__ when MANAGER_TOOL_TRUST is on
        self.servers_file = ""   # Loop 011: MANAGER_SERVERS_FILE, set by __main__
        self._trusted: dict[str, str] = {}   # session id -> what the trust record did at its start

    # ---------------------------------------------------------------- launching
    def remote_name(self, rec: dict) -> str:
        """The name Remote Control shows in claude.ai/code: « Group · Session »; without a group, a child is named after
        its parent (« Orchestrator · Task 1 »); otherwise the session's name alone."""
        parent = (self.store.get(rec["parent"]) or {}) if rec.get("parent") else {}
        prefix = rec.get("grp") or parent.get("name", "")
        return (f"{prefix} · {rec['name']}" if prefix else rec["name"])[:80]

    def level_for(self, level: str, grp: str = "", parent: str = "") -> str:
        """The level asked for, or the group's default, or « auto » (Claude Code's own default in its terminal);
        never more rights than the session that starts it (an agent's children stay at or below its level)."""
        if level and level not in OWNER_LEVELS:
            raise ValueError("level must be one of " + ", ".join(OWNER_LEVELS))
        if not level:
            level = next((g.get("level", "") for g in self.store.groups() if g["name"] == grp), "") or "auto"
        if parent:
            cap = self._cap(parent)
            if level == "config" or level_rank(level) > level_rank(cap):
                level = cap
        return level

    def _group_access(self, grp: str) -> str:
        return next((g.get("access", "") for g in self.store.groups() if g["name"] == grp), "") if grp else ""

    def permissions_overview(self) -> dict:
        """Loop 31: every agent with what it may do (the Agent Permissions view), and each group's defaults."""
        rows = []
        for d in self.list():
            if d["tool"] == "shell" or d.get("archived"):
                continue
            rows.append({k: d.get(k) for k in ("id", "name", "tool", "grp", "parent", "state", "activity", "level",
                                              "level_pending", "access", "extra_dirs", "os_sandbox", "git_rights", "role")})
        groups = [{"name": g["name"], "level": g.get("level", ""), "access": g.get("access", "")}
                  for g in self.store.groups() if g["name"]]
        return {"agents": rows, "groups": groups, "claude_sandbox": self.native_sandbox()}

    def access_for(self, access: str, parent: str = "") -> str:
        """The file access asked for (« open » by default); a child is never less restricted than its parent."""
        if access and access not in ACCESS:
            raise ValueError("access must be one of " + ", ".join(ACCESS))
        access = access or "open"
        if parent:
            floor = self.access_of(self.store.get(parent) or {})
            if ACCESS.index(access) < ACCESS.index(floor):
                access = floor
        return access

    def os_sandbox_for(self, wanted: bool, parent: str = "") -> bool:
        """Its own sandbox when asked, or when its parent has one (a child is never less contained)."""
        on = bool(wanted) or bool(parent and (self.store.get(parent) or {}).get("os_sandbox"))
        if on and not self.native_sandbox()["available"]:
            if wanted:
                raise ValueError("Claude Code's sandbox needs " + " and ".join(self.native_sandbox()["missing"]) +
                                 " (install: " + self.native_sandbox()["install"] + ")")
        return on

    def _cap(self, parent: str) -> str:
        """The most a child of `parent` may get: its level (« config » counts as « auto »)."""
        cap = (self.store.get(parent) or {}).get("level") or "auto"
        return cap if cap in LEVELS else "auto"

    def set_permissions(self, sid: str, level: str = "", git_push: bool | None = None, git_merge: bool | None = None,
                        when: str = "turn", access: str = "", extra_dirs: list | None = None,
                        os_sandbox: bool | None = None) -> dict:
        """Loop 27-28: the owner's permissions for one agent (from the app; no agent tool does this): its level, and
        its git rights (« Enable git push », « Enable git merge and rebase », Claude Code only: they lift the deny rules).
        Applied like a level, on the same conversation."""
        rec = self.store.get(sid)
        if not rec:
            raise ValueError("no such session")
        if os_sandbox is not None:
            self._set_os_sandbox(rec, os_sandbox)
            if not access and extra_dirs is None and git_push is None and git_merge is None and \
                    (not level or level == (rec.get("level") or "auto")):
                return {"id": sid, "level": rec.get("level") or "auto", "was": rec.get("level") or "auto",
                        "os_sandbox": os_sandbox, "applied": self._apply_level(sid, when), "lowered": [], "children": {}}
        if access or extra_dirs is not None:
            self._set_access(rec, access, extra_dirs)
            if git_push is None and git_merge is None and (not level or level == (rec.get("level") or "auto")):
                return {"id": sid, "level": rec.get("level") or "auto", "was": rec.get("level") or "auto",
                        "access": self.access_of(self.store.get(sid)), "applied": self._apply_level(sid, when),
                        "lowered": [], "children": {}}
        if git_push is None and git_merge is None:
            return self.set_level(sid, level or rec.get("level") or "auto", when)
        if not tools.can(rec["tool"], tools.DENY_RULES):
            raise ValueError("git rights are refusal rules of Claude Code and Gemini CLI; Codex and shells have none")
        before = self.git_rights(rec)
        self.store.update(sid, **{f"git_{k}": ("on" if v else "off") for k, v in (("push", git_push), ("merge", git_merge))
                                  if v is not None})
        after = self.git_rights(self.store.get(sid))
        self._log(sid, {"git": [{k: before[k] for k in ("push", "merge")}, {k: after[k] for k in ("push", "merge")}]})
        if level and level != (rec.get("level") or "auto"):
            return self.set_level(sid, level, when)   # restarts once, with both changes
        return {"id": sid, "level": rec.get("level") or "auto", "was": rec.get("level") or "auto", "git": after,
                "applied": self._apply_level(sid, when), "lowered": [], "children": {}}

    def _set_os_sandbox(self, rec: dict, on: bool) -> None:
        if not tools.can(rec["tool"], tools.OS_SANDBOX):
            raise ValueError("this sandbox is Claude Code's (Codex has its own)")
        if not on and rec.get("parent") and (self.store.get(rec["parent"]) or {}).get("os_sandbox"):
            raise ValueError("its parent is contained by the system: it stays contained too")
        self.os_sandbox_for(on)          # refuses when bubblewrap or socat is missing
        self.store.update(rec["id"], os_sandbox=int(on))
        if on:
            for d in self.descendants(rec["id"]):
                if not d.get("os_sandbox") and tools.can(d["tool"], tools.OS_SANDBOX):
                    self.store.update(d["id"], os_sandbox=1)
                    self._apply_level(d["id"], "turn")
        self._log(rec["id"], {"os_sandbox": [bool(rec.get("os_sandbox")), on]})

    def _set_access(self, rec: dict, access: str, extra_dirs: list | None) -> None:
        """Loop 29: its file access and extra folders. Never less restricted than its parent; its children follow."""
        if not tools.is_agent(rec["tool"]):
            raise ValueError("a shell has no file access setting")
        sid, old = rec["id"], self.access_of(rec)
        new = self.access_for(access or old, rec.get("parent", ""))
        if access and new != access:
            raise ValueError(f"never less restricted than the session that started it ({new})")
        fields = {"access": new}
        if extra_dirs is not None:
            fields["extra_dirs"] = json.dumps(self._clean_dirs(extra_dirs))
        self.store.update(sid, **fields)
        for d in self.descendants(sid):
            if ACCESS.index(self.access_of(d)) < ACCESS.index(new):
                self.store.update(d["id"], access=new)
                self._apply_level(d["id"], "turn")
        self._log(sid, {"access": [old, new], **({"extra_dirs": json.loads(fields["extra_dirs"])} if "extra_dirs" in fields else {})})

    def set_level(self, sid: str, level: str, when: str = "turn") -> dict:
        """Loop 27: the owner changes an agent's permission level (from the app; no agent tool does this). A level is
        set at launch, so it applies when the session starts again on its own conversation (resume): now, at the end
        of its turn, or at its next start. Its children above the new level come down to it too."""
        rec = self.store.get(sid)
        if not rec:
            raise ValueError("no such session")
        if not tools.is_agent(rec["tool"]):
            raise ValueError("a shell has no permission level")
        if level not in OWNER_LEVELS:
            raise ValueError("level must be one of " + ", ".join(OWNER_LEVELS))
        if when not in APPLY_WHEN:
            raise ValueError("when must be one of " + ", ".join(APPLY_WHEN))
        if rec.get("parent"):
            cap = self._cap(rec["parent"])
            if level == "config":
                raise ValueError("« per my config » is for sessions you start; an agent's child gets a known level")
            if level_rank(level) > level_rank(cap):
                raise ValueError(f"never more than the session that started it ({cap})")
        old = rec.get("level") or "auto"
        self.store.update(sid, level=level)
        lowered = []
        for d in self.descendants(sid):
            if level_rank(d.get("level") or "auto") > level_rank(level) or d.get("level") == "config":
                self.store.update(d["id"], level=self._cap(d["parent"]))
                lowered.append(d["id"])
        self._log(sid, {"level": [old, level], "children_lowered": lowered})
        applied = {sid: self._apply_level(sid, when)}
        for c in lowered:
            applied[c] = self._apply_level(c, "turn" if when == "now" else when)
        return {"id": sid, "level": level, "was": old, "applied": applied[sid], "lowered": lowered, "children": applied}

    def _apply_level(self, sid: str, when: str) -> str:
        """« restarted », « at the end of its turn » or « at its next start »."""
        d = self.get(sid)
        if d["state"] != "running" or when == "next":
            self._pending_level.pop(sid, None)
            return "at its next start"
        if when == "turn" and d["activity"] in ("working", "approval", "wrapping"):
            self._pending_level[sid] = True
            return "at the end of its turn"
        self._pending_level.pop(sid, None)
        self.resume(sid)
        return "restarted"

    def _log(self, sid: str, change: dict) -> None:
        """Each change is kept in the session's folder (permissions.log, one JSON line each)."""
        folder = os.path.join(self.home, "sessions", sid)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "permissions.log"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.time(), "by": "owner", **change}) + "\n")

    def level_log(self, sid: str) -> list[dict]:
        try:
            with open(os.path.join(self.home, "sessions", sid, "permissions.log"), encoding="utf-8") as f:
                return [json.loads(x) for x in f if x.strip()]
        except (OSError, ValueError):
            return []

    # ---------------------------------------------------------------- the session tree (Loop 25)
    def root_of(self, sid: str) -> str:
        seen = set()
        while sid and sid not in seen:
            seen.add(sid)
            parent = (self._rec(sid) or {}).get("parent", "")
            if not parent:
                return sid
            sid = parent
        return sid

    def depth_of(self, sid: str) -> int:
        d, seen = 0, set()
        while sid and sid not in seen:
            seen.add(sid)
            sid = (self.store.get(sid) or {}).get("parent", "")
            d += 1 if sid else 0
        return d

    def descendants(self, sid: str) -> list[dict]:
        out, todo = [], [sid]
        rows = self.store.all()
        while todo:
            cur = todo.pop()
            kids = [r for r in rows if r.get("parent") == cur]
            out += kids
            todo += [k["id"] for k in kids]
        return out

    def client_of(self, sid: str) -> str:
        """Loop 004: the client from outside whose session is at the root of this one's family, or ''."""
        return str((self._rec(self.root_of(sid)) or {}).get("client") or "") if sid else ""

    def under_orchestrator(self, sid: str) -> bool:
        return (self._rec(self.root_of(sid)) or {}).get("role") == "orchestrator" if sid else False

    def check_caps(self, parent: str) -> None:
        """A session started by an agent: not deeper than MAX_DEPTH, not more than MAX_RUNNING_CHILDREN running at once
        under the same root session."""
        if self.depth_of(parent) + 1 > MAX_DEPTH:
            raise ValueError(f"too deep: sessions started by agents stop at {MAX_DEPTH} levels")
        live = self.tmux.sessions()
        running = [r for r in self.descendants(self.root_of(parent))
                   if (t := live.get(self.tmux_name(r["id"]))) is not None and not t.pane_dead]
        if len(running) >= MAX_RUNNING_CHILDREN:
            raise ValueError(f"already {len(running)} sessions running under this one (the limit is "
                             f"{MAX_RUNNING_CHILDREN}): wait for one to finish, or finish one")
        cid = self.client_of(parent)
        if cid:
            self.check_client_limit(cid)

    @staticmethod
    def extra_dirs(rec: dict) -> list[dict]:
        raw = rec.get("extra_dirs") or "[]"   # JSON in the store, already a list in a described session
        try:
            dirs = raw if isinstance(raw, list) else json.loads(raw)
        except ValueError:
            return []
        return [d for d in dirs if isinstance(d, dict) and d.get("path")]

    def _clean_dirs(self, dirs: list) -> list[dict]:
        """Extra folders: absolute, existing, never manager's own data; each read and write or read only."""
        out = []
        for d in dirs or []:
            path, write = (d.get("path", ""), bool(d.get("write", True))) if isinstance(d, dict) else (str(d), True)
            path = os.path.abspath(os.path.expanduser(str(path).strip()))
            if not str(path).strip() or not os.path.isdir(path):
                raise ValueError(f"not a folder: {path}")
            home = os.path.abspath(self.home)
            if path == home or path.startswith(home + os.sep) or home.startswith(path + os.sep):
                raise ValueError("manager's own data folder cannot be given to an agent")
            if path not in [x["path"] for x in out]:
                out.append({"path": path, "write": write})
        return out[:12]

    def access_of(self, rec: dict) -> str:
        return rec.get("access") if rec.get("access") in ACCESS else "open"

    @staticmethod
    def native_sandbox() -> dict:
        """Loop 30: can Claude Code's own sandbox run here? Linux and WSL2 need bubblewrap and socat (installed by the
        owner: they need administrator rights; manager never installs them)."""
        missing = [b for b in ("bwrap", "socat") if not shutil.which(b)]
        ok = sys.platform.startswith("linux") and not missing
        return {"available": ok, "missing": missing,
                "install": "" if ok else "sudo apt-get install " + " ".join({"bwrap": "bubblewrap"}.get(m, m) for m in missing)}

    def sandbox_settings(self, rec: dict) -> dict:
        """Claude Code's « sandbox » block for its shell commands: the operating system (bubblewrap) refuses what its
        file access says, scripts included. Never a silent fallback: if the sandbox cannot start, Claude Code stops
        (failIfUnavailable) and no command runs outside it (allowUnsandboxedCommands false)."""
        access, cwd = self.access_of(rec), os.path.abspath(os.path.expanduser(rec["cwd"]))
        dirs = self.extra_dirs(rec)
        fs: dict = {"denyRead": ["~/.ssh", "~/.aws", "~/.gnupg", "~/.config/gh", os.path.join(os.path.abspath(self.home), "keys"),
                                 os.path.join(os.path.abspath(self.home), "runtime")]}
        if access in ("contained", "readonly"):
            fs["denyRead"].append("~/")   # its home is closed; its folder and extra folders are opened again below
            fs["allowRead"] = [cwd] + [d["path"] for d in dirs]
        if access == "readonly":
            fs["denyWrite"] = [cwd] + [d["path"] for d in dirs]
        else:
            ro = [d["path"] for d in dirs if not d["write"]]
            if ro:
                fs["denyWrite"] = ro
        return {"enabled": True, "failIfUnavailable": True, "allowUnsandboxedCommands": False, "filesystem": fs}

    def access_settings(self, rec: dict) -> dict:
        """The native permissions keys for its file access (merged into its per-launch settings)."""
        access, out, deny = self.access_of(rec), {}, []
        dirs = self.extra_dirs(rec)
        if dirs:
            out["additionalDirectories"] = [d["path"] for d in dirs]
            deny += [f"Edit(/{d['path']}/**)" for d in dirs if not d["write"]]
        if access in ("contained", "readonly"):
            out["blockReadsOutsideWorkingDirectories"] = True
            out["blockWritesOutsideWorkingDirectories"] = True
        if access == "readonly":
            deny.append(f"Edit(/{os.path.abspath(os.path.expanduser(rec['cwd']))}/**)")
            deny += [f"Edit(/{d['path']}/**)" for d in dirs if d["write"]]
        return {"keys": out, "deny": deny}

    def denied_paths(self) -> list[str]:
        """Paths no agent may read or change, at every level, « No permission » included (Claude Code applies deny
        rules in every mode). Its built-in file tools and the file commands it recognises in Bash are covered; a
        script that opens files itself is not (only an OS sandbox would stop that)."""
        paths = ["~/.ssh/**", "~/.aws/**", "~/.gnupg/**", "~/.config/gh/**", "**/.env", "**/.env.keys", "**/.env.local",
                 "/" + os.path.join(os.path.abspath(self.home), "keys") + "/**",
                 # the engine's API token: with it an agent could call the app's own routes (change its level, Loop 27)
                 "/" + os.path.join(os.path.abspath(self.home), "runtime") + "/**",
                 # Loop 004: the clients' tokens (each one opens the /client routes)
                 "/" + os.path.join(os.path.abspath(self.home), "mcp-clients") + "/**",
                 # Loop 005: the sessions' own memory tokens (each one speaks in a session's name)
                 "/" + os.path.join(os.path.abspath(self.home), "memory") + "/**"]
        if os.environ.get("GH_CONFIG_DIR"):   # Loop 006: where gh keeps its sign-in, when not ~/.config/gh
            paths.append("/" + os.path.abspath(os.environ["GH_CONFIG_DIR"]).lstrip("/") + "/**")
        paths += ["/" + p for p in tools.sign_in_paths()]   # Loop 015: the tools' own sign-ins
        if self.memory:   # the archivist's owner token: with it an agent could make or revoke any access
            paths.append("/" + os.path.abspath(self.memory.token_file))
        return paths

    def deny_rules(self, rec: dict | None = None) -> list[str]:
        """denied_paths and the session's git rights, as Claude Code writes them."""
        paths = self.denied_paths()
        out = [f"Read({p})" for p in paths] + [f"Edit({p})" for p in paths]
        if rec and rec.get("id"):
            rights = self.git_rights(rec)
            out += ([] if rights["push"] else GIT_PUSH_RULES) + ([] if rights["merge"] else GIT_MERGE_RULES)
        return out

    def git_rights(self, rec: dict) -> dict:
        """Loop 28: may it push, merge and rebase? By default the orchestrator and its sessions may not (pushing and
        merging are the owner's), a session the owner started may; the owner's checkbox (on / off) wins either way."""
        default = not self.under_orchestrator(rec["id"]) and (self.client_git or not self.client_of(rec["id"]))
        return {k: {"on": True, "off": False}.get(rec.get("git_" + k) or "", default) for k in ("push", "merge")} | \
            {"default": default}

    def command_for(self, rec: dict, mode: str = "new", conversation: str = "") -> list[str]:
        """The tool's command with this session's hooks: options of this launch only, never the user's settings.
        mode: new (a fresh conversation), resume (its own conversation), fork (a copy of a conversation)."""
        hook = [sys.executable or "python3", HOOK]
        if rec["tool"] == "claude":
            cmd = " ".join(_q(c) for c in hook + ["claude"])
            settings = {"hooks": {e: [{"matcher": "", "hooks": [{"type": "command", "command": cmd, "timeout": 5}]}]
                                  for e in CLAUDE_EVENTS},
                        "permissions": {"deny": self.deny_rules(rec)}}
            acc = self.access_settings(rec)
            settings["permissions"].update(acc["keys"])
            settings["permissions"]["deny"] += acc["deny"]
            if rec.get("os_sandbox"):
                settings["sandbox"] = self.sandbox_settings(rec)
            folder = os.path.join(self.home, "sessions", rec["id"])
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "claude-settings.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(settings, f)
            base = ["claude", "--settings", path] + LEVEL_FLAGS["claude"][rec.get("level") or "auto"] + self._claude_mcp(rec)
            if rec.get("model"):
                base += ["--model", rec["model"]]
            if rec.get("remote_control"):  # seen and driven from claude.ai/code or the Claude app, under this name
                base += ["--remote-control", self.remote_name(rec)]
            if mode == "resume" and conversation:
                return base + ["--resume", conversation]
            if mode == "fork" and conversation:
                return base + ["--resume", conversation, "--fork-session"]
            # a fresh conversation: we choose its id, so it is known (and kept) from the first second
            new_id = str(uuid.uuid4())
            self.store.touch_conversation(rec["id"], "claude", new_id)
            return base + ["--session-id", new_id]
        if rec["tool"] == "codex":
            dirs = self.extra_dirs(rec)
            readable = [d["path"] for d in dirs if not d["write"]]
            if rec.get("worktree") and rec.get("base_repo"):   # a worktree's git folder is the main repository's
                readable.append(os.path.join(os.path.abspath(rec["base_repo"]), ".git"))
            program = find_program("codex")
            if program:
                readable.append(tools.codex_program(program)[0])
            flags = tools.codex_flags(rec.get("level") or "auto", self.access_of(rec), [d["path"] for d in dirs if d["write"]], readable)
            # Loop 011: no « update available » question at start (options of this launch only, as the rest)
            notify = ["-c", "notify=" + json.dumps(hook + ["codex"])] + flags + ["-c", "check_for_update_on_startup=false"] + self._codex_mcp(rec)
            if rec.get("model"):
                notify += ["-m", rec["model"]]
            if mode == "resume":  # without a known id Codex shows its own picker
                return ["codex", "resume"] + notify + ([conversation] if conversation else [])
            if mode == "fork":
                return ["codex", "fork"] + notify + ([conversation] if conversation else [])
            return ["codex"] + notify
        if rec["tool"] == "gemini":
            return self._gemini_command(rec, " ".join(_q(c) for c in hook + ["gemini"]), mode, conversation)
        if rec["tool"] == "opencode":
            return self._opencode_command(rec, hook + ["opencode"], mode, conversation)
        return list(TOOLS[rec["tool"]]["command"])

    def _made_and_trusted(self, rec: dict) -> bool:
        """A folder the engine made itself, with MANAGER_TOOL_TRUST on: one rule for every tool (Loop 010)."""
        return bool(self.trust_file) and self.engine_made(rec["cwd"], rec.get("worktree") or "", rec.get("base_repo") or "")

    def _denied_git(self, rec: dict) -> list[str]:
        rights = self.git_rights(rec)
        return ([] if rights["push"] else ["git push"]) + ([] if rights["merge"] else ["git merge", "git rebase"])

    def _opencode_command(self, rec: dict, hook: list[str], mode: str, conversation: str) -> list[str]:
        """Loop 013: its settings are written again at each launch. Those that go above a repository's are in a variable set
        on this command, not in tmux's own: a restart in the same terminal must take the new ones."""
        if mode == "fork":
            raise ValueError("OpenCode cannot start on a copy of a conversation")
        dirs, level = self.extra_dirs(rec), rec.get("level") or "auto"
        rules = opencode.policies(self.denied_paths(), self._denied_git(rec), self.access_of(rec), dirs,
                                  self.secret_names(rec) + list(os.environ))
        opencode.prepare(self.home, rec["id"], hook, rules)
        settings = opencode.content(self._servers(rec), level, dirs, rec.get("model") or "")
        env = opencode.environment(self.home, rec["id"], settings, self._made_and_trusted(rec))
        # one id for good: the tool goes back to it, or makes it when nothing was said yet
        known = conversation if mode == "resume" and opencode.ID_OK.fullmatch(conversation) else ""
        new_id = known or opencode.new_id()
        self.store.touch_conversation(rec["id"], "opencode", new_id)
        flags = tools.REGISTRY["opencode"].flags[level]
        return ["env", *(f"{k}={v}" for k, v in env.items()), "opencode", "--standalone", *flags, "--session", new_id]

    def _gemini_command(self, rec: dict, hook: str, mode: str, conversation: str) -> list[str]:
        """Loop 012: its home (settings, hooks, servers) and its policy file are written again at each launch."""
        if mode == "fork":
            raise ValueError("Gemini CLI cannot continue a copy of a conversation")
        git, dirs = self._denied_git(rec), self.extra_dirs(rec)
        names = self.secret_names(rec) + [n for n in gemini.KEY_VARS if n in os.environ]
        denied, cwd = self.denied_paths(), os.path.realpath(rec["cwd"])
        # the tool joins this name to its folder, an absolute one too
        ignore = os.path.relpath(os.path.realpath(gemini.ignore_file(self.home, rec["id"])), cwd)
        what = gemini.settings(hook, self._servers(rec), names, ignore)
        rules = gemini.policy(denied, git, self.access_of(rec) == "readonly", [d["path"] for d in dirs if not d["write"]])
        path = gemini.prepare(self.home, rec["id"], tools.home("gemini"), what, rules, gemini.ignored(denied))
        cmd = ["gemini", *tools.REGISTRY["gemini"].flags[rec.get("level") or "auto"], "--admin-policy", path]
        for d in dirs:
            cmd += ["--include-directories", d["path"]]
        if self._made_and_trusted(rec):
            cmd.append("--skip-trust")   # as for Claude Code (Loop 010): only a folder the engine made itself
        if rec.get("model"):
            cmd += ["--model", rec["model"]]
        if mode == "resume" and conversation and gemini.can_resume(self.home, conversation):
            return cmd + ["--resume", conversation]
        new_id = conversation if mode == "resume" and conversation and not gemini.chats(self.home, conversation) else str(uuid.uuid4())
        self.store.touch_conversation(rec["id"], "gemini", new_id)
        return cmd + ["--session-id", new_id]

    # ---------------------------------------------------------------- the agents' MCP server (Loop 6C)
    def _servers(self, rec: dict) -> dict:
        """The MCP servers an agent session gets: manager itself (6C), Loop 005, the memory with its own access, and,
        Loop 011, those the owner names for his sessions (MANAGER_SERVERS_FILE), whatever the tool."""
        out = dict(self.owner_servers()[0])
        out["manager"] = {"type": "stdio", "command": sys.executable or "python3", "args": [AGENTS_MCP], "env_vars": SESSION_VARS}
        if self._ensure_memory(rec) and self.memory:
            out[self.memory.name] = self.memory.server(rec["id"])
        return out

    def owner_servers(self) -> tuple[dict, str]:
        return servers.load(self.servers_file, ("manager", self.memory.name if self.memory else "memory"))

    def not_applied(self, rec: dict) -> list[str]:
        """Loop 011 (M52): what this session does not get or is not held to, in sentences, kept in its record."""
        if not tools.is_agent(rec["tool"]):
            return []
        why = [w for w in [self.owner_servers()[1]] if w]
        if rec["tool"] == "codex" and self.access_of(rec) == "contained":
            program = find_program("codex")
            if program and not tools.codex_program(program)[1]:
                why.append("contained: the codex found here is a script, and the program it starts is not known: Codex's sandbox "
                           "may refuse every command (it never opens more instead)")
        if rec["tool"] == "opencode":
            why.insert(0, "this folder is trusted (the engine made it): the repository's own OpenCode settings, agents and plugins are "
                       "loaded, and a plugin is a program; the refusals stay above them" if self._made_and_trusted(rec) else
                       "the repository's own OpenCode settings, agents and plugins are not loaded: OpenCode never asks whether to trust "
                       "a folder, and a plugin is a program (its AGENTS.md is read)")
        if rec["tool"] == "gemini" and self._made_and_trusted(rec):
            why.insert(0, "this folder is trusted (the engine made it): the repository's own .gemini/settings.json and its hooks apply, "
                       "above this session's settings; only the policy file stays above them, and Gemini CLI has no setting that "
                       "keeps a project's hooks off")
        return tools.not_applied(rec["tool"], rec.get("level") or "auto", self.access_of(rec), self.git_rights(rec)["push"]) + why

    # ---------------------------------------------------------------- Loop 005: each session's own memory access
    def memory_label(self, rec: dict) -> str:
        """The access's name in the archivist, after the session and where it comes from (Agent Manager GD's
        brain_label): « Parent › Child #id6 », « Client › Session #id6 », or the session's name for the owner's."""
        origin = ""
        if rec.get("client"):
            try:
                origin = self.mcp_clients.get(rec["client"])["name"]
            except KeyError:
                origin = "a client"
        elif rec.get("parent"):
            origin = (self.store.get(rec["parent"]) or {}).get("name", "")
        tail = " #" + rec["id"][:6]
        body = f"{origin} › {rec['name']}" if origin else rec["name"]
        room = 60 - len("manager · ") - len(tail)
        return (body if len(body) <= room else body[:room - 1] + "…") + tail

    def _ensure_memory(self, rec: dict) -> bool:
        """At each launch of a Claude Code or Codex session: its own access, kept if it has one, made if not. On a
        failure the session starts without the memory and its record says why. True when it has one."""
        if not rec.get("id") or not tools.is_agent(rec.get("tool")):
            return False
        r = self.store.get(rec["id"]) or rec
        if not self.memory:
            return False
        if r.get("memory") == "off":
            if r.get("memory_note") != "not given: the owner started it without the memory":
                self.store.update(rec["id"], memory_note="not given: the owner started it without the memory")
            return False
        if r.get("brain_client") and os.path.isfile(self.memory.token_path(rec["id"])):
            return True
        try:
            cid = self.memory.connect(rec["id"], self.memory_label(r))
        except (MemoryUnavailable, OSError) as e:
            self.store.update(rec["id"], brain_client="", memory_note="not given: " + str(e)[:160])
            return False
        self.store.update(rec["id"], brain_client=cid, memory_note="")
        return True

    def _memory_revoke(self, sid: str) -> None:
        """Takes the session's access back (archive, remove, a start that failed): its token file goes at once."""
        rec = self.store.get(sid) or {}
        if self.memory:
            note = self.memory.revoke(sid, rec.get("brain_client") or "")
        else:   # the setting was taken away since: the file goes, the archivist cannot be told
            try:
                os.remove(os.path.join(self.home, "memory", sid + ".token"))
            except OSError:
                pass
            note = "the archivist is no longer set: the access stays in its list" if rec.get("brain_client") else ""
        if rec.get("brain_client"):
            self.store.update(sid, brain_client="", memory_note=("taken back" + (": " + note if note else ""))[:200])

    def memory_of(self, rec: dict) -> dict:
        """What a session's record says of its memory: whether it has an access, and why not."""
        given = bool(rec.get("brain_client"))
        return {"given": given, "note": "" if given else (rec.get("memory_note") or "")}

    def _claude_mcp(self, rec: dict) -> list[str]:
        folder = os.path.join(self.home, "sessions", rec["id"])
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "mcp.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"mcpServers": {k: servers.for_claude(v) for k, v in self._servers(rec).items()}}, f)
        return ["--mcp-config", path]

    def _codex_mcp(self, rec: dict) -> list[str]:
        return [x for k, v in self._servers(rec).items() for x in servers.for_codex(k, v)]

    port = 8730  # the engine's API port, for the agents' MCP server (set by __main__)
    client_max_running = 2   # Loop 004: MANAGER_CLIENT_MAX_RUNNING (0: no limit), set by __main__
    client_git = False       # Loop 004: MANAGER_CLIENT_GIT: may a client's sessions push and merge by default

    def session_env(self, sid: str) -> dict:
        """The variables a session's tmux session starts with. Called each time the tmux session is made: its token is
        new each time (the one before stops working). Never the engine's full token."""
        env = {"MANAGER_SESSION": sid, "MANAGER_HOME": self.home, "MANAGER_PORT": str(self.port),
               "MANAGER_SESSION_TOKEN": self.tokens.issue(sid),
               # Loop 002a: the PATH where the engine found the program (tmux.py also calls tmux with it: a pane
               # gets the PATH of the tmux client that made it)
               "PATH": session_path()}
        rec = self.store.get(sid) or {}
        if rec.get("tool") == "gemini":   # Loop 012
            env["GEMINI_CLI_HOME"] = gemini.session_home(self.home, sid)
            env["GEMINI_CLI_TRUSTED_FOLDERS_PATH"] = gemini.trust_file(self.home)
        rid = rec.get("repo_id") or ""
        if rid:   # Loop 006: git in a connected repository's folder uses that repository's key, and no other
            try:
                r = self.repos.get(rid)
                env.update(self.repos.env(rid))
                env["MANAGER_REPO"] = r["name"]
            except KeyError:   # disconnected since: no key
                pass
        return env

    _branches: dict = {}
    _branch_reading: set = set()   # folders whose branch is being read again aside

    def branch(self, cwd: str) -> str:
        """The folder's current git branch ('' outside a repository), cached for 15 seconds. When it is older, the
        known one is answered at once and read again aside: on /mnt/c a lookup takes 0.1–0.2 s, and the list asked for
        every session's branch one after the other every 15 s (about a second with 11 sessions, measured 2026-11-15)."""
        now = time.monotonic()
        hit = self._branches.get(cwd)
        if hit and now - hit[0] < 15:
            return hit[1]
        if hit:
            if cwd not in self._branch_reading:
                self._branch_reading.add(cwd)
                threading.Thread(target=self._read_branch, args=(cwd,), daemon=True).start()
            return hit[1]
        return self._read_branch(cwd)

    def _read_branch(self, cwd: str) -> str:
        import subprocess
        try:
            out = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True,
                                 text=True, timeout=3)
            name = out.stdout.strip() if out.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            name = ""
        self._branches[cwd] = (time.monotonic(), name)
        self._branch_reading.discard(cwd)
        return name

    def hook_state(self, sid: str) -> dict:
        try:
            with open(os.path.join(self.home, "state", sid + ".json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    @staticmethod
    def tmux_name(sid: str) -> str:
        return PREFIX + sid

    def create(self, name: str, tool: str, cwd: str, grp: str = "", width: int = 160, height: int = 48,
               worktree: bool = False, parent: str = "", brief: bool = False, remote: bool | None = None,
               level: str = "", model: str = "", role: str = "", access: str = "", extra_dirs: list | None = None,
               os_sandbox: bool = False, first: str = "", client: str = "", memory: bool | None = None,
               secrets: list | None = None,
               repo: str = "") -> dict:
        if tool not in TOOLS:
            raise ValueError(f"unknown tool: {tool}")
        if model and not tools.MODEL_OK.fullmatch(model):   # Loop 014: before the branch, so a refused start leaves none
            raise ValueError("a model name of letters, digits, dots, dashes and / : @, that starts with a letter or a digit")
        need_program(tool)   # before any record or tmux session: nothing is left of a refused start
        if not NAME_OK.match(name or ""):
            raise ValueError("a name of 1 to 60 characters")
        if repo:   # Loop 006: a session in a connected repository (its clone, or a folder inside it)
            try:
                r = self.repos.get(repo)
            except KeyError:
                raise ValueError(f"no such repository: {repo}") from None
            if not r["cloned"]:
                raise ValueError(f"{r['name']} is not cloned yet: the owner clones it (POST /repos/{r['id']}/clone)")
            if (cwd or "~").strip() in ("", "~"):
                cwd = r["local_path"]
        cwd = os.path.expanduser(host_path((cwd or "~").strip()))
        if not os.path.isdir(cwd):
            raise ValueError(f"no such folder: {cwd}")
        if repo and self.repos.owner_of(cwd) != repo:
            raise ValueError("this folder is not in that repository's clone")
        wt, base = ("", "")
        if worktree:
            wt, base = self._add_worktree(cwd, name)
            cwd = wt
        repo_id = self.repos.owner_of(cwd)   # the key follows the folder: its clone, a subfolder or a worktree
        cid = client or (self.client_of(parent) if parent else "")
        if repo_id and cid:   # a client's session, or one under it: only a repository the owner ticked for that client
            try:
                if repo_id not in self.mcp_clients.get(cid)["repos"]:
                    repo_id = ""
            except KeyError:   # a client revoked since
                repo_id = ""
        if parent and not self.store.get(parent):
            raise ValueError("unknown parent session")
        level = self.level_for(level, grp, parent)
        if parent:
            self.check_caps(parent)
        # Loop 008: its secrets are asked before anything is made: a provider that cannot give them refuses the start
        secret_names = clean_names(secrets)
        values = self.secretgate.fetch("new: " + name.strip()[:60], name.strip(), secret_names) if secret_names else {}
        from .review import head
        rec = self.store.add(name.strip(), tool, cwd, grp, worktree=wt, base_repo=base, parent=parent, start_commit=head(cwd),
                             repo_id=repo_id)
        if secret_names:
            self.store.update(rec["id"], secrets=json.dumps(secret_names))
        self.store.update(rec["id"], level=level, model=model, role=role, client=client, access=self.access_for(access or self._group_access(grp), parent),
                          extra_dirs=json.dumps(self._clean_dirs(extra_dirs or [])),
                          os_sandbox=int(self.os_sandbox_for(os_sandbox, parent)))
        if memory is None:   # Loop 005: not said: a child follows its parent, otherwise the memory when it is set
            memory = not (parent and (self.store.get(parent) or {}).get("memory") == "off")
        if not memory:
            self.store.update(rec["id"], memory="off")
        rec = self.store.get(rec["id"])
        if remote is None:  # not said: a child follows its parent (the orchestrator's children too), else no
            remote = bool(parent and (self.store.get(parent) or {}).get("remote_control"))
        if remote and tools.can(tool, tools.REMOTE):
            self.store.update(rec["id"], remote_control=1)
            rec = self.store.get(rec["id"])
        cmd, opening = self.command_for(rec), []
        if brief and tools.is_agent(tool):
            last = self.store.summaries(cwd=cwd)
            if last:  # the first message: read the latest summary of this folder (a small prompt, owner-approved)
                opening = tools.first_message(tool, BRIEF_PROMPT.format(path=last[0]["path"]))
        first = (first or "").strip()
        if first and tools.is_agent(tool):
            # Loop 49a: its first message, given by the owner (an MCP server's prompt, like /mcp__loop0__start "idea").
            # It takes the place of the brief: a slash command must be the message's beginning.
            if len(first) > 4000 or "\x00" in first:
                raise ValueError("a first message of at most 4000 characters")
            typed = tools.can(tool, tools.SLASH_FIRST) and first.startswith("/")
            opening = [] if typed else tools.first_message(tool, first)
        cmd = self._with_secrets(rec["id"], cmd + opening, values)
        if tools.can(tool, tools.TRUST_FILE):   # Loop 010, finding M32: a folder the engine made, recorded as trusted before it starts
            self._trusted[rec["id"]] = self.record_trust(cwd, wt, base)
        try:
            self.tmux.new_session(self.tmux_name(rec["id"]), cwd, cmd,
                                  env=self.session_env(rec["id"]), width=width, height=height)
        except Exception:
            self.secretgate.drop(rec["id"])
            self._memory_revoke(rec["id"])
            self.store.delete(rec["id"])
            raise
        if first and tools.can(tool, tools.SLASH_FIRST) and first.startswith("/"):
            threading.Thread(target=self._first_when_ready, args=(rec["id"], first), daemon=True).start()
        return self.get(rec["id"])

    # ---------------------------------------------------------------- a first message (Loop 49a)
    FIRST_READY_S = 120.0   # how long to wait for the agent to start (its folder may ask to be trusted first)
    FIRST_SETTLE_S = 4.0    # then a little more: its MCP servers connect after it starts
    FIRST_RETRY_S = 3.0
    FIRST_TRIES = 8

    def _first_when_ready(self, sid: str, text: str) -> None:
        """A first message that is a slash command (an MCP server's prompt, /mcp__loop0__start "idea") is typed once
        Claude Code is ready, not given on its command line: given there, Claude Code reads it before its MCP servers
        have connected and answers « Unknown command » (seen with Claude Code 2.1.326, 2026-11-16). Typed again a few
        seconds later while it still answers that, a few times at most."""
        end = time.monotonic() + self.FIRST_READY_S
        while time.monotonic() < end:
            try:
                if self.get(sid)["state"] != "running":
                    return
            except KeyError:
                return
            if self.hook_state(sid).get("state"):   # its SessionStart hook: started, past « trust this folder? »
                break
            time.sleep(0.5)
        else:
            return   # never started (its folder still waits to be trusted?): nothing is typed into a question
        time.sleep(self.FIRST_SETTLE_S)
        command = text.split()[0]
        for _ in range(self.FIRST_TRIES):
            try:
                seen = self._screen_tail(sid).count("Unknown command: " + command)
                self.send(sid, text)
            except (KeyError, ValueError):
                return
            time.sleep(self.FIRST_RETRY_S)
            if self._screen_tail(sid).count("Unknown command: " + command) <= seen:
                return

    def _screen_tail(self, sid: str) -> str:
        try:
            return self.tmux.capture(self.tmux_name(sid), 40)
        except Exception:
            return ""

    # ---------------------------------------------------------------- Loop 008: secrets by name
    @staticmethod
    def secret_names(rec: dict) -> list[str]:
        try:
            names = json.loads(rec.get("secrets") or "[]")
        except ValueError:
            return []
        return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []

    def _with_secrets(self, sid: str, cmd: list[str], values: dict[str, str]) -> list[str]:
        """The command behind the launcher when the session has secrets: a single-use ticket on its command line,
        the values in this process's memory until the launcher takes them."""
        if not values:
            return cmd
        if not cmd:   # a shell: tmux would start the login shell itself; behind the launcher it is named, as a login shell
            cmd = [login_shell(), "-l"]
        ticket = self.secretgate.issue(sid, values)
        return [sys.executable or "python3", SECRET_LAUNCH, str(self.port), ticket, "--", *cmd]

    def set_secrets(self, sid: str, names) -> dict:
        """The owner's: the names this session is given, from its next start (the values are never read here)."""
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        names = clean_names(names)
        old = self.secret_names(rec)
        self.store.update(sid, secrets=json.dumps(names))
        self._log(sid, {"secrets": [old, names]})
        return {"id": sid, "secrets": names, "applies": "from its next start (restart or resume)"}

    def describe(self, rec: dict, live: dict | None = None) -> dict:
        live = self.tmux.sessions() if live is None else live
        t = live.get(self.tmux_name(rec["id"]))
        state = "missing" if t is None else ("exited" if t.pane_dead else "running")
        hs = self.hook_state(rec["id"])
        if hs.get("conversation"):
            # « seen now » is written at once for a new conversation, then at most once a minute: written at every
            # refresh it was a database commit per agent every 2 seconds (about 12 ms each, measured in Loop 33)
            key, now = (rec["id"], hs["conversation"]), time.monotonic()
            if now - self._conv_seen.get(key, -1e9) > 60:
                self._conv_seen[key] = now
                self.store.touch_conversation(rec["id"], rec["tool"], hs["conversation"])
        activity, message = self.activity(rec, t, hs) if state == "running" else (state, "")
        exit_status = int(t.dead_status) if t is not None and t.pane_dead and t.dead_status.isdigit() else None
        if exit_status is not None:   # Loop 002a: « ended », with what its status means
            message = f"exit status {exit_status}" + (f": {EXIT_MEANING[exit_status]}" if exit_status in EXIT_MEANING else "")
        if rec.get("archived"):
            state, activity = "archived", "archived"
        elif rec["id"] in self._wrapping and state == "running":
            activity, message = "wrapping", "writing its summary"
        if rec["id"] in self._pending_level and state == "running" and activity in ("done", "idle", "waiting"):
            self._pending_level.pop(rec["id"], None)   # its turn is over: start it again with its new level
            try:
                self.resume(rec["id"])
            except Exception:
                pass
        return {**rec, "tool_label": TOOLS.get(rec["tool"], {}).get("label", rec["tool"]), "state": state,
                "activity": activity, "message": message, "conversation": hs.get("conversation", ""),
                "since": float(hs.get("time", 0) or (t.activity if t else 0) or rec["created"]),
                "last_conversation": self.last_conversation(rec["id"]),
                "level": rec.get("level") or "auto",
                "level_pending": rec["id"] in self._pending_level,
                "revived": self._revived.get(rec["id"]),
                "git_rights": self.git_rights(rec),
                "access": self.access_of(rec), "extra_dirs": self.extra_dirs(rec),
                "os_sandbox": bool(rec.get("os_sandbox")),
                "secrets": self.secret_names(rec),
                "remote_control": bool(rec.get("remote_control")),
                "branch": self.branch(rec["cwd"]),
                "exit_status": exit_status,
                "stopped": self._stopped_info(rec, state),
                "memory": self.memory_of(rec),
                "not_applied": self.not_applied(rec),   # Loop 011
                "repo": self._repo_brief(rec.get("repo_id") or ""),
                "tmux": self.tmux_name(rec["id"]), "attached": bool(t and t.attached),
                "command": t.pane_command if t else ""}

    def _repo_brief(self, rid: str) -> dict | None:
        if not rid:
            return None
        r = self.repos.row(rid)   # no git command: describe() runs for every session at each refresh
        return {"id": rid, "name": r["name"], "status": r["status"]} if r else {"id": rid, "name": "", "status": "disconnected"}

    def _screen(self, rec: dict) -> str:
        """The whole visible screen (no history): where Claude Code shows « esc to interrupt ». During list(), the
        first session that needs its screen has every agent's screen read in one tmux call, kept for that refresh."""
        name, snap = self.tmux_name(rec["id"]), self._snap()
        if snap is not None:
            if snap["screens"] is None:
                recs, live = snap["recs"], snap["live"]
                snap["screens"] = self.tmux.screens([n for n, t in live.items() if not t.pane_dead
                                                     and tools.is_agent((recs.get(n[len(PREFIX):]) or {}).get("tool"))])
            if name in snap["screens"]:
                return snap["screens"][name]
        try:
            return self.tmux.run("capture-pane", "-p", "-J", "-t", name)
        except Exception:
            return ""

    def _tail(self, rec: dict, lines: int = 15) -> str:
        try:
            return "\n".join(self.tmux.capture(self.tmux_name(rec["id"]), lines).splitlines()[-lines:])
        except Exception:
            return ""

    def activity(self, rec: dict, t, hs: dict) -> tuple[str, str]:
        """working | approval | waiting | done | idle, from the hooks first, the terminal second."""
        now = time.time()
        busy = bool(t and t.activity and now - t.activity < ACTIVE_SECONDS)
        if rec["tool"] == "claude" and hs.get("state"):
            st, since, message = hs["state"], float(hs.get("time", 0) or 0), str(hs.get("message", ""))
            # how long ago the last hook was: on the monotonic clock when the hook wrote it (Loop 002: under WSL the wall
            # clock steps back and forth by tens of seconds, and a step forward made a working agent look interrupted)
            age = time.monotonic() - float(hs["mono"]) if "mono" in hs else now - since
            if st in ("approval", "waiting"):
                # Claude Code says nothing between your answer and the end of the tool you allowed (a test run can take
                # minutes): answered from the app, or the prompt is gone and it works again (answered in its terminal)
                answered = self._answered.get(rec["id"])
                if answered and _after(answered, hs):
                    st, since, message = "working", answered[0], ""
                    age = time.monotonic() - answered[1]
                elif t and age > 3:
                    screen = self._screen(rec)
                    if CLAUDE_BUSY.search(screen) and not APPROVAL_HINTS.search("\n".join(screen.splitlines()[-12:])):
                        st, message = "working", ""
            # the last hook said « working » a while ago and Claude Code does not show « esc to interrupt »: the turn
            # ended without a Stop hook (Esc, an error). Screen redraws do not count: full-screen mode redraws by itself.
            if st == "working" and t and age > STALE_WORKING_SECONDS \
                    and not CLAUDE_BUSY.search(self._screen(rec)):
                return "idle", "stopped (interrupted?)"
            return ("idle" if st == "ended" else st), message
        if rec["tool"] == "gemini" and hs.get("state", "idle") == "idle":   # its questions before any turn: it sends no notice of them
            asked = gemini.start_question(self._screen(rec)) if t else ""
            if asked:
                return "approval", asked
        if rec["tool"] in ("gemini", "opencode") and hs.get("state"):   # Loops 012 and 013: their own notices, a still terminal when none ends a turn
            st, message = hs["state"], str(hs.get("message", ""))
            answered = self._answered.get(rec["id"])
            if st == "approval" and answered and _after(answered, hs):
                return "working", ""
            if st == "working" and t and not busy and "mono" in hs and time.monotonic() - float(hs["mono"]) > STALE_WORKING_SECONDS:
                return "idle", "stopped (interrupted?)"
            return ("idle" if st == "ended" else st), message
        if rec["tool"] == "codex":
            if busy and not (hs.get("state") == "done" and hs.get("time", 0) >= t.activity - 0.5):
                return "working", ""
            asked = tools.codex_question(self._screen(rec)) if t else ""   # Loop 011 (M42): its box, not a word anywhere
            if asked:
                return "approval", asked
            if hs.get("state") == "done":
                return "done", str(hs.get("message", ""))
            return "idle", ""
        if t and t.pane_command and t.pane_command not in SHELLS:
            return "working", t.pane_command
        return ("working" if busy and rec["tool"] != "shell" else "idle"), ""

    def list(self) -> list[dict]:
        """Every session, described. The app asks every 2 seconds, so everybody is looked up together (Loop 33): the
        records and each session's last conversation in two database calls, the screens that must be read in one
        tmux call. Before, it was two database calls and up to one tmux call per session."""
        self.check_wrapups()
        live = self.tmux.sessions()
        recs = self.store.all()
        self._once.snap = {"recs": {r["id"]: r for r in recs},
                           "convs": self.store.last_conversations([r["id"] for r in recs]),
                           "live": live, "screens": None}
        try:
            return [self.describe(r, live) for r in recs]
        finally:
            self._once.snap = None

    def _snap(self) -> dict | None:
        """What list() looked up for everybody, while it runs (in its own thread only)."""
        return getattr(self._once, "snap", None)

    def _rec(self, sid: str) -> dict | None:
        snap = self._snap()
        if snap and sid in snap["recs"]:
            return snap["recs"][sid]
        return self.store.get(sid)

    def get(self, sid: str) -> dict:
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        return self.describe(rec)

    def attach_command(self, sid: str) -> list[str]:
        """What a terminal runs to show this session: tmux attach on the private server."""
        self.get(sid)
        return [self.tmux.binary, "-L", self.tmux.socket, "-f", CONF, "attach-session", "-t", self.tmux_name(sid)]

    def preview(self, sid: str, lines: int = 30) -> str:
        if self.get(sid)["state"] == "missing":
            return ""
        return self.tmux.capture(self.tmux_name(sid), lines)

    def send(self, sid: str, text: str, enter: bool = True) -> None:
        if self.get(sid)["state"] != "running":
            raise ValueError("the session is not running")
        self._type(sid, text, enter)
        self._answered[sid] = (time.time(), time.monotonic())

    def _type(self, sid: str, text: str, enter: bool = True) -> None:
        """Text then Enter. Loop 012: a tool that takes a quick Enter for a new line gets it a moment later."""
        wait = tools.REGISTRY[tool].enter_after if (tool := (self.store.get(sid) or {}).get("tool")) in tools.REGISTRY else 0
        if enter and wait:
            self.tmux.send_text(self.tmux_name(sid), text, False)
            time.sleep(wait)
            self.tmux.run("send-keys", "-t", self.tmux_name(sid), "Enter")
        else:
            self.tmux.send_text(self.tmux_name(sid), text, enter)

    KEYS = {"Enter", "Escape", "Up", "Down", "Left", "Right", "Tab", "BTab", "y", "n", "1", "2", "3"}

    def keys(self, sid: str, keys: list[str]) -> None:
        """Named keys only (approve with Enter, refuse with Escape…): never arbitrary tmux key strings."""
        if self.get(sid)["state"] != "running":
            raise ValueError("the session is not running")
        bad = [k for k in keys if k not in self.KEYS]
        if bad or not keys or len(keys) > 8:
            raise ValueError("keys must be among " + ", ".join(sorted(self.KEYS)))
        self.tmux.run("send-keys", "-t", self.tmux_name(sid), *keys)
        self._answered[sid] = (time.time(), time.monotonic())

    def restart(self, sid: str) -> dict:
        """Starts the tool again in the same session (fresh conversation); recreates the tmux session if it is gone."""
        self._revived.pop(sid, None)   # started again by the owner: no longer « brought back by » a session
        self._clear_stop(sid)
        d = self.get(sid)
        need_program(d["tool"])
        values = self.secretgate.fetch(sid, d["name"], d["secrets"])   # Loop 008: refused here, nothing changed
        cmd = self._with_secrets(sid, self.command_for(d), values)
        try:
            os.remove(os.path.join(self.home, "state", sid + ".json"))
        except OSError:
            pass
        if d["state"] == "missing":
            self.tmux.new_session(d["tmux"], d["cwd"], cmd, env=self.session_env(sid))
        else:
            self.tmux.respawn(d["tmux"], d["cwd"], cmd, path=session_path())
        return self.get(sid)

    def stop(self, sid: str, reason: str = "", descendants: str = "leave") -> dict:
        """The owner's stop. Loop 004: recorded like a stop through MCP (by « owner »). descendants: leave (the sessions
        under it keep running, as before), refuse, or cascade (they are stopped first, each recorded)."""
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        if descendants not in ("leave", "refuse", "cascade"):
            raise ValueError("descendants: leave, refuse or cascade")
        if descendants == "leave":
            if self._running(sid):
                self._stop_recorded(sid, "owner", "owner", self._reason(reason))
            else:
                self.tmux.kill(self.tmux_name(sid))   # an ended program: its pane goes, as before
        else:
            self._stop_family(sid, rec, "owner", "owner", self._reason(reason), descendants)
        return self.get(sid)

    def remove(self, sid: str) -> None:
        self.tokens.revoke(sid)   # its key stops working at once
        self._memory_revoke(sid)   # Loop 005: and its access to the memory
        self.tmux.kill(self.tmux_name(sid))
        self.store.delete(sid)
        shutil.rmtree(os.path.join(self.home, "sessions", sid), ignore_errors=True)
        try:
            os.remove(os.path.join(self.home, "state", sid + ".json"))
        except OSError:
            pass

    # ---------------------------------------------------------------- Loop 004: clients from outside (an assistant through a tunnel)
    # Carried from agent-manager-gd's engine/sessions.py at a268bea (client_view, client_screen, client_text,
    # client_start, client_owns, client_reaches, stoppable_by, _stop_recorded, stop_by, _stopped_info, _clear_stop),
    # cut: no loans, no experts, no Second Brain, no repositories (« places » instead), no cloud machines.
    CLIENT_BRIEF = ("id", "name", "tool", "grp", "state", "activity", "message", "level", "model", "branch", "client", "parent", "stopped", "memory",
                    "repo")

    def known_secret_hashes(self) -> set:
        """SHA-256 of the secrets this engine knows: its own token, the sessions' tokens, the clients' tokens, the
        memory's tokens (Loop 005). What a
        client reads is masked with them (never kept in clear)."""
        known = self.tokens.digests() | self.mcp_clients.digests() | self.secretgate.digests   # Loop 008: values given
        try:
            with open(os.path.join(self.home, "runtime", "api_token"), encoding="utf-8") as f:
                known.add(_sha(f.read().strip()))
        except OSError:
            pass
        # Loop 005: the sessions' memory tokens and the archivist's owner token
        folder = os.path.join(self.home, "memory")
        files = [os.path.join(folder, f) for f in (os.listdir(folder) if os.path.isdir(folder) else []) if f.endswith(".token")]
        for path in files + ([self.memory.token_file] if self.memory else []):
            try:
                with open(path, encoding="utf-8") as f:
                    value = f.read().strip()
            except OSError:
                continue
            if value:
                known.add(_sha(value))
        return known

    def client_view(self, s: dict) -> dict:
        known = self.known_secret_hashes()
        out = {k: s.get(k) for k in self.CLIENT_BRIEF}
        out["message"] = mask(str(out.get("message") or ""), known)
        if out.get("stopped"):
            st = dict(out["stopped"])
            st["final"] = {**st.get("final", {}), "message": mask(str(st.get("final", {}).get("message") or ""), known)}
            st["reason"] = mask(str(st.get("reason") or ""), known)
            out["stopped"] = st
        return out

    def client_screen(self, sid: str, lines: int = 40) -> str:
        # the blank rows under the last line are left out: an assistant reads the text, not the terminal's height
        return mask(self.preview(sid, max(5, min(200, int(lines)))).rstrip(), self.known_secret_hashes())

    @staticmethod
    def client_text(text: str) -> str:
        """What a client may type: plain text only. No control characters (an escape sequence presses keys: modes,
        approvals), no slash command, no « ! » line (Claude Code runs it in a shell without asking)."""
        text = "".join(c for c in str(text or "") if c in "\n\t" or (ord(c) >= 32 and ord(c) != 127 and not 0x80 <= ord(c) < 0xA0))
        text = text.strip()
        if not text:
            raise ValueError("an empty message")
        if len(text) > 4000:   # the engine's own limit for a first message (create)
            raise ValueError("a message of at most 4000 characters")
        if text.startswith("/"):
            raise ValueError("no slash command from a client: write what to do in words")
        if any(line.lstrip().startswith("!") for line in text.splitlines()):
            raise ValueError("no line starting with « ! » (a shell command): write what to do in words")
        return text

    def _running(self, sid: str) -> bool:
        t = self.tmux.sessions().get(self.tmux_name(sid))
        return t is not None and not t.pane_dead

    def client_running(self, cid: str) -> list[dict]:
        """The sessions a client started, and those started under them, whose program runs now."""
        live = self.tmux.sessions()
        rows = self.store.all()
        mine = {r["id"] for r in rows if r.get("client") == cid}
        return [r for r in rows if (r["id"] in mine or self._ancestors(r["id"]) & mine)
                and (t := live.get(self.tmux_name(r["id"]))) is not None and not t.pane_dead]

    def check_client_limit(self, cid: str) -> None:
        limit = int(self.client_max_running or 0)
        if limit <= 0:
            return
        running = self.client_running(cid)
        if len(running) >= limit:
            raise ValueError(f"already {len(running)} sessions of this client running (the limit is {limit}, "
                             "the owner's setting MANAGER_CLIENT_MAX_RUNNING): stop one (stop_session) or wait for one to finish")

    @staticmethod
    def client_places(client: dict) -> dict:
        return {place_name(p): p for p in client.get("places") or []}

    @staticmethod
    def runs_as_root() -> bool:
        return hasattr(os, "geteuid") and os.geteuid() == 0

    def client_applies(self, client: dict) -> dict:
        """Loop 007 (finding M13): everything that applies to a client's sessions, in one answer, the same in the
        owner's API and in my_profile. Never a path, never a token."""
        p, cap = client.get("profile") or {}, client["cap"]
        levels = [lv for lv in self.mcp_clients.caps() if level_rank(lv) <= level_rank(cap)]
        access = p.get("access") if p.get("access") in ACCESS else "contained"
        out = {"level": client["level"], "cap": cap, "full_allowed_here": bool(self.mcp_clients.allow_full),
               "levels": levels, "default_level": p.get("level") or cap,
               "access": {"default": access, "allowed": ACCESS[ACCESS.index(access):]},
               "sandbox": {"always": bool(p.get("sandbox")), "available": self.native_sandbox()["available"]},
               "remote_control": bool(p.get("remote")), "provision": bool(p.get("provision")),
               "limits": {"running": int(self.client_max_running or 0), "running_now": len(self.client_running(client["id"])),
                          "children_under_one_session": MAX_RUNNING_CHILDREN, "depth": MAX_DEPTH},
               "git": {"push": bool(self.client_git), "merge_and_rebase": bool(self.client_git),
                       "set_by": "the engine's MANAGER_CLIENT_GIT; the owner may change one session (POST /sessions/<id>/permissions)",
                       "how": self.GIT_HOW, "publishing": self.PUBLISHING},
               "places": sorted(self.client_places(client)), "repos": [r["name"] for r in self.client_repos(client)],
               "secrets": list(p.get("secrets") or []),   # Loop 008: names only; start_session asks among them
               "tools": list(tools.AGENTS)}
        notes = [client["cap_note"]] if client.get("cap_note") else []
        if "full" in levels and self.runs_as_root():
            notes.append("the engine runs as root: Claude Code refuses full there, so a Claude Code session gets auto")
        if access == "contained":   # Loop 010, finding M31
            notes.append(self.CONTAINED_ASKS)
        if out["sandbox"]["always"] and not out["sandbox"]["available"]:
            notes.append("its profile asks the sandbox, which cannot start here: every start is refused until it can")
        out["notes"] = notes
        return out

    def client_profile(self, client: dict) -> dict:
        """What a client is told about itself (my_profile): never a path, never a token."""
        return {"id": client["id"], "name": client["name"], "level": client["level"], "cap": client["cap"],
                "profile": client["profile"], "places": sorted(self.client_places(client)),
                "limits": {"running": int(self.client_max_running or 0), "running_now": len(self.client_running(client["id"])),
                           "children_under_one_session": MAX_RUNNING_CHILDREN, "depth": MAX_DEPTH},
                "git": {"push_and_merge": bool(self.client_git), "how": self.GIT_HOW, "publishing": self.PUBLISHING},
                "repos": [r["name"] for r in self.client_repos(client)],
                "provision": self.provisioner.capability(client), "applies": self.client_applies(client)}

    # ---------------------------------------------------------------- Loop 006: a client's repositories
    def client_repos(self, client: dict) -> list[dict]:
        """The connected repositories the owner ticked for this client (ids it does not know are ignored)."""
        ticked = set(client.get("repos") or [])
        return [r for r in self.repos.all() if r["id"] in ticked]

    def client_repo(self, client: dict, what: str) -> dict:
        r = next((x for x in self.client_repos(client) if what in (x["id"], x["name"])), None)
        if not r:
            raise PermissionError(f"« {what} » is not one of your repositories (list_repos)")
        return self.repos.get(r["id"])

    @staticmethod
    def _repo_view(r: dict) -> dict:
        """A repository as a client reads it: no path, no key; its public key's fingerprint only."""
        out = {k: r.get(k) for k in ("id", "name", "url", "host_kind", "status", "message", "fingerprint", "cloned")}
        f = r.get("folder") or {}
        if f.get("git"):
            out["folder"] = {k: f.get(k) for k in ("branch", "upstream", "ahead", "behind", "changed", "origin_state")}
        return out

    def client_list_repos(self, client: dict) -> dict:
        return {"repos": [self._repo_view(r) for r in self.client_repos(client)],
                "provision": self.provisioner.capability(client),
                "provisions": self.provisioner.all(client)}

    def client_repo_status(self, client: dict, what: str) -> dict:
        """A provisioning of this client (its steps), or one of its repositories with its branches."""
        try:
            return {"provision": self.provisioner.find(client, what)}
        except KeyError:
            pass
        r = self.client_repo(client, what)
        br = self.repos.branches(r["id"])
        for b in [br.get("base") or {}] + list(br.get("branches") or []):
            b.pop("worktree", None)   # a folder path: not for a client
        from . import review
        out = {"repo": self._repo_view(r), "branches": br, "git": {"how": self.GIT_HOW}}
        if r.get("cloned") and os.path.isdir(r.get("local_path") or ""):
            out["git"]["identity"] = review.identity(r["local_path"])
            if not out["git"]["identity"]:
                out["git"]["note"] = "no git identity in its clone (user.name, user.email): a commit fails until the owner sets one"
        return out

    def client_start(self, client: dict, a: dict) -> dict:
        """A session started by a drive client: Claude Code or Codex, in one of its places, at most its cap. Its profile
        gives the defaults and the ceiling; a call may narrow it, never widen it. The answer says what the session
        really got, and what was lowered."""
        if client["level"] != "drive":
            raise PermissionError("this client may only read (level read): the owner raises it to drive")
        tool = str(a.get("tool") or "claude")
        if not tools.is_agent(tool):
            raise ValueError("a client starts a coding tool (" + ", ".join(tools.AGENTS) + "), never a shell")
        if any(k in a for k in ("cwd", "path", "folder")):
            raise PermissionError("no folder from a client: name one of your places (my_profile lists them)")
        places = self.client_places(client)
        repo_rec = None
        if a.get("repo"):   # Loop 006: one of the repositories ticked for it, in its clone
            if a.get("place"):
                raise ValueError("a place or a repository, not both")
            repo_rec = self.client_repo(client, str(a["repo"]))
            if not repo_rec["cloned"]:
                raise ValueError(f"{repo_rec['name']} is not cloned yet: the owner clones it")
            place = "repo:" + repo_rec["name"]
            places = {place: repo_rec["local_path"]}
        else:
            if not places:
                raise PermissionError("the owner has named no place for this client yet: they add one to its card")
            place = str(a.get("place") or "")
            if not place and len(places) == 1:
                place = next(iter(places))
            if place not in places:
                raise PermissionError(f"« {place} » is not one of your places: " + ", ".join(sorted(places)) + " (my_profile)")
        name = str(a.get("name") or "").strip()
        if not name:
            raise ValueError("a name for the session")
        p = client.get("profile") or {}
        notes = []
        level = str(a.get("level") or p.get("level") or client["cap"])
        if level not in self.mcp_clients.caps() or level_rank(level) > level_rank(client["cap"]):
            notes.append(f"level « {level} » asked: « {client['cap']} » given (your cap)")
            level = client["cap"]
        if level == "full" and tool == "claude" and self.runs_as_root():   # Loop 007: Claude Code refuses it as root
            notes.append("level « full »: the engine runs as root, where Claude Code refuses it; « auto » given")
            level = "auto"
        # Loop 007: its file access and the operating system's sandbox, never less than its profile
        floor = p.get("access") if p.get("access") in ACCESS else "contained"
        access = str(a.get("access") or floor)
        if access not in ACCESS:
            raise ValueError("access: " + ", ".join(ACCESS))
        if ACCESS.index(access) < ACCESS.index(floor):
            notes.append(f"access « {access} » asked: « {floor} » given (your profile)")
            access = floor
        # Loop 008: secrets only among the names its profile holds, and only those the call asks for
        asked = a.get("secrets") or []
        if not isinstance(asked, list):
            raise ValueError("secrets: a list of names (my_profile: applies.secrets)")
        allowed = set(p.get("secrets") or [])
        refused = [str(n) for n in asked if n not in allowed]
        if refused:
            raise PermissionError("not among the secrets the owner allows you: " + ", ".join(refused[:8]) +
                                  " (my_profile: applies.secrets)")
        sandbox = bool(p.get("sandbox")) or bool(a.get("sandbox"))
        if a.get("sandbox") is False and p.get("sandbox"):
            notes.append("sandbox: your profile always has it")
        if sandbox and not tools.can(tool, tools.OS_SANDBOX):
            raise ValueError("the sandbox is Claude Code's own: start claude (your profile asks it)" if p.get("sandbox")
                             else "the sandbox is Claude Code's own: Codex has its own, drop sandbox")
        if sandbox:
            self.os_sandbox_for(True)   # refused here, before anything is made, when it cannot start
        remote = bool(p.get("remote", False)) and bool(a.get("remote", True))
        if a.get("remote") and not p.get("remote", False):
            notes.append("remote: Remote Control is not on for this client (the owner turns it on in its profile)")
        if remote and not tools.can(tool, tools.REMOTE):
            remote = False
        first = self.client_text(a["prompt"]) if str(a.get("prompt") or "").strip() else ""
        with self._client_lock:
            self.check_client_limit(client["id"])
            rec = self.create(name[:60], tool, places[place], grp=str(a.get("group") or client["name"])[:40],
                              worktree=bool(a.get("worktree", False)), remote=remote, level=level,
                              model=str(a.get("model") or ""), first=first, client=client["id"],
                              repo=repo_rec["id"] if repo_rec else "", access=access, os_sandbox=sandbox,
                              secrets=list(asked))
        return {**self.client_view(self.get(rec["id"])),
                "profile": {"level": level, "remote": remote, "place": place, "access": access, "sandbox": sandbox,
                            "secrets": list(asked)},
                "notes": notes + self.start_notes(rec["id"])}

    def client_owns(self, client: dict, sid: str) -> dict:
        """Where a client may write: a session it started."""
        s = self.get(sid)
        if client["level"] == "drive" and s.get("client") == client["id"]:
            return s
        if client["level"] != "drive":
            raise PermissionError("this client may only read (level read): the owner raises it to drive")
        raise PermissionError("you may only write to sessions you started (start_session)")

    def _ancestors(self, sid: str) -> set:
        out, seen = set(), set()
        cur = (self.store.get(sid) or {}).get("parent", "")
        while cur and cur not in seen:
            seen.add(cur)
            out.add(cur)
            cur = (self.store.get(cur) or {}).get("parent", "")
        return out

    def client_reaches(self, client: dict, sid: str) -> bool:
        """A session the client started, or one started under it (its descendants)."""
        mine = {r["id"] for r in self.store.all() if r.get("client") == client["id"]}
        return sid in mine or bool(self._ancestors(sid) & mine)

    # ---------------------------------------------------------------- Loop 010: what a session did (M24, reading only)
    CHANGES_MAX_FILES = 300
    DIFF_DEFAULT_LINES = 400
    DIFF_MAX_LINES = 2000

    def _readable(self, client: dict, sid: str) -> dict:
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        if not self.client_reaches(client, sid):
            raise PermissionError("you may read what a session did only for sessions you started and the sessions "
                                  "they started; the owner reads the others")
        return rec

    def client_changes(self, client: dict, sid: str) -> dict:
        """What a session of this client did since its start: its last summary (or its last message), its commits, the
        files changed with their counts. Masked like a screen; no path; nothing in the folder is changed."""
        from . import review
        rec = self._readable(client, sid)
        d = self.get(sid)
        known = self.known_secret_hashes()
        summ = self.store.summaries(sid=sid)
        out = {"id": sid, "name": rec["name"], "state": d["state"], "activity": d["activity"],
               "summary": {"text": mask(summ[0]["text"][:4000], known), "written": summ[0]["created"]} if summ else None,
               "last_message": mask(str(d.get("message") or ""), known)}
        cwd = rec["cwd"]
        if not os.path.isdir(cwd) or not review.is_repo(cwd):
            return {**out, "git": False, "note": "its folder is not a git repository: nothing to compare"}
        start = rec.get("start_commit") or ""
        diff = review.diff(cwd, "session", review.since_base(cwd, start))
        files = [{k: f.get(k) for k in ("path", "old_path", "status", "additions", "deletions", "binary")}
                 for f in diff["files"]]
        for f in files:
            f["path"], f["old_path"] = mask(f["path"], known), mask(f["old_path"] or "", known)
            if not f["old_path"]:
                f.pop("old_path")
        commits = [{**c, "subject": mask(c["subject"], known)} for c in review.commits_since(cwd, start)]
        status = review.git(cwd, "status", "--porcelain", check=False)
        return {**out, "git": True, "branch": self._read_branch(cwd),   # read now: the cached one may predate a first commit
                "since": start[:12] or "its folder had no commit when it started",
                "commits": commits, "uncommitted": len([x for x in status.splitlines() if x.strip()]),
                "files": files[:self.CHANGES_MAX_FILES], "files_left_out": max(0, len(files) - self.CHANGES_MAX_FILES),
                "additions": diff.get("additions", 0), "deletions": diff.get("deletions", 0),
                "next": "session_diff gives the changes themselves, one file or all, cut where you ask"}

    def client_diff(self, client: dict, sid: str, path: str = "", max_lines: int = 0) -> dict:
        """The changes since a session's start as unified text, one file or all, cut after max_lines lines (400 by
        default, 2000 at most). Masked like a screen."""
        from . import review
        rec = self._readable(client, sid)
        cwd = rec["cwd"]
        if not os.path.isdir(cwd) or not review.is_repo(cwd):
            raise ValueError("its folder is not a git repository: nothing to compare")
        n = int(max_lines or self.DIFF_DEFAULT_LINES)
        if not 20 <= n <= self.DIFF_MAX_LINES:
            raise ValueError(f"max_lines: from 20 to {self.DIFF_MAX_LINES}")
        files = review.diff(cwd, "session", review.since_base(cwd, rec.get("start_commit") or ""))["files"]
        if path:
            files = [f for f in files if path in (f["path"], f.get("old_path"))]
            if not files:
                raise ValueError(f"no change in « {path[:200]} » since its start (session_changes lists the files)")
        text, shown, rest, cut = review.render(files, n)
        known = self.known_secret_hashes()
        return {"id": sid, "text": mask(text, known), "files": [mask(x, known) for x in shown],
                "files_not_shown": [mask(x, known) for x in rest], "cut": cut, "max_lines": n}

    # ---------------------------------------------------------------- Loop 010: the tool's trust (M32)
    def engine_made(self, cwd: str, wt: str = "", base: str = "") -> bool:
        """A clone a provisioning made in a root of the owner's policy, or a worktree the engine has just made beside
        one. Nothing else: a folder the owner chose stays his to trust."""
        roots = [os.path.realpath(r) for r in self.provisioner.policy()["roots"]]
        clone = os.path.realpath(base if wt else cwd)
        if not any(os.path.dirname(clone) == r for r in roots) or not self.provisioner.made_clone(clone):
            return False
        return (not wt) or os.path.realpath(cwd) == os.path.realpath(wt)

    def record_trust(self, cwd: str, wt: str = "", base: str = "") -> str:
        """Claude Code asks whether to trust each new git repository, a clone or a worktree under a trusted folder too.
        For a folder the engine made itself, the documented key is written in that folder's entry of the tool's state
        file, and nothing else: no file is made, an unreadable one is left alone. What was done, in a few words."""
        if not self.trust_file:
            return "off"
        if not self.engine_made(cwd, wt, base):
            return "not a folder the engine made"
        folder = os.path.realpath(cwd)
        try:
            with open(self.trust_file, encoding="utf-8") as f:
                data = json.load(f)
            projects = data.get("projects") if isinstance(data, dict) else None
            if projects is None and isinstance(data, dict):
                projects = data["projects"] = {}
            if not isinstance(projects, dict):
                return "the tool's state file is not as expected: left alone"
        except FileNotFoundError:
            return "the tool has no state file yet: left alone"
        except (OSError, ValueError):
            return "the tool's state file could not be read: left alone"
        entry = projects.get(folder)
        if isinstance(entry, dict) and entry.get("hasTrustDialogAccepted") is True:
            return "trusted already"
        if entry is not None and not isinstance(entry, dict):
            return "the tool's state file is not as expected: left alone"
        projects[folder] = {**(entry or {}), "hasTrustDialogAccepted": True}
        tmp = f"{self.trust_file}.manager-{os.getpid()}"
        try:
            mode = os.stat(self.trust_file).st_mode & 0o777
            with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.trust_file)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            return "the tool's state file could not be written: left alone"
        return "recorded as trusted"

    # ---------------------------------------------------------------- Loop 010: what a session is told (M28, M29, M31)
    GIT_HOW = ("git in a repository's folder uses that repository's own key and GitHub's host keys, given to git alone "
               "(GIT_SSH_COMMAND): git fetch, pull and push work there. A bare « ssh -T git@github.com » uses neither and "
               "says the host is unknown: that proves nothing about git")
    PUBLISHING = ("no tool of yours pushes, merges, tags or opens a pull request: a session of yours does it from its "
                  "clone, when its push right allows it (git in my_profile)")
    CONTAINED_ASKS = ("« contained » keeps a Claude Code session's reads in its folder; the tool then asks the person "
                      "before a shell command it cannot read through, at every level, full too: the session may stop on "
                      "a question (wait_for_session shows approval) until the owner answers it")

    def start_notes(self, sid: str) -> list[str]:
        """What a caller is told when its session starts: how git reaches the repository, who commits, its push right,
        whether contained may stop it on a question."""
        from . import review
        d = self.get(sid)
        notes = []
        if d.get("repo_id") and d.get("repo"):
            notes.append(self.GIT_HOW)
        if os.path.isdir(d["cwd"]) and review.is_repo(d["cwd"]):
            if not review.identity(d["cwd"]):
                notes.append("git has no identity here (user.name, user.email): a commit fails until the owner sets "
                             "one for the agents' user; the session should not invent one")
            if not d["git_rights"]["push"]:
                notes.append("this session may not push (the owner's MANAGER_CLIENT_GIT, or his setting for it)")
        if d["tool"] == "claude" and d.get("access") == "contained":
            notes.append(self.CONTAINED_ASKS)
        notes += d["not_applied"]   # Loop 011
        if d["tool"] == "gemini":   # Loop 012
            if not self._made_and_trusted(d):
                notes.append("Gemini CLI asks whether to trust a folder it has not seen, and starts no program of its MCP servers before")
            if not set(gemini.KEY_VARS) & (set(d["secrets"]) | set(os.environ)):
                notes.append("no key is named for it (GEMINI_API_KEY among its secrets): it opens on its sign-in question")
        trust = self._trusted.get(sid)
        if trust and trust not in ("off", "not a folder the engine made"):
            notes.append("the tool's trust for this folder: " + trust)
        return notes

    def stoppable_by(self, sid: str, by: str = "", client: dict | None = None, mode: str = "stop") -> dict:
        """The session, when `by` (a session of manager) or `client` (from outside) may stop or interrupt it: an agent,
        its descendants; a client, the sessions it started and theirs. Otherwise why not."""
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        if client is None and not by:
            raise PermissionError("only a session of manager, or a client the owner made, may stop a session")
        if by and not self.store.get(by):
            raise PermissionError("only a session of manager may stop a session")
        if by and by == sid:
            raise PermissionError("a session does not stop itself: end your turn instead")
        if rec.get("archived"):
            raise PermissionError("this session is archived: the owner put it away")
        if rec.get("role") == "orchestrator":
            raise PermissionError("the orchestrator is the owner's: only the owner stops it")
        if client is not None:
            if client["level"] != "drive":
                raise PermissionError("this client may only read (level read): the owner raises it to drive")
            if not self.client_reaches(client, sid):
                raise PermissionError("you may only stop sessions you started and the sessions they started; "
                                      "the owner stops the others")
        elif by not in self._ancestors(sid):
            raise PermissionError("you may only stop sessions you started (and the sessions they started); "
                                  "the owner stops the others")
        return rec

    @staticmethod
    def _reason(text: str) -> str:
        text = "".join(c for c in str(text or "") if c == " " or (ord(c) >= 32 and ord(c) != 127)).strip()
        return text[:300]

    def _stop_recorded(self, sid: str, by: str, by_name: str, reason: str) -> dict:
        """Ends the session's terminal after writing down what it was doing (masked: what a client may read)."""
        d = self.get(sid)
        known = self.known_secret_hashes()
        screen = "\n".join(self._screen_tail(sid).rstrip("\n").splitlines()[-30:])
        final = {"activity": d.get("activity", ""), "message": mask(str(d.get("message") or ""), known),
                 "conversation": self.last_conversation(sid) or str(d.get("conversation") or ""),
                 "pending_approval": d.get("activity") == "approval", "screen": mask(screen, known)}
        self.tmux.kill(self.tmux_name(sid))   # tmux hangs up: the agent ends, its conversation is already on disk
        at = time.time()
        self.store.update(sid, stopped_at=at, stopped_by=by, stopped_by_name=by_name, stop_reason=reason,
                          final_state=json.dumps(final, ensure_ascii=False))
        self._log(sid, {"by": by, "stopped": reason or "(no reason given)"})
        return {"id": sid, "name": d["name"], "at": at, "by_name": by_name, "reason": reason, "final": final}

    def _stop_family(self, sid: str, rec: dict, who: str, who_name: str, reason: str, descendants: str) -> dict:
        if descendants not in ("refuse", "cascade"):
            raise ValueError("descendants: refuse or cascade")
        under = [d for d in self.descendants(sid) if self._running(d["id"])]
        if under and descendants != "cascade":
            raise ValueError("sessions still run under it: " + ", ".join(f"« {d['name']} » ({d['id']})" for d in under)
                             + ". Stop them first, or ask again with descendants: cascade")
        if not under and not self._running(sid):
            raise ValueError("this session has already ended (restart_session brings it back)")
        order = sorted(under, key=lambda d: -self.depth_of(d["id"])) + ([rec] if self._running(sid) else [])
        return {"stopped": [self._stop_recorded(d["id"], who, who_name, reason) for d in order],
                "note": "ended, nothing deleted: resume or restart_session brings each one back on its conversation"}

    def stop_by(self, sid: str, mode: str = "stop", reason: str = "", descendants: str = "refuse",
                by: str = "", client: dict | None = None) -> dict:
        """stop_session (MCP). interrupt: Escape (Ctrl-C in a shell), the session keeps running. stop: its terminal
        ends, what it was doing is kept, resume brings it back on its conversation. A session with sessions still
        running under it is not stopped, unless descendants is « cascade »: then the deepest go first, each kept."""
        rec = self.stoppable_by(sid, by, client, mode)
        if by:
            who, who_name = by, str((self.store.get(by) or {}).get("name", ""))
        else:
            assert client is not None
            who, who_name = "client:" + client["id"], str(client["name"])
        reason = self._reason(reason)
        if mode == "interrupt":
            if not self._running(sid):
                raise ValueError("this session is not running")
            self.tmux.run("send-keys", "-t", self.tmux_name(sid), "C-c" if rec["tool"] == "shell" else "Escape")
            self._log(sid, {"by": who, "interrupted": reason or "(no reason given)"})
            return {"interrupted": sid, "name": rec["name"], "note": "its current turn is interrupted; it keeps running"}
        if mode != "stop":
            raise ValueError("mode: interrupt or stop")
        return self._stop_family(sid, rec, who, who_name, reason, descendants)

    @staticmethod
    def _stopped_info(rec: dict, state: str) -> dict | None:
        """Who stopped it, when and why, while it has not started again."""
        if not rec.get("stopped_at") or state == "running":
            return None
        try:
            final = json.loads(rec.get("final_state") or "{}")
        except ValueError:
            final = {}
        final.pop("screen", None)
        return {"by": rec.get("stopped_by", ""), "by_name": rec.get("stopped_by_name", ""), "at": rec["stopped_at"],
                "reason": rec.get("stop_reason", ""), "final": final}

    def final_state(self, sid: str) -> dict:
        rec = self.store.get(sid)
        if not rec:
            raise KeyError(sid)
        try:
            return json.loads(rec.get("final_state") or "{}")
        except ValueError:
            return {}

    def _clear_stop(self, sid: str) -> None:
        if (self.store.get(sid) or {}).get("stopped_at"):
            self.store.update(sid, stopped_at=0, stopped_by="", stopped_by_name="", stop_reason="", final_state="")

    # ---------------------------------------------------------------- history, resume, fork (Loop 5)
    def last_conversation(self, sid: str) -> str:
        snap = self._snap()
        if snap and sid in snap["recs"]:
            return snap["convs"].get(sid, "")
        convs = self.store.conversations(sid)
        return convs[0]["conversation"] if convs else ""

    def _launch(self, d: dict, cmd: list[str]) -> None:
        need_program(d["tool"])
        values = self.secretgate.fetch(d["id"], d["name"], d["secrets"])   # Loop 008: refused here, nothing changed
        cmd = self._with_secrets(d["id"], cmd, values)
        try:
            os.remove(os.path.join(self.home, "state", d["id"] + ".json"))
        except OSError:
            pass
        if d["state"] in ("missing", "archived") or d["tmux"] not in self.tmux.sessions():
            self.tmux.new_session(d["tmux"], d["cwd"], cmd, env=self.session_env(d["id"]))
        else:
            self.tmux.respawn(d["tmux"], d["cwd"], cmd, path=session_path())

    def resume(self, sid: str, conversation: str = "") -> dict:
        """Starts the session again on its own conversation (the latest one unless told), so no context is lost."""
        self._revived.pop(sid, None)
        self._clear_stop(sid)
        d = self.get(sid)
        if d["tool"] == "shell":
            return self.restart(sid)
        conv = conversation or self.last_conversation(sid)
        if conversation and conversation not in [c["conversation"] for c in self.store.conversations(sid)]:
            raise ValueError("not a conversation of this session")
        if d.get("archived"):
            self.store.update(sid, archived=0, archived_at=0)
            d = self.get(sid)
        self._launch(d, self.command_for(d, "resume", conv))
        return self.get(sid)

    def revive(self, sid: str, by: str, fresh: bool = False) -> dict:
        """restart_session (MCP): another session brings back one that has ended, any session, the owner's too.
        The owner keeps control: only a session that has ended or is gone is started again, never one that runs
        (its work is never cut); an archived one stays archived (the owner put it away); a session of manager
        asks, never a tool from outside; and the session shows who brought it back, and when.
        It starts again on its own conversation (no context lost), or a fresh one when asked."""
        caller = self.store.get(by) if by else None
        if not caller:
            raise ValueError("only a session of manager can bring a session back")
        if by == sid:
            raise ValueError("a session cannot bring itself back")
        d = self.get(sid)
        if d["state"] == "archived":
            raise ValueError("this session is archived: the owner put it away, only the owner brings it back")
        if d["state"] == "running":
            raise ValueError("this session is running: it is never stopped nor restarted by another session, only by the owner")
        out = self.restart(sid) if fresh or d["tool"] == "shell" else self.resume(sid)
        self._revived[sid] = {"by": by, "by_name": caller.get("name", ""), "at": time.time(), "fresh": bool(fresh or d["tool"] == "shell")}
        return {**out, "revived": self._revived[sid]}

    def fork(self, sid: str, name: str = "", conversation: str = "") -> dict:
        """A new session continuing a copy of this session's conversation (same tool, folder and group)."""
        d = self.get(sid)
        if d["tool"] == "shell":
            raise ValueError("a shell has no conversation to fork")
        if not tools.can(d["tool"], tools.FORK):   # before any record is made
            raise ValueError(f"{TOOLS[d['tool']]['label']} cannot continue a copy of a conversation")
        conv = conversation or self.last_conversation(sid)
        if not conv and tools.can(d["tool"], tools.CHOSEN_ID):
            raise ValueError("no conversation recorded yet for this session")
        rec = self.store.add((name or d["name"] + " (fork)").strip()[:60], d["tool"], d["cwd"], d["grp"], parent=sid)
        if (self.store.get(sid) or {}).get("memory") == "off":   # Loop 005: a fork follows the session it copies
            self.store.update(rec["id"], memory="off")
            rec = self.store.get(rec["id"])
        self.tmux.new_session(self.tmux_name(rec["id"]), rec["cwd"], self.command_for(rec, "fork", conv),
                              env=self.session_env(rec["id"]))
        return self.get(rec["id"])

    # ---------------------------------------------------------------- wrap up (Loop 7)
    _wrapping: dict = {}   # session id -> (start time, summary path, archive afterwards)

    def wrap_up(self, sid: str, archive: bool = True) -> dict:
        """Asks the agent to write its own summary; when it is done, the summary is kept with the session (History)
        and the session is archived."""
        d = self.get(sid)
        if d["tool"] == "shell":
            raise ValueError("a shell has no conversation to summarise")
        if d["state"] != "running":
            raise ValueError("start the session first (Resume), then wrap it up")
        folder = os.path.join(self.home, "sessions", sid)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, time.strftime("summary-%Y%m%d-%H%M%S.md"))
        self._wrapping[sid] = ((time.time(), time.monotonic()), path, archive)
        self._type(sid, WRAPUP_PROMPT.format(path=path))
        return {**self.get(sid), "summary_path": path}

    def check_wrapups(self) -> list[str]:
        """Called regularly: a wrap-up is finished when the summary file exists and the agent is no longer working."""
        finished = []
        for sid, (start, path, archive) in list(self._wrapping.items()):
            rec = self.store.get(sid)
            if not rec:
                self._wrapping.pop(sid, None)
                continue
            hs = self.hook_state(sid)
            settled = hs.get("state") in ("done", "waiting", "idle") and _after(start, hs, 1.0, hook_first=True)
            waited = time.monotonic() - start[1]
            if os.path.exists(path) and (settled or waited > 900):
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read().strip()[:20000]
                self.store.add_summary(sid, self.last_conversation(sid), rec["cwd"], path, text)
                self._wrapping.pop(sid, None)
                if archive:
                    self.archive(sid)
                finished.append(sid)
            elif waited > 1800:  # gave up: the session stays as it is
                self._wrapping.pop(sid, None)
        return finished

    def archive(self, sid: str) -> dict:
        """Out of the way but never forgotten: the record and every conversation id stay (History)."""
        self.get(sid)
        self.tokens.revoke(sid)
        self._memory_revoke(sid)   # Loop 005: brought back, it gets a new one
        self.tmux.kill(self.tmux_name(sid))
        self.store.update(sid, archived=1, archived_at=time.time())
        return self.get(sid)

    def history(self, query: str = "") -> list[dict]:
        return [{**r, "tool_label": TOOLS.get(r["tool"], {}).get("label", r["tool"])} for r in self.store.history(query)]

    # ---------------------------------------------------------------- git worktrees (Loop 5C)
    @staticmethod
    def _git(cwd: str, *args: str, check: bool = True) -> str:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=30)
        if check and out.returncode != 0:
            raise ValueError("git " + args[0] + ": " + (out.stderr.strip() or out.stdout.strip())[:300])
        return out.stdout.strip()

    def _add_worktree(self, cwd: str, name: str) -> tuple[str, str]:
        root = self._git(cwd, "rev-parse", "--show-toplevel")
        if not self._git(root, "rev-parse", "--verify", "--quiet", "HEAD", check=False):   # Loop 010, finding M30
            raise ValueError("this repository has no commit yet, and a branch of its own needs one: start the session "
                             "without a worktree, have it make the first commit, then ask for a worktree")
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "session"
        base_path = f"{root}-worktrees/{slug}"
        path, n = base_path, 2
        while os.path.exists(path) or self._git(root, "rev-parse", "--verify", "--quiet", f"am/{os.path.basename(path)}", check=False):
            path, n = f"{base_path}-{n}", n + 1
        self._git(root, "worktree", "add", "-b", f"am/{os.path.basename(path)}", path)
        return path, root

    def worktree_status(self, sid: str) -> dict:
        d = self.get(sid)
        if not d.get("worktree"):
            return {"worktree": ""}
        branch = self._git(d["worktree"], "rev-parse", "--abbrev-ref", "HEAD")
        target = self._git(d["base_repo"], "rev-parse", "--abbrev-ref", "HEAD")
        dirty = self._git(d["worktree"], "status", "--porcelain")
        ahead = int(self._git(d["base_repo"], "rev-list", "--count", f"{target}..{branch}") or 0)
        return {"worktree": d["worktree"], "base_repo": d["base_repo"], "branch": branch, "target": target,
                "uncommitted": len([x for x in dirty.splitlines() if x.strip()]), "commits_ahead": ahead}

    def finish(self, sid: str, merge: bool, delete_branch: bool) -> dict:
        """Ends a worktree session: optionally merges its branch into the repository's current branch, then removes
        the worktree. Refused while changes are uncommitted; a merge that conflicts is undone."""
        st = self.worktree_status(sid)
        if not st["worktree"]:
            raise ValueError("this session has no worktree of its own")
        if st["uncommitted"]:
            raise ValueError(f"{st['uncommitted']} uncommitted change(s) in the worktree: commit or discard them first")
        merged = False
        if merge and st["commits_ahead"]:
            if self._git(st["base_repo"], "status", "--porcelain"):
                raise ValueError("the main checkout has uncommitted changes: merge refused")
            out = subprocess.run(["git", "-C", st["base_repo"], "merge", "--no-edit", st["branch"]], capture_output=True,
                                 text=True, timeout=60)
            if out.returncode != 0:
                subprocess.run(["git", "-C", st["base_repo"], "merge", "--abort"], capture_output=True, timeout=30)
                raise ValueError("the merge conflicts; nothing was changed: " + (out.stdout + out.stderr).strip()[:300])
            merged = True
        self.tmux.kill(self.tmux_name(sid))
        self._git(st["base_repo"], "worktree", "remove", st["worktree"])
        deleted = False
        if delete_branch:
            deleted = subprocess.run(["git", "-C", st["base_repo"], "branch", "-d", st["branch"]], capture_output=True,
                                     timeout=30).returncode == 0  # -d: never deletes unmerged work
        self.store.update(sid, archived=1, archived_at=time.time(), cwd=st["base_repo"], worktree="")
        return {"merged": merged, "branch_deleted": deleted, "branch": st["branch"], "target": st["target"]}

    # ---------------------------------------------------------------- diff review (Loop 8)
    def diff(self, sid: str, mode: str = "uncommitted") -> dict:
        from . import review
        d = self.get(sid)
        if mode not in ("uncommitted", "session", "branch"):
            raise ValueError("mode: uncommitted, session or branch")
        target = ""
        if mode == "branch":
            if not d.get("worktree"):
                raise ValueError("this session has no git branch of its own: use « uncommitted » or « since start »")
            target = self._git(d["base_repo"], "rev-parse", "--abbrev-ref", "HEAD")
        return {**review.diff(d["cwd"], mode, d.get("start_commit", ""), target), "comments": self.store.comments(sid)}

    def send_review(self, sid: str) -> dict:
        from . import review
        d = self.get(sid)
        if d["state"] != "running":
            raise ValueError("the session is not running: Resume it first")
        open_ = [c for c in self.store.comments(sid) if c["status"] == "open"]
        if not open_:
            raise ValueError("no open comment to send")
        self._type(sid, review.compose(open_))
        for c in open_:
            self.store.set_comment(c["id"], status="sent")
        return {"sent": len(open_)}

    def tree(self) -> dict:
        """Groups in order, each with its sessions in order; sessions without a group first."""
        items = self.list()
        groups = [{"name": "", "folded": False, "sessions": [s for s in items if not s["grp"]]}]
        for g in self.store.groups():
            groups.append({"name": g["name"], "folded": bool(g["folded"]), "level": g.get("level", ""), "access": g.get("access", ""),
                           "sessions": [s for s in items if s["grp"] == g["name"]]})
        return {"groups": groups, "limits": self.limits(), "memory": self.memory.describe() if self.memory else {"on": False}}

    def limits(self) -> dict:
        """Finding M9: the limits the engine applies to the sessions agents open, said by the engine itself."""
        return {"children_running_under_one_session": MAX_RUNNING_CHILDREN, "depth": MAX_DEPTH,
                "client_running": self.client_max_running}

    def move(self, sid: str, grp: str, index: int) -> None:
        self.get(sid)
        if grp and not NAME_OK.match(grp):
            raise ValueError("a group name of 1 to 60 characters")
        self.store.move(sid, grp.strip(), index)

    def rename(self, sid: str, name: str) -> dict:
        if not NAME_OK.match(name or ""):
            raise ValueError("a name of 1 to 60 characters")
        self.get(sid)
        self.store.update(sid, name=name.strip())
        return self.get(sid)


def _q(s: str) -> str:
    if s and all(c.isalnum() or c in "-_./=:@%+," for c in s):
        return s
    return "'" + s.replace("'", "'\\''") + "'"
