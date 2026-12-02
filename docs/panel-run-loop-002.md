# The panel in a real terminal · Loop 002

A fresh clone of this repository at commit `3b13860`, installed as the README says (`python3 -m venv .venv`, then
`.venv/bin/pip install ".[panel]"`: Textual 8.2.8), on 2026-12-02 at 11:22 (local time), WSL2 (Ubuntu 24.04,
Python 3.12.3, tmux 3.4). Everything ran under `env -i` with its own `HOME` and `TMUX_TMPDIR` in a new temporary
folder, `TMUX` unset, and the run's own port (8754), tmux socket (`manager-run3`) and data folder, set explicitly.

The terminal was a real one: a pane of 100 x 30 of a tmux server on a socket of its own (`manager-run3-term`),
into which each key was sent one at a time, as a person types; each screen below is that pane, read back as text.
So the panel itself ran inside tmux, and its attach (key `a`) started a tmux client of the engine's own server from
there: the case where `TMUX` must be taken out of that one program's environment.

Masked below: the temporary folder (`<tmp>`), the machine's user and host names (`you@host`); the system's daily
login notice, printed by the shell at its start, is cut. The engine's token appears nowhere. Empty rows of the
screens are reduced to one.

What this run shows, in order:

| Step | Seen |
|---|---|
| `manager panel` without an engine | one line, exit 7 |
| `python3 -m manager panel` with a Python that does not have the extra | one line with the install command, exit 6 |
| `manager panel` with the engine running | the list on screen 0.46 s after the command |
| `n`, a name, Enter | a shell in the folder the panel was opened in (`~/code`), in the list |
| Enter, `t`, a line, Enter | the line reached the shell and its output is on the panel's screen |
| `a` | the panel stepped aside; tmux's own client showed the session; `tmux ls` said `(attached)` |
| Ctrl+B, D | back in the panel, on the same session's screen |
| `s`, then `n` | the question, then nothing changed |
| `s`, then `y` | stopped: its tmux session is gone, the record stays |
| `r` | started again |
| `x`, then `y` | archived: out of the list |
| Ctrl+T | the light theme; the choice is written to `panel.json` in the data folder |
| `q` | the panel ends with exit code 0 |

```text
# environment: env -i, HOME and TMUX_TMPDIR under a fresh temporary folder; TMUX unset
# MANAGER_PORT=8754 MANAGER_TMUX_SOCKET=manager-run3 MANAGER_HOME=<tmp>/data
# PATH: the clone's .venv/bin first
$ manager panel        # no engine yet
manager: no engine has started with the data folder <tmp>/data: start one in another terminal with `python3 -m manager`, with the same MANAGER_PORT and MANAGER_HOME
exit 7

$ python3 -m manager panel        # the system's Python, without the extra
manager: the panel needs Textual, an optional extra: pip install "manager[panel]"
exit 6

$ manager &
manager 0.2.0 ready on http://127.0.0.1:8754 (data: <tmp>/data, tmux socket: manager-run3)
token: run `manager token` (kept in <tmp>/data/runtime/api_token, 0600)

$ cd ~/code && manager panel        # in a terminal of 100 x 30
(the list was on screen 0.46 s after the command)

--- screen: the panel opens on an engine without sessions
 manAIger 0.2.0 · Sessions                                              local only · 127.0.0.1:8754
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session                     State        Tool         Folder

 ──────────────────────────────────────────────────────────────────────────────────────────────────

 ? Keys  n New  q Quit  ^t Theme

--- screen: n, then a name
 manAIger 0.2.0 · Sessions                                              local only · 127.0.0.1:8754
 memory 5.4 GB of 15.5 GB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session   ╭──────────────────────────────────────────────────────────────────────────╮
            │                                                                          │
            │  Start a session                                                         │
            │                                                                          │
            │  Name      First                                                         │
            │  Tool      Shell                                                     ▼   │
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
            ╰──────────────────────────────────────────────────────────────────────────╯

 ──────────────────────────────────────────────────────────────────────────────────────────────────

 esc Cancel  ^s Start it

--- screen: Enter: a shell in the folder the panel is in
 manAIger 0.2.0 · Sessions                                              local only · 127.0.0.1:8754
 memory 5.4 GB of 15.5 GB · tokens today 0
  Session                     State        Tool         Folder
  First                       ○ idle       Shell        ~/code

 ──────────────────────────────────────────────────────────────────────────────────────────────────
  First · ready                                  ▌
  id 68705d52                                    ▌ « First » started (Shell). Enter opens it.
  ~/code                                         ▌
 ⏎ Open  ? Keys  n New  a Attach  s Stop  r Restart  x Archive  q Quit  ^t Theme

--- screen: Enter opens it; t, a line, Enter
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ○ idle  Shell · ~/code · tmux am_68705d52
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ [the system's login notice, cut]
you@host:~/code$ echo hello from the panel
hello from the panel
you@host:~/code$

$ tmux -L manager-run3 ls        # from another terminal, while attached
am_68705d52: 1 windows (created Wed Dec  2 11:22:00 2026) (attached)

--- screen: Ctrl+B, D: back in the panel, on the same session
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ○ idle  Shell · ~/code · tmux am_68705d52
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ To run a command as administrator (user "root"), use "sudo <command>".                         │
 │ See "man sudo_root" for details.                                                               │
 │                                                                                                │
 │ Command 'update-motd' is available in the following places                                     │
 │  * /sbin/update-motd                                                                           │
 │  * /usr/sbin/update-motd                                                                       │
 │ The command could not be located because '/sbin:/usr/sbin' is not included in the PATH         │
 │ environment variable.                                                                          │
 │ This is most likely caused by the lack of administrative privileges associated with your user  │
 │ account.                                                                                       │
 │ update-motd: command not found                                                                 │
 │                                                                                                │
 │ This message is shown once a day. To disable it please create the                              │
 │ <tmp>/home/.hushlogin file.                                                │
 │ you@host:~/code$ echo hello from the panel                                                        │
 │ hello from the panel                                                                           │
 │ you@host:~/code$                                                                                  │

 ╰────────────────────────────────────────────────────────────────────────────────────────────────╯
 ? Keys  esc Back  t Type a line  k Send a key  a Attach  s Stop  r Restart  x Archive  ^t Theme

--- screen: s asks once
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ○ idle  Shell · ~/code · tmux am_68705d52
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ To run a command as administrator (user "root"), use "sudo <command>".                         │
 │ See "man sudo_root" for details.                                                               │
 │                                                                                                │
 │ Command 'update-motd' is available in the following places                                     │
 │  * /sbin/update-motd                                                                           │
 │  * /usr/sbin/update-motd                                                                       │
 │ The command could not be located because '/sbin:/usr/sbin' is not included in the PATH         │
 │ environment variable.                                                                          │
 │ This is most likely caused by the lack of administrative privileges associated with your user  │
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ Stop « First »? Its tmux session ends and its program with it; the record stays, and r starts it │
│ again. y: stop it · n: no                                                                        │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
 │ <tmp>/home/.hushlogin file.                                                │
 │ you@host:~/code$ echo hello from the panel                                                        │
 │ hello from the panel                                                                           │
 │ you@host:~/code$                                                                                  │

 ╰────────────────────────────────────────────────────────────────────────────────────────────────╯
 y Yes, do it  n No

--- screen: n: nothing changed
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ○ idle  Shell · ~/code · tmux am_68705d52
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ To run a command as administrator (user "root"), use "sudo <command>".                         │
 │ See "man sudo_root" for details.                                                               │
 │                                                                                                │
 │ Command 'update-motd' is available in the following places                                     │
 │  * /sbin/update-motd                                                                           │
 │  * /usr/sbin/update-motd                                                                       │
 │ The command could not be located because '/sbin:/usr/sbin' is not included in the PATH         │
 │ environment variable.                                                                          │
 │ This is most likely caused by the lack of administrative privileges associated with your user  │
 │ account.                                                                                       │
 │ update-motd: command not found                                                                 │
 │                                                                                                │
 │ This message is shown once a day. To disable it please create the                              │
 │ <tmp>/home/.hushlogin file.                                                │
 │ you@host:~/code$ echo hello from the panel                                                        │
 │ hello from the panel                                                                           │
 │ you@host:~/code$                                                                                  │

 ╰────────────────────────────────────────────────────────────────────────────────────────────────╯
 ? Keys  esc Back  t Type a line  k Send a key  a Attach  s Stop  r Restart  x Archive  ^t Theme

--- screen: s, y: stopped
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ✕ missing  Shell · ~/code · tmux am_68705d52
  its tmux session is gone (r makes it again)
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ (an empty screen)                                                                              │

 ╰────────────────────────────────────────────────────────────────────────────────────────────────╯
 ? Keys  esc Back  r Restart  x Archive  ^t Theme

--- screen: r: started again
 manAIger 0.2.0 · Session                                               local only · 127.0.0.1:8754
  First  ○ idle  Shell · ~/code · tmux am_68705d52
 ╭────────────────────────────────────────────────────────────────────────────────────────────────╮
 │ To run a command as administrator (user "root"), use "sudo <command>".                         │
 │ See "man sudo_root" for details.                                                               │
 │                                                                                                │
 │ you@host:~/code$                                                                                  │

 │                                               ▌                                                │
 │                                               ▌ « First » started again.                       │
 ╰───────────────────────────────────────────────▌                                                ╯
 ? Keys  esc Back  t Type a line  k Send a key  a Attach  s Stop  r Restart  x Archive  ^t Theme

--- screen: x, y: archived, out of the list
 manAIger 0.2.0 · Sessions                                              local only · 127.0.0.1:8754
 memory 5.4 GB of 15.5 GB · processor 3 % · sessions 4.9 MB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session                     State        Tool         Folder

                                                 ▌
                                                 ▌ « First » started again.
                                                 ▌
 ──────────────────────────────────────────────────────────────────────────────────────────────────
                                                 ▌
                                                 ▌ « First » archived.
                                                 ▌
 ? Keys  n New  q Quit  ^t Theme

--- screen: Ctrl+T: the light theme (the characters are the same)
 manAIger 0.2.0 · Sessions                                              local only · 127.0.0.1:8754
 memory 5.4 GB of 15.5 GB · processor 3 % · sessions 4.9 MB · tokens today 0

   No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.

  Session                     State        Tool         Folder

                                                 ▌
                                                 ▌ « First » started again.
                                                 ▌
 ──────────────────────────────────────────────────────────────────────────────────────────────────
                                                 ▌
                                                 ▌ « First » archived.
                                                 ▌
 ? Keys  n New  q Quit  ^t Theme

--- screen: q: the panel ends
[detached (from session am_68705d52)]
panel-exit=0

$ cat ~/.local/share/manaiger/panel.json  (MANAGER_HOME/panel.json)
{"theme": "textual-light"}
```
