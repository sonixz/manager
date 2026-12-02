#!/usr/bin/env python3
"""Takes the pictures of the panel: the real panel, on a real engine started by this tool, with stand-in agents.

    python3 tools/panel_screenshots.py [--out devlog/img] [--png] [--loop 002a]

It needs the extra « panel » (Textual) and tmux. Everything it starts is its own: a throwaway data folder and home
under a temporary folder, the engine's HTTP server in this process on a free port, a tmux server on the socket
« manager-shots » under that temporary folder. Run it from a clean environment (`env -i`, TMUX unset); at the end
it ends its own tmux server and removes the folder.

What is real in the pictures: the panel, the engine, its API, the tree, the shells and what they print. What is not:
« Claude Code » and « Codex » here are stand-in programs that print a screen and wait, and their states (working,
waits for your OK, done) come from hook state files this tool writes, as the agents' hooks would. No model is
called. Every picture is searched for the engine's token before it is written.

`--png` also writes each picture as PNG, with a headless browser found under ~/.cache/ms-playwright (not part of
this repository: without it the option says so and the SVG files are all there is).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from manager.api import load_token, serve  # noqa: E402
from manager.client import Client  # noqa: E402
from manager.sessions import Sessions  # noqa: E402
from manager.store import Store  # noqa: E402
from manager.tmux import Tmux  # noqa: E402

STAND_IN = """#!/bin/sh
# a stand-in for an agent: it shows the screen written for it, then waits
f="$HOME/screens/$MANAGER_SESSION.txt"
i=0; while [ ! -f "$f" ] && [ $i -lt 50 ]; do sleep 0.1; i=$((i+1)); done
clear; cat "$f" 2>/dev/null
exec sleep 600
"""
SCREENS = {
    "working": (
        "Claude Code (a stand-in)\n\n> Add a route that lists the orders of one customer\n\n"
        "● Reading api/orders.py\n● Editing api/orders.py\n\n✻ Working… (esc to interrupt)\n"
    ),
    "approval": (
        "Claude Code (a stand-in)\n\n> Check the diff of this branch and run the tests\n\n"
        " Bash command\n   python3 -m unittest discover -s tests\n\n Do you want to proceed?\n"
        " ❯ 1. Yes\n   2. No\n"
    ),
    "done": "Claude Code (a stand-in)\n\n> Proofread the guide\n\n● Three typos fixed in guide.md.\n\n> \n",
    "codex": "Codex (a stand-in)\n\n> Write the first page of the guide\n\n• Done: docs/guide.md, 40 lines.\n\n› \n",
}


def self_contained(svg: str) -> str:
    """The exported picture without what it would fetch when opened: the export names a web font to download; the
    picture keeps the reader's own monospace font instead."""
    svg = re.sub(r',\s*url\("https?://[^"]+"\)\s*format\("[^"]+"\)', "", svg)
    svg = re.sub(r"\s*<!--.*?-->", "", svg, flags=re.S)
    left = [u for u in re.findall(r"https?://[^\s\"')<]+", svg) if u != "http://www.w3.org/2000/svg"]
    if left:
        raise RuntimeError(f"the picture still names an address: {left}")
    return svg


def to_png(svg: Path) -> Path | None:
    """The same picture as PNG, drawn by a headless browser when one is installed on this machine."""
    shells = sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell"))
    if not shells:
        return None
    found = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg.read_text(encoding="utf-8"))
    if not found:
        return None
    width, height = (float(n) for n in found.groups())
    png = svg.with_suffix(".png")
    subprocess.run(
        [str(shells[-1]), "--headless", "--no-sandbox", "--hide-scrollbars", f"--window-size={int(width)},{int(height)}",
         f"--screenshot={png}", svg.resolve().as_uri()],
        check=True, capture_output=True, timeout=120,
    )  # fmt: skip
    return png


class Place:
    """A throwaway home, an engine on a free port and its own tmux server, and the sessions of the pictures."""

    def __init__(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="mgr-shots-", dir="/tmp")  # short: tmux's socket path has a limit
        self.home = os.path.join(self.tmp, "home")
        self.data = os.path.join(self.tmp, "data")
        for d in ("bin", "screens", "code/api/tests", "code/docs"):
            os.makedirs(os.path.join(self.home, d), exist_ok=True)
        for tool in ("claude", "codex"):
            path = os.path.join(self.home, "bin", tool)
            Path(path).write_text(STAND_IN, encoding="utf-8")
            os.chmod(path, 0o755)
        # quiet shells with a short prompt: no login message, no user or machine name in a picture
        Path(self.home, ".hushlogin").write_text("", encoding="utf-8")
        Path(self.home, ".bashrc").write_text("PS1='\\W $ '\n", encoding="utf-8")
        Path(self.home, ".bash_profile").write_text(". ~/.bashrc\n", encoding="utf-8")
        for name, text in (
            ("orders.py", "def orders(customer):\n    return []\n"),
            ("main.py", "print('api')\n"),
            ("tests/test_orders.py", "import unittest\n"),
            ("README.md", "# api\n"),
        ):
            Path(self.home, "code/api", name).write_text(text, encoding="utf-8")
        # a PATH of its own: the stand-ins and the system's folders, never a real claude or codex of the caller's
        system = [os.path.dirname(shutil.which("tmux") or "/usr/bin/tmux"), "/usr/local/bin", "/usr/bin", "/bin"]
        path = os.pathsep.join(dict.fromkeys([os.path.join(self.home, "bin"), *system]))
        os.environ.update({"HOME": self.home, "SHELL": "/bin/bash", "PATH": path})
        os.environ.pop("TMUX", None)
        self.tmux = Tmux("manager-shots", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.data, "data", "sessions.sqlite3")), self.tmux, self.data)
        self.token = load_token(self.data)
        self.srv = serve(self.s, self.token, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.client = Client(self.s.port, self.token)

    def agent(
        self, name: str, tool: str, folder: str, group: str, screen: str, state: str = "", message: str = "", parent: str = ""
    ) -> dict:
        rec = self.s.create(name, tool, os.path.join(self.home, folder), group, width=100, height=30, parent=parent)
        Path(self.home, "screens", rec["id"] + ".txt").write_text(SCREENS[screen], encoding="utf-8")
        if state:
            os.makedirs(os.path.join(self.data, "state"), exist_ok=True)
            with open(os.path.join(self.data, "state", rec["id"] + ".json"), "w", encoding="utf-8") as f:
                json.dump({"state": state, "message": message, "time": time.time(), "mono": time.monotonic(),
                           "tool": tool}, f)  # fmt: skip
        return rec

    def sessions(self) -> dict[str, dict]:
        made = {}
        made["scratch"] = self.s.create("Scratch", "shell", os.path.join(self.home, "code"), width=100, height=30)
        made["lead"] = self.agent("Build the API", "claude", "code/api", "Backend", "working", "working")
        made["tests"] = self.s.create("Run the tests", "shell", os.path.join(self.home, "code/api"), "Backend",
                                      width=100, height=30, parent=made["lead"]["id"])  # fmt: skip
        made["review"] = self.agent("Review the diff", "claude", "code/api", "Backend", "approval", "approval",
                                    "Claude needs your permission to use Bash")  # fmt: skip
        made["guide"] = self.agent("Write the guide", "codex", "code/docs", "Docs", "codex")
        made["proof"] = self.agent("Proofread", "claude", "code/docs", "Docs", "done", "done")
        time.sleep(1.5)
        self.s.send(made["tests"]["id"], "ls -1 && wc -l *.py tests/*.py")
        time.sleep(1.0)
        return made

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this tool's own socket
        shutil.rmtree(self.tmp, ignore_errors=True)


async def shoot(place: Place, made: dict[str, dict], out: Path, light: bool, png: bool, loop: str) -> list[Path]:
    from manager.panel.app import Panel, screen_text

    saved: list[Path] = []
    suffix = "-light" if light else ""
    app = Panel(place.client, home="", here=os.path.join(place.home, "code"), refresh_s=0.5, light=light)

    async def wait_for(text: str, timeout: float = 20.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            await pilot.pause(0.1)
            if text in " ".join(screen_text(app).split()):
                return
        raise RuntimeError(f"not seen: {text}")

    async def save(name: str, title: str) -> None:
        await pilot.pause(0.6)
        svg = self_contained(app.export_screenshot(title=title))
        if place.token in svg or place.token in screen_text(app) or place.tmp in svg:
            raise RuntimeError(f"a token or a temporary folder is in the picture {name}: not saved")
        path = out / f"loop-{loop}-{name}{suffix}.svg"
        path.write_text(svg, encoding="utf-8")
        saved.append(path)
        if png:
            p = to_png(path)
            if p:
                saved.append(p)

    async with app.run_test(size=(100, 30)) as pilot:
        await wait_for("Proofread")
        await wait_for("✓ done")
        await wait_for("◆ approval")
        await pilot.press("down")  # Build the API
        await pilot.press("down")
        await save("sessions", "manAIger · the sessions")
        await pilot.press("down")  # Run the tests
        await pilot.press("enter")
        await wait_for("test_orders.py")
        await save("session", "manAIger · one session's screen")
        if light:
            return saved
        await pilot.press("escape")
        await wait_for("Backend (3)")
        await pilot.press("down")  # Review the diff
        await pilot.press("enter")
        await wait_for("Do you want to proceed?")
        await save("approval", "manAIger · a session that waits for your OK")
        await pilot.press("k")
        await wait_for("Send one key")
        await save("keys-to-send", "manAIger · the keys a session may be sent")
        await pilot.press("escape")
        await pilot.press("escape")
        await wait_for("Backend (3)")
        # Codex is taken away now (its running stand-in goes on): the dialog, read at its opening, says so
        os.remove(os.path.join(place.home, "bin", "codex"))
        await pilot.press("n")
        await wait_for("Start a session")
        for ch in "Fix the login page":
            await pilot.press(ch if ch != " " else "space")
        await save("new", "manAIger · start a session")
        from textual.widgets import Select

        app.screen.query_one("#tool", Select).value = "codex"
        await wait_for("not installed: install it")
        await save("missing-tool", "manAIger · a tool that is not installed")
        await pilot.press("escape")
        await wait_for("Backend (3)")
        await pilot.press("s")
        await wait_for("Stop « Review the diff »?")
        await save("stop", "manAIger · stop asks once")
        await pilot.press("n")
    app80 = Panel(place.client, home="", here=os.path.join(place.home, "code"), refresh_s=0.5, light=light)
    app = app80
    async with app80.run_test(size=(80, 24)) as pilot:
        await wait_for("Proofread")
        await save("sessions-80", "manAIger · the sessions at 80 x 24")
        await pilot.press("question_mark")
        await wait_for("Keys · Sessions")
        await save("keys-80", "manAIger · every key of the screen, at 80 x 24")
    return saved


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=str(REPO / "devlog" / "img"))
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--loop", default="002a", help="the loop the pictures are named after (loop-<loop>-*.svg)")
    a = ap.parse_args()
    try:
        import textual  # noqa: F401
    except ImportError:
        print('panel_screenshots: the panel needs Textual: pip install "manager[panel]"', file=sys.stderr)
        return 6
    if not shutil.which("tmux"):
        print("panel_screenshots: tmux is needed", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    place = Place()
    try:
        made = place.sessions()
        saved = asyncio.run(shoot(place, made, out, light=False, png=a.png, loop=a.loop))
        saved += asyncio.run(shoot(place, made, out, light=True, png=a.png, loop=a.loop))
    finally:
        place.close()
    if a.png and not any(p.suffix == ".png" for p in saved):
        print("panel_screenshots: no headless browser found: SVG only", file=sys.stderr)
    for p in saved:
        print(p.relative_to(REPO) if p.is_relative_to(REPO) else p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
