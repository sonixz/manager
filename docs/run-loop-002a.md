# The one-terminal run · Loop 002a

A fresh clone of commit `abe9b60`, installed as the README says, then **one command**, `manager panel`, in a real
terminal of 100 × 30 (a tmux pane driven one key at a time). It was run on 2026-12-02 under WSL2 (Ubuntu 24.04),
Python 3.12, tmux 3.4, with a port, a tmux socket and a data folder of its own, in an environment built from nothing
(`env -i`). Its PATH had neither `claude` nor `codex`, as on the machine where the owner first tried 0.2.0.

```sh
git clone https://github.com/sonixz/manager.git && cd manager
python3 -m venv .venv && .venv/bin/pip install ".[panel]"
cd ~/code && ~/manager/.venv/bin/manager panel     # here: MANAGER_PORT, MANAGER_TMUX_SOCKET, MANAGER_HOME of the run
```

## What it shows

| Step | Seen |
|---|---|
| `manager status` before anything | `not running on port …`, exit 7 |
| `manager panel`, no engine running | the list 0.78 s after the command, the engine's start included; a notice: an engine was started for you, with its pid; the same line in the terminal, with the log's path |
| `n`, a name, the tool list | « Claude Code · not installed », « Codex · not installed », « Shell » |
| Claude Code chosen | under it: how to install it, and to run it once in a terminal to log in |
| Ctrl+S anyway | the engine refuses with one sentence naming `claude` and how to get it; no session, no tmux session |
| A shell, opened | under its screen: « A view, not its terminal: a attaches … · t types a line » and the keys passed to it |
| `1`, `2`, `3`, Enter on that screen | `123` typed at the shell's prompt, without attaching |
| `q` | the panel ends (exit 0); its engine does not |
| `manager status`, `manager stop`, `manager status` | running with its pid; stopped by that pid; not running |
| `tmux -L … ls` after the stop | the session is still there: sessions outlive the engine |
| `manager` in the foreground, then `manager stop` | the foreground engine is known by its record and ends |

The shell's own login notice (this run's PATH had no `/sbin`, so Ubuntu's message of the day said so) is cut from
the screens below; nothing else is. The temporary folder is shown as `<tmp>`.

## Transcript

```text
$ command -v claude codex        # neither is installed on this PATH
exit 1

$ manager status
not running on port 8757
exit 7

$ cd ~/code && manager panel        # the only command; a terminal of 100 x 30
(the list was on screen 0.78 s after the command, the engine's start included)

--- screen: the panel opens; it says it started an engine
 manAIger 0.2.1 · Sessions                                              local only · 127.0.0.1:8757
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session                     State        Tool         Folder

                                                 ▌
 ────────────────────────────────────────────────▌ An engine was started for you (pid 282656); it ─
                                                 ▌ keeps running after the panel: `manager stop`
                                                 ▌ stops it.
                                                 ▌
 ? Keys  n New  q Quit  ^t Theme

--- screen: n, a name, Tab to the tool, Enter: the tools, with those not installed
 manAIger 0.2.1 · Sessions                                              local only · 127.0.0.1:8757
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session   ╭──────────────────────────────────────────────────────────────────────────╮
            │                                                                          │
            │  Start a session                                                         │
            │                                                                          │
            │  Name      Agent                                                         │
            │  Tool      Shell                                                     ▲   │
            │  Folder    ~/code                                                        │
            │           ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
            │  Level    ▊  Claude Code · not installed                              ▎  │
            │  Access   ▊  Codex · not installed                                    ▎  │
            │           ▊  Shell                                                    ▎  │
            │  Group    ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
            │  Parent    none: a session of your own                               ▼   │
            │                                                                          │
            │  Enter in a text field or Ctrl+S starts it · Tab moves · Escape changes  │
            │  nothing                                                                 │
            │                                                                          │
            ╰──────────────────────────────────────────────────────────────────────────╯

                                                 ▌
 ────────────────────────────────────────────────▌ An engine was started for you (pid 282656); it ─
                                                 ▌ keeps running after the panel: `manager stop`
                                                 ▌ stops it.
                                                 ▌
 esc Dismiss menu  ^s Start it

--- screen: Claude Code chosen: how to get it
 manAIger 0.2.1 · Sessions                                              local only · 127.0.0.1:8757
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.
            ╭──────────────────────────────────────────────────────────────────────────╮
  Session   │                                                                          │
            │  Start a session                                                         │
            │                                                                          │
            │  Name      Agent                                                         │
            │  Tool      Claude Code · not installed                               ▼   │
            │           not installed: install it with: curl -fsSL                     │
            │           https://claude.ai/install.sh | bash, then run claude once in   │
            │           a terminal to log in                                           │
            │  Folder    ~/code                                                        │
            │           the panel is in ~/code: a relative folder is taken from there  │
            │  Level     the group's level, or auto                                ▼   │
            │  Access    the group's access, or open                               ▼   │
            │           level and access: Claude Code and Codex only                   │
            │  Group     none (a new name makes a group)                               │
            │  Parent    none: a session of your own                               ▼   │
            │                                                                          │
            │  Enter in a text field or Ctrl+S starts it · Tab moves · Escape changes  │
            │  nothing                                                                 │
            │                                                                          │
            ╰────────────────────────────────────▌
 ────────────────────────────────────────────────▌ An engine was started for you (pid 282656); it ─
                                                 ▌ keeps running after the panel: `manager stop`
                                                 ▌ stops it.
                                                 ▌
 esc Cancel  ^s Start it

--- screen: Ctrl+S: the engine refuses, with the same sentence; nothing is made
 manAIger 0.2.1 · Sessions                                              local only · 127.0.0.1:8757
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session                     State        Tool         Folder

                                                 ▌
                                                 ▌ An engine was started for you (pid 282656); it
                                                 ▌ keeps running after the panel: `manager stop`
                                                 ▌ stops it.
                                                 ▌

                                                 ▌
                                                 ▌ start: Claude Code is not installed here: no
                                                 ▌ program « claude » on the engine's PATH or in
                                                 ▌ ~/.local/bin; install it with: curl -fsSL
 ────────────────────────────────────────────────▌ https://claude.ai/install.sh | bash, then run  ─
                                                 ▌ claude once in a terminal to log in, then
                                                 ▌ start the session again
                                                 ▌
 ? Keys  n New  q Quit  ^t Theme

--- screen: a shell, opened: the screen says it is a view
 manAIger 0.2.1 · Session                                               local only · 127.0.0.1:8757
  First  ○ idle  Shell · ~/code · tmux am_0a17f79f
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ you@host:~/code$                                 ▌                                                │
 │                                               ▌ start: Claude Code is not installed here: no   │
 │                                               ▌ program « claude » on the engine's PATH or in  │
 │                                               ▌ ~/.local/bin; install it with: curl -fsSL      │
 │                                               ▌ https://claude.ai/install.sh | bash, then run  │
 │                                               ▌ claude once in a terminal to log in, then      │
 │                                               ▌ start the session again                        │
 │                                               ▌                                                │
 │                                                                                                │
 ╰───────────────────────────────────────────────▌                                                ╯
  A view, not its terminal: a attaches (Ctrl+B, D▌ « First » started (Shell). Enter opens it.
  Passed to it: ↑ ↓ ← → Enter Tab Shift+Tab 1 2 3▌
 ? Keys  esc Back  t Type a line  k Send a key  a Attach  s Stop  r Restart  x Archive  ^t Theme

--- screen: 1, 2, 3, Enter: passed to the shell, without attaching
 manAIger 0.2.1 · Session                                               local only · 127.0.0.1:8757
  First  ○ idle  Shell · ~/code · tmux am_0a17f79f
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ you@host:~/code$ 123                             ▌                                                │
 │                                               ▌ start: Claude Code is not installed here: no   │
 │                                               ▌ program « claude » on the engine's PATH or in  │
 │                                               ▌ ~/.local/bin; install it with: curl -fsSL      │
 │                                               ▌ https://claude.ai/install.sh | bash, then run  │
 │                                               ▌ claude once in a terminal to log in, then      │
 │                                               ▌ start the session again                        │
 │                                               ▌                                                │
 │                                                                                                │
 ╰───────────────────────────────────────────────▌                                                ╯
  A view, not its terminal: a attaches (Ctrl+B, D▌ « First » started (Shell). Enter opens it.
  Passed to it: ↑ ↓ ← → Enter Tab Shift+Tab 1 2 3▌
 ? Keys  esc Back  t Type a line  k Send a key  a Attach  s Stop  r Restart  x Archive  ^t Theme

--- screen: q: the panel ends; its engine does not
manager: no engine answered on 127.0.0.1:8757, so one was started in the background (pid 282656, log
: <tmp>/data/runtime/engine.log); it keeps running after the panel: `manager sto
p` stops it
panel-exit=0
bash-5.2$

$ manager status
running: pid 282656, port 8757, version 0.2.1, since 2026-12-02 13:49
data: <tmp>/data · log (when started by the panel): <tmp>/data/runtime/engine.log
exit 0

$ tmux -L manager-run6 ls
am_0a17f79f: 1 windows (created Wed Dec  2 13:49:36 2026)

$ manager stop
stopped the engine (pid 282656, port 8757); its sessions keep running in tmux, and the next start finds them
exit 0

$ manager status
not running on port 8757
exit 7

$ tmux -L manager-run6 ls        # the sessions outlive the engine
am_0a17f79f: 1 windows (created Wed Dec  2 13:49:36 2026)

$ manager stop        # again: nothing to stop
no engine runs on port 8757 for this data folder
exit 0

$ manager        # the engine in the foreground, as before (here in the background of this script)
manager 0.2.1 ready on http://127.0.0.1:8757 (data: <tmp>/data, tmux socket: manager-run6)
token: run `manager token` (kept in <tmp>/data/runtime/api_token, 0600)

$ manager status
running: pid 283095, port 8757, version 0.2.1, since 2026-12-02 13:49
data: <tmp>/data · log (when started by the panel): <tmp>/data/runtime/engine.log
exit 0

$ manager stop
stopped the engine (pid 283095, port 8757); its sessions keep running in tmux, and the next start finds them
exit 0
(the foreground engine, pid 283095: ended)
```
