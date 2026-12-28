"""The coding tools a session can run, each described in one place (Loop 011): its program, how it is installed, its flags
for each level, the home it keeps its sign-in and its logs in, and what the engine cannot hold it to.

A tool is always the program's own screen in a terminal. Adding one is adding a Tool here, its launch line in
sessions.command_for, its events in hook.py and its reader in usage.py: nothing else in the engine names a tool."""

from __future__ import annotations

import glob
import json
import os
import re
from dataclasses import dataclass, field

from . import gemini, opencode
from .config import setting

# What only some tools can be held to. The engine asks « can(tool, …) », never « is it Claude Code ».
DENY_RULES = "deny_rules"  # the engine's refusal rules (keys, tokens, .env) and a session's git rights
OS_SANDBOX = "os_sandbox"  # the tool's own sandbox, switched on by the engine
REMOTE = "remote_control"  # followed from the vendor's app
TRUST_FILE = "trust_file"  # a folder recorded as trusted before the start (Loop 010)
SLASH_FIRST = "slash_first"  # a first message may be a slash command
CHOSEN_ID = "chosen_id"  # the engine chooses the conversation's id
FORK = "fork"  # a new session may continue a copy of a conversation
HOOKS = "hooks"  # its own notices say what it is doing, a permission asked included


# Loop 014: the only word of a caller on a launch line that is not behind a « -- » or an « = ». It never starts with a dash: a
# tool would read « --yolo » as an option. OpenCode names its models « provider/model ».
MODEL_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-\[\]/:@]{0,99}")


@dataclass(frozen=True)
class Tool:
    key: str
    label: str
    command: tuple[str, ...]
    install: str = ""
    flags: dict[str, tuple[str, ...]] = field(default_factory=dict)  # by level
    can: frozenset[str] = frozenset()
    home_var: str = ""  # the variable that moves the tool's home
    home_default: str = ""
    logs: str = ""  # where its logs are, inside its home
    logs_setting: str = ""  # the setting that names them instead
    sign_in_files: tuple[str, ...] = ()  # inside its home: their presence is read, never their content
    sign_in_vars: tuple[str, ...] = ()
    first_option: str = ""  # the option that carries a first message ("": the last word of the command)
    enter_after: float = 0.0  # seconds between a typed text and its Enter, for a tool that takes a quick Enter as a new line

    @property
    def agent(self) -> bool:
        return bool(self.command)


REGISTRY: dict[str, Tool] = {
    t.key: t
    for t in (
        Tool(
            key="claude",
            label="Claude Code",
            command=("claude",),
            install="install it with: curl -fsSL https://claude.ai/install.sh | bash, then run claude once in a terminal to log in",
            flags={
                "ask": ("--permission-mode", "default"),
                "edits": ("--permission-mode", "acceptEdits"),
                "auto": ("--permission-mode", "auto"),
                "full": ("--dangerously-skip-permissions",),
                "config": (),
            },
            can=frozenset({DENY_RULES, OS_SANDBOX, REMOTE, TRUST_FILE, SLASH_FIRST, CHOSEN_ID, FORK, HOOKS}),
            home_var="CLAUDE_CONFIG_DIR",
            home_default="~/.claude",
            logs="projects",
            logs_setting="CLAUDE_DIR",
            sign_in_files=(".credentials.json",),
            sign_in_vars=("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"),
        ),
        Tool(
            key="codex",
            label="Codex",
            command=("codex",),
            install="install it as Codex's own instructions say, then run codex once in a terminal to log in",
            flags={
                "ask": ("-a", "on-request", "-s", "workspace-write"),
                "edits": ("-a", "never", "-s", "workspace-write"),
                "auto": ("-a", "never", "-s", "workspace-write"),
                "full": ("--dangerously-bypass-approvals-and-sandbox",),
                "config": (),
            },
            can=frozenset({FORK}),
            home_var="CODEX_HOME",
            home_default="~/.codex",
            logs="sessions",
            logs_setting="CODEX_DIR",
            sign_in_files=("auth.json",),
        ),
        Tool(
            key="gemini",
            label="Gemini CLI",
            command=("gemini",),
            install="install it with: npm install -g @google/gemini-cli; it signs in with a key given by its name "
            "(GEMINI_API_KEY) or with Vertex AI's variables",
            flags={  # it has no level that judges a command: « auto » is « edits », and only « full » never asks
                "ask": ("--approval-mode", "default"),
                "edits": ("--approval-mode", "auto_edit"),
                "auto": ("--approval-mode", "auto_edit"),
                "full": ("--approval-mode", "yolo"),
                "config": (),
            },
            can=frozenset({DENY_RULES, CHOSEN_ID, HOOKS}),
            home_var="GEMINI_CLI_HOME",
            home_default="~",
            sign_in_vars=gemini.KEY_VARS,
            first_option="--prompt-interactive",
            enter_after=0.15,
        ),
        Tool(
            key="opencode",
            label="OpenCode",
            command=("opencode",),
            install="install it with: npm install -g opencode-ai, then run `opencode` once and sign in to a provider with "
            "/connect, or give the provider's key by its name",
            flags={  # the level is in the settings of each launch (opencode.py); « full » also answers what is still asked
                "ask": (),
                "edits": (),
                "auto": (),
                "full": ("--auto",),
                "config": (),
            },
            can=frozenset({DENY_RULES, CHOSEN_ID, HOOKS}),
            home_var="",
            home_default="~/.local/share/opencode",
            first_option="--prompt",
        ),
        Tool(key="shell", label="Shell", command=()),
    )
}
AGENTS: tuple[str, ...] = tuple(k for k, t in REGISTRY.items() if t.agent)


def is_agent(tool: object) -> bool:
    """A coding tool, not a shell (nor a tool of a record this engine does not know)."""
    return tool in AGENTS


def can(tool: object, what: str) -> bool:
    t = REGISTRY.get(str(tool))
    return t is not None and what in t.can


def labels() -> str:
    """« Claude Code or Codex », for a sentence."""
    names = [REGISTRY[k].label for k in AGENTS]
    return ", ".join(names[:-1]) + " or " + names[-1]


def home(tool: str) -> str:
    """The home the tool is started with: its variable in the engine's environment (the sessions get the same), else its
    own default."""
    t = REGISTRY[tool]
    return os.path.expanduser(os.environ.get(t.home_var, "").strip() or t.home_default)


def logs_dir(tool: str) -> str:
    """Where the tool keeps its logs: the setting when there is one, else inside its home (finding M53)."""
    t = REGISTRY[tool]
    return setting(t.logs_setting)[0] or os.path.join(home(tool), t.logs)


def sign_in(tool: str) -> dict[str, object]:
    """Whether a sign-in is there, from the presence of the tool's own file or of a variable's name. Nothing is opened and
    no value is read: « seen » does not say that the vendor still accepts it."""
    t = REGISTRY[tool]
    if not (t.sign_in_files or t.sign_in_vars):  # a shell; OpenCode, which keeps it inside its database
        return {"seen": None, "how": ""}
    if any(os.path.isfile(os.path.join(home(tool), f)) for f in t.sign_in_files):
        return {"seen": True, "how": "file"}
    if any(name in os.environ for name in t.sign_in_vars):
        return {"seen": True, "how": "variable"}
    return {"seen": False, "how": ""}


def sign_in_paths() -> list[str]:
    """Every file a tool of the registry keeps its sign-in in, there or not (Loop 015): no agent has a reason to open one, its
    own tool's included. The tools themselves are not held by these rules."""
    out = [os.path.join(home(t.key), f) for t in REGISTRY.values() for f in t.sign_in_files]
    return [os.path.abspath(p) for p in out + opencode.sign_in_files()]


# ---------------------------------------------------------------------------------------------- Codex
# Read in Codex's source at the tag of 0.169.0 (docs/run-loop-011.md says where).
CODEX_PROFILE = "manager"
CODEX_QUESTION = re.compile(r"^\s*((?:Would you like to|Do you want to) .+\?|\S.* needs your approval\.)\s*$")
CODEX_FOOTER = re.compile(r"^\s*Press .+ to (?:confirm|submit) or .+ to cancel\s*$")


def codex_question(screen: str) -> str:
    """The question Codex asks, or "": its approval box ends the screen with its own footer, and its title is a line of its
    own above. A word such as « allow » in an answer is not a question (finding M42)."""
    lines = [x.rstrip() for x in screen.splitlines() if x.strip()]
    if not lines or not CODEX_FOOTER.match(lines[-1]):
        return ""
    for line in reversed(lines[:-1]):
        m = CODEX_QUESTION.match(line)
        if m:
            return m.group(1).strip()[:300]
    return ""


def codex_program(program: str) -> tuple[str, bool]:
    """What `contained` lets Codex read of its own install, and whether that is known to be enough. Its sandbox starts the
    same program again inside itself: unreadable there, no command runs at all (seen with the real 0.169.0). The file alone
    is named, never the folder it is kept in, which may be a home. An npm install keeps the program in a package beside its
    launcher: that package. Another script says nothing of the program it starts."""
    path = os.path.realpath(program)
    head, inside, tail = path.partition("/node_modules/")
    if inside:
        return head + inside + tail.split("/")[0], True
    try:
        with open(path, "rb") as f:
            return path, f.read(2) != b"#!"
    except OSError:
        return path, False


def codex_network_levels() -> frozenset[str]:
    """The levels whose sandbox has the network (MANAGER_CODEX_NETWORK, the owner's choice; none by default)."""
    return frozenset(x.strip() for x in setting("CODEX_NETWORK")[0].split(",") if x.strip())


def codex_flags(level: str, access: str, writable: list[str], readable: list[str]) -> list[str]:
    """Codex's options for a level and a file access. « readonly » is its read-only sandbox and « contained » a permission
    profile of this launch (its folder, the system's programs, the temporary folder), at every level, full too."""
    flags = list(REGISTRY["codex"].flags[level])
    approval = ["-a", flags[1]] if flags[:1] == ["-a"] else ["-a", "never"]
    network = level in codex_network_levels()
    if access == "readonly":
        return approval + ["-s", "read-only"]
    if access == "contained":
        files = {'":minimal"': '"read"', '":tmpdir"': '"write"', '":slash_tmp"': '"write"', '":workspace_roots"': '{"."="write"}'}
        files.update({json.dumps(p): '"read"' for p in readable})
        files.update({json.dumps(p): '"write"' for p in writable})
        table = ", ".join(f"{k} = {v}" for k, v in files.items())
        net = "true" if network else "false"
        profile = f"{{ filesystem = {{ {table} }}, network = {{ enabled = {net} }} }}"
        return approval + ["-c", f"permissions.{CODEX_PROFILE}={profile}", "-c", f'default_permissions="{CODEX_PROFILE}"']
    if level != "full":
        for path in writable:
            flags += ["--add-dir", path]
        if network and level != "config":
            flags += ["-c", "sandbox_workspace_write.network_access=true"]
    return flags


def first_message(tool: str, text: str) -> list[str]:
    """A first message as the tool takes it on its command line."""
    option = REGISTRY[tool].first_option
    return [f"{option}={text}"] if option else [text]


def _gemini_not_applied(level: str, access: str) -> list[str]:
    out = [
        "Gemini CLI has no sandbox here: the refusal rules, contained and read only hold its file tools; a shell command can "
        "read and write what the user it runs as can, and a search in an extra folder may show a line of a .env file",
        "it runs with a home of its own: the owner's GEMINI.md is there, his other Gemini settings and extensions are not",
    ]
    if level == "auto":
        out.append("auto is the same as edits for Gemini CLI: it edits alone and asks before a shell command")
    if level == "full":
        out.append("level full: it never asks" + (", except before a shell command (read only)" if access == "readonly" else ""))
    if glob.glob(os.path.join(gemini.SYSTEM_POLICIES, "*.toml")):
        out.append("this machine has an administrator's policies for Gemini CLI: it ignores the engine's refusal rules")
    return out


def _opencode_not_applied(level: str) -> list[str]:
    out = [
        "OpenCode has no sandbox here: the refusal rules, contained and read only hold its file tools and the folders it sees named "
        "in a command; a shell command can still read and write what the user it runs as can, and a search may show a line of a "
        ".env file",
        "each session has a server of its own on a local port, behind a password OpenCode makes: a program of the same user can read "
        "that password and give the session orders, its own shell commands included",
        "the free hosted model OpenCode offers without a sign-in is refused, and with it an OpenCode key typed in the tool: "
        "give that one by its name (OPENCODE_API_KEY), or sign in to another provider",
        "it runs with settings of its own: the owner's opencode.json is read below them and his AGENTS.md is, his OpenCode plugins and agents are not",
    ]
    if level == "auto":
        out.append("auto is the same as edits for OpenCode: it edits alone and asks before a shell command")
    return out


def not_applied(tool: str, level: str, access: str, push: bool) -> list[str]:
    """What the engine asks of a session and cannot hold this tool to, in sentences: kept in the session's record and
    told to who starts it (finding M52)."""
    if tool == "gemini":
        return _gemini_not_applied(level, access)
    if tool == "opencode":
        return _opencode_not_applied(level)
    if tool != "codex":
        return []
    out = [
        "the engine's refusal rules (keys, tokens, .env files) are Claude Code's: Codex does not get them; what holds it is "
        "its own sandbox and the user it runs as"
    ]
    if not push:
        out.append(
            "git push, merge and rebase are not refused to Codex by the engine: this session's git rights are not enforced"
        )
    if level == "full" and access == "open":
        return out + ["level full: Codex runs with no sandbox at all"]
    if level == "config" and access == "open":
        return out + ["level config: the owner's own Codex settings decide"]
    if access != "readonly":
        if level in ("edits", "auto"):
            out.append("edits and auto are the same for Codex: it never asks, inside its sandbox")
        out.append(
            "Codex keeps .git read only inside its sandbox: a commit asks at the level ask, and fails at a level that never asks"
        )
    if access == "readonly" or level not in codex_network_levels():
        out.append("the network is off inside Codex's sandbox (the owner's MANAGER_CODEX_NETWORK names the levels that have it)")
    if access == "contained":
        out.append("contained, for Codex: its folder, the system's own programs and the temporary folder")
    return out
