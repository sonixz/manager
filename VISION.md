# VISION · manAIger

One page that changes only when the owner says so. Later loops read it first.

**What is the owner's here.** The owner's decisions for this project were relayed by the piloting session; no words
of the owner were quoted, so none are quoted here. Each one is marked **Owner**, with its date. Everything else on
this page is marked **Assumption**: a proposal written for the owner to confirm, change or strike.

## Why it exists

- **Owner (2026-12-02):** do with Agent Manager GD what was done with Second Brain GD and Archivist: take its engine
  out into a project of its own.
- **Owner (2026-12-02):** the cut is the headless engine with its agents' MCP server; a terminal panel comes next.
- **Assumption:** people who run several coding agents (Claude Code, Codex) on one Linux or WSL machine need them to
  outlive a window, to be seen at a glance (working, asking, done) and to be able to hand work to each other, without
  a desktop app, a native build or a cloud account.

## For whom

- **Assumption:** first the owner; then developers who already use tmux and a coding-agent CLI in a terminal.

## The promise, in one sentence

- **Assumption:** your coding agents run in a tmux server of their own, on your machine only, and an agent can start
  and steer helpers of its own without ever getting more rights than you gave it.

## What success looks like

- **Assumption:** from a fresh clone, a running engine and a first session in five commands; an agent that starts a
  child, writes to it and reads its result through MCP; the owner's own sessions never disturbed by a trial.

## What it will never be

- **Assumption:** a service on a network (it binds 127.0.0.1 and trusts its token holder).
- **Assumption:** a holder of the user's model logins or keys: it launches the user's own CLIs as they are installed.
- **Assumption:** something that changes the user's own Claude Code or Codex configuration: every option is of one
  launch only.
- **Owner (2026-12-02):** the same public face as Archivist (a site, a devlog). First the work happened in a private
  working repository and `manager` received one prepared commit; since that commit (0.1.0), the work happens in the
  public repository itself, as with Archivist (relayed with Loop 002).

## Principles that decide trade-offs

- **Assumption:** extracted, not rewritten: kept code keeps its behaviour, and a database of Agent Manager GD opens.
- **Assumption:** the engine enforces the rules (who may write to whom), never only the client.
- **Assumption:** say only what works today; mark what is a trial and what the owner has not decided.
- **Assumption:** standard library only for the engine; one program the user installs (tmux). A client may need a
  library (the panel needs Textual), installed only as an optional extra.

## How the vision changed

- 2026-12-02 · First version, from the owner's decisions relayed by the piloting session (no words quoted): extract
  the engine as for Second Brain GD and Archivist; two repositories, a private working one, then one clean commit to
  `manager`; cut A; the brand manAIger, the repository `manager`, the package and the command `manager`.
- 2026-12-02 · The owner asked for the public face: a site, a devlog, tags, and a prepared first commit for `manager`.
- 2026-12-02 · manAIger 0.1.0 is public; the work goes on in the public repository. The owner decided Loop 002: a
  terminal panel, the same idea as Archivist's, and one real Claude Code session in a trial engine.
