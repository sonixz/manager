"""What an OpenCode session is started with (Loop 013). Read in the source of 2.6.7 (MIT; docs/run-loop-013.md says where).

Each session has a configuration folder of its own in the engine's data folder, and a server of its own (`--standalone`): the
tool's background server would be shared with the owner's own sessions. The conversations and the sign-in stay where the
person's own are. The refusals are « policies » of that folder: the tool lets the first file loaded win for them, so no file of a
repository can lift one. The level goes last, above a repository's settings. No file holds a value: a key stays a name."""

from __future__ import annotations

import glob
import json
import os
import re
import secrets
import tempfile
import time
from typing import Any

from .gemini import private

ID_OK = re.compile(r"ses_[0-9A-Za-z]{8,64}")
VENDOR_KEY = "OPENCODE_API_KEY"
READS = ("read", "glob", "grep", "list", "skill", "question", "todowrite")

PLUGIN = """// Written by the engine at each launch: it says what this session is doing, and what each answer used.
import { spawn } from "node:child_process"
import { appendFile } from "node:fs/promises"

const HOOK = @@HOOK@@
const USAGE = @@USAGE@@
const parents = new Map()
const models = new Map()
const texts = new Map()
const root = (id) => {
  let at = id
  for (let n = 0; n < 20 && parents.has(at); n++) at = parents.get(at)
  return at
}
const say = (payload) =>
  new Promise((done) => {
    const child = spawn(HOOK[0], HOOK.slice(1), { stdio: ["pipe", "ignore", "ignore"] })
    child.on("error", done)
    child.on("close", done)
    child.stdin.on("error", () => {})
    child.stdin.end(JSON.stringify(payload))
  })

async function take(event) {
  const data = event.data ?? {}
  const id = data.sessionID ?? data.form?.sessionID
  if (!id) return
  const kind = event.type
  if (kind === "session.created" && data.parentID) parents.set(id, data.parentID)
  if (kind === "session.step.started") models.set(data.assistantMessageID, data.model)
  if (kind === "session.text.ended") texts.set(id, data.text)
  if (kind === "session.step.ended" || kind === "session.step.failed") {
    const m = models.get(data.assistantMessageID)
    models.delete(data.assistantMessageID)
    if (data.tokens) {
      const line = { session: root(id), at: event.created, model: m ? `${m.providerID}/${m.id}` : "", tokens: data.tokens }
      await appendFile(USAGE, JSON.stringify(line) + "\\n", { mode: 0o600 })
    }
  }
  const asked = kind.startsWith("permission.") || kind.startsWith("form.")
  const turn = kind.startsWith("session.execution.")
  if (!asked && !(turn && root(id) === id)) return
  const message =
    kind === "permission.asked" ? data.message || `${data.action}: ${(data.resources ?? []).join(", ")}`
    : kind === "form.created" ? data.form.title || "a question"
    : kind === "session.execution.failed" ? data.error?.message || "the turn failed"
    : kind === "session.execution.succeeded" ? texts.get(id) || ""
    : ""
  await say({ event: kind, session_id: root(id), message: String(message).slice(0, 300) })
}

export default {
  id: "manager",
  setup(ctx) {
    const events = ctx.event.subscribe()[Symbol.asyncIterator]()
    void (async () => {
      await say({ event: "ready" })
      for (;;) {
        const next = await events.next()
        if (next.done) return
        try {
          await take(next.value)
        } catch {}
      }
    })()
    return () => void events.return?.()
  },
}
"""


def folder(home: str, sid: str) -> str:
    return os.path.join(home, "sessions", sid, "opencode")


def new_id() -> str:
    """An id in the tool's own form: the newest sorts first."""
    return f"ses_{~(time.time_ns() // 1_000_000 * 4096) & (2**48 - 1):012x}{secrets.token_hex(7)}"


def _patterns(path: str) -> list[str]:
    """One path of the engine's refusal rules (« ~/.ssh/** », « **/.env », « //absolute/** ») as the tool's patterns: a file of
    the session's folder is named from it, any other by its whole path."""
    tree = path.endswith("/**")
    body = path[:-3] if tree else path
    names = [body[1:]] if body.startswith("//") else [n + re.sub(r"^(~|\*\*)/", "", body) for n in ("", "*/")]
    return [n + end for n in names for end in (("", "/*") if tree else ("",))]


def policies(
    denied: list[str], git: list[str], access: str, extra: list[dict[str, Any]], names: list[str]
) -> list[dict[str, str]]:
    """The refusals; the last that matches decides."""

    def rule(resource: str, effect: str = "deny", action: str = "tool.use") -> dict[str, str]:
        return {"action": action, "resource": resource, "effect": effect}

    out = []
    if VENDOR_KEY not in names:
        # with no sign-in the tool starts on its vendor's free hosted model: the code would leave for a service nobody chose.
        # That name covers a key of the vendor typed in the tool too: one given by its name lifts the refusal.
        out.append(rule("opencode", action="integration.use"))
    if access == "contained":
        out.append(rule("external_directory:*"))
        for d in [tempfile.gettempdir(), *(e["path"] for e in extra)]:
            if not re.search(r"[*?]", d):  # a pattern in a name would open more than the folder
                out.append(rule(f"external_directory:{d.rstrip('/')}/*", "allow"))
    if access == "readonly":
        out += [rule("edit:*"), rule("shell:*", action="experimental.tool.auto")]
    out += [rule(f"edit:{e['path'].rstrip('/')}/*") for e in extra if not e["write"]]
    out += [rule(f"shell:{g} *") for g in git]
    for path in denied:
        for p in _patterns(path):
            out += [rule(f"{a}:{p}") for a in ("read", "edit", "external_directory")]
    return out


def level_rules(level: str, extra: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The level, as the tool's own permissions. It has no level that judges a command: « auto » is « edits »."""

    def rule(action: str, effect: str, resource: str = "*") -> dict[str, str]:
        return {"action": action, "resource": resource, "effect": effect}

    if level == "config":
        return []
    if level == "full":
        return [rule("*", "allow")]
    out = [rule("*", "ask"), *(rule(a, "allow") for a in READS)]
    out += [rule("read", "ask", "*.env"), rule("read", "ask", "*.env.*"), rule("read", "allow", "*.env.example")]  # as its own
    if level != "ask":
        out.append(rule("edit", "allow"))
    return out + [rule("external_directory", "allow", e["path"].rstrip("/") + "/*") for e in extra]


def for_opencode(server: dict[str, Any]) -> dict[str, Any]:
    """One MCP server in the tool's settings. A program gets the session's whole environment from the tool."""
    if server["type"] == "http":
        out: dict[str, Any] = {"type": "remote", "url": server["url"], "codemode": False}
        if server.get("bearer_env"):
            out["headers"] = {"Authorization": "Bearer {env:" + server["bearer_env"] + "}"}
            out["oauth"] = False
        return out
    return {"type": "local", "command": [server["command"], *server["args"]], "codemode": False}


def prepare(home: str, sid: str, hook: list[str], rules: list[dict[str, str]]) -> None:
    """Writes the session's configuration folder, again at each launch."""
    base = folder(home, sid)
    os.makedirs(os.path.join(base, "config", "plugins"), mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    what = {"update": "disable", "share": "disabled", "policies": rules}
    private(os.path.join(base, "config", "opencode.json"), json.dumps(what, indent=1))
    text = PLUGIN.replace("@@HOOK@@", json.dumps(hook)).replace("@@USAGE@@", json.dumps(os.path.join(base, "usage.jsonl")))
    private(os.path.join(base, "config", "plugins", "manager.js"), text)
    note, link = os.path.join(own_folder(), "AGENTS.md"), os.path.join(base, "config", "AGENTS.md")
    if os.path.isfile(note) and not os.path.lexists(link):  # what the person tells every OpenCode session (Loop 015)
        os.symlink(note, link)


def content(servers: dict[str, dict[str, Any]], level: str, extra: list[dict[str, Any]], model: str) -> str:
    """The settings that come above a repository's own."""
    out: dict[str, Any] = {"mcp": {"servers": {k: for_opencode(v) for k, v in servers.items()}}}
    rules = level_rules(level, extra)
    if rules:
        out["permissions"] = rules
    if model:
        out["model"] = model
    return json.dumps(out)


def own_folder() -> str:
    """The person's own OpenCode folder, where the tool itself would look."""
    given = os.environ.get("OPENCODE_CONFIG_DIR", "").strip()
    return given or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "opencode")


def sign_in_files() -> list[str]:
    """Where the tool keeps the sign-in and the conversations: one database, in its data folder."""
    base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "opencode")
    return [os.path.join(base, "opencode.db"), os.path.join(base, "opencode.db-wal")]


def own_settings() -> str:
    """The person's own settings file, for their providers and models: read below ours and a repository's."""
    base = own_folder()
    return next((p for n in ("opencode.jsonc", "opencode.json") if os.path.isfile(p := os.path.join(base, n))), "")


def environment(home: str, sid: str, settings: str, trusted: bool) -> dict[str, str]:
    env = {
        "OPENCODE_CONFIG_DIR": os.path.join(folder(home, sid), "config"),
        "OPENCODE_CONFIG_CONTENT": settings,
        "OPENCODE_DISABLE_AUTOUPDATE": "1",
    }
    if own := own_settings():
        env["OPENCODE_CONFIG"] = own
    if not trusted:  # it never asks whether to trust a folder: a repository's plugins would run at its start
        env["OPENCODE_CONFIG_PROJECT_DISABLE"] = "1"
    return env


def usage_files(home: str, conversation: str) -> list[str]:
    return (
        sorted(glob.glob(os.path.join(home, "sessions", "*", "opencode", "usage.jsonl"))) if ID_OK.fullmatch(conversation) else []
    )
