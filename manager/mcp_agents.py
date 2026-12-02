"""Agents piloting agents (Loop 6C): a small MCP server (stdio, newline-delimited JSON-RPC) offered to every agent
session. It talks to the engine's local API with its session's own token (MANAGER_SESSION_TOKEN), never the
engine's full token: it does not read the data folder.

Rules, enforced by the engine (api.py, _as_session), not here: an agent may look at every session (list, status,
screen), but it may only start sessions of its own (they become its children) and write to those children. It can
never press keys for another session (no approvals on someone else's behalf). Standard library only.
  python3 mcp_agents.py   (MANAGER_SESSION, MANAGER_SESSION_TOKEN and MANAGER_PORT come from the session's environment)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

PROTOCOL = "2025-06-18"
DONE = {"done", "waiting", "approval", "idle", "exited", "missing", "archived"}

TOOLS = [
    {"name": "list_sessions", "description": "Every session in manAIger: id, name, tool, group, folder, what it is doing.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "session_status", "description": "One session's state and its last message.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "read_screen", "description": "The last lines of a session's terminal (plain text).",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "lines": {"type": "integer", "minimum": 5, "maximum": 200}}, "required": ["id"]}},
    {"name": "start_session", "description": "Starts a new session as your child (Claude Code, Codex or a shell); you may then write to it. It has Remote Control when you do (unless `remote` says otherwise). It never gets more permissions than you, and at most a few run at once under the same root session.",
     "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}, "tool": {"type": "string", "enum": ["claude", "codex", "shell"]},
                     "cwd": {"type": "string", "description": "folder; yours by default"}, "group": {"type": "string"},
                     "worktree": {"type": "boolean", "description": "its own git branch in a worktree beside the repository"},
                     "level": {"type": "string", "enum": ["ask", "edits", "auto", "full"], "description": "permissions; capped at yours"},
                     "model": {"type": "string", "description": "the model to run, e.g. opus, sonnet, haiku (Claude Code) or a Codex model"},
                     "access": {"type": "string", "enum": ["open", "contained", "readonly"], "description": "file access: open, contained (its file tools stay in its folder) or readonly; never less restricted than yours"},
                     "remote": {"type": "boolean", "description": "Claude Code: Remote Control, so the owner can follow it from claude.ai/code or the Claude app; yours by default"}}, "required": ["name", "tool"]}},
    {"name": "restart_session", "description": "Brings back a session that has ended or is gone (any session, the owner's too), on its own conversation so nothing is lost, or a fresh one with fresh: true. Never a session that is running (its work is never cut) nor an archived one: those are the owner's. The session then shows that you brought it back.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "fresh": {"type": "boolean", "description": "a new conversation instead of its own"}}, "required": ["id"]}},
    {"name": "send_to_session", "description": "Types a message into one of YOUR child sessions and presses Enter.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "text": {"type": "string"}}, "required": ["id", "text"]}},
    {"name": "wait_for_session", "description": "Waits until a session stops working (done, waiting for an answer or an OK, ended), then returns its state and screen.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "timeout_s": {"type": "integer", "minimum": 5, "maximum": 900}}, "required": ["id"]}},
]


NO_TOKEN = "no session token: the manager MCP server works only inside a session started by manager"


class Engine:
    def __init__(self):
        self.me = os.environ.get("MANAGER_SESSION", "")
        self.token = os.environ.get("MANAGER_SESSION_TOKEN", "")
        self.port = int(os.environ.get("MANAGER_PORT", "8730"))

    def call(self, method, path, body=None):
        if not self.token:
            return {"error": NO_TOKEN}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return {"error": json.loads(e.read()).get("error", f"HTTP {e.code}")}
            except ValueError:
                return {"error": f"HTTP {e.code}"}

    @staticmethod
    def brief(s):
        return {k: s.get(k) for k in ("id", "name", "tool", "grp", "cwd", "state", "activity", "message", "parent", "branch", "level", "model", "worktree")}




def run_tool(eng, name, a):
    if name == "list_sessions":
        r = eng.call("GET", "/sessions")
        return r if "error" in r else {"me": eng.me, "sessions": [eng.brief(s) for s in r["sessions"]]}
    sid = str(a.get("id", ""))
    if name == "session_status":
        r = eng.call("GET", f"/sessions/{sid}")
        return r if "error" in r else eng.brief(r)
    if name == "read_screen":
        return eng.call("GET", f"/sessions/{sid}/preview?lines={int(a.get('lines', 40))}")
    if name == "start_session":
        mine = eng.call("GET", f"/sessions/{eng.me}") if eng.me else {}
        body = {"name": str(a.get("name", "")), "tool": str(a.get("tool", "shell")), "parent": eng.me,
                "cwd": str(a.get("cwd") or mine.get("cwd") or "~"), "group": str(a.get("group", mine.get("grp", ""))),
                "worktree": bool(a.get("worktree", False)), "level": str(a.get("level", "")),
                "model": str(a.get("model", ""))}
        if a.get("access"):
            body["access"] = str(a["access"])
        if "remote" in a:  # otherwise the engine gives the child its parent's Remote Control
            body["remote"] = bool(a["remote"])
        r = eng.call("POST", "/sessions", body)
        return r if "error" in r else eng.brief(r)
    if name == "restart_session":
        if not eng.me:
            return {"error": "only a session of manager can bring a session back"}
        r = eng.call("POST", f"/sessions/{sid}/revive", {"by": eng.me, "fresh": bool(a.get("fresh", False))})
        return r if "error" in r else {**eng.brief(r), "revived": r.get("revived")}
    if name == "send_to_session":
        # the engine refuses a session that is not this one's child
        return eng.call("POST", f"/sessions/{sid}/send", {"text": str(a.get("text", ""))})
    if name == "wait_for_session":
        end = time.time() + min(900, max(5, int(a.get("timeout_s", 300))))
        time.sleep(2.0)  # let a message just sent start the work
        while True:
            s = eng.call("GET", f"/sessions/{sid}")
            if "error" in s or s.get("activity") in DONE or time.time() > end:
                break
            time.sleep(2.0)
        if "error" in s:
            return s
        screen = eng.call("GET", f"/sessions/{sid}/preview?lines=30").get("text", "")
        return {**eng.brief(s), "timed_out": s.get("activity") not in DONE, "screen": screen}
    return {"error": f"unknown tool {name}"}


def handle(eng, msg):
    mid, method = msg.get("id"), msg.get("method", "")
    if mid is None:
        return None  # notifications
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
            "capabilities": {"tools": {}}, "serverInfo": {"name": "manager", "title": "manAIger", "version": "0.1"},
            "instructions": "Sessions of manAIger. Look at any session; start child sessions and write only to them; bring back a session that has ended (restart_session), never one that runs."}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        p = msg.get("params", {})
        try:
            data = run_tool(eng, p.get("name", ""), p.get("arguments") or {})
        except Exception as e:  # the model reads the error; the protocol stays healthy
            data = {"error": str(e)[:300]}
        return {"jsonrpc": "2.0", "id": mid, "result": {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                                                          "isError": "error" in data}}
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}


def main():
    for stream, kw in ((sys.stdin, {"encoding": "utf-8", "errors": "replace"}), (sys.stdout, {"encoding": "utf-8", "newline": "\n"})):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(**kw)
    eng = Engine()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            out = handle(eng, json.loads(line))
        except ValueError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
