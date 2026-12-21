"""Offline swap and recovery checks on macOS. No live skill directories."""

import importlib.util
import tempfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "updater", Path(__file__).resolve().parents[1] / "scripts/update.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
updater = vars(module)


def fixture(path, version):
    (path / "scripts").mkdir(parents=True)
    (path / "SKILL.md").write_text("# DotPilot v" + version + "\n")
    (path / "scripts/mac").touch()
    return path


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    old = fixture(root / "installed", "0.2.1")
    backups = root / "backups"
    backups.mkdir()

    def verify(folder, work):
        if folder == old:
            raise ValueError("test failure")

    with patch.dict(
        updater, DEST=old, BACKUPS=backups, verify=verify, fetch=lambda url: b"bad"
    ):
        try:
            updater["extract"](root, "0.2.6", "sha256:" + "0" * 64)
        except ValueError as e:
            assert "checksum" in str(e)
        else:
            raise AssertionError("Corrupt download accepted")
        try:
            updater["activate"](fixture(root / "broken", "0.2.6"), root)
        except ValueError as e:
            assert str(e) == "test failure"
        else:
            raise AssertionError("Verification failure ignored")
        assert updater["installed"](old) == "0.2.1"
        updater["verify"] = lambda *args: None
        assert updater["activate"](fixture(root / "new", "0.2.6"), root)["installed"] == "0.2.6"
        assert updater["run"]("rollback")["installed"] == "0.2.1"
print("PASS checksum, failure recovery, upgrade and rollback")
