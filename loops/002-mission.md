# Loop 002 — A terminal panel for manAIger · manager

> Mission rendered by loop0 · 2026-12-02 · save as `loops/002-mission.md` before building
> Project: `manager` · Loop: `loop-002` · Repository: existing — inspect before changing · Size: large

## Objective
Give manAIger a window in the terminal: `manager panel` connects to a running engine over its local API and shows the sessions as a tree by group, with their state; it opens one session's screen, sends a line or an allowed key to it, steps aside for `tmux attach` and comes back at detach, stops, archives and restarts it, and starts a new session. The engine stays standard library only: the panel's library is an optional extra. Also, once, check with a real Claude Code session what Loop 001 could only try with stand-ins.

## Context
- manAIger 0.1.0 is public (sonixz/manager, tag v0.1.0, CI green on Python 3.10 to 3.13). It is the engine of Agent Manager GD without its window: sessions in a private tmux server, a local HTTP API on 127.0.0.1 with an owner token, an MCP server for agents, a token per session.
- The window people know is Agent Manager GD's: the tree of sessions by group with their state, a session's terminal, starting a session, sending to it. Its sibling AIrchivist has a terminal panel built with Textual, tested with Textual's own pilot against real engines; it is the model for this one.
- Today the only ways to see manAIger's sessions are curl and `tmux -L <socket> attach`.
- Three carried tests depend on timing and each failed once in several full runs (STATUS.md).

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Local only: the panel talks to 127.0.0.1 and to nothing else.
- Standard library only for the engine: without the extra, everything but the panel works as before.
- The owner's token is never shown on a screen, in a picture or in a notification.
- Escape goes back and changes nothing; what stops or archives a session asks once.

## Decisions
### Confirmed by the user — requirements
- **Scope of Loop 002:** A terminal panel, the same idea as Archivist's panel, and one real Claude Code session in a trial engine. — Decided by the owner on 2026-12-02, through the session that pilots the loops.
- **A real agent session:** One real Claude Code session, in a trial engine, in an empty temporary folder, with one short harmless prompt; its own folder-trust prompt may be answered for that folder only; stopped after. — Allowed by the owner on 2026-12-02. Codex only if it is as simple.

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Interface library:** Textual, pinned, as an optional extra: pip install "manager[panel]". The engine, the API, the MCP server and the plain commands import nothing of it (a test checks). — The engine stays standard library only; Archivist's panel shows Textual works well here, and its pilot drives real key presses in tests.
- **How the panel talks to the engine:** Over the local HTTP API only, with the owner's token read from the data folder, as curl does. No import of the engine's modules, no database read. — One way in for every client; the engine keeps checking every right.
- **Attach:** The panel suspends itself, runs the engine's own attach command (GET /sessions/{id}/attach) with TMUX unset for that child only, and comes back at detach. — tmux shows the real terminal better than any copy; the command names the engine's socket, never another.
- **Screen of a session:** The last lines of its terminal (GET preview), refreshed every two seconds, as plain text: colours of the terminal are not reproduced in this loop. — Cheap and safe; attach is there for the full terminal.
- **make_public.py and PRIVATE_ONLY:** Kept as a check of the tree, with an empty PRIVATE_ONLY list now that the working repository is the public one. — It costs nothing and still proves that the tracked files pass the public check.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Three tests depend on timing and each failed once in several full runs: find the cause if within reach.
- No real Claude Code or Codex session was ever started by this engine.
- The carried modules are not type-checked yet (not in this loop).

## Scope
- `manager panel`: connects to the engine named by MANAGER_PORT and MANAGER_HOME; if none answers, says in one line how to start one; without Textual, says in one line how to install it; exit codes documented.
- The list: sessions as a tree (groups, then parents and their children), each with name, tool, state (working, approval, waiting, done, idle, exited, missing, archived) and folder; refreshed every two seconds without flicker and without moving the cursor; readable at 80 columns; `?` lists the keys.
- One session: its screen (the last lines, refreshed), send a line, send one of the keys the API allows (Enter, Escape, arrows, Tab, y, n, 1 to 3), attach (the panel steps aside for tmux attach on the engine's socket and comes back at detach), stop, archive, restart; stop and archive ask once.
- Start a session: tool (Shell, Claude Code, Codex), name, folder (the dialog shows the folder the panel was opened in, and a relative path is made whole from it), level, access, group, parent.
- A line of host figures (memory, processor) and token usage if it is cheap and correct; otherwise left for later and said so.
- Light and dark (Ctrl+T); pictures of the screens (SVG, and PNG when a headless browser is there) for the devlog and the front page, made by a tool in tools/.
- Tests offline that drive the panel with Textual's pilot against a real engine on a temporary port, socket and folder; skipped with a reason when Textual is not installed; CI installs the extra.
- A run in a real terminal written down in docs/.
- One real Claude Code session in a trial engine, checked: state follows (working, done), it sees the MCP server manager, lists sessions with its own token, starts a shell child and writes to it, is refused on a stranger; cost in tokens if the usage route tells. Written in docs/ and STATUS.
- Documents: README, STATUS, BACKLOG, PRODUCT, ARCHITECTURE, SECURITY where touched, index.html with the panel, devlog/loop-002.html and the index; version 0.2.0.
- Look for the cause of the three timing-dependent tests, and fix what is within reach.

## Out of scope
- A native terminal emulator inside the panel (colours, mouse, full-screen programs): attach is the way to the real terminal.
- Diff review, comments, wrap-up, worktrees, conversations, resume and fork in the panel: the API has them, the panel comes to them later.
- Editing groups (rename, order, fold) and moving sessions between groups.
- Codex as a real session, unless it is as simple as Claude Code.
- Publishing: the report, the push and the tag are the piloting session's.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Discover:** Read Archivist's panel, its tests and its screenshot tool (read only), and the routes of manager/api.py the panel needs.
- **Build:** Mission committed before any code. A small HTTP client in the standard library (manager/client.py), then the panel package (manager/panel/), then the command. Every engine started by a test or by hand: its own port, socket and folder, TMUX unset, clean environment.
- **Validate:** Pilot tests against a real engine; a run in a real terminal written in docs/; the real Claude Code session written in docs/.
- **Document:** devlog/loop-002.html with pictures; the front page shows the panel.

## Acceptance criteria
- [ ] Experience: From a fresh clone with the extra installed, an engine running: `manager panel` shows the tree in under two seconds.
- [ ] Experience: At 80 x 24, the list shows name, state and tool of each session without wrapping, and the footer or `?` shows every key.
- [ ] Experience: Starting a shell session takes: n, a name, Enter (the other fields have defaults); it appears in the tree and its screen opens with Enter.
- [ ] Experience: Attach and detach (Ctrl+B, D) bring the person back to the same panel, on the same session.
- [ ] Experience: Without an engine, or without Textual, the command says in one line what to do, and exits.
- [ ] `manager panel` without Textual prints one line with the install command and exits with a documented code; without an engine, one line with the start command; a test covers both.
- [ ] No module of the engine, the API, the MCP server or the plain commands imports Textual (a test).
- [ ] The list shows a tree of groups, parents and children with name, tool, state and folder; at 80 columns nothing is cut but the folder; a pilot test checks it against a real engine.
- [ ] A refresh does not move the cursor and does not rebuild unchanged rows (a test).
- [ ] In a session: a line sent appears on its screen; an allowed key is sent; stop and archive ask once and do it after yes, nothing after no or Escape (pilot tests).
- [ ] Attach suspends the panel and runs the engine's own attach command, with TMUX unset for that child only; tested with a stand-in command, and tried by hand in a real terminal (docs/).
- [ ] Starting a session from the panel with tool, name, folder, level, access, group and parent creates it with those values (a pilot test reads them back from the API).
- [ ] Light and dark themes switch with Ctrl+T; pictures of the main screens in both are in devlog/img and shown in the devlog and on the front page; no token in any picture (searched).
- [ ] A real Claude Code session in a trial engine: state goes working then done; it lists sessions through the MCP server manager with its own token; it starts a shell child and writes to it; it is refused on a stranger; the result is in docs/ and STATUS.
- [ ] All tests pass on Python 3.12 and 3.13 here, with and without Textual; ruff, mypy and tools/check_public.py are clean.
- [ ] README, STATUS, BACKLOG, PRODUCT, ARCHITECTURE, SECURITY, index.html and devlog/loop-002.html say what is true; version 0.2.0.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/002-mission.md` and the report as `loops/002-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-002.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The panel and its tests run on a machine where Agent Manager GD lives: every engine and test uses its own port, socket and folder, in a clean environment.
- A real Claude Code session spends tokens and could act on files: one short harmless prompt, an empty temporary folder, stopped after.
- Textual's behaviour changes between versions: pinned.
- Pilot tests with real engines can be slow or depend on timing: they wait for what they need to see, with a deadline, never a fixed sleep.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/002-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-002"
}
```
