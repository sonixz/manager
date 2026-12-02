# manAIger

*The repository, the package and the command are named `manager`; the documents say manAIger.*

**Coding-agent sessions in a tmux server of their own, a local API to drive them, and an MCP server that lets an
agent start and steer agents of its own,** and a panel in the terminal to see and drive them. Linux or WSL, Python
3.10+; the engine uses the standard library only, the panel one library (Textual), as an optional extra.

[Site](https://sonixz.github.io/manager/) · [Devlog](devlog/index.html) · [Status](STATUS.md) ·
[Security](SECURITY.md) · [Architecture](ARCHITECTURE.md)

manAIger is the engine of Agent Manager GD, a desktop app, extracted into a repository of its own. It is young:
version 0.2.1. Its window is **a panel in the terminal**, `manager panel`: the sessions as a tree, their state, one
session's screen, a line or a key sent to it, attach, and a dialog to start a session. One command is enough: when no
engine runs, the panel starts one in the background. Everything else goes through its HTTP API, with `curl` or your
own client.

![The panel: sessions in two groups, with their state, tool and folder](devlog/img/loop-002a-sessions.png)

## Does it work today?

Yes, locally, on Linux and WSL. [STATUS.md](STATUS.md) is the full account; in short:

- **What works:** sessions (shells, Claude Code, Codex) in a private tmux server that outlive the engine; their
  records in SQLite; their state from the agents' own hooks; a local HTTP API for everything done to a session; an
  MCP server with seven tools, through which an agent starts children and writes to them; a token per session,
  checked by the engine; the panel in the terminal.
- **How it was checked:** 132 tests, offline, on Python 3.12 and 3.13, with and without the panel's library (the
  panel's own tests drive it with real key presses against a real engine); a run from a fresh clone
  ([docs/validation-loop-001.md](docs/validation-loop-001.md)); the panel in a real terminal
  ([docs/panel-run-loop-002.md](docs/panel-run-loop-002.md)), and from one command with no agent CLI installed
  ([docs/run-loop-002a.md](docs/run-loop-002a.md)); one real Claude Code session that listed the sessions, started a
  shell child and wrote to it, and was refused by the engine on a session not its own
  ([docs/real-agent-loop-002.md](docs/real-agent-loop-002.md)). The engine and the panel also started on Python 3.14
  on another machine; the tests run on 3.14 in CI only.
- **What was not tried:** a real Codex session; the tests on Python 3.10, 3.11 and 3.14 on a machine of ours (CI runs
  them); macOS and native Windows.
- **What it is not:** safe on a network (below), or a terminal emulator: the panel shows a session's last lines as
  text, and `a` hands you the real terminal with tmux.

## Local only: do not expose it

The engine binds 127.0.0.1 and refuses any other address. It speaks plain HTTP, trusts whoever holds its token, and
has no limit on attempts. Do not put it behind a proxy or a tunnel. [SECURITY.md](SECURITY.md) lists what is known
to be weak.

## First steps on a fresh machine

You need Linux or WSL (Ubuntu here), Python 3.10 or newer with its `venv` module, tmux and git.

- **Under WSL, work in the Linux home** (`~`, for example `~/code`), not on the Windows disk (`/mnt/c`): there,
  git cannot change a file's mode unless the disk is mounted with the `metadata` option, and the clone fails.
- **The system's packages**, once:

  ```sh
  sudo apt update
  sudo apt install python3-venv tmux git
  ```

- **The agents are optional.** A shell session needs nothing more. For Claude Code, install it and **log in once in a
  plain terminal** (run `claude`, follow its login, quit) before you start it from the panel: its first run asks
  questions and opens a login that are easier to answer in a terminal of your own.

  ```sh
  curl -fsSL https://claude.ai/install.sh | bash      # puts claude in ~/.local/bin
  claude                                               # once, by hand: log in, then quit
  ```

  For Codex, install it as its own instructions say, and run `codex` once by hand the same way. manAIger never
  installs a tool and never logs in for you; when a tool is missing, the panel says so and the engine refuses to start
  it, with the line above.

## Quick start

```sh
cd ~ && git clone https://github.com/sonixz/manager.git && cd manager
python3 -m venv .venv && .venv/bin/pip install ".[panel]"
.venv/bin/manager panel
```

That is all: when no engine answers, `manager panel` starts one in the background (127.0.0.1:8730, its output in
`~/.local/share/manaiger/runtime/engine.log`) and says so. Quitting the panel (`q`) leaves the engine and every
session running; `manager status` says whether it runs, and `manager stop` stops it (the sessions still keep running
in tmux, and the next start finds them). `python3 -m manager` alone still runs the engine in the foreground, in a
terminal of its own, if you prefer to watch it.

### Without the panel

The engine needs no library: `python3 -m manager` from the checkout, then its API with `curl`:

```sh
python3 -m manager token      # the engine's token, made at its first start
curl -s -H "Authorization: Bearer $(python3 -m manager token)" http://127.0.0.1:8730/sessions
```

## The panel

The panel needs one library, Textual, installed with the extra « panel »; the engine does not need it.

```sh
python3 -m venv .venv && .venv/bin/pip install ".[panel]"
.venv/bin/manager panel       # starts an engine in the background when none answers on MANAGER_PORT
```

| Key | On the list | In a session |
|---|---|---|
| `?` | every key of the screen | the same |
| Enter | open the session | |
| `n` | start a session: name, tool, folder (a relative one is taken from where the panel is), level, access, group, parent | |
| ↑ ↓ ← →, Enter, Tab, Shift+Tab, `1` `2` `3` | move, open | **passed straight to the session**: an agent's menu or question is answered without attaching |
| `t` | | type a line; Enter sends it (while the line is open, keys are the line's) |
| `k` | | send one key the engine allows, Escape among them (Escape alone goes back) |
| `a` | attach | attach: the panel steps aside for `tmux attach`; Ctrl+B, D comes back |
| `s`, `r`, `x` | stop, restart, archive (stop and archive ask once) | the same |
| Escape | | back |
| Ctrl+T | light or dark (kept in the data folder, `panel.json`) | the same |
| `q` | quit | |

A session's screen in the panel is **a view** of its terminal's last lines, said under it: you cannot click or
select there. The keys above reach the session through the engine's keys route (only keys the engine allows);
anything else, such as typing into a full-screen program or selecting text, is done in the real terminal: `a`.

The new-session dialog marks a tool whose program the engine cannot find (« not installed ») and says how to get it;
the engine refuses to start it, with the same sentence, so no session is ever made dead. A session whose program has
ended shows « ended » with its exit status (« ended 127 »: its program was not found).

The panel talks to the engine over its local API only, with the engine's token, which it never shows. Without the
library it says how to install it (exit 6); when it cannot reach or start an engine, why (exit 7). The figures at the top
(memory, processor, what the sessions weigh, tokens today) come from the engine's own routes; tokens are counted by
UTC day, from the agents' own logs.

A first session, and a look at it:

```sh
T="$(python3 -m manager token)"
curl -s -H "Authorization: Bearer $T" -X POST http://127.0.0.1:8730/sessions \
     -d '{"name": "First", "tool": "shell", "cwd": "~"}'
tmux -L manaiger ls                       # the engine's own tmux server, never your own tmux
tmux -L manaiger attach -t am_<id>        # the session's terminal, from a terminal not already in tmux; Ctrl+B, D leaves
```

## What it does

- **Sessions in a private tmux server** (`tmux -L <socket>`, its own `tmux.conf`): shells, Claude Code and Codex,
  each launched with options of that launch only (hooks, deny rules, a permission level, file access). Your own
  configuration of those tools is never changed.
- **Their records** in SQLite (`<home>/data/sessions.sqlite3`): groups, parents and children, conversations (resume,
  fork), summaries (wrap-up), review comments. A database made by Agent Manager GD opens as it is.
- **Their state** from a hook the agents call (`hook.py`) and from the screen: working, approval, waiting, done, idle.
- **A local HTTP API** with a bearer token: sessions, tree and groups, send and keys, levels and permissions, resume,
  fork, revive, diff review, wrap-up, archive, worktrees, history, token usage, memory and processor figures.
- **An MCP server for agents** (`manager`, stdio, seven tools): list sessions, session status, read a screen, start a
  session (it becomes your child), send to a session, wait for a session, restart an ended session.
- **A token per session:** a session's program gets a token of its own, never the engine's. With it, an agent may
  look at every session, start children, write to its own children and bring back an ended session; the engine
  refuses the rest, whatever the client says.
- **A panel in the terminal** (`manager panel`, the optional extra): a client of the local API, like `curl`. It shows
  the tree, a session's last lines, and starts, stops, archives, restarts and attaches; it changes nothing the API
  does not.

Not here: a terminal emulator inside the panel, cloud machines, repositories and deploy keys, experts, an MCP catalog,
secrets, an orchestrator, voice. They stay in Agent Manager GD; some may come back, each in a loop of its own.

## Commands

| Command | What it does |
|---|---|
| `python3 -m manager` or `manager serve` | start the engine (foreground; Ctrl+C stops it) |
| `manager panel` | the panel in the terminal (needs the extra « panel »); starts the engine in the background when none answers |
| `manager status` | whether this data folder's engine runs on `MANAGER_PORT`: its pid, version and log |
| `manager stop` | stop that engine, by its pid; the sessions keep running in tmux |
| `manager token` | print the engine's token |
| `manager config` | print the settings it would use, without starting |
| `manager doctor` | what it needs (python3, tmux, git, claude, codex), found or not; read only |

A wrong setting, a missing tmux or a busy port stops the start with one line that names the cause (exit codes: 4
setting, 2 tmux, 3 port, 5 no token yet; for the panel, 6 no Textual, 7 no engine; for status, 7 not running; for
status and stop, 8 the port is answered by something that is not this data folder's engine, which stop never
signals).

**What a session runs, and with which PATH.** The engine looks a tool's program up each time it starts a session, on
its own PATH, then in `~/.local/bin` (where Claude Code's installer puts it, and which a fresh login adds to the PATH
only if it already existed). A session gets that same PATH. So a tool installed while the engine runs is found at
the next start, without a restart, if it lands in a folder of that PATH or in `~/.local/bin`; anywhere else, stop the
engine (`manager stop`) and start it again from a shell that finds the tool.

## Configuration

Environment variables only, all optional, checked at start. [`.env.example`](.env.example) lists them all.

| Variable | Default | What |
|---|---|---|
| `MANAGER_HOST` | `127.0.0.1` | address to bind; only 127.0.0.1 (or `localhost`) is accepted |
| `MANAGER_PORT` | `8730` | port of the local API |
| `MANAGER_HOME` | `$XDG_DATA_HOME/manaiger` or `~/.local/share/manaiger` | data folder: token, database, per-session files |
| `MANAGER_TMUX_SOCKET` | `manaiger` | the private tmux server's socket name (`tmux -L <name>`) |
| `MANAGER_HOST_SAMPLE` | `30` | seconds between two readings of memory and processor; `0` or `off` stops them |
| `MANAGER_CLAUDE_DIR`, `MANAGER_CODEX_DIR` | the tools' own log folders | where token usage is read |

Inside a session it started, the engine sets `MANAGER_SESSION`, `MANAGER_SESSION_TOKEN`, `MANAGER_HOME` and
`MANAGER_PORT`. The older names `AGMGD_*` are still read when the `MANAGER_*` one is not set, except inside a session
of Agent Manager GD (where `AGMGD_SESSION` is set), because there they describe that app's own engine.

## Beside Agent Manager GD

If Agent Manager GD runs on the same machine, its engine uses port 8790, the tmux socket `agmgd` and the data folder
`agent-manager-gd`. manAIger refuses those three values, and its defaults are different. Never run `tmux
kill-server`, `kill-session` or `set-option` on the socket `agmgd`: that ends the sessions running there. To try
manAIger beside it, give it values of its own, explicitly, from a shell that is not inside that app's tmux:

```sh
unset TMUX
export MANAGER_PORT=8741 MANAGER_TMUX_SOCKET=manager-try MANAGER_HOME=/tmp/manager-try
python3 -m manager
tmux -L manager-try ls                    # every tmux command names its socket
```

`manager panel` with the same three variables works the same way (it starts its engine on `MANAGER_PORT`).
To stop: Ctrl+C (or `manager stop` for an engine the panel started), then `tmux -L manager-try kill-server` (its own
socket, never `agmgd`).

## Tests and checks

```sh
python3 -m unittest discover -s tests/python -t .     # 132 tests, offline; tmux and git needed for most
python3 tools/check_public.py                         # no machine path, key, or private note in the tracked files
```

Every test makes its own tmux server (its own socket under a temporary `TMUX_TMPDIR`) and its own data folder. The
panel's tests are skipped without Textual; with it (`pip install ".[panel]"`) they drive the panel against a real
engine. Lint and type check, as in CI: `ruff check .` and `mypy` (see [CONTRIBUTING.md](CONTRIBUTING.md)). The
pictures of the panel are made by `tools/panel_screenshots.py`.

## Documents

[VISION.md](VISION.md) · [PRODUCT.md](PRODUCT.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [STATUS.md](STATUS.md) ·
[BACKLOG.md](BACKLOG.md) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) ·
[LOOP.md](LOOP.md) (the way of working, in loops) · [devlog/](devlog/index.html) (one page per loop) ·
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) · runs: [the panel in a real
terminal](docs/panel-run-loop-002.md), [one terminal](docs/run-loop-002a.md), [a real Claude Code session](docs/real-agent-loop-002.md)

manAIger has a sibling: [AIrchivist](https://github.com/sonixz/archivist), the knowledge engine of Second Brain GD,
extracted the same way.

## Origin and licence

Extracted from Agent Manager GD (MIT) at its commit `bbd88a0` (2026-11-16): the files were copied, then cut by
whole methods and routes, then renamed, then given per-session tokens. MIT licence, as the source's: see
[LICENSE](LICENSE).
