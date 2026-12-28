#!/usr/bin/env bash
# First-run check (Loop 15): what manAIger needs, found or not. Read-only: nothing is installed or downloaded.
# One line per item: name=path-or-empty|version
# With the engine's port as first argument, it also says whether something
# listens on that port. manager doctor runs it.
for c in python3 tmux git ssh claude codex gemini opencode; do
  p="$(command -v "$c" 2>/dev/null)"; v=""
  case "$c" in
    python3) [ -n "$p" ] && v="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')";;
    tmux) [ -n "$p" ] && v="$(tmux -V | cut -d' ' -f2)";;
    git) [ -n "$p" ] && v="$(git --version | cut -d' ' -f3)";;
  esac
  echo "$c=$p|$v"
done
echo "apt=$(command -v apt-get 2>/dev/null)|"
echo "distro=${WSL_DISTRO_NAME:-}|$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-}")"
if [ -n "${1:-}" ]; then
  if (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; then echo "engine-port=open|"; else echo "engine-port=|"; fi
fi
