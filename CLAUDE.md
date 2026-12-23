# CLAUDE.md · manager (manAIger)

Read [AGENTS.md](AGENTS.md) first: it holds the hard constraint about a live Agent Manager GD on the same machine.

## What this is

The engine of Agent Manager GD, extracted: coding-agent sessions in a private tmux server, a local HTTP API on
127.0.0.1, an MCP server for agents, and a panel in the terminal (`manager panel`). Python package `manager`,
command `manager`, brand manAIger. The engine uses the standard library only; the panel's library (Textual) is the
optional extra « panel ». Work happens in loops ([LOOP.md](LOOP.md)).

## Commands

```sh
python3 -m manager                                  # start (env: MANAGER_PORT, MANAGER_TMUX_SOCKET, MANAGER_HOME)
python3 -m manager token | config | doctor
python3 -m manager panel                            # the panel, two panes in tmux (needs the extra); starts an engine if none answers
python3 -m manager status | stop                    # this data folder's engine on MANAGER_PORT; stop is by its pid
pip install .                                       # optional: the `manager` command; ".[panel]" adds Textual
python3 -m unittest discover -s tests/python -t .   # tests (tmux and git needed for most; the panel's need Textual)
ruff check .   &&   mypy                            # lint, type check (dev tools: uvx ruff, uvx mypy)
python3 tools/check_public.py                       # nothing private in the tracked files
python3 tools/make_public.py DEST                   # the tracked files, checked, into an empty folder
python3 tools/panel_screenshots.py --png            # the pictures of the one-screen panel (devlog/img)
python3 tools/terminal_picture.py SCREEN.ansi OUT.svg --png   # a picture of the two panes, from capture-pane -e
```

Run anything that starts the engine or tmux with an explicit `MANAGER_PORT`, `MANAGER_TMUX_SOCKET` and
`MANAGER_HOME` of your own, `TMUX` unset, and no inherited `AGMGD_*` variables (`env -i` is the safe way).

## Conventions

- Carried modules (`api.py`, `sessions.py`, `store.py`, `tmux.py`, `hook.py`, `mcp_agents.py`, `review.py`,
  `usage.py`, `host.py`, `host_history.py`, and since Loop 004 `mcp_clients.py`, from the source at `a268bea`) keep the
  source's layout and long lines; change them by whole methods.
  New modules (`config.py`, `tokens.py`, `client.py`, `__main__.py`, `memory.py`, `memory_relay.py`, `panel/`,
  `tools/`) are `ruff format`ted and
  type-checked. So are `repos.py`, `gh.py` and `provision.py`, carried in Loop 006 from the source at `a268bea` and
  formatted then.
- Only `manager/panel/app.py` and `manager/panel/tree.py` import Textual (`tests/python/test_panel_command.py`); the
  panel talks to the engine through `manager/client.py`, never by importing the engine's modules.
- The panel's tmux commands go through `Tmux.run` or `manager/panel/layout.tmux_argv` (both add `-L <socket>`); never
  a bare `tmux` (`tests/python/test_layout.py`, `tests/python/test_two_panes.py`). Its session is `panel-<pid>`, never
  `am_`.
- Engines that tests start are stopped by their own pid (`manager.engine.terminate`, with the start mark), never by
  a name; a test that runs `manager panel` replaces the panel itself (see `tests/python/test_engine_process.py`).
- Time between two events: the monotonic clock. Under WSL the wall clock steps back and forth by tens of seconds.
- `store.py` must keep opening a database made by Agent Manager GD (`tests/python/test_store_compat.py`).
- New settings go in `manager/config.py` (`VARIABLES`), `.env.example` and the README together.
- A session's token opens only `api.py`'s `_as_session` routes; anything new is the owner's unless added there with a
  test in `tests/python/test_tokens.py`.
- A client's token opens only `api.py`'s `_client` routes (`/client/…`), by level; a new one needs a test in
  `tests/python/test_clients.py` (its repository routes: `tests/python/test_repos.py`). A client never gets a folder
  path, a command, a tmux name, a key or a token in an answer.
- The archivist's owner token (`MANAGER_MEMORY_TOKEN_FILE`) is read by `memory.py` only, at each call, and never
  written, logged or put in a session's configuration, command line or environment; a session's memory token lives in
  `<home>/memory/` only. A change there needs a test in `tests/python/test_memory.py`.
- A repository's private key lives in `<home>/keys/<id>/` only; answers carry its public key or fingerprint, a
  session's environment its path. The engine never reads the GitHub CLI's token and never types its sign-in.
- Tests never make a real SSH key and never run the real `gh`: they use `tests/python/standins/` (`ssh-keygen`, `gh`,
  `ssh` as the host), first in the PATH or named by `MANAGER_GH`.
- The engine names no vendor and no tunnel: it has its MCP endpoints, and whatever starts its client command is the
  client's business.
- English everywhere; no owner quotes or machine paths in code (`tools/check_public.py`).
