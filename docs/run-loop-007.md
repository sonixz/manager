# Run of Loop 007: launch parameters for a client's sessions

2026-12-23. An engine of its own (`python3 -m manager serve`, port 8744, tmux socket `mgr-loop007`, its own data
folder `$RUN/data`, started with `env -i`), `MANAGER_CLIENT_FULL=on`, stand-ins for `claude` and `codex` first in
`PATH` (they print what they were started with, then wait). The driver called the owner's API over HTTP and ran the
client's MCP process from the command its listing gives, with no `MANAGER_` variable. The engine was stopped with
`manager stop` and its tmux server ended afterwards; the run folder is `$RUN`.

What it shows:
- a client made at cap `full`, with the profile `access: contained`, and what applies to it, from the owner's API;
- its `start_session` at `full` asking `access: open`: started at `full`, `contained` given and said in `notes`;
  the stand-in was started with `--dangerously-skip-permissions`, and the settings file still holds the deny rules
  and the two keys of `contained`;
- a second start at `auto` with `readonly`: `--permission-mode auto`, the keys and a refusal of edits in its folder;
- the cap `config` refused.

### POST /mcp-clients cap full (engine setting on) -> 201
```json
{
 "id": "dcac03184c",
 "cap": "full",
 "profile": {
  "level": "",
  "remote": false,
  "provision": false,
  "access": "contained",
  "sandbox": false
 },
 "applies": {
  "level": "drive",
  "cap": "full",
  "full_allowed_here": true,
  "levels": [
   "ask",
   "edits",
   "auto",
   "full"
  ],
  "default_level": "full",
  "access": {
   "default": "contained",
   "allowed": [
    "contained",
    "readonly"
   ]
  },
  "sandbox": {
   "always": false,
   "available": false
  },
  "remote_control": false,
  "provision": false,
  "limits": {
   "running": 2,
   "running_now": 0,
   "children_under_one_session": 4,
   "depth": 2
  },
  "git": {
   "push": false,
   "merge_and_rebase": false,
   "set_by": "the engine's MANAGER_CLIENT_GIT; the owner may change one session (POST /sessions/<id>/permissions)"
  },
  "places": [
   "shop"
  ],
  "repos": [],
  "tools": [
   "claude",
   "codex"
  ],
  "notes": []
 }
}
```

### GET /mcp-clients/<id> -> 200: what applies
```json
{
 "level": "drive",
 "cap": "full",
 "full_allowed_here": true,
 "levels": [
  "ask",
  "edits",
  "auto",
  "full"
 ],
 "default_level": "full",
 "access": {
  "default": "contained",
  "allowed": [
   "contained",
   "readonly"
  ]
 },
 "sandbox": {
  "always": false,
  "available": false
 },
 "remote_control": false,
 "provision": false,
 "limits": {
  "running": 2,
  "running_now": 0,
  "children_under_one_session": 4,
  "depth": 2
 },
 "git": {
  "push": false,
  "merge_and_rebase": false,
  "set_by": "the engine's MANAGER_CLIENT_GIT; the owner may change one session (POST /sessions/<id>/permissions)"
 },
 "places": [
  "shop"
 ],
 "repos": [],
 "tools": [
  "claude",
  "codex"
 ],
 "notes": []
}
```

### client MCP start_session #1
```json
{
 "id": "e23a35d5",
 "level": "full",
 "profile": {
  "level": "full",
  "remote": false,
  "place": "shop",
  "access": "contained",
  "sandbox": false
 },
 "notes": [
  "access « open » asked: « contained » given (your profile)"
 ],
 "state": "running"
}
```

### settings of #1: permissions keys (deny rules counted)
```json
{
 "deny": 26,
 "blockReadsOutsideWorkingDirectories": true,
 "blockWritesOutsideWorkingDirectories": true
}
```

### client MCP start_session #2
```json
{
 "id": "9147c5f0",
 "level": "auto",
 "profile": {
  "level": "auto",
  "remote": false,
  "place": "shop",
  "access": "readonly",
  "sandbox": false
 },
 "notes": [],
 "state": "running"
}
```

### settings of #2: permissions keys (deny rules counted)
```json
{
 "deny": 27,
 "blockReadsOutsideWorkingDirectories": true,
 "blockWritesOutsideWorkingDirectories": true
}
```

POST /mcp-clients cap config -> 400

screen of e23a35d5 (preview): stand-in claude args: --settings $RUN/data/sessions/e23a35d5/claude-settings.json --dangerously-skip-permissions --mcp-config $RUN/data/sessions/e23a35d5/mcp.json --session-id 0c057852-ce37-4247-98e4-fdddb4b36337 List the folder, then say done
screen of 9147c5f0 (preview): stand-in claude args: --settings $RUN/data/sessions/9147c5f0/claude-settings.json --permission-mode auto --mcp-config $RUN/data/sessions/9147c5f0/mcp.json --session-id 2fcd6684-1fa3-4ea8-bdfe-1ab0f6c74c20 Read the README
