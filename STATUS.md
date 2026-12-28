# STATUS · manAIger

Where the project stands, verified. Updated at the end of each loop. Last update: Loop 015, 2026-12-28 (Loops 011 to 015 are proposed, on a branch). The owner accepted
Loops 004 to 008 on 2026-12-23, and Loops 009 and 010 on 2026-12-24, in this repository's session, and had the branch
pushed each time (not main, no tag).

## In one line

Version 0.15.0: the engine of Agent Manager GD on its own (sessions in a tmux server of its own, the local API, the
MCP server, per-session tokens checked by the engine), and a panel in the terminal, `manager panel`, as an optional
extra. Since Loop 004 a client from outside drives sessions through the same MCP program, and every stop is recorded;
since Loop 005 each Claude Code or Codex session gets its own access to the memory when the owner names an archivist.
Since this loop:
- **a repository is connected with a key of its own**, checked with that key only, cloned, its branches read; a
  session in its folder gets that key and no other;
- **the owner's GitHub CLI** adds a deploy key and creates a repository; the engine never types its sign-in and never
  reads its token, and says where `gh` keeps it;
- **a client the owner allowed creates a repository through MCP** (`list_repos`, `plan_repo`, `create_repo`,
  `repo_status`, `start_session` with `repo`), under a policy set beforehand, in eight recorded steps that the same
  call takes up again after a failure;
- revoked clients are listed on demand and can be removed (M12); a `settings` table keeps the owner's policy.

Since Loop 007 (0.7.0), a client's sessions have launch parameters: the level `full` where the engine's
`MANAGER_CLIENT_FULL` says the machine is a sandbox and the owner gave that cap, a file access (`contained` by
default) and the sandbox as the floor of every session it starts, and `applies` in the owner's API (M13).

Since Loop 008 (0.8.0), a session can be given secrets by name: the values come from a provider the owner names
(`MANAGER_SECRETS_COMMAND`), are asked before anything is made, and reach the program through a launcher and a
single-use ticket, in no file; a journal without values; a client only names its profile holds.

Since Loop 009 (0.9.0), a client the owner allowed connects one of his repositories that exists (`plan_connect_repo`,
`connect_repo`), the steps of a creation without `create`, behind the policy line `connect` (off by default, listed,
or any); `GET /github` says for each key of the engine's user whether its private half can be opened (M25).

Since Loop 010 (0.10.0), the owner's rule of 2026-12-24 — publishing is a coding session's, never a caller's —
holds: no client tool pushes, merges, tags or opens a pull request; a client reads what its sessions did
(`session_changes`, `session_diff`). A start says how git reaches a repository, whether commits have an identity and
that `contained` may stop a session on a question (M28, M29, M31); a worktree before a first commit is refused (M30);
Claude Code's trust is recorded for the folders the engine made (M32, `MANAGER_TOOL_TRUST`); the owner has his own
route to create a repository (`POST /provisions`).

Since Loop 011 (0.11.0), each coding tool is described in one place, and a session's record says what its tool is not held
to (`not_applied`). Codex gets the engine's MCP server with the variables it needs, the servers the owner names, and
`contained` as a profile of its own.

Since Loop 012 (0.12.0), Gemini CLI is a session like the others: its own home for each session, a policy file for the engine's
rules, states from its hooks, resume, usage.

Since Loop 013 (0.13.0), OpenCode is a session like the others: a configuration folder and a server of its own, refusals a
repository cannot lift, no hosted model by accident.

Real Claude Code sessions have been run twice (Loops 002 and 003). No real tunnel and no real assistant have driven a
client yet. The memory was tried with the real archivist and stand-in agents. Repositories and GitHub were tried with
stand-ins only: no real `gh`, no real key, no GitHub.

## Verified in Loop 015

Version 0.15.0. The run is [docs/run-loop-015.md](docs/run-loop-015.md).

| What | How it was verified |
|---|---|
| An OpenCode session has the person's `AGENTS.md`, wherever their folder is | stand-in |
| The tools' sign-in files are among the refused paths | stand-in; the real OpenCode started with these rules, network cut |
| Antigravity CLI is not compatible yet | the real 1.6.4 up to its first screen: no network, no key, no session bus |

268 tests: all passed without Textual (30 skipped) and with it (7 skipped). Ruff, mypy and the public check: clean.

## Verified in Loop 014

A session's branch is one the engine made, for every tool (version 0.14.0). The run is
[docs/run-loop-014.md](docs/run-loop-014.md); the tests are in `tests/python/test_worktree.py`, with stand-ins.

| What | How it was verified |
|---|---|
| The four tools work in the worktree the engine made, and find no file of the engine in it | stand-ins, real git and tmux |
| Ending the session removes the worktree and keeps a branch not merged | same |
| No launch line uses a tool's own worktree option, at any level | the command of each |
| A model's name can no longer be read as an option (`--yolo` was accepted before) | refused, with no record and no branch left |

267 tests. Without Textual all passed (30 skipped). With Textual one failed (7 skipped): a timing test of the panel, the session made from the tree; run again it passed 11 times in 12, and it already failed 6 times in 12 on 0.10.0. The Codex timing test that failed now and then is corrected: it asked the state twice and judged the second answer; 20 passes in 20. Ruff, mypy and the public check: clean.

## Verified in Loop 013

OpenCode is a tool of the engine (`manager/opencode.py`, version 0.13.0). The run is [docs/run-loop-013.md](docs/run-loop-013.md);
the tests are in `tests/python/test_opencode.py`. **The real 2.6.7 was started by the engine with the network cut, up to its first
screen**: no sign-in, no key, no prompt. A turn was only seen with a stand-in.

| What | How it was verified |
|---|---|
| A repository that allows everything lifts no refusal and does not change the level | the real tool's resolved settings and permissions |
| A repository's plugin does not run, except in a folder the engine made and trusts | the real tool, both cases |
| Without a sign-in nothing goes to the vendor's free hosted model | the real tool's screen, before and after the refusal |
| The engine's plugin is loaded | the real tool |
| An MCP server of the session is really started, and the screen's count is right; `opencode mcp list` is not | a stand-in server that writes a file when started, with the real tool |
| The session's own server: a local port, 401 without its password; a program of the same user can read the password | the real tool |
| Refusal paths, git rights, contained, read only, locked folders, levels | tests, with the tool's own wildcard written again |
| States, a sub-agent's question said as its session's, usage | the plugin run by node with events in the tool's form |
| Resume on the same conversation; a restart in the same terminal takes a new level; a fork refused | stand-in, in tmux |

264 tests on the final files. Without Textual one failed (30 skipped): `test_codex_notify_and_terminal_activity`, which then passed 8 times in 8 alone. With Textual one failed (7 skipped): the panel's narrow terminal test. Both are timing tests that failed before this loop: run again and again, the first fails 3 times in 20 here and 3 in 20 on 0.10.0, the second 5 in 12 here and 5 in 12 on 0.10.0. Ruff, mypy and the public check: clean.

## Verified in Loop 012

Gemini CLI is a tool of the engine (`manager/gemini.py`, version 0.12.0). The run is [docs/run-loop-012.md](docs/run-loop-012.md);
the tests are in `tests/python/test_gemini.py`. **The real 0.74.1 was started by the engine with the network cut, up to its first
question**: no sign-in, no key, no prompt. A turn was only seen with a stand-in.

| What | How it was verified |
|---|---|
| A session starts with its level, its first message and a home of its own; the engine's MCP server answers in its name | a stand-in that hides from its servers the variables the tool hides, in tmux |
| No value in the settings, the policy or the ignore file; folder 0700, files 0600 | the test looks for the session's token in them |
| The refusal paths, git rights, read only and locked folders as a policy; the tool would drop none of the patterns | tests; **the real tool loads the file without a word**, and complains on screen of a rule in the first version's form |
| Its two questions before a turn (trust, sign-in) read as « waits », with the question; the start hook; the engine's MCP server | the real tool |
| States from its hooks, an approval with its question; Enter 0.15 s after the text | stand-in, in tmux |
| Resume on the same conversation; a fork refused before any record is made | stand-in |
| Usage: the last record of each answer, the cache apart | a conversation file written from its source |

Tests: 254, offline (13 new). On Python 3.12.3 without the panel's library: all passed, 30 skipped. With it (Textual 8.2.8):
all passed, 7 skipped. The panel's timing tests fail now and then on a loaded machine: the narrow terminal one failed 5 times
in 12 on 0.10.0. Ruff, mypy and the public check: clean.

## Verified in Loop 011

One description for every coding tool (`manager/tools.py`), and what a Codex session was missing (findings M42, M52, M53 and
M54 of the hosted lab). The run is [docs/run-loop-011.md](docs/run-loop-011.md); the tests are in
`tests/python/test_tools.py`. **Stand-ins only: no real Codex or Claude Code session was started.** What Codex does was read
in its source at the tag of 0.169.0; its real program was run for its version, its help and its sandbox.

| What | How it was verified |
|---|---|
| Codex starts an MCP server with eleven variables of its own list, none of a session's: until now the engine's server had no token there. The launch now names the four it needs, and it answers in the session's name | Codex's source; a stand-in that starts its servers that way, in the tests and the run |
| The servers of `MANAGER_SERVERS_FILE` reach both tools; a file that holds a value gives none, and the record says so without repeating it | tests, the run |
| `contained` for Codex is a permission profile, at every level, `full` too (before: no difference, and at `full` no sandbox) | run in the real 0.169.0's sandbox (`codex sandbox`, no sign-in): the folder and the extra ones are written, the rest is neither read nor written, no network; **not in a real session** |
| `MANAGER_CODEX_NETWORK` per level; extra folders passed; no update question at start | tests, the run |
| Codex's approval is its question box at the end of the screen, with the question as the message; « allow » in an answer is not one | a screen written from Codex's source, in tmux |
| Usage is looked for in `$CODEX_HOME` and `$CLAUDE_CONFIG_DIR` | tests |
| `GET /tools` says whether a sign-in is there; the file is not opened (the test makes it unreadable) | tests, the run |
| Claude Code's launch: the same options and the same files as before when no new setting is used | the earlier tests, unchanged |

Tests: 241, offline (13 new). On Python 3.12.3 without the panel's library: 241 run, all passed, 30
skipped; with it (Textual 8.2.8) 241 run, all passed, 7 skipped. In the run before, one panel test failed (`test_two_panes`, a narrow terminal): a timing one too, 5 failures in 12
on 0.10.0 and 5 in 12 here, several at a time. In an earlier full run `test_engine`'s « Codex notify and
terminal activity » failed: it is the known timing one (repeated 20 times, it failed 3 times on 0.10.0 and once on this
loop). Ruff, mypy and the public check: clean.

## Verified in Loop 010

The hosted lab's next-loop directive of 2026-12-24 (after the owner's rule on who pushes): M24's reading part, M32, the
owner's route to create, M28 to M31. The run is [docs/run-loop-010.md](docs/run-loop-010.md); the tests are in
`tests/python/test_repos.py`, with stand-ins for the agent, `gh`, `ssh` and the key program, and a state file of the
tool in the test's own folder.

| What | How it was verified |
|---|---|
| A client reads, for a session it started, its summary or last message, its branch, its commits and files since its start, then the diff of one file or all, cut at `max_lines`; a token written in a file is masked; nothing in the folder changes | `test_repos.py`, the run |
| Another client's session, the owner's, an unknown one: refused (403, 404); `max_lines` out of range and a file with no change: 400 | `test_repos.py`, the run (another client) |
| A session started before a first commit reads everything after as new; its start commit is recorded empty, no longer « HEAD » (a bug of `review.head`, found here) | `test_repos.py` |
| No client tool's name pushes, merges, tags, pulls or releases; the client routes for those answer 403 or 404; the instructions say who publishes | `test_repos.py`, the run (16 tools listed) |
| Claude Code in a clone a provisioning made, and in a worktree the engine made beside it: the folder's entry gets `hasTrustDialogAccepted` before the program starts; the rest of the file and its mode kept | `test_repos.py`, the run |
| Codex, a clone the owner made by hand, a missing state file, `MANAGER_TOOL_TRUST` off: the file is left as it was, or not made | `test_repos.py` |
| A worktree on a repository without a commit: refused before anything is made, saying what to do | `test_repos.py`, the run |
| The owner plans and creates through `POST /provisions/plan` and `POST /provisions`: eight steps, taken up again after a failed one, `client` « owner », ticked for no client; a client's token gets 401 there | `test_repos.py`, the run |
| `my_profile`, `start_session` and `repo_status` say how git reaches the repository, the push right, a missing identity, and that `contained` may ask | `test_repos.py`, the run |

Tests: 228, offline (6 new; 2 changed: the client's tool list, 16 at level drive, and the root note, now one among
others). Full runs on Python 3.12.3, after the last change to the code: without the panel's library 228 run, all
passed, 30 skipped; with it (Textual 8.2.8) 228 run, all passed, 7 skipped. Ruff, mypy and the public check: clean.

## Verified in Loop 009

The hosted lab's M23 and M25, relayed on 2026-12-24. The run is [docs/run-loop-009.md](docs/run-loop-009.md); the
tests are in `tests/python/test_repos.py`, with stand-ins for `gh`, `ssh` and the key program.

| What | How it was verified |
|---|---|
| With `connect` off (the default) the plan names `connect: off` and the call makes nothing: no key, no folder, no record | `test_repos.py`, the run |
| With it on, an existing repository is connected in seven recorded steps, cloned on its branch in the owner's root, its key added read only, ticked for the client, which starts a session there; no repository is made on GitHub | `test_repos.py`, the run |
| A step that failed is said with what to do (`call connect_repo again`) and the same call finishes it; one key on GitHub | `test_repos.py`, the run |
| Refused before anything is made, each naming the setting or what to do: not in `connect_repos`, does not exist, the sign-in not an admin, connected by the owner, a folder not empty, a key that may push against the policy, a bad name, no right in the profile, level read | `test_repos.py`, the run (three of them) |
| The policy line is checked (off, listed, any; `owner/name`, an address read as one) | `test_repos.py` |
| A name off the list is refused the same way whether it exists or not, and GitHub is not asked (the hosted lab's M26 on 36fa445) | `test_repos.py` |
| The stand-ins `gh`, `ssh`, `ssh-keygen` are executable in git (the lab's bench found them at mode 644) | `git ls-files -s` |
| A store made before this loop gains the column `kind`; its records are creations | `test_repos.py` |
| `account_key_halves`: true, false when the private half is set aside (mode 000), null with only a `.pub`; the note follows; no content in the answer | `test_repos.py`, the run |

Tests: 222, offline (6 new; 2 changed: the client's tool list, 14 at level drive). Full runs on Python 3.12.3, after
the last change to the code: without the panel's library 222 run, all passed, 30 skipped; with it (Textual 8.2.8)
222 run, all passed, 7 skipped. Ruff, mypy and the public check: clean.

## Verified in Loop 008

The hosted lab's step D, relayed on 2026-12-23. The run is [docs/run-loop-008.md](docs/run-loop-008.md); the tests
are `tests/python/test_secrets.py`, with a stand-in provider (a vault open or closed) and a stand-in tool that prints
what it was given.

| What | How it was verified |
|---|---|
| A session started with `secrets` gets the values in its program's environment, and `MANAGER_SECRETS` names them | `test_secrets.py`, the run |
| The value is in no file of the engine's folder, not in tmux's environment (global or the session's), on no process's command line, in no answer, not in the engine's log | `test_secrets.py`, the run |
| A closed vault refuses the start (409) with its sentence, and nothing is made; a missing name is refused by name; no provider is refused naming `MANAGER_SECRETS_COMMAND`; each is a journal line | `test_secrets.py`, the run |
| A session without secrets has no launcher, and the provider is not called | `test_secrets.py` |
| A shell given a secret keeps running, started as a login shell behind the launcher, and reads `${NAME:+yes}` as yes (the hosted lab's finding on 1902494: it ended at its start, the launcher given no program) | `test_secrets.py`, with a real shell |
| Names set later apply from the next start; a restart with the vault closed is refused and the running session is left as it was | `test_secrets.py`, the run |
| A ticket works once, and not after its life; the journal says given and expired, never a value | `test_secrets.py` |
| The launcher with a used or unknown ticket does not start the program, and says why | `test_secrets.py` |
| Names are checked: reserved ones, `MANAGER_…`, lower case, more than 32 | `test_secrets.py` |
| A client gets only names its profile holds, only those it asks for (none by default); a name not in its profile is refused; what it reads of the session's screen masks the value | `test_secrets.py` |
| A session's own token cannot give its child a secret | `test_secrets.py` |
| `MANAGER_SECRETS_COMMAND` is an absolute path or nothing | `test_secrets.py`, `test_config.py` (in `.env.example`) |

Tests: 217, offline (12 new). After the owner's first sign-in to GitHub on the lab (an SSH key of his account was made
and uploaded into the agents' home, on his answer; finding M22): the sign-in line is unchanged, his to keep, and
`GET /github` names such keys; one test; the run without the panel's library: 217, all passed, 30 skipped. Before it: After the hosted lab's finding on shells, the run without the panel's library: 216, all
passed, 30 skipped. Before that: Full runs on Python 3.12.3, after the last change to the code:
- without the panel's library: 215 run, all passed, 30 skipped;
- with it (Textual 8.2.8): 215 run, 1 failed, 7 skipped. The failure, `test_tree`'s « a session made here gets the
  keys », saw the session shown but not yet given the keys; this loop changed nothing the panel uses, the run shared
  the machine with this loop's real run, and alone it passed three times out of three.

Lint (`ruff check`), format of the new files, `mypy` (34 files, the two new modules typed): clean. `tools/check_public.py` on a copy of the files: the same two findings as Loop 006, in
`loops/006-mission.md` as saved; nothing in Loop 008's files.

## Verified in Loop 007

Step B of the hosted lab's harness map, relayed on 2026-12-23 (evening). The run is
[docs/run-loop-007.md](docs/run-loop-007.md); the tests are `tests/python/test_launch.py`.

| What | How it was verified |
|---|---|
| With `MANAGER_CLIENT_FULL` off, the cap `full` is refused on make and on set, and so is a profile level `full`; a start asking `full` gets the cap and a note | `test_launch.py` |
| With it on, a client at cap `full` starts a session at `full` (`--dangerously-skip-permissions`), and its settings still hold the deny rules and the `contained` keys; a client at cap `auto` asking `full` gets `auto` and a note | `test_launch.py`, the run |
| As root, a Claude Code session asking `full` gets `auto` and says why; Codex gets `full` | `test_launch.py` (root simulated) |
| A stored `full` with the setting turned off reads `auto` with a note, gives `auto`, is kept through an edit, and is `full` again when the setting is on | `test_launch.py` |
| The profile's access is `contained` by default; `open` asked gives `contained` and a note; `readonly` adds a refusal of edits in the folder; a child is never less restricted; the owner opens it; a wrong value is refused | `test_launch.py`, the run |
| A profile with the sandbox refuses a start where it cannot run, before anything is made; where it runs, every session has it (`failIfUnavailable`, no command outside it) even when the call says `false`; Codex is refused; a call may ask for it | `test_launch.py` (the sandbox's presence simulated) |
| `GET /mcp-clients`, `GET /mcp-clients/<id>` and `my_profile` say the same `applies`, with names and no path | `test_launch.py`, the run |
| `MANAGER_CLIENT_FULL` is off by default, read, and a wrong value names it | `test_launch.py` |

Tests: 205, offline (9 new). Full runs on Python 3.12.3, after the last change to the code:
- without the panel's library: 205 run, all passed, 30 skipped;
- with it (Textual 8.2.8): 205 run, all passed, 7 skipped.

Lint (`ruff check`), format of the new test file, `mypy` (32 files): clean. `tools/check_public.py` on a copy of the files: the same two findings as Loop 006, in
`loops/006-mission.md` as saved; nothing in Loop 007's files.

## Verified in Loop 006

The directive's third row, relayed by the hosted lab's session on 2026-12-23. The run is
[docs/run-loop-006.md](docs/run-loop-006.md); the tests are `tests/python/test_repos.py`, with the stand-ins of
`tests/python/standins/` (`ssh-keygen`, `gh`, and `ssh` as the host serving local bare repositories to deploy keys
only).

| What | How it was verified |
|---|---|
| Connecting a repository makes a key in `keys/<id>/` (0600, folder 0700) and answers its public key only; the check says « add it as a deploy key » until the host knows it, then `connected`, and the host saw only that key | `test_repos.py`, the run |
| The owner's `gh` adds the public key as a read-only deploy key and reads it back from GitHub's API | `test_repos.py`, the run |
| Clone into a folder (never one that is not empty), the folder's branch and origin, the branches with how far each is from the base; disconnect deletes the key, keeps the folder, reminds of the deploy key | `test_repos.py`, the run |
| A session started with `repo` (or in a worktree of the clone) has `GIT_SSH_COMMAND` naming that key, and `git fetch` in it reaches the host with it; a session elsewhere has none; a folder outside the repository with `repo` named is refused | `test_repos.py`, the run (`FETCH-42`, `GIT_SSH_COMMAND=[]`) |
| A client's session gets a key only for a repository ticked for it: one not ticked is refused by name, and a place that is another repository's clone starts without its key | `test_repos.py` |
| Provisioning is off until the owner names a root and the client's profile says `provision`: the plan says what the owner does; a read client may not plan | `test_repos.py` |
| `create_repo` makes a private repository, its folder in the root, its key, GitHub's host keys in the engine's `known_hosts`, a read-only deploy key, the clone (empty: « its first push makes main »), the check, and ticks it for the client; `start_session` with `repo` works there; the same call again makes nothing more | `test_repos.py`, the run |
| A deploy key refused once by GitHub leaves the provisioning `partial`, stopped at that step with why; the same call finishes it, and the repository is made once | `test_repos.py`, the run |
| A repository that exists on GitHub, a folder that is not empty, public and write not allowed by the policy are refused before anything is made; a root in the engine's folder or through a link is refused | `test_repos.py` |
| No private key and no `gh` token (the stand-in prints one in `gh auth status`) in any answer, the database or the log; what a client reads has no path and no key | `test_repos.py`, and the run's outputs searched |
| A revoked client is listed with `?revoked=1` and removed with its token file; one that is not revoked is refused | `test_repos.py`, the run |
| `MANAGER_GH` is read and checked (a command name or an absolute path) | `test_repos.py` |
| The client's MCP process lists 5 tools at level read and 12 at drive, and drives `list_repos`, `plan_repo`, `create_repo`, `repo_status`, `start_session` with `repo` | `test_repos.py`, `test_clients.py`, the run |

Tests: 196, offline (12 new). Full runs on Python 3.12.3:
- without the panel's library: 196 run, all passed, 30 skipped;
- with it (Textual 8.2.8): 196 run, 1 failed, 7 skipped. The failure, `test_programs`' « a program that ended reads
  exited with its status », found no exit status once (the hosted lab's M6 is the same test); run alone three times
  right after, it passed each time; this loop changed nothing it uses. The one-screen panel test that fails with an
  empty HOME passed in that run. That run was made before the last change (the special case of one git host left
  out of `repos.py`); the run without the panel's library, made after it, passed.

Lint (`ruff check`), format of the new files, `mypy` (32 files, the three new modules typed): clean.
`tools/check_public.py` on a copy of the files: two findings, both in `loops/006-mission.md` as it was saved (the
owner's words in French, and a git host's name in its scope); a mission is never edited afterwards, so they are left
for the owner to decide (see the report).

## Verified in Loop 005

The directive's second row, relayed by the hosted lab's session on 2026-12-23 (findings M1, and what M9 and M10 need
of it). The run is [docs/run-loop-005.md](docs/run-loop-005.md).

| What | How it was verified |
|---|---|
| A Claude Code session started by the owner gets an access of its own (`manager · <name> #<id>`, level `propose_items`); its MCP configuration names the relay and a token file, and holds no token; the file is 0600 in a 0700 folder; the relay, started as named, reaches the archivist with that session's token | `tests/python/test_memory.py` (a stand-in archivist), the run (the real one: 13 tools, `overview` answered) |
| A child started with its lead's session token gets a different access, named `Lead › Helper`; Codex gets the same relay through its own flags; removing the lead takes back the lead's only, and the lead's relay then says so | `test_memory.py`, the run |
| A child's proposal is filed under its own access | the run (`GET /mcp/proposals` of the real archivist) |
| Archive takes the access back and deletes its file; a resume gets a new one; a restart keeps the one it has | `test_memory.py`, the run |
| With the archivist stopped, slow (3 s against a timeout of 1 s) or refusing the owner token, the session starts without the memory and its record says why, without the token | `test_memory.py`, the run (0.1 s with the archivist stopped) |
| `memory: false` from the owner: no access, said; its children follow; shells never get one | `test_memory.py`, the run |
| Without `MANAGER_MEMORY_URL` nothing changes: no server, no call | `test_memory.py` |
| The archivist's owner token is in no file of the engine's folder, no session's environment or start command, not in `/tree`; Claude Code sessions are denied its file and the `memory/` folder; a client reads the memory tokens masked | `test_memory.py`; the run's transcript and the engine's log searched |
| `GET /tree` answers `limits` (4 running under one session, 2 levels, the client limit) and `memory` (address, level, name) | `test_memory.py`, the run |
| The four settings are read, and a wrong value names its variable | `test_memory.py` (`MemoryConfigTest`), `test_config.py` (every variable in `.env.example`) |

Tests: 184, offline (12 new). Full runs on Python 3.12.3:
- without the panel's library: 184 run, all passed, 30 skipped;
- with it (Textual 8.2.8): 184 run, 2 failed, 7 skipped. One is the known panel test (empty HOME, also at 0.3.0).
  The other, `test_host_history`'s « a busy session shows in the readings and through the API », found no session in
  the history once; run alone three times right after, it passed each time. It reads the history by the wall clock,
  which steps on this machine; this loop changed nothing it uses. Seen once, kept in mind.

Lint (`ruff check`), format of the new files, `mypy` (29 files, the two new modules typed): clean.
`tools/check_public.py`: only the worktree's own `.git` file.

## Verified in Loop 004

The owner's directive of 2026-12-23, first row, relayed by the hosted lab's session: the manager's MCP endpoints for
an assistant outside, before the tunnel. The run is [docs/run-loop-004.md](docs/run-loop-004.md).

| What | How it was verified |
|---|---|
| The owner makes a client in one request (`POST /mcp-clients`): an id, a token in `mcp-clients/<id>.token` (0600, folder 0700), only its SHA-256 in the database, and the command for the tunnel, with no key in it | `tests/python/test_clients.py` (the database dumped and searched for the token), the run |
| The client's command, copied from the listing and run with no `MANAGER_` variable, answers `initialize`; it lists 3 tools at level read, 8 at drive, none once revoked; the revoked token gets 401 and its file is gone | `test_clients.py`, the run |
| A client's token opens `/client` only; the owner's and a session's tokens get 401 there; a client's token gets 401 everywhere else | `test_clients.py`, `tests/python/test_tokens.py` |
| A read client lists sessions without folder, command or tmux name, and reads screens with the engine's token, a session's, its own and a key-shaped string masked; its start, send and stop get 403 and nothing is made | `test_clients.py` |
| A drive client starts Claude Code (a stand-in) in its place with a first message; a level above its cap is lowered and said; a folder, a shell, a place not its own, a slash command, a « ! » line and a message over 4000 characters are refused and nothing is made; a client without places is told so | `test_clients.py`, the run |
| It writes to the sessions it started only; it stops those and the sessions under them, never the owner's or another client's; with sessions still running under it the stop is refused and names them, cascade stops the deepest first; interrupt keeps the session running | `test_clients.py`, the run |
| The running limit: with 2, a third start is refused with the number and the setting's name, and an agent of a client's session cannot start a child past it; 0 lifts it | `test_clients.py` |
| A client's Claude Code session is denied `git push`, merge and rebase by default and the clients' token folder; not with `MANAGER_CLIENT_GIT=on`; the owner's per-session choice wins; the owner's own sessions unchanged | `test_clients.py` (the session's settings file read back) |
| Every stop is recorded (who, name, when, why, activity, masked last screen) and shown on the session until resume, restart or `restart_session`; the owner's stop takes `descendants` (leave by default, as before; refuse; cascade) and `GET /sessions/<id>/final` gives the last screen | `test_clients.py`, `tests/python/test_agents_mcp.py` |
| An agent stops its child through MCP (recorded in its name), cannot stop itself, its parent or a stranger, nor ask in another session's name; its `start_session` first message reaches the child | `test_agents_mcp.py`, `test_tokens.py` |
| The two settings are read and a wrong value names its variable | `tests/python/test_config.py` |
| A database where Agent Manager GD made a client (a268bea's table, with repositories and a longer profile) opens: the client is listed with no place and its profile cut to level and Remote Control; the session columns are added | `test_clients.py`; `tests/python/test_store_compat.py` unchanged |

Tests: 172, offline (19 new). Full runs on Python 3.12.3:
- without the panel's library: 172 run, all passed, 30 skipped (the panel's and the real Claude Code run);
- with it (Textual 8.2.8): 172 run, 1 failed, 7 skipped. The failure, `test_panel`'s « a session screen says it is a
  view and passes the menu keys », fails the same way at 0.3.0 in the same clean environment (HOME empty: the
  shell's notice about sudo fills the screen the test reads); it is listed under Known limits.

Lint (`ruff check`), format check of the files written here, `mypy` (27 files): clean. `tools/check_public.py`: one
finding, `.git:1`, which is the worktree's own `.git` file (the tool walks the folder when `.git` is not a folder),
not a tracked file.

## Verified in Loop 003

After the owner's use of 0.2.1 (2026-12-02):
- the panel's session screen was a view, so a word typed into Claude Code went nowhere;
- the layout of Agent Manager GD was expected;
- a login link was painful to copy.

The study behind the design is [docs/panel-and-agent-manager-gd.md](docs/panel-and-agent-manager-gd.md); the run in
a real terminal is [docs/run-loop-003.md](docs/run-loop-003.md).

| What | How it was verified |
|---|---|
| `manager panel` shows two panes, the tree on the left and the selected session on the right, with a status line that always shows Ctrl+Space and the keys | `tests/python/test_two_panes.py`: `manager panel` typed in a pane of a test tmux server (a real terminal), read back with `capture-pane`. The real-terminal run: the two panes on screen 0.78 s after the command, the engine's start included |
| Letters, Enter, Escape, ↑, Ctrl+C and a paste (bracketed) typed in the terminal reach the session shown, and neither the other session nor the tree | `test_two_panes.py`: `cat -v` shows `^[x^[[Ay`; Ctrl+C ends it; the paste arrives |
| Ctrl+Space moves the focus to the tree and back. Keys typed in the tree never reach the session | `test_two_panes.py`: the session's screen is unchanged after `jkv` in the tree |
| Choosing another session in the tree shows it on the right: the nested tmux client switches session, without a new attach | `test_two_panes.py`: 227 ms from the key to the switch, of which 120 ms is the tree waiting for the cursor to rest (so holding ↓ does not switch at every row); `switch-client` itself took 6 ms in the prototype |
| A full-screen program in the session pane is drawn and answers keys | the real-terminal run: vim, a line typed in insert mode, `:wq`, the file written |
| A real Claude Code session, level ask, in an empty folder, made in the panel's dialog: its folder-trust menu, a prompt and an approval to write a file, all answered in the session pane by keys typed in the terminal | the real-terminal run, part B. The file held the one line asked for. The tree showed « ◆ approval » and the status line « 1 waiting for you » while it asked |
| When the session shown is stopped, its pane says so, and the panel goes on | `test_two_panes.py`, the real-terminal run |
| `l` lists the links of the session's screen, newest first. A link the terminal wrapped is joined (`capture-pane -J`), and so is one a program cut at the right edge. Enter copies it into tmux's buffer (and OSC 52) and into `runtime/link.txt` (0600). Only `http` and `https` are opened | `test_two_panes.py` (a link of 207 characters, whole in the file and the buffer), `tests/python/test_layout.py`, the real-terminal run |
| The tree: rename, move to a group (a new one by its name), fold and unfold, resume, fork, wrap-up, stop, restart, archive, remove (asks), new; the right pane follows the cursor; Enter gives the session the keys; dialogs take the whole window and give it back | `tests/python/test_tree.py` (Textual's pilot against a real engine, with stand-in agents) |
| Every tmux command run by the panel and by the engine names the engine's socket. No module of the panel builds a bare `tmux` command | `test_two_panes.py`: a `tmux` placed first on the PATH writes each command down, and every line has `-L <socket>` (`tmux -V` aside). `test_layout.py` reads the panel's sources |
| The panel's own tmux session (`panel-<pid>`) is never listed by the engine. Quitting with `q`, or closing the terminal, ends that session only: the sessions and the engine stay | `test_two_panes.py` (both ways) |
| At 80 columns the session pane keeps 49 columns. `z` gives it the whole width, and Ctrl+Space brings the tree back | `test_two_panes.py` |
| After the piloting session's check: a session made with `n` (or forked, resumed, restarted) gets the keys at once, and the status line says « Keys go to « name » now ». At the start the keys go to the session shown when the panel was last closed, else to the only one, if its program runs; otherwise the tree keeps them | `test_two_panes.py`: `n`, a name, Enter, then `echo made-$((6*7))` typed in the terminal reaches the new session and nothing is renamed. `test_tree.py`: the order show then focus, the note, and the four cases at the start |
| A key the tree has no command for is said to have landed there, with the way to the session. `r` asks first when the program runs (it ends it, on a fresh conversation); every other letter that changes a session asks or opens a dialog Escape cancels | `test_tree.py`: `r` then `n` leaves the program's pid unchanged; `j c h o` each say so |
| Kept from 0.2.1: the tools not installed marked in the dialog, the ended state, status and stop, one command; `--one-screen` opens the panel of 0.2 | the tests of Loop 002a pass unchanged; `test_tree.py` for the dialog |

Tests: 153, offline. The last full runs all passed:
- on Python 3.12.3 with the panel's library (1 skipped: the real Claude Code run);
- on Python 3.12.3 without it (24 skipped: the panel's 23 and the real Claude Code run);
- on Python 3.13.15, with and without it.

Two timing tests failed once each along the way and passed when run again; both are named under Known limits. Lint, format
check, `mypy` (26 files): clean. `tools/check_public.py`: nothing found.

## Verified in Loop 002a

What the owner's first use of 0.2.0 on another machine found (2026-12-02), and what was done about it.

| What | How it was verified |
|---|---|
| `manager panel` alone: with no engine on its port, it starts one in a session of its own (its output in `runtime/engine.log`), says so in one line and in the panel, and the engine still answers after the panel quits; a second panel uses it and starts nothing | `tests/python/test_engine_process.py`; the run in a real terminal ([docs/run-loop-002a.md](docs/run-loop-002a.md)): the list 0.78 s after the command, the engine's start included |
| An engine that cannot start is said with its own reason (no tmux: exit 7, « the engine stopped while starting (exit 2): tmux is not installed ») | `test_engine_process.py` |
| `manager status` and `manager stop`: by the engine's record (pid, the process's start mark, port, an instance id `/health` also gives); stop sends SIGTERM to that pid only; refused (exit 8) when the port is answered by something else, when the record's pid is another process, or when there is no record; the other process is never signalled | `test_engine_process.py`, the real-terminal run |
| `manager` in the foreground still works, and `manager stop` stops it by its record (exit 0, its record gone) | `tests/python/test_cli.py`, the real-terminal run |
| With no `claude` on the PATH, `POST /sessions` with tool claude answers 400 with one sentence naming `claude`, the install line and the first login; no record and no tmux session are left | `tests/python/test_programs.py`, the real-terminal run |
| A program put on the PATH after the engine started is found without a restart; `~/.local/bin` is looked in when it is not on the PATH, and the session gets that PATH | `test_programs.py` (tmux gives a new pane the PATH of the client that asks, not the session's: the engine calls tmux with it) |
| `GET /tools` gives each tool's label, program, installed and how to install; the panel's dialog marks a tool not installed and shows how to get it; creating it anyway shows the engine's sentence and makes nothing | `test_programs.py`, `tests/python/test_panel.py`, the real-terminal run |
| A session whose program has ended reads « exited » with its exit status in the API, « ✕ ended 3 » on the panel's list, with what 126, 127 and 130 mean | `test_programs.py`, `test_panel.py` |
| A program that ends at once no longer takes down a tmux server without other sessions (`remain-on-exit` set in the same call) | `test_programs.py` (it failed before the change) |
| A session's screen says it is a view and how to act (a attaches, t types a line, k sends Escape and other keys); the arrows, Enter, Tab, Shift+Tab and 1 to 3 go straight to the session through the keys route; while a line is typed, nothing passes | `test_panel.py`, the real-terminal run (`1 2 3` reached a shell without attaching) |

Tests: 132, offline, all pass on Python 3.12.3 and 3.13.15, without the panel's library (14 skipped: the panel's 13
and the real Claude Code run) and with it (1 skipped), and also with no `claude` on the PATH at all (as in CI).
Lint, format check, `mypy` (22 files): clean. `tools/check_public.py`: nothing found. Python 3.14 was added to CI and
the classifiers; there is no 3.14 on this machine, so it is checked by CI only (the engine and the panel started on
3.14 on the owner's other machine; nothing else was verified there).

## Verified in Loop 002

| What | How it was verified |
|---|---|
| `manager panel` without Textual: one line with the install command, exit 6; without an engine: one line with the start command, exit 7 | `tests/python/test_panel_command.py`, and the run in a real terminal ([docs/panel-run-loop-002.md](docs/panel-run-loop-002.md)) |
| The engine, the API, the MCP server, the client and the commands load no module of Textual or Rich | `test_panel_command.py` |
| The tree: groups, then each parent with its children; name, state and tool whole at 80 columns, only the folder cut | `tests/python/test_panel.py` (Textual's pilot against a real engine), the pictures at 80 x 24 |
| A refresh keeps the cursor and changes only the cells that changed; the table is filled again only when a row comes or goes | `test_panel.py` counts it |
| A line typed reaches the session and shows on its screen; a key from the allowed list is sent; typing never fires the screen's keys | `test_panel.py`, the real-terminal run |
| Stop and archive ask once; n and Escape change nothing; after an archive the cursor goes to the nearest session | `test_panel.py`, the real-terminal run |
| Attach runs the engine's own command with `TMUX` taken out of that program's environment only, and the panel comes back on the same session | `test_panel.py` with a stand-in command; by hand in a real terminal that was itself inside tmux (`tmux ls` said attached; Ctrl+B, D came back) |
| A session started from the panel has the tool, name, folder (a relative one taken from where the panel is), level, access, group and parent chosen; n, a name and Enter start a shell where the panel is | `test_panel.py` reads them back from the API |
| What the engine refuses is said with its reason | `test_panel.py` (a folder that does not exist) |
| Light and dark (Ctrl+T), kept in `panel.json` | `test_panel.py`, the real-terminal run |
| The engine's token on no screen and in no picture | every screen of `test_panel.py`, every picture of `tools/panel_screenshots.py` |
| From a fresh clone: `pip install ".[panel]"` and the panel on screen 0.46 s after the command | the real-terminal run (it first found a fault in `pyproject.toml`, fixed: [the devlog](devlog/loop-002.html)) |
| A real Claude Code session: state working, approval, done; it lists the sessions through the MCP server `manager`, starts a shell child and writes to it, and the engine refuses it on a stranger, with its own token | [docs/real-agent-loop-002.md](docs/real-agent-loop-002.md), once; 253 346 tokens by the usage route, most of them read from the cache |
| An agent's state no longer reads « interrupted » when the wall clock steps; a session's last conversation stays the last | two tests in `tests/python/test_engine.py`, each failing without its fix |

Tests at the end of Loop 002: 121, offline, all pass on Python 3.12.3 and 3.13.15, without the panel's library (11 skipped: the panel's ten
and the real Claude Code run) and with it (1 skipped: the real Claude Code run, only with `MANAGER_TEST_CLAUDE_DIR`).
Lint (`ruff check`), format check of the files written here, `mypy` (21 files): clean. `tools/check_public.py`:
nothing found. CI runs the suite without the extra, then installs it with `pip install ".[panel]"` and runs the
panel's tests; it was green for 0.2.0 on Python 3.10 to 3.13.

## Verified in Loop 001

The engine from a fresh clone ([docs/validation-loop-001.md](docs/validation-loop-001.md)); `/health` and 401;
sessions in the engine's own tmux server; an agent stand-in that lists, starts a child, writes to it and is refused
on a stranger; the full token in no session's environment, settings or MCP configuration; a session's token kept out
of the owner's routes; a database made by the source opens; no default of the live Agent Manager GD; one line for a
wrong setting, a missing tmux or a busy port; no left-out module in the package. The tests named in the
[devlog of Loop 001](devlog/loop-001.html) still pass.

## Tests carried from the source

225 tests in agent-manager-gd at `bbd88a0`; 70 of them cover the kept parts; 66 kept (some adapted to the cut, the
rename and the tokens), 4 left out; 155 not carried because their module was not carried.

| Left out | Reason |
|---|---|
| `test_engine`: `test_a_question_clears_when_the_agent_works_again` | covers the orchestrator's questions (ask_owner), left out |
| `test_agents_mcp`: the three tests of the orchestrator's MCP tools | the orchestrator is left out |
| `test_brain` (7) | the Brain link; rewritten with the Brain in a later loop (proposed: Loop 003) |
| `test_repos` (25), `test_experts` (13), `test_mcp_catalog` (7), `test_keys_voice` (7), `test_vault` (6), `test_github` (5) | parts kept for later loops, not in this cut |
| `test_sandboxes` (40), `test_sandbox_carrier` (20), `test_relay` (17), `test_setup_install` (5), `test_voice_commands` (3) | parts that stay in Agent Manager GD |

## Known limits

- A session's memory token can be read by another session's own program (same user, M10); Claude Code is denied the
  folder, Codex and shells are not. A stop keeps the access; only archive and remove take it back.
- No real agent has used the memory through the engine yet; the run used stand-ins with the real archivist.
- A client's token file can be read by a session's program, as the engine's can (same user); Claude Code sessions
  have deny rules on the folder, Codex and shells none. Masking is best effort.
- A client cannot be lent a running session.
- Repositories and GitHub were tried with stand-ins only: the real `gh` (its wording changes between versions), a
  real deploy key and GitHub itself were not.
- On a machine without a keyring, `gh` keeps its token in a plain file of the same user: any program a session runs
  can read it (M10). A repository's private key is readable the same way; Claude Code is denied both folders.
- A deploy key with write access lets a session push whatever its git rights say (those deny rules meet Claude Code's
  own tools only); the policy gives read-only keys by default.
- No real tunnel and no real assistant have driven a client yet.
- In a clean environment (HOME empty) the one-screen panel's test of the session screen fails, at 0.3.0 too.
- A session's program runs as the same user and could still read `runtime/api_token` from the data folder; Claude
  Code sessions get deny rules on it, Codex and shell sessions get none.
- Whether Codex passes the session's environment (and so `MANAGER_SESSION_TOKEN`) to the MCP servers it starts was
  not tried: no real Codex session has been run.
- In the session pane, Ctrl+B is tmux's prefix, as when attaching by hand: Claude Code's own Ctrl+B is typed twice
  there.
- A terminal or a system that takes Ctrl+Space for itself leaves the click as the way to the tree. The key cannot be
  changed yet.
- Some things were passed to tmux but not tried in a real terminal in this loop:
  - the mouse's drag to copy, and its wheel through the history;
  - OSC 52 reaching the person's own clipboard;
  - `clip.exe`, `wslview` and `xdg-open`, which are not installed on the machine where this was built.
- When the person attaches to the same session elsewhere, the two clients share its size (tmux's `window-size`
  latest).
- Not in the panel yet:
  - group order, and a group's default level and access;
  - a session's level after its start;
  - the review of changes, history and usage pages;
  - a queue of those waiting with approve and refuse;
  - drag and drop.
- An engine started by the panel lives until `manager stop`, a reboot, or the end of the WSL instance; nothing starts
  it at login. Its log grows while it runs; at the next start it is moved aside when past 1 MB (one old file kept).
- A tool installed in a folder that is neither on the engine's PATH nor `~/.local/bin` is found only after the engine
  is started again from a shell that finds it.
- Before its first hook, a Claude Code session that waits on its folder-trust question shows « working ». After its
  turn was done, the real session went back to « working » once, when Claude Code showed a notice of its own; which
  hook did it is not known.
- Two tests of the one-screen panel (`test_panel`: stop and archive ask once; a line and a key reach the session)
  each failed once in Loop 003, under load, and passed alone (ten and four runs). The first failed reading the
  « Archived. » notice after it had gone (a toast lives 5 s; it lasts 8 s now). The second reads the « Key y sent »
  notice the same way, which is the likely cause; its failure output was not kept. The panel's tests now record
  every notice as it is given, rather than reading the toasts still drawn; twelve runs of the second then passed
  while the full suite ran beside them. Not proven to be the whole cause.
- A fourth test (`test_engine`: Codex notify and terminal activity) failed once in four full runs of the piloting
  session's check. The tests' own waits (16 places) now use the monotonic clock; three full runs passed after. Not
  proven to be the whole cause. In Loop 003 it failed once more, in one of eight full runs (Python 3.12, with the
  panel's library); the run after passed.
- The wall clock of a WSL machine steps back and forth (measured: up to 36 s against the monotonic clock). Two tests
  that failed now and then were caused by it and are fixed (`test_engine`'s conversation test, `test_host_history`'s
  real-history test). The host history still stamps its readings with the wall clock.
- A third test failed once in a full run on Python 3.13 during the piloting session's check of Loop 001 (`test_cli`:
  the engine starts and answers `/health`). It passed 12 times in a row alone in this loop; its cause is not known.
- The carried modules are not type-checked (`mypy` ignores them for now).
- macOS and native Windows were not tried.
