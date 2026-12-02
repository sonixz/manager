# Loop 002a — What the owner's first use found: one terminal, a missing tool, a dead pane, first steps · manager

> Mission rendered by loop0 · 2026-12-02 · save as `loops/002a-mission.md` before building
> Project: `manager` · Loop: `loop-002a` · Repository: existing — inspect before changing · Size: medium

## Objective
After the owner's first use of 0.2.0 on another machine, make manAIger work from one terminal and say plainly what is missing: `manager panel` starts an engine itself when none answers and leaves it running; `manager stop` and `manager status` handle that engine by its pid only; the engine refuses a session whose program is not installed and the panel shows which tools are; a session whose program ended reads as ended with its exit status; the README and the front page give the first steps on a fresh machine; Python 3.14 joins CI. Version 0.2.1.

## Context
- Loop 002 is pushed: main at 30a0961, tag v0.2.0, CI green on Python 3.10 to 3.13.
- On 2026-12-02 the owner used 0.2.0 on another machine (WSL, Ubuntu, Python 3.14). The engine and the panel started; four things caught: two terminals were needed, a session of a tool that was not installed was created and showed a raw dead-pane line, the first steps on a fresh machine were missing, and Python 3.14 is not in CI.
- Archivist's panel starts its engines detached, with a log file and a stop by pid with the process's start mark; it is the model, read only.
- A live Agent Manager GD runs on the machine where this loop is built (port 8790, socket agmgd): every engine started by a test or a run uses a temporary port, socket and folder, in a clean environment.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Sessions outlive the panel: quitting the panel never stops the engine it started.
- Local only: the engine started by the panel listens on 127.0.0.1, as any other.

## Decisions
### Confirmed by the user — requirements
- **One terminal:** `manager panel` starts an engine when none answers on MANAGER_PORT: detached in its own session, output in <home>/runtime/engine.log, said in one line; it is left running at quit. — Decided by the owner on 2026-12-02 after the first use; sessions outlive the panel, as with Archivist.
- **Stop and status:** `manager stop` stops only an engine it identifies as manAIger's on that port: a record written by the engine (pid, the process's start mark, port, a random instance id also given by /health); SIGTERM to that pid, SIGKILL after a delay; never a pattern. `manager status` says whether it runs. — Decided by the owner on 2026-12-02; kill by explicit pid only.
- **A tool that is not installed:** The engine looks the program up on its PATH at each session start and refuses with one sentence naming the program and how to get it; GET /tools says which are installed; the panel's dialog shows it. — Decided by the owner on 2026-12-02. A lookup at each start finds a tool installed after the engine started, if it is on the engine's PATH.
- **A dead pane:** A session whose program ended reads « ended » with its exit status, in the API and the panel. — Asked by the owner on 2026-12-02, if cheap to do well.
- **Python 3.14:** Added to CI and the classifiers; on this machine checked only if a 3.14 is present, else by CI only. — Decided by the owner on 2026-12-02: the engine and the panel started on 3.14 on another machine.
- **Version:** 0.2.1

## Scope
- `manager panel` starts an engine when none answers, detached, log in the data folder, one line said; left running at quit.
- `manager stop` and `manager status`, on an engine identified by its own record and /health instance id; stop by explicit pid.
- `manager` alone still runs the engine in the foreground.
- The engine refuses a session whose program it cannot find, with the program's name and how to get it; looked up at each start; the PATH the sessions get is said in the docs.
- GET /tools says which tools are installed; the panel's new-session dialog shows it and says the same refusal.
- A session whose program ended reads « ended » with its exit status, in the API and the panel.
- README and front page: first steps on a fresh machine (Linux home under WSL, apt packages, optional agent CLIs with Claude Code's install line and a first login by hand); the quick start becomes clone, venv, pip install ".[panel]", manager panel.
- Python 3.14 in the CI matrix and the classifiers.
- Tests for each point; documents (README, STATUS, BACKLOG, SECURITY, index.html, devlog/loop-002a.html and its index entry, pictures if a screen changed); version 0.2.1.

## Out of scope
- Pushing, tagging, writing loops/002a-report.json.
- Installing Claude Code or Codex for the user; the engine never installs anything.
- Codex real session, panel features beyond the dialog's tool marks.
- A system service (systemd) for the engine.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

## Acceptance criteria
- [ ] Experience: From a fresh clone with the extra installed, one command (`manager panel`) shows the panel; no second terminal.
- [ ] Experience: Choosing a tool that is not installed never creates a dead session: the dialog says which program is missing and how to get it.
- [ ] Experience: Quitting the panel never stops the sessions; `manager stop` is the one way to stop the engine started for you.
- [ ] With no engine on a temporary port, `manager panel` starts one, says so in one line naming the log, the panel opens, and the engine still answers after the panel quits (tested).
- [ ] `manager status` says running with pid and port, or not running; `manager stop` stops that engine by its pid and refuses a port answered by something it cannot identify (tested; never a pattern kill).
- [ ] `manager` alone still runs in the foreground; `manager stop` also stops it by its record.
- [ ] With a PATH without `claude`, POST /sessions with tool claude answers 400 with one sentence naming `claude` and how to install it, and no tmux session or record is left (tested); a program put on the PATH afterwards is found without restarting the engine (tested).
- [ ] GET /tools gives each tool with installed true or false; the panel's dialog marks a tool that is not installed and creating one shows the engine's sentence (tested).
- [ ] A session whose program exited with a status reads « ended » with that status in the API and on the panel's list, not « working » (tested).
- [ ] README and index.html carry the first steps on a fresh machine and the new quick start; Python 3.14 is in CI and the classifiers; version 0.2.1; tests pass on the Pythons of this machine with and without the extra; ruff, mypy, check_public clean.
- [ ] Real use: the real commands run in a terminal, as a user would type them (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/002a-mission.md` and the report as `loops/002a-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-002a.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- Stopping a process that is not ours: the record is checked by pid start mark and /health instance id before any signal.
- The live Agent Manager GD on 8790: tests use their own ports, sockets and folders; nothing is sent to agmgd.
- A detached engine left behind by a test: each test stops its engine by pid in its cleanup.
- PATH: the engine's PATH is the one of the shell that started it; a tool installed in a folder not on that PATH is not found until the engine is restarted from a shell that has it.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/002a-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-002a"
}
```
