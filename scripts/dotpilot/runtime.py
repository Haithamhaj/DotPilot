"""Local storage and executable locations."""

import os
from pathlib import Path

os.umask(0o077)
root = Path.home() / "Library/Application Support/DotPilot"
root.mkdir(parents=True, exist_ok=True, mode=0o700)
os.chdir(root)
driver = str(Path(__file__).resolve().parents[1] / "driver")
