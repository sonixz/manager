"""Loop 008: the launcher in front of a session's program when it has secrets.

    python3 secret_launch.py <port> <ticket> -- <program> <arguments…>

It trades the single-use ticket on 127.0.0.1 for the values (POST /secret-ticket), sets them in its own environment,
adds MANAGER_SECRETS (the names only), and becomes the program (exec): no file, no tmux environment, no command line
holds a value. Without them the program does not start: one line says why, and the session shows it ended.
Carried from Agent Manager GD's engine/secret_launch.py (MIT, same owner), which started the program anyway.
"""

import json
import os
import sys
import urllib.request


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[2] != "--":
        print("usage: secret_launch.py <port> <ticket> -- <program> …", file=sys.stderr)
        return 2
    port, ticket, program = argv[0], argv[1], argv[3:]
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{int(port)}/secret-ticket", method="POST", data=json.dumps({"ticket": ticket}).encode()
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            got = json.loads(r.read())
    except Exception as e:  # noqa: BLE001 (any failure is said, and the program does not start)
        reason = "the ticket was already used or has expired" if "403" in str(e) else "the engine could not be reached"
        print(
            f"manager: this session's secrets could not be given ({reason}); it does not start without them. "
            "Restart it to try again.",
            file=sys.stderr,
            flush=True,
        )
        return 3
    env = got.get("env") or {}
    os.environ.update({str(k): str(v) for k, v in env.items()})
    os.environ["MANAGER_SECRETS"] = ",".join(sorted(env))
    try:
        os.execvp(program[0], program)
    except OSError as e:
        print(f"manager: {program[0]} could not be started ({e.strerror})", file=sys.stderr)
        return 127
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
