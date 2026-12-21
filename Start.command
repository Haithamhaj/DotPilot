#!/bin/bash
set -eu
cd "$(dirname "$0")"
echo 'DotPilot 0.2.0 | Private Mac preview'
bash check.sh
dest="$HOME/.codex/skills/dotpilot"
if [[ -e "$dest" || -L "$dest" ]]; then echo 'Existing installation preserved. See START-HERE.txt.'; exit 1; fi
echo 'Build local tools in ~/.codex/skills/dotpilot. No background service or permission changes.'
read -r -p 'Install? Type y to continue or press Enter to cancel. ' answer
[[ "$answer" == y || "$answer" == Y ]] || exit 0
bash install.sh
"$dest/scripts/check-search"
echo 'Installation and offline tests passed. Open START-HERE.txt and try the first prompt with your dot.'
