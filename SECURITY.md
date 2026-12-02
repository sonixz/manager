# Security

## Local only

manAIger is made to run on your own machine, for you. **Do not expose the engine on a network.** It was not
hardened for that, and it refuses the simple way of doing it: it binds 127.0.0.1 only, and any other value of
`MANAGER_HOST` stops the start.

Do not put it behind a reverse proxy or a tunnel either. A proxy on the same machine makes every caller look local,
and the token is then the only thing between the internet and your shells.

Publishing this source exposes no engine: a clone listens on 127.0.0.1 of the machine that starts it.

## The token

- **The engine's token** is made at the first start and kept in `<home>/runtime/api_token`, readable by your user
  only (mode 0600). `manager token` prints it. Whoever holds it has every right of the API, and the API starts
  programs and types into terminals: treat it as your password.
- **Each session gets a token of its own** (`MANAGER_SESSION_TOKEN` in its environment), made when its tmux session
  is made, replaced when it is made again, revoked when the session is archived or removed. The engine keeps only a
  SHA-256 digest of it. With a session's token, the engine allows looking at sessions, starting children, writing to
  the session's own children and bringing back an ended session; every other route answers 403. The engine's token
  is never written into a session's environment, settings or MCP configuration (a test reads them).
- **The panel** (`manager panel`) reads the engine's token from the same file, as `manager token` does, and talks to
  127.0.0.1 only. It never shows the token: not on a screen, not in a notification (its tests search every screen
  they see, and the pictures are searched before they are written). Attach runs the engine's own `tmux attach`
  command, on the engine's own socket.
- **The engine the panel starts** (since 0.2.1) is the same program as `python3 -m manager`, with the same
  environment as the panel and the same settings: 127.0.0.1 only, the same token file. It runs in a session of its
  own, so it outlives the panel and its terminal, until `manager stop`. Its output goes to `<home>/runtime/engine.log`
  (0600), which holds what the engine prints, never its token. It writes `<home>/runtime/engine.json` (0600): its
  pid, the start mark of that process, its port and a random instance id, which `GET /health` also answers (the id
  tells one engine from another; it gives no right). `manager stop` signals only a pid whose start mark and instance
  id both match, and never a process found by its name.

- **The panel's two panes** (since 0.3.0) live on the engine's own tmux server, in a session of the panel's own
  (`panel-<pid>`). The right pane is a tmux client attached to one session, as `tmux attach` would be, so what is
  typed there reaches that session only. Every tmux command of the panel names the engine's socket (a test writes them
  all down). The session ends when its terminal goes or at `q`; the engine and the sessions do not. A link copied
  from a session goes to tmux's buffer, the terminal's clipboard (OSC 52), the Windows clipboard under WSL, and
  `<home>/runtime/link.txt` (0600). Only `http` and `https` links are opened, with `wslview` or `xdg-open`, never
  through a shell.

## What is known to be weak

Listed so that nobody is surprised.

- **The token file can still be read by a session.** Every session runs as your user, so a program in it could read
  `<home>/runtime/api_token` and get every right. Claude Code sessions are launched with deny rules on that folder
  (its own tools, and the shell commands it recognises) and can run in Claude Code's own sandbox; Codex sessions and
  shells get no such rule. Per-session tokens remove the need for a session to read the file, not the possibility.
- **Plain HTTP and one owner token.** No TLS, no limit on failed attempts. Request bodies are capped at 1 MB.
- **`GET /health` answers without a token** (it says only that the engine runs, and its version).
- **Every session can look at every other one:** a session's token reads the list, the status and the screen of all
  sessions, as in the source app. It cannot type into them, except into its own children.
- **Sessions are not isolated from each other**, nor from your files, beyond what the agent CLIs themselves enforce
  (their permission levels and sandbox). manAIger launches your own tools, with your own logins.
- **Session tokens do not expire** while their session lives; they are not salted (they are random, 256 bits).
- **Agents read what is on their screen and in their children's screens.** Text from outside (a web page, a file)
  can reach an agent that way; manAIger does not filter it.

## Reporting a fault

Please report it privately, with GitHub's private vulnerability reporting: on the repository, the Security tab,
then Report a vulnerability. There is no e-mail address for this.

Say what you did, what happened, and on which commit. A way to reproduce it with shell sessions on a throwaway data
folder helps most. Please do not send a real token, a real key or the content of a real session.

What is listed above is known: an issue or a pull request is the right place for it. A fault that is not on the
list, or one that works against an engine used as this page says (local, not exposed), is what the private report
is for.

## What to expect

This is a small project, maintained by one person. A report is read and answered when that is possible; no delay is
promised. A fault that is confirmed is fixed in the open, with a test, and the report is credited if you wish.

## Versions

There are no releases yet. Only the `main` branch is maintained.
