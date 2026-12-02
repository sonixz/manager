#!/usr/bin/env python3
"""Writes the public tree of this repository into an empty folder: the tracked files, minus the private-only ones
(PRIVATE_ONLY in check_public.py), then runs the public check on that folder. Since Loop 002 the working repository
is the public one and the list is empty: the command copies the tracked files and checks them, as a last look at
what a push would publish.

    python3 tools/make_public.py DEST        # DEST must not exist, or be an empty folder

No git command and no network: the list of tracked files is read from .git/index, the files from the working tree
(run it on a clean checkout of the commit to publish). It never writes outside DEST. Exit 0: written and clean;
1: written, but the check found something; 2: refused (DEST not empty, not a checkout, a tracked file missing).
"""

from __future__ import annotations

import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_public  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def public_files(root: str = ROOT) -> list[str]:
    return [p for p in check_public.tracked(root) if p not in check_public.PRIVATE_ONLY]


def make(dest: str, root: str = ROOT, out=print) -> int:
    dest = os.path.abspath(dest)
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        out(f"make_public: {dest} is not an empty folder: nothing written")
        return 2
    if dest == root or dest.startswith(root + os.sep):
        out("make_public: DEST must be outside the repository: nothing written")
        return 2
    paths = public_files(root)
    missing = [p for p in paths if not os.path.isfile(os.path.join(root, p))]
    if missing:
        out(f"make_public: tracked but not in the working tree: {', '.join(missing)}: nothing written")
        return 2
    for rel in paths:
        target = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(os.path.join(root, rel), target)
    left_out = sorted(p for p in check_public.tracked(root) if p in check_public.PRIVATE_ONLY)
    out(f"make_public: {len(paths)} files written to {dest}; left out (private-only): {', '.join(left_out) or 'none'}")
    findings = check_public.check(dest, out)
    out(f"make_public: check_public on {dest}: " + (f"{findings} finding(s)" if findings else "nothing found"))
    return 1 if findings else 0


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python3 tools/make_public.py DEST", file=sys.stderr)
        return 2
    return make(argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
