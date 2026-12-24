# Loop 009 — A caller connects a repository that exists · manager

> Mission rendered by loop0 · 2026-12-24 · save as `loops/009-mission.md` before building
> Project: `manager` · Loop: `loop-009` · Repository: existing — inspect before changing · Size: medium

## Objective
A caller from outside may bring one of the owner's existing GitHub repositories into the engine through MCP: a plan first that changes nothing, then the recorded steps of a creation without its first step (folder in a root the owner named, connection with its own key, GitHub's host key, the key as its deploy key, the clone, the check, ticked for that caller), taken up again from where a step failed. It is allowed by a line of the owner's provisioning policy of its own, off by default, and, when on, either for the repositories the owner listed or for any his sign-in reaches. Small, with it (M25): the note on a key of the engine's user says whether that user can open its private half, a name and a yes or no, nothing read.

## Context
- The hosted lab's findings M23 (a caller cannot connect a repository that exists: connecting by an address is the owner's route alone) and M25 (the note on a key of the account says more than it knows: on the owner's machine the private half was set aside, root's alone).
- Loop 006 built create_repo and plan_repo in recorded steps (provision.py): create, folder, connect, host_key, deploy_key, clone, check, give; the owner's policy has roots, public, write and accounts; a caller provisions only when its profile says provision and its level is drive.
- The lab tried d7195bf on its bench: GET /github names account keys with no content, its MCP check 35 of 35.
- M24 (finishing what a session did: diff, merge, pull request, push, tag) is the next loop, not this one.

## Request (user’s words)
> Relayed on 2026-12-24 by the hosted lab's session, in substance: he wants the assistant to be able to create a public repository, change tags, generate an SSH key, all of that, through the git command-line tool; and earlier: being able to manage the repositories and the sessions is the next thing. His frame for this engine: it has only its MCP endpoints.

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- Nothing that exists is taken over or overwritten: a folder that is not empty, a connection the owner made, a visibility, are refusals that say what to do.
- Off by default: a caller connects nothing until the owner's policy says so, and a refusal names the setting that refused.
- Only a public key leaves the machine; no private key, token or full path in an answer; the host key check is never bypassed.
- No vendor of an assistant is named in the engine.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **The policy line:** connect: off (default), listed (only owner/name in connect_repos) or any (any repository the sign-in reaches) — The owner decides which: the directive names it as his. Off keeps every existing engine as it is.
- **Who may connect:** A caller whose profile allows provisioning and whose level is drive, as for create_repo — One right for bringing repositories in, with the policy line saying which.
- **A repository the owner already connected:** Refused, saying the owner ticks it for that caller — Ticking widens a caller's reach to a key the owner made; it stays his act.
- **The account key note:** account_keys stays a list of names; account_key_halves gives each name with whether the engine's user may open its private half; the note speaks only of halves it may open — Keeps the field the lab already reads.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- M24, the next loop: read a session's branch, merge or pull request, push, tag.
- The engine under a user apart; the ticket on a pipe; the memory without the owner token; a level that never asks; M14 to M16; the upgrade note on a stored cap full (M17).
- Not rerun after ed0f837: the suite with the panel's library.

## Scope
- provision.py: a kind per record (create or connect), plan_connect and connect with the steps after create, the policy lines connect and connect_repos, the capability telling them.
- gh.py: the repository's read of the caller's permission; account_key_halves for M25.
- Routes POST /client/repos/connect/plan and /client/repos/connect; MCP tools plan_connect_repo and connect_repo.
- Tests with stand-ins for gh, ssh and the key program; documents; report.

## Out of scope
- Diff, merge, pull request, push and tag for a caller: the next loop.
- Git hosts besides GitHub: they stay the owner's own route (POST /repos).
- Pushing this branch: the owner's word in this session.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Tests use stand-ins for gh and the key program, never a real key or repository; a real run uses its own port, tmux socket and data folder, with the stand-ins.

## Acceptance criteria
- [ ] With the policy line off, plan_connect_repo says connect is off in the owner's policy and connect_repo changes nothing.
- [ ] With it on, an existing repository is connected, cloned in the owner's root, its key added as its deploy key, ticked for the caller; a failed step is said and the same call goes on from it.
- [ ] Listed mode refuses a repository not in connect_repos, naming the setting; a repository that does not exist, one already connected by the owner, a non-empty folder, a key that may push when the policy gives read-only keys, are each refused with what to do.
- [ ] GET /github gives each account key's name with whether its private half can be opened, and the note says nothing a session cannot do.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/009-mission.md` and the report as `loops/009-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-009.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- Adding a deploy key needs admin rights on the repository: the plan reads the caller's permission through gh and refuses before anything is made when it is not admin.
- In mode any, a caller reaches every repository the owner's sign-in reaches; that is why it is not the default.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/009-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-009"
}
```
