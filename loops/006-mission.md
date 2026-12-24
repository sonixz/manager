# Loop 006 — Repositories and GitHub, from outside too · manager

> Mission rendered by loop0 · 2026-12-23 · save as `loops/006-mission.md` before building
> Project: `manager` · Loop: `loop-006` · Repository: existing — inspect before changing · Size: large

## Objective
The owner connects a git repository to the engine and checks it: the engine makes one key for that repository only, shows its public key, checks it with git using that key alone, and shows its branches. A session started in a connected repository's folder uses that repository's key for git. With the owner's own GitHub CLI (logged in by the owner in a terminal he sees), the engine can add a repository's deploy key and create a new repository, private or public, in recorded steps that can be taken up again. A client from outside that the owner allowed does the same through MCP (list_repos, plan_repo, create_repo, repo_status, start_session in a repository), under a policy the owner sets beforehand. The owner can also remove a revoked client (finding M12).

## Context
- The hosted lab's directive, its third row: repositories and their keys (finding M4: they stayed in Agent Manager GD).
- The desktop app (Agent Manager GD, read only, MIT, same owner) has engine/repos.py (one key a repository, check, branches), engine/gh.py (the owner's gh, never its token) and engine/provision.py (a client creates a repository in recorded, resumable steps under the owner's policy). They are carried and cut to what this engine needs.
- The engine has no settings table yet; its store has a repo_id column on sessions, unused.
- Loops 004 and 005 wait for the owner's acceptance; their defaults stand: 2 sessions for a client, no push or merge by default for a client's sessions, places named by the owner, the memory at propose_items, a stop keeps the memory access.
- Finding M12: no route removes a revoked client.

## Request (user’s words)
> Relayed on 2026-12-23 by the hosted lab's session: « on aurait juste à travailler nos endpoints au niveau du manager, puis on aurait pratiquement tout notre système ». The next row of the directive: repositories and GitHub — connect a repository and check it, one deploy key a repository, branches; create a repository, public or private, in recorded steps that can be taken up again; a session started in a repository with git using that repository's key; all of it through MCP for a client the owner allowed, under a policy the owner sets beforehand. <!-- check-public: ok (the owner's words as relayed; the mission is kept as saved) -->

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- A repository's private key never leaves the engine's data folder: never in an answer, a log, a session's environment value or a commit; only the public key is shown or sent to GitHub.
- The GitHub CLI's token never passes through the engine: gh is the owner's program, logged in by the owner in a terminal he sees; the engine never types the sign-in and never reads where gh keeps the token.
- Nothing that exists is taken over or written over: an existing GitHub repository, a folder that is not empty, a connection that exists, a host key that differs are refusals that say what to do; a visibility is never changed.
- A client provisions only what the owner's policy allows: off until the owner names a root folder and allows the client; private unless the policy allows public.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Where the deploy key may write:** Read only by default in the owner's policy (write: false); the owner turns writing on — Matches the default that a client's sessions do not push; the desktop app defaulted to write; the owner's to change.
- **Which key a session uses:** The key of the connected repository whose folder holds the session's folder (its clone, a subfolder or one of its worktrees), given as GIT_SSH_COMMAND — The key follows the folder: a session in a repository's clone already holds that repository; no other key is ever given.
- **Where the GitHub CLI is:** A setting MANAGER_GH (default gh on the PATH) — The lab may install it elsewhere; the tests name a stand-in.
- **Settings table:** A key and value table in the engine's database, for what the owner sets at run time (the provisioning policy first) — The directive asks for it; environment variables stay for what is set before the start.
- **Removing a revoked client (M12):** DELETE /mcp-clients/<id> removes a revoked client and its token file; a client that is not revoked is refused (revoke first) — Two steps keep a removal deliberate.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loops 004 and 005 wait for the owner's acceptance; Loop 005 is local only.
- A real tunnel and a real assistant on a client; a real Codex session.
- The one-screen panel test that fails with an empty HOME.
- The suite on Python 3.13 and CI.
- Doctor does not check the memory settings (Loop 005 did config only).

## Scope
- A settings table in the store (setting, set_setting).
- manager/repos.py: connect a repository by its SSH address (a key of its own: ed25519, or RSA 3072 for Azure DevOps), its public key, check it with git ls-remote and that key only, rotate, disconnect, clone, its branches as the desktop app reads them. <!-- check-public: ok (as saved; the special case was left out, see the report) -->
- manager/gh.py: the owner's gh, its state from gh auth status (account, scopes, where it keeps its token) with the token never kept, the login command for the owner's terminal, add a deploy key and read it back, create a repository, GitHub's published host keys.
- manager/provision.py: the owner's policy (roots, public, write, accounts) in the settings table; plan changes nothing; provision runs the steps create, folder, connect, host_key, deploy_key, clone, check, give, records each, and a second call takes up from the step that failed.
- Owner routes: /repos (list, connect, get, check, rotate, clone, branches, deploy key, disconnect), /github (state, login command), /provision/policy, /provisions; DELETE /mcp-clients/<id> for a revoked client (M12).
- A session's folder inside a connected repository gets that repository's key in GIT_SSH_COMMAND; POST /sessions and a client's start_session accept a repository.
- A client's card: the repositories ticked for it and provision allowed or not (off by default, level drive only); MCP tools list_repos, plan_repo, create_repo, repo_status; start_session with repo.
- Setting MANAGER_GH; config shows it; .env.example documents it.
- The report says what the code can and cannot do about where gh keeps its token on a machine without a keyring.

## Out of scope
- Running sessions as another user (M10): a session's own programs can still read a key file of the same user.
- Pushing or publishing anything of this repository: Loops 005 and 006 stay local.
- Hosts other than GitHub for creating a repository (connecting any SSH host stays).

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Tests never make a real SSH key and never call the real GitHub tool: a stand-in ssh-keygen, a stand-in gh and a stand-in ssh that serves local bare repositories only to keys registered as deploy keys. Any engine started for the run has its own port, tmux socket and data folder, with stand-ins first in PATH, and is stopped by its own pid.

## Acceptance criteria
- [ ] Connecting a repository makes a key in <home>/keys/<id>/ (0600, folder 0700) and answers its public key only; the check fails until the stand-in host knows the key, then says connected.
- [ ] A session started in the repository's clone (or a worktree of it) has GIT_SSH_COMMAND naming that repository's key and no other; it can fetch through the stand-in host; a session elsewhere has none.
- [ ] With the owner's policy off, plan_repo and create_repo refuse and say what the owner does; with a root and the client allowed, create_repo makes the repository (stand-in gh), its folder, its key as a read-only deploy key, the clone, the check, and ticks it for the client.
- [ ] A provisioning stopped at a step (the stand-in gh refuses the deploy key) is recorded as partial; the same call again takes it up from that step and finishes.
- [ ] An existing GitHub repository, a non-empty folder and a public repository the policy does not allow are refused before anything is made.
- [ ] No private key, no gh token (the stand-in prints one in gh auth status) appears in any answer, record or log; tests search them.
- [ ] A revoked client can be removed with its token file; a client that is not revoked cannot.
- [ ] A real run: the engine on its own port, socket and folder, stand-in gh, ssh-keygen and ssh, driven over HTTP and over the client's MCP process; transcript in docs/run-loop-006.md.
- [ ] The full suite passes as before (the known panel failure apart); ruff, mypy and the public check clean.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/006-mission.md` and the report as `loops/006-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-006.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The real GitHub CLI and a real deploy key are not tried here: the stand-ins follow gh's documented output, which may differ by version.
- gh on a machine without a keyring keeps its token in a plain file of the same user: any program a session runs can read it (M10).
- A repository's private key is readable by the same user's programs (M10); Claude Code's own tools are denied it.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/006-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-006"
}
```

