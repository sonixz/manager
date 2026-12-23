# Security

## Local only

manAIger is made to run on your own machine, for you. **Do not expose the engine on a network.** It was not
hardened for that, and it refuses the simple way of doing it: it binds 127.0.0.1 only, and any other value of
`MANAGER_HOST` stops the start.

Do not put it behind a reverse proxy or a tunnel either. A proxy on the same machine makes every caller look local,
and the token is then the only thing between the internet and your shells.

Publishing this source exposes no engine: a clone listens on 127.0.0.1 of the machine that starts it.

A client from outside (since 0.4.0) does not open the engine to a network either: a tunnel starts the client's MCP
command on this machine, which reads the client's token from a file and calls 127.0.0.1. The token never crosses the
tunnel; whoever can reach the tunnel's other end can do what that client's level allows, no more.

## The token

- **The engine's token** is made at the first start and kept in `<home>/runtime/api_token`, readable by your user
  only (mode 0600). `manager token` prints it. Whoever holds it has every right of the API, and the API starts
  programs and types into terminals: treat it as your password.
- **Each session gets a token of its own** (`MANAGER_SESSION_TOKEN` in its environment), made when its tmux session
  is made, replaced when it is made again, revoked when the session is archived or removed. The engine keeps only a
  SHA-256 digest of it. With a session's token, the engine allows looking at sessions, starting children, writing to
  the session's own children and bringing back an ended session; every other route answers 403. The engine's token
  is never written into a session's environment, settings or MCP configuration (a test reads them).
- **A client's token** (since 0.4.0) is made by the owner (`POST /mcp-clients`) and written once, in
  `<home>/mcp-clients/<id>.token` (0600, folder 0700), for the client's MCP command to read; the engine keeps only its
  SHA-256 and compares digests in constant time. It opens the `/client` routes only, and only what its level allows
  (read: look; drive: start in its places, write to and stop its own sessions). The engine's token and a session's
  token are refused there (401), and a client's token is refused everywhere else (401). No answer, listing or
  command holds it. Revoking deletes the file; the next call gets 401. Claude Code sessions get deny rules on that
  folder, as on `runtime/`.
- **What a client reads is masked** (best effort): the engine's own token, every session's and every client's (by
  their digests), and the usual shapes of keys (private key blocks, provider keys, GitHub, Slack and AWS key shapes,
  JWTs, `Bearer …`, `NAME_KEY=value`). A secret that is neither known nor shaped like a key passes. A client never
  sees a session's folder, command or tmux name.
- **Every stop is recorded:** who (the owner, a session, `client:<id>`), when, why, and the last screen, masked.
- **The memory** (since 0.5.0, when `MANAGER_MEMORY_URL` is set): the archivist's owner token stays in the owner's
  file (`MANAGER_MEMORY_TOKEN_FILE`), read by the engine at each call and never written, logged or given to a session;
  Claude Code sessions are denied reading that file. Each Claude Code or Codex session gets an access of its own,
  whose token is written once in `<home>/memory/<id>.token` (0600, folder 0700) and read by the session's relay; its
  MCP configuration, command line and environment hold none. Archive and remove revoke it in the archivist and delete
  the file. A client reads those tokens masked.
- **Repositories** (since 0.6.0): each connected repository has a key of its own, made by `ssh-keygen` in
  `<home>/keys/<id>/` (0600, folder 0700). No answer, log or record holds the private key; answers hold the public key
  (the owner's) or its fingerprint (a client's). A session gets a key's **path** in `GIT_SSH_COMMAND` only when its
  folder is that repository's clone, a folder in it or a worktree of it; a client's session, or one under it, only for
  a repository ticked for that client. Claude Code sessions are denied `<home>/keys/**`. Only the public key leaves the
  machine (`gh repo deploy-key add <key>.pub`). The engine keeps its own `known_hosts`; provisioning fills it with the
  host keys GitHub's API publishes (over HTTPS, through `gh`) before the first SSH contact, then checks strictly; a
  known key that differs stops it.
- **The GitHub CLI** (`MANAGER_GH`) is the owner's, signed in by the owner in a terminal he sees. The engine runs it
  without a shell and without `GH_TOKEN` or `GITHUB_TOKEN`, keeps nothing of `gh auth status` but the account, scopes
  and where the token is kept, and never reads the token. Claude Code sessions are denied `~/.config/gh/**` (and
  `$GH_CONFIG_DIR` when set). A client creates a repository only under the owner's policy: off until he names a root
  folder and sets `provision` in its profile; private unless the policy allows public; deploy keys read only unless it
  allows writing; nothing that exists is taken over and a visibility is never changed.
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
- **A client's token file can be read by a session**, as the engine's can (finding M10 of the hosted lab): same user.
  Claude Code sessions are denied the folder by their deny rules; Codex and shell sessions are not.
- **A session's memory token can be read by another session**, by a program of its own (same user, finding M10):
  with it, that program speaks to the memory in the other session's name. Claude Code sessions are denied the folder;
  Codex and shells are not. The owner token's file is outside the engine's folder, and the same applies to it if your
  user can read it.
- **A repository's private key can be read by a session**, by a program of its own (same user, finding M10). Claude
  Code sessions are denied the folder; Codex and shells are not. A session whose folder is in a repository already has
  that key in its environment's command.
- **The GitHub CLI's token is a plain file on a machine without a keyring** (`~/.config/gh/hosts.yml`): any program run
  as the engine's user can read it, an agent's included. The engine says so (`GET /github`, `"storage": "file"`) and
  denies Claude Code sessions the folder; it cannot do more while sessions run as the same user. With a keyring, `gh`
  keeps it there. A token with fewer scopes (`repo`, `admin:public_key`) limits what a leak opens.
- **A deploy key with write access lets a session push to that repository whatever its git rights:** the deny rules on
  `git push` meet Claude Code's own tools only. That is why the policy gives read-only keys by default.
- **A secret given to a session** (since 0.8.0) is readable by that session's program, as it must be, and by any
  program of the same user while the session runs (its environment in `/proc`). The launcher's ticket is on its
  command line for at most 90 seconds: a program of the same user can see it and trade it first; the session then
  does not start, and says so. The provider's command runs as the engine's user, so whatever reaches it — a token
  file, a rule of the machine — a session's program can reach too, while engine and sessions are one user.
- **`full` for a client's sessions** (since 0.7.0, only with `MANAGER_CLIENT_FULL=on` and the owner's cap `full`):
  nothing is asked, so whatever the agent decides runs, within the deny rules and the `contained` keys, which Claude
  Code applies in every mode. Neither stops a script the agent writes: only the sandbox (`sandbox` in the profile) or
  the operating system's permissions do. Turn it on only on a machine made to be a sandbox, with no key of yours on
  it that a session should not reach.
- **A client's sessions may not push or merge by default** (`MANAGER_CLIENT_GIT=off`): that is a deny rule given to
  Claude Code, which a script run by the agent does not meet; Codex gets no such rule.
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
