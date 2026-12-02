# manAIger

*The repository, the package and the command are named `manager`; the documents say manAIger.*

**Coding-agent sessions in a tmux server of their own, a local API to drive them, and an MCP server that lets an
agent start and steer agents of its own.** Linux or WSL, Python 3.10+, standard library only.

[Site](https://sonixz.github.io/manager/) · [Devlog](devlog/index.html) · [Status](STATUS.md) ·
[Security](SECURITY.md) · [Architecture](ARCHITECTURE.md)

manAIger is the engine of Agent Manager GD, a desktop app, extracted into a repository of its own. This is a
**first version: an engine without a window.** You drive it through its HTTP API, with `curl` or your own client,
and you look at a session with `tmux attach`. A terminal panel is the next step.

## Does it work today?

Yes, locally, on Linux and WSL. [STATUS.md](STATUS.md) is the full account; in short:

- **What works:** sessions (shells, Claude Code, Codex) in a private tmux server that outlive the engine; their
  records in SQLite; their state from the agents' own hooks; a local HTTP API for everything done to a session; an
  MCP server with seven tools, through which an agent starts children and writes to them; a token per session,
  checked by the engine.
- **How it was checked:** 100 tests, offline, on Python 3.12 and 3.13; a run from a fresh clone, recorded in
  [docs/validation-loop-001.md](docs/validation-loop-001.md).
- **What was not tried:** a real Claude Code or Codex session started by this engine (the tests use stand-ins);
  Python 3.10 and 3.11 on a machine of ours (CI runs them); macOS and native Windows.
- **What it is not:** safe on a network (below), or a window: there is no interface yet but the API and tmux.

## Local only: do not expose it

The engine binds 127.0.0.1 and refuses any other address. It speaks plain HTTP, trusts whoever holds its token, and
has no limit on attempts. Do not put it behind a proxy or a tunnel. [SECURITY.md](SECURITY.md) lists what is known
to be weak.

## Quick start

You need Linux or WSL, Python 3.10 or newer, tmux and git.

```sh
git clone https://github.com/sonixz/manager.git && cd manager
python3 -m manager            # the engine on 127.0.0.1:8730; Ctrl+C stops it, the sessions keep running in tmux
```

In a second terminal, in the same folder:

```sh
python3 -m manager token      # the engine's token, made at its first start
curl -s -H "Authorization: Bearer $(python3 -m manager token)" http://127.0.0.1:8730/sessions
```

Nothing to edit and nothing to install: the package runs from the checkout. For a `manager` command instead of
`python3 -m manager`, install it in a virtual environment or with pipx: `pip install .`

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

Not here: a window or a native terminal, cloud machines, repositories and deploy keys, experts, an MCP catalog,
secrets, an orchestrator, voice. They stay in Agent Manager GD; some may come back, each in a loop of its own.

## Commands

| Command | What it does |
|---|---|
| `python3 -m manager` or `manager serve` | start the engine (foreground; Ctrl+C stops it) |
| `manager token` | print the engine's token |
| `manager config` | print the settings it would use, without starting |
| `manager doctor` | what it needs (python3, tmux, git, claude, codex), found or not; read only |

A wrong setting, a missing tmux or a busy port stops the start with one line that names the cause (exit codes: 4
setting, 2 tmux, 3 port, 5 no token yet).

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

To stop: Ctrl+C, then `tmux -L manager-try kill-server` (its own socket, never `agmgd`).

## Tests and checks

```sh
python3 -m unittest discover -s tests/python -t .     # 100 tests, offline; tmux and git needed for most
python3 tools/check_public.py                         # no machine path, key, or private note in the tracked files
```

Every test makes its own tmux server (its own socket under a temporary `TMUX_TMPDIR`) and its own data folder. Lint
and type check, as in CI: `ruff check .` and `mypy` (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Documents

[VISION.md](VISION.md) · [PRODUCT.md](PRODUCT.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [STATUS.md](STATUS.md) ·
[BACKLOG.md](BACKLOG.md) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) ·
[LOOP.md](LOOP.md) (the way of working, in loops) · [devlog/](devlog/index.html) (one page per loop) ·
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

manAIger has a sibling: [AIrchivist](https://github.com/sonixz/archivist), the knowledge engine of Second Brain GD,
extracted the same way.

## Origin and licence

Extracted from Agent Manager GD (MIT) at its commit `bbd88a0` (2026-11-16): the files were copied, then cut by
whole methods and routes, then renamed, then given per-session tokens. MIT licence, as the source's: see
[LICENSE](LICENSE).
