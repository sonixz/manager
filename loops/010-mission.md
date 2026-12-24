# Loop 010 — A caller reads what its session did; the folders the engine made are trusted; the owner creates a repository · manager

> Mission rendered by loop0 · 2026-12-24 · save as `loops/010-mission.md` before building
> Project: `manager` · Loop: `loop-010` · Repository: existing — inspect before changing · Size: medium

## Objective
Four small things, in the owner's order. (1) M24's reading part only: a caller reads what a session it started did — its last summary, its commits and the files changed in its folder since its start, then the diff, masked like a screen and cut to a size a caller's context can take. No tool pushes, merges, tags or opens a pull request: a push is a coding session's, from its clone with the repository's key. (2) M32: before a Claude Code session starts in a clone the engine made in the owner's roots, or in a worktree it made beside one, the engine records in the tool's own state file that this folder is trusted, so the session does not stop on the tool's question. (3) The owner's own route to create a repository, for the lab's console: the same plan, steps and record as create_repo, under the policy alone. (4) M28 to M31: what a session and its caller are told — git already holds the repository's key and GitHub's host keys (a bare ssh proves nothing), whether commits have an identity, a plain refusal of a worktree on a repository without a commit, and that contained file access can stop a session on a question at every level.

## Context
- The owner's rule of 2026-12-24 on who pushes, relayed by the hosted lab: a caller from outside gets no tool that pushes, merges, tags or opens a pull request; a coding session does it. The two questions held for him in Loop 009's report (merge or pull request only; tags) fall with those tools.
- The hosted lab's findings M28 to M33 (engine-findings.md, 2026-12-24), seen on machine 1 with manager 0.8.0: a bare ssh told the agent the host was unknown (git uses the engine's known_hosts); no git identity; git worktree add -b cannot work before a first commit; contained asks the person at every level; the tool asks to trust every new clone, keeps trust per git repository, and its documented key is hasTrustDialogAccepted in the project's entry of its own state file.
- The engine already records start_commit for every session and has a diff since start for the owner (review.py, Loop 8), and keeps summaries written at a wrap-up (Loop 7).
- Loop 009 (0.9.0, cf2d2bb) is built and reported, not accepted, not pushed; the public branch is at d7195bf.

## Request (user’s words)
> Relayed on 2026-12-24 by the hosted lab's session, translated: "Pushes must not be switched on from the assistant. It is not the one that holds the data. Pushes are handled through the coding agents." Of the list that holds this loop's four parts: "all the small things to build are relevant. Structure the next work sessions." Asked about the go for this loop: "OK, I think these are details, not blockers."

## The promise — mandatory
The product's promise makes these mandatory. They are in scope even if the loop is small.

- No tool for a caller pushes, merges, tags or opens a pull request.
- A caller reads only sessions it started, or sessions under them; the owner's sessions and another caller's are refused.
- What a caller reads is masked like a screen: no token of the engine, no full path, no private key.
- The engine writes the tool's trust only for folders it made itself in the owner's roots, only for the tool that asks it, and never creates or rewrites anything else in that file.
- No vendor of an assistant is named in the engine; tests never start a real agent nor make a real key.

## Decisions
### Proposed — recommendations, not confirmed; you may revisit them with a stated reason
- **Reading tools:** Two tools: session_changes (summary or last message, branch, commits since start, files with additions and deletions) and session_diff (the diff since start, one file or all, cut at a number of lines the caller gives, 400 by default, 2000 at most) — The names first, then the diff the caller chooses, so a large change never floods its context.
- **Whose sessions:** Sessions the caller started and those under them; any other refused — The same reach as stop_session.
- **Trust of folders (M32):** On by default for Claude Code only, behind the tool's own entry in the engine; only a clone a provisioning made in a root of the owner's policy, or a worktree the engine made beside it; the key hasTrustDialogAccepted in that folder's entry of the tool's state file, written by replacing the file whole; nothing done when the file is missing or unreadable; MANAGER_TOOL_TRUST=off turns it off — The narrowest form named to the owner; his to confirm.
- **The owner's route to create:** POST /provisions/plan and POST /provisions with the owner's token; recorded as the owner's (no caller), its last step keeps the repository connected and ticks it for nobody — The owner has no profile: the policy alone applies; ticking for a caller stays a separate act.
- **A worktree on a repository without a commit (M30):** Refused before anything is made, saying to start without a worktree and make the first commit — An empty first commit made by the engine would be a change in the owner's repository nobody asked for.

## Carried over — not finished
These items were not completed according to the previous report. They are not done.

- Loop 009 is not accepted and not pushed; its report still names the two questions that fall with the owner's rule.
- The engine under a user apart; the ticket on a pipe; the memory without the owner token; a level that never asks (M33 is the lab's to try); M14 to M16; the upgrade note on a stored cap full (M17).
- One sign-in session at a time: the console's.

## Scope
- sessions.py and review.py: what a session did since its start, for a caller (changes and diff), masked; the trust record at a start; the refusal of a worktree before a first commit; the notes of a start and of my_profile (M28, M29, M31).
- provision.py and api.py: the owner's route to plan and create a repository with the same steps and record.
- Client routes GET /client/sessions/<id>/changes and /diff; MCP tools session_changes and session_diff; the client instructions say who pushes.
- config.py: MANAGER_TOOL_TRUST (on by default).
- Tests with stand-ins; documents; devlog; report.

## Out of scope
- Publishing work from outside: it stays a coding session's, from its clone.
- Setting a git identity for the agents' user: the owner's choice of name and address, the lab's install.
- The tool's sandbox and a level that never asks (M31, M33): the lab tries them first.
- Pushing this branch, accepting Loop 009: the owner's word in this session.

## Loop contract
Follow the loop described in `LOOP.md` at the repository root: **Mission** → **Discover** → **Plan** → **Build** → **Validate** → **Document** → **Report**. If `LOOP.md` is missing, say so in your report and follow these steps anyway.

For this loop:
- **Validate:** Tests use stand-ins for the agent, gh, ssh and the key program and a state file of the tool in a temporary folder; a real run uses its own port, tmux socket and data folder, and a HOME of its own so the tool's real state file is never touched.

## Acceptance criteria
- [ ] A caller reads, for a session it started, its summary or last message, its commits and the files changed since its start, then the diff of one file or all, cut where it asks; a session of the owner or of another caller is refused; a token in the diff is masked.
- [ ] The list of a caller's tools and routes is checked: none of them publishes work.
- [ ] A Claude Code session started in a clone a provisioning made, or in a worktree made beside it, finds its folder trusted in the tool's state file before its program starts; another folder, another tool, a missing file, or MANAGER_TOOL_TRUST=off leave the file as it was.
- [ ] The owner plans and creates a repository through his own routes with the same steps and record as a caller, ticked for nobody, taken up again after a failed step.
- [ ] A worktree asked on a repository without a commit is refused before anything is made; a start in a repository says how git reaches it and whether commits have an identity; contained says it may stop on a question.
- [ ] Real use: real requests sent to the running service (not only through tests that call the code directly), with screenshots or transcripts in the devlog; what is handed to the user to use (a link, a command, a password) is tried exactly as it is written to them; if that cannot run here, the check is `not_run`, carried over and named in the summary.
- [ ] This mission is saved as `loops/010-mission.md` and the report as `loops/010-report.json`.
- [ ] The project documents listed in `LOOP.md` and their diagrams are updated wherever this loop changed what they describe.
- [ ] If the devlog standard is on: `devlog/loop-010.html` tells this loop and is linked from `devlog/index.html`.

## Risks and unknowns
- The tool's state file is written by running sessions too: a write between its read and its replacement could lose that session's change. The engine writes once, at a start, only when the key is missing; the window is small and is named in the report.
- The tool's documented key could change in a later version: the record is a convenience, the question still works by hand.

## Honest reporting
The honest reporting rules in `LOOP.md` apply: a test is `passed` only if you ran it and saw it pass; anything not executed is `not_run`. Only the user accepts a loop.

## Report
Write `loops/010-report.json` (format in `LOOP.md`), starting from these values, then give the user a short summary. Do not add a status or acceptance field.

```json
{
  "schemaVersion": "loop0.report/1",
  "projectId": "manager",
  "loopId": "loop-010"
}
```
