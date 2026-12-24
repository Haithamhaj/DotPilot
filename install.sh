#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
fail() { echo "$*" >&2; exit 1; }
[[ $(uname -s) == Darwin && $(uname -m) == arm64 ]] || fail "Use a native Apple Silicon Mac shell."
[[ "$HOME" == /* && "$HOME" != / ]] || fail "Expected an absolute user home."
mode=${1:-default}
[[ $# -le 1 && ( "$mode" == default || "$mode" == --core-only ) ]] || fail "Usage: bash install.sh [--core-only]"
dest="$HOME/.codex/skills/dotpilot"
[[ ! -e "$dest" && ! -L "$dest" ]] || fail "Existing installation preserved at $dest"
python=$(bash check.sh --python)
parent=$(dirname "$dest")
mkdir -p "$parent"
stage=$(mktemp -d "$parent/.dotpilot.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/scripts"
cp -R notices "$stage/"
cp SKILL.md REFERENCE.md SETUP.md DOT-INSTRUCTIONS.md "$stage/"
cp scripts/{pilot.py,update.py,archive.py,actions.py,mac,browser.py,lab.py,lab,check-search} "$stage/scripts/"
printf '%s\n' "$python" > "$stage/scripts/python-path"
chmod 700 "$stage/scripts/mac" "$stage/scripts/lab" "$stage/scripts/check-search"
mkdir "$stage/scripts/dotpilot"
cp scripts/dotpilot/*.py "$stage/scripts/dotpilot/"
cp tests/guards.py "$stage/scripts/guards.py"
for name in driver navigation visual sidebar media watch background; do
  echo "Building $name"
  xcrun swiftc -O "src/$name.swift" -o "$stage/scripts/$name"
done
mkdir "$stage/lab"
xcrun swiftc src/lab.swift -o "$stage/lab/model"
"$python" -I - "$stage/lab" <<'LAB'
import sys,plistlib,shutil
from pathlib import Path
base=Path(sys.argv[1])
for name in ('DotPilotSource','DotPilotInbox'):
    d=base/(name+'.app')/'Contents'
    (d/'MacOS').mkdir(parents=True)
    shutil.copy2(base/'model',d/'MacOS'/name)
    (d/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleName=name,CFBundleExecutable=name,CFBundleIdentifier='local.dotpilot.'+name,CFBundlePackageType='APPL',CFBundleVersion='1')))
(base/'model').unlink()
LAB
"$python" -I -c 'from pathlib import Path; import sys
for f in Path(sys.argv[1]).rglob("*.py"): compile(f.read_bytes(),str(f),"exec")' "$stage/scripts"
"$python" -I - "$stage/scripts/pilot.py" <<'MEMORY'
import runpy, sys, sqlite3
api=runpy.run_path(sys.argv[1])
base=api["root"]/"execution-memory"
db=base/"steps.sqlite3"
if db.is_symlink() or base.is_symlink():
    sys.exit("Review the linked memory location before installing.")
if db.exists():
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as conn:
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    print("SQLite: existing local memory preserved.")
else:
    api["assist"](api,base,"recent")
    print("SQLite: empty local memory initialized.")
MEMORY
[[ ! -e "$dest" && ! -L "$dest" ]] || fail "Installation path changed."
mv "$stage" "$dest"
trap - EXIT
echo "DotPilot core installed. Accessibility and screen capture have not been verified."
echo "Run the following from the host that will control the Mac, not just the installer:"
echo '"$HOME/.codex/skills/dotpilot/scripts/mac" probe'
echo "Permission steps: $dest/SETUP.md"
if [[ "$mode" == --core-only ]]; then
  echo "Browser setup skipped (--core-only)."
elif ! bash install-browser.sh; then
  echo "WARNING: Browser unavailable. Core installed. Resolve the error above and retry only: bash install-browser.sh" >&2
fi
echo "Speech transcription requires separate tools and model. See SETUP.md, step 5."
