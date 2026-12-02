# BACKLOG · manAIger

What is left, in order. The owner decides what goes into each loop; items marked **proposed** are not decided.

1. **See CI pass** on Loop 002a's commits, Python 3.14 included (no 3.14 on the machine where it was built).
2. **Try Codex** with a real session (owner's go needed): does it hand `MANAGER_SESSION_TOKEN` to its MCP servers.
3. **The states of a real agent, closer** (proposed): « working » before the first hook (a folder-trust question),
   and the turn back to « working » after « done » seen in Loop 002 (docs/real-agent-loop-002.md).
4. **The third timing test** (`test_cli`, the engine answers `/health`): it failed once in Loop 001's check; not seen
   since. Watch CI.
5. **The panel, next** (proposed): groups (rename, order, fold, move a session), resume and fork, wrap-up, the diff
   review and its comments, a session's level and access, history of archived sessions; Escape and letters passed to
   a session from its screen (a mode of its own, so that the panel's keys stay reachable).
6. **Start the engine at login** (proposed): a user service, so that the sessions' engine is there before the panel.
7. **Keep the full token out of reach of sessions** (proposed): a folder the sessions cannot read, or an OS sandbox
   for every tool, not only Claude Code.
8. **The host history on the monotonic clock** (proposed): its readings are stamped with the wall clock, which steps
   under WSL.
9. **The Brain link** (proposed), with `test_brain` rewritten.
10. **Parts that may come back** (proposed, each by name): repositories and deploy keys, experts, the MCP catalog,
   the vault and secrets, the orchestrator.
11. **Type the carried modules** (proposed), one at a time, without changing their behaviour.
12. **Releases** (owner's decision): tags and what each one promises.
