# Contributing

manAIger is a small project, maintained by one person. Work happens in loops (see [LOOP.md](LOOP.md)): the owner
starts each loop and is the only one who accepts it; each loop has a page in the [devlog](devlog/index.html).

Issues and pull requests are welcome. A fault that touches security goes through [SECURITY.md](SECURITY.md).

## Branches and review

- `main` is the line the owner accepts. Work for a loop goes on a branch named after it (`loop-002`, `loop-002a`),
  or on `main` when the owner says so for that loop.
- One commit per step that can be checked on its own (in Loop 001: the copy, each split, the rename, the tokens).
  Messages say what changed and why, in English.
- An agent working here pushes nothing unless the owner says so.
- A change is reviewed by the owner (or a reviewer the owner names) on the branch or its pull request; CI must pass.

## Before a commit

```sh
ruff check .                                       # lint (pyproject.toml has the rules)
ruff format --check manager/config.py manager/tokens.py manager/__main__.py tools tests/python/test_config.py \
  tests/python/test_cli.py tests/python/test_tokens.py tests/python/test_store_compat.py \
  tests/python/test_boundaries.py tests/python/test_check_public.py tests/python/test_make_public.py \
  manager/client.py manager/panel tests/python/test_panel.py tests/python/test_panel_command.py \
  manager/engine.py tests/python/test_engine_process.py tests/python/test_programs.py \
  tests/python/test_layout.py tests/python/test_tree.py tests/python/test_two_panes.py
mypy                                               # type check (new modules; carried ones are listed as ignored)
python3 -m unittest discover -s tests/python -t .  # the tests, offline (with ".[panel]" installed, the panel's too)
python3 tools/check_public.py                      # no machine path, key, vendor or selling word, French quote
```

`ruff` and `mypy` are development tools only (`pip install ruff mypy`, or `uvx ruff`, `uvx mypy`); the engine itself
has no dependency; the panel's tests need its extra, `pip install ".[panel]"`. The format check covers the files written in this repository; the files carried from
agent-manager-gd keep their original layout so that each one can still be compared with the source.

## Rules that always hold

- Every engine and every test runs with its own port, tmux socket and data folder; tests use a temporary
  `TMUX_TMPDIR`. Never run `tmux kill-server`, `kill-session` or `set-option` on a socket you did not create, and never
  a `tmux` command without `-L` inside a tmux session. See [AGENTS.md](AGENTS.md).
- No secret, token or key in a file or a commit. `.env` files are ignored; `.env.example` documents every variable.
- Configuration from environment variables only, checked at start (`manager/config.py`).
