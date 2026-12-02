# BACKLOG · manAIger

What is left, in order. The owner decides what goes into each loop; items marked **proposed** are not decided.

1. **Loop 002 · the terminal panel** (owner, 2026-12-02: it comes next): a client of the local API that lists the
   sessions, shows their state and attaches to one.
2. **Make the two time-dependent tests steady**: `test_host_history`'s real-history test, and `test_engine`'s
   once-a-minute conversation test, each fail now and then (STATUS, Known limits).
3. **See CI pass** on GitHub for Python 3.10 to 3.13 and the secret scan; until then, 3.10 and 3.11 are untried.
4. **Try Codex** with a real session (owner's go needed): does it hand `MANAGER_SESSION_TOKEN` to its MCP servers.
5. **Keep the full token out of reach of sessions** (proposed): a folder the sessions cannot read, or an OS sandbox
   for every tool, not only Claude Code.
6. **Loop 003 · the Brain link** (proposed), with `test_brain` rewritten.
7. **Parts that may come back** (proposed, each by name): repositories and deploy keys, experts, the MCP catalog,
   the vault and secrets, the orchestrator.
8. **Type the carried modules** (proposed), one at a time, without changing their behaviour.
9. **Releases** (owner's decision): tags and what each one promises.
