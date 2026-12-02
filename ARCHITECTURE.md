# ARCHITECTURE · manAIger

How manAIger is built: the engine of Loop 001 and the panel of Loop 002. Every fact here was checked in the code of
this repository (package `manager/`); the decisions it rests on are told in the devlog
([Loop 001](devlog/loop-001.html), [Loop 002](devlog/loop-002.html)).

## System context

**Diagram: the engine, who talks to it, and the trust boundaries.** Scope: one Linux or WSL machine, Loops 001 and
002. Last reviewed: 2026-12-02.

```mermaid
flowchart LR
  subgraph Machine["One machine, one user (trust boundary: the user's account)"]
    Owner["The owner<br/>a terminal, curl"]
    Panel["The panel<br/>manager panel (optional extra)"]
    subgraph Engine["manager engine · python3 -m manager<br/>HTTP on 127.0.0.1 only"]
      API["Local API<br/>full token or a session token"]
    end
    Tmux["Private tmux server<br/>tmux -L manaiger"]
    Agents["Sessions am_id<br/>shell · claude · codex"]
    MCP["manager MCP server<br/>stdio, one per agent"]
    Data["Data folder<br/>token · SQLite · state · per-launch files"]
    Logs["The agents' own logs<br/>read for token usage"]
    Proc["/proc<br/>host figures"]
  end
  Providers["Model providers<br/>through the agents' own logins"]

  Owner -- "HTTP + full token" --> API
  Owner --> Panel
  Panel -- "HTTP + full token" --> API
  Panel -- "attach: the engine's own command" --> Tmux
  API -- "tmux commands" --> Tmux --> Agents
  Agents -- "hook.py writes state" --> Data
  API -- "reads and writes" --> Data
  Agents -- "stdio" --> MCP -- "HTTP + its session's token" --> API
  API -. "reads" .-> Logs
  API -. "reads" .-> Proc
  Agents --> Providers
```

What it shows: the engine is one process that listens on 127.0.0.1 and drives a tmux server of its own; agents run
inside that server and reach the engine back only through their MCP server, with their own session's token. Why it
matters: the only network the engine and the panel use is the loopback; everything that leaves the machine is the agents' own
traffic to their providers, with the user's own logins. Trust boundary: everything runs as one user; the token is
the only thing that separates the owner's rights from a session's, and a process of the same user can still read
files in the data folder (see Constraints). What is left out: the parts that stay in Agent Manager GD (window, cloud
machines, repositories, the Brain).

## Components and data flow

**Diagram: the modules of the package and what each one holds.** Scope: `manager/`, Loops 001 and 002. Last
reviewed: 2026-12-02.

```mermaid
flowchart TB
  Main["__main__.py<br/>serve · panel · status · stop · token · config · doctor"]
  Config["config.py<br/>MANAGER_* variables, checked"]
  API["api.py<br/>routes, who may call them"]
  Sessions["sessions.py<br/>launch, levels, access, state,<br/>send, keys, resume, fork, wrap-up"]
  Tokens["tokens.py<br/>per-session tokens (digests)"]
  Store["store.py<br/>sessions.sqlite3"]
  Tmux["tmux.py + tmux.conf<br/>the private server"]
  Hook["hook.py<br/>state/id.json"]
  MCP["mcp_agents.py<br/>seven session tools"]
  Extra["review.py · usage.py ·<br/>host.py · host_history.py"]
  Client["client.py<br/>the API over HTTP"]
  Engine["engine.py<br/>record, status, start, stop"]
  Panel["panel/<br/>app.py (Textual) · view.py"]

  Main --> Config
  Main --> API --> Sessions
  API --> Tokens
  Sessions --> Store
  Sessions --> Tokens
  Sessions --> Tmux
  Sessions -. "reads" .-> Hook
  API --> Extra
  MCP -- "HTTP" --> API
  Main -. "panel" .-> Panel --> Client -- "HTTP" --> API
  Main --> Engine
```

| Part | Role | Where it keeps things |
|---|---|---|
| `__main__.py`, `config.py` | read and check the settings, refuse the live Agent Manager GD's port, socket and folder, start the server | nothing |
| `api.py` | one `ThreadingHTTPServer` on 127.0.0.1; JSON in and out; bodies capped at 1 MB; `/health` without a token; the owner's routes with the full token; a short list of routes with a session's token | `runtime/api_token` (0600, made once) |
| `sessions.py` | everything done to a session; children capped at their parent's level and file access, two levels deep, four running per root | `sessions/<id>/` (Claude Code settings, MCP config, permissions log, summaries) |
| `tokens.py` | a token per session, made with its tmux session, revoked at archive and removal | table `session_tokens` (SHA-256 digests only) |
| `store.py` | session records, conversations, summaries, comments, groups; columns added in place, as in the source | `data/sessions.sqlite3` |
| `tmux.py`, `tmux.conf` | the private server by socket name, sessions `am_<id>`, `TMUX` removed from its environment | the tmux socket |
| `hook.py` | called by the agent CLIs; writes the last event of a session; standalone, always exits 0 | `state/<id>.json` |
| `mcp_agents.py` | the MCP server agents get (stdio, protocol 2025-06-18, server name `manager`) | nothing; reads `MANAGER_SESSION_TOKEN` |
| `review.py`, `usage.py`, `host.py`, `host_history.py` | diffs and review comments; tokens from the agents' own logs; memory and processor from `/proc` | `data/host_history.sqlite3` |
| `engine.py` | the engine as a process: the record it writes when it listens, telling it is this data folder's engine (pid alive with the same start mark, `/health` with the same instance id), a start in the background for the panel, a stop by that pid | `runtime/engine.json`, `runtime/engine.log` (both 0600) |
| `client.py` | a client of the API in the standard library: 127.0.0.1 only, the token held and never printed, errors by kind (down, timeout, refused, http) | nothing |
| `panel/view.py` | what the panel shows, as plain data: the tree's rows, the words of each state, a folder that fits | nothing |
| `panel/app.py` | the panel (Textual): the list, one session, the dialogs; every call in a worker thread; attach by suspending itself | `panel.json` in the data folder (the theme) |

## The main flow: an agent delegates

**Diagram: an agent starts a child, writes to it, and is refused on a stranger.** Scope: the per-session token path,
Loop 001. Last reviewed: 2026-12-02.

```mermaid
sequenceDiagram
  participant A as Agent in session A
  participant M as manager MCP server (A's)
  participant E as Engine API
  participant T as tmux server
  A->>M: start_session name Helper
  M->>E: POST /sessions with A's token
  E->>E: token is A, so parent is A
  E->>T: new-session am_C with its own token
  E-->>M: 201, session C, parent A
  A->>M: send_to_session C
  M->>E: POST /sessions/C/send with A's token
  E->>E: parent of C is A, allowed
  E->>T: send-keys to am_C
  A->>M: send_to_session B, not its child
  M->>E: POST /sessions/B/send with A's token
  E-->>M: 403, only write to sessions you started
  M-->>A: the engine's refusal
```

What it shows: the rule « an agent writes only to its own children » is checked by the engine from the token, not by
the client from what it says about itself. Why it matters: before this loop, the MCP server read the owner's full
token from the data folder and checked the rule itself; any process of a session could have skipped it. What is
left out: reading (list, status, screen) is open to every session, as in the source; `restart_session` may bring
back any ended session, in the caller's own name.

## The panel

**Diagram: the panel starts an engine if needed, reads on a timer, passes keys, and steps aside to attach.** Scope:
`manager panel`, Loops 002 and 002a. Last reviewed: 2026-12-02.

```mermaid
sequenceDiagram
  participant P as Person
  participant U as Panel (Textual)
  participant E as Engine API
  participant T as tmux server
  P->>U: manager panel
  opt nothing answers on MANAGER_PORT
    U->>E: python -m manager serve, in a session of its own, output in engine.log
    E-->>U: GET /health answers the instance id of its record
  end
  loop every 2 seconds, in a worker
    U->>E: GET /tree (and /host every 10 s, /usage every minute)
    E-->>U: groups, sessions, states
    U->>U: change only the cells that changed
  end
  P->>U: an arrow, Enter, Tab or 1 to 3 on a session's screen
  U->>E: POST /sessions/id/keys, only keys the engine allows
  E->>T: send-keys to am_id
  P->>U: a on a session
  U->>E: GET /sessions/id/attach
  E-->>U: tmux -L socket -f conf attach-session -t am_id
  U->>T: suspend the panel, run that command, TMUX unset for it only
  P->>T: Ctrl+B, D
  T-->>U: the command ends, the panel comes back on the same screen
```

What it shows: the panel is one more client of the API, with the owner's token, and the terminal is tmux's own.
Why it matters: the engine keeps every rule; the panel cannot do what `curl` cannot, and a session's screen is never
emulated, only read as text (`GET /sessions/{id}/preview`) or handed over whole. What is left out: errors, which a
worker turns into one notification (once per 30 s for a read that keeps failing, while the last rows stay); the
dialogs (new session, keys, confirm), which are screens of their own, so that typing never fires a key of the list.

- **Optional, and only there.** Textual is imported by `manager/panel/app.py` alone, when `manager panel` runs; a test
  imports the engine, the API, the MCP server, the client and the panel's package and finds no `textual` or `rich`
  module loaded. Without it the command exits 6 with the install line.
- **The list does not blink.** A refresh with the same rows updates only the cells that changed; the table is
  emptied and filled again only when a row comes or goes, and the cursor stays on its session (a test counts it).
- **The token** is read from `runtime/api_token`, kept by the client, and never put on a screen or in a
  notification (the tests search every screen they see).

## Constraints and trade-offs

- **127.0.0.1 only, one user.** `MANAGER_HOST` accepts nothing else. Plain HTTP, one owner token, no rate limit: fine
  on a personal machine, unsafe anywhere else.
- **Same user, same files.** The full token still lives in `runtime/api_token`; a session's program runs as the same
  user and could read it. Claude Code sessions get deny rules on that folder (their built-in tools and the shell
  commands Claude Code recognises); Codex and shell sessions get none. Per-session tokens remove the need for a
  session to read it, not the possibility. An OS sandbox (Claude Code's own, per session) closes it for Claude Code.
- **Stricter than the mission for keys, level and permissions:** a session's token cannot press keys, change a
  level or permissions, even on its own child: approvals stay the owner's, as in the source.
- **Extracted, not rewritten.** Kept modules are the source's, cut by whole methods; `store.py` has its schema
  unchanged (one method changed in Loop 002, below), so a database made by Agent Manager GD at `bbd88a0` opens
  (tested with a SQL dump made by the source's own code).
- **The wall clock is not trusted for order.** Under WSL it was measured stepping back and forth by up to 36 s
  against the monotonic clock. Since Loop 002 the age of an agent's last hook is read on the monotonic clock (the
  hook writes both), and a session's conversations keep their order (`last_seen` never goes back). The host history
  still stamps its readings with the wall clock.
- **The program a session runs is looked up at each start** (Loop 002a): on the engine's PATH, then in
  `~/.local/bin`; a session whose program is not found is refused before anything is made. tmux gives a new pane the
  PATH of the tmux client that asks (not the session's `-e PATH`), so the engine calls tmux with the session's PATH.
  `remain-on-exit` is set in the same call that makes a session: a program that ended at once took down a server
  that had no other session.
- **One terminal.** `manager panel` starts the engine in the background when none answers (a session of its own:
  it outlives the panel); a stop is by pid, after the record and `/health` agree, never by name.
- **Standard library only** for the engine; tmux is the one program required; git for review and worktrees. The
  panel's library is the optional extra.
- **Carried code is not type-checked yet** (`mypy` covers `config.py`, `tokens.py`, `client.py`, `__main__.py`,
  `panel/`, `tools/`): typing the carried modules would rewrite them; it is in the backlog.
