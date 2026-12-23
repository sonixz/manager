# Loop 008 — Secrets given to a session, by name · manager

> Mission rendered by loop0 · 2026-12-23 · save as `loops/008-mission.md` before building
> Project: `manager` · Loop: `loop-008` · Repository: existing — inspect before changing · Size: medium

## Objective
A session holds the names of the secrets it needs, set by the owner at its start or from its next start. At each start the engine asks a provider the owner configures for the values, refuses the start before anything is made when the provider cannot give them (with its own sentence, such as the vault is closed), and hands them to the program through a launcher and a single-use ticket: in no file, not in tmux's environment, not on a command line. A journal says what was given to which session, never a value. The engine keeps no vault. A client from outside gets a secret only when its profile names it. The report answers what it would take to run the engine under a user apart from its sessions.

## Context
- The desktop app's way (the hosted lab's restudy, E.4): names in the session's record, a launcher that trades a single-use ticket of 90 seconds on the machine's own address for the values, a journal without values.
- The hosted lab's vault is its console's, sealed, open only while the owner's password opened it; the engine must have no vault of its own.
- The engine already has a secrets column on sessions that nothing reads.
- On the lab's machine the engine and every session are one ordinary user since 21:28 UTC.
- The memory is on by default for every session when the engine is given an archivist (Loop 005).

## Request (user’s words)
> Relayed on 2026-12-23 by the hosted lab's session, in substance: in the desktop app secrets can be injected into sessions, assigned to sessions; and he does not like secrets lying in files in clear text. Also, at 22:05 UTC: every session started should be connected to the memory on this machine unless said otherwise.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- A secret's value is never written by the engine: no file, no database, no log, no answer, no tmux environment, no command line; it lives in the engine's memory from the provider's answer until the launcher takes it, 90 seconds at most.
- A start that needs a secret the provider cannot give is refused before anything is made, with the provider's sentence.
- The journal names the session, the names and what happened, never a value.
- A client from outside gets a secret only when the owner named it in its profile; an agent's child gets none.
- No vendor is named in the engine.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **The provider's hook:** A command the owner names (MANAGER_SECRETS_COMMAND, an absolute path), run without a shell, given the names on its standard input, answering the values or a sentence on its standard output — The engine holds no credential for the provider: the command decides how it reaches its vault (a local address, another user through a rule of the machine). A local address with a token file would put one more token in a file the sessions' user can read.
- **When values are asked:** At the start, before anything is made, and kept in memory with the ticket until the launcher takes them — So a closed vault refuses the start instead of making a session that lacks its secrets.
- **A client's secrets:** The owner names them in its profile; start_session takes secrets, each among them; none by default — The client says what its session needs, never more than the owner allowed.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loops 004 to 007 wait for the owner's acceptance; 005 to 007 are local.
- The two public-check findings in the saved Loop 006 mission.
- The memory without the archivist's owner token; a level that never asks; M14 to M16.

## Scope
- A module for names, the provider, tickets, the journal and the values' digests for masking.
- A launcher that trades the ticket and becomes the program.
- Sessions: secrets at create, restart, resume; POST /sessions/<id>/secrets from its next start; a client's secrets from its profile.
- Routes: POST /secret-ticket without a token (the ticket is the right), GET /secrets (provider and journal, no value).
- MANAGER_SECRETS_COMMAND in config, manager config, .env.example.
- A stand-in provider in the tests; documents; the report with the answer on a user apart.

## Out of scope
- The provider's own storage: the lab's console keeps it.
- A separate account for the manager process: answered in the report.
- Forks: they copy nothing of this.
- Pushing this branch: the owner's word.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Build:** Module, launcher, sessions, routes, settings, tests.
- **Validate:** Tests use a stand-in provider and stand-in tools; any engine started has its own port, tmux socket and data folder.

## Acceptance criteria
- [ ] A session started with names gets their values in its program's environment, and MANAGER_SECRETS lists the names.
- [ ] The values are found in no file of the engine's folder, not in tmux's environment, not in the process list's command lines, not in any answer.
- [ ] A closed provider refuses the start with its sentence and nothing is made; a missing name is refused by name.
- [ ] A ticket works once and not after 90 seconds; the launcher refuses to start the program without its secrets and says why.
- [ ] A client gets only names in its profile; the journal lists given and refused, no value.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/008-mission.md` and the report as `loops/008-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-008.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The ticket is on the launcher's command line for at most 90 seconds: a program of the same user can see it and take it first; the session then does not start, and says so.
- The engine and the sessions are one user: whatever the engine receives, a session's program can obtain in the same way, the provider's command included.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/008-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-008"
}
```
