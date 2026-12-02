# CLAUDE.md · manager (manAIger)

Read [AGENTS.md](AGENTS.md) first: it holds the hard constraint about a live Agent Manager GD on the same machine.

## What this is

The engine of Agent Manager GD, extracted: coding-agent sessions in a private tmux server, a local HTTP API on
127.0.0.1, an MCP server for agents. Python package `manager`, command `manager`, brand manAIger. Standard library
only at runtime. A first version, without a window; work happens in loops ([LOOP.md](LOOP.md)).

## Commands

```sh
python3 -m manager                                  # start (env: MANAGER_PORT, MANAGER_TMUX_SOCKET, MANAGER_HOME)
python3 -m manager token | config | doctor
pip install .                                       # optional: the `manager` command
python3 -m unittest discover -s tests/python -t .   # tests (tmux and git needed for most)
ruff check .   &&   mypy                            # lint, type check (dev tools: uvx ruff, uvx mypy)
python3 tools/check_public.py                       # nothing private in the tracked files
python3 tools/make_public.py DEST                   # the public tree, into an empty folder
```

Run anything that starts the engine or tmux with an explicit `MANAGER_PORT`, `MANAGER_TMUX_SOCKET` and
`MANAGER_HOME` of your own, `TMUX` unset, and no inherited `AGMGD_*` variables (`env -i` is the safe way).

## Conventions

- Carried modules (`api.py`, `sessions.py`, `store.py`, `tmux.py`, `hook.py`, `mcp_agents.py`, `review.py`,
  `usage.py`, `host.py`, `host_history.py`) keep the source's layout and long lines; change them by whole methods.
  New modules (`config.py`, `tokens.py`, `__main__.py`, `tools/`) are `ruff format`ted and type-checked.
- `store.py` must keep opening a database made by Agent Manager GD (`tests/python/test_store_compat.py`).
- New settings go in `manager/config.py` (`VARIABLES`), `.env.example` and the README together.
- A session's token opens only `api.py`'s `_as_session` routes; anything new is the owner's unless added there with a
  test in `tests/python/test_tokens.py`.
- English everywhere; no owner quotes or machine paths in code (`tools/check_public.py`).
