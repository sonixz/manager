# PRODUCT · manAIger

What the product does, for whom. It serves [VISION.md](VISION.md) and does not restate it. Facts are what the code
of Loops 001 and 002 does; anything else is marked as an assumption.

## The problem

- A coding agent in a terminal dies with its terminal, and several of them are hard to follow: which one works,
  which one waits for an approval, which one is done.
- An agent that wants to hand a sub-task to another agent has no safe way to do it: either it gets nothing, or it
  gets everything the owner has.
- An assistant the owner speaks to elsewhere (by voice, on a phone) cannot reach the sessions on the machine at all,
  unless it is given the owner's own key.
- An agent started by the manager does not see the owner's memory, or sees it only through its parent's access: what
  it files carries its parent's name, and taking the parent away cuts the whole family.
- A session that works in a repository needs a way to push and pull that opens that repository only; and an
  assistant that starts a new project needs a repository made for it, without the owner at the keyboard and without
  the owner's GitHub key in its hands.
- **Assumption:** the people who feel this most run Claude Code and Codex side by side on one Linux or WSL machine.

## Users

| Who | What they do with it | Status |
|---|---|---|
| The owner, in a terminal | starts the engine, starts sessions through the API, attaches with `tmux -L <socket> attach` | Loop 001 |
| The owner, in the panel | sees the tree and the states beside the selected session's real terminal, types into it, moves with Ctrl+Space; starts, stops, archives, restarts, renames, moves, resumes, forks, wraps up, removes; copies a link | Loop 002; from one command, Loop 002a; two panes, Loop 003 |
| An agent in a session | lists sessions, starts children, writes to them, waits for them, through the `manager` MCP server | Loop 001 |
| A client program (the panel is the first; maybe the Godot app later) | calls the local API with the owner's token | the panel since Loop 002 |
| A real Claude Code session | listed, started a shell child, wrote to it, was refused on a stranger | tried once, Loop 002 ([docs/real-agent-loop-002.md](docs/real-agent-loop-002.md)) |
| An agent with the memory | searches the owner's memory and proposes items to it, under an access of its own session, through the server the engine gives it | Loop 005, with a real archivist and stand-in agents ([docs/run-loop-005.md](docs/run-loop-005.md)) |
| An assistant outside the machine (through a tunnel that starts a command) | a client the owner made: at level read it looks; at level drive it starts Claude Code or Codex in the places named for it, with a first message, writes to them, waits, stops them | Loop 004, with a stand-in agent and no real tunnel ([docs/run-loop-004.md](docs/run-loop-004.md)) |
| A session in a repository | fetches and pushes with that repository's own key, given by the engine because its folder is the repository's | Loop 006, against a stand-in host ([docs/run-loop-006.md](docs/run-loop-006.md)) |
| An assistant allowed to create repositories | plans and creates a private GitHub repository in a root the owner named, with a read-only deploy key, then starts sessions in it; a step that fails is taken up again by the same call | Loop 006, with stand-ins for GitHub's CLI and host |

## Value

- Sessions that outlive the engine and its clients (tmux keeps them), with their state told by the agents' own hooks.
- One local API for everything the owner does to a session: levels, file access, git rights, resume, fork, review,
  wrap-up, archive.
- An assistant outside the machine that drives sessions with a key of its own, a level, places and limits the owner
  set, and that the owner revokes in one request.
- Every agent with the owner's memory, under its own name, given and taken back by the engine, without ever holding
  the memory's owner key.
- A key per repository, used only by the sessions in that repository's folder; new repositories made under rules the
  owner set beforehand, with his own GitHub sign-in, which the engine never reads.
- Agents that delegate within limits the engine enforces: a child never above its parent's level or file access, at
  most two levels deep and four running under one root, and a session's token writes only to its own children.

## Product principles

- The user's own CLIs and logins: never a key of ours, never a change to the user's configuration.
- The engine decides who may do what; clients only ask.
- An engine never touches another one on the same machine (Agent Manager GD's port, socket and folder are refused).

## Measurable goals (Loop 001)

| Goal | Measure | Result |
|---|---|---|
| Clone to running engine | commands in the README's quick start | 4 (clone, start, token, a call) |
| Carried behaviour | tests of the source that go with the kept parts | 66 of 70 pass unchanged or adapted; 4 left out (orchestrator) |
| Child rule in the engine | a session's token refused on a stranger's route, over HTTP | tested |
| Nothing of the source's left-out parts | imports or calls of left-out modules, Windows programs, a cloud vendor or a model API in the package | 0, tested |

## Measurable goals (Loop 002)

| Goal | Measure | Result |
|---|---|---|
| From a running engine to the tree | time from `manager panel` to the list on screen | 0.46 s (docs/panel-run-loop-002.md) |
| Start a shell from the panel | keys | 3 steps: n, a name, Enter |
| Readable at 80 x 24 | name, state and tool of each row whole | tested; only the folder is cut, from the left |
| The engine without the panel's library | modules of Textual or Rich loaded by the engine, the API, the MCP server, the commands | 0, tested |
| A real agent and the token rule | refused on a stranger by the engine, with its own token | yes, once |

## Measurable goals (Loop 002a)

| Goal | Measure | Result |
|---|---|---|
| From a fresh clone to the panel | commands after the install | 1 (`manager panel`), the list 0.78 s after it, the engine's start included |
| A tool that is not installed | dead sessions made by choosing it | 0: refused, with how to get it |
| An agent's menu on a session's screen | keys to answer it without attaching | the arrows, Enter, Tab and 1 to 3 pass straight |

## Measurable goals (Loop 003)

| Goal | Measure | Result |
|---|---|---|
| Type into an agent | keys before typing, from the panel's start | 1 (Enter on the session), then everything typed reaches it |
| Move between the tree and the session | keys to learn | 1, Ctrl+Space, always on screen (a click also works) |
| See another session | time from the key to the right pane showing it | 0.23 s in the test, 0.12 s of it waiting for the cursor to rest |
| Copy a login link | keys from the tree | 2 (`l`, Enter), a long link whole, never selected across wrapped lines |
| Answer an agent's approval | keys, from the session pane | the agent's own (Enter), as in a terminal: tried with a real Claude Code session |
| Type into a session just made | keys between Enter in the dialog and the first word reaching it | 0: it gets the keys, and the status line says so |

## Measurable goals (Loop 004)

- An assistant outside the machine reaches the engine through one command the owner pastes into its tunnel, with no
  key in it: made in one request, checked by running that command exactly as listed.
- A read client sees three tools and every session reduced and masked; a drive client eight, and starts, writes to,
  waits for and stops only its own sessions; each refusal says why and what would allow it (tests, and the run in
  docs/run-loop-004.md).
- Every stop (the owner's, an agent's, a client's) leaves who, when and why on the session until it starts again.

## Measurable goals (Loop 005)

- With an archivist named in two settings, every Claude Code or Codex session started by anyone has the memory at its
  start under an access of its own, and a child's proposal is filed under the child's access (the run).
- Removing or archiving a session takes back its access, and only its own (tests, the run).
- A start never waits more than 5 s on the memory; without it the session starts and says why.
- The archivist's owner token is found in no session's file, command line or environment (tests).

## Measurable goals (Loop 006)

- From an SSH address to a repository the sessions can use: three requests (connect, deploy key, clone), each answered
  in under a second against the stand-ins (docs/run-loop-006.md).
- A client allowed to provision makes a repository in one call, eight steps recorded; after a refused step, one more
  call finishes it, and the repository is made once (tests, the run).
- Loop 009: where the owner's policy allows it, a client connects one of his existing repositories in one call, seven
  steps recorded; with the policy line off (the default) nothing is made and the refusal names `connect` (tests, the
  run in docs/run-loop-009.md).
- Loop 010: a client reads what its session did in two calls, the names then the diff it asks, masked, cut where it
  asks; no client tool publishes work; a session in a clone the engine made starts without the tool's question of
  trust (tests, the run in docs/run-loop-010.md).
- No private key and no GitHub token in any answer, record or log (tests search them; the run's outputs too).
- A session gets a repository's key only in that repository's folder, and a client's session only for a repository
  ticked for it (tests).

## User journey

**Diagram: from a task too big for one agent to a result the owner reads.** Scope: Loop 001, one machine, the owner
and agents. Last reviewed: 2026-12-02.

```mermaid
flowchart LR
  need["Need: a task that one agent<br/>should split and hand out"]
  start["The owner starts the engine<br/>and a Claude Code session"]
  delegate["The agent calls start_session:<br/>a child in the same tmux server"]
  steer["It writes to its child,<br/>waits, reads its screen"]
  refuse["Writing to a stranger:<br/>refused by the engine"]
  watch["The owner sees every state<br/>and attaches with tmux"]
  benefit["Benefit: work handed out within<br/>limits the owner keeps"]
  need --> start --> delegate --> steer --> benefit
  delegate -.-> refuse
  steer --> watch --> benefit
```

What it shows: the path Loop 001 makes possible, from the owner's need to work delegated by an agent, and the one
refusal the engine itself enforces. Why it matters: it is the reason the per-session tokens exist; before, the rule
lived in the agent's MCP client, which held the owner's full token. What is left out: approvals (the owner presses
keys, an agent cannot) and the Brain (proposed). Since Loop 003 the owner's side of this path is the panel: the
states in the tree, the child under its parent, and the session itself beside them, answered by typing there.

## Non-goals

- A web page, a native window, or a terminal emulator inside the panel (the session pane is tmux, drawn by the
  person's own terminal).
- Cloud machines, experts, secrets, the orchestrator, voice (left in Agent Manager GD;
  each may come back by name in a loop of its own).
- macOS and native Windows.

## Assumptions

- **Assumption:** the user installs tmux and their agent CLIs themselves; the engine never installs anything.
- **Assumption:** Codex passes its environment to the MCP servers it starts, as Claude Code does, so the `manager`
  server finds its session's token; not tried yet (Claude Code was, in Loop 002: it does).
