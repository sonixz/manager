# Third-party notices

## Code this repository comes from

- **agent-manager-gd** (the source of the files in `manager/` and `tests/python/`, copied at commit `bbd88a0`,
  2026-11-16, then cut and renamed). MIT License, Copyright (c) 2026 sonixz. Its licence text is the one in
  [LICENSE](LICENSE).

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

## Development tools (not shipped)

| Tool | Licence | Use |
|---|---|---|
| ruff | MIT | lint and format check |
| mypy | MIT | type check |
| setuptools | MIT | building the package (`pip install .`) |
| gitleaks (in CI) | MIT | secret scan |
