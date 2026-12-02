# The panel in a real terminal · Loop 003

Two runs on 2026-12-02, on the machine where manAIger is built (WSL2, Ubuntu 24.04, tmux 3.4), with the owner's leave
given that day for the run with a real agent. Each screen below is what the terminal showed (`capture-pane`). The
temporary folder, the person's user and machine names, and the plan name in Claude Code's banner are replaced by
stand-ins of the same length, so that the panes stay aligned.

## A · A fresh clone, one command, two shells and a full-screen program

- **Install:** a fresh clone of the commit under test in a temporary folder, then `python3 -m venv .venv` and
  `pip install ".[panel]"`.
- **Environment:** built from nothing (`env -i`), with its own port (8760), tmux socket (`manager-run7`) and data
  folder.
- **Terminal:** a 120 × 34 pane of a tmux server of its own (`manager-run7-term`).
- **Keys:** sent to it with `send-keys`, one at a time, with half a second after each key. The times below include
  those pauses.

```text
$ manager status
not running on port 8760
exit 7

$ cd ~/code && manager panel        # the only command; a terminal of 120 x 34
(the two panes were on screen 0.78 s after the command, the engine's start included)

--- screen: the two panes; nothing yet
── Sessions ──────────────────┬── no session ───────────────────────────────────────────────────────────────────────────
                              │
 No session yet: n starts     │  No session shown.
 one.                         │
                              │  Ctrl+Space: to the tree, then choose one with ↑ ↓.
                              │
                              │
▌                             │
▌ An engine was started for   │
▌ you (pid 364187); it        │
▌ keeps running after the     │
▌ panel: `manager stop`     ──│
▌ stops it.                   │
 Enter: type · n new · ? keys │
 manAIger                                                                 Ctrl+Space  to the session · ? keys · q quits

--- screen: n: the dialog takes the whole window
── Sessions ────────────────────────────────────────────────────────────────────────────────────────────────────────────

 No session yet: n starts one.

                      ╭──────────────────────────────────────────────────────────────────────────╮
                      │                                                                          │
                      │  Start a session                                                         │
                      │                                                                          │
                      │  Name      Notes                                                         │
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

▌
▌ An engine was started for you (pid 364187); it keeps running after the panel: `manager stop` stops it.              ──
▌
 esc Cancel  ^s Start it
 manAIger                                                                 Ctrl+Space  to the session · ? keys · q quits

--- screen: a shell, shown on the right at once
── Sessions ──────────────────┬── Notes ────────────────────────────────────────────────────────────────────────────────
 ○ ❯ Notes                    │me@pc:~/code$
                              │
                              │
▌                             │
▌ An engine was started for   │
▌ you (pid 364187); it        │
▌ keeps running after the     │
▌ panel: `manager stop`       │
▌ stops it.                   │
▌                           ──│
▌                             │
▌ « Notes » started: Enter    │
▌ to type in it.              │
 Enter: type · n new · ? keys │
 manAIger                                              « Notes » ○ idle   Ctrl+Space  to the session · ? keys · q quits

--- screen: Enter, then vim in the session pane: a full-screen program, drawn by tmux
── Sessions ──────────────────┬── Notes ────────────────────────────────────────────────────────────────────────────────
 ● ❯ Notes                    │Written in the session pane, with vim.
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
                              │~
──────────────────────────────│~
 ● working                    │~
 Shell                        │~
 ~/code                       │~
 Enter: type · n new · ? keys │
 manAIger                                              « Notes » ● working   Ctrl+Space  to the tree · Ctrl+B is tmux's

$ cat ~/code/notes.txt
Written in the session pane, with vim.

--- screen: Ctrl+Space, n: a second shell, shown at once
── Sessions ──────────────────┬── Second ───────────────────────────────────────────────────────────────────────────────
 ○ ❯ Notes                    │me@pc:~/code$
 ○ ❯ Second                   │
                              │
                              │
▌                           ──│
▌ « Second » started: Enter   │
▌ to type in it.              │
▌                             │
 Enter: type · n new · ? keys │
 manAIger                                             « Second » ○ idle   Ctrl+Space  to the session · ? keys · q quits
(Up: « Notes » shown again 525 ms after the key, polling included)

--- screen: l: the links on « Notes »'s screen, the newest first; the long one whole
── Sessions ────────────────────────────────────────────────────────────────────────────────────────────────────────────
 ○ ❯ Notes
 ○ ❯ Second

                      ╭──────────────────────────────────────────────────────────────────────────╮
                      │                                                                          │
                      │  Links on « Notes »'s screen, the newest first                           │
                      │                                                                          │
                      │  ▊▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▎  │
                      │  ▊ https://example.com/oauth/authorize?response_type=code&client_id=0 ▎  │
                      │  ▊ 123456789&redirect_uri=http%3A%2F%2Flocalhost%3A54545%2Fcallback&s ▎  │
                      │  ▊ cope=user%3Aprofile&state=run7-1796241122                          ▎  │
                      │  ▊▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▎  │
                      │                                                                          │
                      │  Enter copies it · no browser opener here (wslview, xdg-open) · Escape:  │
                      │  back                                                                    │
                      │                                                                          │
                      ╰──────────────────────────────────────────────────────────────────────────╯

────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
▌
▌ « Second » started: Enter to type in it.
▌
 Enter: type · n new · ? keys
 manAIger                                              « Notes » ○ idle   Ctrl+Space  to the session · ? keys · q quits

--- screen: Enter: copied
── Sessions ──────────────────┬── Notes ────────────────────────────────────────────────────────────────────────────────
 ○ ❯ Notes                    │me@pc:~/code$ vim -u NONE -N notes.txt
 ○ ❯ Second                   │me@pc:~/code$ printf '%s\n' 'https://example.com/oauth/authorize?response_type=code&clien
                              │t_id=0123456789&redirect_uri=http%3A%2F%2Flocalhost%3A54545%2Fcallback&scope=user%3Aprofi
                              │le&state=run7-1796241122'
                              │https://example.com/oauth/authorize?response_type=code&client_id=0123456789&redirect_uri=
                              │http%3A%2F%2Flocalhost%3A54545%2Fcallback&scope=user%3Aprofile&state=run7-1796241122
                              │me@pc:~/code$
                              │
                              │
▌                             │
▌ « Second » started: Enter   │
▌ to type in it.              │
▌                             │
▌                             │
▌ Copied to the tmux buffer   │
▌ and your terminal's         │
▌ clipboard (OSC 52, if the   │
▌ terminal allows it);      ──│
▌ /srv/you/work/trial-run07   │
▌ /data/runtime/link.txt.     │
▌                             │
 Enter: type · n new · ? keys │
 manAIger                                              « Notes » ○ idle   Ctrl+Space  to the session · ? keys · q quits

$ cat ~/.local/share/... the data folder's runtime/link.txt
https://example.com/oauth/authorize?response_type=code&client_id=0123456789&redirect_uri=http%3A%2F%2Flocalhost%3A54545%2Fcallback&scope=user%3Aprofile&state=run7-1796241122

$ tmux -L manager-run7 show-buffer
https://example.com/oauth/authorize?response_type=code&client_id=0123456789&redirect_uri=http%3A%2F%2Flocalhost%3A54545%2Fcallback&scope=user%3Aprofile&state=run7-1796241122

--- screen: z: the session alone, the whole width
── Notes ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
me@pc:~/code$ vim -u NONE -N notes.txt
me@pc:~/code$ printf '%s\n' 'https://example.com/oauth/authorize?response_type=code&client_id=0123456789&redirect_uri=ht
tp%3A%2F%2Flocalhost%3A54545%2Fcallback&scope=user%3Aprofile&state=run7-1796241122'
https://example.com/oauth/authorize?response_type=code&client_id=0123456789&redirect_uri=http%3A%2F%2Flocalhost%3A54545%
2Fcallback&scope=user%3Aprofile&state=run7-1796241122
me@pc:~/code$

 manAIger                                                 « Notes » ○ idle   Ctrl+Space  to the tree · Ctrl+B is tmux's

--- screen: Ctrl+Space, ↓, s, y: « Second » stopped; the pane says so
── Sessions ──────────────────┬── Second ───────────────────────────────────────────────────────────────────────────────
 ○ ❯ Notes                    │
 ✕ ❯ Second                   │  « Second » has stopped: its tmux session is gone.
                              │
                              │  Ctrl+Space: to the tree (r starts it again there).
                              │
                              │
▌                             │
▌ Copied to the tmux buffer   │
▌ and your terminal's         │
▌ clipboard (OSC 52, if the   │
▌ terminal allows it);      ──│
▌ /srv/you/work/trial-run07   │
▌ /data/runtime/link.txt.     │
▌                             │
 Enter: type · n new · ? keys │
 manAIger                                          « Second » ✕ missing   Ctrl+Space  to the session · ? keys · q quits

--- screen: q: the panel ends; its engine and the sessions do not
manager: no engine answered on 127.0.0.1:8760, so one was started in the background (pid 364187, log: /srv/you/work/tria
l-run07/data/runtime/engine.log); it keeps running after the panel: `manager stop` stops it
[exited]
panel-exit=0
bash-5.2$


$ manager status
running: pid 364187, port 8760, version 0.3.0, since 2026-12-02 14:51
data: /srv/you/work/trial-run07/data · log (when started by the panel): /srv/you/work/trial-run07/data/runtime/engine.log
exit 0

$ tmux -L manager-run7 ls
am_8d287586: 1 windows (created Wed Dec  2 14:51:53 2026)
```

## B · One real Claude Code session, level ask, in an empty folder

- **Engine:** the same clone, and another trial engine (port 8761, socket `manager-run7b`).
- **`HOME`:** the person's own, so that Claude Code had its login, as in Loop 002.
- **The session:** made in the panel's dialog: Claude Code, level ask, and the empty folder the panel was started in.
- **The answers:** every answer was typed in the session pane, as keys in the terminal, with no `t`, no `k` and no
  attach:
  - the folder's trust question;
  - a prompt;
  - the approval to write a file.

```text
$ claude --version
2.1.334 (Claude Code)
$ cd <an empty folder> && manager panel

--- 14:52:58 · n, a name, Tab: the tool
── Sessions ────────────────────────────────────────────────────────────────────────────────────────────────────────────

 No session yet: n starts one.

                      ╭──────────────────────────────────────────────────────────────────────────╮
                      │                                                                          │
                      │  Start a session                                                         │
                      │                                                                          │
                      │  Name      Real agent                                                    │
                      │  Tool      Shell                                                     ▼   │
                      │  Folder    /srv/you/work/trial-run07/empty                               │
                      │           the panel is in /srv/you/work/trial-run07/empty: a relative    │
                      │           folder is taken from there                                     │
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

▌
▌ An engine was started for you (pid 365891); it keeps running after the panel: `manager stop` stops it.              ──
▌
 esc Cancel  ^s Start it
 manAIger                                                                 Ctrl+Space  to the session · ? keys · q quits

--- 14:53:14 · Claude Code, level ask, the empty folder
── Sessions ────────────────────────────────────────────────────────────────────────────────────────────────────────────

 No session yet: n starts one.

                      ╭──────────────────────────────────────────────────────────────────────────╮
                      │                                                                          │
                      │  Start a session                                                         │
                      │                                                                          │
                      │  Name      Real agent                                                    │
                      │  Tool      Claude Code                                               ▼   │
                      │  Folder    /srv/you/work/trial-run07/empty                               │
                      │           the panel is in /srv/you/work/trial-run07/empty: a relative    │
                      │           folder is taken from there                                     │
                      │  Level     ask: asks before every change                             ▼   │
                      │  Access    the group's access, or open                               ▼   │
                      │           level and access: Claude Code and Codex only                   │
                      │  Group     none (a new name makes a group)                               │
                      │  Parent    none: a session of your own                               ▼   │
                      │                                                                          │
                      │  Enter in a text field or Ctrl+S starts it · Tab moves · Escape changes  │
                      │  nothing                                                                 │
                      │                                                                          │
                      ╰──────────────────────────────────────────────────────────────────────────╯

────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

 esc Cancel  ^s Start it
 manAIger                                                                 Ctrl+Space  to the session · ? keys · q quits

--- 14:53:25 · Ctrl+S: Claude Code starts, shown on the right
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ● ✻ Real agent ?             │
                              │─────────────────────────────────────────────────────────────────────────────────────────
                              │ Accessing workspace:
                              │
                              │ /srv/you/work/trial-run07/empty
                              │
                              │ Quick safety check: Is this a project you created or one you trust? (Like your own
                              │ code, a well-known open source project, or work from your team). If not, take a moment
                              │ to review what's in this folder first.
                              │
                              │ Claude Code'll be able to read, edit, and execute files here.
                              │
                              │ Security guide
                              │
                              │ ❯ No, exit
                              │   Yes, I trust this folder
                              │
                              │ Enter to confirm · Esc to cancel
                              │
                              │
──────────────────────────────│
 ● working                    │
 Claude Code · level ask      │
 …/you/work/trial-run07/empty │
 Enter: type · n new · ? keys │
 manAIger                                      « Real agent » ● working   Ctrl+Space  to the session · ? keys · q quits

--- 14:53:31 · Enter (the focus goes to the session), Down: the menu moves in the pane
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ● ✻ Real agent ?             │
                              │─────────────────────────────────────────────────────────────────────────────────────────
                              │ Accessing workspace:
                              │
                              │ /srv/you/work/trial-run07/empty
                              │
                              │ Quick safety check: Is this a project you created or one you trust? (Like your own
                              │ code, a well-known open source project, or work from your team). If not, take a moment
                              │ to review what's in this folder first.
                              │
                              │ Claude Code'll be able to read, edit, and execute files here.
                              │
                              │ Security guide
                              │
                              │   No, exit
                              │ ❯ Yes, I trust this folder
                              │
                              │ Enter to confirm · Esc to cancel
                              │
                              │
──────────────────────────────│
 ● working                    │
 Claude Code · level ask      │
 …/you/work/trial-run07/empty │
 Enter: type · n new · ? keys │
 manAIger                                         « Real agent » ● working   Ctrl+Space  to the tree · Ctrl+B is tmux's

--- 14:53:36 · Enter: trusted; Claude Code waits for a prompt
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ○ ✻ Real agent ?             │
                              │ ▐▛███▛█   Claude Code v2.1.334
                              │▝▜██████▀  Opus 5.5               
                              │ ▝▝   ▝▝   /srv/you/work/trial-run07/empty
                              │
                              │
──────────────────────────────│                                                                     ◐ medium · /effort
 ○ idle                       │─────────────────────────────────────────────────────────────────────────────────────────
 Claude Code · level ask      │❯ Try "fix lint errors"
 …/you/work/trial-run07/empty │─────────────────────────────────────────────────────────────────────────────────────────
 Enter: type · n new · ? keys │  ⏸ manual mode on · ? for shortcuts · ← 2 agents
 manAIger                                            « Real agent » ○ idle   Ctrl+Space  to the tree · Ctrl+B is tmux's

--- 14:53:44 · a prompt typed in the session pane
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ○ ✻ Real agent ?             │
                              │ ▐▛███▛█   Claude Code v2.1.334
                              │▝▜██████▀  Opus 5.5               
                              │ ▝▝   ▝▝   /srv/you/work/trial-run07/empty
                              │
                              │
──────────────────────────────│─────────────────────────────────────────────────────────────────────────────────────────
 ○ idle                       │❯ Create a file hello.txt in this folder containing one line: hello from the pane.
 Claude Code · level ask      │  Nothing else.
 …/you/work/trial-run07/empty │─────────────────────────────────────────────────────────────────────────────────────────
 Enter: type · n new · ? keys │  ⏸ manual mode on
 manAIger                                            « Real agent » ○ idle   Ctrl+Space  to the tree · Ctrl+B is tmux's

--- 14:54:07 · Enter: it works, then asks before writing
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ◆ ✻ Real agent ?             │
                              │ ▐▛███▛█   Claude Code v2.1.334
                              │▝▜██████▀  Opus 5.5               
                              │ ▝▝   ▝▝   /srv/you/work/trial-run07/empty
                              │
                              │
                              │❯ Create a file hello.txt in this folder containing one line: hello from the pane.
                              │  Nothing else.
                              │
                              │● Write(hello.txt)
                              │
                              │
                              │─────────────────────────────────────────────────────────────────────────────────────────
                              │ Create file
                              │ hello.txt
                              │╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
                              │  1 hello from the pane
                              │╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
                              │ Do you want to create hello.txt?
                              │ ❯ 1. Yes
──────────────────────────────│   2. Yes, and switch to accept edits (auto-approve file edits and common file commands)
 ◆ approval                   │      for this session (shift+tab)
 Claude Code · level ask      │   3. No
 …/you/work/trial-run07/empty │
 Enter: type · n new · ? keys │ Esc to cancel · Tab to amend
 manAIger                    « Real agent » ◆ approval · 1 waiting for you   Ctrl+Space  to the tree · Ctrl+B is tmux's

--- 14:54:23 · Enter in the pane: approved; the file is written
── Sessions ──────────────────┬── Real agent ───────────────────────────────────────────────────────────────────────────
 ● ✻ Real agent ?             │
                              │ ▐▛███▛█   Claude Code v2.1.334
                              │▝▜██████▀  Opus 5.5               
                              │ ▝▝   ▝▝   /srv/you/work/trial-run07/empty
                              │
                              │
                              │❯ Create a file hello.txt in this folder containing one line: hello from the pane.
                              │  Nothing else.
                              │
                              │● Write(hello.txt)
                              │  ⎿  Wrote 1 line to hello.txt
                              │      1 hello from the pane
                              │
                              │● I created /srv/you/work/trial-run07/empty/hello.txt. It holds the single line hello
                              │  from the pane, followed by a line break.
                              │
                              │✻ Brewed for 3s · done 2:54 PM
                              │
                              │
──────────────────────────────│
 ● working                    │─────────────────────────────────────────────────────────────────────────────────────────
 Claude Code · level ask      │❯ cat hello.txt
 …/you/work/trial-run07/empty │─────────────────────────────────────────────────────────────────────────────────────────
 Enter: type · n new · ? keys │  ⏸ manual mode on · ? for shortcuts · ← 2 agents
 manAIger                                         « Real agent » ● working   Ctrl+Space  to the tree · Ctrl+B is tmux's

$ ls -A <the folder>; cat hello.txt
hello.txt
hello from the pane

$ manager status; manager stop
running: pid 365891, port 8761, version 0.3.0, since 2026-12-02 14:52
data: /srv/you/work/trial-run07/datab · log (when started by the panel): /srv/you/work/trial-run07/datab/runtime/engine.log
stopped the engine (pid 365891, port 8761); its sessions keep running in tmux, and the next start finds them
am_9d29bda3: 1 windows (created Wed Dec  2 14:53:17 2026)
```
