# Loop 015 — OpenCode reads the person's note, and no agent opens a sign-in · manager

> Mission rendered by loop0 · 2026-12-28 · save as `loops/015-mission.md` before building
> Project: `manager` · Loop: `loop-015` · Repository: existing — inspect before changing · Size: medium

## Objective
An OpenCode session is told what the person tells all of them, and no agent's file tools open the file a tool keeps its sign-in in. And a trial of Antigravity CLI, to say whether it can be a tool of the engine.

## Context
- Found while preparing a hosted lab for the new tools: its note for every agent reached Claude Code, Codex and Gemini CLI, not OpenCode.
- A finding of the same lab: M56 (Antigravity CLI).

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
- **Antigravity CLI:** Not a tool of the engine yet — A Google account needs a keyring; no turn with a key was seen; its settings are one folder for all sessions.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- A first real turn with each tool: the owner's go.

## Scope
- The person's AGENTS.md for OpenCode, linked in each session's settings folder.
- OPENCODE_CONFIG_DIR of the engine's environment is the person's own folder.
- The sign-in files of every tool in the refusal paths.
- One trial of the real Antigravity CLI up to its first screen: no network, no key, no session bus, nothing typed.

## Out of scope
- An adapter for Antigravity CLI.
- Any sign-in, prompt or model call.
- Any push, merge or tag.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Whole suite, one process per module, no network, empty environment; the panel's part said apart when its library is absent.
- **Document:** STATUS.md, README.md, BACKLOG.md; devlog/loop-015.html; docs/run-loop-015.md.

## Acceptance criteria
- [ ] The note is there for an OpenCode session.
- [ ] The sign-in file of each tool is refused to the file tools of Claude Code, Gemini CLI and OpenCode.
- [ ] A verdict on Antigravity CLI in one line, with what was seen.
- [ ] The whole suite passes; tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/015-mission.md` and the report as `loops/015-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-015.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The refusal holds file tools, not a shell command.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/015-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-015"
}
```
