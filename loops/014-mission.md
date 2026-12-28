# Loop 014 — A session's branch is one the engine made, for every tool · manager

> Mission rendered by loop0 · 2026-12-28 · save as `loops/014-mission.md` before building
> Project: `manager` · Loop: `loop-014` · Repository: existing — inspect before changing · Size: medium

## Objective
Whatever the tool, a session with a branch of its own works in the worktree the engine made, and the engine lists and cleans it; no word a caller gives can become an option of the tool.

## Context
- A finding of a hosted lab that runs this engine: M58 (Codex and Gemini CLI have a worktree option of their own).
- The engine makes the branch since its first version; Loops 011 to 013 added three tools.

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
- **A tool's own worktree option:** Never used — The engine would not know the branch, list it or clean it.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- A first real turn with each tool: the owner's go.
- The panel's timing tests fail now and then on a loaded machine.

## Scope
- A test of the whole path for the four tools: made, worked in, listed, ended.
- A test of every launch line: no tool's own worktree option, nor the options that go around a level.
- A model's name can no longer start with a dash; it can hold « provider/model ».
- A test that failed now and then, corrected.

## Out of scope
- Antigravity CLI.
- What an agent does by itself inside its session: it can run git.
- Any sign-in, prompt or model call.
- Any push, merge or tag.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Whole suite, one process per module, no network, empty environment; the panel's part said apart when its library is absent.
- **Document:** STATUS.md, README.md; devlog/loop-014.html; docs/run-loop-014.md.

## Acceptance criteria
- [ ] For each tool, the folder and the branch it sees are the ones the engine made.
- [ ] The engine leaves no file in that branch.
- [ ] Ending a session removes the worktree and keeps a branch whose work is not merged.
- [ ] A refused model leaves no record and no branch.
- [ ] The whole suite passes; tools/check_public.py passes.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/014-mission.md` and the report as `loops/014-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-014.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- Stand-ins only: a real tool in a worktree is seen at the first real sessions.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/014-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-014"
}
```
