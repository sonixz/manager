"""The panel in the terminal: `manager panel`. The only part of manAIger that imports the interface library
(Textual, the optional extra « panel »): it is loaded when the panel opens, never by the engine, the API, the MCP
server or the plain commands (a test checks).

Since Loop 003 the panel is two panes in tmux (layout.py): `two_panes` builds them and attaches the person's terminal;
the tree pane runs `manager panel` again, which finds MANAGER_PANEL_SESSION set and runs the tree (tree.py). The one
screen of 0.2 stays behind `manager panel --one-screen`."""

from __future__ import annotations

import os
import shutil
import subprocess

from ..client import Client


def run(client: Client, home: str, here: str | None = None, said: str = "") -> int:
    """The one screen of 0.2 (`--one-screen`). `said`: a line to show once the panel is open."""
    from .app import Panel

    Panel(client, home=home, here=here or os.getcwd(), said=said).run()
    return 0


def run_tree(client: Client, home: str, name: str, socket: str) -> int:
    """The left pane of the panel session `name`."""
    from ..tmux import Tmux
    from .layout import Layout
    from .tree import Tree

    layout = Layout(Tmux(socket), name)
    try:
        Tree(client, layout, home=home, here=os.environ.get("MANAGER_PANEL_HERE") or os.getcwd(),
             said=os.environ.get("MANAGER_PANEL_SAID", "")).run()  # fmt: skip
    except Exception:
        import traceback

        with open(crash_log(home), "w", encoding="utf-8") as f:  # said by `manager panel` on the way out
            traceback.print_exc(file=f)
        raise
    finally:
        layout.destroy()  # quitting the tree ends the panel session (its two panes), nothing else
    return 0


def crash_log(home: str) -> str:
    return os.path.join(home, "runtime", "panel-crash.log")


def two_panes(home: str, port: int, socket: str, said: str = "") -> tuple[int, str]:
    """Builds the panel session on the engine's tmux server and attaches this terminal to it; returns when the person
    quits (q in the tree) or detaches. (exit code, what to say on the way out)."""
    from . import layout as lay

    tmux = lay.engine_tmux(home, socket)
    name = f"{lay.PANEL_PREFIX}{os.getpid()}"
    layout = lay.Layout(tmux, name)
    size = shutil.get_terminal_size((160, 48))
    env = lay.panel_env(home, port, tmux, name)
    env["MANAGER_PANEL_HERE"] = os.getcwd()
    if said:
        env["MANAGER_PANEL_SAID"] = said
    tree, pane = lay.commands()
    try:
        layout.build(tree, pane, env, size.columns, max(10, size.lines - 1))
    except RuntimeError as e:
        layout.destroy()
        return 2, f"the panel's panes could not be made on the engine's tmux server ({tmux.socket}): {e}"
    try:
        os.remove(crash_log(home))
    except OSError:
        pass
    try:
        out = subprocess.run(layout.attach_argv(), env=tmux.env, check=False)
    finally:
        layout.destroy()
    if os.path.exists(crash_log(home)):
        return 1, f"the panel's tree stopped on an error: see {crash_log(home)}"
    return (0, "") if out.returncode == 0 else (out.returncode, "the terminal could not attach to the panel's panes")
