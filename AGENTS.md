# AGENTS.md · for any agent working in this repository

## HARD CONSTRAINT: the live Agent Manager GD

This repository may be built on a machine where **Agent Manager GD** runs (the owner's does), whose engine listens on
127.0.0.1:**8790**, whose private tmux server uses the socket **`agmgd`**, and whose data is in
`~/.local/share/agent-manager-gd`. Its running sessions, possibly including yours, live in that tmux server.
Killing or reconfiguring it ends them.

- Every engine and every test you run uses its **own** port, its **own** tmux socket (`tmux -L <name>`, with
  `TMUX_TMPDIR` set to a temporary folder in tests) and its **own** data folder under a temporary folder. Set the
  three explicitly in every command, even though the defaults (8730, `manaiger`, `manaiger`) are already different.
- Never run `tmux kill-server`, `kill-session`, `set-option` or anything but `ls` on the socket `agmgd`. Never run a
  bare `tmux` command without `-L` or `-S`: inside a session, a bare tmux talks to the live server. Unset `TMUX` in
  the environment of what you start.
- Inside an Agent Manager GD session your environment holds `AGMGD_SESSION`, `AGMGD_HOME` and `AGMGD_PORT`, pointing
  at the live engine. The engine ignores them there, but your own tools may not: start tests and trials with a clean
  environment (`env -i HOME=... PATH=... ...`).
- Never stop or signal the process listening on 8790; never read or write the live data folder, `~/.ssh`, any `.env`,
  `.env.keys`, `secrets/` folder or credential store.
- A checkout of the source, `agent-manager-gd`, is read only: no write, build, run, or git command that changes it.
- Kill only processes you started, by their pid; never `pkill -f` or `killall`; never `rm -rf` with an unguarded
  variable.
- An engine you start for a test starts shell sessions and stand-ins only, unless the owner allows real Claude Code or Codex
  sessions.

## Working here

- The way of working is [LOOP.md](LOOP.md); each loop's story is in `devlog/`. Only the owner accepts a loop.
- Commands, conventions and checks: [CLAUDE.md](CLAUDE.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
- Nothing is pushed unless the owner says so. No repository or account setting is changed.
- No secret, token or key in a file or a commit.
