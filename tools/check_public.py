#!/usr/bin/env python3
"""Checks the tracked files for what must never reach the public repository: paths of a real machine, shapes of keys
and tokens, vendor and selling words, and French quotes (the owner's words in the source were French).

    python3 tools/check_public.py            # exit 0: nothing found; exit 1: one line per finding
    python3 tools/check_public.py DIR        # the same on a folder that is not a checkout (every file in it)

Files listed in PRIVATE_ONLY are this working repository's own and are never copied to the public one; they are not
scanned. A line that must name a vendor on purpose (to say it is left out) carries the marker `check-public: ok`.
A key-shaped finding is never printed in full.
"""

from __future__ import annotations

import os
import re
import struct
import sys

# Kept in the private working repository only, never in the public tree (the reason is given for each).
PRIVATE_ONLY = {
    "docs/extraction-analysis.md": "the analysis of the source: it names folders of the owner's machine",
    "loops/001-mission.md": "the mission as saved (never edited afterwards): it describes the owner's live engine and "
    "names the vendors left out",
}
# They hold the very words searched for: vendor and selling words are not looked for in them (keys and paths are).
WORD_LISTS = {"tools/check_public.py", "tests/python/test_boundaries.py"}

ALLOW = "check-public: ok"

MACHINE_PATHS = [
    (re.compile(r"/home/(?!you\b|dev\b|user\b|x\b|runner\b)[a-z_][a-z0-9_-]*/"), "a home folder of a real machine"),
    (
        re.compile(r"/mnt/[a-z]/(?!(?:code|Users|Windows|git|x)(?:/|\b(?!-)))[A-Za-z0-9_.-]+"),
        "a Windows folder of a real machine",
    ),
    (re.compile(r"[A-Za-z]:\\\\?Users\\\\?(?!you\b)[A-Za-z]"), "a Windows user folder"),
    (re.compile(r"/tmp/claude-\d+"), "a temporary folder of a real session"),
    (re.compile(r"\\\\wsl(?:\.localhost|\$)\\[^\\]+\\home\\(?!you\b|x\b)"), "a WSL home of a real machine"),
]
KEY_SHAPES = [
    (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"), "a model provider key"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"), "a GitHub token"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "an AWS key id"),
    (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), "a Slack token"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "a Google key"),
    (re.compile(r"\bFlyV1 [A-Za-z0-9+/=_-]{20,}"), "a Fly.io token"),  # check-public: ok
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(r"\bssh-(?:ed25519|rsa) AAAA[0-9A-Za-z+/]{20,}"), "an SSH public key"),
    (re.compile(r"Bearer [A-Za-z0-9_-]{30,}"), "a bearer token literal"),
    (
        re.compile(r"(?i)\b(?:api[_-]?key|token|secret|password|passwd)\b\s*[:=]\s*[\"'][A-Za-z0-9_\-+/=]{20,}[\"']"),
        "a key assigned in clear",
    ),
]
VENDOR_WORDS = re.compile(r"(?i)\b(?:fly\.io|flyctl|openai|elevenlabs|azure devops)\b")
SELLING_WORDS = re.compile(
    r"(?i)\b(?:revolutionary|seamless(?:ly)?|blazing(?:ly)?|world-class|game-chang\w*|cutting-edge|best-in-class"
    r"|effortless(?:ly)?|supercharg\w*|unleash\w*|next-gen\w*)\b"
)
GUILLEMETS = re.compile(r"«([^»]{1,200})»")
FRENCH = re.compile(
    r"(?i)\b(?:le|la|les|des|du|une|est|sont|pour|avec|mais|pas|on|garde|contrôle|outil|je|tu|nous|vous|que|qui"
    r"|dans|sur|fait|faire|ça|oui|non|merci|bien|aussi|très|toutes?|tous)\b"
)
OWNER_QUOTE = re.compile(r"(?i)\bowner,? 20\d\d-\d\d-\d\d\s*:\s*«")

TEXT_EXT = {
    ".py",
    ".md",
    ".txt",
    ".toml",
    ".yml",
    ".yaml",
    ".json",
    ".sh",
    ".conf",
    ".cfg",
    ".ini",
    ".html",
    ".css",
    ".sql",
    ".example",
    "",
}


def tracked(root: str) -> list[str]:
    """The paths in the checkout's index (git's own list of tracked files), read from .git/index without running git.
    Index versions 2 and 3; version 4 (compressed paths) is refused."""
    with open(os.path.join(root, ".git", "index"), "rb") as f:
        data = f.read()
    sig, version, count = struct.unpack(">4sII", data[:12])
    if sig != b"DIRC" or version not in (2, 3):
        raise ValueError(f"unsupported git index (version {version}): run on a version 2 or 3 index")
    paths, pos = [], 12
    for _ in range(count):
        flags = struct.unpack(">H", data[pos + 60 : pos + 62])[0]
        head = 62 + (2 if version == 3 and flags & 0x4000 else 0)
        end = data.index(b"\0", pos + head)
        paths.append(data[pos + head : end].decode("utf-8"))
        pos += (end - pos + 8) // 8 * 8  # the entry and 1 to 8 NUL bytes, to a multiple of 8
    return paths


def files(root: str) -> list[str]:
    """The tracked files of a checkout, or every file of a plain folder (a tree made by make_public.py)."""
    if os.path.isdir(os.path.join(root, ".git")):
        return tracked(root)
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        out += [os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in sorted(names)]
    return out


def scan_line(line: str, words: bool = True) -> list[str]:
    found = []
    for rx, what in MACHINE_PATHS:
        if rx.search(line):
            found.append(what)
    for rx, what in KEY_SHAPES:
        if rx.search(line):
            found.append(what)
    if words and ALLOW not in line:
        m = VENDOR_WORDS.search(line)
        if m:
            found.append(f"a vendor name ({m.group(0)})")
        m = SELLING_WORDS.search(line)
        if m:
            found.append(f"a selling word ({m.group(0)})")
        for q in GUILLEMETS.finditer(line):
            if len(FRENCH.findall(q.group(1))) >= 2:
                found.append("French words in quotes")
                break
        if OWNER_QUOTE.search(line):
            found.append("an owner's quote")
    return found


def check(root: str, out=print) -> int:
    """The number of findings in root; each one is printed."""
    findings = 0
    for rel in files(root):
        if rel in PRIVATE_ONLY or os.path.splitext(rel)[1] not in TEXT_EXT:
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                lines = f.readlines()
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(lines, 1):
            for what in scan_line(line, words=rel not in WORD_LISTS):
                findings += 1
                out(f"{rel}:{i}: {what}")
    return findings


def main(argv: list[str]) -> int:
    root = os.path.abspath(argv[1]) if len(argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    findings = check(root)
    if findings:
        print(f"check_public: {findings} finding(s); private-only files not scanned: {', '.join(sorted(PRIVATE_ONLY))}")
        return 1
    print(f"check_public: nothing found; private-only files not scanned: {', '.join(sorted(PRIVATE_ONLY))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
