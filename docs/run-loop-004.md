# Loop 004 · a client from outside, run as a tunnel would run it

2026-12-23, on the build machine (WSL, Python 3.12.3), version 0.4.0 at the commit of the build (`cd79a98`).

**What was run.** An engine started by hand on a port, a tmux socket and a data folder of its own (`MANAGER_PORT=8741`,
`MANAGER_TMUX_SOCKET=mgr-loop004`, `MANAGER_HOME=$RUN/data`), with a stand-in `claude` first on its PATH: a script
that prints its last argument (the first message) and waits. No real agent, no real tunnel.

Then a script (kept outside the repository) did what the owner and an assistant would do:
- the owner's requests to the API, with the owner's token, by HTTP on 127.0.0.1;
- the client's command, **copied as the listing gives it**, started with an environment that holds only `PATH` and
  `LANG` (no `MANAGER_` variable, no token), its JSON-RPC lines written on its standard input, as the vendor's tunnel client does;
  each block below is one run of that command.

`$RUN` stands for the run's temporary folder and `$REPO` for the checkout. No token is printed: the script checked
that neither the owner's token nor the client's appears in what it wrote. The engine was then stopped with
`manager stop` (by its record); its tmux server had ended with its last session.

```text
## 1. The owner makes a client (one request, the owner's token)
POST /mcp-clients -> 201
{
 "id": "c8eb7eccc4",
 "name": "ChatGPT",
 "level": "read",
 "cap": "edits",
 "created": 1798043876.7651274,
 "revoked": 0.0,
 "last_call": 0.0,
 "calls": 0,
 "places": [
  "$RUN/places/shop"
 ],
 "profile": {
  "level": "",
  "remote": false
 },
 "command": "/usr/bin/python3 $REPO/manager/mcp_agents.py --client c8eb7eccc4 --home $RUN/data --port 8741"
}
token file: mode 0o600, folder mode 0o700; the token is not in the answer above

## 2. Its command, run as a tunnel runs it, at level read
$ /usr/bin/python3 $REPO/manager/mcp_agents.py --client c8eb7eccc4 --home $RUN/data --port 8741   < JSON-RPC lines on stdin
  (the process answered 4 messages in 0.18 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> ["list_sessions", "session_status", "read_screen"]
  tools/call list_sessions {}
    -> {"me": "c8eb7eccc4", "sessions": []}
  tools/call start_session {"name": "Try"}
    -> {"error": "this client may only read (level read): the owner raises it to drive"}

## 3. The owner raises it to drive; it starts a session in its place with a first message
POST /mcp-clients/c8eb7eccc4/set {"level": "drive"} -> 200, level drive
  (the process answered 4 messages in 0.33 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> ["list_sessions", "session_status", "read_screen", "my_profile", "start_session", "send_to_session", "wait_for_session", "stop_session"]
  tools/call my_profile {}
    -> {"id": "c8eb7eccc4", "name": "ChatGPT", "level": "drive", "cap": "edits", "profile": {"level": "", "remote": false}, "places": ["shop"], "limits": {"running": 2, "running_now": 0, "children_under_one_session": 4, "depth": 2}, "git": {"push_and_merge": false}}
  tools/call start_session {"name": "Fix the cart", "prompt": "Fix the cart, then say done", "level": "auto"}
    -> {"id": "749df8d2", "name": "Fix the cart", "tool": "claude", "grp": "ChatGPT", "state": "running", "activity": "working", "message": "sleep", "level": "edits", "model": "", "branch": "", "client": "c8eb7eccc4", "parent": "", "stopped": null, "profile": {"level": "edits", "remote": false, "place": "shop"}, "notes": ["level « auto » asked: « edits » given (your cap)"]}
  (the process answered 5 messages in 6.37 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> ["list_sessions", "session_status", "read_screen", "my_profile", "start_session", "send_to_session", "wait_for_session", "stop_session"]
  tools/call read_screen {"id": "749df8d2", "lines": 5}
    -> {"text": "stand-in claude, first message: Fix the cart, then say done\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n"}
  tools/call send_to_session {"id": "749df8d2", "text": "here is a key: sk-x1Y2… (a made-up key: « x1Y2 » six times)"}
    -> {"ok": true}
  tools/call wait_for_session {"id": "749df8d2", "timeout_s": 5}
    -> {"id": "749df8d2", "name": "Fix the cart", "tool": "claude", "grp": "ChatGPT", "state": "running", "activity": "working", "message": "sleep", "level": "edits", "model": "", "branch": "", "client": "c8eb7eccc4", "parent": "", "stopped": null, "timed_out": true, "screen": "stand-in claude, first message: Fix the cart, then say done\nhere is a key: ••••\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n"}

## 4. What it may not do
  (the process answered 5 messages in 0.23 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> ["list_sessions", "session_status", "read_screen", "my_profile", "start_session", "send_to_session", "wait_for_session", "stop_session"]
  tools/call start_session {"name": "Shell", "tool": "shell"}
    -> {"error": "a client starts Claude Code (claude) or Codex (codex), never a shell"}
  tools/call start_session {"name": "Elsewhere", "cwd": "/"}
    -> {"error": "no folder from a client: name one of your places (my_profile lists them)"}
  tools/call send_to_session {"id": "749df8d2", "text": "/clear"}
    -> {"error": "no slash command from a client: write what to do in words"}

## 5. It stops its session, with a reason; the owner sees who and why
  (the process answered 3 messages in 0.24 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> ["list_sessions", "session_status", "read_screen", "my_profile", "start_session", "send_to_session", "wait_for_session", "stop_session"]
  tools/call stop_session {"id": "749df8d2", "reason": "the owner asked for a pause"}
    -> {"stopped": [{"id": "749df8d2", "name": "Fix the cart", "at": 1798043885.1944337, "by_name": "ChatGPT", "reason": "the owner asked for a pause", "final": {"activity": "working", "message": "sleep", "conversation": "13c6bcff-f271-431f-b326-fbe0bbf7ee1f", "pending_approval": false, "screen": "stand-in claude, first message: Fix the cart, then say done\nhere is a key: ••••"}}], "note": "ended, nothing deleted: resume or restart_session brings each one back on its conversation"}
GET /sessions/749df8d2 (owner) -> 200, state missing, stopped {"by": "client:c8eb7eccc4", "by_name": "ChatGPT", "at": 1798043885.1944337, "reason": "the owner asked for a pause", "final": {"activity": "working", "message": "sleep", "conversation": "13c6bcff-f271-431f-b326-fbe0bbf7ee1f", "pending_approval": false}}

## 6. Revoked: its token stops at once and its command lists nothing
POST /mcp-clients/c8eb7eccc4/revoke -> 200; token file still there: False
GET /client/whoami with its old token -> 401
  (the process answered 3 messages in 0.12 s, exit 0)
  initialize -> serverInfo {"name": "manager", "title": "manAIger", "version": "0.4"}
  tools/list -> []
  tools/call list_sessions {}
    -> {"error": "this client was revoked or is unknown: the owner makes one (POST /mcp-clients)"}
```

**What it shows.**
- The owner makes a client in one request and gets one line to give the tunnel, with no key in it; the token is in
  a file of mode 0600 in a folder of mode 0700.
- At level read the command lists three tools and a start is refused with the reason and what would allow it; at
  level drive it lists eight.
- The session starts in the client's place (`shop`), its level lowered to the client's cap and said, its first
  message on the program's command line.
- A key-shaped string typed into the session comes back masked (`••••`) in the screen the client reads, and in the
  stop's record.
- A shell, a folder and a slash command are refused, each in one sentence.
- The stop says who, when and why; the owner's view of the session shows the same, without the screen (it is in
  `GET /sessions/<id>/final`).
- Revoked, the token file is gone, the old token gets 401 and the command lists no tool.

**Seen and changed after the run.** The screen a client read ended with dozens of blank rows (the terminal's height);
`client_screen` now leaves them out. The tests were run again after that change.
