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

os.umask(0o077)


def need(v, msg):
    if not v:
        raise ValueError(msg)


def child(p):
    need(not p.is_symlink(), "Symlinks refused")
    p.mkdir(exist_ok=True, mode=0o700)
    return p


def main(base, op, group, *args):
    need(
        0 < len(group) <= 90
        and group not in (".", "..")
        and "/" not in group
        and group.isprintable(),
        "One named collection required",
    )
    top = child(base / "Archive")
    inbox = child(child(top / "Inbox") / group)
    lib = child(child(top / "Collections") / group)
    index = lib / "index.json"
    if op == "add":
        need(not args, "One local path on stdin")
        raw = Path(sys.stdin.buffer.read(4096).decode().strip())
        need(
            raw.is_absolute() and not raw.is_symlink() and raw.is_file(),
            "Select one regular file",
        )
        p = raw.resolve()
        need(
            any(
                p.is_relative_to(Path.home() / directory)
                for directory in ("Downloads", "Documents", "Desktop")
            )
            and not any(x.startswith(".") for x in p.parts),
            "Use a selected non-hidden local document",
        )
        need(
            p.suffix.lower() == ".zip"
            or any(p.suffix.lower() in v.split() for v in types.values()),
            "Unsupported format",
        )
        out = inbox / p.name

        def sha(path):
            with path.open("rb") as src:
                return hashlib.file_digest(src, "sha256").digest()

        if out.exists():
            need(
                not out.is_symlink() and out.is_file() and sha(out) == sha(p),
                "Name collision. Do not overwrite",
            )
            return dict(copied=False, identical=True)
        with tempfile.TemporaryDirectory(dir=inbox) as tmp:
            staged = Path(tmp) / "copy"
            shutil.copyfile(p, staged)
            need(sha(staged) == sha(p), "Copy changed")
            os.link(staged, out)
        return dict(copied=True, original_preserved=True)
    if op == "prepare":
        if args:
            need(tuple(args) == ("--shortcut",), "Use prepare GROUP [--shortcut]")
            link = Path.home() / "Desktop" / "DotPilot Archive"
            need(link.parent.is_dir(), "Desktop unavailable")
            if not link.is_symlink():
                need(not link.exists(), "Existing desktop item preserved")
                link.symlink_to(inbox.parent, target_is_directory=True)
            need(link.resolve() == inbox.parent.resolve(), "Existing shortcut preserved")
            return dict(inbox=str(inbox), shortcut=str(link))
        return dict(inbox=str(inbox))

    def load():
        return json.loads(index.read_text()) if index.exists() else {}

    if op == "scan":
        need(not args, "No additional arguments")
        with (lib / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            db = load()
            added = duplicates = skipped = 0

            def take(name, stream):
                nonlocal added, duplicates, skipped
                ext = Path(name).suffix.lower()
                kind = next((k for k, v in types.items() if ext in v.split()), None)
                if not kind or not name.isprintable() or len(name) > 230:
                    skipped += 1
                    return
                with tempfile.TemporaryDirectory(dir=lib) as tmp:
                    folder = Path(tmp)
                    file = folder / ("original" + ext)
                    h = hashlib.sha256()
                    with file.open("wb") as out:
                        while chunk := stream.read(1024 * 1024):
                            h.update(chunk)
                            out.write(chunk)
                    uid = h.hexdigest()
                    if uid in db:
                        target = lib / uid / db[uid]["file"]
                        with target.open("rb") as f:
                            need(
                                hashlib.file_digest(f, "sha256").hexdigest() == uid,
                                "Stored copy changed",
                            )
                        if name not in db[uid]["names"]:
                            db[uid]["names"].append(name)
                        duplicates += 1
                        return
                    with file.open("rb") as f:
                        need(
                            hashlib.file_digest(f, "sha256").hexdigest() == uid, "Copy mismatch"
                        )
                    meta = {}
                    text = ""
                    try:
                        if kind == "text":
                            with file.open("rb") as f:
                                text = f.read(4000000).decode("utf-8-sig", errors="replace")
                            meta["partial"] = file.stat().st_size > 4000000
                        elif kind in ("pdf", "image", "video"):
                            r = subprocess.run(
                                [Path(__file__).with_name("media"), file, kind, folder],
                                capture_output=True,
                                timeout=75,
                                check=True,
                            )
                            meta = json.loads(r.stdout)
                            text = meta.pop("text", "")
                    except (subprocess.SubprocessError, ValueError, OSError):
                        meta = {"inspection_failed": True}
                    links = list(
                        dict.fromkeys(
                            x.rstrip(".,،؛!؟")
                            for x in re.findall(r'https?://[^\s<>"\x00-\x1f]+', text, re.I)
                        )
                    )
                    (folder / "text.txt").write_text(text)
                    (folder / "details.json").write_text(
                        json.dumps(dict(meta, links=links), ensure_ascii=False)
                    )
                    if (lib / uid).exists():
                        need((lib / uid / file.name).exists(), "Interrupted copy needs review")
                        with (lib / uid / file.name).open("rb") as f:
                            need(
                                hashlib.file_digest(f, "sha256").hexdigest() == uid,
                                "Interrupted copy mismatch",
                            )
                        meta = json.loads((lib / uid / "details.json").read_text())
                        links = meta["links"]
                        text = (lib / uid / "text.txt").read_text()
                    else:
                        folder.rename(lib / uid)
                    db[uid] = dict(
                        names=[name],
                        file=file.name,
                        kind=kind,
                        links=len(links),
                        text=bool(text.strip()),
                        frames=len(meta.get("frames", [])),
                    )
                    added += 1

            for p in sorted(inbox.iterdir()):
                if p.is_symlink() or not p.is_file() or p.name.startswith("."):
                    skipped += 1
                    continue
                if p.suffix.lower() == ".zip":
                    with zipfile.ZipFile(p) as z:
                        infos = z.infolist()
                        need(
                            len(infos) <= 10000
                            and sum(i.file_size for i in infos)
                            <= min(4 * 1024**3, shutil.disk_usage(lib).free // 2),
                            "Split large export",
                        )
                        for i in infos:
                            if i.is_dir():
                                continue
                            if (
                                i.flag_bits & 1
                                or stat.S_ISLNK(i.external_attr >> 16)
                                or any(x.startswith(".") for x in Path(i.filename).parts)
                                or chr(92) in i.filename
                                or i.filename.startswith(("/", "__MACOSX/"))
                            ):
                                skipped += 1
                                continue
                            with z.open(i) as stream:
                                take(Path(i.filename).name, stream)
                else:
                    with p.open("rb") as stream:
                        take(p.name, stream)
            stage = lib / "index.tmp"
            stage.write_text(json.dumps(db, ensure_ascii=False))
            stage.replace(index)
            return dict(
                added=added,
                duplicates=duplicates,
                skipped=skipped,
                total=len(db),
                links=sum(v["links"] for v in db.values()),
                copy_only=sum(not (v["text"] or v["frames"]) for v in db.values()),
                index=str(index),
            )
    db = load()
    if op == "item":
        need(len(args) == 1 and re.fullmatch("[0-9a-f]{12,64}", args[0]), "Use item ID")
        ids = [k for k in db if k.startswith(args[0])]
        need(len(ids) == 1, "Missing or ambiguous ID")
        k = ids[0]
        p = lib / k
        meta = json.loads((p / "details.json").read_text())
        meta["links"] = meta["links"][:15]
        return dict(
            original=str(p / db[k]["file"]),
            extracted=str(p / "text.txt"),
            details=str(p / "details.json"),
            preview=(p / "text.txt").read_text()[:750],
            metadata=meta,
        )
    need(op == "find" and len(args) <= 1, "Use prepare, scan, find or item")
    q = sys.stdin.buffer.read(1000).decode().strip().casefold()
    start = int(args[0]) if args else 0
    need(start >= 0, "Invalid offset")
    hits = []
    for k, v in db.items():
        if (
            q
            and not any(q in n.casefold() for n in v["names"])
            and q not in (lib / k / "text.txt").read_text().casefold()
        ):
            continue
        hits.append(
            dict(
                id=k[:12],
                name=v["names"][0],
                kind=v["kind"],
                links=v["links"],
                frames=v["frames"],
            )
        )
    return dict(count=len(hits), items=hits[start : start + 15])


types = {
    "text": ".txt .csv .md .srt .vtt",
    "image": ".jpeg .jpg .png .heic .webp .tiff",
    "video": ".mp4 .mov .m4v",
    "pdf": ".pdf",
    "file": ".docx .xlsx .pptx .doc .xls .ppt .mp3 .aac .ogg .opus .wav .m4a .vcf .gif .webm",
}
