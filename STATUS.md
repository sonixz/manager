# STATUS · manAIger

Where the project stands, verified. Updated at the end of each loop. Last update: Loop 002a, 2026-12-02.

## In one line

Version 0.2.1: the engine of Agent Manager GD on its own (sessions in a tmux server of its own, the local API, the
agents' MCP server, per-session tokens checked by the engine), and a panel in the terminal, `manager panel`, as an
optional extra, which starts the engine itself when none runs. One real Claude Code session has been run by the
engine.

## Verified in Loop 002a

What the owner's first use of 0.2.0 on another machine found (2026-12-02), and what was done about it.

| What | How it was verified |
|---|---|
| `manager panel` alone: with no engine on its port, it starts one in a session of its own (its output in `runtime/engine.log`), says so in one line and in the panel, and the engine still answers after the panel quits; a second panel uses it and starts nothing | `tests/python/test_engine_process.py`; the run in a real terminal ([docs/run-loop-002a.md](docs/run-loop-002a.md)): the list 0.78 s after the command, the engine's start included |
| An engine that cannot start is said with its own reason (no tmux: exit 7, « the engine stopped while starting (exit 2): tmux is not installed ») | `test_engine_process.py` |
| `manager status` and `manager stop`: by the engine's record (pid, the process's start mark, port, an instance id `/health` also gives); stop sends SIGTERM to that pid only; refused (exit 8) when the port is answered by something else, when the record's pid is another process, or when there is no record; the other process is never signalled | `test_engine_process.py`, the real-terminal run |
| `manager` in the foreground still works, and `manager stop` stops it by its record (exit 0, its record gone) | `tests/python/test_cli.py`, the real-terminal run |
| With no `claude` on the PATH, `POST /sessions` with tool claude answers 400 with one sentence naming `claude`, the install line and the first login; no record and no tmux session are left | `tests/python/test_programs.py`, the real-terminal run |
| A program put on the PATH after the engine started is found without a restart; `~/.local/bin` is looked in when it is not on the PATH, and the session gets that PATH | `test_programs.py` (tmux gives a new pane the PATH of the client that asks, not the session's: the engine calls tmux with it) |
| `GET /tools` gives each tool's label, program, installed and how to install; the panel's dialog marks a tool not installed and shows how to get it; creating it anyway shows the engine's sentence and makes nothing | `test_programs.py`, `tests/python/test_panel.py`, the real-terminal run |
| A session whose program has ended reads « exited » with its exit status in the API, « ✕ ended 3 » on the panel's list, with what 126, 127 and 130 mean | `test_programs.py`, `test_panel.py` |
| A program that ends at once no longer takes down a tmux server without other sessions (`remain-on-exit` set in the same call) | `test_programs.py` (it failed before the change) |
| A session's screen says it is a view and how to act (a attaches, t types a line, k sends Escape and other keys); the arrows, Enter, Tab, Shift+Tab and 1 to 3 go straight to the session through the keys route; while a line is typed, nothing passes | `test_panel.py`, the real-terminal run (`1 2 3` reached a shell without attaching) |

Tests: 132, offline, all pass on Python 3.12.3 and 3.13.15, without the panel's library (14 skipped: the panel's 13
and the real Claude Code run) and with it (1 skipped), and also with no `claude` on the PATH at all (as in CI).
Lint, format check, `mypy` (22 files): clean. `tools/check_public.py`: nothing found. Python 3.14 was added to CI and
the classifiers; there is no 3.14 on this machine, so it is checked by CI only (the engine and the panel started on
3.14 on the owner's other machine; nothing else was verified there).

## Verified in Loop 002

| What | How it was verified |
|---|---|
| `manager panel` without Textual: one line with the install command, exit 6; without an engine: one line with the start command, exit 7 | `tests/python/test_panel_command.py`, and the run in a real terminal ([docs/panel-run-loop-002.md](docs/panel-run-loop-002.md)) |
| The engine, the API, the MCP server, the client and the commands load no module of Textual or Rich | `test_panel_command.py` |
| The tree: groups, then each parent with its children; name, state and tool whole at 80 columns, only the folder cut | `tests/python/test_panel.py` (Textual's pilot against a real engine), the pictures at 80 x 24 |
| A refresh keeps the cursor and changes only the cells that changed; the table is filled again only when a row comes or goes | `test_panel.py` counts it |
| A line typed reaches the session and shows on its screen; a key from the allowed list is sent; typing never fires the screen's keys | `test_panel.py`, the real-terminal run |
| Stop and archive ask once; n and Escape change nothing; after an archive the cursor goes to the nearest session | `test_panel.py`, the real-terminal run |
| Attach runs the engine's own command with `TMUX` taken out of that program's environment only, and the panel comes back on the same session | `test_panel.py` with a stand-in command; by hand in a real terminal that was itself inside tmux (`tmux ls` said attached; Ctrl+B, D came back) |
| A session started from the panel has the tool, name, folder (a relative one taken from where the panel is), level, access, group and parent chosen; n, a name and Enter start a shell where the panel is | `test_panel.py` reads them back from the API |
| What the engine refuses is said with its reason | `test_panel.py` (a folder that does not exist) |
| Light and dark (Ctrl+T), kept in `panel.json` | `test_panel.py`, the real-terminal run |
| The engine's token on no screen and in no picture | every screen of `test_panel.py`, every picture of `tools/panel_screenshots.py` |
| From a fresh clone: `pip install ".[panel]"` and the panel on screen 0.46 s after the command | the real-terminal run (it first found a fault in `pyproject.toml`, fixed: [the devlog](devlog/loop-002.html)) |
| A real Claude Code session: state working, approval, done; it lists the sessions through the MCP server `manager`, starts a shell child and writes to it, and the engine refuses it on a stranger, with its own token | [docs/real-agent-loop-002.md](docs/real-agent-loop-002.md), once; 253 346 tokens by the usage route, most of them read from the cache |
| An agent's state no longer reads « interrupted » when the wall clock steps; a session's last conversation stays the last | two tests in `tests/python/test_engine.py`, each failing without its fix |

Tests at the end of Loop 002: 121, offline, all pass on Python 3.12.3 and 3.13.15, without the panel's library (11 skipped: the panel's ten
and the real Claude Code run) and with it (1 skipped: the real Claude Code run, only with `MANAGER_TEST_CLAUDE_DIR`).
Lint (`ruff check`), format check of the files written here, `mypy` (21 files): clean. `tools/check_public.py`:
nothing found. CI runs the suite without the extra, then installs it with `pip install ".[panel]"` and runs the
panel's tests; it was green for 0.2.0 on Python 3.10 to 3.13.

## Verified in Loop 001

The engine from a fresh clone ([docs/validation-loop-001.md](docs/validation-loop-001.md)); `/health` and 401;
sessions in the engine's own tmux server; an agent stand-in that lists, starts a child, writes to it and is refused
on a stranger; the full token in no session's environment, settings or MCP configuration; a session's token kept out
of the owner's routes; a database made by the source opens; no default of the live Agent Manager GD; one line for a
wrong setting, a missing tmux or a busy port; no left-out module in the package. The tests named in the
[devlog of Loop 001](devlog/loop-001.html) still pass.

## Tests carried from the source

225 tests in agent-manager-gd at `bbd88a0`; 70 of them cover the kept parts; 66 kept (some adapted to the cut, the
rename and the tokens), 4 left out; 155 not carried because their module was not carried.

| Left out | Reason |
|---|---|
| `test_engine`: `test_a_question_clears_when_the_agent_works_again` | covers the orchestrator's questions (ask_owner), left out |
| `test_agents_mcp`: the three tests of the orchestrator's MCP tools | the orchestrator is left out |
| `test_brain` (7) | the Brain link; rewritten with the Brain in a later loop (proposed: Loop 003) |
| `test_repos` (25), `test_experts` (13), `test_mcp_catalog` (7), `test_keys_voice` (7), `test_vault` (6), `test_github` (5) | parts kept for later loops, not in this cut |
| `test_sandboxes` (40), `test_sandbox_carrier` (20), `test_relay` (17), `test_setup_install` (5), `test_voice_commands` (3) | parts that stay in Agent Manager GD |

## Known limits

- A session's program runs as the same user and could still read `runtime/api_token` from the data folder; Claude
  Code sessions get deny rules on it, Codex and shell sessions get none.
- Whether Codex passes the session's environment (and so `MANAGER_SESSION_TOKEN`) to the MCP servers it starts was
  not tried: no real Codex session has been run.
- The panel shows a session's last lines as plain text, without the terminal's colours; attach (key `a`) is the real
  terminal. Only the keys the engine allows pass from that screen; Escape goes back there (k sends it), and nothing
  can be clicked or selected. It does not edit groups or move sessions, and has no review, wrap-up, resume or fork
  yet.
- An engine started by the panel lives until `manager stop`, a reboot, or the end of the WSL instance; nothing starts
  it at login. Its log grows while it runs; at the next start it is moved aside when past 1 MB (one old file kept).
- A tool installed in a folder that is neither on the engine's PATH nor `~/.local/bin` is found only after the engine
  is started again from a shell that finds it.
- Before its first hook, a Claude Code session that waits on its folder-trust question shows « working ». After its
  turn was done, the real session went back to « working » once, when Claude Code showed a notice of its own; which
  hook did it is not known.
- A fourth test (`test_engine`: Codex notify and terminal activity) failed once in four full runs of the piloting
  session's check. The tests' own waits (16 places) now use the monotonic clock; three full runs passed after. Not
  proven to be the whole cause.
- The wall clock of a WSL machine steps back and forth (measured: up to 36 s against the monotonic clock). Two tests
  that failed now and then were caused by it and are fixed (`test_engine`'s conversation test, `test_host_history`'s
  real-history test). The host history still stamps its readings with the wall clock.
- A third test failed once in a full run on Python 3.13 during the piloting session's check of Loop 001 (`test_cli`:
  the engine starts and answers `/health`). It passed 12 times in a row alone in this loop; its cause is not known.
- The carried modules are not type-checked (`mypy` ignores them for now).
- macOS and native Windows were not tried.
