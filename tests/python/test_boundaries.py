"""What the extracted engine must never call or import again: the parts left out of it, Windows programs, Fly.io and
a model provider's API. Fails if one comes back into a file of the package."""

import ast
import os
import re
import unittest

PACKAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "manager")

# modules of agent-manager-gd left out of this engine (the parts that stay there, or come back in later loops)
LEFT_OUT = {
    "sandboxes",
    "sandbox_attach",
    "sandbox_carrier",
    "sandbox_ops",
    "machine_requests",
    "relay",
    "voice",
    "voice_commands",
    "windows_ports",
    "brain",
    "brain_call",
    "repos",
    "gh",
    "experts",
    "mcp_catalog",
    "keys",
    "vault",
    "secret_launch",
    "orchestra",
}
# programs and services that must never be called: Windows, Fly.io, a model provider's API
FORBIDDEN = re.compile(
    r"flyctl|fly\.io|fly\.dev|powershell|pwsh\.exe|wsl\.exe|cmd\.exe|tasklist|netstat\.exe|wslpath"
    r"|api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis|api\.mistral\.ai|api\.elevenlabs"
    r"|\bimport (openai|anthropic)\b|\bfrom (openai|anthropic)\b",
    re.I,
)


def package_files():
    for name in sorted(os.listdir(PACKAGE)):
        if name.endswith((".py", ".sh", ".conf")):
            yield os.path.join(PACKAGE, name)


class BoundariesTest(unittest.TestCase):
    def test_no_left_out_module_is_imported(self):
        for path in package_files():
            if not path.endswith(".py"):
                continue
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), path)
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.ImportFrom):
                    names = [node.module or ""] + [a.name for a in node.names]
                elif isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                for n in names:
                    self.assertNotIn(n.split(".")[-1], LEFT_OUT, f"{os.path.basename(path)} imports {n}")

    def test_no_windows_program_fly_io_or_model_api(self):
        for path in package_files():
            with open(path, encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    m = FORBIDDEN.search(line)
                    self.assertIsNone(m, f"{os.path.basename(path)}:{i}: {m.group(0) if m else ''}")

    def test_the_check_would_catch_one(self):
        self.assertTrue(FORBIDDEN.search('subprocess.run(["powershell.exe", "-c", "x"])'))
        self.assertTrue(FORBIDDEN.search("url = 'https://api.openai.com/v1/audio'"))
        self.assertTrue(FORBIDDEN.search("[flyctl, 'machine', 'run']"))


if __name__ == "__main__":
    unittest.main()
