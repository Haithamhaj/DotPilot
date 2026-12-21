#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ "$HOME" == /* && "$HOME" != / ]] || exit 1
[[ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ]] || { echo "Google Chrome missing in /Applications. Offer to install Chrome, then retry browser setup."; exit 1; }
dest="$HOME/Library/Application Support/DotPilot/web/env"
verify() {
  "$dest/bin/python" -I -c 'import runpy;runpy.run_path("scripts/browser.py")'
  echo "Browser dependencies verified. Live webview still needs a public page test."
}
if [[ -e "$dest" || -L "$dest" ]]; then
  echo "Preserving existing environment at $dest"
  [[ ! -L "$dest" && -x "$dest/bin/python" ]] || exit 1
  verify
  exit 0
fi
mkdir -p "$(dirname "$dest")"
mkdir "$dest"
bootstrap=''
cleanup() {
  if [[ -n "$bootstrap" ]]; then rm -rf "$bootstrap"; fi
  if [[ "$complete" != yes ]]; then rm -rf "$dest"; fi
}
complete=no
trap cleanup EXIT
echo "Preparing private browser environment (Python 3.12 and pinned dependencies)."
uv=$(command -v uv || true)
if [[ -z "$uv" ]] && command -v python3.12 >/dev/null; then
  python3.12 -m venv "$dest"
  "$dest/bin/python" -m pip install -q -r browser-pins.txt
else
  if [[ -z "$uv" ]]; then
    echo "Bootstrapping temporary uv using the core Python."
    bootstrap=$(mktemp -d)
    python=$(bash check.sh --python)
    "$python" -I -m venv "$bootstrap"
    "$bootstrap/bin/python" -I -m pip install -q --only-binary=:all: uv==0.10.7
    uv="$bootstrap/bin/uv"
  fi
  "$uv" venv --python 3.12 "$dest"
  "$uv" pip install -q --python "$dest/bin/python" -r browser-pins.txt
fi
verify
complete=yes
