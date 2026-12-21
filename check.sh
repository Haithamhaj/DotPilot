#!/bin/bash
set -eu
fail() { echo "✗ $*" >&2; exit 1; }
[[ $(uname -s) == Darwin && $(uname -m) == arm64 ]] || fail 'Use an Apple silicon Mac and start Terminal without Rosetta.'
xcode-select -p >/dev/null 2>&1 && xcrun --find swiftc >/dev/null 2>&1 || fail 'Install Apple Command Line Tools with xcode-select --install, then run this check again.'
for candidate in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if python=$("$candidate" -I -c 'import sys; assert sys.version_info >= (3,11); print(sys.executable)' 2>/dev/null); then
    if ! "$python" -I -c 'import sqlite3, sys, tempfile
from pathlib import Path
if sqlite3.sqlite_version_info < (3,24,0): sys.exit(1)
with tempfile.TemporaryDirectory() as folder:
    db=sqlite3.connect(Path(folder)/"check.sqlite3")
    with db:
        db.execute("create table probe (value integer primary key)")
        db.execute("insert into probe values (1) on conflict(value) do nothing")
    if db.execute("select value from probe").fetchone() != (1,): sys.exit(1)
    db.close()' 2>/dev/null; then
      echo "Skipping $python: SQLite 3.24+ read/write check failed. Check temp storage and Python sqlite3 support." >&2
      continue
    fi
    if [[ "${1:-}" == --python ]]; then printf '%s\n' "$python"; exit 0; fi
    echo "✓ Python sqlite3 · SQLite $("$python" -I -c 'import sqlite3; print(sqlite3.sqlite_version)') · read/write passed"
    echo "✓ macOS $(sw_vers -productVersion) · arm64 · $("$python" --version) · $(xcrun swiftc -version | head -1)"
    if [[ -e "$HOME/.codex/skills/dotpilot" ]]; then echo "Existing installation detected. It will be preserved."; fi
    echo 'Prerequisites checked. Test dot connectivity and permissions separately.'
    exit 0
  fi
done
fail 'Install Python 3.11 or later with sqlite3 support from python.org or Homebrew and reopen Terminal.'
