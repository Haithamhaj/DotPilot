#!/bin/bash
set -eu
cd "$(dirname "$0")"
python=$(bash check.sh --python)
exec "$python" -I scripts/update.py "$@"
