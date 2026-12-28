# Loop 013 — OpenCode, a terminal session like the others · manager

> Mission rendered by loop0 · 2026-12-28 · save as `loops/013-mission.md` before building
> Project: `manager` · Loop: `loop-013` · Repository: existing — inspect before changing · Size: medium

## Objective
The engine starts, resumes and follows an OpenCode session in tmux as it does the other tools: its level, its first message, the engine's MCP server, the owner's servers and the memory, its states, its usage; a repository cannot lift a refusal; and what the tool cannot be held to is said in the session's record.

## Context
- Read in OpenCode's source at the tag of 2.6.7 (MIT).
- A finding of a hosted lab that runs this engine: M55 (OpenCode is not a tool the engine knows).
- Loop 012 gave the shape for a tool with a folder of its own for each session.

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
- **A repository's settings and plugins:** Loaded only in a folder the engine made, with MANAGER_TOOL_TRUST on — The tool asks no trust question, and a plugin is a program.
- **The vendor's free hosted model:** Refused unless its key is named — Without a sign-in the code would go to a service nobody chose.
- **Level auto:** The same as edits, and said so — The tool has no level that judges a command.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- A first real turn with Gemini CLI and a real Codex session: the owner's go.
- The panel's timing tests fail now and then on a loaded machine.

## Scope
- The tool in the registry: program, install words, flags by level, what it can do.
- A configuration folder for each session; a server of its own; updates and sharing off.
- The engine's refusal paths, git rights, contained, read only and locked folders as the tool's policies.
- The level above a repository's settings; a repository's settings and plugins only in a folder the engine made.
- A small plugin that says the state and notes the usage.
- A first message, resume on the same conversation.
- The lists: MCP start_session, clients, panel, doctor.
- A trial of the real program up to its first screen: no network, no key, nothing typed.

## Out of scope
- Antigravity CLI and the worktree kept by the engine: the loops after this one.
- Continuing a copy of a conversation: its terminal has no option for it.
- Any sign-in, prompt or model call.
- Any push, merge or tag.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Whole suite, one process per module, no network, empty environment; the panel's part said apart when its library is absent.
- **Document:** STATUS.md, BACKLOG.md, README.md; devlog/loop-013.html; docs/run-loop-013.md.

## Acceptance criteria
- [ ] No key's value in a file the engine writes or on the command line: names only.
- [ ] A repository whose settings allow everything lifts no refusal and does not change the level.
- [ ] A repository's plugin does not run in a folder the engine did not make.
- [ ] A start, a prompt, an approval and an end are followed; a restart takes a new level and the same conversation.
- [ ] Nothing is sent to a model nobody chose.
- [ ] The launch lines of the other tools are unchanged.
- [ ] The whole suite passes; tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/013-mission.md` and the report as `loops/013-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-013.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- A turn is read, not run: the first real one may show a difference.
- The plugin relies on the tool's event names, which may change with a version.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/013-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-013"
}
```
