"""Loop 005: the memory's MCP server as a session sees it, a stdio relay to the archivist's /mcp.

    python3 manager/memory_relay.py --url http://127.0.0.1:8770 --token-file <home>/memory/<session>.token

It reads newline-delimited JSON-RPC on stdin, posts each message to <url>/mcp with the session's own token (read from
its file at each message: once the access is taken back, the file is gone and every call is refused), and writes
the answers on stdout. Standard library only. The shape is the archivist's own relay (archivist/mcp/relay.py, MIT,
same owner), given an address and a token file instead of the archivist's data folder.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def _err(mid, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32000, "message": message}}


def post(url: str, token: str, payload: bytes, session: str | None) -> tuple[int, bytes, str | None]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {token}",
    }
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(url.rstrip("/") + "/mcp", data=payload, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, resp.read(), resp.headers.get("Mcp-Session-Id")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="the memory's MCP server for one session (stdio to the archivist's /mcp)")
    ap.add_argument("--url", required=True, help="the archivist's address")
    ap.add_argument("--token-file", required=True, help="this session's own token file")
    args = ap.parse_args(argv)
    for stream, kw in (
        (sys.stdin, {"encoding": "utf-8", "errors": "replace"}),
        (sys.stdout, {"encoding": "utf-8", "newline": "\n"}),
    ):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(**kw)
    out = sys.stdout

    def say(mid, message: str) -> None:
        if mid is not None:
            out.write(json.dumps(_err(mid, message)) + "\n")
            out.flush()

    session: str | None = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            out.write(json.dumps(_err(None, "parse error")) + "\n")
            out.flush()
            continue
        mid = msg.get("id") if isinstance(msg, dict) else None
        try:
            with open(args.token_file, encoding="utf-8") as f:
                token = f.read().strip()
        except OSError:
            say(mid, "this session has no access to the memory any more (it was taken back): ask the owner")
            continue
        try:
            status, body, sid = post(args.url, token, line.encode("utf-8"), session)
        except OSError:
            say(mid, "the memory is not answering")
            continue
        session = sid or session
        if status == 202 or not body:
            continue
        if status >= 400:
            try:
                parsed = json.loads(body)
                detail = parsed.get("error") or parsed.get("detail") or f"HTTP {status}"
            except (ValueError, AttributeError):
                detail = f"HTTP {status}"
            say(mid, str(detail))
            continue
        out.write(body.decode("utf-8", "replace").strip() + "\n")
        out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
