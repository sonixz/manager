"""What a Gemini CLI session is started with (Loop 012). Read in the 0.74.1 package, whose code and documentation are open
(docs/run-loop-012.md says where).

The tool takes per-launch settings from a file only an administrator can own, so each session gets a home of its own in the
engine's data folder: its settings (hooks, servers, updates off), its conversations, and the person's GEMINI.md. The engine's
refusal rules are a policy file given on the command line. Neither file holds a value: a key stays a name, which the tool
replaces from its environment."""

from __future__ import annotations

import glob
import json
import os
import re
from typing import Any

EVENTS = ("SessionStart", "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent", "Notification", "PreCompress", "SessionEnd")
SYSTEM_POLICIES = "/etc/gemini-cli/policies"  # an administrator's: when there are some, the tool ignores ours
KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI")
# The tool drops a rule whose pattern has a group followed by a repeat sign, and its expressions are RE2's: no such group
# below, and only signs are escaped.
PATH_KEY = '"(?:file_path|dir_path)":'
FILE_TOOLS = ["read_file", "write_file", "replace", "list_directory", "glob", "grep_search"]
EDIT_TOOLS = ["write_file", "replace"]


# Its questions before any turn, as 0.74.1 shows them (seen with the real program)
START_QUESTIONS = ("Do you trust the files in this folder?", "How would you like to authenticate for this project?")


def start_question(screen: str) -> str:
    """The question it waits on at the end of the screen, or nothing. A box it was drawn in is still open under it."""
    lines = [x.strip(" \u2502") for x in screen.rstrip().splitlines()]
    if not lines or "\u2570" not in lines[-1]:
        return ""
    return next((q for q in START_QUESTIONS if q in lines), "")


def session_home(home: str, sid: str) -> str:
    return os.path.join(home, "sessions", sid, "gemini")


def ignore_file(home: str, sid: str) -> str:
    return os.path.join(session_home(home, sid), "ignore")


def trust_file(home: str) -> str:
    """The folders the person said they trust, kept once for every session of this engine."""
    return os.path.join(home, "gemini", "trustedFolders.json")


def _literal(text: str) -> str:
    """A path as it is written inside JSON, its signs escaped (Python's own escapes a space, which RE2 refuses)."""
    return re.sub(r"([!-.:-@\[-^`{-~])", r"\\\1", json.dumps(text, ensure_ascii=False)[1:-1])


def _path_pattern(path: str) -> tuple[str, str]:
    """One path of the engine's refusal rules (« ~/.ssh/** », « **/.env », « //absolute/** ») for a file named alone, and for
    one in a list."""
    tree = path.endswith("/**")
    body = path[:-3] if tree else path
    end = '[/"]' if tree else '"'
    if body.startswith("//"):
        return f'{PATH_KEY}"{_literal(body[1:])}{end}', f'"include":\\[[^\\]]*"{_literal(body[1:])}{end}'
    name = _literal(re.sub(r"^(~|\*\*)/", "", body)) + end
    return f'{PATH_KEY}(?:"|"[^"]*/){name}', f'"include":\\[[^\\]]*["/]{name}'


def ignored(denied: list[str]) -> str:
    """The same names for the tool's searches, which open files without naming them: its ignore file's lines."""
    names = [re.sub(r"^(~|\*\*)/", "", p) for p in denied if not p.startswith("//")]
    return "".join(f"**/{n[:-2]}\n" if n.endswith("/**") else f"{n}\n" for n in names)


def _rule(**fields: Any) -> str:
    return "[[rule]]\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in fields.items())


def policy(denied: list[str], git: list[str], readonly: bool, locked_dirs: list[str]) -> str:
    """The rules as the tool's policy file. They win over what the person allowed in the tool, at every level."""
    why = "refused by the engine that started this session"
    out = []
    for path in denied:
        alone, listed = _path_pattern(path)
        out.append(_rule(toolName=FILE_TOOLS, argsPattern=alone, decision="deny", priority=990, denyMessage=why))
        out.append(_rule(toolName="read_many_files", argsPattern=listed, decision="deny", priority=990, denyMessage=why))
    if git:
        out.append(_rule(toolName="run_shell_command", commandPrefix=git, decision="deny", priority=980, denyMessage=why))
    said = "this folder is read only"
    for d in locked_dirs:
        locked = f'{PATH_KEY}"{_literal(d.rstrip("/"))}[/"]'
        out.append(_rule(toolName=EDIT_TOOLS, argsPattern=locked, decision="deny", priority=970, denyMessage=said))
    if locked_dirs:  # the same folder reached by going up from this one
        up = PATH_KEY + '(?:"|"[^"]*/)\\.\\./'
        out.append(_rule(toolName=EDIT_TOOLS, argsPattern=up, decision="deny", priority=970, denyMessage="give the whole path"))
    if readonly:
        out.append(_rule(toolName=EDIT_TOOLS, decision="deny", priority=970))
        out.append(_rule(toolName="run_shell_command", decision="ask_user", priority=900))
    return "\n".join(out)


def for_gemini(server: dict[str, Any]) -> dict[str, Any]:
    """One MCP server in the tool's settings. It hides from a server every variable whose name says token or key, unless the
    server's own entry names it."""
    if server["type"] == "http":
        out: dict[str, Any] = {"httpUrl": server["url"]}
        if server.get("bearer_env"):
            out["headers"] = {"Authorization": "Bearer ${" + server["bearer_env"] + "}"}
        return out
    out = {"command": server["command"], "args": server["args"]}
    if server.get("env_vars"):
        out["env"] = {n: "${" + n + "}" for n in server["env_vars"]}
    return out


def settings(hook: str, servers: dict[str, dict[str, Any]], names: list[str], ignore_file: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "general": {"enableAutoUpdate": False, "enableAutoUpdateNotification": False},
        "privacy": {"usageStatisticsEnabled": False},
        "advanced": {"ignoreLocalEnv": True},  # a repository's .env never becomes the tool's own environment
        "context": {"fileFiltering": {"customIgnoreFilePaths": [ignore_file]}},
        "mcpServers": {k: for_gemini(v) for k, v in servers.items()},
        "hooks": {e: [{"hooks": [{"type": "command", "name": "manager", "command": hook, "timeout": 5000}]}] for e in EVENTS},
    }
    if "GEMINI_API_KEY" in names:
        out["security"] = {"auth": {"selectedType": "gemini-api-key"}}
    elif "GOOGLE_GENAI_USE_VERTEXAI" in names:
        out["security"] = {"auth": {"selectedType": "vertex-ai"}}
    return out


def _private(path: str, text: str) -> None:
    tmp = path + ".new"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def prepare(home: str, sid: str, own_home: str, what: dict[str, Any], rules: str, ignore: str) -> str:
    """Writes the session's home and its policy file (its path is returned), again at each launch."""
    folder = os.path.join(session_home(home, sid), ".gemini")
    os.makedirs(os.path.dirname(trust_file(home)), mode=0o700, exist_ok=True)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    os.chmod(session_home(home, sid), 0o700)
    _private(os.path.join(folder, "settings.json"), json.dumps(what, indent=1))
    note, link = os.path.join(own_home, ".gemini", "GEMINI.md"), os.path.join(folder, "GEMINI.md")
    if os.path.isfile(note) and not os.path.lexists(link):
        os.symlink(note, link)
    path = os.path.join(session_home(home, sid), "policy.toml")
    _private(path, rules)
    _private(ignore_file(home, sid), ignore)
    return path


def chats(home: str, conversation: str) -> list[str]:
    """A conversation's files, its sub-agents' too. The name holds the first eight characters of the id: the first line says
    whether it is this one."""
    if not re.fullmatch(r"[0-9A-Za-z-]{8,64}", conversation or ""):
        return []
    base = os.path.join(home, "sessions", "*", "gemini", ".gemini", "tmp", "*", "chats")
    out = []
    for path in glob.glob(os.path.join(base, f"session-*-{conversation[:8]}.jsonl")):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                if json.loads(f.readline() or "{}").get("sessionId") == conversation:
                    out.append(path)
        except (OSError, ValueError, AttributeError):
            continue
    return sorted(out) + (sorted(glob.glob(os.path.join(base, conversation, "*.jsonl"))) if out else [])


def records(path: str) -> list[dict[str, Any]]:
    """The messages of one file: a message written again under its id replaces the one before."""
    last: dict[str, dict[str, Any]] = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if isinstance(d, dict) and d.get("type"):
                    last[str(d.get("id") or n)] = d
    except OSError:
        return []
    return list(last.values())


def can_resume(home: str, conversation: str) -> bool:
    """The tool refuses to go back to a conversation where nothing was said."""
    return any(d["type"] in ("user", "gemini") for p in chats(home, conversation)[:1] for d in records(p))
