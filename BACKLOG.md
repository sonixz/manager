# BACKLOG · manAIger

What is left, in order. The owner decides what goes into each loop; items marked **proposed** are not decided.

1. **What the lab tries next on 0.10.0** (proposed): Claude Code's sandbox or `permissions.denyInsteadOfPrompting`
   for a client's sessions that never wait and stay contained (M31, M33), once seen working on a machine; then the
   engine may prefer it for a client's sessions. No client tool publishes work: that stays a coding session's (the
   owner's rule of 2026-12-24).
2. **The owner's decisions of Loops 004 to 010** (he accepted Loops 004 to 010; the defaults stand, his to change): how many sessions a client may have running
   (`MANAGER_CLIENT_MAX_RUNNING`, 2 by default), whether a client's sessions may push and merge by default
   (`MANAGER_CLIENT_GIT`, off by default), places named by the owner — the defaults stand, the owner's to change;
   a session's level in the memory (`MANAGER_MEMORY_LEVEL`, propose_items by default) and whether a stop should take
   the memory access back too (today: archive and remove only); Loop 006's proposals: deploy keys read only by default
   in the provisioning policy, the key following the folder, `MANAGER_GH`, the settings table, a revoked client
   removed in two steps (revoke, then remove); Loop 007's proposals: two keys for `full` (`MANAGER_CLIENT_FULL` and
   the cap), `contained` as a client's default access; Loop 008's: the provider as a command, values asked at the
   start, a client's secrets named in its profile and asked by its call; Loop 009's: the policy line `connect` (off by
   default; listed or any, his to choose), the same profile right as for creating, a repository he connected himself
   refused to a caller; Loop 010's: two reading tools (`session_changes`, `session_diff`), the trust record for the
   folders the engine made (on by default, `MANAGER_TOOL_TRUST`), the owner's route recorded as `owner` and ticked for
   nobody, a worktree before a first commit refused rather than an empty commit made by the engine.
3. **Carry the lab's main to this engine** (the owner's wish, relayed 2026-12-23: the engine's main should carry what
   the hosted lab runs): a pull request from the branch to `main`, the tests on the five Python versions in CI, the merge,
   then the version's tag. Only on the owner's word in this repository's session.
4. **The engine under a user apart from its sessions** (asked by the hosted lab; Loop 008's report says the smallest
   way: the tmux server started as the agents' user, `server-access` for the engine's user, a private folder and a
   shared one). It closes M10 for the engine's token, the clients' tokens, the memory's owner token and the
   provider's access.
5. **The memory without the archivist's owner token** (asked by the hosted lab, Loop 007's report): once the engine and
   its sessions are one ordinary user, a session's script can read that file. Proposed: a narrower token from the
   archivist that may only make and revoke accesses of its own name, at `propose_items` at most; later, the engine as
   a user of its own, apart from the sessions'.
6. **A client's MCP process that cannot read its token ends with an error** (M15), instead of answering with no tool.
7. **A client's recent calls as a list** (M14), not only a count and a last time.
8. **A level limited to a client's own sessions** (M16, a question for the owner): today the level that reads shows
   every session's screen, masked.
9. **A level that never asks** (proposed, Loop 007): `dontAsk` with a list of what is allowed beforehand, the owner's to
   decide, tried with the real tool; and push and merge per client instead of `MANAGER_CLIENT_GIT` for all. Check the
   ask level's flag value (`default` is not among Claude Code 2.1.357's listed choices; `manual` is).
10. **The real GitHub CLI and a real deploy key** (owner's go): Loop 006 was checked against stand-ins only; `gh auth
   status` changes its wording between versions.
11. **`manager doctor` checks the memory and GitHub settings** (Loop 005 did config only): the archivist answering,
   `gh` found and signed in, where it keeps its token.
12. **A real tunnel and a real assistant** on a client (owner's go): the command given to a tunnel.
13. **See CI pass** on Loop 003's commits, Python 3.14 included (no 3.14 on the machine where it was built).
14. **The two panes, tried further** in a person's terminal: the mouse's drag to copy and its wheel, OSC 52 to the
   clipboard, `clip.exe` and `wslview` under WSL, and a terminal or system that takes Ctrl+Space.
15. **Try Codex** with a real session (owner's go needed). Its source says it does not hand `MANAGER_SESSION_TOKEN` to its MCP
   servers by itself; Loop 011 names the variables. Still to see: that. A commit fails inside its sandbox (run: `.git`
   is read only there); whether a level may write it is the owner's choice.
   Codex's hooks (a permission asked, the start of a turn) stay unused: untrusted, they open a question at its start, and
   the option that skips it trusts a repository's own hooks too.
   **Try Gemini CLI** with a real session (owner's go, and his choice of a key or Vertex AI): that it accepts the policy file as
   written, its hooks' order, its trust question. An archived session's Gemini home stays in the data folder: nothing removes it.
   **Try OpenCode** with a real turn (owner's go, and his choice of a provider): a refusal, a permission, usage, resume.
   **Antigravity CLI**, when the owner wants it: with a Gemini key by its name, and one shared hooks file that finds its session in the
   environment (docs/run-loop-015.md). A Google account needs a keyring first.
16. **The states of a real agent, closer** (proposed): « working » before the first hook (a folder-trust question),
   and the turn back to « working » after « done » seen in Loop 002 (docs/real-agent-loop-002.md).
17. **The third timing test** (`test_cli`, the engine answers `/health`): it failed once in Loop 001's check; not seen
   since. Watch CI.
18. **The panel, next** (proposed; the owner's order is not known; from the study,
   docs/panel-and-agent-manager-gd.md):
   - a queue of the sessions waiting, with approve and refuse;
   - a session's level and access after its start;
   - the review of the changes and its comments;
   - history of archived sessions and usage pages;
   - group order, and a group's default level and access;
   - drag and drop;
   - a grid of several sessions;
   - a palette of every action;
   - a quick prompt bar that types a line without focusing;
   - copy keys for the last answer;
   - a movable divider;
   - the focus key chosen by the person;
   - first message and worktree in the start dialog.
19. **Start the engine at login** (proposed): a user service, so that the sessions' engine is there before the panel.
20. **Keep the full token, the memory tokens and the repositories' keys out of reach of sessions** (proposed; the rest of M10): a folder the sessions cannot read, or an OS sandbox
   for every tool, not only Claude Code.
21. **The host history on the monotonic clock** (proposed): its readings are stamped with the wall clock, which steps
   under WSL.
22. **Other MCP servers for a session** (proposed; the hosted lab's directive of Loop 041): the method's public server,
   the owner's own list, given at a start like the memory.
23. **Parts that may come back** (proposed, each by name): experts, the MCP catalog, the vault and secrets, the
   orchestrator, a session lent to a client.
24. **The one-screen panel's test in a clean environment** (`test_panel`: a session screen passes the menu keys): it
   fails when HOME is empty, at 0.3.0 too, because the shell's notice about sudo fills the screen it reads.
25. **Type the carried modules** (proposed), one at a time, without changing their behaviour.
26. **Releases** (owner's decision): tags and what each one promises.
