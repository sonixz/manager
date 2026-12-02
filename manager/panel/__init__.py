"""The panel in the terminal: `manager panel`. The only part of manAIger that imports the interface library
(Textual, the optional extra « panel »): it is loaded when the panel opens, never by the engine, the API, the MCP
server or the plain commands (a test checks)."""

from __future__ import annotations

import os

from ..client import Client


def run(client: Client, home: str, here: str | None = None, said: str = "") -> int:
    """`said`: a line to show once the panel is open (the engine it started for you)."""
    from .app import Panel

    Panel(client, home=home, here=here or os.getcwd(), said=said).run()
    return 0
