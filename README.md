# manAIger

*The repository, the package and the command are named `manager`; the documents say manAIger.*

**Coding-agent sessions in a tmux server of their own, a local API to drive them, and an MCP server that lets an
agent start and steer agents of its own,** and a panel in the terminal to see and drive them. Linux or WSL, Python
3.10+; the engine uses the standard library only, the panel one library (Textual), as an optional extra.

[Site](https://sonixz.github.io/manager/) · [Devlog](devlog/index.html) · [Status](STATUS.md) ·
[Security](SECURITY.md) · [Architecture](ARCHITECTURE.md)

manAIger is the engine of Agent Manager GD, a desktop app, extracted into a repository of its own. It is young:
version 0.8.0. Its window is **a panel in the terminal**, `manager panel`, laid out like Agent Manager GD's:
- the sessions as a narrow tree on the left;
- the selected session on the right, as its real terminal: what you type there reaches the agent;
- one key, Ctrl+Space, moves between the two.

One command is enough: when no engine runs, the panel starts one in the background. Everything else goes through its
HTTP API, with `curl` or your own client. Since 0.4.0 an assistant outside the machine (through a
tunnel, which starts a command) can be given a client of its own, with a level, and drive sessions through MCP:
[below](#a-client-from-outside). Since 0.5.0, when you name an archivist (a memory with an MCP server), each Claude
Code or Codex session gets an access of its own to it: [below](#each-session-its-own-access-to-the-memory). Since
0.6.0 a repository is connected with a key of its own, and a client the owner allowed can create one on GitHub:
[below](#repositories-and-github). Since 0.7.0 a client's profile holds a file access and the sandbox for its sessions,
the owner can give it the level `full` on a machine set as a sandbox, and the owner's API says what applies to it.
Since 0.8.0 a session can be given secrets by name, from a provider you name; the engine keeps none:
[below](#secrets-given-to-a-session).

![The panel: the tree on the left; on the right a real Claude Code session asks before writing a file, and the answer is typed there](devlog/img/loop-003-b-approval.png)

## Does it work today?

Yes, locally, on Linux and WSL. [STATUS.md](STATUS.md) is the full account; in short:

- **What works:** sessions (shells, Claude Code, Codex, Gemini CLI, OpenCode) in a private tmux server that outlive the engine; their
  records in SQLite; their state from the agents' own hooks; a local HTTP API for everything done to a session; an
  MCP server with eight tools, through which an agent starts children, writes to them and stops them; a token per
  session, checked by the engine; clients from outside, each with its own token and a level, through the same MCP
  program; a record of every stop; each session's own access to the memory (an archivist); repositories connected
  with a key of their own, used by the sessions in their folder, and repositories created on GitHub in recorded steps,
  by the owner or a client he allowed; the panel in the terminal.
- **How it was checked:** 228 tests, offline (Python 3.12 for 0.5.0 and 0.6.0; 3.13 in earlier loops), with and without the panel's library (the
  panel's own tests drive it with real key presses against a real engine); a run from a fresh clone
  ([docs/validation-loop-001.md](docs/validation-loop-001.md)); the panel in a real terminal
  ([docs/panel-run-loop-002.md](docs/panel-run-loop-002.md)), and from one command with no agent CLI installed
  ([docs/run-loop-002a.md](docs/run-loop-002a.md)), and in two panes, with vim and with a real Claude Code session
  answered in its own pane ([docs/run-loop-003.md](docs/run-loop-003.md)); a client's command run as a tunnel runs
  it, against an engine with a stand-in agent ([docs/run-loop-004.md](docs/run-loop-004.md)); sessions given their own
  access by a real archivist, a child's proposal filed in its own name ([docs/run-loop-005.md](docs/run-loop-005.md));
  repositories connected, checked, cloned and created through a client's MCP process, against stand-ins for GitHub's
  CLI, ssh-keygen and the SSH host ([docs/run-loop-006.md](docs/run-loop-006.md)); one real Claude Code session that listed the sessions, started a
  shell child and wrote to it, and was refused by the engine on a session not its own
  ([docs/real-agent-loop-002.md](docs/real-agent-loop-002.md)). The engine and the panel also started on Python 3.14
  on another machine; the tests run on 3.14 in CI only.
- **What was not tried:** a real Codex, Gemini CLI or OpenCode turn; a real tunnel and a real assistant driving a client; the real
  GitHub CLI, a real deploy key and GitHub itself (stand-ins only); the tests on Python 3.10, 3.11 and 3.14 on a machine of ours (CI runs
  them); macOS and native Windows.
- **What it is not:** safe on a network (below), or a terminal emulator of its own: the session pane is tmux,
  drawn by your own terminal.

## Local only: do not expose it

The engine binds 127.0.0.1 and refuses any other address. It speaks plain HTTP, trusts whoever holds its token, and
has no limit on attempts. Do not put it behind a proxy or a tunnel. [SECURITY.md](SECURITY.md) lists what is known
to be weak.

A client from outside does not change this: what a tunnel starts is the client's MCP command, on the same machine,
which calls the engine on 127.0.0.1. The engine's HTTP is never what the tunnel carries.

## A client from outside

An assistant that is not a process of this machine (through a tunnel that starts a command, for one) is given a
**client**: an id, a token of its own and a level. The owner makes it with the engine's token:

```sh
TOKEN=$(manager token)
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8730/mcp-clients \
  -d '{"name": "Assistant", "level": "drive", "cap": "edits", "places": ["/home/you/code/shop"]}'
```

The answer holds the client's `id` and its `command`, the one line to give the tunnel:
`python3 …/manager/mcp_agents.py --client <id> --home <data folder> --port <port>`. There is no key in it: the
process reads the client's token from `<home>/mcp-clients/<id>.token` (0600); the engine keeps only its digest.

| Level | Tools |
|---|---|
| `read` | `list_sessions`, `session_status`, `read_screen`: every session, reduced (no folder, no command) and masked; `list_repos`, `repo_status`: the repositories ticked for it |
| `drive` | the five, and `my_profile`, `start_session`, `send_to_session`, `wait_for_session`, `stop_session`, `session_changes`, `session_diff`, `plan_repo`, `create_repo`, `plan_connect_repo`, `connect_repo` |

**No tool of a client pushes, merges, tags or opens a pull request** (Loop 010, the owner's rule: publishing is a
coding session's, from its clone with the repository's own key, when its push right allows it). A client reads what
its sessions did instead: `session_changes` gives a session's last summary (or its last message), its branch, its
commits since it started and the files changed with their counts; `session_diff` the changes themselves, one file
(`path`) or all, cut after `max_lines` lines (400 by default, 2000 at most). Only for sessions it started and those
started under them; masked like a screen; nothing in the folder is changed.

**What a start says** (Loop 010, the lab's M28, M29, M31). `start_session` answers with `notes`: in a repository's
folder, that git there already uses the repository's own key and GitHub's host keys (a bare `ssh -T git@github.com`
uses neither and says the host is unknown, which proves nothing about git); when git has no identity there
(`user.name`, `user.email`), that a commit fails until you set one; when the session may not push; and with
`contained` file access, that Claude Code then asks the person before a shell command it cannot read through, at every
level, `full` too. `my_profile` says the first and the last, and `repo_status` whether the clone has an identity. A
`worktree` on a repository that has no commit yet is refused before anything is made. The branch is always the engine's own (`am/…`),
whatever the tool: no tool's own worktree option is used.

A drive client starts Claude Code, Codex, Gemini CLI or OpenCode (never a shell) only in its **places**, the folders the owner named for it
(it sees their names, never their paths), at most at its **cap** (`ask`, `edits` or `auto`; `full` too where the engine
allows it, below), with an optional first
message in words (no slash command, no line starting with `!`). It writes to the sessions it started, and stops or
interrupts those and the sessions started under them. It never presses keys: approvals stay the owner's. What it
reads is masked: the engine's tokens, the sessions' and the clients' (by their digest), and the usual shapes of keys
(best effort). How many of its sessions may run at once, and whether they may push and merge, are two settings below.

**Launch parameters** (since 0.7.0). A client's profile is the defaults and the floor of the sessions it starts:
- `access`: `open`, `contained` (the default: Claude Code's file tools read and write in the session's folder only,
  and get a refusal outside, in every mode) or `readonly`. `start_session` takes `access`; one less restricted than
  the profile's is raised to it, and the answer says so in `notes`. A child of such a session is never less
  restricted either.
- `sandbox`: Claude Code's own sandbox for its shell commands (it needs `bwrap` and `socat`). When the profile says
  `true`, every session the client starts has it, and a start is refused where it cannot run; a call may ask for it.
- `level`: at most the cap. The cap `full` (no permission prompts: `--dangerously-skip-permissions`) needs two things:
  the engine's setting `MANAGER_CLIENT_FULL=on`, which says the machine is a sandbox, and the owner's cap `full` on that
  client. With the setting off, `full` is refused, and a client already at `full` acts as `auto` (its answer says so)
  until the setting is on again. Claude Code refuses `full` as root: there a Claude Code session gets `auto`, said in
  `notes`. Deny rules and the `contained` keys hold at `full` too.

`GET /mcp-clients` lists the clients with their command and **`applies`**: everything that applies to the sessions
of each (its cap, the levels it may give, whether `full` is allowed here, its access and sandbox, Remote Control,
the running limit and how many run now, push and merge, its places and repositories by name, and notes);
`GET /mcp-clients/<id>` gives one; `my_profile` tells the client the same `applies`. `POST /mcp-clients/<id>/set`
changes the name, level, cap, places, repositories (`repos`, ids) and profile (`level`, `remote`, `provision`,
`access`, `sandbox`); `POST /mcp-clients/<id>/revoke`
deletes the token file and the next call gets 401. A revoked client is no longer in that list: `GET
/mcp-clients?revoked=1` lists the revoked ones, and `DELETE /mcp-clients/<id>` removes one of them from the store
(one that is not revoked is refused: revoke it first).

**Every stop is recorded** since 0.4.0, whoever asks (the owner, an agent, a client): who, when, why, what the
session was doing and its last screen. The session shows `stopped` until it starts again; `GET
/sessions/<id>/final` gives the last screen to the owner. The owner's `POST /sessions/<id>/stop` takes `reason` and
`descendants`: `leave` (the sessions under it keep running, as before), `refuse` or `cascade`.

## Each session its own access to the memory

An archivist is a memory with an MCP server and routes to make and revoke accesses (`POST /mcp/clients`, `DELETE
/mcp/clients/<id>`). Name one, and the file that holds its owner token:

```bash
MANAGER_MEMORY_URL=http://127.0.0.1:8770 MANAGER_MEMORY_TOKEN_FILE=/path/to/archivist_token manager serve
```

- **At each launch** of a Claude Code or Codex session (started by you, by an agent, by a client; restarted, resumed,
  forked) the engine makes sure it has an access of its own: it asks the archivist for one, named after the session
  and where it comes from (`manager · Lead › Helper #be560e`), at the level `MANAGER_MEMORY_LEVEL` (`propose_items`
  by default: read, search, propose new items that wait for you).
- **The session reaches the memory through a relay** (`manager/memory_relay.py`, stdio) that its MCP configuration
  names, with the archivist's address and the session's token file (`<home>/memory/<id>.token`, 0600). The
  configuration, the command line and the environment hold no token.
- **A child has its own:** what it proposes carries its own access; removing its parent takes back the parent's only.
- **Archive and remove take it back** (`DELETE /mcp/clients/<id>`) and delete the file; a session brought back from the
  archive gets a new one. A stop keeps it.
- **A start never waits on the memory** more than a few seconds: with the archivist down, slow or refusing, the session
  starts without it, and its record says why (`"memory": {"given": false, "note": "not given: …"}`).
- **You may start one without it:** `"memory": false` in `POST /sessions`; its children and forks follow.
- **Never given to a session:** the archivist's owner token. Claude Code sessions are denied reading its file and the
  folder of the sessions' tokens.

`GET /tree` says whether the memory is on (address, level, name; never the token) and the limits the engine applies to
the sessions agents open (`limits`).

## Repositories and GitHub

Since 0.6.0. **A repository is connected by its SSH address**, and the engine makes a key for it alone:

```sh
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8730/repos -d '{"url": "git@github.com:you/shop.git"}'
```

- The private key stays in `<home>/keys/<id>/` (0600, folder 0700); the answer holds the **public key**, where to add
  it (`key_page`) and what it opens: on GitHub a deploy key opens that one repository; any other SSH host gets the
  same ed25519 key, and what it opens is that host's business.
- `POST /repos/<id>/check` runs `git ls-remote` with that key only (`IdentitiesOnly`, the engine's own
  `known_hosts`): `waiting`, `failed` with what to do, or `connected`. `rotate` makes a new key, `DELETE` disconnects
  (the key is deleted, the folder kept, and the answer reminds you to delete the deploy key).
- `POST /repos/<id>/clone` (`{"path": …}`, or `<home>/repos/<name>`) clones with its key and never writes over a folder
  that is not empty; `GET /repos/<id>/branches` gives the base branch and, for each other, how far it is from it and
  where it is checked out, read from the disk.
- **A session in the repository's folder** (its clone, a folder inside it or a worktree of it) gets that key, and no
  other, as `GIT_SSH_COMMAND`: `POST /sessions` with `"repo": "<id>"` starts it in the clone. A session elsewhere gets
  no key. A client's session, or one started under it, gets a key only for a repository ticked for that client.

**The GitHub CLI is yours** (`MANAGER_GH`, `gh` by default). You sign it in yourself, in a terminal you see, as the
engine's user; `GET /github` gives the command (`gh auth login --hostname github.com --web --git-protocol ssh`) and
says whom it is signed in as, with which scopes, and where it keeps its token. The sign-in reaches your whole account,
as you want; if `gh` offers to make and upload an SSH key of the account, that answer is yours. `account_keys` names
the engine's user's own keys (`~/.ssh/id_*`, never read); `account_key_halves` gives each with `private_half`: whether
that user may open its private half (true, false, or null when there is only a `.pub`), from its permissions, nothing
read (Loop 009, the lab's M25). `account_key_note` says that a key it may open, if it is on the account, lets every
session reach every repository with it, and that one it cannot open is of no use to the sessions. The engine runs `gh` without a shell,
without `GH_TOKEN` or `GITHUB_TOKEN`, never types the sign-in and never reads the token. With it:
`POST /repos/<id>/deploy-key` (`{"write": false}`) adds the public key as the repository's deploy key and reads it back
from GitHub's API.

*On a machine without a keyring* (a server, a container), `gh` keeps its token in a plain file of your home folder
(`~/.config/gh/hosts.yml`, or `$GH_CONFIG_DIR`). The engine says so (`"storage": "file"` and a note), denies Claude Code
sessions that folder, and never reads it; it cannot keep a program run as the same user from reading it. Only sessions
run as another user would (not done).

**A client may create a repository** when you allow it: its profile says `"provision": true`, its level is `drive`,
and your policy names at least one root folder:

```sh
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8730/provision/policy \
  -d '{"roots": ["/home/you/code"], "public": false, "write": false}'
```

`plan_repo` says what would be done and changes nothing: every check (its permission, the root, the name, private or
public, a deploy key that may write, gh signed in, the account, GitHub, the folder, the connection, GitHub's host key),
each failed one with what to do. `create_repo` runs the steps **create, folder, connect, host_key, deploy_key, clone,
check, give**, records each, and stops at the first that fails with why; the same call again goes on from there.
The repository is private unless your policy allows public; its deploy key reads only unless your policy allows
writing; a repository that exists on GitHub, a folder that is not empty and a connection that exists are refused
before anything is made; a visibility is never changed. GitHub's SSH host keys come from its API (through `gh`, over
HTTPS) into the engine's `known_hosts` before the first SSH contact, and a known key that differs stops it. At the
end the repository is ticked for the client, and `start_session` with `"repo"` works there. `repo_status` gives the
steps, or a repository's branches; `GET /provisions` lists them all for you.

**A client may connect one of your repositories that exists** (Loop 009) when your policy's line `connect` says so:
`off` by default; `listed`, only the repositories you name in `connect_repos` (`owner/name`); `any`, any repository
your `gh` sign-in reaches. The same profile right as above (`provision: true`, level `drive`) and a root are needed.

```sh
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8730/provision/policy \
  -d '{"connect": "listed", "connect_repos": ["you/shop"]}'
```

`plan_connect_repo` (`repo`: `owner/name`, its SSH or its web address; `root`; `name`, its folder, the repository's
name by default; `write`) changes nothing and says every check, each failed one naming the setting or what to do:
your policy's `connect` and its list (when these or the client's right refuse, the plan stops there: GitHub is not
asked and nothing is said of the repository, so a client cannot learn what your sign-in sees — the lab's M26), the
root, the folder, `write`, `gh` signed in and its account, the repository on
GitHub and whether your sign-in is an **admin** of it (adding a deploy key needs it), a connection that exists, the
host key. `connect_repo` runs the same steps as a creation without `create` — **folder, connect, host_key, deploy_key,
clone, check, give** — and the same call goes on from a step that failed. Nothing on GitHub changes but the deploy key
added (read only unless your policy allows writing). A repository you connected yourself is refused: ticking it for a
client stays yours. `GET /provisions` says for each its `kind` (`create` or `connect`) and its `client`.

**Your own route to create a repository** (Loop 010, for the lab's console): `POST /provisions/plan` and
`POST /provisions` with your token take what `plan_repo` and `create_repo` take, under your policy alone (roots,
public, write, accounts), with the same checks, steps and record, taken up again from a step that failed. Its
`client` is `owner`; its last step ticks it for no client: giving it to one stays a separate act
(`POST /mcp-clients/<id>/set` with `repos`).

```sh
curl -s -H "Authorization: Bearer $TOKEN" -X POST http://127.0.0.1:8730/provisions -d '{"name": "notes"}'
```

**The coding tool's trust for the folders the engine made** (Loop 010, the lab's M32). Claude Code asks whether to
trust each new git repository, a clone or a worktree inside a trusted folder too, and a session waits on that question.
Before Claude Code starts in a clone a provisioning made in one of your roots, or in a worktree the engine has just
made beside it, the engine writes the tool's documented key (`hasTrustDialogAccepted`) in that folder's entry of the
tool's state file (`$CLAUDE_CONFIG_DIR/.claude.json`, else `~/.claude.json`) and nothing else; a missing or unreadable
file is left alone, and no other folder or tool is touched. `MANAGER_TOOL_TRUST=off` turns it off. The start's
`notes` say what was done.

## Secrets given to a session

Since 0.8.0. A session holds the **names** of the secrets it needs; the engine keeps **no value and no vault**. The
values come from a **provider** you name, `MANAGER_SECRETS_COMMAND`: an absolute path to a program the engine runs
without a shell, with an environment of four variables, giving it on its standard input

```json
{"names": ["API_KEY"], "session": {"id": "1a2b3c4d", "name": "Fix the cart"}}
```

and reading on its standard output either `{"values": {"API_KEY": "…"}}` or `{"error": "the vault is closed"}`. The
program decides how it reaches its vault: the engine holds no credential for it.

- **When:** at each start, restart and resume, before anything is made. A provider that answers an error, misses a
  name, fails or takes more than 10 seconds refuses the start (409), with its sentence; nothing is made, and a
  session that runs is left as it was.
- **How the values reach the program:** they stay in the engine's memory with a single-use ticket of 90 seconds. The
  session's command is put behind a launcher (`manager/secret_launch.py <port> <ticket> -- <program>`), which trades
  the ticket on 127.0.0.1 (`POST /secret-ticket`, no token: the ticket is the right), sets the values in its own
  environment with `MANAGER_SECRETS` (the names) and becomes the program. No file, no database, no log, not tmux's
  environment, not a command line holds a value. Without them the program does not start, and its screen says why.
- **Setting them:** `POST /sessions` with `"secrets": ["API_KEY"]`, or `POST /sessions/<id>/secrets` with
  `{"names": [...]}`, which applies from its next start. A name is like `API_KEY` (capitals, digits, `_`); `PATH`,
  `HOME`, `LD_PRELOAD`, `GIT_SSH_COMMAND` and the like, and every `MANAGER_…` name, are refused; 32 at most.
- **The journal:** `GET /secrets` says whether a provider is set and the last 50 lines: when, which session, which
  names, given, refused (with the provider's sentence) or expired. Never a value.
- **Who gets them:** the owner's sessions, as he sets them. A client from outside only names its profile holds
  (`"profile": {"secrets": ["API_KEY"]}`), and only those its `start_session` asks for: none by default. A session
  started by an agent, and a fork, get none. What a client reads is masked with every value given since the engine
  started (their digests, in memory).

## Servers you name for your sessions

`MANAGER_SERVERS_FILE` names one JSON file; its MCP servers are given to every session of a coding tool at its launch,
beside the engine's own and the memory:

```json
{"mcpServers": {"docs":   {"url": "https://example.org/mcp"},
                "issues": {"url": "https://example.org/issues", "bearer_env": "ISSUES_TOKEN"},
                "files":  {"command": "/usr/bin/files-mcp", "args": ["--read"], "env_vars": ["FILES_ROOT"]}}}
```

It holds names, never a value: `env` and `headers` are refused, as is a word that looks like a key. The tool reads the
variable you name from the session's environment (see [Secrets](#secrets-given-to-a-session)). The file is read again when
it changes. One wrong entry and no session gets any of them: `not_applied`, in the session's record, says why.

## What a tool is not held to

The coding tools do not take the same rules. `not_applied`, in a session's record and in the answer to a client's
start, says in sentences what does not apply to that session. For Codex: the engine's refusal rules and git rights are not
enforced; `edits` and `auto` are the same; `.git` is read only inside its sandbox, so a commit asks (`ask`) or fails (`edits`,
`auto`); its network is off unless `MANAGER_CODEX_NETWORK` names the level. `contained` gives Codex a permission profile of
that launch, at every level, `full` too: tried with the real 0.169.0's own sandbox, not yet in a real session.
For Gemini CLI: it has no sandbox here. The refusal rules, the git rights, `contained` and `readonly` hold its file tools, by a
policy file of that launch; a shell command it was allowed can read and write what the user it runs as can. `auto` is the same as
`edits`: it asks before a shell command, and only `full` never asks.
For OpenCode: the same as Gemini CLI, by policies of that launch. It also sees the folders named in a command.

## OpenCode

Each session has a configuration folder and a server of its own (`sessions/<id>/opencode`); its conversations and its sign-in stay
where yours are. Your own `opencode.json` is read below the engine's settings, for your providers and models, and your
`AGENTS.md` too. If your folder is not `~/.config/opencode`, start the engine with `OPENCODE_CONFIG_DIR`.

- **A repository's own OpenCode settings and plugins** are loaded only in a folder the engine made (`MANAGER_TOOL_TRUST`): the tool
  never asks whether to trust a folder, and a plugin is a program. Even there they lift no refusal and do not change the level.
- **No model by accident:** without a sign-in OpenCode starts on its vendor's free hosted model. The engine refuses it. Sign in to a
  provider (`/connect`), or give a key by its name; for OpenCode's own service, only by its name (`OPENCODE_API_KEY`).

- **Its server** listens on a local port, behind a password OpenCode makes at each start. A program of the same user can read that
  password, and so answer the session's questions in your place.

A conversation can be resumed; a copy of one cannot be continued. Built from the source of 2.6.7; the real program loads the
engine's settings, and a turn was tested with a stand-in only: [docs/run-loop-013.md](docs/run-loop-013.md).

## Gemini CLI

Each session has a home of its own in the engine's data folder (`sessions/<id>/gemini`), with the engine's hooks, the MCP servers
and its conversations. Your `~/.gemini/GEMINI.md` is linked there; your other Gemini settings and extensions are not used. The
folders you say you trust are kept for all sessions.

Give it its key by name: `GEMINI_API_KEY` among the session's [secrets](#secrets-given-to-a-session), or Vertex AI's variables.
Without one it opens on its sign-in question. A conversation can be resumed; a copy of one cannot be continued (`fork` says so).
In a folder the engine made and trusts, the repository's own `.gemini/settings.json` and its hooks apply too; only the policy file
stays above them.

This was built from the code of 0.74.1; the real program loads the engine's files, and a turn was tested with a stand-in only: [docs/run-loop-012.md](docs/run-loop-012.md).

`GET /tools` says for each tool whether a sign-in is there (`sign_in`), from the presence of its file or the name of its
variable. Nothing is opened, and « seen » does not say that the sign-in still works. A key given to sessions by
its name ([Secrets](#secrets-given-to-a-session)) is not in the engine's environment, so it does not show there.

## First steps on a fresh machine

You need Linux or WSL (Ubuntu here), Python 3.10 or newer with its `venv` module, tmux and git.

- **Under WSL, work in the Linux home** (`~`, for example `~/code`), not on the Windows disk (`/mnt/c`): there,
  git cannot change a file's mode unless the disk is mounted with the `metadata` option, and the clone fails.
- **The system's packages**, once:

  ```sh
  sudo apt update
  sudo apt install python3-venv tmux git
  ```

- **The agents are optional.** A shell session needs nothing more. For Claude Code, install it and **log in once in a
  plain terminal** (run `claude`, follow its login, quit) before you start it from the panel: its first run asks
  questions and opens a login that are easier to answer in a terminal of your own.

  ```sh
  curl -fsSL https://claude.ai/install.sh | bash      # puts claude in ~/.local/bin
  claude                                               # once, by hand: log in, then quit
  ```

  For Codex, install it as its own instructions say, and run `codex` once by hand the same way. For Gemini CLI: `npm install -g @google/gemini-cli` (Node 20 or newer). For OpenCode: `npm install -g opencode-ai`. manAIger never
  installs a tool and never logs in for you; when a tool is missing, the panel says so and the engine refuses to start
  it, with the line above.

## Quick start

```sh
cd ~ && git clone https://github.com/sonixz/manager.git && cd manager
python3 -m venv .venv && .venv/bin/pip install ".[panel]"
.venv/bin/manager panel
```

That is all: the tree on the left, the selected session on the right. Enter puts you in the session (type as in
any terminal); Ctrl+Space takes you back to the tree. When no engine answers, `manager panel` starts one in the
background (127.0.0.1:8730, its output in
`~/.local/share/manaiger/runtime/engine.log`) and says so. Quitting the panel (`q`) leaves the engine and every
session running; `manager status` says whether it runs, and `manager stop` stops it (the sessions still keep running
in tmux, and the next start finds them). `python3 -m manager` alone still runs the engine in the foreground, in a
terminal of its own, if you prefer to watch it.

### Without the panel

The engine needs no library: `python3 -m manager` from the checkout, then its API with `curl`:

```sh
python3 -m manager token      # the engine's token, made at its first start
curl -s -H "Authorization: Bearer $(python3 -m manager token)" http://127.0.0.1:8730/sessions
```

## The panel

The panel needs one library, Textual, installed with the extra « panel »; the engine does not need it.

```sh
python3 -m venv .venv && .venv/bin/pip install ".[panel]"
.venv/bin/manager panel       # starts an engine in the background when none answers on MANAGER_PORT
```

![The two panes: a shell running vim on the right, typed there](devlog/img/loop-003-vim.png)

### Two panes, one key

The panel is two panes in tmux, on the engine's own tmux server:
- **On the left, the tree:** about 30 columns, with groups, children under their parent, and a mark for each state.
- **On the right, the session:** the session the tree's cursor is on, shown at once. It is its real terminal: colours,
  full-screen programs (an agent's menus, vim), the wheel through its history, as when you attach by hand.

| Where | Key | What it does |
|---|---|---|
| anywhere | **Ctrl+Space** | the other pane: from the tree to the session and back (a click on a pane does the same); always shown at the bottom |
| tree | ↑ ↓ (or a click) | choose a session: the right pane shows it at once |
| tree | Enter | into the session: from then on, **everything you type reaches it**: letters, Enter, Escape, arrows, Ctrl keys, a paste |
| tree | ← → (Enter on a group) | fold or unfold a group |
| tree | `n` | start a session: name, tool (those not installed are marked), folder (a relative one is taken from where the panel is), level, access, group, parent; Enter in the name starts it, and it gets the keys |
| tree | `l` | the links on the session's screen, the newest first, a long one whole: Enter copies it, `o` opens it in your browser |
| tree | `e`, `g` | rename; move to a group (or to a new one, by its name) |
| tree | `u`, `f`, `w` | resume (its latest conversation, or one you choose); fork (a new session from a copy of its conversation); wrap up (it writes its summary, then is archived) |
| tree | `s`, `r`, `x`, `d` | stop, restart, archive (kept), remove and forget; each asks once (restart only when its program runs) |
| tree | `z` | hide the tree: the session takes the whole width (a narrow terminal); Ctrl+Space brings the tree back |
| tree | `?`, Ctrl+T, `q` | every key; light or dark; quit the panel (the engine and the sessions keep running) |
| session | Ctrl+B | tmux's own prefix, as when you attach by hand: Ctrl+B Ctrl+B sends Ctrl+B to the program (Claude Code uses it to send a command to the background) |

**Where the keys go.** The rule is that someone who starts typing is never surprised:
- **A session you make** with `n`, fork with `f`, resume with `u` or restart with `r` gets the keys at once. The
  status line says « Keys go to « name » now », so the first words you type reach it.
- **When the panel opens,** the keys go to a session if there is an obvious one: the one shown when the panel was
  last closed (kept in `panel.json`), else the only session there is, in both cases only if its program runs.
  Otherwise the tree keeps them.
- **In the tree,** a key that is not one of its commands is not lost silently: a notice says it landed in the tree,
  and that Enter types in the session. Every letter that changes a session either asks first (`s`, `x`, `d`, `w`,
  `u`, and `r` when the program runs) or opens a dialog that Escape cancels (`e`, `g`, `f`, `n`).

Why a session rather than the tree when in doubt: in a session, a stray key shows where it was typed and can be
wiped out before Enter; in the tree, a letter is a command.

**The tree.** Each row shows the state's mark (● working, ◆ waits for you, ✓ done, ○ ready, ✕ ended), the tool
(✻ Claude Code, ◎ Codex, ✦ Gemini CLI, ▣ OpenCode, ❯ shell), the name, and `?` for a session that asks before every change or `!` for one that
never asks. A group's row counts its sessions and those waiting (⚑). The line at the bottom names the session shown,
its state and how many sessions wait for you.

**Links.** `l` lists the links of the session's screen and its recent history:
- **Long links:** a link the terminal wrapped is joined again, and so is one an agent cut at the right edge itself.
- **What Enter does:** it copies the link three ways:
  - into tmux's buffer and your terminal's clipboard (OSC 52, which most terminals accept: Windows Terminal, iTerm2,
    kitty, WezTerm, recent xterm);
  - into the Windows clipboard, with `clip.exe`, under WSL;
  - into `runtime/link.txt` in the data folder (0600), which always works.
- **What `o` does:** it opens the link with `wslview` or `xdg-open`, when one is installed. Only `http` and `https`
  links are opened.

**Copy and paste.** Paste as in any terminal (Ctrl+Shift+V, or the right click): it reaches the session in focus. To
copy, drag with the mouse in the session pane: tmux copies the selection through OSC 52, as when you attach by hand
(the drag and the wheel are passed to it; this loop did not try them in a real terminal). Shift+drag selects in your
terminal itself, across both panes.

**When a session ends or is stopped,** its pane says so and waits. An ended program's last screen stays, with its exit
status in the tree (« ✕ ended 127 »: its program was not found). Stopping or removing a session clears its pane. The
new-session dialog marks a tool whose program the engine cannot find (« not installed ») and says how to get it; the
engine refuses to start it, with the same sentence, so no session is ever made dead.

**How it is built.** `manager panel` makes a tmux session of its own on the engine's server, `panel-<pid>`:
- **Its panes:** the tree (Textual), and a pane attached to the selected session, a tmux client inside it.
- **Its keys:** a key table of its own. It keeps Ctrl+Space and the mouse and passes every other key to the pane in
  focus.
- **What the engine sees:** it never lists that session. Quitting the panel, or closing the terminal, ends that
  session and nothing else.
- **The engine's socket:** every tmux command of the panel names it (a test writes them all down).

The study behind this layout, with what Agent Manager GD and its open-source neighbours do, is in
[docs/panel-and-agent-manager-gd.md](docs/panel-and-agent-manager-gd.md). `manager panel --one-screen` still opens
the one screen of 0.2, a list and a view of a session's last lines.

The panel talks to the engine over its local API only, with the engine's token, which it never shows, and to tmux
only on the engine's socket. Without the library it says how to install it (exit 6). When it cannot reach or start
an engine, it says why (exit 7).

A first session, and a look at it:

```sh
T="$(python3 -m manager token)"
curl -s -H "Authorization: Bearer $T" -X POST http://127.0.0.1:8730/sessions \
     -d '{"name": "First", "tool": "shell", "cwd": "~"}'
tmux -L manaiger ls                       # the engine's own tmux server, never your own tmux
tmux -L manaiger attach -t am_<id>        # the session's terminal, from a terminal not already in tmux; Ctrl+B, D leaves
```

## What it does

- **Sessions in a private tmux server** (`tmux -L <socket>`, its own `tmux.conf`): shells, Claude Code and Codex,
  each launched with options of that launch only (hooks, deny rules, a permission level, file access). Your own
  configuration of those tools is never changed.
- **Their records** in SQLite (`<home>/data/sessions.sqlite3`): groups, parents and children, conversations (resume,
  fork), summaries (wrap-up), review comments. A database made by Agent Manager GD opens as it is.
- **Their state** from a hook the agents call (`hook.py`) and from the screen: working, approval, waiting, done, idle.
- **A local HTTP API** with a bearer token: sessions, tree and groups, send and keys, levels and permissions, resume,
  fork, revive, diff review, wrap-up, archive, worktrees, history, token usage, memory and processor figures.
- **An MCP server for agents** (`manager`, stdio, eight tools): list sessions, session status, read a screen, start a
  session (it becomes your child, with a first message), send to a session, wait for a session, stop or interrupt a
  session you started (recorded), restart an ended session.
- **Clients from outside** (since 0.4.0): the same program started with `--client <id>`, a token of their own, two
  levels; see [A client from outside](#a-client-from-outside).
- **The memory** (since 0.5.0): each Claude Code or Codex session's own access to an archivist, made at its launch and
  taken back at its archive or removal; see [above](#each-session-its-own-access-to-the-memory).
- **Repositories** (since 0.6.0): a key of their own, checked, cloned, their branches, given to the sessions in their
  folder; deploy keys and new repositories through your own `gh`; see [above](#repositories-and-github).
- **A token per session:** a session's program gets a token of its own, never the engine's. With it, an agent may
  look at every session, start children, write to its own children and bring back an ended session; the engine
  refuses the rest, whatever the client says.
- **A panel in the terminal** (`manager panel`, the optional extra): two panes in tmux, the tree of sessions and the
  selected session's real terminal. The tree is a client of the local API, like `curl`, and changes nothing the API
  does not.

Not here: a terminal emulator inside the panel, cloud machines, experts, an MCP catalog,
secrets, an orchestrator, voice, a session lent to a client. They stay in Agent Manager GD; some may come back, each in a loop of its own.

## Commands

| Command | What it does |
|---|---|
| `python3 -m manager` or `manager serve` | start the engine (foreground; Ctrl+C stops it) |
| `manager panel` | the panel in the terminal, two panes (needs the extra « panel »); starts the engine in the background when none answers; `--one-screen`: the one screen of 0.2 |
| `manager status` | whether this data folder's engine runs on `MANAGER_PORT`: its pid, version and log |
| `manager stop` | stop that engine, by its pid; the sessions keep running in tmux |
| `manager token` | print the engine's token |
| `manager config` | print the settings it would use, without starting |
| `manager doctor` | what it needs (python3, tmux, git, claude, codex), found or not; read only |

A wrong setting, a missing tmux or a busy port stops the start with one line that names the cause (exit codes: 4
setting, 2 tmux, 3 port, 5 no token yet; for the panel, 6 no Textual, 7 no engine; for status, 7 not running; for
status and stop, 8 the port is answered by something that is not this data folder's engine, which stop never
signals).

**What a session runs, and with which PATH.** The engine looks a tool's program up each time it starts a session, on
its own PATH, then in `~/.local/bin` (where Claude Code's installer puts it, and which a fresh login adds to the PATH
only if it already existed). A session gets that same PATH. So a tool installed while the engine runs is found at
the next start, without a restart, if it lands in a folder of that PATH or in `~/.local/bin`; anywhere else, stop the
engine (`manager stop`) and start it again from a shell that finds the tool.

## Configuration

Environment variables only, all optional, checked at start. [`.env.example`](.env.example) lists them all.

| Variable | Default | What |
|---|---|---|
| `MANAGER_HOST` | `127.0.0.1` | address to bind; only 127.0.0.1 (or `localhost`) is accepted |
| `MANAGER_PORT` | `8730` | port of the local API |
| `MANAGER_HOME` | `$XDG_DATA_HOME/manaiger` or `~/.local/share/manaiger` | data folder: token, database, per-session files |
| `MANAGER_TMUX_SOCKET` | `manaiger` | the private tmux server's socket name (`tmux -L <name>`) |
| `MANAGER_HOST_SAMPLE` | `30` | seconds between two readings of memory and processor; `0` or `off` stops them |
| `MANAGER_CLAUDE_DIR`, `MANAGER_CODEX_DIR` | `projects` in `$CLAUDE_CONFIG_DIR` (else `~/.claude`), `sessions` in `$CODEX_HOME` (else `~/.codex`) | where token usage is read |
| `MANAGER_CODEX_NETWORK` | empty (none) | the levels (`ask`, `edits`, `auto`, separated by commas) at which Codex's own sandbox has the network |
| `MANAGER_SERVERS_FILE` | empty (none) | an absolute path: the MCP servers given to every session at its launch, whatever the tool; see [Servers](#servers-you-name-for-your-sessions) |
| `MANAGER_CLIENT_MAX_RUNNING` | `2` | sessions a client from outside may have running at once, its own and those started under them; `0`: no limit |
| `MANAGER_SECRETS_COMMAND` | empty (no secrets) | an absolute path: the program that gives a session's secrets by name; see [Secrets](#secrets-given-to-a-session) |
| `MANAGER_TOOL_TRUST` | `on` | before Claude Code starts in a clone a provisioning made in your roots, or a worktree the engine made beside it, that folder is recorded as trusted in the tool's state file; `off`: never |
| `MANAGER_CLIENT_FULL` | `off` | `on` only on a machine made to be a sandbox: the owner may then give a client the cap `full` (no permission prompts); `off`: a client's cap stops at `auto` |
| `MANAGER_CLIENT_GIT` | `off` | `on`: a client's sessions may `git push`, merge and rebase by default; `off`: not until the owner allows it for a session (`POST /sessions/<id>/permissions`) |
| `MANAGER_MEMORY_URL` | empty (no memory) | the archivist's address (`http://host:port`); set, each Claude Code or Codex session gets an access of its own |
| `MANAGER_MEMORY_TOKEN_FILE` | none (needed with the address) | an absolute path: the file holding the archivist's owner token; read at each call, never given to a session |
| `MANAGER_MEMORY_LEVEL` | `propose_items` | a session's level in the memory: `read`, `propose_items` or `propose_changes` |
| `MANAGER_MEMORY_NAME` | `memory` | the memory's server name, as an agent sees it (its tools are `mcp__<name>__…`) |
| `MANAGER_GH` | `gh` | the GitHub CLI the engine runs for you: a command name or an absolute path; its sign-in is yours |

What you set while it runs (the provisioning policy) is kept in the engine's database, in a `settings` table.

Inside a session it started, the engine sets `MANAGER_SESSION`, `MANAGER_SESSION_TOKEN`, `MANAGER_HOME` and
`MANAGER_PORT`, and in a connected repository's folder `GIT_SSH_COMMAND` and `MANAGER_REPO`. The older names `AGMGD_*` are still read when the `MANAGER_*` one is not set, except inside a session
of Agent Manager GD (where `AGMGD_SESSION` is set), because there they describe that app's own engine.

## Beside Agent Manager GD

If Agent Manager GD runs on the same machine, its engine uses port 8790, the tmux socket `agmgd` and the data folder
`agent-manager-gd`. manAIger refuses those three values, and its defaults are different. Never run `tmux
kill-server`, `kill-session` or `set-option` on the socket `agmgd`: that ends the sessions running there. To try
manAIger beside it, give it values of its own, explicitly, from a shell that is not inside that app's tmux:

```sh
unset TMUX
export MANAGER_PORT=8741 MANAGER_TMUX_SOCKET=manager-try MANAGER_HOME=/tmp/manager-try
python3 -m manager
tmux -L manager-try ls                    # every tmux command names its socket
```

`manager panel` with the same three variables works the same way (it starts its engine on `MANAGER_PORT`).
To stop: Ctrl+C (or `manager stop` for an engine the panel started), then `tmux -L manager-try kill-server` (its own
socket, never `agmgd`).

## Tests and checks

```sh
python3 -m unittest discover -s tests/python -t .     # 228 tests, offline; tmux and git needed for most
python3 tools/check_public.py                         # no machine path, key, or private note in the tracked files
```

Every test makes its own tmux server (its own socket under a temporary `TMUX_TMPDIR`) and its own data folder. The
panel's tests are skipped without Textual; with it (`pip install ".[panel]"`) they drive the panel against a real
engine. Lint and type check, as in CI: `ruff check .` and `mypy` (see [CONTRIBUTING.md](CONTRIBUTING.md)). The
pictures of the panel are made by `tools/panel_screenshots.py`.

## Documents

[VISION.md](VISION.md) · [PRODUCT.md](PRODUCT.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [STATUS.md](STATUS.md) ·
[BACKLOG.md](BACKLOG.md) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) ·
[LOOP.md](LOOP.md) (the way of working, in loops) · [devlog/](devlog/index.html) (one page per loop) ·
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) · runs: [the panel in a real
terminal](docs/panel-run-loop-002.md), [one terminal](docs/run-loop-002a.md), [two panes](docs/run-loop-003.md), [a client from outside](docs/run-loop-004.md), [the memory, per session](docs/run-loop-005.md), [the study of the panel](docs/panel-and-agent-manager-gd.md), [a real Claude Code session](docs/real-agent-loop-002.md)

manAIger has a sibling: [AIrchivist](https://github.com/sonixz/archivist), the knowledge engine of Second Brain GD,
extracted the same way.

## Origin and licence

Extracted from Agent Manager GD (MIT) at its commit `bbd88a0` (2026-11-16): the files were copied, then cut by
whole methods and routes, then renamed, then given per-session tokens. In Loop 004, the clients from outside and the
recorded stop were carried from its commit `a268bea` (2026-12-22), cut the same way. MIT licence, as the source's: see
[LICENSE](LICENSE).
