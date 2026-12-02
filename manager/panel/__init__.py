"""The panel in the terminal: `manager panel`. The only part of manAIger that imports the interface library
(Textual, the optional extra « panel »): it is loaded when the panel opens, never by the engine, the API, the MCP
server or the plain commands (a test checks)."""

from __future__ import annotations

import os

from ..client import Client


def run(client: Client, home: str, here: str | None = None) -> int:
    from .app import Panel

    Panel(client, home=home, here=here or os.getcwd()).run()
    return 0
