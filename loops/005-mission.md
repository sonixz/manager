# Loop 005 — Each session gets its own access to the memory · manager

> Mission rendered by loop0 · 2026-12-23 · save as `loops/005-mission.md` before building
> Project: `manager` · Loop: `loop-005` · Repository: existing — inspect before changing · Size: medium

## Objective
When the owner names an archivist in the engine's settings, every Claude Code or Codex session the engine starts (by the owner, by an agent through start_session, by a client from outside) gets an access of its own to the memory: the engine asks the archivist for it at the launch, gives the session the memory's MCP server through a small stdio relay that reads the session's token from a file, and revokes the access when the session is archived or removed. A session the archivist could not serve starts anyway, without the memory, and its record says why.

## Context
- Finding M1 of the hosted lab: a session cannot be given the archivist's MCP at its start; today a child uses its parent's access through the parent's folder, so what it files carries the parent's name and the parent's removal cuts the whole family.
- The desktop app (Agent Manager GD, read only) does this with brain.py: POST /mcp/clients at the start (level propose_items), DELETE /mcp/clients/<id> at the removal, the archivist's relay for stdio.
- The archivist (owner's public repository, MIT): POST /mcp/clients {name, level} answers id and token; DELETE /mcp/clients/<id> revokes; POST /mcp takes a bearer token; levels read, propose_items, propose_changes.
- On the hosted lab the archivist answers on the machine's own address, with an owner token kept in a file.
- Loop 004 (0.4.0) is verified by the lab (34 of 34 lines) and waits for the owner's acceptance; its three proposals stand as defaults.

## Request (user’s words)
> Relayed on 2026-12-23 by the hosted lab's session (said in French, put in English): keep the work going, and say only what blocks. The next row of the directive: each session's own access to the memory. At a start the manager asks the archivist for an access, gives the session the archivist's MCP, and takes the access back when the session is removed, so that a child has its own.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- A session's access is its own: what a child files carries its own name, and removing a session cuts only its own access.
- The archivist's owner token never reaches a session: not on a command line, not in an environment variable, not in a file of the session's folder; Claude Code sessions are denied reading the file that holds it and the folder of the sessions' tokens.
- A start never fails because the memory is down or slow: the session starts without it, and says so.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Where the engine talks to the memory:** The engine itself calls the archivist's own routes (as the desktop app does), not a program named in settings — The parent session's relay of the owner's word names the archivist; one shape, tested; a hook program stays possible later for other servers.
- **The memory's level for a session:** propose_items by default (read, search, propose new items that wait for the owner), a setting — The desktop app's level; the owner's to change.
- **How the session reaches the memory:** A stdio relay reading the session's token file, for Claude Code and Codex alike — No token in a configuration file or on a command line; Codex and Claude Code both start stdio servers.
- **When the access is taken back:** At archive and at remove; a stop keeps it (the session may be resumed)

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loop 004 waits for the owner's acceptance; its three proposals stand as defaults.
- A real tunnel and a real assistant on a client; a real Codex session.
- The one-screen panel test that fails with an empty HOME.
- The suite on Python 3.13 and CI.
- Finding M12: no route removes a revoked client (backlog).

## Scope
- Settings MANAGER_MEMORY_URL (the archivist's address; empty: off), MANAGER_MEMORY_TOKEN_FILE (a file holding its owner token), MANAGER_MEMORY_LEVEL (read, propose_items, propose_changes; default propose_items), MANAGER_MEMORY_NAME (the server's name an agent sees; default memory), checked by manager config and doctor.
- A module memory.py: ask the archivist for an access (named after the session and where it comes from), revoke one, a timeout of a few seconds; the token written to <home>/memory/<id>.token (0600, folder 0700), never kept elsewhere.
- A stdio relay, manager/memory_relay.py, carried in spirit from the archivist's relay: reads the session's token file at each message and posts to the archivist's /mcp.
- At every launch of a Claude Code or Codex session (create, restart, resume, fork) the session has an access or gets one; the MCP configuration written for it names the relay; at archive and remove the access is revoked and its file deleted.
- The owner may start a session without the memory (memory: false); a child follows its parent; a client's session gets one like any other.
- The record shows memory: given or not, and why not; GET /tree answers the family limits (M9) and whether the memory is on.
- Deny rules for Claude Code: <home>/memory/** and the owner token file.

## Out of scope
- Running sessions as another user than the engine's (the rest of M10).
- Other MCP servers given to a session (the method's public server, the owner's own list).
- Repositories and GitHub; a route to remove a revoked client of the manager (finding M12, backlog).

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Tests use a stand-in archivist (an HTTP server in the test) and stand-in agents; no real agent, no real key. Any engine or archivist started for the run has its own port, tmux socket and data folder, and is stopped by its own pid.

## Acceptance criteria
- [ ] With a stand-in archivist, a Claude Code session started by the owner has a memory server in its MCP configuration that runs the relay, whose tools/list reaches the archivist with that session's own token; the configuration holds no token.
- [ ] A child started through start_session gets an access different from its parent's; removing the parent revokes the parent's access only.
- [ ] Archive and remove revoke the access (the stand-in archivist records the DELETE) and delete the token file; resume of an archived session gets a new one.
- [ ] With the archivist down or slow, the session starts within the timeout, without the memory server, and its record says why.
- [ ] With MANAGER_MEMORY_URL empty, nothing changes from 0.4.0 (no memory server, no call).
- [ ] The owner token appears in no session file, command line or environment (tests search them).
- [ ] A real run: the engine on its own port, socket and folder, the real archivist from its repository in a scratch copy with its own data folder (or a stand-in if it cannot run offline), a stand-in agent; transcript in docs/run-loop-005.md.
- [ ] The full suite passes as before (the known panel failure apart); ruff, mypy and the public check clean.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/005-mission.md` and the report as `loops/005-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-005.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A session can still read another session's token file through a program of its own (same user: M10); the deny rule covers Claude Code's own tools only.
- A slow archivist slows every start by up to the timeout.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/005-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-005"
}
```
