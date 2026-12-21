"""Read public pages, report capabilities and transcribe local media."""

import os
import sys
import json
import re
import subprocess
import shutil
from pathlib import Path
from dotpilot.runtime import driver, root
from dotpilot.desktop import require


def web_read():
    import signal, urllib.parse

    data = json.loads(sys.stdin.buffer.read(4097))
    require(
        isinstance(data, dict) and set(data) <= {"url", "link"}, "Supply url and optional link"
    )
    u = urllib.parse.urlsplit(data["url"])
    require(
        u.scheme == "https" and u.hostname and u.username is None and not u.password,
        "Public HTTPS only",
    )
    if "link" in data:
        label = data["link"]
        require(
            isinstance(label, str)
            and label.isprintable()
            and 0 < len(label) < 150
            and not re.search(
                r"(?i)\b(delete|submit|send|buy|pay|confirm|logout|unsubscribe|share|install|حذف|تأكيد|إرسال|دفع|شراء)\b",
                label,
            ),
            "Expected a navigation link",
        )
    loc = root / "web"
    require((loc / "env/bin/python").is_file(), "Run install-browser.sh first")
    env = {k: os.environ[k] for k in ("HOME", "USER", "TMPDIR", "LANG") if k in os.environ}
    env.update(PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin")
    p = subprocess.Popen(
        [loc / "env/bin/python", "-I", Path(driver).with_name("browser.py")],
        cwd=loc,
        env=env,
        start_new_session=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        out = p.communicate(json.dumps(data).encode(), timeout=75)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(timeout=6)
        raise ValueError("Web timeout. Inspect before retry")
    require(p.returncode == 0, "DotPilot webview failed or link not unique. No automatic retry")
    return json.loads(out.decode().splitlines()[-1])


def audio_tool(name):
    return shutil.which(name, path="/opt/homebrew/bin") or shutil.which(name)


def capabilities():
    folder = Path(driver).parent
    latest = None
    offline = None
    try:
        offline = json.loads((root / "offline-checks.json").read_text())
    except (OSError, ValueError):
        pass
    latest_lab = None
    events = folder.parent / "lab/events.jsonl"
    if events.is_file():
        with events.open() as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and entry.get("op") == "live":
                    latest_lab = {
                        k: entry[k]
                        for k in (
                            "time",
                            "receipt",
                            "ok",
                            "reason",
                            "matched",
                            "frames",
                            "event",
                            "closed",
                        )
                        if k in entry
                    }
    latest_watch = None
    log = root / "dotpilot-runs.jsonl"
    if log.exists():
        with log.open() as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("op") == "watch":
                    latest_watch = {
                        k: r.get(k) for k in ("receipt", "utc", "ok", "event", "frames")
                    }
                if r.get("op") == "globalsearch":
                    latest = {k: r.get(k) for k in ("receipt", "utc", "ok", "evidence")}
    return dict(
        installed=next(
            line
            for line in (folder.parent / "SKILL.md").read_text().splitlines()
            if line.startswith("# DotPilot ")
        ),
        helpers={
            name: os.access(folder / name, os.X_OK)
            for name in (
                "driver",
                "navigation",
                "visual",
                "sidebar",
                "media",
                "watch",
                "background",
            )
        },
        web_environment=(root / "web/env/bin/python").is_file(),
        memory_initialized=(root / "execution-memory/steps.sqlite3").is_file(),
        offline=offline,
        latest_lab_live=latest_lab,
        latest_watch=latest_watch,
        transcription=dict(
            ffmpeg=bool(audio_tool("ffmpeg")),
            whisper=bool(audio_tool("whisper-cli")),
            model=(root / "small.bin").is_file(),
        ),
        latest_search=latest,
        lab=(folder.parent / "lab/DotPilotSource.app").is_dir(),
    )


def transcript(group, name, language="auto"):
    import tempfile

    for part in (group, name):
        require(
            part.isprintable()
            and part.strip()
            and not part.startswith(".")
            and "/" not in part,
            "Use one group and a single filename",
        )
    require(language in ("auto", "ar", "en"), "Use ar, en or auto")
    folder = root
    for part in ("Archive", "Inbox", group):
        folder = folder / part
        require(folder.is_dir() and not folder.is_symlink(), "Prepare the collection first")
    src = folder / name
    require(
        src.is_file()
        and not src.is_symlink()
        and src.suffix.lower()
        in ".mp3 .mp4 .mov .m4a .m4v .wav .aac .ogg .opus .webm .flac".split(),
        "Select one saved media file",
    )
    out = folder / (name + ".transcript.txt")
    require(not out.exists() and not out.is_symlink(), "Transcript exists. Inspect it first.")

    def run(cmd, limit):
        r = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=limit,
        )
        require(r.returncode == 0, "Local processing failed. Check audio track and format.")

    ffmpeg = audio_tool("ffmpeg")
    whisper = audio_tool("whisper-cli")
    require(
        ffmpeg and whisper and (root / "small.bin").is_file(),
        "Transcription needs ffmpeg, whisper-cli and small.bin",
    )
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        wav = Path(tmp) / "audio.wav"
        stamp = src.stat()
        run(
            [
                ffmpeg,
                "-nostdin",
                "-protocol_whitelist",
                "file",
                "-format_whitelist",
                "mov,mp3,wav,aac,ogg,matroska,flac",
                "-i",
                str(src),
                "-map",
                "0:a:0",
                "-vn",
                "-ar",
                "16000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(wav),
            ],
            300,
        )
        run(
            [
                whisper,
                "-m",
                str(root / "small.bin"),
                "-l",
                language,
                "-t",
                "4",
                "-f",
                str(wav),
                "-otxt",
                "-of",
                str(Path(tmp) / "speech"),
            ],
            3600,
        )
        result = Path(tmp) / "speech.txt"
        require(result.is_file() and result.read_text().strip(), "Empty transcription")
        s = src.stat()
        require(
            not src.is_symlink()
            and (stamp.st_ino, stamp.st_mtime_ns, stamp.st_size)
            == (s.st_ino, s.st_mtime_ns, s.st_size),
            "Source changed",
        )
        os.link(result, out)
    return dict(saved=True, transcript=str(out), bytes=out.stat().st_size, scope="speech_only")
