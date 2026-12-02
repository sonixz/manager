# Validation run · Loop 001

A fresh clone of this repository, started with the README's commands in a clean shell, on 2026-12-02 at 07:52
(local time), on WSL2 (Ubuntu 24.04, Python 3.12.3, tmux 3.4). The script that produced it ran under `env -i` with
its own `HOME`, `TMUX_TMPDIR` and `XDG_DATA_HOME` in a new temporary folder, `TMUX` unset, and the trial's own port
(8741), tmux socket (`manager-trial-001`) and data folder, set explicitly. Only shell sessions were started.

Masked below: the temporary folder (`<tmp>`), the repository's path (`<repo>`), the machine's user and host names
(`you@host`, `~`); the engine's token never appears (the transcript shows its length only).

Before and after the run, read only: the live Agent Manager GD on the same machine answered `/health` on its own
port and listed the same 17 tmux sessions on its own socket; its repository was still at `bbd88a0`, clean.

One step needed a fix during this run: the first try of `tmux attach` failed with `open terminal failed: terminal
does not support clear`, because `env -i` leaves no `TERM`; a real terminal always sets one. The run below sets
`TERM=xterm-256color` for that step only.

```text
# environment: env -i, HOME, TMUX_TMPDIR, XDG_DATA_HOME under a fresh temporary folder; TMUX unset
# MANAGER_PORT=8741 MANAGER_TMUX_SOCKET=manager-trial-001 MANAGER_HOME=<tmp>/manager-trial
# Python 3.12.3, tmux 3.4, git version 2.43.0

$ git clone -q <repo> manager && cd manager

$ git log --oneline -1
7dd753e Foundation documents, CI, Dependabot and the public check

$ python3 -m manager --version
manager 0.1.0

$ python3 -m manager config
host=127.0.0.1
port=8741
home=<tmp>/manager-trial
tmux_socket=manager-trial-001

$ python3 -m manager doctor | head -8
python3=/usr/bin/python3|3.12
tmux=/usr/bin/tmux|3.4
git=/usr/bin/git|2.43.0
ssh=/usr/bin/ssh|
claude=~/.local/bin/claude|
codex=~/.local/bin/codex|
apt=/usr/bin/apt-get|
distro=|Ubuntu 24.04.4 LTS

$ python3 -m manager &      # in the background for this transcript; its output follows
manager 0.1.0 ready on http://127.0.0.1:8741 (data: <tmp>/manager-trial, tmux socket: manager-trial-001)
token: run `manager token` (kept in <tmp>/manager-trial/runtime/api_token, 0600)

$ python3 -m manager token | wc -c
44

$ curl -s http://127.0.0.1:8741/health
{"ok": true, "version": "0.1.0"}
$ curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8741/sessions             # no token
401

$ curl -s -o /dev/null -w '%{http_code}\n' -H 'Authorization: Bearer wrong' http://127.0.0.1:8741/sessions
401

$ curl -s -H "Authorization: Bearer $T" http://127.0.0.1:8741/sessions
{"sessions": []}
$ curl -s -H "Authorization: Bearer $T" http://127.0.0.1:8741/tools
{"claude": "Claude Code", "codex": "Codex", "shell": "Shell"}
$ curl -s -H "Authorization: Bearer $T" -X POST http://127.0.0.1:8741/sessions -d '{"name": "First", "tool": "shell", "cwd": "~"}'
{'id': '2bd4e591', 'name': 'First', 'tool': 'shell', 'state': 'running', 'parent': '', 'tmux': 'am_2bd4e591'}

$ tmux -L manager-trial-001 ls
am_2bd4e591: 1 windows (created Wed Dec  2 07:52:17 2026)

$ curl -s -H "Authorization: Bearer $T" -X POST http://127.0.0.1:8741/sessions/2bd4e591/send -d '{"text": "echo hello from the trial"}'
{"ok": true}
$ curl -s -H "Authorization: Bearer $T" 'http://127.0.0.1:8741/sessions/2bd4e591/preview?lines=5'
{"text": "To run a command as administrator (user \"root\"), use \"sudo <command>\".\nSee \"man sudo_root\" for details.\n\nCommand 'update-motd' is available in the following places\n * /sbin/update-motd\n * /usr/sbin/update-motd\nThe command could not be located because '/sbin:/usr/sbin' is not included in the PATH environment variable.\nThis is most likely caused by the lack of administrative privileges associated with your user account.\nupdate-motd: command not found\n\nThis message is shown once a day. To disable it please create the\n<tmp>/home/.hushlogin file.\nyou@host:~$ echo hello from the trial\nhello from the trial\nyou@host:~$ \n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n"}
$ curl -s -H "Authorization: Bearer $T" http://127.0.0.1:8741/sessions/2bd4e591/attach
{"command": ["/usr/bin/tmux", "-L", "manager-trial-001", "-f", "<tmp>/w/manager/manager/tmux.conf", "attach-session", "-t", "am_2bd4e591"]}
$ TERM=xterm-256color tmux -L manager-trial-001 attach -t am_2bd4e591      # in a pseudo-terminal (script); Ctrl+B D after 1 s
exit 0; detached (from session am_2bd4e591)

# a session's own token (as its program gets it) on the owner's routes and on its own child
$ tmux -L manager-trial-001 show-environment -t am_2bd4e591 | grep MANAGER_ | sed 's/TOKEN=.*/TOKEN=<session token>/'
MANAGER_HOME=<tmp>/manager-trial
MANAGER_PORT=8741
MANAGER_SESSION=2bd4e591
MANAGER_SESSION_TOKEN=<session token>

$ curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $ST" http://127.0.0.1:8741/host        # owner only
403

$ curl -s -H "Authorization: Bearer $ST" -X POST http://127.0.0.1:8741/sessions -d '{"name": "Child", "tool": "shell"}'
{'id': '2240cb14', 'name': 'Child', 'parent': '2bd4e591'}

$ curl -s -H "Authorization: Bearer $ST" -X POST http://127.0.0.1:8741/sessions/2bd4e591/send -d '{"text": "ls"}'      # itself: not its child
{"error": "you may only write to sessions you started (start_session)"}
$ tmux -L manager-trial-001 ls
am_2240cb14: 1 windows (created Wed Dec  2 07:52:19 2026)
am_2bd4e591: 1 windows (created Wed Dec  2 07:52:17 2026)

$ kill 4094073      # the engine started above, by its pid
exit 143

$ tmux -L manager-trial-001 ls      # sessions outlive the engine
am_2240cb14: 1 windows (created Wed Dec  2 07:52:19 2026)
am_2bd4e591: 1 windows (created Wed Dec  2 07:52:17 2026)

$ tmux -L manager-trial-001 kill-server && echo trial tmux server stopped
trial tmux server stopped

```

## The README's quick start, word for word

Same clean environment, at 07:53. The engine's defaults (port 8730, socket `manaiger`) were set explicitly, as the
hard constraint asks, and are the values the README uses; only the data folder was put in a temporary folder. The
repository was not published yet when this run was made, so the clone from GitHub could not be tried: the run cloned
the local repository instead.

```text
# (the repository was not published yet: cloned from the local repository instead)
$ python3 -m manager &
manager 0.1.0 ready on http://127.0.0.1:8730 (data: <tmp>/manaiger, tmux socket: manaiger)
token: run `manager token` (kept in <tmp>/manaiger/runtime/api_token, 0600)

$ python3 -m manager token
<token>

$ curl -s -H "Authorization: Bearer $(python3 -m manager token)" http://127.0.0.1:8730/sessions
{"sessions": []}
$ T="$(python3 -m manager token)"
curl -s -H "Authorization: Bearer $T" -X POST http://127.0.0.1:8730/sessions \
     -d '{"name": "First", "tool": "shell", "cwd": "~"}' | cut -c1-120
{"id": "a4ae6f78", "name": "First", "tool": "shell", "cwd": "<tmp>/home", "grp": "", "created": 

$ tmux -L manaiger ls
am_a4ae6f78: 1 windows (created Wed Dec  2 07:53:29 2026)

$ kill 4094665
$ tmux -L manaiger kill-server && echo stopped
stopped

```
