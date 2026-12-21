"""On-demand Mac updater. Only verified release assets from the project repository."""

import ctypes
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = "Haithamhaj/DotPilot"
HOME = Path.home()
DEST = HOME / ".codex/skills/dotpilot"
BACKUPS = HOME / "Library/Application Support/DotPilot/update-backups"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def installed(folder):
    require(
        folder.is_dir() and not folder.is_symlink(), "Expected an existing installation folder"
    )
    text = (folder / "SKILL.md").read_text()
    match = re.search(r"^# DotPilot v(" + VERSION + r")\s*$", text, re.M)
    require(match and (folder / "scripts/mac").is_file(), "Unrecognized installation")
    return match[1]


def fetch(url):
    return subprocess.check_output(
        [
            "/usr/bin/curl",
            "-q",
            "-fsSL",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--max-time",
            "60",
            "--max-filesize",
            "16777216",
            url,
        ]
    )


def number(version):
    return tuple(map(int, version.split(".")))


def latest():
    releases = json.loads(
        fetch("https://api.github.com/repos/" + REPO + "/releases?per_page=100")
    )
    versions = {}
    for release in releases:
        tag = release["tag_name"]
        if release.get("draft") or not re.fullmatch("v" + VERSION, tag):
            continue
        name = "DotPilot-" + tag[1:] + ".zip"
        for asset in release["assets"]:
            if asset["name"] == name and asset["state"] == "uploaded":
                versions[tag[1:]] = asset.get("digest")
    require(versions, "No published DotPilot package found")
    v = max(versions, key=number)
    return v, versions[v]


def extract(work, version, digest):
    require(
        re.fullmatch(VERSION, version) and re.fullmatch("sha256:[a-f0-9]{64}", digest or ""),
        "Missing release checksum",
    )
    url = f"https://github.com/{REPO}/releases/download/v{version}/DotPilot-{version}.zip"
    data = fetch(url)
    require("sha256:" + hashlib.sha256(data).hexdigest() == digest, "Release checksum mismatch")
    package = work / "package.zip"
    package.write_bytes(data)
    with zipfile.ZipFile(package) as z:
        require(
            sum(x.file_size for x in z.infolist()) <= 64 * 1024 * 1024,
            "Unexpected package size",
        )
        for x in z.infolist():
            require(
                x.filename.startswith("DotPilot/")
                and ".." not in Path(x.filename).parts
                and not stat.S_ISLNK(x.external_attr >> 16),
                "Invalid package path",
            )
        z.extractall(work)
    src = work / "DotPilot"
    require(installed(src) == version, "Package version mismatch")
    return src


def build(src, work):
    home = work / "build"
    home.mkdir()
    subprocess.run(
        ["/bin/bash", str(src / "install.sh"), "--core-only"],
        check=True,
        env=dict(os.environ, HOME=str(home)),
        stdout=sys.stderr,
    )
    return home / ".codex/skills/dotpilot"


def verify(folder, work):
    with tempfile.TemporaryDirectory(dir=work) as home:
        env = dict(os.environ, HOME=home)
        subprocess.run(
            [folder / "scripts/check-search"],
            env=env,
            check=True,
            stdout=sys.stderr,
            timeout=90,
        )
        require(os.access(folder / "scripts/mac", os.X_OK), "Missing launcher")


def swap(left, right):
    # macOS RENAME_SWAP keeps the old directory in place until both names switch.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renamex_np(os.fsencode(left), os.fsencode(right), 2):
        raise OSError(ctypes.get_errno(), "Cannot exchange installation and backup")


def activate(candidate, work, rollback=False):
    old = installed(DEST)
    new = installed(candidate)
    require(
        number(new) < number(old) if rollback else number(new) > number(old),
        "Unexpected version direction",
    )
    verify(candidate, work)
    if not rollback:
        target = Path(tempfile.mkdtemp(prefix="backup-", dir=BACKUPS)) / "previous"
        shutil.move(str(candidate), target)
        candidate = target
    require(installed(DEST) == old, "Installation changed during update")
    swap(DEST, candidate)
    try:
        require(installed(DEST) == new, "Installed version mismatch")
        verify(DEST, work)
        candidate.rename(candidate.with_name("replaced" if rollback else "saved"))
    except BaseException:
        swap(DEST, candidate)
        raise
    return dict(
        status="rolled_back" if rollback else "updated",
        previous=old,
        installed=new,
        backup=str(candidate.parent),
        offline_checks=True,
    )


def run(command):
    current = installed(DEST)
    if command != "rollback":
        version, digest = latest()
        available = number(version) > number(current)
        if command == "check-update" or not available:
            return dict(installed=current, latest=version, update_available=available)
    BACKUPS.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not BACKUPS.is_symlink(), "Review backup folder")
    with (BACKUPS / "update.lock").open("a") as lock, tempfile.TemporaryDirectory(
        dir=BACKUPS
    ) as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(installed(DEST) == current, "Installation changed")
        work = Path(tmp)
        if command == "rollback":
            choices = [
                p
                for p in BACKUPS.glob("backup-*/saved")
                if not p.parent.is_symlink()
                and not p.is_symlink()
                and number(installed(p)) < number(current)
            ]
            require(choices, "No earlier backup available")
            return activate(max(choices, key=lambda p: p.parent.stat().st_mtime_ns), work, True)
        src = extract(work, version, digest)
        candidate = build(src, work)
        require(installed(candidate) == version, "Build version mismatch")
        return activate(candidate, work)


def main():
    os.umask(0o077)
    try:
        require(
            len(sys.argv) == 2 and sys.argv[1] in ("check-update", "update", "rollback"),
            "Use check-update, update or rollback",
        )
        result = run(sys.argv[1])
    except Exception as exc:
        print(json.dumps(dict(ok=False, error=str(exc))))
        return 1
    print(json.dumps(dict(ok=True, **result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
