"""Isolated install. No real accounts, desktop UI, or network access required."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

repo = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="DotPilot QA ") as tmp:
    home = Path(tmp).resolve() / "New User"
    home.mkdir()
    env = dict(os.environ, HOME=str(home))
    install = [repo / "install.sh", "--core-only"]
    subprocess.run(install, env=env, check=True)
    import sqlite3

    memory = home / "Library/Application Support/DotPilot/execution-memory/steps.sqlite3"
    assert memory.is_file()
    with sqlite3.connect(memory.as_uri() + "?mode=ro", uri=True) as db:
        for table in ("tasks", "routes", "trials", "patterns"):
            assert db.execute("select count(*) from " + table).fetchone() == (0,)
    print("PASS SQLite initialized with four empty tables before first use")
    cli = home / ".codex/skills/dotpilot/scripts/mac"
    subprocess.run([cli.with_name("check-search")], env=env, check=True)
    original = cli.read_bytes()
    again = subprocess.run(install, env=env, capture_output=True)
    assert again.returncode and b"Existing installation preserved" in again.stderr
    assert cli.read_bytes() == original
    print("PASS install and reinstall protection")

    def run(*args, value="", ok=True):
        proc = subprocess.run([cli, *args], env=env, input=value.encode(), capture_output=True)
        data = json.loads(proc.stdout)
        assert data["ok"] is ok and (proc.returncode == 0) == ok, data
        return data["result"]

    assert run("assist", "recent") == []
    caps = run("capabilities")
    assert caps["memory_initialized"] and caps["lab"] and all(caps["helpers"].values())
    assert (
        caps["offline"]["ok"] and caps["offline"]["passed"] and caps["latest_lab_live"] is None
    )
    assert not caps["web_environment"]
    assert "HTTPS" in run("webview", value='{"url":"http://example.com"}', ok=False)
    assert "install-browser" in run("webview", value='{"url":"https://example.com"}', ok=False)
    for cmd in ("start", "grade", "finish"):
        response = json.loads(
            subprocess.check_output(
                [
                    cli.with_name("python-path").read_text().strip(),
                    "-I",
                    cli.with_name("lab.py"),
                    cmd,
                ],
                env=env,
            )
        )
        assert response["ok"]
        if cmd == "grade":
            assert response["result"]["attempts"] == 0
    print("PASS isolated memory, browser gates and offline lab lifecycle")
    assert "Clock" in run("apps")
    assert "excluded" in run("open", "Terminal", ok=False)
    assert "Expected" in run("flow", value="[]", ok=False)
    assert "WhatsApp" in run("globalsearch", "Clock", "fixture", ok=False)
    print("PASS application discovery, excluded app, empty plan and wrong search target")
    group = "Demo"
    inbox = Path(run("archive", "prepare", group)["inbox"])
    assert inbox.is_relative_to(home)
    desk = home / "Desktop"
    desk.mkdir(exist_ok=True)
    shortcut = desk / "DotPilot Archive"
    shortcut.write_text("Keep")
    run("archive", "prepare", group, "--shortcut", ok=False)
    assert shortcut.read_text() == "Keep"
    shortcut.unlink()
    for _ in range(2):
        run("archive", "prepare", group, "--shortcut")
        assert shortcut.is_symlink() and shortcut.resolve() == inbox.parent.resolve()
    print("PASS archive shortcut, collision and reuse")
    source = home / "Downloads" / "sample.txt"
    source.parent.mkdir()
    payload = "فاتورة تجريبية\n\nTest signature https://example.org/test"
    source.write_text(payload)
    assert run("archive", "add", group, value=str(source))["copied"]
    assert run("archive", "add", group, value=str(source))["identical"]
    assert source.read_text() == payload
    with zipfile.ZipFile(inbox / "demo.zip", "w") as z:
        z.writestr("demo.txt", "new file")
        z.writestr("../outside.txt", "rejected")
        z.writestr(".private/test.txt", "hidden")
    counts = run("archive", "scan", group)
    assert counts["total"] == 2 and counts["links"] == 1 and counts["skipped"] == 2, counts
    assert run("archive", "scan", group)["added"] == 0
    for term in ["فاتورة", "SIGNATURE"]:
        hits = run("archive", "find", group, value=term)
        assert hits["count"] == 1
        assert run("archive", "item", group, hits["items"][0]["id"])["preview"] == payload
    run("archive", "prepare", "Purchases")
    for filename, invoice in [("north.txt", "INV-246"), ("south.txt", "INV-247")]:
        original = source.parent / filename
        original.write_text(invoice)
        assert run("archive", "add", "Purchases", value=str(original))["copied"]
        assert original.read_text() == invoice
    run("archive", "scan", "Purchases")
    matches = run("archive", "find", "Purchases", value="INV-247")
    assert matches["count"] == 1 and matches["items"][0]["name"] == "south.txt"
    print("PASS README invoice lookup with two local files")
    run("archive", "prepare", "..", ok=False)
    assert (
        "sample.txt"
        not in (home / "Library/Application Support/DotPilot/dotpilot-runs.jsonl").read_text()
    )
    print(
        "PASS archive, original preservation, deduplication, bilingual lookup and ZIP filtering"
    )
    subprocess.run(
        [
            cli.with_name("python-path").read_text().strip(),
            "-I",
            repo / "tests/guards.py",
            cli.with_name("pilot.py"),
        ],
        env=env,
        check=True,
    )
