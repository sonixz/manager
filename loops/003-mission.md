# Loop 003 — The panel works like Agent Manager GD: the tree on the left, the real session on the right · manager

> Mission rendered by loop0 · 2026-12-02 · save as `loops/003-mission.md` before building
> Project: `manager` · Loop: `loop-003` · Repository: existing — inspect before changing · Size: large

## Objective
Make `manager panel` work the way Agent Manager GD's window does: two panes always, a narrow tree of sessions on the left and the selected session on the right as a real terminal, where everything typed reaches the agent (letters, Enter, arrows, Escape, Ctrl keys, paste) with no extra key; one documented key, always shown, moves the focus between them; links on a session's screen can be listed and copied or opened; the tree gains what the study found cheap and clearly missed (fold, waiting count, tool and level marks, rename, move to a group, resume, fork, wrap-up, remove). Version 0.3.0.

## Context
- 0.2.1 is pushed (tag v0.2.1, CI green on Python 3.10 to 3.14). On 2026-12-02 the owner used it on another machine with Claude Code logged in and found the panel not good enough: typed letters did not reach the session (its screen was a view), the expected layout was Agent Manager GD's (sessions on the left, the session beside), copying a login link was painful; they asked that Agent Manager GD's functions and navigation be checked and the panel judged against them.
- The study is docs/panel-and-agent-manager-gd.md: Agent Manager GD's window read at bbd88a0 (file:line), every function and navigation path, what 0.2.1 does, the gap, and three ways to put a real terminal beside the tree.
- Chosen design (study, section 2): the panel lives inside tmux, on the engine's own server: a panel session with a narrow pane running the tree (Textual) and a pane running a nested `tmux attach` to the selected session; a key table of its own gives one focus key (Ctrl+Space) and lets every other key reach the session. A prototype on a test socket confirmed the three things it rests on.
- A live Agent Manager GD runs on the machine where this is built (port 8790, socket agmgd): every tmux command of the panel names its socket; tests use their own port, socket and folder.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Typing in the session pane reaches only that session.
- Quitting the panel never stops the engine or a session.

## Decisions
### Confirmed by the user — requirements
- **Layout:** Two panes always: the tree on the left (about 30 columns), the selected session on the right, live. — Asked by the owner on 2026-12-02 (the layout of Agent Manager GD).
- **Typing:** With the session pane in focus, everything typed reaches the agent as in a real terminal; no t, no k, no attach. — Asked by the owner on 2026-12-02.
- **Links:** A key lists the links on the session's screen (wrapped links joined) and copies one: OSC 52 through tmux, clip.exe under WSL when present, and a file in the data folder; another key opens one with wslview or xdg-open when present. — Asked by the owner on 2026-12-02 (a login link was painful to copy).
- **From the study:** This loop: fold a group, waiting count, tool and level marks, rename, move to a group (new by name), resume (latest or chosen), fork, wrap-up, remove. The rest goes to BACKLOG, order not decided. — The brief of 2026-12-02: bring what is cheap and clearly missed.
- **Version:** 0.3.0

### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Terminal technology:** The panel lives inside tmux on the engine's server: a panel session (named panel-<pid>, never am_) with the tree pane and a pane attached to the selected session (nested client). No new dependency; Textual stays for the tree and dialogs. — Study section 2: the only way with a real terminal's fidelity and no new dependency; the way Agent Manager GD itself shows a session (tmux attach in a real emulator). Proposed by this loop; the owner can change it.
- **Focus key:** Ctrl+Space moves the focus between tree and session; a click in a pane does too; always shown in the panel's status line. At 80 columns the tree can be hidden (the session takes the width) and comes back with Ctrl+Space. — A NUL byte agents do not use, present on every keyboard layout; proposed by this loop.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- CI on 0.2.1 was green on 3.10 to 3.14 (from the piloting session); nothing carried as failed.
- Still open from earlier loops (BACKLOG): a real Codex session, the states of a real agent before its first hook and after done, the host history on the wall clock.

## Scope
- `manager panel` builds the panel session on the engine's tmux server and attaches the person's terminal to it; it is destroyed when that terminal goes away or the panel quits; the engine and the sessions keep running.
- The tree pane: the 0.2.1 tree made narrow, with state marks, tool and level marks, the waiting count, fold; selecting a session shows it in the right pane at once.
- The session pane: a nested attach to the selected session; when it ends or is stopped the pane says so and waits; Enter in the tree focuses it.
- Ctrl+Space between the panes; a status line that always shows it, the selected session and the count waiting; ? lists the keys; mouse clicks select a row or a pane.
- Links: list, copy (OSC 52, clip.exe, file), open (wslview, xdg-open).
- Tree actions: new, stop, restart, archive (kept), rename, move to a group, resume, fork, wrap-up, remove; dialogs get the whole window while open.
- Every tmux command of the panel through one function that names the socket; a test records them all.
- Tests offline against a real engine on a temporary port and socket, driving the panel in a real terminal (a pane of a test tmux server).
- A run in a real terminal with a full-screen program in the session pane, and one real Claude Code session (level ask, empty temporary folder): a prompt typed in the pane, an approval answered from the pane.
- Pictures; README, STATUS, BACKLOG, PRODUCT, ARCHITECTURE, SECURITY, index.html, devlog/loop-003.html and its index entry; version 0.3.0.

## Out of scope
- Pushing, tagging, writing loops/003-report.json.
- Grid and board views, a palette, history and review views, permissions after the start, the queue with approve and refuse, drag and drop, group order and default level and access, more themes, first message and worktree in the dialog (BACKLOG, order not decided).
- Cloud machines, repositories, experts, MCP catalog, secrets, voice, the Second Brain, the orchestrator (not extracted).
- A terminal emulator inside the panel.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: One command, then type straight into the selected agent, as in a terminal.
- [ ] Experience: Ctrl+Space is the one key to learn, and it is always on screen.
- [ ] Experience: A login link is copied with two keys, never by selecting text across wrapped lines.
- [ ] `manager panel` shows two panes: the tree on the left, the selected session on the right; the status line shows Ctrl+Space and the keys (tested and seen in a real terminal).
- [ ] Typed letters, Enter, Escape, arrows, Ctrl+C and pasted text reach the session in the right pane and nowhere else (tested through a real terminal pane).
- [ ] Ctrl+Space moves the focus to the tree and back; keys typed in the tree never reach the session (tested).
- [ ] Selecting another session in the tree shows it in the right pane; the switch time is measured and written down.
- [ ] A full-screen program in the session pane is drawn and answers keys (a real one in the real-terminal run; Claude Code's approval answered from the pane in the real session).
- [ ] When the session shown is stopped or ends, the right pane says so and the panel keeps working (tested).
- [ ] Links on the session's screen are listed, wrapped ones joined, and one is copied (tmux buffer and file at least; tested) or opened when a way exists.
- [ ] Tree actions: rename, move to a group, resume, fork, wrap-up, remove (asks), fold, as well as new, stop, restart, archive (tested against the engine).
- [ ] Every tmux command run by the panel names the engine's socket (a test records them); the panel's session is never listed as a session by the engine; quitting or closing the terminal removes only the panel's session (tested).
- [ ] 80 columns usable: the tree can be hidden and comes back (tested).
- [ ] Kept from 0.2.1: installed tools in the dialog, the ended state, status and stop, one command (tests still pass).
- [ ] Version 0.3.0; tests pass on the Pythons of this machine with and without the extra; ruff, mypy, check_public clean.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/003-mission.md` and the report as `loops/003-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-003.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The panel runs tmux commands on the engine's server: every one names its socket (tested); the panel's session is never am_.
- Ctrl+Space may be taken by a terminal or a system on some machines: the mouse also moves the focus, and the key is configurable later if needed.
- Ctrl+B inside the session pane is tmux's prefix, as when attaching by hand (said in the docs).
- A switch is a new attach: if it is slow, keeping one client per session is the fallback.
- The live Agent Manager GD on 8790 and socket agmgd: never touched; tests use their own servers.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/003-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-003"
}
```
