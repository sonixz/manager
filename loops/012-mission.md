# Loop 012 — Gemini CLI, a terminal session like the others · manager

> Mission rendered by loop0 · 2026-12-28 · save as `loops/012-mission.md` before building
> Project: `manager` · Loop: `loop-012` · Repository: existing — inspect before changing · Size: medium

## Objective
The engine starts, resumes and follows a Gemini CLI session in tmux as it does Claude Code and Codex: its level, its first message, the engine's MCP server, the owner's servers and the memory, its states, its usage; and what the tool cannot be held to is said in the session's record.

## Context
- Read in the package of Gemini CLI 0.74.1 (code and documentation open, Apache 2.0): the per-launch system settings file counts only when an administrator owns it and every folder above it, so it cannot carry a session's settings.
- A finding of a hosted lab that runs this engine: M57 (Gemini CLI is not a tool the engine knows).
- Loop 011 gave every tool one description (manager/tools.py).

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
- **A session's settings:** A home for each session, not the administrator's settings file — The tool ignores that file unless root owns it; getting around it would be getting around its protection.
- **Level auto:** The same as edits, and said so — The tool has no level that judges a command.
- **Folder trust:** Skipped only in a folder the engine made, as for Claude Code — Trust also loads the repository's own hooks.

## Scope
- The tool in the registry: program, install words, flags by level, what it can do.
- A home for each session in the engine's data folder: settings with the hooks and the MCP servers, updates and usage statistics off, conversations; the person's GEMINI.md linked; their folder trust answers kept once.
- A policy file at each launch: the engine's refusal paths, the git rights, read only, extra folders read only.
- States from its own hooks, an approval included; usage from its conversation files.
- A first message, resume on the same conversation, a pause before Enter.
- The lists: MCP start_session, clients, panel, doctor.

## Out of scope
- OpenCode, Antigravity CLI: the loops after this one.
- Continuing a copy of a conversation: the tool has none.
- Any real Gemini CLI session, sign-in or model call.
- Any push, merge or tag.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Whole suite, one process per module, no network, empty environment; the panel's part said apart when its library is absent.
- **Document:** STATUS.md, BACKLOG.md, README.md; devlog/loop-012.html; docs/run-loop-012.md.

## Acceptance criteria
- [ ] A stand-in that hides from its servers what Gemini CLI hides reaches the engine through the MCP server and lists the sessions.
- [ ] No key's value in a file the engine writes or on the command line: names only.
- [ ] Every policy pattern passes the checks the tool makes of one, and refuses the engine's paths.
- [ ] A start, a prompt, an approval and an end are followed by the hooks; a resume goes back to the same conversation.
- [ ] The launch lines of Claude Code and Codex are unchanged.
- [ ] The whole suite passes; tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/012-mission.md` and the report as `loops/012-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-012.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- Everything about the tool is read, not run: the first real session may show a difference.
- A new version may change the hooks, the policy file or the conversation files.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/012-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-012"
}
```
