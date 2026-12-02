# The panel and Agent Manager GD · a study for Loop 003

On 2026-12-02 the owner used manAIger 0.2.1 on another machine, logged in to Claude Code, and found the panel not good
enough: a word typed into a Claude Code session did not appear (a session's screen in 0.2.1 is a view, and letters go
to the panel); they expected the layout of Agent Manager GD (a narrow list of sessions on the left, the session itself
beside it); copying a login link out of a session was painful. They asked that the functions and the navigation of
Agent Manager GD be checked properly and the panel judged against them.

This page is that check. It reads the window of Agent Manager GD at commit `bbd88a0` (its Godot code:
`app/scripts/main.gd`, `app/scripts/session_card.gd`, `app/scripts/command_palette.gd`, the terminal extension in
`native/vtterm/`, its README and docs), read only. References are `file:line` in that repository. Then it compares
three ways to put a real terminal beside the tree, and says which one Loop 003 builds.

## 1. What a person uses in Agent Manager GD, and what the panel of 0.2.1 does

Legend for the last column: **003** is built in Loop 003; **later** goes to the BACKLOG (order not decided by the
owner); **out** belongs to a part that was not extracted into manAIger.

### Layout

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| Two parts side by side: a sidebar of 312 px on the left (brand, « + New session », « + Group », the queue « THEY WAIT FOR YOU », the list, a status line) and the session on the right (`main.gd:465-547`) | one full screen at a time: the list, or one session's screen | no side by side | **003** |
| A header over the session: name, meta line, state, « ↻ Resume » when ended, a « ⋯ » menu (`main.gd:548-625`) | a head line on the session's screen | the session's name and state over the terminal | **003** (in the status line) |
| Views Focus, Grid (up to 4 terminals), Board (tiles with a 12-line preview), History, Review (`main.gd:2407-2481`) | one view | grid, board, history and review views | later |
| Seven themes, list density (one line or a tile) (`main.gd:2171-2235`, `715-721`) | light and dark | more themes, tiles | later |
| A toast for 6 s (`main.gd:644-653`) | Textual notifications | none | |

### The session tree

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| Groups in their order, « no group » first; sessions by position then creation (`engine/store.py:124`, `244`) | the same order (from `GET /tree`) | none | |
| Group header « ▾/▸ NAME n · k waiting », click folds (`main.gd:1903-1925`) | « ▾ Backend (3) », no fold | fold a group; the count of those waiting | **003** (fold, waiting count) |
| Create a group (« + Group »), rename, delete (its sessions stay), default level, default access (`main.gd:7145-7265`) | none | create, rename, delete a group | **003** (new group by « move to », rename); default level and access later |
| Drag a group to reorder, a session onto a group or another session (`main.gd:1930-1937`, `7098-7141`) | none | move a session to a group | **003** (by a key, no drag); reorder later |
| A child marked « ↳ » with its parent's name (`session_card.gd:173-174`, `249-250`) | children indented under their parent | none (the panel nests deeper) | |
| A row: state dot (breathing when working), tool glyph and colour, name, level word, access mark, may-push mark, pending level, Brain light, a state word (`session_card.gd:153-218`) | name, state mark and word, tool, folder | tool glyph and level badge on a narrow row | **003** (state mark, tool glyph, level badge for ask/full) |
| A card flashes when its state changes (`session_card.gd:314-322`) | none | a mark when a session starts to wait | **003** (the waiting count and the window title of the status line) |
| The queue « THEY WAIT FOR YOU » with Approve, Refuse, Reply (`main.gd:1941-2049`) | none (approve from the session's screen) | approve from a list | later (in the session pane it is one key) |
| Selection: a click; Ctrl+Up and Ctrl+Down step through sessions (`main.gd:440-445`); no arrow keys in the list | arrows and Enter | none | |
| Double-click renames (`session_card.gd:329-330`) | none | rename | **003** (a key) |
| Right-click menu: Quick reply, Show in grid, Rename, Permissions, Resume its conversation, Fork, Finish its git branch, Wrap up, Archive, Move to group, Restart fresh, Stop, Remove and forget (`main.gd:7178-7213`) | stop, restart, archive | rename, resume, fork, move, wrap-up, remove, permissions, finish the branch | **003**: rename, resume, fork, move, wrap-up, remove; permissions and finish later |

### The terminal

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| A real terminal emulator (libghostty-vt in a GDExtension) running `tmux -L <socket> attach -t am_<id>` in a pty (`native/vtterm/src/vt_terminal.cpp:121-150`, `engine/sessions.py:1256-1259`) | the last lines as text, refreshed every 2 s | **the heart of the owner's complaint** | **003** |
| Every key typed goes to the session; only Ctrl+Shift shortcuts and F-keys reach the app (`main.gd:419-436`) | letters are the panel's keys; t for a line, k for a key | typing straight into the session | **003** |
| Ctrl+Shift+C copies, Ctrl+Shift+V and Shift+Insert paste (bracketed), middle click pastes; a tmux drag copies through OSC 52; lines that fill the width are joined again so long links come out whole (`vt_terminal.cpp:574-585`, `639-711`) | no copy, no paste | copy and paste | **003** (the terminal's own, through tmux) |
| Links: no click to open; copied only | none | copy a link without fighting the terminal | **003** (a key that lists the links) |
| Wheel scrolls tmux's history (`vt_terminal.cpp:757-766`) | none | scrollback | **003** (tmux's own) |
| One terminal per session, kept alive while hidden (`main.gd:2392-2404`) | — | switching is instant there | **003** (a switch is a new attach, measured) |
| The last screen stays when the program ends (remain-on-exit); « ↻ Resume » in the header | « ended » with the status since 0.2.1 | none | |

### Starting and bringing back

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| New session: name, tool, group, where (this computer or a cloud sandbox), repository, folder with « Browse… », worktree, permission level, file access, Brain options, brief, Remote Control, secrets, MCP servers, first message (`main.gd:731-874`) | name, tool (installed or not), folder, level, access, group, parent | worktree, brief, first message, Remote Control | later (first message and worktree first); cloud, repositories, Brain, secrets, MCP: **out** |
| Resume a conversation (header, menu, palette, History with a choice of conversation) (`main.gd:2731-2816`) | none | resume | **003** (the latest conversation, or one chosen) |
| Fork « name (fork) » (`main.gd:2819-2827`) | none | fork | **003** |
| Restart fresh, revive shown as « brought back by » | restart | none | |

### Other session actions

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| Stop, archive (kept in History), remove and forget (asks) | stop, archive | remove | **003** |
| Permissions dialog: level capped by the parent, file access, extra folders, Claude Code's sandbox, git push, merge, « Apply and restart / at the end of its turn / at its next start » (`main.gd:2850-2968`) | level and access at the start only | permissions afterwards | later |
| Wrap up: its summary, then archive (`main.gd:2797-2803`) | none | wrap-up | **003** |
| Review view: changes, comments by line, « Send review » (`main.gd:6706-6904`) | none | review | later |
| History view: search, summaries, conversations, resume one (`main.gd:2658-2781`) | none | history | later |
| Usage page (tokens per tool, day, session); host dashboard | tokens today and memory on one line | pages | later |
| Notifications: a toast, the window's attention, a sound when an agent waits (`main.gd:1692-1751`) | none | a sign that a session waits | **003** (the count in the status line and the tree) |

### Keyboard

| Agent Manager GD | Panel 0.2.1 | Gap | |
|---|---|---|---|
| Ctrl+K palette, Ctrl+N new, Ctrl+F/G/B views, Ctrl+H history, Ctrl+R review, Ctrl+Up/Down next and previous session, Ctrl+A approve the first waiting, Ctrl+O orchestrator, F8/F9 voice; in a terminal add Shift; a Shortcuts page to rebind (`main.gd:352-376`, `7834-7855`) | one-letter keys on each screen, ? lists them | a way to reach the panel from inside a session; next and previous session from anywhere | **003** (a focus key and a few keys that work from the session pane) |
| A command palette with every action (`command_palette.gd`) | ? lists the keys | a palette | later |

### At start

Agent Manager GD starts its engine, restores the view and theme, selects the first session, and refreshes the list
every 2 s (`main.gd:267-323`); closing the window stops its engine and leaves the sessions in tmux. manAIger 0.2.1
starts an engine when none runs and leaves it running; it keeps that.

### Not extracted, so out of this loop

Cloud machines and sandboxes, repositories and deploy keys, experts, the MCP catalog, keys and the secrets vault,
voice and dictation, the Second Brain, the orchestrator (`main.gd:1056-1690`, `2985-6700`). They stay in Agent Manager
GD; each may come back in a loop of its own.

## 2. Neighbours: other open-source managers of agent sessions in a terminal

Read on 2026-12-02 from their public READMEs, docs and, where a fact needed it, their source. They are neighbours to
learn from: ideas and patterns only; no code of theirs is copied into manAIger. Agent Manager GD stays the first
reference.

| Project | Layout and navigation | How typing reaches the agent | Links and copy | tmux | Licence |
|---|---|---|---|---|---|
| **agent-manager** by wainmann, <https://github.com/wainmann/agent-manager> (Go, Bubble Tea) | A session tree on the left (project folders that fold and reorder, rows dragged by a handle), the selected session beside it; the divider moves (`ctrl+]`); a full-screen list layout in its settings; `A` is a full-screen `tmux attach` | Enter or `→` « focuses the session in place (keys go to the agent, list stays) »; `←` comes back only when the caret is at the start of the agent's prompt; Ctrl+Q (or Ctrl+\\) always comes back and cannot be left unbound; a quick prompt bar on `space` types a line without focusing | A drag in the focused pane copies; a setting gives the terminal's own selection back; `y` copies the newest reply; a click opens a link; links found from OSC 8, a URL pattern, and a URL that reaches the right edge followed onto the next row; only `http`, `https` and `file` are opened | A private server (`-L agentmgr`), sessions `am_<id>`, which outlive the manager; a worktree per agent if asked | Apache-2.0 |
| **claude-squad**, <https://github.com/smtg-ai/claude-squad> (Go) | A list, and on the right a preview and a diff in tabs | Enter attaches full screen; Ctrl+Q comes back | not described | The default tmux server; exact-match targets (`-t=name`); a worktree and a branch per session | AGPL-3.0 |
| **agent-deck**, <https://github.com/asheshgoplani/agent-deck> (Go, Bubble Tea) | A list and a preview with a divider that moves; groups | Enter attaches full screen; Ctrl+Q comes back; a switcher inside sessions is off by default so as not to take an agent's keys | Shift+drag for the terminal's selection; keys copy the last answer, the visible pane « links included », a code block; system clipboard or OSC 52 | The default server unless a socket is set; output also read through tmux's control mode | MIT |
| **tmux-agent-sidebar**, <https://github.com/hiroppy/tmux-agent-sidebar> (Rust, a tmux plugin) | A sidebar pane inside the person's own tmux (`prefix+e`); `j`/`k`, Enter goes to the agent's pane, Esc comes back | The agent's pane is a real tmux pane: no proxy for the keys | — | The person's tmux | MIT |
| **Agent of Empires**, <https://github.com/njbrake/agent-of-empires> (Rust) | A TUI over « plain tmux sessions you can tmux attach to » (layout not confirmed) | attach; Ctrl+B D comes back | a module for links in the TUI | sessions that outlive the TUI; worktrees; sandboxes | MIT |
| **CCManager**, <https://github.com/kbwo/ccmanager> | A menu of sessions with Busy, Waiting or Idle | a session opens full screen; Ctrl+E comes back | — | no tmux: its own terminals | MIT |

What they teach, for the two panes:

- **A focused session is a real pane, and one key always comes back.** agent-manager and the tmux sidebar both put
  the agent in a pane that takes every key; agent-manager keeps one return key that can never be unbound and refuses
  return keys that collide with Tab, Enter or Escape. manAIger does the same with Ctrl+Space.
- **Most tools use Ctrl+Q to come back**, after a full-screen attach. manAIger keeps Ctrl+Space: a NUL byte no agent
  uses and no terminal swallows for flow control; the click also moves the focus.
- **Links:** follow a URL that reaches the right edge onto the next row, and open only `http` and `https` (from
  agent-manager); agent-deck copies « the visible pane, links included ». manAIger joins wrapped links and opens only
  `http` and `https`.
- **Exact-match targets** (`-t =name`, from claude-squad): a session name never picks another one by prefix.
- **A private tmux server** (agent-manager, and manAIger since its first loop) keeps the agents away from the person's
  own tmux and a stray `kill-server`.
- **Later, not in this loop:** a quick prompt bar that types a line without focusing (agent-manager), copy keys for
  the last answer or a code block (agent-deck), a movable divider.

## 3. A real terminal beside the tree: three ways

What the owner asks for is the terminal of Agent Manager GD: typing straight into the session, colours and full-screen
programs (Claude Code's menus), copy and paste, scrollback, and a narrow tree beside it. Three ways were weighed.

| | A. The panel lives inside tmux | B. A terminal widget in Textual | C. tmux control mode |
|---|---|---|---|
| How | `manager panel` makes a session of its own on the engine's tmux server: a narrow pane on the left runs the tree (Textual), the pane on the right runs `tmux attach` to the selected session (a nested client of the same server). The person's terminal attaches to that panel session. | A terminal emulator written in Python (pyte or similar) inside the Textual app, fed by `tmux attach` in a pty. | The panel speaks tmux's control protocol (`-CC`), receives each pane's output and draws it. |
| Typing latency | the terminal's own path through tmux: as fast as attaching by hand | every byte parsed and redrawn by Python; Textual repaints the widget | as B, plus the protocol |
| Colours, full-screen programs | tmux draws them: the same as attaching by hand | as good as the emulator; Claude Code's interface uses many sequences | needs an emulator too |
| Resize | tmux resizes the session to the pane | the widget must forward it | the same |
| Copy, paste, scrollback | the person's terminal pastes; tmux's mouse drag copies through OSC 52; the wheel scrolls tmux's history | to be written | to be written |
| When the session ends | the nested client ends; the pane says so and waits | to be handled | to be handled |
| New dependency | none (tmux is already required; Textual stays for the tree) | a terminal-emulator library | none, but a large protocol |
| Tests | offline: a test tmux server, keys sent with `send-keys`, screens read with `capture-pane` | unit tests of the widget | protocol tests |
| Risk | the panel talks to the engine's tmux server: every command must name its socket | slow, unfinished emulation of the hardest program to draw | most work for least gain |

A prototype of A on a test socket showed the three things it rests on: a nested client attaches to another session
of the same server; a key table of the panel's own (`key-table`, a session option) lets one key switch the focus
while every other key reaches the session; and what is typed in the right pane appears in the session, nowhere else.

**Chosen: A.** It is the only way that gives the fidelity of a real terminal with no new dependency, and it is the
way Agent Manager GD itself shows a session (tmux attach, in a real emulator: here the person's own terminal). It does
not change what the product is: `manager panel` stays the one command; Textual stays, for the tree and the dialogs.

What A costs, and how it is held:

- **The panel runs commands on the engine's tmux server.** Every tmux command of the panel goes through one function
  that adds `-L <socket>` and the engine's `tmux.conf`; a test records every tmux command the panel runs and fails if
  one lacks it. The panel's session is named `panel-<pid>`, never `am_…`, so the engine never lists it, and it is
  destroyed when its terminal goes away.
- **One key is the panel's.** Ctrl+Space moves the focus between the tree and the session. It sends a NUL byte that
  agents do not use (Claude Code, Codex and a shell prompt have no use for it) and exists on every keyboard layout
  (a backslash needs AltGr on some). It is shown at all times in the panel's status line. The mouse also moves the
  focus: a click in a pane selects it.
- **Ctrl+B is tmux's prefix inside the session pane**, as when attaching by hand: Claude Code's own Ctrl+B (a command
  in the background) is pressed twice there. The panel's own session has no prefix.
- **A switch is a new attach** (about a tenth of a second, measured in the tests), where Agent Manager GD keeps one
  terminal per session alive.

## 4. What Loop 003 builds, from this study

- Two panes, always: the tree on the left, the selected session on the right, live (A above); Ctrl+Space between
  them; the tree can be hidden at 80 columns (the session pane takes the whole width) and comes back with Ctrl+Space.
- Typing goes to the session: letters, Enter, arrows, Escape, Ctrl keys, paste, the mouse wheel.
- Links: a key lists the links on the session's screen (long links that wrapped are joined again) and copies one:
  through the terminal's clipboard (OSC 52), through `clip.exe` under WSL when it is there, and always into a file of
  the data folder; another key opens one in the browser when the system has a way to (`wslview`, `xdg-open`).
- In the tree: fold a group, the count of those waiting, a mark for the tool and for a level that asks or never asks;
  rename, move to a group (a new one by its name), resume (the latest conversation, or one chosen), fork, wrap-up,
  remove (asks), as well as new, stop, restart, archive.
- Kept from 0.2.1: the start dialog with the installed tools, the ended state, status and stop, one command, `?`.

Left for later, in no order the owner has chosen: grid and board views, a palette, history and review views,
permissions after the start, the queue of those waiting with approve and refuse, group order and default level and
access, drag and drop, more themes, first message and worktree in the start dialog, usage and host pages.
