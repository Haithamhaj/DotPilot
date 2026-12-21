#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]] || { echo "Google Chrome required"; exit 1; }
dest="$HOME/Library/Application Support/DotPilot/web/env"
[[ ! -e "$dest" && ! -L "$dest" ]] || { echo "Preserving existing environment"; exit 1; }
mkdir -p "$(dirname "$dest")"
mkdir "$dest"
trap 'rm -rf "$dest"' EXIT
if command -v uv >/dev/null; then
  uv venv --python 3.12 "$dest"
  uv pip install --python "$dest/bin/python" -r browser-pins.txt
else
  python3.12 -m venv "$dest"
  "$dest/bin/python" -m pip install -r browser-pins.txt
fi
"$dest/bin/python" -I -c 'import runpy;runpy.run_path("scripts/browser.py")'
trap - EXIT
