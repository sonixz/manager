"""A picture of a terminal, from what tmux shows (Loop 003): the two panes are tmux, not Textual, so their picture
comes from the terminal itself.

    tmux -L <socket> capture-pane -e -p -t <pane> > screen.ansi
    python3 tools/terminal_picture.py screen.ansi devlog/img/loop-003-panes.svg --title "manager panel" [--png]

The SVG is drawn by Rich (installed with the panel's extra); --png also writes it as PNG with the headless browser
that tools/panel_screenshots.py uses, when one is installed. The picture fetches nothing when opened.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from panel_screenshots import to_png  # noqa: E402


def svg_of(ansi: str, title: str, width: int) -> str:
    from rich.console import Console
    from rich.text import Text

    console = Console(record=True, width=width, force_terminal=True, color_system="truecolor", file=open("/dev/null", "w"))
    for line in ansi.rstrip("\n").split("\n"):
        console.print(Text.from_ansi(line), soft_wrap=True, no_wrap=True, overflow="crop")
    svg = console.export_svg(title=title)
    svg = re.sub(r',\s*url\("https?://[^"]+"\)\s*format\("[^"]+"\)', "", svg)  # no web font to fetch
    svg = re.sub(r"\s*<!--.*?-->", "", svg, flags=re.S)
    if re.search(r"(href=|url\()\s*[\"']?https?:", svg):
        raise RuntimeError("the picture would fetch an address when opened")
    return svg


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ansi")
    ap.add_argument("svg")
    ap.add_argument("--title", default="manager panel")
    ap.add_argument("--width", type=int, default=0, help="columns (default: the widest line)")
    ap.add_argument("--png", action="store_true")
    a = ap.parse_args()
    ansi = Path(a.ansi).read_text(encoding="utf-8")
    plain = re.sub(r"\x1b\[[0-9;:?]*[A-Za-z]", "", ansi)
    width = a.width or max(len(line) for line in plain.splitlines())
    out = Path(a.svg)
    out.write_text(svg_of(ansi, a.title, width), encoding="utf-8")
    print(out)
    if a.png:
        png = to_png(out)
        print(png or "no headless browser here: SVG only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
