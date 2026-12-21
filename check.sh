#!/bin/bash
set -eu
fail() { echo "✗ $*" >&2; exit 1; }
[[ $(uname -s) == Darwin && $(uname -m) == arm64 ]] || fail 'Use an Apple silicon Mac and start Terminal without Rosetta.'
xcode-select -p >/dev/null 2>&1 && xcrun --find swiftc >/dev/null 2>&1 || fail 'Install Apple Command Line Tools with xcode-select --install, then run this check again.'
for candidate in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if python=$("$candidate" -I -c 'import sys; assert sys.version_info >= (3,11); print(sys.executable)' 2>/dev/null); then
    if [[ "${1:-}" == --python ]]; then printf '%s\n' "$python"; exit 0; fi
    echo "✓ macOS $(sw_vers -productVersion) · arm64 · $("$python" --version) · $(xcrun swiftc -version | head -1)"
    if [[ -e "$HOME/.codex/skills/dotpilot" ]]; then echo "Existing installation detected. It will be preserved."; fi
    echo 'Prerequisites checked. Test dot connectivity and permissions separately.'
    exit 0
  fi
done
fail 'Install Python 3.11 or later from python.org or Homebrew and reopen Terminal.'
