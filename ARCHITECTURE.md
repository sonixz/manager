# ARCHITECTURE · manAIger

How manAIger is built: the engine of Loop 001, the panel of Loops 002 and 003, the clients from outside of
Loop 004, each session's own access to the memory of Loop 005, the repositories and GitHub of Loop 006, and the
launch parameters of a client's sessions of Loop 007, and the secrets by name of Loop 008. Every
fact here was checked in the code of this repository (package `manager/`); the decisions it rests on are told in the
devlog ([Loop 001](devlog/loop-001.html), [Loop 002](devlog/loop-002.html), [Loop 003](devlog/loop-003.html),
[Loop 004](devlog/loop-004.html), [Loop 005](devlog/loop-005.html), [Loop 006](devlog/loop-006.html),
[Loop 007](devlog/loop-007.html), [Loop 008](devlog/loop-008.html)).

## System context

**Diagram: the engine, who talks to it, and the trust boundaries.** Scope: one Linux or WSL machine, Loops 001 to
006. Last reviewed: 2026-12-23.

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
    ClientMCP["manager MCP server, --client id<br/>stdio, started by the tunnel's client"]
    Relay["memory relay<br/>stdio, one per agent, its own token file"]
    Data["Data folder<br/>token · SQLite · state · per-launch files"]
    Logs["The agents' own logs<br/>read for token usage"]
    Proc["/proc<br/>host figures"]
    Gh["The owner's GitHub CLI<br/>gh, signed in by the owner"]
  end
  Providers["Model providers<br/>through the agents' own logins"]
  Assistant["An assistant outside<br/>through a tunnel that starts a command"]
  Archivist["The archivist (optional)<br/>the memory, its own MCP server"]
  GitHub["GitHub, or another SSH git host<br/>repositories, deploy keys"]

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
  Assistant -- "the tunnel: JSON-RPC, no token" --> ClientMCP
  ClientMCP -- "reads its token file" --> Data
  ClientMCP -- "HTTP + the client's token, /client only" --> API
  API -- "make, revoke an access (owner token file)" --> Archivist
  Agents -- "stdio" --> Relay -- "HTTP /mcp + the session's own token" --> Archivist
  API -- "runs it, no shell, no token read" --> Gh -- "HTTPS, the owner's sign-in" --> GitHub
  API -- "git over SSH, a repository's own key" --> GitHub
  Agents -- "git over SSH, their folder's key only" --> GitHub
```

What it shows: the engine is one process that listens on 127.0.0.1 and drives a tmux server of its own; agents run
inside that server and reach the engine back only through their MCP server, with their own session's token. Why it
matters: the only network the engine and the panel use is the loopback; everything that leaves the machine is the agents' own
traffic to their providers, with the user's own logins. Trust boundary: everything runs as one user; the token is
the only thing that separates the owner's rights from a session's, and a process of the same user can still read
files in the data folder (see Constraints). Since Loop 004 a third kind of caller exists: a client from outside,
whose MCP process is started on this machine by a tunnel's client, reads that client's token from a file and calls
the engine on 127.0.0.1 under `/client` only. The tunnel carries the MCP conversation, never the engine's HTTP nor a
token. Since Loop 005 the engine may also call an archivist, when the owner names one: it makes an access for each
Claude Code or Codex session and revokes it, with the archivist's owner token read from the owner's file; each agent
reaches the memory through a relay of its own that holds only its session's token. Since Loop 006 the engine reaches
git hosts: it checks and clones a connected repository over SSH with that repository's own key, and gives the key's
path to the sessions working in its folder; for GitHub it runs the owner's own `gh` (signed in by the owner, never by
the engine) to add a deploy key and to create a repository. What is left out: the parts that stay in Agent Manager GD
(window, cloud machines) and the program that carries a tunnel (not this engine's: the engine has its MCP endpoints
only).

## Components and data flow

**Diagram: the modules of the package and what each one holds.** Scope: `manager/`, Loops 001 to 006. Last
reviewed: 2026-12-23.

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
  MCP["mcp_agents.py<br/>eight tools for agents;<br/>--client id: five or twelve for a client"]
  Clients["mcp_clients.py<br/>clients, levels, places, mask"]
  Memory["memory.py<br/>an access per session, made and revoked"]
  Relay["memory_relay.py<br/>stdio to the archivist, per session"]
  Repos["repos.py<br/>a key per repository, check,<br/>clone, branches"]
  Gh["gh.py<br/>the owner's gh, never its token"]
  Prov["provision.py<br/>policy, plan, steps taken up again"]
  Extra["review.py · usage.py ·<br/>host.py · host_history.py"]
  Client["client.py<br/>the API over HTTP"]
  Engine["engine.py<br/>record, status, start, stop"]
  Panel["panel/<br/>tree.py · app.py (Textual) · view.py"]
  Panes["panel/layout.py · pane.py<br/>the two panes in tmux"]

  Main --> Config
  Main --> API --> Sessions
  API --> Tokens
  API --> Clients
  Sessions --> Clients
  Sessions --> Memory
  Relay -. "reads memory/id.token" .-> Memory
  Sessions --> Repos
  API --> Prov
  Prov --> Repos
  Prov --> Gh
  API --> Gh
  Prov -. "policy in settings" .-> Store
  Sessions --> Store
  Sessions --> Tokens
  Sessions --> Tmux
  Sessions -. "reads" .-> Hook
  API --> Extra
  MCP -- "HTTP" --> API
  Main -. "panel" .-> Panel --> Client -- "HTTP" --> API
  Main --> Engine
  Panel --> Panes -- "-L socket" --> Tmux
```

| Part | Role | Where it keeps things |
|---|---|---|
| `__main__.py`, `config.py` | read and check the settings, refuse the live Agent Manager GD's port, socket and folder, start the server | nothing |
| `api.py` | one `ThreadingHTTPServer` on 127.0.0.1; JSON in and out; bodies capped at 1 MB; `/health` without a token; the owner's routes with the full token; a short list of routes with a session's token | `runtime/api_token` (0600, made once) |
| `sessions.py` | everything done to a session; children capped at their parent's level and file access, two levels deep, four running per root; since Loop 004 a client's start, view and screen, and the recorded stop (`stop_by`, the owner's `stop`) with what the session was doing; since Loop 010 what a client's session did since its start (`client_changes`, `client_diff`, read only, masked), the notes of a start (M28, M29, M31), the trust of Claude Code recorded for a folder the engine made (`record_trust`, M32) and a worktree refused before a first commit | `sessions/<id>/` (Claude Code settings, MCP config, permissions log, summaries) |
| `tokens.py` | a token per session, made with its tmux session, revoked at archive and removal | table `session_tokens` (SHA-256 digests only) |
| `store.py` | session records, conversations, summaries, comments, groups; columns added in place, as in the source (Loop 004: `client`, `stopped_at`, `stopped_by`, `stopped_by_name`, `stop_reason`, `final_state`, the source's own names; Loop 005: `memory`, `memory_note`, and the source's `brain_client` used for the access's id; Loop 006: the source's `repo_id`, now filled, and a `settings` table for what the owner sets at run time) | `data/sessions.sqlite3` |
| `tmux.py`, `tmux.conf` | the private server by socket name, sessions `am_<id>`, `TMUX` removed from its environment | the tmux socket |
| `hook.py` | called by the agent CLIs; writes the last event of a session; standalone, always exits 0 | `state/<id>.json` |
| `mcp_agents.py` | the MCP server agents get (stdio, protocol 2025-06-18, server name `manager`); with `--client <id>` the outside face for a client, its tools listed by its level | nothing; an agent's reads `MANAGER_SESSION_TOKEN`, a client's reads `mcp-clients/<id>.token` |
| `mcp_clients.py` | clients from outside (carried from the source at `a268bea`): made, changed and revoked by the owner; level read or drive, cap, places, repositories, profile (`level`, `remote`, `provision`); revoked ones listed on demand and removed (Loop 006); authentication by digest; `mask()` for what a client reads | table `mcp_clients` (SHA-256 digests only); `mcp-clients/<id>.token` (0600, folder 0700) |
| `memory.py` | Loop 005: the archivist's routes for accesses (`POST /mcp/clients`, `DELETE /mcp/clients/<id>`) with its owner token read from `MANAGER_MEMORY_TOKEN_FILE` at each call; a timeout of 5 s; the server a session is given | `memory/<id>.token` (0600, folder 0700); the access's id in the session's record (`brain_client`) |
| `memory_relay.py` | the memory's MCP server as a session sees it: stdio, each message posted to the archivist's `/mcp` with the session's token, read from its file at each message | nothing |
| `repos.py` | Loop 006 (carried from the source at `a268bea`): a repository by its SSH address, a key of its own made by `ssh-keygen` (ed25519), the check (`git ls-remote` with that key only), rotate, disconnect, clone, its folder's state and branches from the disk, the repository a folder belongs to | table `repos`; `keys/<id>/` (0600, folder 0700); `keys/known_hosts` |
| `gh.py` | Loop 006: the owner's `gh` (`MANAGER_GH`), run without a shell or `GH_TOKEN`: its state from `gh auth status` without the token line, the sign-in command for the owner, a deploy key added and read back, whether a repository exists, a new repository, GitHub's published host keys | nothing (gh keeps its own sign-in) |
| `provision.py` | Loop 006: the owner's policy (roots, public, write, accounts); a client's plan (every check, nothing done) and its provisioning in eight recorded steps, taken up again from the one that failed. Loop 009: the policy line `connect` (off, listed with `connect_repos`, any) and a client's connection of an existing repository, the same steps without `create`; each record has its `kind`. Loop 010: the owner's own route (`OWNER`, client id `owner`, ticked for nobody) and `made_clone`, which the trust record asks | table `provisions` (column `kind` added to an older store); the policy in `settings` |
| `review.py`, `usage.py`, `host.py`, `host_history.py` | diffs and review comments; tokens from the agents' own logs; memory and processor from `/proc` | `data/host_history.sqlite3` |
| `engine.py` | the engine as a process: the record it writes when it listens, telling it is this data folder's engine (pid alive with the same start mark, `/health` with the same instance id), a start in the background for the panel, a stop by that pid | `runtime/engine.json`, `runtime/engine.log` (both 0600) |
| `client.py` | a client of the API in the standard library: 127.0.0.1 only, the token held and never printed, errors by kind (down, timeout, refused, http) | nothing |
| `panel/view.py` | what the panel shows, as plain data: the tree's rows, the words of each state, a folder that fits | nothing |
| `panel/app.py` | the dialogs (new session, confirm, choose, keys), the theme, and the one screen of 0.2 (`--one-screen`): the list, one session's last lines, attach by suspending itself | `panel.json` in the data folder (the theme; the session shown last, so the next opening can give it the keys) |
| `panel/layout.py` | the panel's own tmux session `panel-<pid>` on the engine's server: two panes, a key table (Ctrl+Space, the mouse), the status line; showing a session in the right pane (`switch-client` of the nested client); the links of a screen, copied and opened. Every tmux command through `Tmux.run` or `tmux_argv`, both with `-L <socket>` | `runtime/link.txt` (0600, the last link copied) |
| `panel/pane.py` | the program of the right pane: `tmux attach` to the session chosen (a nested client, `TMUX` unset for it only); when it ends, says so and waits | nothing |
| `panel/tree.py` | the left pane (Textual): the narrow tree, its actions, the right pane following the cursor; a dialog widens the tree pane while it is open | nothing |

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

**Diagram: the two panes, and where each key goes.** Scope: `manager panel`, Loop 003. Last reviewed: 2026-12-02.

```mermaid
flowchart LR
  Term["The person's terminal<br/>tmux attach to panel-pid"]
  subgraph Server["The engine's tmux server (-L socket)"]
    subgraph PanelS["Session panel-pid · key table mgrpanel · no prefix"]
      Tree["Left pane<br/>the tree (Textual)"]
      Right["Right pane<br/>pane.py: tmux attach -t am_id"]
    end
    Agent["Session am_id<br/>the agent"]
  end
  API["Engine API<br/>127.0.0.1"]
  Term -- "Ctrl+Space, the mouse:<br/>kept by the key table" --> PanelS
  Term -- "every other key" --> Right
  Right -- "nested client" --> Agent
  Tree -- "GET /tree, actions" --> API
  Tree -- "switch-client, options, capture-pane" --> Server
```

What it shows:
- **Panes and keys:** the person's terminal is attached to a tmux session of the panel's own. Its key table keeps
  Ctrl+Space and the mouse and sends every other key to the pane in focus.
- **The right pane** is a tmux client attached to the agent's session, so what is typed there reaches the agent as in
  a terminal of its own.
- **The tree** asks the engine for everything about sessions, and asks tmux only to move the right pane's client
  (`switch-client`), to read a screen's links, and to set its options.

Why it matters:
- **Fidelity:** a session is drawn by tmux and by the person's terminal, never emulated, so colours, full-screen
  programs, paste and scrollback behave as when attaching by hand.
- **The engine's rules:** the panel cannot do anything to a session that `curl` cannot, except type into the one it
  shows, which is what attaching does.

What is left out:
- the dialogs, which zoom the tree pane over the whole window while they are open;
- the status line, which the tree sets (`@mgr_status`);
- the nudge option, by which the right pane attaches again after a session was stopped and made anew.

The choice between this, a terminal emulator inside Textual and tmux's control mode is told in
[docs/panel-and-agent-manager-gd.md](docs/panel-and-agent-manager-gd.md).

**Diagram: what `manager panel` does, from the command to the quit.** Scope: `manager panel`, Loops 002a and 003.
Last reviewed: 2026-12-02.

```mermaid
sequenceDiagram
  participant P as Person
  participant M as manager panel
  participant E as Engine API
  participant T as tmux server
  participant L as Tree (left pane)
  P->>M: manager panel
  opt nothing answers on MANAGER_PORT
    M->>E: python -m manager serve, in a session of its own, output in engine.log
    E-->>M: GET /health answers the instance id of its record
  end
  M->>T: new-session panel-pid, split, options, key table (one call, -L socket)
  M->>T: attach-session panel-pid, then destroy-unattached on
  T->>L: manager panel (MANAGER_PANEL_SESSION set): the tree
  loop every second
    L->>E: GET /tree
  end
  P->>L: down arrow
  L->>T: switch-client of the right pane's client to am_id
  P->>L: Enter
  L->>T: select-pane: the right pane
  P->>T: keys: they reach am_id
  P->>L: Ctrl+Space, q
  L->>T: kill-session panel-pid: the two panes, nothing else
  T-->>M: attach ends, manager panel returns 0
```

What it shows: the engine is started once and left running; the panel's tmux session lives only as long as its
terminal (`destroy-unattached`, set at attach) or until `q`. Why it matters: quitting the panel, or closing its
terminal, never stops the engine or a session.

- **Optional, and only there.** Textual is imported by `manager/panel/app.py` and `manager/panel/tree.py`, when
  `manager panel` runs; a test imports the engine, the API, the MCP server, the client and the panel's package and
  finds no `textual` or `rich` module loaded. Without it the command exits 6 with the install line.
- **Only the engine's socket.** Every tmux command of the panel names it; a test puts a `tmux` first on the PATH that
  writes each command down, and finds none without `-L <socket>`. The panel's own session is named `panel-<pid>`; the
  engine lists `am_` sessions only.
- **The token** is read from `runtime/api_token`, kept by the client, and never put on a screen or in a
  notification.

## The second flow: a client from outside starts, drives and stops a session

**Diagram: an assistant through a tunnel, from its first message to the recorded stop.** Scope: the `/client` path,
Loop 004. Last reviewed: 2026-12-23.

```mermaid
sequenceDiagram
  participant G as Assistant outside
  participant C as Client MCP process (--client id)
  participant E as Engine API
  participant T as tmux server
  G->>C: start_session name Fix, prompt Fix the cart
  C->>E: POST /client/sessions with the client's token
  E->>E: level drive, place known, cap, running limit
  E->>T: new-session am_S in the place, first message on its command line
  E-->>C: 201, reduced view, notes on what was lowered
  G->>C: read_screen S
  C->>E: GET /client/sessions/S/screen
  E-->>C: the screen, masked
  G->>C: stop_session S, reason
  C->>E: POST /client/sessions/S/stop
  E->>E: S was started by this client
  E->>E: record who, when, why, the last screen masked
  E->>T: kill-session am_S
  E-->>C: stopped, nothing deleted
```

What it shows: every rule is the engine's (level, place, cap, the running limit, which sessions a client reaches),
checked from the client's token on each call; the MCP process only relays. Why it matters: the process is started by
a program the owner does not control (the tunnel's client), so it holds nothing more than the client's own token.
What is left out: `wait_for_session`, which is a loop of the MCP process on the same routes, and the owner's
requests that make the client (`POST /mcp-clients`).

## The third flow: each session its own access to the memory

**Diagram: a lead and its child each get an access; removing the lead takes back its own.** Scope: `memory.py`,
`memory_relay.py`, `sessions.py`, Loop 005. Last reviewed: 2026-12-23.

```mermaid
sequenceDiagram
  participant O as Owner
  participant E as Engine
  participant A as Archivist
  participant L as Lead (Claude Code)
  participant R as Lead's relay
  O->>E: POST /sessions Lead
  E->>A: POST /mcp/clients, owner token from its file
  A-->>E: access a1 and its token
  E->>E: token to memory/lead.token, id in the record
  E->>L: start, its MCP configuration names the relay and the token file
  L->>R: tools/call search
  R->>A: POST /mcp with the lead's own token
  A-->>R: results
  L->>E: start_session Helper (the lead's session token)
  E->>A: POST /mcp/clients for Lead › Helper
  A-->>E: access a2, the child's own
  O->>E: DELETE /sessions/Lead
  E->>A: DELETE /mcp/clients/a1
  E->>E: memory/lead.token deleted, a2 untouched
```

What it shows: the access is made at the launch, by the engine, for every Claude Code or Codex session whoever starts
it; the agent never sees the owner token, and its relay holds only its session's token, read from a file at each
message. Why it matters: what a child proposes carries its own name, and taking a session away cuts its access alone.
What is left out: archive (takes the access back like a removal; a session brought back gets a new one), a start with
the archivist down (the session starts without the memory and its record says why), and a stop (keeps the access).

## The fourth flow: a client creates a repository, stopped midway and taken up again

**Diagram: create_repo through a client's MCP process, a step refused once, the same call again.** Scope:
`provision.py`, `repos.py`, `gh.py`, Loop 006. Last reviewed: 2026-12-23.

```mermaid
sequenceDiagram
  participant C as Client's MCP process
  participant E as Engine
  participant G as Owner's gh
  participant H as GitHub
  C->>E: POST /client/repos plan (newapp)
  E->>G: auth status, repo view, api meta (read only)
  E-->>C: ready, every check, nothing made
  C->>E: POST /client/repos (newapp)
  E->>G: repo create newapp --private
  G->>H: HTTPS, the owner's sign-in
  E->>E: folder in the owner's root, its own key, GitHub's host keys
  E->>G: repo deploy-key add key.pub
  G-->>E: refused (an error of GitHub)
  E-->>C: partial, stopped at deploy_key, why, call again
  C->>E: POST /client/repos (newapp), the same call
  E->>G: repo deploy-key add key.pub (read only)
  E->>H: git clone over SSH, its own key, host key checked
  E->>H: git ls-remote with that key only
  E->>E: ticked for the client
  E-->>C: done, eight steps
```

What it shows: the plan and every step run in the engine, under the owner's policy, with the owner's `gh`; each step
is recorded before the next, so a failure leaves a record that the same call takes up from the step that failed
(the repository is made once). Why it matters: a client outside the machine can make a repository without a person at
the keyboard, and nothing is made twice or taken over. What is left out: the refusals before any step (a repository
that exists, a folder that is not empty, public or writing not allowed by the policy) and `start_session` with
`"repo"` afterwards (the session's git uses the new key).

Since Loop 009 the same flow serves `connect_repo` for a repository that exists: `POST /client/repos/connect` (and
`/plan`), no `repo create`, the plan reading in addition the owner's line `connect` and whether his sign-in is an
admin of the repository (`gh repo view --json viewerPermission`); then the seven steps from `folder`, recorded and
taken up again the same way. The diagram is unchanged but for its first steps.

Since Loop 010 the owner runs the same flow himself (`POST /provisions/plan`, `POST /provisions`, his token), recorded
as `owner`; its last step ticks the repository for nobody. When a client then starts Claude Code in the clone, or in a
worktree the engine makes beside it, the engine writes the tool's trust for that folder before the program starts, so
the session does not wait on the tool's question. No step of this flow, and no client tool, pushes, merges, tags or
opens a pull request: a coding session publishes from its clone.

## Constraints and trade-offs

- **Secrets by name, no vault** (Loop 008). `secretgate.py` checks names, runs the owner's provider, keeps each start's
  values with a single-use ticket in memory, and writes the journal (table `secret_journal`); `secret_launch.py` trades
  the ticket and execs the program. The values are asked in `create`, `restart` and `_launch` (resume) before the tmux
  call, so a provider that cannot give them changes nothing.

- **A client's launch parameters have two keys** (Loop 007). `full` for a client needs the engine's setting
  `MANAGER_CLIENT_FULL`, read from the environment at the start and never changeable through the API, and the cap the
  owner's token sets; the profile's `access` and `sandbox` are a floor that `client_start` raises a call to, and
  `access_for` and `os_sandbox_for` keep for children. `Sessions.client_applies` is the one description of what
  applies to a client, used by the owner's `GET /mcp-clients` and the client's `my_profile`.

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
  it outlives the panel); a stop is by pid, after the record and `/health` agree, never by name. The record also
  names the engine's tmux socket and `TMUX_TMPDIR`, so the panel builds its panes on that server.
- **The panel inside tmux** (Loop 003):
  - **No new dependency:** the session pane is a real terminal, through tmux, which is already required.
  - **One key is the panel's:** Ctrl+Space. Inside the session pane, Ctrl+B is tmux's prefix, as when attaching by
    hand.
  - **Switching sessions:** the right pane's client moves to another session (`switch-client`). It is not a new
    attach, and Agent Manager GD's way, one terminal kept per session, is not needed.
- **Clients from outside** (Loop 004):
  - **Places, and since Loop 006 repositories.** The owner names folders for a client, and since Loop 006 ticks
    connected repositories for it too. A client sees their names only.
  - **Limits for a small machine.** `MANAGER_CLIENT_MAX_RUNNING` (2 by default) counts a client's sessions and those
    started under them; the agents' own limits (four running under one root, two levels) still apply under it. The
    source sets no such limit; the default is a proposal for a machine of 1 GB, the owner's to decide.
  - **No push or merge by default** for a client's sessions (`MANAGER_CLIENT_GIT=off`), unlike the source; the
    owner's per-session choice wins either way. Also the owner's to decide.
  - **A first message of at most 4000 characters**, the engine's own limit for any first message (the source allowed
    a client 8000).
  - **Left out of the source's client:** sessions lent by the owner, experts, the Second Brain, MCP servers given to a
    session.
- **The memory** (Loop 005):
  - **The engine calls the archivist itself**, as Agent Manager GD does, rather than a program named in the settings
    (the hosted lab's directive left the shape to the engine). Other servers for a session are a later loop.
  - **A relay, not an HTTP server in the configuration:** Claude Code and Codex both start stdio servers, and the token
    stays in a file instead of a configuration or a command line.
  - **A start never waits more than 5 s** on the archivist; without an access the session starts and says why.
  - **Same user, same files** applies to the memory tokens too (M10): Claude Code is denied the folder, Codex and
    shells are not.
  - **Taken back at archive and remove, kept at a stop:** a stopped session is resumed with the same access.
- **Repositories and GitHub** (Loop 006):
  - **The key follows the folder:** a session whose folder is a connected repository's clone, a folder inside it or a
    worktree of it gets that key's path in `GIT_SSH_COMMAND`; no other key, and none elsewhere. A client's session, or
    one under it, only for a repository ticked for that client.
  - **The owner's `gh`, not a token of the engine's:** the engine never holds a GitHub token; what it can do on GitHub is
    what the owner's sign-in allows. On a machine without a keyring that sign-in is a plain file of the same user
    (finding M10).
  - **Read-only deploy keys by default** in the provisioning policy, unlike the source (write by default there):
    matches a client's sessions not pushing by default. The owner's to change.
  - **A settings table** for what the owner sets at run time (the policy); environment variables stay for what is set
    before the start.
  - **Stand-ins in the tests:** no real key, no real `gh`, no network; `ssh` is a stand-in host that serves local bare
    repositories to deploy keys only.
- **Standard library only** for the engine; tmux is the one program required; git for review and worktrees. The
  panel's library is the optional extra.
- **Carried code is not type-checked yet** (`mypy` covers `config.py`, `tokens.py`, `client.py`, `__main__.py`,
  `memory.py`, `memory_relay.py`, `repos.py`, `gh.py`, `provision.py`, `panel/`, `tools/`): typing the other carried
  modules would rewrite them; it is in the backlog.
