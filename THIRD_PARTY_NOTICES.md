# Third-party notices

## Code this repository comes from

- **agent-manager-gd** (the source of the files in `manager/` and `tests/python/`, copied at commit `bbd88a0`,
  2026-11-16, then cut and renamed). MIT License, Copyright (c) 2026 sonixz. Its licence text is the one in
  [LICENSE](LICENSE). In Loop 004, `manager/mcp_clients.py`, the client face of `manager/mcp_agents.py`, the
  `/client` routes and the recorded stop of `manager/sessions.py` were carried from its commit `a268bea`
  (2026-12-22), under the same licence.
- **archivist** (the owner's own repository, MIT License, Copyright (c) 2026 sonixz): `manager/memory_relay.py`
  (Loop 005) follows the shape of its stdio relay, `archivist/mcp/relay.py`, given an address and a token file instead
  of the archivist's data folder. The way a session is given its access follows Agent Manager GD's `engine/brain.py`.
- In Loop 006, `manager/repos.py`, `manager/gh.py` and `manager/provision.py` were carried from agent-manager-gd's
  `engine/repos.py`, `engine/gh.py` and `engine/provision.py` at commit `a268bea`, under the same licence, then cut
  (no Windows paths, no reading aside in a pool, no copies to remove, folders shown to a client by their root's name).

## What the engine uses at run time

Nothing is bundled or vendored. The engine uses the Python standard library only, and calls these programs as they
are installed on the user's machine:

| Program | Licence | How it is used |
|---|---|---|
| Python 3.10+ | PSF License | the interpreter |
| tmux | ISC License | required: the engine's own server, which runs the sessions |
| git | GPL-2.0 | review diffs and worktrees; run as a program, never linked |
| Claude Code, Codex | their own terms | the user's own tools, launched as installed; never bundled |
| bubblewrap, socat | LGPL-2.0+, GPL-2.0 | optional, only for Claude Code's own sandbox; never installed by the engine |

## The panel's library (the optional extra « panel »)

Installed only by `pip install ".[panel]"`, from the package index, at the versions pip resolves; nothing is bundled.
The engine never imports them. Seen in a fresh install on 2026-12-02:

| Library | Version | Licence |
|---|---|---|
| Textual (pinned) | 8.2.8 | MIT |
| Rich | 15.0.0 | MIT |
| markdown-it-py, mdit-py-plugins, mdurl, linkify-it-py | 4.3.0, 0.7.0, 0.1.2, 2.2.0 | MIT |
| platformdirs | 4.14.9 | MIT |
| Pygments | 2.21.0 | BSD-2-Clause |
| typing_extensions | 4.16.0 | PSF-2.0 |

## Development tools (not shipped)

| Tool | Licence | Use |
|---|---|---|
| ruff | MIT | lint and format check |
| mypy | MIT | type check |
| setuptools | MIT | building the package (`pip install .`) |
| gitleaks (in CI) | MIT | secret scan |
