# Loop 011 — One adapter shape for every coding tool, and what a Codex session was missing · manager

> Mission rendered by loop0 · 2026-12-28 · save as `loops/011-mission.md` before building
> Project: `manager` · Loop: `loop-011` · Repository: existing — inspect before changing · Size: medium

## Objective
The engine describes each coding tool in one place (its program, its flags by level, what it cannot do, where it keeps its sign-in and its logs), so that a third and a fourth tool are added without touching the engine's body; and a Codex session gets what a Claude Code session has, or its record says plainly that it does not.

## Context
- Read in Codex's own source at the tag of 0.169.0: it starts an MCP server with a short fixed list of variables; the session's own are not among them, so the engine's MCP server had no token in a Codex session (backlog item 15).
- Findings of a hosted lab that runs this engine: M42 (approval read from any word), M52 (servers and refusal rules), M53 (usage looked for under the wrong home), M54 (levels, network, contained).

## Request (user’s words)
> « Prioritise an independent sub-agent dedicated to the CLI adapters: Codex, Gemini, OpenCode (Antigravity if compatible), in a separate worktree, without ACP. » « Check sign-in, MCP, tmux, worktrees and real tests, and tell the simulated ones apart. Do not expose secrets. » (2026-12-28, translated)

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Every coding tool is a terminal session in tmux: its own screen, never a protocol in its place.
- What a tool cannot be held to is said in the session's record, never left to be found out.
- No secret on a command line, in a file the engine writes for a session, or in an answer: names only.

## Decisions
### Confirmed by the user — requirements
- **Agent Client Protocol:** Never

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Codex's hooks:** Not used in this loop — Untrusted hooks open a review question at start, and the option that skips it trusts a repository's hooks too.
- **Network inside Codex's sandbox:** Off by default, the owner's choice per level — The owner's question is open; the default changes nothing.

## Scope
- A module that describes the tools; sessions, usage, the MCP lists and the panel read it.
- Codex: the engine's MCP server and the memory's relay are given the variables they need, by name.
- MANAGER_SERVERS_FILE: the MCP servers the owner names for his sessions, given at launch whatever the tool; a file that holds a value where a name is expected is refused.
- Codex: contained mapped to a permission profile of its own; extra folders passed; the network inside its sandbox off unless MANAGER_CODEX_NETWORK names the level; no update question at start.
- Codex: approval read from the shape of its question, with the question as the message.
- Usage: the folder derived from CLAUDE_CONFIG_DIR and CODEX_HOME when no setting names one.
- GET /tools: whether a sign-in is there, seen by the presence of the tool's own file, never opened.

## Out of scope
- Gemini CLI, OpenCode, Antigravity CLI: the loops after this one.
- Codex's hooks: they ask the person to trust them at start; turning that question off would also trust a repository's own hooks.
- Any real Codex session, sign-in or model call.
- Any push, merge or tag.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Whole suite, one process per module, no network, empty environment; the panel's part said apart when its library is absent.
- **Document:** STATUS.md, BACKLOG.md, README.md, .env.example, CHANGELOG when there is one; devlog/loop-011.html; docs/run-loop-011.md.

## Acceptance criteria
- [ ] The launch line of a Claude Code session is the same as before, option for option, when no new setting is used.
- [ ] A stand-in Codex that starts its servers with only the variables Codex passes reaches the engine through the MCP server and lists the sessions.
- [ ] A Codex session's record lists what does not apply to it; a client's start answer carries it.
- [ ] A word of an answer (« allow ») no longer reads as an approval; Codex's question does, with its text.
- [ ] The whole suite passes; tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/011-mission.md` and the report as `loops/011-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-011.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The permission profile for contained is read in Codex's source and tests, never run: if Codex refuses it, the session does not start, which is the safe side.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/011-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-011"
}
```
