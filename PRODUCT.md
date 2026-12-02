# PRODUCT · manAIger

What the product does, for whom. It serves [VISION.md](VISION.md) and does not restate it. Facts are what the code
of Loop 001 does; anything else is marked as an assumption.

## The problem

- A coding agent in a terminal dies with its terminal, and several of them are hard to follow: which one works,
  which one waits for an approval, which one is done.
- An agent that wants to hand a sub-task to another agent has no safe way to do it: either it gets nothing, or it
  gets everything the owner has.
- **Assumption:** the people who feel this most run Claude Code and Codex side by side on one Linux or WSL machine.

## Users

| Who | What they do with it | Status |
|---|---|---|
| The owner, in a terminal | starts the engine, starts sessions through the API, attaches with `tmux -L <socket> attach` | Loop 001 |
| An agent in a session | lists sessions, starts children, writes to them, waits for them, through the `manager` MCP server | Loop 001 |
| A client program (the terminal panel of Loop 002; maybe the Godot app later) | calls the local API with the owner's token | the API exists; no client yet |

## Value

- Sessions that outlive the engine and its clients (tmux keeps them), with their state told by the agents' own hooks.
- One local API for everything the owner does to a session: levels, file access, git rights, resume, fork, review,
  wrap-up, archive.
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
keys through the API, an agent cannot), the terminal panel (Loop 002) and the Brain (Loop 003, proposed).

## Non-goals

- A window, a web page or a native terminal in this loop (the panel is Loop 002).
- Cloud machines, repositories and deploy keys, experts, secrets, the orchestrator, voice (left in Agent Manager GD;
  each may come back by name in a loop of its own).
- macOS and native Windows.

## Assumptions

- **Assumption:** the user installs tmux and their agent CLIs themselves; the engine never installs anything.
- **Assumption:** Codex passes its environment to the MCP servers it starts, as Claude Code does, so the `manager`
  server finds its session's token; not tried in Loop 001 (no real agent was run).
