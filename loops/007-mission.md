# Loop 007 — Launch parameters for a client's sessions · manager

> Mission rendered by loop0 · 2026-12-23 · save as `loops/007-mission.md` before building
> Project: `manager` · Loop: `loop-007` · Repository: existing — inspect before changing · Size: medium

## Objective
The owner can let a client from outside start sessions at the level full on a machine he declares a sandbox, and never elsewhere. A client's profile holds a file access (open, contained, read-only) and the operating system's sandbox as the defaults and the floor of every session it starts; start_session takes access and sandbox within them. The owner's API says what applies to each client (finding M13). The report answers how an unattended session avoids stopping on a question, and how the engine could stop needing the memory's owner token.

## Context
- The hosted lab's map of how the desktop app launches and fences a session (sections 2 to 5 and 13 of its harness note): step B, launch parameters end to end.
- Today a client's cap stops at auto on purpose (CAPS in mcp_clients.py); the owner's own sessions already have five levels, three file accesses and the sandbox switch (Loops 24, 29, 30 of the source).
- Claude Code refuses its no-permission flag as root; deny rules and the two keys written for contained hold in every mode.
- Claude Code 2.1.357's own help: the prompt target none works with --print only; dontAsk is a permission mode.
- The lab's findings M14 to M16 stay in the backlog; M13 is this loop's.

## Request (user’s words)
> Relayed on 2026-12-23 (evening) by the hosted lab's session, in substance: always launch the outside assistant's sessions with skip permission, as a parameter, since the machine is a sandbox; remote control; hardening at the folder level — by default a session reads and writes in its folder and does not read outside, it does not ask, it gets an access denied and goes on; the start_session endpoint takes these parameters, with a role; dedicated machines for responsible professionals; above all, start these sessions with these permissions in folders and repositories managed with git.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- A client never gets more than the owner gave: its cap, its access and its sandbox are set by the owner's token only; a call can narrow them, never widen them.
- Full for a client needs two things: the engine's setting that says the machine is a sandbox (off by default) and the owner's cap full on that client; with the setting off a stored full acts as auto and the owner's view says so.
- A session a client starts is never less restricted than its profile's access and sandbox, nor than its parent.
- The owner's API tells, for each client, everything that applies to its sessions, in one answer.
- No vendor is named in the engine.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **How full is lifted for a client:** An engine setting, MANAGER_CLIENT_FULL, off by default, plus the cap full that only the owner's token sets — The setting is the machine's statement that it is a sandbox, read at start and never changeable through the API; the cap is the owner's choice per client. One without the other gives auto.
- **A client's default file access:** contained, as the owner described it (reads and writes in its folder, a refusal outside) — His words; the owner sets open or read-only per client.
- **A level that never asks:** Not built: reported — The prompt target none is for --print only; dontAsk needs allow rules decided with the owner and tried with the real tool.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loops 004, 005 and 006 wait for the owner's acceptance; 005 and 006 are local.
- The two public-check findings in the saved Loop 006 mission.
- The real tool at full under an ordinary user, the real gh and GitHub: never in tests.
- The lab's M14 to M16.

## Scope
- mcp_clients.py: the cap full allowed when the engine says so; a profile with access and sandbox; a stored full shown as auto when not allowed.
- config.py: MANAGER_CLIENT_FULL (on or off, off by default) in config, manager config and .env.example.
- sessions.py: client_start takes access and sandbox within the profile, the level full within the cap, lowered with a note when the engine runs as root for Claude Code; one description of what applies to a client, used by my_profile and the owner's API.
- api.py: GET /mcp-clients and GET /mcp-clients/<id> carry what applies (M13).
- mcp_agents.py: start_session takes access and sandbox; the level list includes full.
- Tests, documents, the report with the answers on unattended sessions and on the memory's owner token.

## Out of scope
- Running sessions as another user: the lab's work.
- A level dontAsk or a role that may install.
- Push and merge per client (the engine's setting stays).
- Publishing anything.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Build:** Store, settings, start, owner view, MCP tool; tests for each rule.
- **Validate:** Tests use stand-ins for the tools and never start the real one; any engine started has its own port, tmux socket and data folder.

## Acceptance criteria
- [ ] With MANAGER_CLIENT_FULL off, POST /mcp-clients with cap full is refused, and a stored full reads auto with a note.
- [ ] With it on, a client at cap full starts a session at full; one at cap auto asking full gets auto and a note.
- [ ] A client whose profile access is contained cannot start an open session: it gets contained and a note; it can ask read-only.
- [ ] A profile with the sandbox on refuses a start when bubblewrap is missing, and never starts a session without it.
- [ ] GET /mcp-clients says, for each client, its cap and whether full is allowed, its access, its sandbox, its limits, push and merge, its places and repositories.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/007-mission.md` and the report as `loops/007-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-007.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The real tool at full and the sandbox are not tried here; the flags follow the documents and the help of 2.1.357.
- The ask level's flag value default is not in 2.1.357's listed choices (manual is): to check with a real start.
- A session running as the same user as the engine can read the files of that user, the memory's owner token included.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/007-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-007"
}
```
