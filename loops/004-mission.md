# Loop 004 — A client from outside: its own token, two levels, its MCP face, and a stop that is recorded · manager

> Mission rendered by loop0 · 2026-12-23 · save as `loops/004-mission.md` before building
> Project: `manager` · Loop: `loop-004` · Repository: existing — inspect before changing · Size: large

## Objective
Give manager what Agent Manager GD calls a client from outside: an assistant that is not a process of this machine (ChatGPT through OpenAI's tunnel, which starts a command) reaches the engine through `mcp_agents.py --client <id>`, with a token of its own read from a 0600 file, never the engine's. A client has one of two levels: read (list, status, screen: reduced and masked) or drive (also its profile, start a Claude Code or Codex session of its own in a folder the owner named for it with a first message, write to its own sessions, wait, stop or interrupt them). Every stop through MCP — a client's and an agent's (finding M8) — is recorded: who, when, why, what it was doing and its last screen; an agent also gets a first message at a start. Version 0.4.0.

## Context
- manager 0.3.0 (986ae02) has seven MCP tools for the agents it starts, each with its session's own token (tokens.py, api.py _as_session); no client from outside, no level, no /client route (loop0 repository, saas/docs/agent-manager-restudy.md section H, read 2026-12-23).
- The source is Agent Manager GD's engine at a268bea, read only: mcp_clients.py (297 lines, standard library), the --client branch of mcp_agents.py, api.py _client (635-699), sessions.py client_view, client_screen, client_text, client_start, client_owns, client_reaches, stoppable_by, _stop_recorded, stop_by, _stopped_info, _clear_stop; five store columns (stopped_at, stopped_by, stopped_by_name, stop_reason, final_state) and client. MIT, same owner: the notices are kept.
- The tunnel does not need HTTP: tunnel-client starts a command and speaks stdio; ChatGPT's side is set to « No authentication »; the token never crosses the tunnel (finding M3 as corrected 2026-12-23).
- Repositories, GitHub and provisioning are the third row of the directive; the desktop app's client starts only in a ticked repository. Until repositories come, a client starts only in folders the owner names for it.
- The hosted lab's machine has 1 GB and no swap; a Claude Code session weighed 274 MB there (finding M8). The desktop app sets no limit on a client's sessions.
- Finding M8: an agent can start a session but not stop it, nor give it a first message through the tool (the route already takes `first`). Finding M9: the owner's stop leaves the sessions under it running.
- A live Agent Manager GD runs on the build machine (port 8790, socket agmgd, its data folder): tests use their own port, socket, data folder and stand-ins, never a real agent nor a real key.

## Request (user’s words)
> 2026-12-23, relayed by the hosted lab's session (loop0 repository, saas/docs/engine-directives.md): « la prochaine portion, là, ce serait vraiment de s'assurer que les MCP fonctionnent […] que les endpoints MCP pour le manager sont là […] puis qu'on a […] nos features de Agent Manager GD. Puis, on s'attaque au tunnel ». With the desktop app, « GPT, c'est sa seule porte d'entrée ». And: « la gestion des repos, celle-là, on doit la faire » (a later loop).

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- A client's token opens only the /client routes and only what its level allows; the engine's full token and the sessions' tokens never reach a client, and its own token never appears in a command line, a listing, a log or an answer.
- A client writes to, interrupts and stops only the sessions it started and the sessions those started; never another one, never by key presses (no approvals on the owner's behalf).
- A stop through MCP deletes nothing: the conversation and the record stay, and the session says who stopped it, when and why until it starts again.

## Decisions
### Confirmed by the user — requirements
- **Shape:** Carry the desktop app's client model: mcp_clients.py (clients, levels read and drive, cap ask/edits/auto, profile, revoke, mask), the --client face of mcp_agents.py, the /client routes; adapted to manager's layout and its per-session tokens. Loans (lent sessions), experts, the Second Brain, documenting, MCP catalogue and provisioning are left out. — The directive of 2026-12-23, first row, names these pieces.
- **Order:** This loop: the client and the recorded stop with a first message. Each session's own access to the memory (M1, M9, M10) is the next loop; repositories and GitHub the one after. — The owner's order in the directive of 2026-12-23.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Where a client starts a session:** In one of the folders the owner names for that client (« places »), shown to the client by name only, never by path; no cwd parameter. Repositories replace or join them in the repositories loop. — The desktop app uses ticked repositories, which this engine does not have yet; a list of folders keeps the same rule (only where the owner allowed) without building repositories now.
- **How many sessions a client may have running:** A setting, MANAGER_CLIENT_MAX_RUNNING, default 2: the sessions a client started plus those started under them, running at once. 0 means no limit (the desktop app's behaviour). THE OWNER'S TO DECIDE. — On a 1 GB machine a Claude Code session weighed 274 MB; two at once leave room for the engine and the memory. The agents' own limit (4 under one root, 2 levels) still applies under it.
- **Whether a client's sessions may push and merge by default:** Not by default: a client's sessions get the deny rules on git push, merge and rebase, as the orchestrator's do; the owner turns them on per session with the existing permissions route. A setting, MANAGER_CLIENT_GIT (off by default, on gives the desktop app's behaviour). THE OWNER'S TO DECIDE. — In the desktop app they may; an assistant reached through a tunnel is the most remote driver of the lab, and pushing is the hardest thing to take back.
- **The client's command:** The owner's listing of a client gives the command to give the tunnel: python3 <package>/mcp_agents.py --client <id> --home <data folder> --port <port>. The process reads <home>/mcp-clients/<id>.token (0600, folder 0700); the engine keeps only its SHA-256. No key in the command. — The desktop app's shape; one command, no environment to set in the tunnel.
- **Masking:** mask() carried whole; the « known values » it hides are the digests of the engine's own token, of the sessions' tokens and of the clients' tokens (the engine has no vault). — The secrets this engine knows are its own tokens; they have the same SHA-256 digest form.
- **The owner's own stop:** POST /sessions/<id>/stop is recorded too (by « owner »), and takes descendants: leave (default, today's behaviour), refuse or cascade (finding M9's stop of a whole family). — One record for every stop; the default keeps today's behaviour.
- **Version:** 0.4.0

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loop 003's report: not accepted yet by the owner as far as this repository shows; nothing in it was failed.
- Still open from earlier loops (BACKLOG): a real Codex session, the states of a real agent before its first hook and after done, the host history on the wall clock, timing tests that failed once under load.

## Scope
- Clients: manager/mcp_clients.py carried (add, list, set level, cap, places, profile; revoke deletes the token file; authenticate by digest in constant time; counts calls); owner's routes GET and POST /mcp-clients, POST /mcp-clients/<id>/set and /revoke; the listing gives each client's command.
- The /client routes: whoami, sessions (list, one, screen), start, send, stop; a read client gets 403 on what drives; an unknown or revoked token gets 401.
- What a client is shown: a reduced view (no folder path, no token, no command), the message and screens masked.
- client_start: Claude Code or Codex only, in one of its places, level at most its cap (lowered and said in notes), Remote Control by its profile, an optional first message in words (client_text: no control characters, no slash command, no « ! » line, at most 8000 characters), the running limit checked first.
- The MCP face: mcp_agents.py --client <id> [--home --port]: tools listed by level (read: list_sessions, session_status, read_screen; drive: also my_profile, start_session, send_to_session, wait_for_session, stop_session).
- The recorded stop: store columns client, stopped_at, stopped_by, stopped_by_name, stop_reason, final_state (added when missing, a source database still opens); stoppable_by, _stop_recorded, stop_by (stop or interrupt; descendants refuse or cascade); stopped shown on a session until it starts again; cleared on resume, restart, revive.
- Agents (finding M8): stop_session through MCP on their descendants, checked in the engine with their own token; start_session takes a first message (prompt).
- The two settings MANAGER_CLIENT_MAX_RUNNING and MANAGER_CLIENT_GIT in config.py, .env.example and README; Claude Code sessions denied the mcp-clients folder.
- Tests offline with stand-ins for claude and codex, on a test port, socket and data folder; one run of the client's command as a tunnel would start it, in a terminal, with its transcript.
- README, STATUS, BACKLOG, PRODUCT, ARCHITECTURE (diagrams), SECURITY, devlog/loop-004.html and its card, version 0.4.0, loops/004-report.json.

## Out of scope
- Pushing, tagging, publishing; the hosted lab's machine; the desktop app's own repository and its live process.
- Each session's own access to the memory (M1, M9's limits in the API, M10): the next loop.
- Repositories, GitHub, provisioning: the loop after.
- Lending a running conversation to an outside assistant; experts; the MCP catalogue; the vault; the orchestrator; cloud machines.
- Starting OpenAI's tunnel-client or any real tunnel; a real Claude Code or Codex session.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read the source's client and stop code at a268bea (read only) against manager's api.py, sessions.py, store.py, mcp_agents.py, tokens.py.
- **Plan:** Write the plan in the devlog draft before building: files, routes, columns, settings.
- **Validate:** Run the full suite with and without the panel's library; run the client's command in a terminal against a test engine with stand-in agents and keep the transcript in docs/run-loop-004.md.
- **Document:** Name in the report, as the owner's to decide: the running limit and its default, git push and merge by default, places until repositories come; and the commit the lab would pin.

## Acceptance criteria
- [ ] Experience: The owner makes a client with one request and gets back one line to paste into the tunnel, with no secret in it.
- [ ] Experience: An assistant that is refused is told why in one sentence and what would allow it (the owner's word, its cap, its places).
- [ ] Experience: The owner sees on a stopped session who stopped it and why, without opening a log.
- [ ] A client made by the owner gets an id and a token file of mode 0600 in a 0700 folder; the database holds only its digest; the listing and every answer hold no token.
- [ ] The client's command, run as a tunnel would (stdio, its id only), answers initialize, lists 3 tools for read and 8 for drive, and none once revoked; a revoked client's next call gets 401.
- [ ] A read client lists sessions and reads a screen with a known token and a key-shaped string masked; its start, send and stop are refused (403) and nothing is made.
- [ ] A drive client starts a stand-in claude session in its place with a first message; a level above its cap is lowered and said; a path, a shell, a place not its own, a slash command and a « ! » line are refused and nothing is made.
- [ ] A drive client writes to and stops its own session and one started under it; another session (the owner's, another client's, an agent's) is refused and left running.
- [ ] The running limit: with MANAGER_CLIENT_MAX_RUNNING=2 a third start is refused with the number in the error; 0 lifts it.
- [ ] A client's Claude Code session gets the git push and merge deny rules by default, not with MANAGER_CLIENT_GIT=on; the owner's checkbox still wins.
- [ ] A stop by a client, by an agent or by the owner is recorded (who, name, when, why, activity, masked last screen) and shown on the session until resume, restart or restart_session clears it; descendants refuse lists those running, cascade stops the deepest first; interrupt keeps it running.
- [ ] An agent stops its child through MCP, cannot stop itself, its parent nor a stranger; its start_session first message reaches the child.
- [ ] A database made by Agent Manager GD and one made by 0.3.0 still open; the full suite, ruff, mypy and tools/check_public.py pass, with the results written down.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/004-mission.md` and the report as `loops/004-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-004.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A carried module drifts from its source: changed by whole methods, the source's commit named.
- Masking is best effort: a secret that is not known and has no known shape passes; said in SECURITY.md.
- A session's program runs as the engine's user and could read a client's token file (as it can the engine's, finding M10): Claude Code gets deny rules on the folder, others none; said, not solved here.
- Timing tests on a loaded machine: waits use the monotonic clock.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/004-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-004"
}
```
